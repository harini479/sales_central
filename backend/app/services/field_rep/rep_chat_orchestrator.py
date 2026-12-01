import asyncio
import re
import uuid
from datetime import date
from typing import Dict, Any, List, Optional
from app.domain.interfaces.field_rep_repo import (
    IFsmDataSource, IVisitQueueRepo, IEnrichmentRepo, IBriefRepo, IDecomposeRepo
)
from app.infrastructure.local_embedder import get_local_embedding
from app.services.field_rep.fsm_sync_service import FSMSyncService
from app.services.field_rep.account_enrichment_service import AccountEnrichmentService
from app.services.field_rep.brief_formatter_service import BriefFormatterService
from app.services.field_rep.rep_intent_gateway import RepIntentGateway

class RepChatOrchestrator:
    """
    Conversational Co-Pilot Orchestrator for Internal Field Reps (FSM Embedded Bot).
    Supports BOTH quick-reply option chips AND direct free-text questions in EN/Tinglish:
    - Morning greeting + visit options
    - 30-second Glance Card retrieval by visit chip or client name
    - Direct product/slab/competitor Q&A without requiring a visit selection
    - 3-mode post-visit objection coaching via RepIntentGateway
    - Ad-hoc walk-in creation
    """
    def __init__(
        self,
        fsm_source: IFsmDataSource,
        queue_repo: IVisitQueueRepo,
        enrichment_repo: IEnrichmentRepo,
        brief_repo: IBriefRepo,
        decompose_repo: IDecomposeRepo,
    ):
        self.fsm_source = fsm_source
        self.queue_repo = queue_repo
        self.enrichment_repo = enrichment_repo
        self.brief_repo = brief_repo
        self.decompose_repo = decompose_repo

    async def start_chat(
        self,
        rep_user_id: uuid.UUID,
        rep_name: str,
        fsm_employee_id: Optional[uuid.UUID],
        tenant_id: uuid.UUID,
    ) -> Dict[str, Any]:
        sync_service = FSMSyncService(self.fsm_source, self.queue_repo)
        sync_payload = await sync_service.sync_morning_queue(
            rep_user_id=rep_user_id,
            rep_name=rep_name,
            fsm_employee_id=fsm_employee_id,
            tenant_id=tenant_id,
            is_demo_token=False,
        )

        quick_options: List[Dict[str, Any]] = []
        for v in sync_payload["visits"]:
            badge = f"[{v['priority_flag']}] " if v["priority_flag"] in ("URGENT", "HIGH") else ""
            quick_options.append({
                "id": f"VISIT:{v['queue_id']}",
                "label": f"{badge}{v['client_name']} ({v['target_type']})",
                "action": "SELECT_VISIT",
                "queue_id": v["queue_id"],
                "priority_flag": v["priority_flag"],
            })

        quick_options.extend([
            {
                "id": "ASK_SLAB_OR_PRODUCT",
                "label": "Ask Product Edge / Branch Slab",
                "action": "PROMPT_PRODUCT_QUERY",
            },
            {
                "id": "QUICK_WALKIN",
                "label": "+ Quick Walk-In Visit",
                "action": "PROMPT_WALKIN",
            },
        ])

        return {
            "shift_state": sync_payload["shift_state"],
            "visit_date": sync_payload["visit_date"],
            "greeting": sync_payload["greeting"],
            "visits": sync_payload["visits"],
            "quick_options": quick_options,
        }

    async def handle_message(
        self,
        rep_user_id: uuid.UUID,
        tenant_id: uuid.UUID,
        message: str,
        queue_id: Optional[str] = None,
        action: Optional[str] = None,
        selected_chips: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        clean_msg = (message or "").strip()
        lower_msg = clean_msg.lower()
        today = date.today()
        visits = await self.queue_repo.get_daily_queue(tenant_id, rep_user_id, today)

        # 1. Handle explicit Walk-In creation (e.g. "walk-in: KGH Clinic, CLINIC, ORCA_PROGEST_SR")
        if action == "CREATE_WALKIN" or lower_msg.startswith("walk-in:") or lower_msg.startswith("walkin:"):
            raw_spec = re.sub(r"(?i)^walk-?in:\s*", "", clean_msg).strip()
            parts = [p.strip() for p in raw_spec.split(",") if p.strip()]
            client_name = parts[0] if parts else "Walk-In Clinic"
            target_type = parts[1].upper() if len(parts) > 1 and parts[1].upper() in (
                "DOCTOR", "CHEMIST", "HOSPITAL", "CLINIC", "DIAGNOSTIC_LAB"
            ) else "CLINIC"
            product_code = parts[2].upper() if len(parts) > 2 else "ORCA_PROGEST_SR"

            sync_service = FSMSyncService(self.fsm_source, self.queue_repo)
            created = await sync_service.create_walkin_visit(
                tenant_id=tenant_id,
                rep_user_id=rep_user_id,
                client_name=client_name,
                target_type=target_type,
                our_product_code=product_code,
            )
            enrich_service = AccountEnrichmentService(
                self.fsm_source, self.queue_repo, self.enrichment_repo
            )
            await enrich_service.enrich_visit_queue_item(
                tenant_id=tenant_id,
                queue_id=uuid.UUID(created["queue_id"]),
                client_name=created["client_name"],
                target_type=created["target_type"],
                target_identifier=None,
                our_product_code=created["our_product_code"],
            )
            brief = await BriefFormatterService(
                self.queue_repo, self.enrichment_repo, self.brief_repo
            ).build_30s_brief(tenant_id, rep_user_id, uuid.UUID(created["queue_id"]))
            return self._brief_chat_response(brief, visits, prefix=f"Added walk-in for {created['client_name']}.")

        # 2. Detect if user selected a visit or asked for a brief by client name
        matched_visit = None
        if queue_id:
            matched_visit = next((v for v in visits if v["queue_id"] == queue_id), None)

        if not matched_visit or action == "SELECT_VISIT":
            name_matched = next(
                (v for v in visits if v["client_name"].lower() in lower_msg),
                None
            )
            if name_matched and (
                action == "SELECT_VISIT"
                or any(k in lower_msg for k in ("brief", "card", "visit", "prep", "start"))
                or clean_msg.lower() == name_matched["client_name"].lower()
            ):
                matched_visit = name_matched
                action = "SELECT_VISIT"

        if action == "SELECT_VISIT" and matched_visit:
            brief = await BriefFormatterService(
                self.queue_repo, self.enrichment_repo, self.brief_repo
            ).build_30s_brief(tenant_id, rep_user_id, uuid.UUID(matched_visit["queue_id"]))
            return self._brief_chat_response(brief, visits)

        # 3. Direct Question / Objection Handling
        # If an active queue_id is selected (or explicitly triggered via A/B), route through Component 4 RepIntentGateway
        if matched_visit and action in ("A", "B"):
            gateway = RepIntentGateway(self.queue_repo, self.brief_repo, self.decompose_repo)
            dec = await gateway.process_post_visit(
                tenant_id=tenant_id,
                rep_user_id=rep_user_id,
                queue_id=uuid.UUID(matched_visit["queue_id"]),
                action_trigger=action,
                raw_text=clean_msg,
                selected_chips=selected_chips or [],
            )
            return self._coach_chat_response(dec, matched_visit, visits)

        # If rep typed a free-text question while a visit is active, OR without selecting a visit
        # Check if it's a direct product/slab question or behavioral objection
        target_visit = matched_visit
        if not target_visit and visits:
            # Infer product/target_type from message keywords if no visit is currently selected
            inferred_prod = "BABY_IVF_REFERRAL" if any(k in lower_msg for k in ("ivf", "iui", "fertility", "baby", "vijaya")) else "ORCA_PROGEST_SR"
            inferred_target = (
                "CHEMIST" if any(k in lower_msg for k in ("chemist", "medplus", "pharmacy", "stock", "strips"))
                else "DIAGNOSTIC_LAB" if any(k in lower_msg for k in ("lab", "diagnostic", "vijaya"))
                else "CLINIC" if "clinic" in lower_msg
                else "HOSPITAL"
            )
            return await self._answer_standalone_question(
                tenant_id=tenant_id,
                rep_user_id=rep_user_id,
                raw_text=clean_msg,
                selected_chips=selected_chips or [],
                our_product_code=inferred_prod,
                target_type=inferred_target,
                visits=visits,
            )

        if target_visit:
            # Route free-text question/objection against the active visit using Component 4!
            trigger = "B" if any(w in lower_msg for w in ("reject", "refus", "stick", "trust", "ekkuva", "nausea", "lose", "margin")) else "A"
            gateway = RepIntentGateway(self.queue_repo, self.brief_repo, self.decompose_repo)
            dec = await gateway.process_post_visit(
                tenant_id=tenant_id,
                rep_user_id=rep_user_id,
                queue_id=uuid.UUID(target_visit["queue_id"]),
                action_trigger=trigger,
                raw_text=clean_msg,
                selected_chips=selected_chips or [],
            )
            return self._coach_chat_response(dec, target_visit, visits)

        return await self._answer_standalone_question(
            tenant_id=tenant_id,
            rep_user_id=rep_user_id,
            raw_text=clean_msg,
            selected_chips=selected_chips or [],
            our_product_code="ORCA_PROGEST_SR",
            target_type="HOSPITAL",
            visits=visits,
        )

    async def _answer_standalone_question(
        self,
        tenant_id: uuid.UUID,
        rep_user_id: uuid.UUID,
        raw_text: str,
        selected_chips: List[str],
        our_product_code: str,
        target_type: str,
        visits: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        normalized = RepIntentGateway._normalize_text(raw_text, selected_chips)
        mode = RepIntentGateway._classify_mode(normalized, "A")

        direct_answer = None
        adjusted_talk_track = None
        confidence = 1.0

        if mode in ("PRODUCT_ONLY", "BOTH"):
            comp = await self.brief_repo.get_competitor_by_product(tenant_id, our_product_code)
            slab = await self.brief_repo.get_branch_slab(tenant_id, our_product_code, target_type)
            if slab and slab.get("ptr_rate_inr") is not None:
                slab_summary = f"{slab['slab_label']}: ₹{slab['ptr_rate_inr']:.0f} PTR ({slab['bonus_scheme']})"
            elif slab and slab.get("bonus_scheme"):
                slab_summary = f"{slab['slab_label']}: {slab['bonus_scheme']}"
            else:
                slab_summary = "Standard branch co-management terms"

            direct_answer = {
                "clinical_fact": comp["our_product_edge"] if comp else "Verified clinical protocol supported.",
                "branch_slab": slab_summary,
                "visibility": slab["visibility"] if slab else "internal_only",
            }

        if mode in ("BEHAVIORAL_ONLY", "BOTH"):
            query_vec = await asyncio.to_thread(get_local_embedding, normalized or raw_text)
            playbook = await self.decompose_repo.match_playbook(
                tenant_id=tenant_id,
                our_product_code=our_product_code,
                target_type=target_type,
                query_vec=query_vec,
                normalized_text=normalized,
            )
            if playbook:
                confidence = float(playbook["similarity"])
                adjusted_talk_track = {
                    "what_went_wrong": playbook["pitch_flaw_diagnosis"],
                    "line_1_acknowledge": playbook["line_1_acknowledge"],
                    "line_2_reframe": playbook["line_2_reframe"],
                    "line_3_micro_close": playbook["line_3_micro_close"],
                }

        reply_parts = []
        if direct_answer:
            reply_parts.append(f"Clinical Edge: {direct_answer['clinical_fact']}")
        if adjusted_talk_track:
            reply_parts.append(f"Comeback: {adjusted_talk_track['line_1_acknowledge']} {adjusted_talk_track['line_2_reframe']} {adjusted_talk_track['line_3_micro_close']}")
        if not reply_parts:
            reply_parts.append("I checked your branch playbook—could you pick a client from today's list or mention the product/objection?")

        return {
            "response_type": "COACH_RESPONSE",
            "reply_message": " ".join(reply_parts),
            "active_queue_id": None,
            "brief_card": None,
            "coach_result": {
                "log_id": None,
                "detected_mode": mode,
                "match_confidence": confidence,
                "curator_status": "MAPPED" if confidence >= 0.72 else "PENDING_REVIEW",
                "direct_answer": direct_answer,
                "adjusted_talk_track": adjusted_talk_track,
            },
            "quick_options": [
                {
                    "id": f"VISIT:{v['queue_id']}",
                    "label": f"{v['client_name']} ({v['target_type']})",
                    "action": "SELECT_VISIT",
                    "queue_id": v["queue_id"],
                }
                for v in visits[:4]
            ],
        }

    @staticmethod
    def _brief_chat_response(
        brief: Dict[str, Any], visits: List[Dict[str, Any]], prefix: str = ""
    ) -> Dict[str, Any]:
        intro = f"{prefix} Here is your {brief['read_time_seconds']}-second glance card ({brief['word_count']} words) for {brief['client_name']}:".strip()
        return {
            "response_type": "BRIEF_CARD",
            "reply_message": intro,
            "active_queue_id": brief["queue_id"],
            "brief_card": brief,
            "coach_result": None,
            "quick_options": [
                {
                    "id": f"ACTION_A:{brief['queue_id']}",
                    "label": "A. Client Asked a Question",
                    "action": "PROMPT_ACTION_A",
                    "queue_id": brief["queue_id"],
                },
                {
                    "id": f"ACTION_B:{brief['queue_id']}",
                    "label": "B. Proposal Rejected / Objected",
                    "action": "PROMPT_ACTION_B",
                    "queue_id": brief["queue_id"],
                },
                {
                    "id": "SWITCH_VISIT",
                    "label": "Switch Client",
                    "action": "SHOW_VISITS",
                },
            ],
        }

    @staticmethod
    def _coach_chat_response(
        dec: Dict[str, Any], visit: Dict[str, Any], visits: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        mode = dec["detected_mode"]
        if mode == "PRODUCT_ONLY":
            reply = f"Here are the verified branch facts for {visit['client_name']}:"
        elif mode == "BEHAVIORAL_ONLY":
            reply = f"Here is why the pitch stalled at {visit['client_name']} and your 3-line comeback:"
        else:
            reply = f"Here are both your branch-approved facts and 3-line comeback for {visit['client_name']}:"

        return {
            "response_type": "COACH_RESPONSE",
            "reply_message": reply,
            "active_queue_id": visit["queue_id"],
            "brief_card": None,
            "coach_result": dec,
            "quick_options": [
                {
                    "id": f"ACTION_A:{visit['queue_id']}",
                    "label": "Ask Another Question",
                    "action": "PROMPT_ACTION_A",
                    "queue_id": visit["queue_id"],
                },
                {
                    "id": "SWITCH_VISIT",
                    "label": "Next Visit in Queue",
                    "action": "SHOW_VISITS",
                },
            ],
        }
