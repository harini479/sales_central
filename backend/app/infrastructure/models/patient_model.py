import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, ForeignKey, UniqueConstraint, Index, Uuid
from app.core.database import Base

class AdvisorPatient(Base):
    __tablename__ = "advisor_patients"

    patient_id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    advisor_user_id = Column(Uuid(as_uuid=True), ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    patient_name = Column(String(150), nullable=False)
    patient_phone_encrypted = Column(String, nullable=False)
    patient_phone_hash = Column(String(64), nullable=False)
    pincode = Column(String(10), nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("advisor_user_id", "patient_phone_hash", "patient_name", name="uq_advisor_patient_phone_name"),
        Index("idx_advisor_patients_lookup", "advisor_user_id", "patient_phone_hash"),
    )
