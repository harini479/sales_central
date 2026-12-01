import uuid
from typing import Optional
from app.domain.interfaces.authorizer import ITenantAuthorizer, UserSecurityContext
from app.infrastructure.repositories.user_repo import UserRepo
from app.domain.exceptions import AuthenticationError, AuthorizationError

class TenantGateway(ITenantAuthorizer):
    """
    Authoritative server-side policy enforcement middleware.
    Never trusts client-supplied tenant_id or role in request payloads.
    Loads profile directly from DB to enforce branch isolation & access tier locks.
    """
    def __init__(self, user_repo: UserRepo):
        self.user_repo = user_repo

    async def resolve_context(self, user_id: uuid.UUID) -> UserSecurityContext:
        user = await self.user_repo.get_by_id(user_id)
        if not user or user.status != "ACTIVE":
            raise AuthenticationError("User is inactive or not found")

        role = user.role
        if role == "INTERNAL_FIELD_REP":
            if not user.tenant_id:
                raise AuthorizationError("Internal rep must be bound to a tenant/branch")
            # Enforce internal rep branch isolation
            locked_tenant_id = user.tenant_id
            access_tiers = ["internal_only", "affiliate_public"]
            referral_slug = None
            approved_campaign_ids = []
        elif role in ("ADVISOR", "INFLUENCER"):
            locked_tenant_id = None
            access_tiers = ["affiliate_public"]
            referral_slug = user.referral_slug
            approved_campaign_ids = await self.user_repo.get_approved_campaigns(user.user_id)
        elif role == "CLINICAL_CURATOR":
            locked_tenant_id = None
            access_tiers = ["curator_admin"]
            referral_slug = None
            approved_campaign_ids = []
        else:
            raise AuthorizationError(f"Unknown or unsupported role: {role}")

        return UserSecurityContext(
            user_id=user.user_id,
            email=user.email,
            role=user.role,
            full_name=user.full_name,
            tenant_id=locked_tenant_id,
            access_tiers=access_tiers,
            referral_slug=referral_slug,
            approved_campaign_ids=approved_campaign_ids,
            fsm_employee_id=getattr(user, "fsm_employee_id", None)
        )
