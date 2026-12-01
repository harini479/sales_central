-- Migration 002: Slice 2 - 7-Question Clinical Clarifier & Knowledge Engine
-- Extends Sales Central with Specializations, Conditions, 6-Stage Care Loop, Hierarchical RAG & Commercial Slabs

CREATE EXTENSION IF NOT EXISTS "vector";

-- 1. Extend Slice 1's `case_sessions` for 7-Question State & Prior Hospital Exclusion
ALTER TABLE case_sessions
ADD COLUMN IF NOT EXISTS questions_asked INT NOT NULL DEFAULT 0 CHECK (questions_asked <= 7),
ADD COLUMN IF NOT EXISTS consecutive_unknowns INT NOT NULL DEFAULT 0,
ADD COLUMN IF NOT EXISTS previous_hospital_name VARCHAR(150),
ADD COLUMN IF NOT EXISTS switch_reason VARCHAR(100),
ADD COLUMN IF NOT EXISTS intake_slots JSONB NOT NULL DEFAULT '{
    "primary_complaint": null,
    "symptom_location": null,
    "associated_symptoms": null,
    "duration_and_stage": null,
    "patient_age_band": null,
    "prior_rx_status": null,
    "prior_hospital_context": null
}'::jsonb;

-- 2. Vertical Specializations (Janmasethu, Kalpasethu, Performance, Elder Care)
CREATE TABLE IF NOT EXISTS specializations (
    specialization_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code VARCHAR(50) UNIQUE NOT NULL,
    name VARCHAR(100) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT true
);

-- 3. Clinical Curator-Approved Conditions Master
CREATE TABLE IF NOT EXISTS conditions (
    condition_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    specialization_id UUID NOT NULL REFERENCES specializations(specialization_id),
    canonical_name VARCHAR(150) NOT NULL,
    synonyms TEXT[] NOT NULL DEFAULT '{}',
    tinglish_keywords TEXT[] NOT NULL DEFAULT '{}',
    clinical_summary TEXT NOT NULL,
    precautions TEXT NOT NULL,
    approval_status VARCHAR(20) NOT NULL DEFAULT 'DRAFT'
        CHECK (approval_status IN ('DRAFT', 'APPROVED', 'ARCHIVED')),
    approved_by UUID REFERENCES users(user_id),
    approved_at TIMESTAMPTZ
);

-- 4. 6-Stage Care Loop Treatment Plans
CREATE TABLE IF NOT EXISTS treatment_plans (
    plan_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    condition_id UUID NOT NULL REFERENCES conditions(condition_id),
    title VARCHAR(150) NOT NULL,
    approval_status VARCHAR(20) NOT NULL DEFAULT 'DRAFT'
        CHECK (approval_status IN ('DRAFT', 'APPROVED', 'ARCHIVED'))
);

CREATE TABLE IF NOT EXISTS treatment_plan_steps (
    step_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    plan_id UUID NOT NULL REFERENCES treatment_plans(plan_id) ON DELETE CASCADE,
    step_number INT NOT NULL CHECK (step_number BETWEEN 1 AND 6),
    stage_type VARCHAR(30) NOT NULL CHECK (stage_type IN (
        'CONSULTATION', 'DIAGNOSTIC', 'TREATMENT', 'PHARMACY', 'FOLLOW_UP', 'REPEAT_TEST'
    )),
    actor_type VARCHAR(30) NOT NULL,
    guidance_text TEXT NOT NULL,
    indicative_test_codes TEXT[] NOT NULL DEFAULT '{}',
    UNIQUE (plan_id, step_number)
);

-- 5. Hierarchical RAG Nodes & Vector Chunks (order_index prevents overwrite collisions)
CREATE TABLE IF NOT EXISTS hierarchy_nodes (
    node_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    condition_id UUID NOT NULL REFERENCES conditions(condition_id),
    parent_narrative TEXT NOT NULL,
    visibility_tier VARCHAR(30) NOT NULL DEFAULT 'affiliate_public',
    order_index INT NOT NULL,
    UNIQUE (condition_id, order_index)
);

CREATE TABLE IF NOT EXISTS rag_chunks (
    chunk_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    node_id UUID NOT NULL REFERENCES hierarchy_nodes(node_id) ON DELETE CASCADE,
    chunk_text TEXT NOT NULL,
    embedding VECTOR(1536),
    tsv_lexical TSVECTOR GENERATED ALWAYS AS (to_tsvector('english', chunk_text)) STORED
);

CREATE INDEX IF NOT EXISTS idx_rag_chunks_tsv ON rag_chunks USING GIN (tsv_lexical);

-- 6. Deterministic Commercial Slabs (Affiliate Public vs Internal Only)
CREATE TABLE IF NOT EXISTS commercial_slabs (
    slab_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    campaign_id UUID REFERENCES campaigns(campaign_id),
    condition_id UUID REFERENCES conditions(condition_id),
    item_name VARCHAR(150) NOT NULL,
    visibility_tier VARCHAR(30) NOT NULL CHECK (visibility_tier IN ('affiliate_public', 'internal_only')),
    walk_in_rate NUMERIC(10,2) NOT NULL,
    affiliate_rate NUMERIC(10,2) NOT NULL,
    internal_margin NUMERIC(10,2),
    is_active BOOLEAN NOT NULL DEFAULT true
);
