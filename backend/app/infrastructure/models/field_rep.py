import uuid
from datetime import datetime, date, timedelta
from sqlalchemy import (
    Column, String, Boolean, Integer, Numeric, Date, DateTime, ForeignKey,
    Text, Uuid, JSON, UniqueConstraint, CheckConstraint, Index
)
from sqlalchemy.dialects.postgresql import ARRAY
from app.core.database import Base

class RepDailyVisitQueue(Base):
    __tablename__ = "rep_daily_visit_queue"

    queue_id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(Uuid(as_uuid=True), ForeignKey("tenants.tenant_id", ondelete="CASCADE"), nullable=False)
    rep_user_id = Column(Uuid(as_uuid=True), ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    fsm_visit_id = Column(Uuid(as_uuid=True), unique=True, nullable=True)
    fsm_target_identifier = Column(String(100), nullable=True)
    visit_date = Column(Date, nullable=False, default=date.today)
    visit_order = Column(Integer, nullable=False, default=1)
    priority_flag = Column(String(20), nullable=False, default="NORMAL")
    client_name = Column(String(200), nullable=False)
    target_type = Column(String(50), nullable=False)
    lead_stage = Column(String(40), nullable=False, default="NEW")
    our_product_code = Column(String(80), nullable=False)
    incumbent_product = Column(String(150), nullable=True)
    brief_status = Column(String(25), nullable=False, default="READY")
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    __table_args__ = (
        CheckConstraint("priority_flag IN ('NORMAL', 'HIGH', 'URGENT')", name="chk_rep_queue_priority"),
        CheckConstraint("target_type IN ('DOCTOR', 'CHEMIST', 'HOSPITAL', 'CLINIC', 'DIAGNOSTIC_LAB')", name="chk_rep_queue_target_type"),
        CheckConstraint("brief_status IN ('READY', 'ACTIVE', 'COMPLETED', 'REJECTED_COUNTERED')", name="chk_rep_queue_brief_status"),
        Index("idx_rep_queue_tenant_rep_date", "tenant_id", "rep_user_id", "visit_date", "visit_order"),
    )

class PharmaCompetitorDrug(Base):
    __tablename__ = "pharma_competitor_drugs"

    incumbent_id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(Uuid(as_uuid=True), ForeignKey("tenants.tenant_id", ondelete="CASCADE"), nullable=False)
    disease_indication = Column(String(150), nullable=False)
    incumbent_name = Column(String(150), nullable=False)
    alias_keywords = Column(ARRAY(Text).with_variant(JSON(), "sqlite"), nullable=False, default=list)
    known_drawbacks = Column(ARRAY(Text).with_variant(JSON(), "sqlite"), nullable=False, default=list)
    our_product_code = Column(String(80), nullable=False)
    our_product_edge = Column(Text, nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)

class EnrichedB2BAccount(Base):
    __tablename__ = "enriched_b2b_accounts"

    account_id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(Uuid(as_uuid=True), ForeignKey("tenants.tenant_id", ondelete="CASCADE"), nullable=False)
    fsm_target_identifier = Column(String(100), nullable=True)
    client_name = Column(String(200), nullable=False)
    target_type = Column(String(50), nullable=False)
    website_url = Column(Text, nullable=True)
    detected_specialties = Column(ARRAY(Text).with_variant(JSON(), "sqlite"), nullable=False, default=list)
    detected_incumbents = Column(ARRAY(Text).with_variant(JSON(), "sqlite"), nullable=False, default=list)
    last_visit_summary = Column(Text, nullable=True)
    visit_history_count = Column(Integer, nullable=False, default=0)
    enrichment_source = Column(String(30), nullable=False)
    scraped_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    expires_at = Column(DateTime(timezone=True), default=lambda: datetime.utcnow() + timedelta(days=30), nullable=False)

    __table_args__ = (
        UniqueConstraint("tenant_id", "client_name", "target_type", name="uq_enriched_b2b_tenant_client_type"),
        CheckConstraint("target_type IN ('DOCTOR', 'CHEMIST', 'HOSPITAL', 'CLINIC', 'DIAGNOSTIC_LAB')", name="chk_enriched_target_type"),
        CheckConstraint("enrichment_source IN ('CACHE', 'WEB_AND_FSM', 'FSM_ONLY', 'MANUAL_FALLBACK')", name="chk_enrichment_source"),
    )

class RepCommercialSlab(Base):
    __tablename__ = "rep_commercial_slabs"

    slab_id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(Uuid(as_uuid=True), ForeignKey("tenants.tenant_id", ondelete="CASCADE"), nullable=False)
    our_product_code = Column(String(80), nullable=False)
    target_type = Column(String(50), nullable=False)
    slab_label = Column(String(120), nullable=False)
    ptr_rate_inr = Column(Numeric(10, 2), nullable=True)
    bonus_scheme = Column(String(120), nullable=True)
    visibility = Column(String(25), nullable=False, default="internal_only")
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("tenant_id", "our_product_code", "target_type", name="uq_rep_slab_tenant_prod_target"),
        CheckConstraint("visibility IN ('internal_only', 'shareable')", name="chk_rep_slab_visibility"),
    )

class PreCallCardTemplate(Base):
    __tablename__ = "pre_call_card_templates"

    template_id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(Uuid(as_uuid=True), ForeignKey("tenants.tenant_id", ondelete="CASCADE"), nullable=False)
    our_product_code = Column(String(80), nullable=False)
    target_type = Column(String(50), nullable=False)
    lead_stage = Column(String(40), nullable=False, default="NEW")
    behavior_cue = Column(String(160), nullable=False)
    opener_template = Column(Text, nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("tenant_id", "our_product_code", "target_type", "lead_stage", name="uq_template_tenant_prod_target_stage"),
    )

class ProductDisplacementPlaybook(Base):
    __tablename__ = "product_displacement_playbooks"

    playbook_id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(Uuid(as_uuid=True), ForeignKey("tenants.tenant_id", ondelete="CASCADE"), nullable=False)
    our_product_code = Column(String(80), nullable=False)
    target_type = Column(String(50), nullable=False)
    objection_category = Column(String(60), nullable=False)
    trigger_keywords = Column(ARRAY(Text).with_variant(JSON(), "sqlite"), nullable=False, default=list)
    pitch_flaw_diagnosis = Column(Text, nullable=False)
    line_1_acknowledge = Column(Text, nullable=False)
    line_2_reframe = Column(Text, nullable=False)
    line_3_micro_close = Column(Text, nullable=False)
    embedding = Column(Text().with_variant(JSON(), "sqlite"), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)

class RepRejectionLog(Base):
    __tablename__ = "rep_rejection_logs"

    log_id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(Uuid(as_uuid=True), ForeignKey("tenants.tenant_id", ondelete="CASCADE"), nullable=False)
    rep_user_id = Column(Uuid(as_uuid=True), ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    queue_id = Column(Uuid(as_uuid=True), ForeignKey("rep_daily_visit_queue.queue_id", ondelete="SET NULL"), nullable=True)
    fsm_visit_id = Column(Uuid(as_uuid=True), nullable=True)
    our_product_code = Column(String(80), nullable=False)
    target_type = Column(String(50), nullable=False)
    action_trigger = Column(String(10), nullable=False)
    detected_mode = Column(String(25), nullable=False)
    raw_input_text = Column(Text, nullable=False)
    matched_playbook_id = Column(Uuid(as_uuid=True), ForeignKey("product_displacement_playbooks.playbook_id"), nullable=True)
    match_confidence = Column(Numeric(4, 3), nullable=False, default=1.000)
    curator_status = Column(String(25), nullable=False, default="MAPPED")
    rep_outcome_feedback = Column(String(25), nullable=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)

    __table_args__ = (
        CheckConstraint("action_trigger IN ('A', 'B')", name="chk_rep_log_action_trigger"),
        CheckConstraint("detected_mode IN ('PRODUCT_ONLY', 'BEHAVIORAL_ONLY', 'BOTH')", name="chk_rep_log_mode"),
        CheckConstraint("curator_status IN ('MAPPED', 'PENDING_REVIEW', 'APPROVED_ADDED')", name="chk_rep_log_curator_status"),
    )


class RepPrivateCoachingNote(Base):
    __tablename__ = "rep_private_coaching_notes"

    coaching_id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(Uuid(as_uuid=True), ForeignKey("tenants.tenant_id", ondelete="CASCADE"), nullable=False)
    rep_user_id = Column(Uuid(as_uuid=True), ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    queue_id = Column(Uuid(as_uuid=True), ForeignKey("rep_daily_visit_queue.queue_id", ondelete="SET NULL"), nullable=True)
    client_name = Column(String(200), nullable=False)
    our_product_code = Column(String(80), nullable=False)
    duration_seconds = Column(Integer, nullable=False, default=0)
    coverage_score = Column(Numeric(4, 3), nullable=False, default=0.000)
    what_went_well = Column(Text, nullable=False, default="[]")
    missed_brief_points = Column(Text, nullable=False, default="[]")
    personal_improvement_tip = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)

    __table_args__ = (
        CheckConstraint("duration_seconds >= 0", name="chk_private_coaching_duration"),
        Index("idx_private_coaching_rep_date", "tenant_id", "rep_user_id", "created_at"),
    )
