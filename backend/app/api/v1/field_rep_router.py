import logging
import uuid
from typing import List, Optional, Literal
from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import AsyncSessionLocal, get_db
from app.core.fsm_database import get_fsm_db
from app.api.dependencies import require_role
from app.domain.interfaces.authorizer import UserSecurityContext
from app.infrastructure.models.user_model import User
from app.infrastructure.repositories.field_rep_repo_impl import (
    FsmDataSourceImpl, VisitQueueRepoImpl, EnrichmentRepoImpl, BriefRepoImpl,
    DecomposeRepoImpl, PrivateCoachingRepoImpl
)
from app.services.field_rep.fsm_sync_service import FSMSyncService
from app.services.field_rep.account_enrichment_service import AccountEnrichmentService
from app.services.field_rep.brief_formatter_service import BriefFormatterService
from app.services.field_rep.rep_intent_gateway import RepIntentGateway
from app.services.field_rep.rep_chat_orchestrator import RepChatOrchestrator
from app.services.field_rep.private_coaching_service import PrivateCoachingService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/rep", tags=["Internal Field Rep (Components 1-5)"])
require_field_rep = require_role("INTERNAL_FIELD_REP")


async def _bind_pg_rep_rls(
    db: AsyncSession, tenant_id: uuid.UUID, user_id: Optional[uuid.UUID] = None
) -> None:
    """Bind transaction-local PostgreSQL tenant + rep user GUCs so Supabase RLS enforces branch & owner isolation."""
    if db.bind and db.bind.dialect.name == "postgresql":
        await db.execute(
            text(
                "SELECT set_config('app.current_tenant_id', :tid, true), "
                "set_config('app.current_user_id', :uid, true)"
            ),
            {"tid": str(tenant_id), "uid": str(user_id) if user_id else ""},
        )


async def require_branch_rep(
    context: UserSecurityContext = Depends(require_field_rep),
    db: AsyncSession = Depends(get_db),
) -> UserSecurityContext:
    if not context.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Rep must be bound to a branch tenant",
        )
    await _bind_pg_rep_rls(db, context.tenant_id, context.user_id)
    return context


def _enqueue_prewarm_tasks(
    background_tasks: BackgroundTasks,
    tenant_id: uuid.UUID,
    visits: List[dict],
) -> None:
    for visit in visits:
        if not visit.get("incumbent_product"):
            background_tasks.add_task(
                prewarm_component_2_account,
                tenant_id=tenant_id,
                queue_id=uuid.UUID(visit["queue_id"]),
                client_name=visit["client_name"],
                target_type=visit["target_type"],
                target_identifier=visit.get("fsm_target_identifier"),
                our_product_code=visit["our_product_code"],
            )

class WalkInVisitRequest(BaseModel):
    client_name: str
    target_type: Literal["DOCTOR", "HOSPITAL", "CLINIC", "CHEMIST", "DIAGNOSTIC_LAB"]
    our_product_code: str = "ORCA_PROGEST_SR"

class ManualIncumbentRequest(BaseModel):
    incumbent_product: str

class DecomposeRequest(BaseModel):
    queue_id: str
    action_trigger: Literal["A", "B"]
    raw_text: str
    selected_chips: Optional[List[str]] = None

class LogFeedbackRequest(BaseModel):
    rep_outcome_feedback: Literal["HELPFUL", "NEEDS_EDIT", "FOLLOWUP_BOOKED"]

class CheckinWebhookRequest(BaseModel):
    employee_id: str
    tenant_id: str
    work_date: str
    punch_in_time: str

class RepChatMessageRequest(BaseModel):
    message: str
    queue_id: Optional[str] = None
    action: Optional[str] = None  # SELECT_VISIT | A | B | CREATE_WALKIN
    selected_chips: Optional[List[str]] = None

class PrivateDebriefRequest(BaseModel):
    queue_id: str
    transcript_text: str
    duration_seconds: int = Field(default=0, ge=0)

async def prewarm_component_2_account(
    tenant_id: uuid.UUID,
    queue_id: uuid.UUID,
    client_name: str,
    target_type: str,
    target_identifier: Optional[str],
    our_product_code: str
) -> None:
    """Runs Component 2 pre-warming asynchronously in an isolated DB session."""
    try:
        async with AsyncSessionLocal() as bg_db:
            fsm_source = FsmDataSourceImpl(None)
            service = AccountEnrichmentService(
                fsm_source=fsm_source,
                queue_repo=VisitQueueRepoImpl(bg_db),
                enrichment_repo=EnrichmentRepoImpl(bg_db),
            )
            await service.enrich_visit_queue_item(
                tenant_id=tenant_id,
                queue_id=queue_id,
                client_name=client_name,
                target_type=target_type,
                target_identifier=target_identifier,
                our_product_code=our_product_code,
            )
            await bg_db.commit()
    except Exception as exc:
        logger.debug("Background enrichment pre-warm skipped: %s", exc)

@router.post("/morning-checkin/webhook")
async def morning_checkin_webhook(
    payload: CheckinWebhookRequest,
    background_tasks: BackgroundTasks,
    x_internal_service_key: Optional[str] = Header(default=None, alias="X-Internal-Service-Key"),
    db: AsyncSession = Depends(get_db),
    fsm_db: Optional[AsyncSession] = Depends(get_fsm_db),
):
    if x_internal_service_key != settings.INTERNAL_SYNC_SECRET:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid internal service key")

    try:
        emp_uuid = uuid.UUID(payload.employee_id)
        tid_uuid = uuid.UUID(payload.tenant_id)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid employee_id or tenant_id UUID")

    await _bind_pg_rep_rls(db, tid_uuid, None)
    stmt = select(User).where(
        User.fsm_employee_id == emp_uuid,
        User.tenant_id == tid_uuid,
        User.role == "INTERNAL_FIELD_REP",
        User.status == "ACTIVE",
    )
    rep_user = (await db.execute(stmt)).scalars().first()
    if not rep_user:
        return {
            "status": "ACCEPTED_UNMAPPED",
            "employee_id": payload.employee_id,
            "work_date": payload.work_date,
            "visit_count": 0,
        }

    sync_service = FSMSyncService(
        fsm_source=FsmDataSourceImpl(fsm_db),
        queue_repo=VisitQueueRepoImpl(db),
    )
    sync_payload = await sync_service.sync_morning_queue(
        rep_user_id=rep_user.user_id,
        rep_name=rep_user.full_name,
        fsm_employee_id=emp_uuid,
        tenant_id=tid_uuid,
        is_demo_token=False,
    )
    _enqueue_prewarm_tasks(background_tasks, tid_uuid, sync_payload["visits"])
    return {
        "status": "SYNCED",
        "employee_id": payload.employee_id,
        "work_date": payload.work_date,
        "shift_state": sync_payload["shift_state"],
        "visit_count": sync_payload["visit_count"],
    }

@router.post("/morning-checkin")
async def morning_checkin(
    background_tasks: BackgroundTasks,
    context: UserSecurityContext = Depends(require_branch_rep),
    db: AsyncSession = Depends(get_db),
    fsm_db: Optional[AsyncSession] = Depends(get_fsm_db),
):
    sync_service = FSMSyncService(
        fsm_source=FsmDataSourceImpl(fsm_db),
        queue_repo=VisitQueueRepoImpl(db),
    )
    payload = await sync_service.sync_morning_queue(
        rep_user_id=context.user_id,
        rep_name=context.full_name,
        fsm_employee_id=context.fsm_employee_id,
        tenant_id=context.tenant_id,
        is_demo_token=False,
    )
    _enqueue_prewarm_tasks(background_tasks, context.tenant_id, payload["visits"])
    return payload

@router.post("/walk-in-visit")
async def create_walkin_visit(
    request: WalkInVisitRequest,
    context: UserSecurityContext = Depends(require_branch_rep),
    db: AsyncSession = Depends(get_db),
    fsm_db: Optional[AsyncSession] = Depends(get_fsm_db),
):

    queue_repo = VisitQueueRepoImpl(db)
    fsm_source = FsmDataSourceImpl(fsm_db)
    sync_service = FSMSyncService(fsm_source=fsm_source, queue_repo=queue_repo)
    visit = await sync_service.create_walkin_visit(
        tenant_id=context.tenant_id,
        rep_user_id=context.user_id,
        client_name=request.client_name,
        target_type=request.target_type,
        our_product_code=request.our_product_code,
    )

    # Enrich immediately so 30s card has context right away
    enrich_service = AccountEnrichmentService(
        fsm_source=fsm_source,
        queue_repo=queue_repo,
        enrichment_repo=EnrichmentRepoImpl(db),
    )
    enrichment = await enrich_service.enrich_visit_queue_item(
        tenant_id=context.tenant_id,
        queue_id=uuid.UUID(visit["queue_id"]),
        client_name=visit["client_name"],
        target_type=visit["target_type"],
        target_identifier=None,
        our_product_code=visit["our_product_code"],
    )
    if enrichment.get("detected_incumbents"):
        visit["incumbent_product"] = enrichment["detected_incumbents"][0]
    return visit

@router.patch("/visit/{queue_id}/incumbent")
async def confirm_manual_incumbent(
    queue_id: str,
    request: ManualIncumbentRequest,
    context: UserSecurityContext = Depends(require_branch_rep),
    db: AsyncSession = Depends(get_db),
    fsm_db: Optional[AsyncSession] = Depends(get_fsm_db),
):
    enrich_service = AccountEnrichmentService(
        fsm_source=FsmDataSourceImpl(fsm_db),
        queue_repo=VisitQueueRepoImpl(db),
        enrichment_repo=EnrichmentRepoImpl(db),
    )
    try:
        return await enrich_service.confirm_manual_incumbent(
            tenant_id=context.tenant_id,
            rep_user_id=context.user_id,
            queue_id=uuid.UUID(queue_id),
            incumbent_name=request.incumbent_product,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

@router.patch("/visit/{queue_id}/complete")
async def mark_visit_completed(
    queue_id: str,
    context: UserSecurityContext = Depends(require_branch_rep),
    db: AsyncSession = Depends(get_db),
):
    """Mark a queued field visit as COMPLETED (preserved across idempotent FSM re-syncs)."""
    queue_repo = VisitQueueRepoImpl(db)
    qid = uuid.UUID(queue_id)
    row = await queue_repo.get_queue_item(qid, context.tenant_id, context.user_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Visit queue item not found for your branch.")
    await queue_repo.update_brief_status(qid, context.tenant_id, "COMPLETED")
    return {"queue_id": queue_id, "brief_status": "COMPLETED"}

@router.get("/brief/{queue_id}")
async def get_30s_brief(
    queue_id: str,
    context: UserSecurityContext = Depends(require_branch_rep),
    db: AsyncSession = Depends(get_db),
):
    formatter = BriefFormatterService(
        queue_repo=VisitQueueRepoImpl(db),
        enrichment_repo=EnrichmentRepoImpl(db),
        brief_repo=BriefRepoImpl(db),
    )
    return await formatter.build_30s_brief(
        tenant_id=context.tenant_id,
        rep_user_id=context.user_id,
        queue_id=uuid.UUID(queue_id),
    )

@router.get("/briefs/today")
async def get_today_pitch_deck(
    context: UserSecurityContext = Depends(require_branch_rep),
    db: AsyncSession = Depends(get_db),
    fsm_db: Optional[AsyncSession] = Depends(get_fsm_db),
):
    """Returns today's synced visits and all pre-formatted 30s Pitch Deck cards in one roundtrip."""

    sync_service = FSMSyncService(
        fsm_source=FsmDataSourceImpl(fsm_db),
        queue_repo=VisitQueueRepoImpl(db),
    )
    sync_payload = await sync_service.sync_morning_queue(
        rep_user_id=context.user_id,
        rep_name=context.full_name,
        fsm_employee_id=context.fsm_employee_id,
        tenant_id=context.tenant_id,
        is_demo_token=False,
    )

    formatter = BriefFormatterService(
        queue_repo=VisitQueueRepoImpl(db),
        enrichment_repo=EnrichmentRepoImpl(db),
        brief_repo=BriefRepoImpl(db),
    )
    cards = []
    for visit in sync_payload["visits"]:
        card = await formatter.build_30s_brief(
            tenant_id=context.tenant_id,
            rep_user_id=context.user_id,
            queue_id=uuid.UUID(visit["queue_id"]),
        )
        card["visit_order"] = visit["visit_order"]
        card["priority_flag"] = visit["priority_flag"]
        card["brief_status"] = visit["brief_status"]
        cards.append(card)

    return {
        "shift_state": sync_payload["shift_state"],
        "visit_date": sync_payload["visit_date"],
        "greeting": sync_payload["greeting"],
        "visits": sync_payload["visits"],
        "cards": cards,
    }

@router.post("/decompose")
async def decompose_post_visit(
    request: DecomposeRequest,
    context: UserSecurityContext = Depends(require_branch_rep),
    db: AsyncSession = Depends(get_db),
):
    gateway = RepIntentGateway(
        queue_repo=VisitQueueRepoImpl(db),
        brief_repo=BriefRepoImpl(db),
        decompose_repo=DecomposeRepoImpl(db),
    )
    return await gateway.process_post_visit(
        tenant_id=context.tenant_id,
        rep_user_id=context.user_id,
        queue_id=uuid.UUID(request.queue_id),
        action_trigger=request.action_trigger,
        raw_text=request.raw_text,
        selected_chips=request.selected_chips,
    )

@router.patch("/logs/{log_id}/feedback")
async def update_rejection_log_feedback(
    log_id: str,
    request: LogFeedbackRequest,
    context: UserSecurityContext = Depends(require_branch_rep),
    db: AsyncSession = Depends(get_db),
):
    gateway = RepIntentGateway(
        queue_repo=VisitQueueRepoImpl(db),
        brief_repo=BriefRepoImpl(db),
        decompose_repo=DecomposeRepoImpl(db),
    )
    return await gateway.record_outcome_feedback(
        tenant_id=context.tenant_id,
        rep_user_id=context.user_id,
        log_id=uuid.UUID(log_id),
        feedback=request.rep_outcome_feedback,
    )

@router.post("/chat/start")
async def rep_chat_start(
    context: UserSecurityContext = Depends(require_branch_rep),
    db: AsyncSession = Depends(get_db),
    fsm_db: Optional[AsyncSession] = Depends(get_fsm_db),
):
    orchestrator = RepChatOrchestrator(
        fsm_source=FsmDataSourceImpl(fsm_db),
        queue_repo=VisitQueueRepoImpl(db),
        enrichment_repo=EnrichmentRepoImpl(db),
        brief_repo=BriefRepoImpl(db),
        decompose_repo=DecomposeRepoImpl(db),
    )
    return await orchestrator.start_chat(
        rep_user_id=context.user_id,
        rep_name=context.full_name,
        fsm_employee_id=context.fsm_employee_id,
        tenant_id=context.tenant_id,
    )

@router.post("/chat")
async def rep_chat_message(
    request: RepChatMessageRequest,
    context: UserSecurityContext = Depends(require_branch_rep),
    db: AsyncSession = Depends(get_db),
    fsm_db: Optional[AsyncSession] = Depends(get_fsm_db),
):
    orchestrator = RepChatOrchestrator(
        fsm_source=FsmDataSourceImpl(fsm_db),
        queue_repo=VisitQueueRepoImpl(db),
        enrichment_repo=EnrichmentRepoImpl(db),
        brief_repo=BriefRepoImpl(db),
        decompose_repo=DecomposeRepoImpl(db),
    )
    return await orchestrator.handle_message(
        rep_user_id=context.user_id,
        tenant_id=context.tenant_id,
        message=request.message,
        queue_id=request.queue_id,
        action=request.action,
        selected_chips=request.selected_chips,
    )

@router.post("/private-debrief")
async def submit_private_debrief(
    request: PrivateDebriefRequest,
    context: UserSecurityContext = Depends(require_branch_rep),
    db: AsyncSession = Depends(get_db),
):
    """Component 5: Scores an ephemeral meeting transcript in RAM and stores rep-locked coaching takeaways only."""
    service = PrivateCoachingService(
        queue_repo=VisitQueueRepoImpl(db),
        brief_repo=BriefRepoImpl(db),
        coaching_repo=PrivateCoachingRepoImpl(db),
    )
    return await service.analyze_ephemeral_debrief(
        tenant_id=context.tenant_id,
        rep_user_id=context.user_id,
        queue_id=uuid.UUID(request.queue_id),
        transcript_text=request.transcript_text,
        duration_seconds=request.duration_seconds,
    )

@router.get("/private-debrief/{queue_id}")
async def get_private_debrief(
    queue_id: str,
    context: UserSecurityContext = Depends(require_branch_rep),
    db: AsyncSession = Depends(get_db),
):
    """Component 5: Returns the authenticated owner's private debrief or null if absent/owned by another rep."""
    service = PrivateCoachingService(
        queue_repo=VisitQueueRepoImpl(db),
        brief_repo=BriefRepoImpl(db),
        coaching_repo=PrivateCoachingRepoImpl(db),
    )
    debrief = await service.get_visit_debrief(
        tenant_id=context.tenant_id,
        rep_user_id=context.user_id,
        queue_id=uuid.UUID(queue_id),
    )
    return {"debrief": debrief}
