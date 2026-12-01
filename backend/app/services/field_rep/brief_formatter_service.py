import uuid
from typing import Dict, Any
from fastapi import HTTPException, status
from app.domain.interfaces.field_rep_repo import IVisitQueueRepo, IEnrichmentRepo, IBriefRepo

class BriefFormatterService:
    """
    Component 3: 30-Second Pre-Call Glance Card & Branch-Locked Margin Slab Formatter.
    Enforces:
    - Strictly 4 bullets capped at <= 75 words total
    - Persona & Tone adaptation by (target_type x lead_stage)
    - Masked internal_only margin slab behind masked_by_default = True
    """
    MAX_TOTAL_WORDS = 75

    def __init__(
        self,
        queue_repo: IVisitQueueRepo,
        enrichment_repo: IEnrichmentRepo,
        brief_repo: IBriefRepo
    ):
        self.queue_repo = queue_repo
        self.enrichment_repo = enrichment_repo
        self.brief_repo = brief_repo

    @staticmethod
    def _cap_words(text: str, max_words: int) -> str:
        words = text.split()
        if len(words) <= max_words:
            return text
        return " ".join(words[:max_words]).rstrip(",;:") + "..."

    async def build_30s_brief(
        self, tenant_id: uuid.UUID, rep_user_id: uuid.UUID, queue_id: uuid.UUID
    ) -> Dict[str, Any]:
        # 1. Fetch queue item strictly locked to rep & tenant
        queue_row = await self.queue_repo.get_queue_item(queue_id, tenant_id, rep_user_id)
        if not queue_row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Visit queue item not found for your branch.",
            )

        # 2. Fetch enriched account & incumbent intelligence
        account = await self.enrichment_repo.get_cached_account(
            tenant_id, queue_row["client_name"], queue_row["target_type"]
        )
        incumbent_name = queue_row.get("incumbent_product") or (
            account["detected_incumbents"][0]
            if account and account.get("detected_incumbents")
            else "Current Standard Protocol"
        )

        competitor = await self.brief_repo.get_competitor_by_product(
            tenant_id, queue_row["our_product_code"]
        )

        # 3. Fetch tone & opener template
        template = await self.brief_repo.get_card_template(
            tenant_id,
            queue_row["our_product_code"],
            queue_row["target_type"],
            queue_row["lead_stage"],
        )

        # 4. Fetch branch-locked commercial slab
        slab = await self.brief_repo.get_branch_slab(
            tenant_id, queue_row["our_product_code"], queue_row["target_type"]
        )

        indication = competitor["disease_indication"] if competitor else queue_row["our_product_code"]
        drawback = (
            competitor["known_drawbacks"][0]
            if competitor and competitor.get("known_drawbacks")
            else "patient follow-up drop-off"
        )
        our_edge = (
            competitor["our_product_edge"]
            if competitor
            else "Verified clinical & co-management support"
        )

        last_note_hook = (
            f"last visit you noted {account['last_visit_summary'][:65]}"
            if account and account.get("last_visit_summary")
            else f"many clinics see {drawback} with {incumbent_name}"
        )

        behavior_cue = (
            template["behavior_cue"]
            if template
            else "Clinical Peer — keep it brief, consultative, and focused on patient outcomes."
        )

        raw_opener = (
            template["opener_template"]
            if template
            else '"{client_name}, {last_note_hook}—can we run a 3-patient starter check this week?"'
        )
        opener = raw_opener.format(
            client_name=queue_row["client_name"],
            incumbent=incumbent_name,
            drawback=drawback,
            last_note_hook=last_note_hook,
        )

        if slab and slab.get("ptr_rate_inr") is not None:
            slab_text = f"{slab['slab_label']}: ₹{slab['ptr_rate_inr']:.0f} PTR ({slab['bonus_scheme']})"
        elif slab and slab.get("bonus_scheme"):
            slab_text = f"{slab['slab_label']}: {slab['bonus_scheme']}"
        else:
            slab_text = "Standard branch co-management terms"

        bullets = [
            {
                "label": "1. Indication & Incumbent",
                "text": self._cap_words(f"{indication} — uses {incumbent_name} ({drawback}).", 18),
            },
            {
                "label": "2. How to Behave",
                "text": self._cap_words(behavior_cue, 16),
            },
            {
                "label": "3. 1-Line Opener",
                "text": self._cap_words(opener, 23),
            },
            {
                "label": "4. Our Edge & Branch Rate",
                "text": self._cap_words(f"{our_edge} | {slab_text}", 18),
                "visibility": slab["visibility"] if slab else "internal_only",
                "masked_by_default": True,
            },
        ]

        total_words = sum(len(b["text"].split()) for b in bullets)

        return {
            "queue_id": str(queue_row["queue_id"]),
            "client_name": queue_row["client_name"],
            "target_type": queue_row["target_type"],
            "lead_stage": queue_row["lead_stage"],
            "our_product_code": queue_row["our_product_code"],
            "incumbent_product": incumbent_name,
            "enrichment_source": account["enrichment_source"] if account else "MANUAL_FALLBACK",
            "read_time_seconds": 15,
            "word_count": total_words,
            "bullets": bullets,
            "post_visit_actions": [
                {"code": "A", "label": "Client Asked a Question", "default_mode": "PRODUCT_ONLY"},
                {"code": "B", "label": "Proposal Rejected / Objected", "default_mode": "BEHAVIORAL_ONLY"},
            ],
        }
