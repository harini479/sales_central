import uuid
from datetime import date
from typing import Optional, Dict, Any
from app.domain.interfaces.field_rep_repo import IFsmDataSource, IVisitQueueRepo

class FSMSyncService:
    """
    Component 1: Morning Check-In & Daily Visit Queue Sync.
    Connects to separate FSM DB via IFsmDataSource or falls back cleanly to DEMO_FALLBACK.
    """
    def __init__(self, fsm_source: IFsmDataSource, queue_repo: IVisitQueueRepo):
        self.fsm_source = fsm_source
        self.queue_repo = queue_repo

    async def sync_morning_queue(
        self,
        rep_user_id: uuid.UUID,
        rep_name: str,
        fsm_employee_id: Optional[uuid.UUID],
        tenant_id: uuid.UUID,
        is_demo_token: bool = False
    ) -> Dict[str, Any]:
        today = date.today()
        first_name = (rep_name or "Rep").split()[0]

        if is_demo_token:
            shift_state = "DEMO_FALLBACK"
            scheduled_rows = []
        else:
            shift_state = await self.fsm_source.get_attendance_state(
                employee_id=fsm_employee_id, tenant_id=tenant_id, work_date=today
            )
            scheduled_rows = await self.fsm_source.get_scheduled_visits(
                employee_id=fsm_employee_id, tenant_id=tenant_id, work_date=today
            )

        # Idempotent upsert into rep_daily_visit_queue (preserves COMPLETED / REJECTED_COUNTERED)
        for idx, row in enumerate(scheduled_rows, start=1):
            prio = row.get("task_priority", "NORMAL")
            priority_flag = prio if prio in ("HIGH", "URGENT") else "NORMAL"
            await self.queue_repo.upsert_scheduled_visit({
                "tenant_id": tenant_id,
                "rep_user_id": rep_user_id,
                "fsm_visit_id": row["fsm_visit_id"],
                "fsm_target_identifier": row.get("fsm_target_identifier"),
                "visit_date": today,
                "visit_order": idx,
                "priority_flag": priority_flag,
                "client_name": row["client_name"],
                "target_type": row["target_type"],
                "lead_stage": row.get("lead_stage", "NEW"),
                "our_product_code": row.get("our_product_code", "ORCA_PROGEST_SR"),
            })

        visits = await self.queue_repo.get_daily_queue(
            tenant_id=tenant_id, rep_user_id=rep_user_id, visit_date=today
        )
        if shift_state == "DEMO_FALLBACK" and not visits:
            rolled = await self.queue_repo.rollover_demo_visits_to_date(
                tenant_id=tenant_id, rep_user_id=rep_user_id, target_date=today
            )
            if rolled > 0:
                visits = await self.queue_repo.get_daily_queue(
                    tenant_id=tenant_id, rep_user_id=rep_user_id, visit_date=today
                )

        if shift_state == "NOT_PUNCHED_IN":
            greeting = (
                f"Hey {first_name}, punch in on FSM to start your shift "
                f"({len(visits)} scheduled visits previewed below)."
            )
        elif shift_state == "SHIFT_COMPLETED":
            greeting = (
                f"Shift completed for {today}. Reviewing {len(visits)} logged visits."
            )
        elif visits:
            greeting = (
                f"Hey {first_name}, your strategy briefs for today's {len(visits)} "
                f"visits are ready. Which client are you visiting first?"
            )
        else:
            greeting = (
                "No pre-scheduled FSM visits found for today. Tap 'Quick Walk-In' to build a brief."
            )

        return {
            "shift_state": shift_state,
            "visit_date": str(today),
            "visit_count": len(visits),
            "greeting": greeting,
            "visits": visits,
        }

    async def create_walkin_visit(
        self,
        tenant_id: uuid.UUID,
        rep_user_id: uuid.UUID,
        client_name: str,
        target_type: str,
        our_product_code: str
    ) -> Dict[str, Any]:
        return await self.queue_repo.create_walkin_visit(
            tenant_id=tenant_id,
            rep_user_id=rep_user_id,
            client_name=client_name,
            target_type=target_type,
            our_product_code=our_product_code,
            visit_date=date.today(),
        )
