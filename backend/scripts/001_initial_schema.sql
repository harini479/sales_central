-- Migration 001: Initial Schema for Slice 1
-- Sales Central Modular Monolith: Auth, Tenant Gateway & 3-Option Intake Router

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- 1. Organizations & Branches (Tenant Isolation Boundary)
CREATE TABLE IF NOT EXISTS tenants (
    tenant_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    org_name VARCHAR(150) NOT NULL,
    branch_name VARCHAR(150) NOT NULL,
    city VARCHAR(100) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'SUSPENDED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 2. Unified Users (Email Login now; phone_e164 ready for future WhatsApp linking)
CREATE TABLE IF NOT EXISTS users (
    user_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    phone_e164 VARCHAR(20) UNIQUE,
    full_name VARCHAR(150) NOT NULL,
    role VARCHAR(30) NOT NULL CHECK (role IN ('INTERNAL_FIELD_REP', 'ADVISOR', 'INFLUENCER', 'CLINICAL_CURATOR')),
    tenant_id UUID REFERENCES tenants(tenant_id),
    referral_slug VARCHAR(50) UNIQUE,
    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'BLOCKED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT chk_role_tenant_binding CHECK (
        (role = 'INTERNAL_FIELD_REP' AND tenant_id IS NOT NULL) OR
        (role IN ('ADVISOR', 'INFLUENCER', 'CLINICAL_CURATOR') AND tenant_id IS NULL)
    )
);

-- 3. Campaigns & Affiliate/Influencer Permissions
CREATE TABLE IF NOT EXISTS campaigns (
    campaign_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES tenants(tenant_id),
    name VARCHAR(150) NOT NULL,
    specialization_code VARCHAR(50) NOT NULL,
    visibility_tier VARCHAR(30) NOT NULL DEFAULT 'affiliate_public',
    is_active BOOLEAN NOT NULL DEFAULT true
);

CREATE TABLE IF NOT EXISTS affiliate_campaign_access (
    user_id UUID NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    campaign_id UUID NOT NULL REFERENCES campaigns(campaign_id) ON DELETE CASCADE,
    status VARCHAR(20) NOT NULL DEFAULT 'APPROVED' CHECK (status IN ('APPROVED', 'REVOKED')),
    approved_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, campaign_id)
);

-- 4. Advisor-Scoped Patient Registry (Prevents cross-advisor patient lookup)
CREATE TABLE IF NOT EXISTS advisor_patients (
    patient_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    advisor_user_id UUID NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    patient_name VARCHAR(150) NOT NULL,
    patient_phone_encrypted TEXT NOT NULL,
    patient_phone_hash VARCHAR(64) NOT NULL,
    pincode VARCHAR(10) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (advisor_user_id, patient_phone_hash, patient_name)
);

CREATE INDEX IF NOT EXISTS idx_advisor_patients_lookup ON advisor_patients (advisor_user_id, patient_phone_hash);

-- 5. Conversational Session State Machine (Component 3A)
CREATE TABLE IF NOT EXISTS case_sessions (
    session_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    advisor_user_id UUID NOT NULL REFERENCES users(user_id),
    patient_id UUID REFERENCES advisor_patients(patient_id),
    campaign_id UUID REFERENCES campaigns(campaign_id),
    entry_option VARCHAR(30) NOT NULL CHECK (entry_option IN ('NEW_PATIENT', 'EXISTING_PATIENT', 'FEEDBACK')),
    conversation_state VARCHAR(40) NOT NULL DEFAULT 'AWAITING_NEW_PATIENT_INFO'
        CHECK (conversation_state IN (
            'AWAITING_NEW_PATIENT_INFO',
            'AWAITING_PATIENT_LOOKUP',
            'AWAITING_FAMILY_DISAMBIGUATION',
            'AWAITING_CONDITION',
            'ACTIVE_GUIDANCE',
            'RX_OVERRIDDEN',
            'FEEDBACK_SUBMITTED',
            'CLOSED'
        )),
    resolved_condition_id UUID,
    input_language VARCHAR(15) DEFAULT 'EN',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 6. Saved Treatment Plan Snapshots (Enables Zero-LLM instant reload for Existing Patients)
CREATE TABLE IF NOT EXISTS case_treatment_plans (
    plan_snapshot_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_session_id UUID NOT NULL REFERENCES case_sessions(session_id) ON DELETE CASCADE,
    condition_id UUID NOT NULL,
    direct_answer_json JSONB NOT NULL,
    talk_track_json JSONB,
    routed_providers_json JSONB NOT NULL,
    is_overridden_by_rx BOOLEAN NOT NULL DEFAULT false,
    version INT NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 7. Post-Care Feedback Staging (Component 8 Target)
CREATE TABLE IF NOT EXISTS outcome_feedback_logs (
    feedback_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_session_id UUID NOT NULL REFERENCES case_sessions(session_id),
    advisor_user_id UUID NOT NULL REFERENCES users(user_id),
    recovery_status VARCHAR(50) NOT NULL,
    prescription_discrepancy_notes TEXT,
    service_feedback TEXT,
    review_status VARCHAR(20) NOT NULL DEFAULT 'PENDING_CURATOR'
        CHECK (review_status IN ('PENDING_CURATOR', 'APPROVED', 'REJECTED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
