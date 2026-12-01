from typing import Protocol, List, Optional
import uuid

class UserSecurityContext:
    def __init__(
        self,
        user_id: uuid.UUID,
        email: str,
        role: str,
        full_name: str,
        tenant_id: Optional[uuid.UUID],
        access_tiers: List[str],
        referral_slug: Optional[str] = None,
        approved_campaign_ids: Optional[List[uuid.UUID]] = None,
        fsm_employee_id: Optional[uuid.UUID] = None
    ):
        self.user_id = user_id
        self.email = email
        self.role = role
        self.full_name = full_name
        self.tenant_id = tenant_id
        self.access_tiers = access_tiers
        self.referral_slug = referral_slug
        self.approved_campaign_ids = approved_campaign_ids or []
        self.fsm_employee_id = fsm_employee_id

class ITenantAuthorizer(Protocol):
    async def resolve_context(self, user_id: uuid.UUID) -> UserSecurityContext:
        ...
