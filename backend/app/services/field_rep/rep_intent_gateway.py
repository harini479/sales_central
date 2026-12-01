import asyncio
import re
import uuid
from typing import List, Optional, Dict, Any
from fastapi import HTTPException, status
from app.domain.interfaces.field_rep_repo import IVisitQueueRepo, IBriefRepo, IDecomposeRepo
from app.infrastructure.local_embedder import get_local_embedding

TINGLISH_CANONICAL_MAP = {
    r"\brate\s+ekkuva\b|\bcostly\b|\bmargin\s+takkuva\b": "price margin pushback",
    r"\bnausea\s+vastundi\b|\bgastric\b|\bside\s+effects?\b": "side effect tolerance doubt",
    r"\bpatients?\s+return\s+avvara\b|\bpatient\s+lose\b": "patient retention concern",
    r"\btrust\s+brand\b|\balready\s+writing\b|\bregular\s+brand\b": "incumbent brand loyalty",
    r"\bptr\b|\bbonus\b|\bslab\b|\bdosage\b|\bcomposition\b|\bmargin\b": "product clinical or slab query",
}

PRODUCT_TERMS = {
    "ptr", "bonus", "slab", "dosage", "composition", "absorption",
    "protocol", "blastocyst", "rate", "product", "clinical", "margin", "strips", "box"
}
BEHAVIORAL_TERMS = {
    "loyalty", "retention", "pushback", "refused", "rejected", "trust",
    "fear", "hesitant", "complaint", "behavioral", "concern", "doubt", "stick"
}

class RepIntentGateway:
    """
    Component 4: 3-Mode Upstream Intent Decomposition & Comeback Coach.
    - Normalizes Tinglish/Hinglish shorthand
    - Routes into PRODUCT_ONLY, BEHAVIORAL_ONLY, or BOTH
    - Matches product_displacement_playbooks via local BAAI/bge-m3 embeddings
    - Flags confidence < 0.72 as PENDING_REVIEW for Branch Curator staging
    """
    CONFIDENCE_THRESHOLD = 0.72

    def __init__(
        self,
        queue_repo: IVisitQueueRepo,
        brief_repo: IBriefRepo,
        decompose_repo: IDecomposeRepo
    ):
        self.queue_repo = queue_repo
        self.brief_repo = brief_repo
        self.decompose_repo = decompose_repo

    @staticmethod
    def _normalize_text(raw_text: str, chips: List[str]) -> str:
        combined = f"{raw_text} {' '.join(chips)}".lower().strip()
        for pattern, replacement in TINGLISH_CANONICAL_MAP.items():
            combined = re.sub(pattern, replacement, combined)
        return combined

    @staticmethod
    def _classify_mode(normalized_text: str, action_trigger: str) -> str:
        tokens = set(re.findall(r"[a-z0-9_]+", normalized_text))
        has_product = bool(tokens & PRODUCT_TERMS)
        has_behavioral = bool(tokens & BEHAVIORAL_TERMS) or action_trigger == "B"
        if has_product and has_behavioral:
            return "BOTH"
        if has_product:
            return "PRODUCT_ONLY"
        return "BEHAVIORAL_ONLY"

    async def process_post_visit(
        self,
        tenant_id: uuid.UUID,
        rep_user_id: uuid.UUID,
        queue_id: uuid.UUID,
        action_trigger: str,
        raw_text: str,
        selected_chips: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        queue_row = await self.queue_repo.get_queue_item(queue_id, tenant_id, rep_user_id)
        if not queue_row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Visit queue record not found for your branch.",
            )

        normalized = self._normalize_text(raw_text, selected_chips or [])
        mode = self._classify_mode(normalized, action_trigger)

        direct_answer = None
        adjusted_talk_track = None
        matched_playbook_id = None
        confidence = 1.0

        # Track 1: Grounded Product & Branch Slab Lookup
        if mode in ("PRODUCT_ONLY", "BOTH"):
            comp = await self.brief_repo.get_competitor_by_product(
                tenant_id, queue_row["our_product_code"]
            )
            slab = await self.brief_repo.get_branch_slab(
                tenant_id, queue_row["our_product_code"], queue_row["target_type"]
            )
            if slab and slab.get("ptr_rate_inr") is not None:
                slab_summary = f"{slab['slab_label']}: ₹{slab['ptr_rate_inr']:.0f} PTR ({slab['bonus_scheme']})"
            elif slab and slab.get("bonus_scheme"):
                slab_summary = f"{slab['slab_label']}: {slab['bonus_scheme']}"
            else:
                slab_summary = "Standard branch terms"

            direct_answer = {
                "clinical_fact": comp["our_product_edge"] if comp else "Verified clinical protocol supported.",
                "branch_slab": slab_summary,
                "visibility": slab["visibility"] if slab else "internal_only",
            }

        # Track 2: Behavioral Diagnosis & 3-Line Comeback via local BAAI/bge-m3
        if mode in ("BEHAVIORAL_ONLY", "BOTH"):
            query_vec = await asyncio.to_thread(get_local_embedding, normalized or raw_text)
            playbook = await self.decompose_repo.match_playbook(
                tenant_id=tenant_id,
                our_product_code=queue_row["our_product_code"],
                target_type=queue_row["target_type"],
                query_vec=query_vec,
                normalized_text=normalized,
            )
            if playbook:
                matched_playbook_id = uuid.UUID(playbook["playbook_id"])
                confidence = float(playbook["similarity"])
                adjusted_talk_track = {
                    "what_went_wrong": playbook["pitch_flaw_diagnosis"],
                    "line_1_acknowledge": playbook["line_1_acknowledge"],
                    "line_2_reframe": playbook["line_2_reframe"],
                    "line_3_micro_close": playbook["line_3_micro_close"],
                }
            else:
                confidence = 0.0
                adjusted_talk_track = {
                    "what_went_wrong": "Novel objection not yet mapped in branch playbooks.",
                    "line_1_acknowledge": "I appreciate you sharing that perspective openly, Doctor.",
                    "line_2_reframe": "Let me confirm the exact clinical/branch details with our medical desk so we address this accurately.",
                    "line_3_micro_close": "May I share a brief 1-page follow-up note tomorrow morning?",
                }

        curator_status = "MAPPED" if confidence >= self.CONFIDENCE_THRESHOLD else "PENDING_REVIEW"

        log_id = await self.decompose_repo.create_rejection_log({
            "tenant_id": tenant_id,
            "rep_user_id": rep_user_id,
            "queue_id": queue_id,
            "fsm_visit_id": uuid.UUID(queue_row["fsm_visit_id"]) if queue_row.get("fsm_visit_id") else None,
            "our_product_code": queue_row["our_product_code"],
            "target_type": queue_row["target_type"],
            "action_trigger": action_trigger,
            "detected_mode": mode,
            "raw_input_text": raw_text,
            "matched_playbook_id": matched_playbook_id,
            "match_confidence": confidence,
            "curator_status": curator_status,
        })

        await self.queue_repo.update_brief_status(queue_id, tenant_id, "REJECTED_COUNTERED")

        return {
            "log_id": log_id,
            "detected_mode": mode,
            "match_confidence": confidence,
            "curator_status": curator_status,
            "direct_answer": direct_answer,
            "adjusted_talk_track": adjusted_talk_track,
        }

    async def record_outcome_feedback(
        self, tenant_id: uuid.UUID, rep_user_id: uuid.UUID, log_id: uuid.UUID, feedback: str
    ) -> Dict[str, Any]:
        ok = await self.decompose_repo.update_log_feedback(log_id, tenant_id, rep_user_id, feedback)
        if not ok:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Rejection log not found for your branch.",
            )
        return {"log_id": str(log_id), "rep_outcome_feedback": feedback, "status": "SAVED"}
