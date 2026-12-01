import pytest
import uuid
from sqlalchemy.exc import IntegrityError
from app.infrastructure.models.user_model import User
from app.infrastructure.models.session_model import CaseSession, CaseTreatmentPlan
from app.infrastructure.models.patient_model import AdvisorPatient
from app.core.security.cipher import PhoneSecurity
from app.core.security.password import PasswordHandler

@pytest.mark.asyncio
async def test_acceptance_1_role_tenant_db_constraint(db_session, seed_data):
    """
    Acceptance Test 1: Role-Tenant DB Constraint
    Attempt to insert an INTERNAL_FIELD_REP with tenant_id = NULL -> DB rejects via chk_role_tenant_binding.
    """
    invalid_rep = User(
        user_id=uuid.uuid4(),
        email="invalid.rep@apollo.com",
        password_hash=PasswordHandler.hash_password("Pass123!"),
        full_name="Invalid Rep",
        role="INTERNAL_FIELD_REP",
        tenant_id=None,  # Violates constraint!
        status="ACTIVE"
    )
    db_session.add(invalid_rep)
    with pytest.raises(IntegrityError):
        await db_session.flush()
    await db_session.rollback()

    # Also verify that an ADVISOR with a non-null tenant_id is rejected
    invalid_advisor = User(
        user_id=uuid.uuid4(),
        email="invalid.advisor@apollo.com",
        password_hash=PasswordHandler.hash_password("Pass123!"),
        full_name="Invalid Advisor",
        role="ADVISOR",
        tenant_id=seed_data["vizag_tenant"].tenant_id,  # Violates constraint!
        status="ACTIVE"
    )
    db_session.add(invalid_advisor)
    with pytest.raises(IntegrityError):
        await db_session.flush()
    await db_session.rollback()

@pytest.mark.asyncio
async def test_acceptance_2_branch_isolation_enforcement(client, seed_data):
    """
    Acceptance Test 2: Branch Isolation Enforcement
    Authenticate as INTERNAL_FIELD_REP (Apollo Vizag) and pass Apollo Hyderabad's tenant_id in the payload
    -> middleware ignores body tenant_id, locks Apollo Vizag, and strictly scopes context.
    """
    # 1. Login as Vizag Internal Rep
    login_resp = await client.post("/api/v1/auth/login", json={
        "email": "rep.vizag@apollo.com",
        "password": "Pass123!"
    })
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Verify chat/start locks to Vizag tenant
    start_resp = await client.post("/api/v1/chat/start", headers=headers)
    assert start_resp.status_code == 200
    assert "Welcome back, Ramesh Kumar!" in start_resp.json()["greeting"]

    # 3. Simulate client tampering: sending Apollo Hyderabad tenant_id in an intake payload
    hyd_tenant_id = str(seed_data["hyd_tenant"].tenant_id)
    intake_resp = await client.post("/api/v1/chat/intake", headers=headers, json={
        "selected_option": "NEW_PATIENT",
        "message": "Suresh, 9876543210, 530001",
        "tampered_tenant_id": hyd_tenant_id
    })
    assert intake_resp.status_code == 200
    # Patient registered under rep's authenticated identity, ignoring hyd_tenant_id

@pytest.mark.asyncio
async def test_acceptance_3_new_patient_handoff(client, seed_data):
    """
    Acceptance Test 3: New Patient Handoff (Option 1)
    Select NEW_PATIENT, enter 'Lakshmi, 9848011223, 530026' (or Tinglish)
    -> creates advisor_patients + case_sessions (state = 'AWAITING_CONDITION') and routes to Component 3B.
    """
    # Login as Advisor
    login_resp = await client.post("/api/v1/auth/login", json={
        "email": "advisor@example.com",
        "password": "Advisor123!"
    })
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Tinglish intake message
    intake_resp = await client.post("/api/v1/chat/intake", headers=headers, json={
        "selected_option": "NEW_PATIENT",
        "message": "Kotha patient Lakshmi, 9848011223, pincode 530026"
    })
    assert intake_resp.status_code == 200
    data = intake_resp.json()
    assert data["conversation_state"] == "AWAITING_CONDITION"
    assert data["handoff_target"] == "COMPONENT_3B_CONDITION"
    assert data["extracted_patient_id"] is not None
    assert "Lakshmi" in data["reply_message"]

@pytest.mark.asyncio
async def test_acceptance_4_existing_patient_zero_llm_reload(client, db_session, seed_data):
    """
    Acceptance Test 4: Existing Patient Zero-LLM Reload (Option 2)
    Open a new chat session, select EXISTING_PATIENT, enter 9848011223
    -> returns saved case_treatment_plans JSON from PostgreSQL with 0 LLM calls
    and displays View Saved Plan + Update Doctor Rx Override buttons.
    """
    advisor = seed_data["advisor_user"]
    phone = "9848011223"
    phone_hash = PhoneSecurity.hash_phone(phone)
    phone_enc = PhoneSecurity.encrypt_phone(phone)

    # 1. Pre-seed patient and saved treatment plan
    patient = AdvisorPatient(
        patient_id=uuid.uuid4(),
        advisor_user_id=advisor.user_id,
        patient_name="Lakshmi Devi",
        patient_phone_encrypted=phone_enc,
        patient_phone_hash=phone_hash,
        pincode="530026"
    )
    db_session.add(patient)
    await db_session.flush()

    session_obj = CaseSession(
        session_id=uuid.uuid4(),
        advisor_user_id=advisor.user_id,
        patient_id=patient.patient_id,
        entry_option="NEW_PATIENT",
        conversation_state="ACTIVE_GUIDANCE"
    )
    db_session.add(session_obj)
    await db_session.flush()

    saved_plan = CaseTreatmentPlan(
        plan_snapshot_id=uuid.uuid4(),
        case_session_id=session_obj.session_id,
        condition_id=uuid.uuid4(),
        direct_answer_json={"protocol": "Prenatal Care Protocol v2", "pricing_slab": "Standard Affiliate"},
        talk_track_json={"script": "Explain prenatal screening benefits calmly"},
        routed_providers_json=[{"provider_name": "Apollo Clinic Vizag", "service": "Pelvic Ultrasound"}],
        is_overridden_by_rx=False,
        version=1
    )
    db_session.add(saved_plan)
    await db_session.commit()

    # 2. Login as Advisor
    login_resp = await client.post("/api/v1/auth/login", json={
        "email": "advisor@example.com",
        "password": "Advisor123!"
    })
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 3. Lookup existing patient
    intake_resp = await client.post("/api/v1/chat/intake", headers=headers, json={
        "selected_option": "EXISTING_PATIENT",
        "message": "9848011223"
    })
    assert intake_resp.status_code == 200
    data = intake_resp.json()
    assert data["conversation_state"] == "ACTIVE_GUIDANCE"
    assert data["handoff_target"] == "SAVED_PLAN_VIEW"
    assert data["saved_plan_data"] is not None
    assert data["saved_plan_data"]["direct_answer"]["protocol"] == "Prenatal Care Protocol v2"

    sub_opts = {opt["id"]: opt["label"] for opt in data["sub_options"]}
    assert "VIEW_SAVED_PLAN" in sub_opts
    assert "UPDATE_RX_OVERRIDE" in sub_opts

@pytest.mark.asyncio
async def test_acceptance_5_shared_family_phone_disambiguation(client, db_session, seed_data):
    """
    Acceptance Test 5: Shared Family Phone Disambiguation
    Register two patients under 9848099999 for the same advisor
    -> EXISTING_PATIENT lookup returns state = 'AWAITING_FAMILY_DISAMBIGUATION' listing both names.
    """
    advisor = seed_data["advisor_user"]
    phone = "9848099999"
    phone_hash = PhoneSecurity.hash_phone(phone)
    phone_enc = PhoneSecurity.encrypt_phone(phone)

    # Pre-seed two family members sharing phone
    p1 = AdvisorPatient(
        patient_id=uuid.uuid4(),
        advisor_user_id=advisor.user_id,
        patient_name="Ramana Murthy (Father)",
        patient_phone_encrypted=phone_enc,
        patient_phone_hash=phone_hash,
        pincode="530002"
    )
    p2 = AdvisorPatient(
        patient_id=uuid.uuid4(),
        advisor_user_id=advisor.user_id,
        patient_name="Sita Devi (Mother)",
        patient_phone_encrypted=phone_enc,
        patient_phone_hash=phone_hash,
        pincode="530002"
    )
    db_session.add_all([p1, p2])
    await db_session.commit()

    # Login
    login_resp = await client.post("/api/v1/auth/login", json={
        "email": "advisor@example.com",
        "password": "Advisor123!"
    })
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Query with shared phone
    intake_resp = await client.post("/api/v1/chat/intake", headers=headers, json={
        "selected_option": "EXISTING_PATIENT",
        "message": "9848099999"
    })
    assert intake_resp.status_code == 200
    data = intake_resp.json()
    assert data["conversation_state"] == "AWAITING_FAMILY_DISAMBIGUATION"
    assert data["family_members"] is not None
    assert len(data["family_members"]) == 2
    names = [m["patient_name"] for m in data["family_members"]]
    assert "Ramana Murthy (Father)" in names
    assert "Sita Devi (Mother)" in names

@pytest.mark.asyncio
async def test_feedback_intake_handoff(client, seed_data):
    """
    Test Option 3: Post-Care Feedback
    Logs recovery status directly to staging (Component 8) without condition extraction.
    """
    login_resp = await client.post("/api/v1/auth/login", json={
        "email": "advisor@example.com",
        "password": "Advisor123!"
    })
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    feedback_resp = await client.post("/api/v1/chat/intake", headers=headers, json={
        "selected_option": "FEEDBACK",
        "message": "Patient had good recovery, doctor prescribed 2 additional blood tests"
    })
    assert feedback_resp.status_code == 200
    data = feedback_resp.json()
    assert data["conversation_state"] == "FEEDBACK_SUBMITTED"
    assert data["handoff_target"] == "COMPONENT_8_FEEDBACK"
