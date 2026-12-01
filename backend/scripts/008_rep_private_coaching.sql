-- Migration 008: Component 5 — Private Rep-Only Meeting Coach
-- Zero Audio Storage, Zero Raw Transcript Storage, Strict Two-Key FORCE RLS (tenant_id + rep_user_id).

CREATE TABLE IF NOT EXISTS rep_private_coaching_notes (
    coaching_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES tenants(tenant_id) ON DELETE CASCADE,
    rep_user_id UUID NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    queue_id UUID REFERENCES rep_daily_visit_queue(queue_id) ON DELETE SET NULL,
    client_name VARCHAR(200) NOT NULL,
    our_product_code VARCHAR(80) NOT NULL,
    duration_seconds INTEGER NOT NULL DEFAULT 0 CHECK (duration_seconds >= 0),
    coverage_score NUMERIC(4, 3) NOT NULL DEFAULT 0.000,
    what_went_well TEXT NOT NULL DEFAULT '[]',
    missed_brief_points TEXT NOT NULL DEFAULT '[]',
    personal_improvement_tip TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_private_coaching_rep_date
    ON rep_private_coaching_notes (tenant_id, rep_user_id, created_at DESC);

ALTER TABLE rep_private_coaching_notes ENABLE ROW LEVEL SECURITY;
ALTER TABLE rep_private_coaching_notes FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS rep_only_private_coaching ON rep_private_coaching_notes;
CREATE POLICY rep_only_private_coaching ON rep_private_coaching_notes
    FOR ALL
    USING (
        tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::UUID
        AND rep_user_id = NULLIF(current_setting('app.current_user_id', true), '')::UUID
    )
    WITH CHECK (
        tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::UUID
        AND rep_user_id = NULLIF(current_setting('app.current_user_id', true), '')::UUID
    );
