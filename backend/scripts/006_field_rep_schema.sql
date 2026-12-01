-- Migration 006: Internal Field Rep Architecture (Components 1-4)
-- Includes role constraint safety, fsm_employee_id link, visit queue, B2B enrichment,
-- collision-safe rep_commercial_slabs, pre-call templates, displacement playbooks & rejection logs.

CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "vector";

-- 0. Ensure users table supports fsm_employee_id & INTERNAL_FIELD_REP role constraint safely
ALTER TABLE users
ADD COLUMN IF NOT EXISTS fsm_employee_id UUID;

ALTER TABLE users DROP CONSTRAINT IF EXISTS users_role_check;
ALTER TABLE users ADD CONSTRAINT users_role_check
    CHECK (role IN ('INTERNAL_FIELD_REP', 'ADVISOR', 'INFLUENCER', 'CLINICAL_CURATOR'));

-- 1. Component 1: Daily Visit Queue (Synced from FSM or Ad-Hoc Walk-In)
CREATE TABLE IF NOT EXISTS rep_daily_visit_queue (
    queue_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES tenants(tenant_id) ON DELETE CASCADE,
    rep_user_id UUID NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    fsm_visit_id UUID UNIQUE, -- 1-to-1 link to fsm_app.field_visits.id (NULL for ad-hoc walk-ins)
    fsm_target_identifier VARCHAR(100),
    visit_date DATE NOT NULL,
    visit_order INT NOT NULL DEFAULT 1,
    priority_flag VARCHAR(20) NOT NULL DEFAULT 'NORMAL'
        CHECK (priority_flag IN ('NORMAL', 'HIGH', 'URGENT')),
    client_name VARCHAR(200) NOT NULL,
    target_type VARCHAR(50) NOT NULL
        CHECK (target_type IN ('DOCTOR', 'CHEMIST', 'HOSPITAL', 'CLINIC', 'DIAGNOSTIC_LAB')),
    lead_stage VARCHAR(40) NOT NULL DEFAULT 'NEW',
    our_product_code VARCHAR(80) NOT NULL,
    incumbent_product VARCHAR(150),
    brief_status VARCHAR(25) NOT NULL DEFAULT 'READY'
        CHECK (brief_status IN ('READY', 'ACTIVE', 'COMPLETED', 'REJECTED_COUNTERED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_rep_queue_tenant_rep_date
    ON rep_daily_visit_queue (tenant_id, rep_user_id, visit_date, visit_order);

-- 2. Component 2: Curator-Approved Competitor Drugs & 30-Day B2B Account Cache
CREATE TABLE IF NOT EXISTS pharma_competitor_drugs (
    incumbent_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES tenants(tenant_id) ON DELETE CASCADE,
    disease_indication VARCHAR(150) NOT NULL,
    incumbent_name VARCHAR(150) NOT NULL,
    alias_keywords TEXT[] NOT NULL DEFAULT '{}',
    known_drawbacks TEXT[] NOT NULL DEFAULT '{}',
    our_product_code VARCHAR(80) NOT NULL,
    our_product_edge TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_competitor_tenant_product
    ON pharma_competitor_drugs (tenant_id, our_product_code)
    WHERE is_active = TRUE;

CREATE TABLE IF NOT EXISTS enriched_b2b_accounts (
    account_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES tenants(tenant_id) ON DELETE CASCADE,
    fsm_target_identifier VARCHAR(100),
    client_name VARCHAR(200) NOT NULL,
    target_type VARCHAR(50) NOT NULL
        CHECK (target_type IN ('DOCTOR', 'CHEMIST', 'HOSPITAL', 'CLINIC', 'DIAGNOSTIC_LAB')),
    website_url TEXT,
    detected_specialties TEXT[] NOT NULL DEFAULT '{}',
    detected_incumbents TEXT[] NOT NULL DEFAULT '{}',
    last_visit_summary TEXT,
    visit_history_count INT NOT NULL DEFAULT 0,
    enrichment_source VARCHAR(30) NOT NULL
        CHECK (enrichment_source IN ('CACHE', 'WEB_AND_FSM', 'FSM_ONLY', 'MANUAL_FALLBACK')),
    scraped_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL DEFAULT (now() + INTERVAL '30 days'),
    UNIQUE (tenant_id, client_name, target_type)
);

CREATE INDEX IF NOT EXISTS idx_enriched_accounts_lookup
    ON enriched_b2b_accounts (tenant_id, client_name, target_type, expires_at);

-- 3. Component 3: Branch-Locked B2B Slabs (rep_commercial_slabs) & Pre-Call Card Templates
CREATE TABLE IF NOT EXISTS rep_commercial_slabs (
    slab_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES tenants(tenant_id) ON DELETE CASCADE,
    our_product_code VARCHAR(80) NOT NULL,
    target_type VARCHAR(50) NOT NULL
        CHECK (target_type IN ('DOCTOR', 'HOSPITAL', 'CLINIC', 'CHEMIST', 'DIAGNOSTIC_LAB')),
    slab_label VARCHAR(120) NOT NULL,
    ptr_rate_inr NUMERIC(10,2),
    bonus_scheme VARCHAR(120),
    visibility VARCHAR(25) NOT NULL DEFAULT 'internal_only'
        CHECK (visibility IN ('internal_only', 'shareable')),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, our_product_code, target_type)
);

CREATE INDEX IF NOT EXISTS idx_rep_commercial_slabs_branch
    ON rep_commercial_slabs (tenant_id, our_product_code, target_type)
    WHERE is_active = TRUE;

CREATE TABLE IF NOT EXISTS pre_call_card_templates (
    template_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES tenants(tenant_id) ON DELETE CASCADE,
    our_product_code VARCHAR(80) NOT NULL,
    target_type VARCHAR(50) NOT NULL
        CHECK (target_type IN ('DOCTOR', 'HOSPITAL', 'CLINIC', 'CHEMIST', 'DIAGNOSTIC_LAB')),
    lead_stage VARCHAR(40) NOT NULL DEFAULT 'NEW',
    behavior_cue VARCHAR(160) NOT NULL,
    opener_template TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, our_product_code, target_type, lead_stage)
);

-- 4. Component 4: Displacement Playbooks (VECTOR 1024) & Rejection Logs
CREATE TABLE IF NOT EXISTS product_displacement_playbooks (
    playbook_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES tenants(tenant_id) ON DELETE CASCADE,
    our_product_code VARCHAR(80) NOT NULL,
    target_type VARCHAR(50) NOT NULL
        CHECK (target_type IN ('DOCTOR', 'HOSPITAL', 'CLINIC', 'CHEMIST', 'DIAGNOSTIC_LAB')),
    objection_category VARCHAR(60) NOT NULL,
    trigger_keywords TEXT[] NOT NULL DEFAULT '{}',
    pitch_flaw_diagnosis TEXT NOT NULL,
    line_1_acknowledge TEXT NOT NULL,
    line_2_reframe TEXT NOT NULL,
    line_3_micro_close TEXT NOT NULL,
    embedding VECTOR(1024),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_playbooks_tenant_product
    ON product_displacement_playbooks (tenant_id, our_product_code, target_type)
    WHERE is_active = TRUE;

CREATE TABLE IF NOT EXISTS rep_rejection_logs (
    log_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES tenants(tenant_id) ON DELETE CASCADE,
    rep_user_id UUID NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    queue_id UUID REFERENCES rep_daily_visit_queue(queue_id) ON DELETE SET NULL,
    fsm_visit_id UUID,
    our_product_code VARCHAR(80) NOT NULL,
    target_type VARCHAR(50) NOT NULL,
    action_trigger VARCHAR(10) NOT NULL CHECK (action_trigger IN ('A', 'B')),
    detected_mode VARCHAR(25) NOT NULL CHECK (detected_mode IN ('PRODUCT_ONLY', 'BEHAVIORAL_ONLY', 'BOTH')),
    raw_input_text TEXT NOT NULL,
    matched_playbook_id UUID REFERENCES product_displacement_playbooks(playbook_id),
    match_confidence NUMERIC(4,3) NOT NULL DEFAULT 1.000,
    curator_status VARCHAR(25) NOT NULL DEFAULT 'MAPPED'
        CHECK (curator_status IN ('MAPPED', 'PENDING_REVIEW', 'APPROVED_ADDED')),
    rep_outcome_feedback VARCHAR(25)
        CHECK (rep_outcome_feedback IN ('HELPFUL', 'NEEDS_EDIT', 'FOLLOWUP_BOOKED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_curator_pending_objections
    ON rep_rejection_logs (tenant_id, curator_status, created_at DESC)
    WHERE curator_status = 'PENDING_REVIEW';

-- Enable PostgreSQL Row-Level Security (RLS)
ALTER TABLE rep_commercial_slabs ENABLE ROW LEVEL SECURITY;
ALTER TABLE pre_call_card_templates ENABLE ROW LEVEL SECURITY;
ALTER TABLE product_displacement_playbooks ENABLE ROW LEVEL SECURITY;
ALTER TABLE rep_rejection_logs ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS tenant_isolation_rep_slabs ON rep_commercial_slabs;
CREATE POLICY tenant_isolation_rep_slabs ON rep_commercial_slabs
    USING (current_setting('app.current_tenant_id', true) IS NULL OR tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::UUID);

DROP POLICY IF EXISTS tenant_isolation_templates ON pre_call_card_templates;
CREATE POLICY tenant_isolation_templates ON pre_call_card_templates
    USING (current_setting('app.current_tenant_id', true) IS NULL OR tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::UUID);

DROP POLICY IF EXISTS tenant_isolation_playbooks ON product_displacement_playbooks;
CREATE POLICY tenant_isolation_playbooks ON product_displacement_playbooks
    USING (current_setting('app.current_tenant_id', true) IS NULL OR tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::UUID);

DROP POLICY IF EXISTS tenant_isolation_rejection_logs ON rep_rejection_logs;
CREATE POLICY tenant_isolation_rejection_logs ON rep_rejection_logs
    USING (current_setting('app.current_tenant_id', true) IS NULL OR tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::UUID);
