-- Migration 003: Slice 3 - Provider, Single-Stop Lab Router & Rx Override
-- Implements Verified Providers, Master Test Catalog, Capabilities, Rx Overrides & Lab Bundles

-- 1. Verified Partner Providers & Facilities (Doctors, Hospitals, Labs, Pharmacies)
CREATE TABLE IF NOT EXISTS partner_providers (
    provider_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES tenants(tenant_id),
    provider_name VARCHAR(150) NOT NULL,
    provider_type VARCHAR(30) NOT NULL CHECK (provider_type IN ('DOCTOR', 'HOSPITAL', 'DIAGNOSTIC_LAB', 'PHARMACY')),
    specialization_code VARCHAR(50) NOT NULL,
    pincode VARCHAR(10) NOT NULL,
    serviceable_pincodes TEXT[] NOT NULL DEFAULT '{}',
    supports_home_collection BOOLEAN NOT NULL DEFAULT false,
    affiliate_discount_pct NUMERIC(5,2) NOT NULL DEFAULT 0.00,
    is_verified BOOLEAN NOT NULL DEFAULT false,
    is_active BOOLEAN NOT NULL DEFAULT true,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_providers_geo_verified ON partner_providers (specialization_code, provider_type, is_verified, is_active);

-- 2. Master Diagnostic Test Catalog
CREATE TABLE IF NOT EXISTS diagnostic_test_catalog (
    test_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    test_code VARCHAR(50) UNIQUE NOT NULL,
    canonical_name VARCHAR(150) NOT NULL,
    aliases TEXT[] NOT NULL DEFAULT '{}',
    test_tier VARCHAR(30) NOT NULL CHECK (test_tier IN ('SPECIALIZED_IMAGING', 'ROUTINE_PATHOLOGY')),
    standard_walk_in_rate NUMERIC(10,2) NOT NULL
);

-- 3. Confirmed Facility-to-Test Capability & Affiliate Pricing Matrix
CREATE TABLE IF NOT EXISTS provider_test_capabilities (
    provider_id UUID NOT NULL REFERENCES partner_providers(provider_id) ON DELETE CASCADE,
    test_id UUID NOT NULL REFERENCES diagnostic_test_catalog(test_id) ON DELETE CASCADE,
    affiliate_rate NUMERIC(10,2) NOT NULL,
    is_confirmed BOOLEAN NOT NULL DEFAULT true,
    PRIMARY KEY (provider_id, test_id)
);

-- 4. Doctor Prescription Overrides (Exact Fidelity — Zero Generic Substitution)
CREATE TABLE IF NOT EXISTS prescription_overrides (
    override_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_session_id UUID NOT NULL REFERENCES case_sessions(session_id) ON DELETE CASCADE,
    advisor_user_id UUID NOT NULL REFERENCES users(user_id),
    prescribed_test_ids UUID[] NOT NULL DEFAULT '{}',
    unmapped_test_notes TEXT[] NOT NULL DEFAULT '{}',
    exact_brand_medicines JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 5. Optimized Single-Stop / Hybrid Lab Routing Plans
CREATE TABLE IF NOT EXISTS lab_routing_bundles (
    bundle_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_session_id UUID NOT NULL REFERENCES case_sessions(session_id) ON DELETE CASCADE,
    override_id UUID REFERENCES prescription_overrides(override_id),
    routing_mode VARCHAR(30) NOT NULL CHECK (routing_mode IN (
        'SINGLE_PHYSICAL_STOP', 'HYBRID_IMAGING_PLUS_HOME_BLOOD', 'PARTIAL_COVERAGE', 'NO_PARTNER_AVAILABLE'
    )),
    physical_lab_id UUID REFERENCES partner_providers(provider_id),
    home_collection_lab_id UUID REFERENCES partner_providers(provider_id),
    total_walk_in_cost NUMERIC(10,2) NOT NULL DEFAULT 0.00,
    total_affiliate_cost NUMERIC(10,2) NOT NULL DEFAULT 0.00,
    net_patient_savings NUMERIC(10,2) NOT NULL DEFAULT 0.00,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
