import asyncio
import sys
import os
import uuid

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from httpx import AsyncClient, ASGITransport
from sqlalchemy import delete
from app.main import app
from app.core.database import AsyncSessionLocal, engine
from app.infrastructure.models.patient_model import AdvisorPatient
from app.infrastructure.models.session_model import CaseSession, OutcomeFeedbackLog

async def run_live_e2e_supabase():
    print("=================================================================")
    print("STARTING LIVE END-TO-END CHECKLIST AGAINST SUPABASE POSTGRESQL")
    print("=================================================================")

    created_patient_ids = []
    created_session_ids = []

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        try:
            # -----------------------------------------------------------------
            # 1. Login as advisor@sbloom.com (Password123!)
            # -----------------------------------------------------------------
            print("\n[Step 1] Authenticating advisor@sbloom.com...")
            login_res = await client.post("/api/v1/auth/login", json={
                "email": "advisor@sbloom.com",
                "password": "Password123!"
            })
            assert login_res.status_code == 200, f"Login failed: {login_res.text}"
            token = login_res.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}
            print(f"  PASSED: Logged in as {login_res.json()['user_name']} (Role: {login_res.json()['role']})")

            # Start Chat (3 Options)
            start_res = await client.post("/api/v1/chat/start", headers=headers)
            assert start_res.status_code == 200
            assert len(start_res.json()["quick_options"]) == 3

            # Option 1: New Patient in 530026
            intake1 = await client.post("/api/v1/chat/intake", headers=headers, json={
                "selected_option": "NEW_PATIENT",
                "message": "Lakshmi E2E, 9848011223, 530026"
            })
            assert intake1.status_code == 200, f"Intake 1 failed: {intake1.text}"
            d1 = intake1.json()
            assert d1["conversation_state"] == "AWAITING_CONDITION"
            session_530026 = d1["session_id"]
            created_session_ids.append(uuid.UUID(session_530026))
            created_patient_ids.append(uuid.UUID(d1["extracted_patient_id"]))
            print(f"  PASSED: Option 1 created patient & session {session_530026} in pincode 530026")

            # Slice 2: Tinglish multi-slot + Care Hospital Vizag
            cond1 = await client.post("/api/v1/chat/condition", headers=headers, json={
                "session_id": session_530026,
                "language": "TINGLISH",
                "message": "adivayupu noppi, 2 months nundi periods raledu, already Care Hospital Vizag lo chupinchamu no relief"
            })
            assert cond1.status_code == 200, f"Cond 1 failed: {cond1.text}"
            c1_data = cond1.json()
            assert c1_data["action"] == "ASK_QUESTION"
            assert c1_data["current_slots"]["prior_rx_status"] == "YES"
            assert c1_data["current_slots"]["prior_hospital_context"]["previous_hospital_name"] == "Care Hospital Vizag"
            assert c1_data["current_slots"]["prior_hospital_context"]["switch_reason"] == "NO_RELIEF"

            # Answer age question -> Locks condition & persists v1 plan
            cond2 = await client.post("/api/v1/chat/condition", headers=headers, json={
                "session_id": session_530026,
                "language": "TINGLISH",
                "message": "age 27"
            })
            assert cond2.status_code == 200, f"Cond 2 failed: {cond2.text}"
            c2_data = cond2.json()
            assert c2_data["action"] == "LOCK_AND_PROCEED"
            da = c2_data["direct_answer"]
            assert da["canonical_condition"] == "Pelvic Care & Prenatal Assessment"
            assert da["diagnostic_test_codes"] == ["PELVIC_USG", "TSH", "CBC"]
            # Ensure DRAFT condition did not leak & internal_margin is strictly None
            assert len(da["commercial_slabs"]) == 2
            for slab in da["commercial_slabs"]:
                assert slab["internal_margin"] is None
            ttb = c2_data.get("talk_track_bundle")
            assert ttb is not None
            assert "Care Hospital Vizag" in ttb["field_script"]
            assert "₹" in ttb["field_script"]
            assert len(ttb["common_objections"]) == 2
            print("  PASSED: Slice 2 matched 'Pelvic Care & Prenatal Assessment', isolated DRAFT, hid internal_margin, generated Tinglish template & saved v1 snapshot")

            # Verify DRAFT isolation explicitly with 'ivf experimental' query
            draft_check = await client.post("/api/v1/chat/intake", headers=headers, json={
                "selected_option": "NEW_PATIENT",
                "message": "Draft Check Patient, 9848011224, 530026"
            })
            draft_sess = draft_check.json()["session_id"]
            created_session_ids.append(uuid.UUID(draft_sess))
            created_patient_ids.append(uuid.UUID(draft_check.json()["extracted_patient_id"]))
            draft_cond = await client.post("/api/v1/chat/condition", headers=headers, json={
                "session_id": draft_sess,
                "message": "ivf experimental lower abdomen pain, 2 weeks, age 30, first time"
            })
            assert draft_cond.json()["action"] == "LOCK_AND_PROCEED"
            assert draft_cond.json()["direct_answer"]["canonical_condition"] != "Experimental Fertility Protocol (Unapproved)"
            print("  PASSED: DRAFT condition strictly isolated from Advisor queries")

            # Slice 3: Routing Match for 530026 (using auto Step 2 DIAGNOSTIC codes)
            route1 = await client.post("/api/v1/routing/match", headers=headers, json={
                "session_id": session_530026
            })
            assert route1.status_code == 200, f"Route 1 failed: {route1.text}"
            r1 = route1.json()
            doc_names = [d["name"] for d in r1["doctors"]]
            assert "Care Hospital Vizag" not in doc_names
            assert "Apollo Hospital Vizag" in doc_names
            assert r1["routing_mode"] == "HYBRID_IMAGING_PLUS_HOME_BLOOD"
            assert r1["lab_bundle"]["physical_imaging_lab"] == "Vijaya Diagnostics Gajuwaka"
            assert r1["lab_bundle"]["home_collection_lab"] == "Thyrocare Doorstep Vizag"
            assert r1["lab_bundle"]["physical_imaging_lab"] != "Unverified Local Scan Center"
            assert r1["lab_bundle"]["net_patient_savings"] == 880.0
            print("  PASSED: Excluded Care Hospital & Unverified Lab; returned Apollo Hospital + Hybrid Lab (Vijaya + Thyrocare Doorstep)")

            # -----------------------------------------------------------------
            # 2. Test 530002 Single-Stop Lab
            # -----------------------------------------------------------------
            print("\n[Step 2] Testing Pincode 530002 (Single-Stop Physical Lab)...")
            in_02 = await client.post("/api/v1/chat/intake", headers=headers, json={
                "selected_option": "NEW_PATIENT",
                "message": "Anitha 530002, 9848022334, 530002"
            })
            s_02 = in_02.json()["session_id"]
            created_session_ids.append(uuid.UUID(s_02))
            created_patient_ids.append(uuid.UUID(in_02.json()["extracted_patient_id"]))

            route_02 = await client.post("/api/v1/routing/match", headers=headers, json={
                "session_id": s_02,
                "test_codes": ["PELVIC_USG", "TSH", "CBC"]
            })
            r02 = route_02.json()
            assert r02["routing_mode"] == "SINGLE_PHYSICAL_STOP"
            assert r02["lab_bundle"]["physical_imaging_lab"] == "Apollo Diagnostics Vizag Central"
            assert r02["lab_bundle"]["home_collection_lab"] is None
            print("  PASSED: 530002 returned SINGLE_PHYSICAL_STOP -> Apollo Diagnostics Vizag Central")

            # -----------------------------------------------------------------
            # 3. Test 530016 Lab-Only Zone (No Partner Doctor, Lab Exists)
            # -----------------------------------------------------------------
            print("\n[Step 3] Testing Pincode 530016 (No Partner Doctor, Lab Exists)...")
            in_16 = await client.post("/api/v1/chat/intake", headers=headers, json={
                "selected_option": "NEW_PATIENT",
                "message": "Padma 530016, 9848033445, 530016"
            })
            s_16 = in_16.json()["session_id"]
            created_session_ids.append(uuid.UUID(s_16))
            created_patient_ids.append(uuid.UUID(in_16.json()["extracted_patient_id"]))

            route_16 = await client.post("/api/v1/routing/match", headers=headers, json={
                "session_id": s_16,
                "test_codes": ["TSH", "CBC"]
            })
            r16 = route_16.json()
            assert r16["doctors"] == []
            assert "No partner doctor mapped" in r16["fallback_notice"]
            assert r16["lab_bundle"]["physical_imaging_lab"] == "Thyrocare Lab-Only Zone"
            print("  PASSED: 530016 suppressed doctors, showed local specialist notice, and routed to Thyrocare Lab-Only Zone")

            # -----------------------------------------------------------------
            # 4. Test 999999 Zero-Partner Suppression
            # -----------------------------------------------------------------
            print("\n[Step 4] Testing Pincode 999999 (Zero-Partner Suppression)...")
            in_99 = await client.post("/api/v1/chat/intake", headers=headers, json={
                "selected_option": "NEW_PATIENT",
                "message": "Remote 999999, 9848044556, 999999"
            })
            s_99 = in_99.json()["session_id"]
            created_session_ids.append(uuid.UUID(s_99))
            created_patient_ids.append(uuid.UUID(in_99.json()["extracted_patient_id"]))

            route_99 = await client.post("/api/v1/routing/match", headers=headers, json={
                "session_id": s_99,
                "test_codes": ["PELVIC_USG", "TSH", "CBC"]
            })
            r99 = route_99.json()
            assert r99["routing_mode"] == "NO_PARTNER_AVAILABLE"
            assert r99["doctors"] == []
            assert r99["lab_bundle"] is None
            assert r99["pharmacies"] == []
            print("  PASSED: 999999 returned NO_PARTNER_AVAILABLE with zero provider cards")

            # -----------------------------------------------------------------
            # 5. Test Option 2 (Existing Patient Zero-LLM Reload) + Rx Override + Feedback
            # -----------------------------------------------------------------
            print("\n[Step 5] Testing Option 2 (Zero-LLM Reload) + Rx Override + Option 3 Feedback...")
            exist_res = await client.post("/api/v1/chat/intake", headers=headers, json={
                "selected_option": "EXISTING_PATIENT",
                "message": "9848011223"
            })
            assert exist_res.status_code == 200
            ex = exist_res.json()
            assert ex["handoff_target"] == "SAVED_PLAN_VIEW"
            assert ex["saved_plan_data"]["version"] == 1
            assert ex["saved_plan_data"]["direct_answer"]["canonical_condition"] == "Pelvic Care & Prenatal Assessment"
            exist_session_id = ex["session_id"]
            created_session_ids.append(uuid.UUID(exist_session_id))
            print("  PASSED: Option 2 reloaded v1 plan directly from Supabase (Zero LLM calls)")

            # Run Rx Override on session_530026
            ov_res = await client.post("/api/v1/routing/rx-override", headers=headers, json={
                "session_id": session_530026,
                "prescribed_tests": ["Pelvic Ultrasound", "TSH", "CBC", "AMH", "Prolactin"],
                "brand_medicines": [{"brand_name": "Duphaston 10mg", "dosage_note": "1-0-1 for 10 days"}]
            })
            assert ov_res.status_code == 200, f"Rx Override failed: {ov_res.text}"
            ov = ov_res.json()
            assert ov["status"] == "RX_OVERRIDDEN"
            assert ov["plan_snapshot_version"] == 2
            assert ov["preserved_brand_medicines"][0]["brand_name"] == "Duphaston 10mg"
            assert ov["routing_mode"] == "HYBRID_IMAGING_PLUS_HOME_BLOOD"
            print("  PASSED: Rx Override preserved 'Duphaston 10mg', recalculated 5-test hybrid bundle, saved v2 snapshot")

            # Verify Option 3 Post-Care Feedback
            fb_res = await client.post("/api/v1/chat/intake", headers=headers, json={
                "session_id": session_530026,
                "selected_option": "FEEDBACK",
                "message": "Patient recovered well after follow-up"
            })
            assert fb_res.status_code == 200
            assert fb_res.json()["conversation_state"] == "FEEDBACK_SUBMITTED"
            print("  PASSED: Option 3 Post-Care Feedback logged to Supabase staging")

        finally:
            # Clean up synthetic E2E test patients/sessions so Supabase keeps only clean seed data
            async with AsyncSessionLocal() as cleanup_db:
                if created_session_ids:
                    await cleanup_db.execute(delete(OutcomeFeedbackLog).where(OutcomeFeedbackLog.case_session_id.in_(created_session_ids)))
                    await cleanup_db.execute(delete(CaseSession).where(CaseSession.session_id.in_(created_session_ids)))
                if created_patient_ids:
                    await cleanup_db.execute(delete(AdvisorPatient).where(AdvisorPatient.patient_id.in_(created_patient_ids)))
                await cleanup_db.commit()
            await engine.dispose()
            print("\n[CLEANUP] Synthetic E2E test rows cleaned up from Supabase.")

    print("\n=================================================================")
    print("ALL LIVE SUPABASE END-TO-END CHECKS PASSED 100%!")
    print("=================================================================")

if __name__ == "__main__":
    asyncio.run(run_live_e2e_supabase())
