-- Seed 004: Dummy Test Data across Slices 1, 2, and 3 for End-to-End Testing
-- Default Password for all test users: Password123!
-- Bcrypt Hash: $2b$12$rGz/gkK9mTUp/l.MCJZ27.4gz/n1ZjbkxN4VPLC/gkXmCtSL3vy92

-- =====================================================================
-- 1. TENANTS & USERS (SLICE 1)
-- =====================================================================
INSERT INTO tenants (tenant_id, org_name, branch_name, city, status) VALUES
    ('11111111-1111-1111-1111-111111111101', 'Apollo Hospitals', 'Vizag Branch', 'Visakhapatnam', 'ACTIVE'),
    ('11111111-1111-1111-1111-111111111102', 'Apollo Hospitals', 'Hyderabad Branch', 'Hyderabad', 'ACTIVE')
ON CONFLICT (tenant_id) DO NOTHING;

INSERT INTO users (user_id, email, password_hash, phone_e164, full_name, role, tenant_id, referral_slug, status) VALUES
    -- External Advisor (tenant_id = NULL)
    ('22222222-2222-2222-2222-222222222201', 'advisor@sbloom.com', '$2b$12$rGz/gkK9mTUp/l.MCJZ27.4gz/n1ZjbkxN4VPLC/gkXmCtSL3vy92', '+919848000001', 'Harini Advisor', 'ADVISOR', NULL, 'HARINI2026', 'ACTIVE'),
    -- External Influencer (tenant_id = NULL)
    ('22222222-2222-2222-2222-222222222202', 'influencer@sbloom.com', '$2b$12$rGz/gkK9mTUp/l.MCJZ27.4gz/n1ZjbkxN4VPLC/gkXmCtSL3vy92', '+919848000002', 'Sravani Wellness', 'INFLUENCER', NULL, 'HEALTH2026', 'ACTIVE'),
    -- Internal Field Rep bound strictly to Apollo Vizag
    ('22222222-2222-2222-2222-222222222203', 'rep.vizag@apollo.com', '$2b$12$rGz/gkK9mTUp/l.MCJZ27.4gz/n1ZjbkxN4VPLC/gkXmCtSL3vy92', '+919848000003', 'Ramesh Vizag Rep', 'INTERNAL_FIELD_REP', '11111111-1111-1111-1111-111111111101', NULL, 'ACTIVE'),
    -- Clinical Curator Admin (tenant_id = NULL)
    ('22222222-2222-2222-2222-222222222204', 'curator@sbloom.com', '$2b$12$rGz/gkK9mTUp/l.MCJZ27.4gz/n1ZjbkxN4VPLC/gkXmCtSL3vy92', '+919848000004', 'Dr. Kavitha Curator', 'CLINICAL_CURATOR', NULL, NULL, 'ACTIVE')
ON CONFLICT (email) DO NOTHING;

INSERT INTO campaigns (campaign_id, tenant_id, name, specialization_code, visibility_tier, is_active) VALUES
    ('33333333-3333-3333-3333-333333333301', '11111111-1111-1111-1111-111111111101', 'Janmasethu Maternal Care Vizag', 'PARENTHOOD', 'affiliate_public', true),
    ('33333333-3333-3333-3333-333333333302', '11111111-1111-1111-1111-111111111102', 'Kalpasethu Metabolic Reset Hyd', 'TRANSFORMATION', 'affiliate_public', true)
ON CONFLICT (campaign_id) DO NOTHING;

INSERT INTO affiliate_campaign_access (user_id, campaign_id, status) VALUES
    ('22222222-2222-2222-2222-222222222201', '33333333-3333-3333-3333-333333333301', 'APPROVED'),
    ('22222222-2222-2222-2222-222222222201', '33333333-3333-3333-3333-333333333302', 'APPROVED'),
    ('22222222-2222-2222-2222-222222222202', '33333333-3333-3333-3333-333333333301', 'APPROVED')
ON CONFLICT (user_id, campaign_id) DO NOTHING;

-- =====================================================================
-- 2. SPECIALIZATIONS, CONDITIONS, 6-STAGE CARE LOOP & SLABS (SLICE 2)
-- =====================================================================
INSERT INTO specializations (specialization_id, code, name, is_active) VALUES
    ('44444444-4444-4444-4444-444444444401', 'PARENTHOOD', 'Parenthood (Janmasethu)', true),
    ('44444444-4444-4444-4444-444444444402', 'TRANSFORMATION', 'Transformation (Kalpasethu)', true),
    ('44444444-4444-4444-4444-444444444403', 'PERFORMANCE', 'Performance & Recovery', true),
    ('44444444-4444-4444-4444-444444444404', 'ELDER_CARE', 'Elder Care', true)
ON CONFLICT (code) DO NOTHING;

INSERT INTO conditions (condition_id, specialization_id, canonical_name, synonyms, tinglish_keywords, clinical_summary, precautions, approval_status, approved_by, approved_at) VALUES
    (
        '55555555-5555-5555-5555-555555555501',
        '44444444-4444-4444-4444-444444444401',
        'Pelvic Care & Prenatal Assessment',
        ARRAY['lower abdomen pain', 'pelvic pain', 'missed periods', 'irregular periods'],
        ARRAY['kadupu noppi', 'adivayupu noppi', 'periods raledu', 'noppi'],
        'Structured Janmasethu pathway for pelvic discomfort, missed cycles, and early maternal assessment.',
        'Urgent clinical evaluation required if severe bleeding, fainting, or acute one-sided pain occurs. Doctor consultation required before diagnostic testing or medication.',
        'APPROVED',
        '22222222-2222-2222-2222-222222222204',
        now()
    ),
    (
        '55555555-5555-5555-5555-555555555502',
        '44444444-4444-4444-4444-444444444402',
        'Metabolic & Thyroid Wellness Assessment',
        ARRAY['weight gain', 'fatigue', 'thyroid check', 'high sugar'],
        ARRAY['baruvu perigindi', 'alasata', 'sugar ekkuva'],
        'Kalpasethu guided evaluation for metabolic slowdown, insulin resistance, and thyroid screening.',
        'Do not alter existing diabetes or thyroid prescriptions without an attending physician review.',
        'APPROVED',
        '22222222-2222-2222-2222-222222222204',
        now()
    )
ON CONFLICT (condition_id) DO NOTHING;

INSERT INTO treatment_plans (plan_id, condition_id, title, approval_status) VALUES
    ('66666666-6666-6666-6666-666666666601', '55555555-5555-5555-5555-555555555501', 'Janmasethu 6-Stage Pelvic & Prenatal Loop', 'APPROVED'),
    ('66666666-6666-6666-6666-666666666602', '55555555-5555-5555-5555-555555555502', 'Kalpasethu 6-Stage Metabolic Loop', 'APPROVED')
ON CONFLICT (plan_id) DO NOTHING;

INSERT INTO treatment_plan_steps (step_id, plan_id, step_number, stage_type, actor_type, guidance_text, indicative_test_codes) VALUES
    ('77777777-7777-7777-7777-777777777701', '66666666-6666-6666-6666-666666666601', 1, 'CONSULTATION', 'Doctor', 'Initial OB-GYN consultation for physical assessment and medical history.', ARRAY['CONS_OBGYN']),
    ('77777777-7777-7777-7777-777777777702', '66666666-6666-6666-6666-666666666601', 2, 'DIAGNOSTIC', 'Diagnostic Lab', 'Complete doctor-advised imaging (Pelvic Ultrasound) and baseline blood tests.', ARRAY['PELVIC_USG', 'TSH', 'CBC']),
    ('77777777-7777-7777-7777-777777777703', '66666666-6666-6666-6666-666666666601', 3, 'TREATMENT', 'Doctor', 'Doctor reviews ultrasound and lab reports to finalize treatment plan.', ARRAY[]::TEXT[]),
    ('77777777-7777-7777-7777-777777777704', '66666666-6666-6666-6666-666666666601', 4, 'PHARMACY', 'Pharmacy', 'Fulfill exact doctor-prescribed brand medications at affiliate discount rates.', ARRAY[]::TEXT[]),
    ('77777777-7777-7777-7777-777777777705', '66666666-6666-6666-6666-666666666601', 5, 'FOLLOW_UP', 'Doctor', 'Scheduled 2-week clinical review to track symptom relief.', ARRAY[]::TEXT[]),
    ('77777777-7777-7777-7777-777777777706', '66666666-6666-6666-6666-666666666601', 6, 'REPEAT_TEST', 'Diagnostic Lab', 'Follow-up hormone markers only if specifically advised by the doctor.', ARRAY['AMH', 'PROLACTIN']),
    ('77777777-7777-7777-7777-777777777711', '66666666-6666-6666-6666-666666666602', 1, 'CONSULTATION', 'Doctor', 'Initial Physician / Endocrinologist consultation.', ARRAY['CONS_GEN']),
    ('77777777-7777-7777-7777-777777777712', '66666666-6666-6666-6666-666666666602', 2, 'DIAGNOSTIC', 'Diagnostic Lab', 'Doorstep HbA1c, TSH, and CBC panel.', ARRAY['HBA1C', 'TSH', 'CBC']),
    ('77777777-7777-7777-7777-777777777713', '66666666-6666-6666-6666-666666666602', 3, 'TREATMENT', 'Doctor', 'Structured metabolic nutrition and medical guidance.', ARRAY[]::TEXT[]),
    ('77777777-7777-7777-7777-777777777714', '66666666-6666-6666-6666-666666666602', 4, 'PHARMACY', 'Pharmacy', 'Fulfill prescribed regimen via partner pharmacy.', ARRAY[]::TEXT[]),
    ('77777777-7777-7777-7777-777777777715', '66666666-6666-6666-6666-666666666602', 5, 'FOLLOW_UP', 'Doctor', 'Monthly biomarker progress review.', ARRAY[]::TEXT[]),
    ('77777777-7777-7777-7777-777777777716', '66666666-6666-6666-6666-666666666602', 6, 'REPEAT_TEST', 'Diagnostic Lab', '90-day repeat HbA1c check if advised.', ARRAY['HBA1C'])
ON CONFLICT (plan_id, step_number) DO NOTHING;

INSERT INTO hierarchy_nodes (node_id, condition_id, parent_narrative, visibility_tier, order_index) VALUES
    ('88888888-8888-8888-8888-888888888801', '55555555-5555-5555-5555-555555555501', 'Explain calmly that lower abdominal pain or missed cycles should first be evaluated by a qualified gynecologist, who may advise a pelvic scan and routine blood tests.', 'affiliate_public', 1),
    ('88888888-8888-8888-8888-888888888802', '55555555-5555-5555-5555-555555555502', 'Explain that sustainable metabolic care starts with baseline blood markers (HbA1c and Thyroid) reviewed by a physician rather than crash diets.', 'affiliate_public', 1)
ON CONFLICT (condition_id, order_index) DO NOTHING;

INSERT INTO rag_chunks (chunk_id, node_id, chunk_text) VALUES
    ('88888888-8888-8888-8888-888888888901', '88888888-8888-8888-8888-888888888801', 'Lower abdomen pain and delayed periods require gynecologist consultation and pelvic ultrasound screening.'),
    ('88888888-8888-8888-8888-888888888902', '88888888-8888-8888-8888-888888888802', 'Weight gain, fatigue, and blood sugar concerns are assessed via HbA1c and TSH screening.')
ON CONFLICT (chunk_id) DO NOTHING;

INSERT INTO commercial_slabs (slab_id, campaign_id, condition_id, item_name, visibility_tier, walk_in_rate, affiliate_rate, internal_margin, is_active) VALUES
    ('99999999-9999-9999-9999-999999999901', '33333333-3333-3333-3333-333333333301', '55555555-5555-5555-5555-555555555501', 'OB-GYN Consultation', 'affiliate_public', 700.00, 450.00, NULL, true),
    ('99999999-9999-9999-9999-999999999902', '33333333-3333-3333-3333-333333333301', '55555555-5555-5555-5555-555555555501', 'Pelvic Ultrasound (USG)', 'affiliate_public', 1500.00, 950.00, NULL, true),
    ('99999999-9999-9999-9999-999999999903', '33333333-3333-3333-3333-333333333301', '55555555-5555-5555-5555-555555555501', 'Internal Margin Slab (Hidden from Affiliates)', 'internal_only', 1500.00, 950.00, 220.00, true),
    ('99999999-9999-9999-9999-999999999904', '33333333-3333-3333-3333-333333333302', '55555555-5555-5555-5555-555555555502', 'Metabolic Screening Bundle (HbA1c + TSH + CBC)', 'affiliate_public', 1350.00, 790.00, NULL, true)
ON CONFLICT (slab_id) DO NOTHING;

-- =====================================================================
-- 3. DIAGNOSTIC TEST CATALOG, PROVIDERS & CAPABILITIES (SLICE 3)
-- =====================================================================
INSERT INTO diagnostic_test_catalog (test_id, test_code, canonical_name, aliases, test_tier, standard_walk_in_rate) VALUES
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1', 'PELVIC_USG', 'Pelvic Ultrasound', ARRAY['USG Pelvis', 'Pelvic Scan', 'Ultrasound'], 'SPECIALIZED_IMAGING', 1500.00),
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa2', 'TSH', 'Thyroid Stimulating Hormone (TSH)', ARRAY['TSH Blood Test', 'Thyroid Test'], 'ROUTINE_PATHOLOGY', 400.00),
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa3', 'CBC', 'Complete Blood Picture', ARRAY['CBC Blood Test', 'CBP'], 'ROUTINE_PATHOLOGY', 350.00),
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa4', 'AMH', 'Anti-Mullerian Hormone (AMH)', ARRAY['AMH Test'], 'ROUTINE_PATHOLOGY', 1800.00),
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa5', 'PROLACTIN', 'Serum Prolactin', ARRAY['Prolactin'], 'ROUTINE_PATHOLOGY', 600.00),
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa6', 'HBA1C', 'Glycated Hemoglobin (HbA1c)', ARRAY['HbA1c', '3 Month Sugar Test'], 'ROUTINE_PATHOLOGY', 600.00)
ON CONFLICT (test_code) DO NOTHING;

INSERT INTO partner_providers (provider_id, tenant_id, provider_name, provider_type, specialization_code, pincode, serviceable_pincodes, supports_home_collection, affiliate_discount_pct, is_verified, is_active) VALUES
    -- Pincode 530026 (Gajuwaka / Vizag): Triggers HYBRID_IMAGING_PLUS_HOME_BLOOD + Hospital Exclusion testing
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb1', '11111111-1111-1111-1111-111111111101', 'Apollo Hospital Vizag', 'HOSPITAL', 'PARENTHOOD', '530026', ARRAY['530026', '530027'], false, 20.00, true, true),
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb2', NULL, 'Care Hospital Vizag', 'HOSPITAL', 'PARENTHOOD', '530026', ARRAY['530026'], false, 15.00, true, true),
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb3', NULL, 'Vijaya Diagnostics Gajuwaka', 'DIAGNOSTIC_LAB', 'PARENTHOOD', '530026', ARRAY['530026'], false, 30.00, true, true),
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb4', NULL, 'Thyrocare Doorstep Vizag', 'DIAGNOSTIC_LAB', 'PARENTHOOD', '530026', ARRAY['530026', '530002'], true, 35.00, true, true),
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb5', NULL, 'MedPlus Gajuwaka', 'PHARMACY', 'PARENTHOOD', '530026', ARRAY['530026'], false, 15.00, true, true),

    -- Pincode 530002 (Vizag Central): Triggers SINGLE_PHYSICAL_STOP (1 lab covers both imaging & blood)
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb6', '11111111-1111-1111-1111-111111111101', 'Dr. Anitha Rao (Apollo Central)', 'DOCTOR', 'PARENTHOOD', '530002', ARRAY['530002'], false, 20.00, true, true),
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb7', '11111111-1111-1111-1111-111111111101', 'Apollo Diagnostics Vizag Central', 'DIAGNOSTIC_LAB', 'PARENTHOOD', '530002', ARRAY['530002'], false, 25.00, true, true),
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb8', '11111111-1111-1111-1111-111111111101', 'Apollo Pharmacy MVP Colony', 'PHARMACY', 'PARENTHOOD', '530002', ARRAY['530002'], false, 15.00, true, true),

    -- Pincode 500081 (Madhapur / Hyderabad): Transformation vertical
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb9', '11111111-1111-1111-1111-111111111102', 'Apollo Sugar & Metabolic Clinic Hyd', 'HOSPITAL', 'TRANSFORMATION', '500081', ARRAY['500081'], false, 20.00, true, true),
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbb10', NULL, 'Thyrocare Doorstep Hyderabad', 'DIAGNOSTIC_LAB', 'TRANSFORMATION', '500081', ARRAY['500081'], true, 35.00, true, true)
ON CONFLICT (provider_id) DO NOTHING;

INSERT INTO provider_test_capabilities (provider_id, test_id, affiliate_rate, is_confirmed) VALUES
    -- Vijaya Diagnostics Gajuwaka (Imaging Only)
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb3', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1', 950.00, true),

    -- Thyrocare Doorstep Vizag (Routine Pathology with Home Collection)
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb4', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa2', 220.00, true),
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb4', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa3', 200.00, true),
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb4', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa4', 1200.00, true),
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb4', 'aaaaaaaa-aaaa
    -aaaa-aaaa-aaaaaaaaaaa5', 380.00, true),

    -- Apollo Diagnostics Vizag Central (Single-Stop: Imaging + Pathology)
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb7', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1', 1050.00, true),
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb7', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa2', 250.00, true),
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb7', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa3', 220.00, true),

    -- Thyrocare Doorstep Hyderabad (Transformation)
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbb10', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa2', 220.00, true),
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbb10', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa3', 200.00, true),
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbb10', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa6', 370.00, true)
ON CONFLICT (provider_id, test_id) DO NOTHING;

-- =====================================================================
-- 4. PATCHES: EMBEDDINGS, DRAFT ISOLATION, UNVERIFIED & LAB-ONLY PINCODE
-- =====================================================================

-- Populate deterministic 1536-dim vectors on rag_chunks so pgvector similarity checks do not fail on NULL
UPDATE rag_chunks
SET embedding = (SELECT array_agg(0.025::float4) FROM generate_series(1, 1536))::vector(1536)
WHERE chunk_id = '88888888-8888-8888-8888-888888888901' AND embedding IS NULL;

UPDATE rag_chunks
SET embedding = (SELECT array_agg((CASE WHEN g % 2 = 0 THEN 0.025 ELSE -0.025 END)::float4) FROM generate_series(1, 1536) AS g)::vector(1536)
WHERE chunk_id = '88888888-8888-8888-8888-888888888902' AND embedding IS NULL;

-- Patch A: Add a DRAFT condition to verify staging isolation in Slice 2 (must NEVER leak to Advisors)
INSERT INTO conditions (condition_id, specialization_id, canonical_name, synonyms, tinglish_keywords, clinical_summary, precautions, approval_status) VALUES
    (
        '55555555-5555-5555-5555-555555555503',
        '44444444-4444-4444-4444-444444444401',
        'Experimental Fertility Protocol (Unapproved)',
        ARRAY['ivf experimental'],
        ARRAY['ivf test'],
        'Draft protocol awaiting clinical curator sign-off.',
        'Draft only.',
        'DRAFT'
    )
ON CONFLICT (condition_id) DO NOTHING;

-- Patch B: Add an unverified clinic in 530026 (must NEVER appear) + a Lab-Only pincode (530016)
INSERT INTO partner_providers (provider_id, tenant_id, provider_name, provider_type, specialization_code, pincode, serviceable_pincodes, supports_home_collection, affiliate_discount_pct, is_verified, is_active) VALUES
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbb11', NULL, 'Unverified Local Scan Center', 'DIAGNOSTIC_LAB', 'PARENTHOOD', '530026', ARRAY['530026'], false, 40.00, false, true),
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbb12', NULL, 'Thyrocare Lab-Only Zone', 'DIAGNOSTIC_LAB', 'PARENTHOOD', '530016', ARRAY['530016'], true, 30.00, true, true)
ON CONFLICT (provider_id) DO NOTHING;

INSERT INTO provider_test_capabilities (provider_id, test_id, affiliate_rate, is_confirmed) VALUES
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbb12', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa2', 230.00, true),
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbb12', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa3', 210.00, true)
ON CONFLICT (provider_id, test_id) DO NOTHING;
