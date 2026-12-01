import uuid
from typing import Protocol, Optional, List, Dict, Any

class IConditionRepo(Protocol):
    async def match_condition(self, text: str, slots: Dict[str, Any]) -> Optional[Any]:
        ...
    async def get_by_id(self, condition_id: uuid.UUID) -> Optional[Any]:
        ...
    async def get_care_loop_steps(self, condition_id: uuid.UUID) -> List[Any]:
        ...

class IRagRepo(Protocol):
    async def retrieve_hierarchical_chunks(
        self,
        query: str,
        condition_id: Optional[uuid.UUID] = None,
        visibility_tier: str = "affiliate_public",
        min_similarity: float = 0.80
    ) -> List[Dict[str, Any]]:
        ...

class ISlabRepo(Protocol):
    async def get_slabs_for_condition(
        self,
        condition_id: uuid.UUID,
        visibility_tier: str = "affiliate_public"
    ) -> List[Dict[str, Any]]:
        ...
