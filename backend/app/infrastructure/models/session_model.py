import uuid
from datetime import datetime
from sqlalchemy import Column, String, Boolean, Integer, DateTime, ForeignKey, Text, Uuid, JSON, CheckConstraint
from app.core.database import Base

class CaseSession(Base):
    __tablename__ = "case_sessions"

    session_id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    advisor_user_id = Column(Uuid(as_uuid=True), ForeignKey("users.user_id"), nullable=False)
    patient_id = Column(Uuid(as_uuid=True), ForeignKey("advisor_patients.patient_id"), nullable=True)
    campaign_id = Column(Uuid(as_uuid=True), ForeignKey("campaigns.campaign_id"), nullable=True)
    entry_option = Column(String(30), nullable=False)
    conversation_state = Column(String(40), nullable=False, default="AWAITING_NEW_PATIENT_INFO")
    resolved_condition_id = Column(Uuid(as_uuid=True), nullable=True)
    input_language = Column(String(15), default="EN")
    
    # Slice 2 State Machine Fields
    questions_asked = Column(Integer, nullable=False, default=0)
    consecutive_unknowns = Column(Integer, nullable=False, default=0)
    previous_hospital_name = Column(String(150), nullable=True)
    switch_reason = Column(String(100), nullable=True)
    intake_slots = Column(JSON, nullable=False, default=lambda: {
        "primary_complaint": None,
        "symptom_location": None,
        "associated_symptoms": None,
        "duration_and_stage": None,
        "patient_age_band": None,
        "prior_rx_status": None,
        "prior_hospital_context": None
    })

    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    __table_args__ = (
        CheckConstraint("questions_asked <= 7", name="chk_questions_asked_cap"),
    )

class CaseTreatmentPlan(Base):
    __tablename__ = "case_treatment_plans"

    plan_snapshot_id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_session_id = Column(Uuid(as_uuid=True), ForeignKey("case_sessions.session_id", ondelete="CASCADE"), nullable=False)
    condition_id = Column(Uuid(as_uuid=True), nullable=False)
    direct_answer_json = Column(JSON, nullable=False)
    talk_track_json = Column(JSON, nullable=True)
    routed_providers_json = Column(JSON, nullable=False)
    is_overridden_by_rx = Column(Boolean, nullable=False, default=False)
    version = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)

class OutcomeFeedbackLog(Base):
    __tablename__ = "outcome_feedback_logs"

    feedback_id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_session_id = Column(Uuid(as_uuid=True), ForeignKey("case_sessions.session_id"), nullable=False)
    advisor_user_id = Column(Uuid(as_uuid=True), ForeignKey("users.user_id"), nullable=False)
    recovery_status = Column(String(50), nullable=False)
    prescription_discrepancy_notes = Column(Text, nullable=True)
    service_feedback = Column(Text, nullable=True)
    review_status = Column(String(20), nullable=False, default="PENDING_CURATOR")
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
