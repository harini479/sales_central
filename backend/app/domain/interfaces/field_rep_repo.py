from typing import Protocol, Optional, List, Dict, Any
from datetime import date
import uuid

class IFsmDataSource(Protocol):
    """Abstraction over separate FSM database (`fsm_app`) or DEMO_FALLBACK."""
    async def get_attendance_state(
        self, employee_id: Optional[uuid.UUID], tenant_id: uuid.UUID, work_date: date
    ) -> str:
        ...

    async def get_scheduled_visits(
        self, employee_id: Optional[uuid.UUID], tenant_id: uuid.UUID, work_date: date
    ) -> List[Dict[str, Any]]:
        ...

    async def get_past_completed_visits(
        self, tenant_id: uuid.UUID, target_identifier: Optional[str], client_name: str, limit: int = 5
    ) -> List[Dict[str, Any]]:
        ...

class IVisitQueueRepo(Protocol):
    async def upsert_scheduled_visit(self, visit_data: Dict[str, Any]) -> None:
        ...

    async def create_walkin_visit(
        self,
        tenant_id: uuid.UUID,
        rep_user_id: uuid.UUID,
        client_name: str,
        target_type: str,
        our_product_code: str,
        visit_date: date
    ) -> Dict[str, Any]:
        ...

    async def get_daily_queue(
        self, tenant_id: uuid.UUID, rep_user_id: uuid.UUID, visit_date: date
    ) -> List[Dict[str, Any]]:
        ...

    async def get_queue_item(
        self, queue_id: uuid.UUID, tenant_id: uuid.UUID, rep_user_id: uuid.UUID
    ) -> Optional[Dict[str, Any]]:
        ...

    async def update_incumbent_product(
        self, queue_id: uuid.UUID, tenant_id: uuid.UUID, incumbent_name: Optional[str]
    ) -> None:
        ...

    async def update_brief_status(
        self, queue_id: uuid.UUID, tenant_id: uuid.UUID, brief_status: str
    ) -> None:
        ...

    async def rollover_demo_visits_to_date(
        self, tenant_id: uuid.UUID, rep_user_id: uuid.UUID, target_date: date
    ) -> int:
        ...

class IEnrichmentRepo(Protocol):
    async def get_cached_account(
        self, tenant_id: uuid.UUID, client_name: str, target_type: str
    ) -> Optional[Dict[str, Any]]:
        ...

    async def get_competitor_signatures(self, tenant_id: uuid.UUID) -> List[Dict[str, Any]]:
        ...

    async def upsert_enriched_account(self, data: Dict[str, Any]) -> None:
        ...

class IBriefRepo(Protocol):
    async def get_competitor_by_product(
        self, tenant_id: uuid.UUID, our_product_code: str
    ) -> Optional[Dict[str, Any]]:
        ...

    async def get_card_template(
        self, tenant_id: uuid.UUID, our_product_code: str, target_type: str, lead_stage: str
    ) -> Optional[Dict[str, Any]]:
        ...

    async def get_branch_slab(
        self, tenant_id: uuid.UUID, our_product_code: str, target_type: str
    ) -> Optional[Dict[str, Any]]:
        ...

class IDecomposeRepo(Protocol):
    async def match_playbook(
        self, tenant_id: uuid.UUID, our_product_code: str, target_type: str, query_vec: List[float], normalized_text: str
    ) -> Optional[Dict[str, Any]]:
        ...

    async def create_rejection_log(self, log_data: Dict[str, Any]) -> str:
        ...

    async def update_log_feedback(
        self, log_id: uuid.UUID, tenant_id: uuid.UUID, rep_user_id: uuid.UUID, feedback: str
    ) -> bool:
        ...


class IPrivateCoachingRepo(Protocol):
    async def save_private_note(self, note_data: Dict[str, Any]) -> Dict[str, Any]:
        ...

    async def get_latest_note_for_visit(
        self, tenant_id: uuid.UUID, rep_user_id: uuid.UUID, queue_id: uuid.UUID
    ) -> Optional[Dict[str, Any]]:
        ...
