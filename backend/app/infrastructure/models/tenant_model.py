import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, Uuid
from app.core.database import Base

class Tenant(Base):
    __tablename__ = "tenants"

    tenant_id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_name = Column(String(150), nullable=False)
    branch_name = Column(String(150), nullable=False)
    city = Column(String(100), nullable=False)
    status = Column(String(20), nullable=False, default="ACTIVE")
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
