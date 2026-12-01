import uuid
from datetime import datetime
from sqlalchemy import Column, String, Boolean, Integer, Numeric, DateTime, ForeignKey, Text, Uuid, JSON, UniqueConstraint, CheckConstraint
from sqlalchemy.dialects.postgresql import ARRAY
from app.core.database import Base

class Specialization(Base):
    __tablename__ = "specializations"

    specialization_id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code = Column(String(50), unique=True, nullable=False)
    name = Column(String(100), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)

class Condition(Base):
    __tablename__ = "conditions"

    condition_id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    specialization_id = Column(Uuid(as_uuid=True), ForeignKey("specializations.specialization_id"), nullable=False)
    canonical_name = Column(String(150), nullable=False)
    synonyms = Column(ARRAY(Text).with_variant(JSON(), "sqlite"), nullable=False, default=list)
    tinglish_keywords = Column(ARRAY(Text).with_variant(JSON(), "sqlite"), nullable=False, default=list)
    clinical_summary = Column(Text, nullable=False)
    precautions = Column(Text, nullable=False)
    approval_status = Column(String(20), nullable=False, default="DRAFT")
    approved_by = Column(Uuid(as_uuid=True), ForeignKey("users.user_id"), nullable=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint("approval_status IN ('DRAFT', 'APPROVED', 'ARCHIVED')", name="chk_condition_approval_status"),
    )

class TreatmentPlan(Base):
    __tablename__ = "treatment_plans"

    plan_id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    condition_id = Column(Uuid(as_uuid=True), ForeignKey("conditions.condition_id"), nullable=False)
    title = Column(String(150), nullable=False)
    approval_status = Column(String(20), nullable=False, default="DRAFT")

class TreatmentPlanStep(Base):
    __tablename__ = "treatment_plan_steps"

    step_id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    plan_id = Column(Uuid(as_uuid=True), ForeignKey("treatment_plans.plan_id", ondelete="CASCADE"), nullable=False)
    step_number = Column(Integer, nullable=False)
    stage_type = Column(String(30), nullable=False)  # CONSULTATION, DIAGNOSTIC, TREATMENT, PHARMACY, FOLLOW_UP, REPEAT_TEST
    actor_type = Column(String(30), nullable=False)
    guidance_text = Column(Text, nullable=False)
    indicative_test_codes = Column(ARRAY(Text).with_variant(JSON(), "sqlite"), nullable=False, default=list)

    __table_args__ = (
        UniqueConstraint("plan_id", "step_number", name="uq_treatment_plan_step_number"),
        CheckConstraint("step_number BETWEEN 1 AND 6", name="chk_step_number_range"),
        CheckConstraint("stage_type IN ('CONSULTATION', 'DIAGNOSTIC', 'TREATMENT', 'PHARMACY', 'FOLLOW_UP', 'REPEAT_TEST')", name="chk_stage_type"),
    )

class HierarchyNode(Base):
    __tablename__ = "hierarchy_nodes"

    node_id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    condition_id = Column(Uuid(as_uuid=True), ForeignKey("conditions.condition_id"), nullable=False)
    parent_narrative = Column(Text, nullable=False)
    visibility_tier = Column(String(30), nullable=False, default="affiliate_public")
    order_index = Column(Integer, nullable=False)

    __table_args__ = (
        UniqueConstraint("condition_id", "order_index", name="uq_hierarchy_node_order"),
    )

class RagChunk(Base):
    __tablename__ = "rag_chunks"

    chunk_id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    node_id = Column(Uuid(as_uuid=True), ForeignKey("hierarchy_nodes.node_id", ondelete="CASCADE"), nullable=False)
    chunk_text = Column(Text, nullable=False)
    embedding = Column(Text().with_variant(JSON(), "sqlite"), nullable=True)

class CommercialSlab(Base):
    __tablename__ = "commercial_slabs"

    slab_id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    campaign_id = Column(Uuid(as_uuid=True), ForeignKey("campaigns.campaign_id"), nullable=True)
    condition_id = Column(Uuid(as_uuid=True), ForeignKey("conditions.condition_id"), nullable=True)
    item_name = Column(String(150), nullable=False)
    visibility_tier = Column(String(30), nullable=False)  # affiliate_public, internal_only
    walk_in_rate = Column(Numeric(10, 2), nullable=False)
    affiliate_rate = Column(Numeric(10, 2), nullable=False)
    internal_margin = Column(Numeric(10, 2), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)

    __table_args__ = (
        CheckConstraint("visibility_tier IN ('affiliate_public', 'internal_only')", name="chk_slab_visibility_tier"),
    )
