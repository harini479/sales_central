from typing import Protocol, Optional, List, Dict, Any
import uuid

class IUserRepo(Protocol):
    async def get_by_id(self, user_id: uuid.UUID) -> Optional[Any]:
        ...
    async def get_by_email(self, email: str) -> Optional[Any]:
        ...
    async def create(self, user_data: Dict[str, Any]) -> Any:
        ...

class ITenantRepo(Protocol):
    async def get_by_id(self, tenant_id: uuid.UUID) -> Optional[Any]:
        ...
    async def create(self, tenant_data: Dict[str, Any]) -> Any:
        ...

class IPatientRepo(Protocol):
    async def create_patient(
        self,
        advisor_user_id: uuid.UUID,
        patient_name: str,
        patient_phone_encrypted: str,
        patient_phone_hash: str,
        pincode: str
    ) -> Any:
        ...
    async def find_by_phone_hash(
        self,
        advisor_user_id: uuid.UUID,
        phone_hash: str
    ) -> List[Any]:
        ...
    async def get_by_id(self, patient_id: uuid.UUID) -> Optional[Any]:
        ...

class ISessionRepo(Protocol):
    async def create_session(
        self,
        advisor_user_id: uuid.UUID,
        entry_option: str,
        patient_id: Optional[uuid.UUID] = None,
        conversation_state: str = "AWAITING_NEW_PATIENT_INFO"
    ) -> Any:
        ...
    async def get_session(self, session_id: uuid.UUID) -> Optional[Any]:
        ...
    async def update_state(self, session_id: uuid.UUID, new_state: str, patient_id: Optional[uuid.UUID] = None) -> Any:
        ...
    async def get_latest_plan_by_patient(self, patient_id: uuid.UUID) -> Optional[Any]:
        ...
    async def save_feedback(
        self,
        case_session_id: uuid.UUID,
        advisor_user_id: uuid.UUID,
        recovery_status: str,
        discrepancy_notes: Optional[str] = None,
        service_feedback: Optional[str] = None
    ) -> Any:
        ...
