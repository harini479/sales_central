import uuid
from typing import Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.api.dependencies import get_current_user_context, get_session_repo
from app.domain.interfaces.authorizer import UserSecurityContext
from app.infrastructure.repositories.session_repo import SessionRepo
from app.infrastructure.repositories.knowledge_repo_impl import ConditionRepoImpl, RagRepoImpl, SlabRepoImpl
from app.infrastructure.models.session_model import CaseTreatmentPlan
from app.services.condition_engine.red_flag_guard import RedFlagGuard
from app.services.condition_engine.slot_extractor import SlotExtractor
from app.services.condition_engine.question_policy import QuestionPolicy
from app.services.condition_engine.protocol_synthesizer import ProtocolSynthesizer

router = APIRouter(prefix="/chat/condition", tags=["Slice 2: Clinical Clarifier & Knowledge Engine"])

class ConditionQueryRequest(BaseModel):
    session_id: str
    message: str
    language: Optional[str] = "EN"  # EN or TINGLISH

class ConditionQueryResponse(BaseModel):
    session_id: str
    action: str  # RED_FLAG_EMERGENCY, ASK_QUESTION, LOCK_AND_PROCEED
    reply_message: str
    current_slots: Dict[str, Any]
    questions_asked: int
    direct_answer: Optional[Dict[str, Any]] = None
    field_talk_track: Optional[str] = None
    talk_track_bundle: Optional[Dict[str, Any]] = None
    alert_card: Optional[Dict[str, Any]] = None

@router.post("", response_model=ConditionQueryResponse)
async def process_condition_query(
    request: ConditionQueryRequest,
    context: UserSecurityContext = Depends(get_current_user_context),
    session_repo: SessionRepo = Depends(get_session_repo),
    db: AsyncSession = Depends(get_db)
):
    session_id = uuid.UUID(request.session_id)
    case_session = await session_repo.get_session(session_id)
    if not case_session or case_session.advisor_user_id != context.user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case session not found or unauthorized")

    # 1. Red-Flag Emergency Guard (<5ms scan)
    emergency_alert = RedFlagGuard.check_red_flags(request.message)
    if emergency_alert:
        return ConditionQueryResponse(
            session_id=str(session_id),
            action="RED_FLAG_EMERGENCY",
            reply_message=emergency_alert["message"],
            current_slots=case_session.intake_slots or {},
            questions_asked=case_session.questions_asked,
            alert_card=emergency_alert
        )

    # 2. Extract Slots
    current_slots = dict(case_session.intake_slots or {})
    extraction_result = SlotExtractor.extract_slots(request.message, current_slots)
    updated_slots = extraction_result["slots"]
    is_unknown = extraction_result["is_unknown"]

    consecutive_unknowns = (case_session.consecutive_unknowns + 1) if is_unknown else 0
    case_session.consecutive_unknowns = consecutive_unknowns

    prior_ctx = updated_slots.get("prior_hospital_context")
    if isinstance(prior_ctx, dict):
        case_session.previous_hospital_name = prior_ctx.get("previous_hospital_name")
        case_session.switch_reason = prior_ctx.get("switch_reason")

    case_session.intake_slots = updated_slots
    case_session.input_language = (request.language or "EN").upper()

    # 3. Deterministic Question Policy
    policy_eval = QuestionPolicy.evaluate(
        slots=updated_slots,
        questions_asked=case_session.questions_asked,
        consecutive_unknowns=consecutive_unknowns,
        language=case_session.input_language
    )

    if policy_eval["action"] == "ASK_QUESTION":
        case_session.questions_asked += 1
        await db.flush()
        return ConditionQueryResponse(
            session_id=str(session_id),
            action="ASK_QUESTION",
            reply_message=policy_eval["next_question"],
            current_slots=updated_slots,
            questions_asked=case_session.questions_asked
        )

    # 4. Lock & Proceed -> Parallel Synthesis (EXC-001)
    cond_repo = ConditionRepoImpl(db)
    rag_repo = RagRepoImpl(db)
    slab_repo = SlabRepoImpl(db)
    synthesizer = ProtocolSynthesizer(cond_repo, rag_repo, slab_repo)

    visibility_tier = "affiliate_public"
    synthesis = await synthesizer.synthesize(
        user_query=request.message,
        slots=updated_slots,
        visibility_tier=visibility_tier,
        language=case_session.input_language
    )

    condition_uuid = synthesis.get("condition_id") or uuid.uuid4()
    case_session.resolved_condition_id = condition_uuid
    case_session.conversation_state = "ACTIVE_GUIDANCE"

    # Persist v1 snapshot in case_treatment_plans
    plan_v1 = CaseTreatmentPlan(
        case_session_id=case_session.session_id,
        condition_id=condition_uuid,
        direct_answer_json=synthesis["direct_answer"],
        talk_track_json=synthesis["talk_track_bundle"],
        routed_providers_json={},
        is_overridden_by_rx=False,
        version=1
    )
    db.add(plan_v1)
    await db.flush()

    return ConditionQueryResponse(
        session_id=str(session_id),
        action="LOCK_AND_PROCEED",
        reply_message=synthesis["field_talk_track"],
        current_slots=updated_slots,
        questions_asked=case_session.questions_asked,
        direct_answer=synthesis["direct_answer"],
        field_talk_track=synthesis["field_talk_track"],
        talk_track_bundle=synthesis["talk_track_bundle"]
    )
