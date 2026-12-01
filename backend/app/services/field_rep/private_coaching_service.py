import asyncio
import math
import re
import uuid
from typing import Any, Dict, List, Optional, Tuple
import ahocorasick
from fastapi import HTTPException, status
from app.domain.interfaces.field_rep_repo import IBriefRepo, IPrivateCoachingRepo, IVisitQueueRepo
from app.infrastructure.local_embedder import get_local_embedding
from app.services.field_rep.rep_intent_gateway import RepIntentGateway

EMPATHY_TERMS = (
    "understand",
    "experience",
    "patients",
    "patient",
    "comfort",
    "practice",
    "safety",
    "respect",
    "appreciate",
    "concern",
)

CLINICAL_PROOF_TERMS = (
    "once-daily",
    "once daily",
    "sr matrix",
    "sustained release",
    "nausea",
    "gastric",
    "adherence",
    "compliance",
    "tolerability",
    "drop-off",
    "milestone",
    "patient return",
    "post-cycle",
)

MARGIN_TERMS = (
    "ptr",
    "pts",
    "margin",
    "bonus",
    "slab",
    "scheme",
    "free strip",
    "free strips",
    "discount",
    "rate",
)

_STOPWORDS = {
    "with", "that", "this", "from", "have", "more", "than", "into", "your",
    "their", "which", "when", "where", "they", "only", "also", "reduces", "improves",
}


def _build_automaton(terms: List[str]) -> ahocorasick.Automaton:
    automaton = ahocorasick.Automaton()
    for term in terms:
        clean = term.strip().lower()
        if clean:
            automaton.add_word(clean, clean)
    automaton.make_automaton()
    return automaton


def _scan_terms(automaton: ahocorasick.Automaton, text: str) -> Tuple[List[str], Optional[int]]:
    """Return deduplicated matched terms in order plus earliest start char offset."""
    if not text or len(automaton) == 0:
        return [], None
    hits: List[str] = []
    earliest_start: Optional[int] = None
    for end_idx, term in automaton.iter(text):
        start_idx = end_idx - len(term) + 1
        if earliest_start is None or start_idx < earliest_start:
            earliest_start = start_idx
        if term not in hits:
            hits.append(term)
    return hits, earliest_start


def _cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a)) or 1.0
    norm_b = math.sqrt(sum(b * b for b in vec_b)) or 1.0
    return dot / (norm_a * norm_b)


class PrivateCoachingService:
    """
    Component 5: Private Rep-Only Meeting Coach.
    - Ephemeral transcript scoring in RAM (zero audio, zero raw transcript persistence).
    - Strict two-key RLS isolation (tenant_id + rep_user_id).
    - Separate from Branch Curator staging (rep_rejection_logs).
    """

    SEMANTIC_SIMILARITY_THRESHOLD = 0.68

    def __init__(
        self,
        queue_repo: IVisitQueueRepo,
        brief_repo: IBriefRepo,
        coaching_repo: IPrivateCoachingRepo,
    ):
        self.queue_repo = queue_repo
        self.brief_repo = brief_repo
        self.coaching_repo = coaching_repo
        self._empathy_auto = _build_automaton(list(EMPATHY_TERMS))
        self._margin_auto = _build_automaton(list(MARGIN_TERMS))

    async def analyze_ephemeral_debrief(
        self,
        tenant_id: uuid.UUID,
        rep_user_id: uuid.UUID,
        queue_id: uuid.UUID,
        transcript_text: str,
        duration_seconds: int = 0,
    ) -> Dict[str, Any]:
        queue_row = await self.queue_repo.get_queue_item(queue_id, tenant_id, rep_user_id)
        if not queue_row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Visit queue record not found for your branch.",
            )

        clean_transcript = (transcript_text or "").strip()
        if not clean_transcript:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Transcript text must not be empty.",
            )

        normalized = RepIntentGateway._normalize_text(clean_transcript, [])
        competitor = await self.brief_repo.get_competitor_by_product(
            tenant_id, queue_row["our_product_code"]
        )
        edge_text = (
            competitor["our_product_edge"]
            if competitor and competitor.get("our_product_edge")
            else "verified clinical differentiation and adherence support"
        )

        # Build clinical proof automaton combining baseline terms + branch product edge cues
        edge_tokens = [
            w for w in re.findall(r"[a-z0-9-]{4,}", edge_text.lower()) if w not in _STOPWORDS
        ]
        clinical_terms = list(dict.fromkeys(list(CLINICAL_PROOF_TERMS) + edge_tokens))
        clinical_auto = _build_automaton(clinical_terms)

        what_went_well: List[str] = []
        missed_brief_points: List[str] = []

        # 1. Empathy & Protocol Acknowledgment Check
        empathy_hits, _ = _scan_terms(self._empathy_auto, normalized)
        empathy_ok = bool(empathy_hits)
        if empathy_ok:
            what_went_well.append(
                f"Built rapport using doctor/patient-centered framing ({', '.join(empathy_hits[:3])})."
            )
        else:
            missed_brief_points.append(
                "Missing explicit validation of doctor's current brand experience or patient comfort early in the call."
            )

        # 2. Clinical Differentiator Coverage + BAAI/bge-m3 Semantic Fallback (>= 0.68)
        clinical_hits, first_clinical_idx = _scan_terms(clinical_auto, normalized)
        semantic_sim = 0.0
        if not clinical_hits and competitor and competitor.get("our_product_edge") and len(normalized) >= 12:
            t_vec, e_vec = await asyncio.gather(
                asyncio.to_thread(get_local_embedding, normalized),
                asyncio.to_thread(get_local_embedding, competitor["our_product_edge"]),
            )
            semantic_sim = _cosine_similarity(t_vec, e_vec)

        clinical_ok = bool(clinical_hits) or semantic_sim >= self.SEMANTIC_SIMILARITY_THRESHOLD
        if clinical_hits:
            what_went_well.append(
                f"Reinforced clinical differentiators ({', '.join(clinical_hits[:3])}) during the discussion."
            )
        elif semantic_sim >= self.SEMANTIC_SIMILARITY_THRESHOLD:
            what_went_well.append(
                f"Conveyed branch clinical value proposition cleanly (semantic match {int(semantic_sim * 100)}%)."
            )
        else:
            missed_brief_points.append(
                f"Did not clearly articulate branch clinical differentiator: {edge_text}."
            )

        # 3. Premature Commercial Slab Guard (first 35% of spoken words)
        words = re.findall(r"[a-z0-9_+-]+", normalized)
        head_word_count = max(1, math.ceil(len(words) * 0.35))
        head_text = " ".join(words[:head_word_count])
        early_margin_hits, first_margin_idx = _scan_terms(self._margin_auto, head_text)

        premature_slab = bool(early_margin_hits) and (
            first_clinical_idx is None
            or (first_margin_idx is not None and first_margin_idx < first_clinical_idx)
        )
        if premature_slab:
            missed_brief_points.append(
                f"Commercial terms ({', '.join(early_margin_hits[:2])}) appeared in the opening 35% before establishing clinical proof."
            )

        # Weighted coverage score (1.0 when empathy + clinical coverage + sequence discipline pass)
        coverage_score = round(
            (0.35 if empathy_ok else 0.0)
            + (0.40 if clinical_ok else 0.0)
            + (0.25 if not premature_slab else 0.0),
            3,
        )

        if premature_slab:
            tip = "Lead the next visit with patient adherence and clinical comfort first; share PTR/bonus slabs only after clinical alignment."
        elif not empathy_ok:
            tip = "Open by asking one quick question about patient comfort on the incumbent brand before introducing switch benefits."
        elif not clinical_ok:
            tip = f"Anchor your mid-pitch on one concrete clinical proof point ({edge_text}) before asking for commitment."
        else:
            tip = 'End with a low-friction starter ask: "Can we initiate 3-5 high-nausea patients this week?"'

        # Raw transcript goes out of scope here; only structured coaching takeaways are persisted.
        del clean_transcript, transcript_text, normalized

        return await self.coaching_repo.save_private_note({
            "tenant_id": tenant_id,
            "rep_user_id": rep_user_id,
            "queue_id": queue_id,
            "client_name": queue_row["client_name"],
            "our_product_code": queue_row["our_product_code"],
            "duration_seconds": max(0, int(duration_seconds)),
            "coverage_score": coverage_score,
            "what_went_well": what_went_well,
            "missed_brief_points": missed_brief_points,
            "personal_improvement_tip": tip,
        })

    async def get_visit_debrief(
        self, tenant_id: uuid.UUID, rep_user_id: uuid.UUID, queue_id: uuid.UUID
    ) -> Optional[Dict[str, Any]]:
        return await self.coaching_repo.get_latest_note_for_visit(
            tenant_id=tenant_id,
            rep_user_id=rep_user_id,
            queue_id=queue_id,
        )
