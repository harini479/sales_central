import uuid
from datetime import datetime
from sqlalchemy import Column, String, Boolean, DateTime, ForeignKey, CheckConstraint, Uuid
from app.core.database import Base

class User(Base):
    __tablename__ = "users"

    user_id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False)
    password_hash = Column(String, nullable=False)
    phone_e164 = Column(String(20), unique=True, nullable=True)
    full_name = Column(String(150), nullable=False)
    role = Column(String(30), nullable=False)
    tenant_id = Column(Uuid(as_uuid=True), ForeignKey("tenants.tenant_id"), nullable=True)
    fsm_employee_id = Column(Uuid(as_uuid=True), nullable=True)
    referral_slug = Column(String(50), unique=True, nullable=True)
    status = Column(String(20), nullable=False, default="ACTIVE")
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)

    __table_args__ = (
        CheckConstraint(
            "((role = 'INTERNAL_FIELD_REP' AND tenant_id IS NOT NULL) OR "
            "(role IN ('ADVISOR', 'INFLUENCER', 'CLINICAL_CURATOR') AND tenant_id IS NULL))",
            name="chk_role_tenant_binding"
        ),
    )

class Campaign(Base):
    __tablename__ = "campaigns"

    campaign_id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(Uuid(as_uuid=True), ForeignKey("tenants.tenant_id"), nullable=False)
    name = Column(String(150), nullable=False)
    specialization_code = Column(String(50), nullable=False)
    visibility_tier = Column(String(30), nullable=False, default="affiliate_public")
    is_active = Column(Boolean, nullable=False, default=True)

class AffiliateCampaignAccess(Base):
    __tablename__ = "affiliate_campaign_access"

    user_id = Column(Uuid(as_uuid=True), ForeignKey("users.user_id", ondelete="CASCADE"), primary_key=True)
    campaign_id = Column(Uuid(as_uuid=True), ForeignKey("campaigns.campaign_id", ondelete="CASCADE"), primary_key=True)
    status = Column(String(20), nullable=False, default="APPROVED")
    approved_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
