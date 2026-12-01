-- Seed 007: Dummy Test Data for Internal Field Rep Architecture (Components 1-4)
-- Binds rep.vizag@apollo.com (22222222-...-03) strictly to Apollo Vizag (11111111-...-01).
-- Includes Apollo Hyderabad (11111111-...-02) control records to verify cross-branch isolation.

-- Link rep.vizag@apollo.com to a mock FSM employee_id
UPDATE users
SET fsm_employee_id = 'e0000000-0000-0000-0000-000000000001'
WHERE user_id = '22222222-2222-2222-2222-222222222203';

-- 1. Competitor Drug & Referral Center Signatures
INSERT INTO pharma_competitor_drugs (
    incumbent_id, tenant_id, disease_indication, incumbent_name, alias_keywords,
    known_drawbacks, our_product_code, our_product_edge, is_active
) VALUES
    (
        'c1000000-0000-0000-0000-000000000001',
        '11111111-1111-1111-1111-111111111101', -- Apollo Vizag
        'PCOS / Luteal Support',
        'Competitor Brand X (Twice-Daily)',
        ARRAY['brand x', 'susten', 'duphaston', 'twice-daily', 'progesterone bid'],
        ARRAY['Twice-daily dosing drop-off', 'Gastric nausea complaints'],
        'ORCA_PROGEST_SR',
        'Once-daily SR matrix reduces nausea & improves patient adherence',
        TRUE
    ),
    (
        'c1000000-0000-0000-0000-000000000002',
        '11111111-1111-1111-1111-111111111101', -- Apollo Vizag
        'IVF / IUI Fertility Referral',
        'City Fertility Center',
        ARRAY['city fertility', 'nova ivf', 'oasis', 'rival ivf'],
        ARRAY['No post-cycle patient return guarantee', 'Opaque referral updates'],
        'BABY_IVF_REFERRAL',
        'Guaranteed obstetric patient return + transparent cycle milestone dashboard',
        TRUE
    ),
    (
        'c1000000-0000-0000-0000-000000000003',
        '11111111-1111-1111-1111-111111111102', -- Apollo Hyderabad (Isolation Control)
        'PCOS / Luteal Support',
        'Hyd Competitor Brand Y',
        ARRAY['brand y'],
        ARRAY['High pill burden'],
        'ORCA_PROGEST_SR',
        'Hyderabad exclusive SR profile',
        TRUE
    )
ON CONFLICT (incumbent_id) DO NOTHING;

-- 2. Branch-Locked B2B Commercial Slabs (rep_commercial_slabs)
INSERT INTO rep_commercial_slabs (
    slab_id, tenant_id, our_product_code, target_type, slab_label, ptr_rate_inr, bonus_scheme, visibility, is_active
) VALUES
    ('c2000000-0000-0000-0000-000000000001', '11111111-1111-1111-1111-111111111101', 'ORCA_PROGEST_SR', 'HOSPITAL', 'Vizag Hospital 10-Box Starter Slab', 245.00, '10 + 1 Free Strip | 18% Net Margin', 'internal_only', TRUE),
    ('c2000000-0000-0000-0000-000000000002', '11111111-1111-1111-1111-111111111101', 'ORCA_PROGEST_SR', 'CLINIC', 'Vizag Clinic 3-Patient Trial Pack', 260.00, '5 + 1 Sample Pack | 14% Margin', 'internal_only', TRUE),
    ('c2000000-0000-0000-0000-000000000003', '11111111-1111-1111-1111-111111111101', 'ORCA_PROGEST_SR', 'CHEMIST', 'Vizag Chemist Fast-Mover Slab', 235.00, '10 + 2 Free Strips | 22% Margin', 'internal_only', TRUE),
    ('c2000000-0000-0000-0000-000000000004', '11111111-1111-1111-1111-111111111101', 'BABY_IVF_REFERRAL', 'DIAGNOSTIC_LAB', 'Vizag IVF Lab Co-Management Tie-Up', NULL, 'Priority Slot + Post-Cycle Referral Credit', 'internal_only', TRUE),
    ('c2000000-0000-0000-0000-000000000005', '11111111-1111-1111-1111-111111111102', 'ORCA_PROGEST_SR', 'HOSPITAL', 'Hyderabad Secret Slab (Must Not Leak to Vizag)', 210.00, '25% Hyd Margin', 'internal_only', TRUE)
ON CONFLICT (tenant_id, our_product_code, target_type) DO NOTHING;

-- 3. Persona & Tone Matrix Templates
INSERT INTO pre_call_card_templates (
    template_id, tenant_id, our_product_code, target_type, lead_stage, behavior_cue, opener_template, is_active
) VALUES
    (
        'c3000000-0000-0000-0000-000000000001',
        '11111111-1111-1111-1111-111111111101',
        'ORCA_PROGEST_SR',
        'HOSPITAL',
        'QUALIFIED',
        'Departmental Ally — focus on protocol consistency & post-visit outcome.',
        '"{client_name}, {last_note_hook}—can we start a 10-patient SR tolerability log this week?"',
        TRUE
    ),
    (
        'c3000000-0000-0000-0000-000000000002',
        '11111111-1111-1111-1111-111111111101',
        'ORCA_PROGEST_SR',
        'CLINIC',
        'NEW',
        'Clinical Peer — zero hard sell; ask 1 adherence question first.',
        '"{client_name}, {last_note_hook}—how are your PCOS patients handling twice-daily dosing?"',
        TRUE
    ),
    (
        'c3000000-0000-0000-0000-000000000003',
        '11111111-1111-1111-1111-111111111101',
        'ORCA_PROGEST_SR',
        'CHEMIST',
        'PROPOSAL_SENT',
        'ROI Stock Partner — highlight nearby OB-GYN demand & fast turnover.',
        '"{client_name}, nearby clinics are switching to Orca SR—shall we stock the starter slab?"',
        TRUE
    ),
    (
        'c3000000-0000-0000-0000-000000000004',
        '11111111-1111-1111-1111-111111111101',
        'BABY_IVF_REFERRAL',
        'DIAGNOSTIC_LAB',
        'NEW',
        'ROI Partner — emphasize zero patient poaching & seamless lab sync.',
        '"{client_name}, our IVF referral desk routes pre-cycle panels directly back to your lab."',
        TRUE
    )
ON CONFLICT (tenant_id, our_product_code, target_type, lead_stage) DO NOTHING;

-- 4. Pre-Warmed Enriched B2B Accounts (30-Day Cache)
INSERT INTO enriched_b2b_accounts (
    account_id, tenant_id, fsm_target_identifier, client_name, target_type, website_url,
    detected_specialties, detected_incumbents, last_visit_summary, visit_history_count, enrichment_source
) VALUES
    (
        'c4000000-0000-0000-0000-000000000001',
        '11111111-1111-1111-1111-111111111101',
        'MEDCY_VIZAG_01',
        'Medcy Hospital',
        'HOSPITAL',
        NULL,
        ARRAY['OB-GYN & Maternity', 'Fertility & IVF'],
        ARRAY['Competitor Brand X (Twice-Daily)'],
        'OB-GYN HOD noted 3 patients reported gastric nausea on Competitor Brand X',
        4,
        'FSM_ONLY'
    ),
    (
        'c4000000-0000-0000-0000-000000000002',
        '11111111-1111-1111-1111-111111111101',
        'APOLLO_CLINIC_02',
        'Apollo Clinic',
        'CLINIC',
        NULL,
        ARRAY['OB-GYN & Maternity'],
        ARRAY['Competitor Brand X (Twice-Daily)'],
        NULL,
        0,
        'MANUAL_FALLBACK'
    ),
    (
        'c4000000-0000-0000-0000-000000000003',
        '11111111-1111-1111-1111-111111111101',
        'VIJAYA_LAB_03',
        'Vijaya Lab',
        'DIAGNOSTIC_LAB',
        NULL,
        ARRAY['Diagnostics & Pathology'],
        ARRAY['City Fertility Center'],
        'Lab head open to bundled AMH + Prolactin referral tie-up',
        2,
        'FSM_ONLY'
    ),
    (
        'c4000000-0000-0000-0000-000000000004',
        '11111111-1111-1111-1111-111111111101',
        'MEDPLUS_04',
        'MedPlus',
        'CHEMIST',
        NULL,
        ARRAY['Retail Pharmacy'],
        ARRAY['Competitor Brand X (Twice-Daily)'],
        'Asked for higher strip margin before committing 10 boxes',
        3,
        'FSM_ONLY'
    )
ON CONFLICT (tenant_id, client_name, target_type) DO NOTHING;

-- 5. Daily Visit Queue Seed for Today (DEMO_FALLBACK testing for rep.vizag@apollo.com)
INSERT INTO rep_daily_visit_queue (
    queue_id, tenant_id, rep_user_id, fsm_visit_id, fsm_target_identifier,
    visit_date, visit_order, priority_flag, client_name, target_type, lead_stage,
    our_product_code, incumbent_product, brief_status
) VALUES
    (
        'c5000000-0000-0000-0000-000000000001',
        '11111111-1111-1111-1111-111111111101',
        '22222222-2222-2222-2222-222222222203',
        'f5000000-0000-0000-0000-000000000001',
        'MEDCY_VIZAG_01',
        CURRENT_DATE, 1, 'URGENT', 'Medcy Hospital', 'HOSPITAL', 'QUALIFIED',
        'ORCA_PROGEST_SR', 'Competitor Brand X (Twice-Daily)', 'READY'
    ),
    (
        'c5000000-0000-0000-0000-000000000002',
        '11111111-1111-1111-1111-111111111101',
        '22222222-2222-2222-2222-222222222203',
        'f5000000-0000-0000-0000-000000000002',
        'APOLLO_CLINIC_02',
        CURRENT_DATE, 2, 'HIGH', 'Apollo Clinic', 'CLINIC', 'NEW',
        'ORCA_PROGEST_SR', 'Competitor Brand X (Twice-Daily)', 'READY'
    ),
    (
        'c5000000-0000-0000-0000-000000000003',
        '11111111-1111-1111-1111-111111111101',
        '22222222-2222-2222-2222-222222222203',
        'f5000000-0000-0000-0000-000000000003',
        'VIJAYA_LAB_03',
        CURRENT_DATE, 3, 'NORMAL', 'Vijaya Lab', 'DIAGNOSTIC_LAB', 'NEW',
        'BABY_IVF_REFERRAL', 'City Fertility Center', 'READY'
    ),
    (
        'c5000000-0000-0000-0000-000000000004',
        '11111111-1111-1111-1111-111111111101',
        '22222222-2222-2222-2222-222222222203',
        'f5000000-0000-0000-0000-000000000004',
        'MEDPLUS_04',
        CURRENT_DATE, 4, 'NORMAL', 'MedPlus', 'CHEMIST', 'PROPOSAL_SENT',
        'ORCA_PROGEST_SR', 'Competitor Brand X (Twice-Daily)', 'READY'
    )
ON CONFLICT (fsm_visit_id) DO UPDATE SET visit_date = EXCLUDED.visit_date;

-- 6. Component 4 Playbooks (Seeded with deterministic non-null VECTOR(1024), re-embedded via BAAI/bge-m3)
INSERT INTO product_displacement_playbooks (
    playbook_id, tenant_id, our_product_code, target_type, objection_category,
    trigger_keywords, pitch_flaw_diagnosis, line_1_acknowledge, line_2_reframe, line_3_micro_close, embedding, is_active
) VALUES
    (
        'c6000000-0000-0000-0000-000000000001',
        '11111111-1111-1111-1111-111111111101',
        'ORCA_PROGEST_SR',
        'HOSPITAL',
        'INCUMBENT_LOYALTY',
        ARRAY['already writing', 'trust brand', 'brand x', 'regular brand', 'happy with current'],
        'Led with switching brands instead of solving patient dosing drop-off.',
        'Doctor, I completely respect your strong clinical trust in Brand X.',
        'Where our SR matrix helps is specifically for those 20% of PCOS patients who skip the evening dose or complain of gastric nausea.',
        'Could we reserve Orca SR just for your next 3 nausea-sensitive patients this week?',
        (SELECT array_agg(0.025::float4) FROM generate_series(1, 1024))::vector(1024),
        TRUE
    ),
    (
        'c6000000-0000-0000-0000-000000000002',
        '11111111-1111-1111-1111-111111111101',
        'ORCA_PROGEST_SR',
        'HOSPITAL',
        'PRICE_MARGIN',
        ARRAY['rate ekkuva', 'costly', 'margin takkuva', 'price margin pushback', 'discount'],
        'Discussed PTR rate before establishing once-daily adherence value and bonus strip ROI.',
        'I understand budget and hospital margin efficiency matter for every formulary addition.',
        'With our Vizag 10+1 starter slab, effective per-patient therapy cost matches standard twice-daily regimens while cutting drop-offs.',
        'Shall I share the 10-box starter slab sheet with your pharmacy lead for a 2-week trial?',
        (SELECT array_agg((CASE WHEN g % 2 = 0 THEN 0.025 ELSE -0.025 END)::float4) FROM generate_series(1, 1024) AS g)::vector(1024),
        TRUE
    ),
    (
        'c6000000-0000-0000-0000-000000000003',
        '11111111-1111-1111-1111-111111111101',
        'ORCA_PROGEST_SR',
        'CHEMIST',
        'PRICE_MARGIN',
        ARRAY['stock slow', 'margin takkuva', 'rate ekkuva', '15% margin', 'price margin pushback'],
        'Asked for stocking commitment without showing nearby OB-GYN pull-through.',
        'Fair point—you only want fast-moving inventory on your shelf.',
        'Two nearby clinics are testing Orca SR this week, and our Vizag Chemist 10+2 slab gives you 22% net margin.',
        'Can we place a low-risk 5-box starter allocation with full return support if unsold in 45 days?',
        (SELECT array_agg(0.025::float4) FROM generate_series(1, 1024))::vector(1024),
        TRUE
    ),
    (
        'c6000000-0000-0000-0000-000000000004',
        '11111111-1111-1111-1111-111111111101',
        'BABY_IVF_REFERRAL',
        'DIAGNOSTIC_LAB',
        'PATIENT_RETENTION',
        ARRAY['patient lose', 'patients return avvara', 'patient retention concern', 'poaching'],
        'Pitched IVF referral tie-up before assuring diagnostic & obstetric patient return.',
        'Protecting your clinic and lab relationship with every patient is non-negotiable.',
        'Our referral protocol strictly locks pre-cycle diagnostics and post-conception ANC back to your center with automated milestone alerts.',
        'Would a written co-management pledge on 2 complex cases build confidence to pilot this month?',
        (SELECT array_agg(0.025::float4) FROM generate_series(1, 1024))::vector(1024),
        TRUE
    ),
    (
        'c6000000-0000-0000-0000-000000000005',
        '11111111-1111-1111-1111-111111111101',
        'ORCA_PROGEST_SR',
        'CLINIC',
        'SIDE_EFFECT_FEAR',
        ARRAY['nausea vastundi', 'gastric', 'side effect', 'side effects', 'side effect tolerance doubt', 'brand x'],
        'Pitched SR switch broadly without addressing gastric nausea & evening dose drop-off first.',
        'Doctor, gastric comfort is the top reason patients abandon luteal support midway.',
        'Orca Progest SR uses a sustained-release matrix that avoids peak-dose nausea spikes seen with twice-daily formulations.',
        'Could we evaluate Orca SR on your next 3 PCOS patients who complained of gastric side effects?',
        (SELECT array_agg(0.025::float4) FROM generate_series(1, 1024))::vector(1024),
        TRUE
    )
ON CONFLICT (playbook_id) DO NOTHING;
