import asyncio
import uuid
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.pool import StaticPool
from sqlalchemy import event

from app.core.database import Base, get_db
from app.main import app
from app.core.security.password import PasswordHandler
from app.infrastructure.models.tenant_model import Tenant
from app.infrastructure.models.user_model import User
from app.infrastructure.models.patient_model import AdvisorPatient
from app.infrastructure.models.session_model import CaseSession
from app.infrastructure.models.knowledge import (
    Specialization, Condition, TreatmentPlan, TreatmentPlanStep, CommercialSlab, HierarchyNode, RagChunk
)
from app.services.condition_engine.output_audit_gate import OutputAuditGate

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"

test_engine = create_async_engine(
    TEST_DB_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

@event.listens_for(test_engine.sync_engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()

TestingSessionLocal = async_sessionmaker(
    bind=test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False
)

async def run_slice2_tests():
    print("--- STARTING ACCEPTANCE VERIFICATION FOR SLICE 2 ---")

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("[INIT] Slice 2 Database Schema initialized.")

    async def override_get_db():
        async with TestingSessionLocal() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        # 1. Seed Master Data: Specialization, Condition, 6-Stage Plan, Slabs, and Advisor
        advisor_user_id = uuid.uuid4()
        patient_id = uuid.uuid4()
        session_id = uuid.uuid4()
        cond_id = uuid.uuid4()

        async with TestingSessionLocal() as session:
            adv = User(
                user_id=advisor_user_id,
                email="advisor@example.com",
                password_hash=PasswordHandler.hash_password("Advisor123!"),
                full_name="Harini Advisor",
                role="ADVISOR",
                tenant_id=None,
                referral_slug="HARINI2026"
            )
            session.add(adv)
            await session.flush()

            patient = AdvisorPatient(
                patient_id=patient_id,
                advisor_user_id=advisor_user_id,
                patient_name="Lakshmi",
                patient_phone_encrypted="enc_token",
                patient_phone_hash="hash_token",
                pincode="530026"
            )
            session.add(patient)
            await session.flush()

            cs = CaseSession(
                session_id=session_id,
                advisor_user_id=advisor_user_id,
                patient_id=patient_id,
                entry_option="NEW_PATIENT",
                conversation_state="AWAITING_CONDITION",
                questions_asked=0
            )
            session.add(cs)
            await session.flush()

            # Specialization: Parenthood (Janmasethu)
            spec = Specialization(code="PARENTHOOD", name="Parenthood (Janmasethu)")
            session.add(spec)
            await session.flush()

            # Condition: Pelvic Inflammatory & Prenatal Care
            cond = Condition(
                condition_id=cond_id,
                specialization_id=spec.specialization_id,
                canonical_name="Pelvic Care & Prenatal Assessment",
                synonyms=["lower abdomen pain", "pelvic pain", "kadupu noppi"],
                tinglish_keywords=["periods raledu", "noppi"],
                clinical_summary="Comprehensive maternal and pelvic assessment protocol.",
                precautions="Immediate doctor evaluation required before invasive interventions.",
                approval_status="APPROVED"
            )
            session.add(cond)
            await session.flush()

            # 6-Stage Care Loop
            plan = TreatmentPlan(condition_id=cond_id, title="Janmasethu 6-Stage Pathway", approval_status="APPROVED")
            session.add(plan)
            await session.flush()

            stages = [
                (1, "CONSULTATION", "Doctor", "Initial consultation and baseline clinical history.", ["CONS-01"]),
                (2, "DIAGNOSTIC", "Diagnostic Lab", "Pelvic Ultrasound and routine blood chemistry.", ["USG-PELVIC", "CBC"]),
                (3, "TREATMENT", "Attending Doctor", "Doctor reviews imaging and diagnostic findings.", []),
                (4, "PHARMACY", "Pharmacy", "Dispenses subsidized vitamins and prescribed therapies.", []),
                (5, "FOLLOW_UP", "Attending Doctor", "2-week recovery reassessment.", []),
                (6, "REPEAT_TEST", "Diagnostic Lab", "Secondary marker test only if clinically advised.", ["HCG-QUANT"])
            ]
            for num, stg, act, txt, codes in stages:
                session.add(TreatmentPlanStep(
                    plan_id=plan.plan_id,
                    step_number=num,
                    stage_type=stg,
                    actor_type=act,
                    guidance_text=txt,
                    indicative_test_codes=codes
                ))

            # Commercial Slabs: Public Affiliate vs Internal
            slab1 = CommercialSlab(
                condition_id=cond_id,
                item_name="Pelvic Ultrasound (USG)",
                visibility_tier="affiliate_public",
                walk_in_rate=1500.00,
                affiliate_rate=950.00,
                internal_margin=None
            )
            slab2 = CommercialSlab(
                condition_id=cond_id,
                item_name="Complete Blood Picture (CBC)",
                visibility_tier="affiliate_public",
                walk_in_rate=450.00,
                affiliate_rate=250.00,
                internal_margin=None
            )
            session.add_all([slab1, slab2])
            await session.commit()
        print("[SEED] Slice 2 Knowledge Base, 6-Stage Care Loop & Commercial Slabs seeded.")

        # Authenticate Advisor
        login_res = await client.post("/api/v1/auth/login", json={"email": "advisor@example.com", "password": "Advisor123!"})
        token = login_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # TEST-S2-01: Red-Flag Immediate Bypass
        print("\n--- TEST-S2-01: Red-Flag Immediate Bypass ---")
        rf_resp = await client.post("/api/v1/chat/condition", headers=headers, json={
            "session_id": str(session_id),
            "message": "Patient having sudden heavy bleeding and dizziness"
        })
        assert rf_resp.status_code == 200
        rf_data = rf_resp.json()
        assert rf_data["action"] == "RED_FLAG_EMERGENCY"
        assert rf_data["questions_asked"] == 0
        assert rf_data["alert_card"] is not None
        assert "URGENT" in rf_data["alert_card"]["title"]
        print("PASSED: Red-flag detected. Questions halted, emergency referral card returned.")

        # TEST-S2-02: Multi-Slot Extraction (Tinglish) & Zero Repeated Questions
        print("\n--- TEST-S2-02: Multi-Slot Extraction & Zero Repeated Questions ---")
        slot_resp = await client.post("/api/v1/chat/condition", headers=headers, json={
            "session_id": str(session_id),
            "message": "Lower abdomen lo pain undi, 2 months nundi periods raledu, age 27"
        })
        assert slot_resp.status_code == 200
        slot_data = slot_resp.json()
        slots = slot_data["current_slots"]
        assert slots["symptom_location"] == "lower abdomen"
        assert "2 months" in slots["duration_and_stage"]
        assert slots["patient_age_band"] == "27 yrs"
        assert slot_data["action"] == "ASK_QUESTION"
        # Since clinical symptoms were filled, next question asks prior_rx_status
        assert "consulted" in slot_data["reply_message"].lower() or "doctor" in slot_data["reply_message"].lower()
        print("PASSED: Extracted 3 slots simultaneously in Tinglish. Targeted next unfilled slot without repeating.")

        # TEST-S2-03: Prior Hospital Switch Exclusion
        print("\n--- TEST-S2-03: Prior Hospital Switch Exclusion ---")
        prior_resp = await client.post("/api/v1/chat/condition", headers=headers, json={
            "session_id": str(session_id),
            "message": "Yes, she has a prescription from Care Hospital Vizag, taking tablets for 10 days with no relief"
        })
        assert prior_resp.status_code == 200
        prior_data = prior_resp.json()
        prior_slots = prior_data["current_slots"]
        assert prior_slots["prior_rx_status"] == "YES"
        assert "Care Hospital" in prior_slots["prior_hospital_context"]["previous_hospital_name"]
        assert prior_slots["prior_hospital_context"]["switch_reason"] == "NO_RELIEF"
        # All slots satisfied -> locks & proceeds
        assert prior_data["action"] == "LOCK_AND_PROCEED"
        print("PASSED: Captured previous_hospital_name='Care Hospital' and switch_reason='NO_RELIEF' for second-opinion exclusion.")

        # TEST-S2-04: Hard 7-Question Cap & Consecutive Unknowns Exit
        print("\n--- TEST-S2-04: Hard 7-Question Cap & Unknown Exit ---")
        # Create fresh session for cap test
        cap_session_id = uuid.uuid4()
        async with TestingSessionLocal() as session:
            s_cap = CaseSession(
                session_id=cap_session_id,
                advisor_user_id=advisor_user_id,
                patient_id=patient_id,
                entry_option="NEW_PATIENT",
                conversation_state="AWAITING_CONDITION",
                questions_asked=5
            )
            session.add(s_cap)
            await session.commit()

        # Reply with uncertainty twice
        unk1 = await client.post("/api/v1/chat/condition", headers=headers, json={
            "session_id": str(cap_session_id),
            "message": "not sure about that"
        })
        assert unk1.json()["action"] == "ASK_QUESTION"
        unk2 = await client.post("/api/v1/chat/condition", headers=headers, json={
            "session_id": str(cap_session_id),
            "message": "she doesn't know, teliyadu"
        })
        # 2nd consecutive unknown forces clean exit
        assert unk2.json()["action"] == "LOCK_AND_PROCEED"
        print("PASSED: 2 consecutive unknowns exited cleanly without deadlocking.")

        # TEST-S2-05: Affiliate Tier & Zero-Trust Output Audit & Deterministic Templates
        print("\n--- TEST-S2-05: Affiliate Tier, Deterministic Templates & Zero-Trust Output Audit ---")
        da = prior_data["direct_answer"]
        assert da is not None
        assert len(da["commercial_slabs"]) == 2
        for slab in da["commercial_slabs"]:
            assert slab["internal_margin"] is None
            assert slab["affiliate_rate"] < slab["walk_in_rate"]
        ttb = prior_data.get("talk_track_bundle")
        assert ttb is not None
        assert "summary" in ttb and "field_script" in ttb and "clinical_disclaimer" in ttb
        assert len(ttb["common_objections"]) == 2
        assert "Care Hospital" in ttb["field_script"]
        assert "₹" in ttb["field_script"]
        print(f"PASSED: Commercial slabs & deterministic template bundle verified (with second-opinion framing & ₹ savings).")

        # Verify OutputAuditGate blocks prescriptive language
        test_violation = "Patient should take tablet Metformin 500mg twice daily."
        passed, _, meta = OutputAuditGate.audit_talk_track(test_violation)
        assert passed is False
        assert "Prescriptive medical language detected" in meta["violation"]
        print(f"PASSED: Zero-Trust OutputAuditGate successfully intercepted and blocked unauthorized prescription: '{meta['violation']}'")

    print("\n=======================================================")
    print("ALL 5 SLICE 2 ACCEPTANCE CRITERIA VERIFIED & PASSED!")
    print("=======================================================")

if __name__ == "__main__":
    asyncio.run(run_slice2_tests())
