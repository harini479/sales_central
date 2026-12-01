import uuid
from typing import Protocol, Optional, List, Dict, Any

class IProviderRepo(Protocol):
    async def get_verified_providers(
        self,
        pincode: str,
        specialization_code: str,
        exclude_hospital_name: Optional[str] = None
    ) -> List[Any]:
        ...
    async def get_by_id(self, provider_id: uuid.UUID) -> Optional[Any]:
        ...

class ITestCatalogRepo(Protocol):
    async def get_tests_by_codes(self, codes: List[str]) -> List[Any]:
        ...
    async def resolve_canonical_tests(self, test_names: List[str]) -> Dict[str, Any]:
        ...
    async def get_capabilities_for_tests(self, test_ids: List[uuid.UUID], candidate_provider_ids: List[uuid.UUID]) -> List[Any]:
        ...

class IRxRepo(Protocol):
    async def save_override_and_bundle(
        self,
        case_session_id: uuid.UUID,
        advisor_user_id: uuid.UUID,
        prescribed_test_ids: List[str],
        unmapped_test_notes: List[str],
        exact_brand_medicines: List[Dict[str, str]],
        routing_mode: str,
        physical_lab_id: Optional[uuid.UUID],
        home_collection_lab_id: Optional[uuid.UUID],
        total_walk_in_cost: float,
        total_affiliate_cost: float,
        net_patient_savings: float
    ) -> Any:
        ...
