import uuid
from datetime import datetime
from sqlalchemy import Column, String, Boolean, Numeric, DateTime, ForeignKey, Text, Uuid, JSON, CheckConstraint
from sqlalchemy.dialects.postgresql import ARRAY
from app.core.database import Base

class PartnerProvider(Base):
    __tablename__ = "partner_providers"

    provider_id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(Uuid(as_uuid=True), ForeignKey("tenants.tenant_id"), nullable=True)
    provider_name = Column(String(150), nullable=False)
    provider_type = Column(String(30), nullable=False)  # DOCTOR, HOSPITAL, DIAGNOSTIC_LAB, PHARMACY
    specialization_code = Column(String(50), nullable=False)
    pincode = Column(String(10), nullable=False)
    serviceable_pincodes = Column(ARRAY(Text).with_variant(JSON(), "sqlite"), nullable=False, default=list)
    supports_home_collection = Column(Boolean, nullable=False, default=False)
    affiliate_discount_pct = Column(Numeric(5, 2), nullable=False, default=0.00)
    is_verified = Column(Boolean, nullable=False, default=False)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)

    __table_args__ = (
        CheckConstraint("provider_type IN ('DOCTOR', 'HOSPITAL', 'DIAGNOSTIC_LAB', 'PHARMACY')", name="chk_provider_type"),
    )

class DiagnosticTestCatalog(Base):
    __tablename__ = "diagnostic_test_catalog"

    test_id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    test_code = Column(String(50), unique=True, nullable=False)
    canonical_name = Column(String(150), nullable=False)
    aliases = Column(ARRAY(Text).with_variant(JSON(), "sqlite"), nullable=False, default=list)
    test_tier = Column(String(30), nullable=False)  # SPECIALIZED_IMAGING, ROUTINE_PATHOLOGY
    standard_walk_in_rate = Column(Numeric(10, 2), nullable=False)

    __table_args__ = (
        CheckConstraint("test_tier IN ('SPECIALIZED_IMAGING', 'ROUTINE_PATHOLOGY')", name="chk_test_tier"),
    )

class ProviderTestCapability(Base):
    __tablename__ = "provider_test_capabilities"

    provider_id = Column(Uuid(as_uuid=True), ForeignKey("partner_providers.provider_id", ondelete="CASCADE"), primary_key=True)
    test_id = Column(Uuid(as_uuid=True), ForeignKey("diagnostic_test_catalog.test_id", ondelete="CASCADE"), primary_key=True)
    affiliate_rate = Column(Numeric(10, 2), nullable=False)
    is_confirmed = Column(Boolean, nullable=False, default=True)

class PrescriptionOverride(Base):
    __tablename__ = "prescription_overrides"

    override_id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_session_id = Column(Uuid(as_uuid=True), ForeignKey("case_sessions.session_id", ondelete="CASCADE"), nullable=False)
    advisor_user_id = Column(Uuid(as_uuid=True), ForeignKey("users.user_id"), nullable=False)
    prescribed_test_ids = Column(ARRAY(Uuid(as_uuid=False)).with_variant(JSON(), "sqlite"), nullable=False, default=list)
    unmapped_test_notes = Column(ARRAY(Text).with_variant(JSON(), "sqlite"), nullable=False, default=list)
    exact_brand_medicines = Column(JSON, nullable=False, default=list)  # [{"brand_name": "...", "dosage_note": "..."}]
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)

class LabRoutingBundle(Base):
    __tablename__ = "lab_routing_bundles"

    bundle_id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_session_id = Column(Uuid(as_uuid=True), ForeignKey("case_sessions.session_id", ondelete="CASCADE"), nullable=False)
    override_id = Column(Uuid(as_uuid=True), ForeignKey("prescription_overrides.override_id"), nullable=True)
    routing_mode = Column(String(30), nullable=False)  # SINGLE_PHYSICAL_STOP, HYBRID_IMAGING_PLUS_HOME_BLOOD, PARTIAL_COVERAGE, NO_PARTNER_AVAILABLE
    physical_lab_id = Column(Uuid(as_uuid=True), ForeignKey("partner_providers.provider_id"), nullable=True)
    home_collection_lab_id = Column(Uuid(as_uuid=True), ForeignKey("partner_providers.provider_id"), nullable=True)
    total_walk_in_cost = Column(Numeric(10, 2), nullable=False, default=0.00)
    total_affiliate_cost = Column(Numeric(10, 2), nullable=False, default=0.00)
    net_patient_savings = Column(Numeric(10, 2), nullable=False, default=0.00)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)

    __table_args__ = (
        CheckConstraint("routing_mode IN ('SINGLE_PHYSICAL_STOP', 'HYBRID_IMAGING_PLUS_HOME_BLOOD', 'PARTIAL_COVERAGE', 'NO_PARTNER_AVAILABLE')", name="chk_routing_mode"),
    )
