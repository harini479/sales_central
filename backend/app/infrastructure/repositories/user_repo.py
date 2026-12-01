import uuid
from typing import Optional, Dict, Any, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.infrastructure.models.user_model import User, Campaign, AffiliateCampaignAccess
from app.infrastructure.models.tenant_model import Tenant
from app.domain.interfaces.repositories import IUserRepo, ITenantRepo

class UserRepo(IUserRepo):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_id(self, user_id: uuid.UUID) -> Optional[User]:
        stmt = select(User).where(User.user_id == user_id)
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def get_by_email(self, email: str) -> Optional[User]:
        stmt = select(User).where(User.email == email.strip().lower())
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def create(self, user_data: Dict[str, Any]) -> User:
        user = User(**user_data)
        self.session.add(user)
        await self.session.flush()
        return user

    async def get_approved_campaigns(self, user_id: uuid.UUID) -> List[uuid.UUID]:
        stmt = select(AffiliateCampaignAccess.campaign_id).where(
            AffiliateCampaignAccess.user_id == user_id,
            AffiliateCampaignAccess.status == "APPROVED"
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

class TenantRepo(ITenantRepo):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_id(self, tenant_id: uuid.UUID) -> Optional[Tenant]:
        stmt = select(Tenant).where(Tenant.tenant_id == tenant_id)
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def create(self, tenant_data: Dict[str, Any]) -> Tenant:
        tenant = Tenant(**tenant_data)
        self.session.add(tenant)
        await self.session.flush()
        return tenant
