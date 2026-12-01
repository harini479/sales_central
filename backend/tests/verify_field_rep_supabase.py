import asyncio
import sys
import os
import uuid

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from httpx import AsyncClient, ASGITransport
from sqlalchemy import delete, text, update
from app.main import app
from app.core.config import settings
from app.core.database import AsyncSessionLocal, engine
from app.core.security.password import PasswordHandler
from app.infrastructure.models.field_rep import (
    RepDailyVisitQueue, RepRejectionLog, RepPrivateCoachingNote
)
from app.infrastructure.models.user_model import User

async def run_field_rep_supabase_e2e():
    print("=================================================================")
    print("STARTING LIVE SUPABASE E2E CHECKLIST: FIELD REP (COMPONENTS 1-5)")
    print("=================================================================")

    created_walkin_ids = []
    created_log_ids = []
    created_coaching_ids = []
    peer_user_id = None
    medcy_qid = uuid.UUID("c5000000-0000-0000-0000-000000000001")
    clinic_qid = uuid.UUID("c5000000-0000-0000-0000-000000000002")

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        try:
            # 1. Verify ADVISOR & bad webhook key are strictly blocked (403)
            adv_login = await client.post("/api/v1/auth/login", json={
                "email": "advisor@sbloom.com",
                "password": "Password123!"
            })
            adv_hdr = {"Authorization": f"Bearer {adv_login.json()['access_token']}"}
            adv_rep = await client.post("/api/v1/rep/morning-checkin", headers=adv_hdr)
            assert adv_rep.status_code == 403
            print("  PASSED: ADVISOR blocked from /api/v1/rep/* (403 Forbidden)")

            bad_wh = await client.post(
                "/api/v1/rep/morning-checkin/webhook",
                headers={"X-Internal-Service-Key": "wrong_key"},
                json={
                    "employee_id": "e0000000-0000-0000-0000-000000000001",
                    "tenant_id": "11111111-1111-1111-1111-111111111101",
                    "work_date": "2026-12-10",
                    "punch_in_time": "2026-12-10T09:00:00Z",
                },
            )
            assert bad_wh.status_code == 403

            good_wh = await client.post(
                "/api/v1/rep/morning-checkin/webhook",
                headers={"X-Internal-Service-Key": settings.INTERNAL_SYNC_SECRET},
                json={
                    "employee_id": "e0000000-0000-0000-0000-000000000001",
                    "tenant_id": "11111111-1111-1111-1111-111111111101",
                    "work_date": "2026-12-10",
                    "punch_in_time": "2026-12-10T09:00:00Z",
                },
            )
            assert good_wh.status_code == 200, good_wh.text
            assert good_wh.json()["status"] == "SYNCED"
            assert good_wh.json()["visit_count"] >= 4
            print("  PASSED [WEBHOOK]: Internal check-in webhook authenticated and synced queue")

            # 2. Authenticate Internal Field Rep (rep.vizag@apollo.com)
            rep_login = await client.post("/api/v1/auth/login", json={
                "email": "rep.vizag@apollo.com",
                "password": "Password123!"
            })
            assert rep_login.status_code == 200
            assert rep_login.json()["role"] == "INTERNAL_FIELD_REP"
            rep_hdr = {"Authorization": f"Bearer {rep_login.json()['access_token']}"}
            print("  PASSED: Logged in as Ramesh Vizag Rep (INTERNAL_FIELD_REP)")

            # 3. Component 1: Morning Check-In (DEMO_FALLBACK + rollover + completion idempotency)
            chk_res = await client.post("/api/v1/rep/morning-checkin", headers=rep_hdr)
            assert chk_res.status_code == 200, chk_res.text
            chk = chk_res.json()
            assert chk["shift_state"] == "DEMO_FALLBACK"
            assert chk["visit_count"] >= 4
            assert chk["visits"][0]["client_name"] == "Medcy Hospital"
            assert chk["visits"][0]["priority_flag"] == "URGENT"

            comp_res = await client.patch(f"/api/v1/rep/visit/{medcy_qid}/complete", headers=rep_hdr)
            assert comp_res.status_code == 200
            assert comp_res.json()["brief_status"] == "COMPLETED"

            chk2_res = await client.post("/api/v1/rep/morning-checkin", headers=rep_hdr)
            assert chk2_res.status_code == 200
            assert chk2_res.json()["visits"][0]["brief_status"] == "COMPLETED"
            print(f"  PASSED [C1]: Morning Check-In loaded {chk['visit_count']} Vizag visits & preserved COMPLETED state")

            # 4. Component 3: 30-Second Brief + Masked Margin + No Hyderabad Leak
            brief_res = await client.get(f"/api/v1/rep/brief/{medcy_qid}", headers=rep_hdr)
            assert brief_res.status_code == 200, brief_res.text
            brief = brief_res.json()
            assert len(brief["bullets"]) == 4
            assert brief["word_count"] <= 75
            assert brief["bullets"][3]["masked_by_default"] is True
            assert "Hyderabad" not in brief["bullets"][3]["text"]
            assert "Vizag" in brief["bullets"][3]["text"]
            print(f"  PASSED [C3]: 30s Card ({brief['word_count']} words <= 75), Vizag slab masked_by_default=True")

            # 5. Component 1 & 2: Ad-Hoc Walk-In + Manual Incumbent Confirmation
            walkin_res = await client.post("/api/v1/rep/walk-in-visit", headers=rep_hdr, json={
                "client_name": "KGH WalkIn Clinic",
                "target_type": "CLINIC",
                "our_product_code": "ORCA_PROGEST_SR"
            })
            assert walkin_res.status_code == 200
            walkin_qid = walkin_res.json()["queue_id"]
            created_walkin_ids.append(uuid.UUID(walkin_qid))

            inc_res = await client.patch(f"/api/v1/rep/visit/{walkin_qid}/incumbent", headers=rep_hdr, json={
                "incumbent_product": "Duphaston 10mg"
            })
            assert inc_res.status_code == 200
            assert inc_res.json()["incumbent_product"] == "Duphaston 10mg"
            print("  PASSED [C1/C2]: Walk-in created and manual incumbent confirmed")

            # 6. Component 4: All 3 Modes (PRODUCT_ONLY, BEHAVIORAL_ONLY on CLINIC, BOTH) + PENDING_REVIEW + Feedback
            d_prod = await client.post("/api/v1/rep/decompose", headers=rep_hdr, json={
                "queue_id": str(medcy_qid),
                "action_trigger": "A",
                "raw_text": "What is the PTR dosage and bonus slab?"
            })
            assert d_prod.status_code == 200, d_prod.text
            dp = d_prod.json()
            assert dp["detected_mode"] == "PRODUCT_ONLY"
            assert dp["direct_answer"] is not None
            assert dp["adjusted_talk_track"] is None
            created_log_ids.append(uuid.UUID(dp["log_id"]))

            d_clinic = await client.post("/api/v1/rep/decompose", headers=rep_hdr, json={
                "queue_id": str(clinic_qid),
                "action_trigger": "B",
                "raw_text": "Patients feel gastric nausea vastundi with Brand X"
            })
            assert d_clinic.status_code == 200, d_clinic.text
            dc = d_clinic.json()
            assert dc["detected_mode"] == "BEHAVIORAL_ONLY"
            assert dc["curator_status"] == "MAPPED"
            assert dc["adjusted_talk_track"] is not None
            created_log_ids.append(uuid.UUID(dc["log_id"]))

            dec_res = await client.post("/api/v1/rep/decompose", headers=rep_hdr, json={
                "queue_id": str(medcy_qid),
                "action_trigger": "B",
                "raw_text": "rate ekkuva, give 15% margin otherwise sticking with Brand X"
            })
            assert dec_res.status_code == 200, dec_res.text
            dec = dec_res.json()
            assert dec["detected_mode"] == "BOTH"
            assert dec["curator_status"] == "MAPPED"
            assert dec["direct_answer"] is not None
            assert dec["adjusted_talk_track"] is not None
            created_log_ids.append(uuid.UUID(dec["log_id"]))

            d_novel = await client.post("/api/v1/rep/decompose", headers=rep_hdr, json={
                "queue_id": str(medcy_qid),
                "action_trigger": "B",
                "raw_text": "Hospital procurement board meets only next fiscal Q4"
            })
            assert d_novel.status_code == 200, d_novel.text
            dn = d_novel.json()
            assert dn["curator_status"] == "PENDING_REVIEW"
            created_log_ids.append(uuid.UUID(dn["log_id"]))

            fb_res = await client.patch(f"/api/v1/rep/logs/{dec['log_id']}/feedback", headers=rep_hdr, json={
                "rep_outcome_feedback": "FOLLOWUP_BOOKED"
            })
            assert fb_res.status_code == 200
            assert fb_res.json()["rep_outcome_feedback"] == "FOLLOWUP_BOOKED"
            print("  PASSED [C4]: All 3 modes (PRODUCT_ONLY, BEHAVIORAL_ONLY, BOTH) + PENDING_REVIEW + feedback verified")

            # 7. Conversational FSM Bot Endpoints (/rep/chat/start & /rep/chat)
            c_start = await client.post("/api/v1/rep/chat/start", headers=rep_hdr)
            assert c_start.status_code == 200
            cs_data = c_start.json()
            assert len(cs_data["quick_options"]) >= 6

            c_brief = await client.post("/api/v1/rep/chat", headers=rep_hdr, json={
                "message": "Medcy Hospital",
                "queue_id": str(medcy_qid),
                "action": "SELECT_VISIT"
            })
            assert c_brief.status_code == 200
            assert c_brief.json()["response_type"] == "BRIEF_CARD"
            assert c_brief.json()["brief_card"]["client_name"] == "Medcy Hospital"

            c_direct = await client.post("/api/v1/rep/chat", headers=rep_hdr, json={
                "message": "What is Vizag Hospital PTR and bonus slab for Orca Progest SR?"
            })
            assert c_direct.status_code == 200
            assert c_direct.json()["response_type"] == "COACH_RESPONSE"
            assert c_direct.json()["coach_result"]["direct_answer"] is not None

            # 8. Batch 4-Card Pitch Deck Endpoint (GET /api/v1/rep/briefs/today)
            deck_res = await client.get("/api/v1/rep/briefs/today", headers=rep_hdr)
            assert deck_res.status_code == 200
            deck = deck_res.json()
            assert len(deck["cards"]) >= 4
            assert all(len(c["bullets"]) == 4 and c["word_count"] <= 75 for c in deck["cards"])
            print(f"  PASSED [DECK/BOT]: /rep/briefs/today returned {len(deck['cards'])} Pitch Deck cards + conversational bot verified")

            # 9. Component 5: Private Rep-Only Meeting Coach (Live Supabase + FORCE RLS + Two-Rep Isolation)
            async with AsyncSessionLocal() as db_audit:
                cols_res = await db_audit.execute(text("""
                    SELECT column_name
                    FROM information_schema.columns
                    WHERE table_name = 'rep_private_coaching_notes'
                """))
                db_cols = {r[0] for r in cols_res.fetchall()}
                assert "coaching_id" in db_cols
                assert "transcript_text" not in db_cols
                assert not any(k in db_cols for k in ("audio", "audio_url", "recording", "blob"))

                rls_res = await db_audit.execute(text("""
                    SELECT relforcerowsecurity FROM pg_class WHERE relname = 'rep_private_coaching_notes'
                """))
                assert rls_res.scalar() is True

                # Create temporary same-branch peer rep in Vizag (11111111-...-01)
                peer_user_id = uuid.uuid4()
                peer_email = f"rep.peer.{peer_user_id.hex[:8]}@apollo.com"
                db_audit.add(User(
                    user_id=peer_user_id,
                    email=peer_email,
                    password_hash=PasswordHandler.hash_password("Password123!"),
                    full_name="Peer Vizag Rep",
                    role="INTERNAL_FIELD_REP",
                    tenant_id=uuid.UUID("11111111-1111-1111-1111-111111111101"),
                    fsm_employee_id=uuid.uuid4(),
                    status="ACTIVE",
                ))
                logs_before = (await db_audit.execute(text("SELECT COUNT(*) FROM rep_rejection_logs"))).scalar()
                await db_audit.commit()

            cur_login = await client.post("/api/v1/auth/login", json={
                "email": "curator@sbloom.com",
                "password": "Password123!"
            })
            cur_hdr = {"Authorization": f"Bearer {cur_login.json()['access_token']}"}
            peer_login = await client.post("/api/v1/auth/login", json={
                "email": peer_email,
                "password": "Password123!"
            })
            peer_hdr = {"Authorization": f"Bearer {peer_login.json()['access_token']}"}

            # Role Boundary: ADVISOR & CLINICAL_CURATOR get 403
            for bad_hdr in (adv_hdr, cur_hdr):
                deny_res = await client.post("/api/v1/rep/private-debrief", headers=bad_hdr, json={
                    "queue_id": str(medcy_qid),
                    "transcript_text": "Good morning doctor, I understand patients comfort matters.",
                    "duration_seconds": 60,
                })
                assert deny_res.status_code == 403

            # Owner submits strong debrief + premature slab debrief
            c5_good = await client.post("/api/v1/rep/private-debrief", headers=rep_hdr, json={
                "queue_id": str(medcy_qid),
                "transcript_text": "Good morning doctor, I understand your patients prefer once-daily SR matrix to avoid gastric nausea.",
                "duration_seconds": 145,
            })
            assert c5_good.status_code == 200, c5_good.text
            g5 = c5_good.json()
            assert g5["coverage_score"] == 1.0
            assert g5["privacy_badge"] == "Private to You Only • Audio Not Stored"
            created_coaching_ids.append(uuid.UUID(g5["coaching_id"]))

            c5_premature = await client.post("/api/v1/rep/private-debrief", headers=rep_hdr, json={
                "queue_id": str(medcy_qid),
                "transcript_text": "We have PTR 245 bonus strip scheme available before we discuss your patient follow-up workflow.",
                "duration_seconds": 75,
            })
            assert c5_premature.status_code == 200, c5_premature.text
            p5 = c5_premature.json()
            assert p5["coverage_score"] < 1.0
            assert any("opening 35%" in item.lower() for item in p5["missed_brief_points"])
            created_coaching_ids.append(uuid.UUID(p5["coaching_id"]))

            # Two-Rep Isolation: peer Vizag rep gets null
            peer_get = await client.get(f"/api/v1/rep/private-debrief/{medcy_qid}", headers=peer_hdr)
            assert peer_get.status_code == 200
            assert peer_get.json()["debrief"] is None

            # Owner reads latest own debrief + confirms Curator queue untouched
            own_get = await client.get(f"/api/v1/rep/private-debrief/{medcy_qid}", headers=rep_hdr)
            assert own_get.status_code == 200
            assert own_get.json()["debrief"]["coaching_id"] == p5["coaching_id"]

            async with AsyncSessionLocal() as db_check:
                logs_after = (await db_check.execute(text("SELECT COUNT(*) FROM rep_rejection_logs"))).scalar()
            assert logs_after == logs_before
            print("  PASSED [C5]: Private Coach FORCE RLS, Two-Rep Isolation, 403 roles & Zero-Transcript schema verified")

        finally:
            async with AsyncSessionLocal() as cleanup_db:
                if created_coaching_ids:
                    await cleanup_db.execute(delete(RepPrivateCoachingNote).where(RepPrivateCoachingNote.coaching_id.in_(created_coaching_ids)))
                if peer_user_id:
                    await cleanup_db.execute(delete(User).where(User.user_id == peer_user_id))
                if created_log_ids:
                    await cleanup_db.execute(delete(RepRejectionLog).where(RepRejectionLog.log_id.in_(created_log_ids)))
                if created_walkin_ids:
                    await cleanup_db.execute(delete(RepDailyVisitQueue).where(RepDailyVisitQueue.queue_id.in_(created_walkin_ids)))
                await cleanup_db.execute(
                    update(RepDailyVisitQueue)
                    .where(RepDailyVisitQueue.queue_id.in_([medcy_qid, clinic_qid]))
                    .values(brief_status="READY")
                )
                await cleanup_db.commit()
            await engine.dispose()
            print("\n[CLEANUP] Synthetic Field Rep test rows cleaned up from Supabase.")

    print("\n=================================================================")
    print("ALL LIVE SUPABASE FIELD REP E2E CHECKS PASSED 100%!")
    print("=================================================================")

if __name__ == "__main__":
    asyncio.run(run_field_rep_supabase_e2e())
