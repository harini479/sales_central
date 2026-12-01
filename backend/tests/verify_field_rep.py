import asyncio
import uuid
import sys
import os
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.pool import StaticPool
from sqlalchemy import event, text

from app.core.database import Base, get_db
from app.core.fsm_database import get_fsm_db
from app.main import app
from app.core.security.password import PasswordHandler
from app.infrastructure.models.tenant_model import Tenant
from app.infrastructure.models.user_model import User
from app.infrastructure.models.field_rep import (
    RepDailyVisitQueue, PharmaCompetitorDrug, EnrichedB2BAccount,
    RepCommercialSlab, PreCallCardTemplate, ProductDisplacementPlaybook,
    RepPrivateCoachingNote
)
from app.infrastructure.repositories.field_rep_repo_impl import (
    FsmDataSourceImpl, VisitQueueRepoImpl, EnrichmentRepoImpl
)
from app.services.field_rep.account_enrichment_service import AccountEnrichmentService
from app.services.field_rep.account_scraper import PoliteAccountScraper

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

class NeverCalledScraper(PoliteAccountScraper):
    async def extract_specialties(self, website_url):
        raise AssertionError("Scraper must NOT be called on active 30-day cache hit!")

async def run_field_rep_unit_tests():
    print("--- STARTING FIELD REP COMPONENTS 1-4 UNIT & GUARDRAIL TESTS ---")

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # Create lightweight mock fsm_app_* tables in SQLite to test Component 1 & 2 SQL paths
        await conn.execute(text("""
            CREATE TABLE IF NOT EXISTS fsm_app_attendance (
                id TEXT PRIMARY KEY,
                employee_id TEXT NOT NULL,
                tenant_id TEXT NOT NULL,
                work_date DATE NOT NULL,
                punch_in_time TIMESTAMP,
                punch_out_time TIMESTAMP,
                status TEXT
            );
        """))
        await conn.execute(text("""
            CREATE TABLE IF NOT EXISTS fsm_app_field_visits (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                employee_id TEXT NOT NULL,
                target_type TEXT NOT NULL,
                target_name TEXT NOT NULL,
                target_identifier TEXT,
                visit_date DATE NOT NULL,
                discussion_notes TEXT,
                custom_fields TEXT,
                status TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """))
        await conn.execute(text("""
            CREATE TABLE IF NOT EXISTS fsm_app_tasks (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                assignee_id TEXT NOT NULL,
                title TEXT NOT NULL,
                priority TEXT NOT NULL,
                status TEXT NOT NULL
            );
        """))
        await conn.execute(text("""
            CREATE TABLE IF NOT EXISTS fsm_app_leads (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                field_visit_id TEXT NOT NULL,
                stage TEXT NOT NULL,
                interested_product_service TEXT
            );
        """))

    async def override_get_db():
        async with TestingSessionLocal() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_fsm_db] = override_get_db
    transport = ASGITransport(app=app)

    vizag_id = uuid.uuid4()
    hyd_id = uuid.uuid4()
    rep_vizag_id = uuid.uuid4()
    rep_vizag_peer_id = uuid.uuid4()
    rep_hyd_id = uuid.uuid4()
    adv_id = uuid.uuid4()
    curator_id = uuid.uuid4()
    emp_vizag_id = uuid.uuid4()
    today = date.today()

    async with TestingSessionLocal() as s:
        s.add_all([
            Tenant(tenant_id=vizag_id, org_name="Apollo", branch_name="Vizag", city="Visakhapatnam"),
            Tenant(tenant_id=hyd_id, org_name="Apollo", branch_name="Hyderabad", city="Hyderabad"),
        ])
        await s.flush()
        s.add_all([
            User(
                user_id=rep_vizag_id, email="rep.vizag@apollo.com",
                password_hash=PasswordHandler.hash_password("Pass123!"),
                full_name="Ramesh Vizag", role="INTERNAL_FIELD_REP",
                tenant_id=vizag_id, fsm_employee_id=emp_vizag_id
            ),
            User(
                user_id=rep_vizag_peer_id, email="rep2.vizag@apollo.com",
                password_hash=PasswordHandler.hash_password("Pass123!"),
                full_name="Suresh Vizag Peer", role="INTERNAL_FIELD_REP",
                tenant_id=vizag_id, fsm_employee_id=uuid.uuid4()
            ),
            User(
                user_id=rep_hyd_id, email="rep.hyd@apollo.com",
                password_hash=PasswordHandler.hash_password("Pass123!"),
                full_name="Suresh Hyd", role="INTERNAL_FIELD_REP",
                tenant_id=hyd_id, fsm_employee_id=uuid.uuid4()
            ),
            User(
                user_id=adv_id, email="advisor@sbloom.com",
                password_hash=PasswordHandler.hash_password("Pass123!"),
                full_name="Harini Advisor", role="ADVISOR", tenant_id=None
            ),
            User(
                user_id=curator_id, email="curator@sbloom.com",
                password_hash=PasswordHandler.hash_password("Pass123!"),
                full_name="Kavitha Curator", role="CLINICAL_CURATOR", tenant_id=None
            ),
        ])
        await s.flush()
        s.add_all([
            PharmaCompetitorDrug(
                tenant_id=vizag_id, disease_indication="PCOS / Luteal Support",
                incumbent_name="Competitor Brand X",
                alias_keywords=["brand x", "susten"],
                known_drawbacks=["Twice-daily dosing drop-off"],
                our_product_code="ORCA_PROGEST_SR",
                our_product_edge="Once-daily SR reduces nausea"
            ),
            RepCommercialSlab(
                tenant_id=vizag_id, our_product_code="ORCA_PROGEST_SR",
                target_type="HOSPITAL", slab_label="Vizag 10-Box Slab",
                ptr_rate_inr=245.00, bonus_scheme="10+1 Free | 18% Margin",
                visibility="internal_only"
            ),
            PreCallCardTemplate(
                tenant_id=vizag_id, our_product_code="ORCA_PROGEST_SR",
                target_type="HOSPITAL", lead_stage="NEW",
                behavior_cue="Clinical Peer — keep brief and consultative.",
                opener_template='"{client_name}, {last_note_hook}—can we run a 3-patient starter check?"'
            ),
            ProductDisplacementPlaybook(
                tenant_id=vizag_id, our_product_code="ORCA_PROGEST_SR",
                target_type="HOSPITAL", objection_category="PRICE_MARGIN",
                trigger_keywords=["rate ekkuva", "price margin pushback", "brand x"],
                pitch_flaw_diagnosis="Discussed PTR before establishing adherence value.",
                line_1_acknowledge="I respect your clinical trust in Brand X.",
                line_2_reframe="Our Vizag 10+1 slab matches per-patient cost while cutting drop-offs.",
                line_3_micro_close="Can we pilot 10 boxes this week?",
                embedding=[0.5] + [0.0] * 1023
            ),
        ])
        # Seed ON_LEAVE row + 2 scheduled visits + URGENT task in mock FSM
        await s.execute(text("""
            INSERT INTO fsm_app_attendance (id, employee_id, tenant_id, work_date, punch_in_time, status)
            VALUES (:id, :emp, :tid, :wd, NULL, 'ON_LEAVE')
        """), {"id": str(uuid.uuid4()), "emp": str(emp_vizag_id), "tid": str(vizag_id), "wd": today})

        v_apollo = str(uuid.uuid4())
        v_medcy = str(uuid.uuid4())
        await s.execute(text("""
            INSERT INTO fsm_app_field_visits (id, tenant_id, employee_id, target_type, target_name, target_identifier, visit_date, status, created_at)
            VALUES (:id1, :tid, :emp, 'CLINIC', 'Apollo Clinic', 'AC_01', :wd, 'SCHEDULED', '2026-12-08 08:00:00'),
                   (:id2, :tid, :emp, 'HOSPITAL', 'Medcy Hospital', 'MH_02', :wd, 'SCHEDULED', '2026-12-08 08:05:00')
        """), {"id1": v_apollo, "id2": v_medcy, "tid": str(vizag_id), "emp": str(emp_vizag_id), "wd": today})

        await s.execute(text("""
            INSERT INTO fsm_app_tasks (id, tenant_id, assignee_id, title, priority, status)
            VALUES (:id, :tid, :emp, 'Follow up Medcy Hospital HOD', 'URGENT', 'PENDING')
        """), {"id": str(uuid.uuid4()), "tid": str(vizag_id), "emp": str(emp_vizag_id)})

        # Seed COMPLETED historical visit with Brand X note for Aho-Corasick scan
        await s.execute(text("""
            INSERT INTO fsm_app_field_visits (id, tenant_id, employee_id, target_type, target_name, target_identifier, visit_date, discussion_notes, status)
            VALUES (:id, :tid, :emp, 'HOSPITAL', 'Medcy Hospital', 'MH_02', :wd, 'Dr. Kavitha prefers Brand X for PCOS', 'COMPLETED')
        """), {"id": str(uuid.uuid4()), "tid": str(vizag_id), "emp": str(emp_vizag_id), "wd": today - timedelta(days=3)})
        await s.commit()

    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        rep_tok = (await client.post("/api/v1/auth/login", json={"email": "rep.vizag@apollo.com", "password": "Pass123!"})).json()["access_token"]
        peer_tok = (await client.post("/api/v1/auth/login", json={"email": "rep2.vizag@apollo.com", "password": "Pass123!"})).json()["access_token"]
        hyd_tok = (await client.post("/api/v1/auth/login", json={"email": "rep.hyd@apollo.com", "password": "Pass123!"})).json()["access_token"]
        adv_tok = (await client.post("/api/v1/auth/login", json={"email": "advisor@sbloom.com", "password": "Pass123!"})).json()["access_token"]
        cur_tok = (await client.post("/api/v1/auth/login", json={"email": "curator@sbloom.com", "password": "Pass123!"})).json()["access_token"]

        rep_hdr = {"Authorization": f"Bearer {rep_tok}"}
        peer_hdr = {"Authorization": f"Bearer {peer_tok}"}
        hyd_hdr = {"Authorization": f"Bearer {hyd_tok}"}
        adv_hdr = {"Authorization": f"Bearer {adv_tok}"}
        cur_hdr = {"Authorization": f"Bearer {cur_tok}"}

        # 1. Role Isolation: ADVISOR gets 403
        r_adv = await client.post("/api/v1/rep/morning-checkin", headers=adv_hdr)
        assert r_adv.status_code == 403
        print("PASSED [C1]: ADVISOR JWT blocked with 403 Forbidden.")

        # 2. ON_LEAVE ignored -> NOT_PUNCHED_IN & URGENT task sorts Medcy Hospital first
        r_chk = await client.post("/api/v1/rep/morning-checkin", headers=rep_hdr)
        assert r_chk.status_code == 200
        chk = r_chk.json()
        assert chk["shift_state"] == "NOT_PUNCHED_IN"
        assert chk["visits"][0]["client_name"] == "Medcy Hospital"
        assert chk["visits"][0]["priority_flag"] == "URGENT"
        assert chk["visits"][0]["visit_order"] == 1
        medcy_qid = chk["visits"][0]["queue_id"]
        print("PASSED [C1]: ON_LEAVE ignored (NOT_PUNCHED_IN) & URGENT task sorted Medcy Hospital to #1.")

        # 3. Idempotent sync preserves COMPLETED status
        async with TestingSessionLocal() as s:
            await s.execute(text("UPDATE rep_daily_visit_queue SET brief_status = 'COMPLETED' WHERE queue_id = :qid"), {"qid": uuid.UUID(medcy_qid).hex})
            await s.commit()
        r_chk2 = await client.post("/api/v1/rep/morning-checkin", headers=rep_hdr)
        assert r_chk2.json()["visits"][0]["brief_status"] == "COMPLETED"
        assert len(r_chk2.json()["visits"]) == 2
        print("PASSED [C1]: Idempotent re-sync preserved COMPLETED status with zero duplicates.")

        # 4. Component 2: Aho-Corasick scan, 30-day Cache Hit skips scraper, Zero-website MANUAL_FALLBACK, Cross-Tenant Isolation
        async with TestingSessionLocal() as s:
            enr_service = AccountEnrichmentService(
                fsm_source=FsmDataSourceImpl(s),
                queue_repo=VisitQueueRepoImpl(s),
                enrichment_repo=EnrichmentRepoImpl(s),
                scraper=NeverCalledScraper(rate_limit_seconds=0),
            )
            res_fsm = await enr_service.enrich_visit_queue_item(
                vizag_id, uuid.UUID(medcy_qid), "Medcy Hospital", "HOSPITAL", "MH_02", "ORCA_PROGEST_SR", None
            )
            assert res_fsm["detected_incumbents"] == ["Competitor Brand X"]
            assert res_fsm["enrichment_source"] == "FSM_ONLY"
            await s.commit()

            # Second call hits 30-day cache and skips scraper
            res_cache = await enr_service.enrich_visit_queue_item(
                vizag_id, uuid.UUID(medcy_qid), "Medcy Hospital", "HOSPITAL", "MH_02", "ORCA_PROGEST_SR", "https://example.com"
            )
            assert res_cache["enrichment_source"] == "CACHE"

            # Zero-website standalone clinic with 0 history -> MANUAL_FALLBACK
            res_fb = await enr_service.enrich_visit_queue_item(
                vizag_id, uuid.UUID(chk["visits"][1]["queue_id"]), "Standalone Clinic", "CLINIC", None, "ORCA_PROGEST_SR", None
            )
            assert res_fb["enrichment_source"] == "MANUAL_FALLBACK"
            assert res_fb["detected_incumbents"] == ["Competitor Brand X"]

            # Cross-tenant cache check: Hyd cannot see Vizag cache
            hyd_cache = await EnrichmentRepoImpl(s).get_cached_account(hyd_id, "Medcy Hospital", "HOSPITAL")
            assert hyd_cache is None
        print("PASSED [C2]: pyahocorasick match, 30-day cache hit skipping scraper, MANUAL_FALLBACK & cross-tenant cache isolation.")

        # 5. Component 3: <=75 word cap, masked_by_default slab, cross-tenant 404
        r_brief = await client.get(f"/api/v1/rep/brief/{medcy_qid}", headers=rep_hdr)
        assert r_brief.status_code == 200
        brief = r_brief.json()
        assert len(brief["bullets"]) == 4
        assert brief["word_count"] <= 75
        assert brief["bullets"][3]["masked_by_default"] is True
        assert brief["bullets"][3]["visibility"] == "internal_only"

        r_cross = await client.get(f"/api/v1/rep/brief/{medcy_qid}", headers=hyd_hdr)
        assert r_cross.status_code == 404
        print(f"PASSED [C3]: 30s card ({brief['word_count']} words <= 75), masked internal_only slab, cross-branch blocked (404).")

        # 6. Component 4: 3-Mode Splitter + Tinglish Normalization + Low-Confidence PENDING_REVIEW
        d_prod = await client.post("/api/v1/rep/decompose", headers=rep_hdr, json={
            "queue_id": medcy_qid, "action_trigger": "A", "raw_text": "What is the PTR dosage and bonus slab?"
        })
        assert d_prod.json()["detected_mode"] == "PRODUCT_ONLY"

        d_beh = await client.post("/api/v1/rep/decompose", headers=rep_hdr, json={
            "queue_id": medcy_qid, "action_trigger": "B", "raw_text": "Doctor said I already trust my regular brand"
        })
        assert d_beh.json()["detected_mode"] == "BEHAVIORAL_ONLY"
        assert d_beh.json()["adjusted_talk_track"] is not None

        d_both = await client.post("/api/v1/rep/decompose", headers=rep_hdr, json={
            "queue_id": medcy_qid, "action_trigger": "B", "raw_text": "rate ekkuva, give 15% margin otherwise sticking with Brand X"
        })
        assert d_both.json()["detected_mode"] == "BOTH"
        assert d_both.json()["direct_answer"] is not None
        assert d_both.json()["adjusted_talk_track"] is not None
        assert d_both.json()["curator_status"] == "MAPPED"

        # Novel unmapped objection -> PENDING_REVIEW (<0.72)
        d_novel = await client.post("/api/v1/rep/decompose", headers=rep_hdr, json={
            "queue_id": medcy_qid, "action_trigger": "B", "raw_text": "Hospital committee meets only in Q4 next year"
        })
        assert d_novel.json()["curator_status"] == "PENDING_REVIEW"
        print("PASSED [C4]: 3-mode splitter (PRODUCT_ONLY, BEHAVIORAL_ONLY, BOTH) & PENDING_REVIEW staging verified.")

        # 7. Component 5: Private Rep-Only Meeting Coach Privacy & Deterministic Scoring Audits
        async with TestingSessionLocal() as s:
            logs_before = (await s.execute(text("SELECT COUNT(*) FROM rep_rejection_logs"))).scalar()

        # Zero audio / zero transcript columns check
        col_names = {c.name for c in RepPrivateCoachingNote.__table__.columns}
        assert "transcript_text" not in col_names
        assert not any(k in col_names for k in ("audio", "audio_url", "recording", "blob"))

        # Role Boundary: ADVISOR & CLINICAL_CURATOR get 403
        for bad_hdr in (adv_hdr, cur_hdr):
            r_deny = await client.post("/api/v1/rep/private-debrief", headers=bad_hdr, json={
                "queue_id": medcy_qid,
                "transcript_text": "Doctor, I understand your patients need comfort.",
                "duration_seconds": 60,
            })
            assert r_deny.status_code == 403

        # Strong empathy + clinical proof -> coverage_score == 1.0
        r_good = await client.post("/api/v1/rep/private-debrief", headers=rep_hdr, json={
            "queue_id": medcy_qid,
            "transcript_text": "Good morning doctor, I understand patients worry about gastric nausea. Once-daily SR reduces drop-off.",
            "duration_seconds": 145,
        })
        assert r_good.status_code == 200
        g_data = r_good.json()
        assert g_data["coverage_score"] == 1.0
        assert g_data["privacy_badge"] == "Private to You Only • Audio Not Stored"

        # Premature PTR/bonus in opening 35% -> lower coverage score & warning
        r_premature = await client.post("/api/v1/rep/private-debrief", headers=rep_hdr, json={
            "queue_id": medcy_qid,
            "transcript_text": "We have PTR 245 bonus slab right away before discussing morning schedule with staff today later.",
            "duration_seconds": 90,
        })
        assert r_premature.status_code == 200
        p_data = r_premature.json()
        assert p_data["coverage_score"] < 1.0
        assert any("opening 35%" in item.lower() for item in p_data["missed_brief_points"])

        # Two-Rep Isolation: same-branch peer Vizag rep gets debrief == None
        r_peer = await client.get(f"/api/v1/rep/private-debrief/{medcy_qid}", headers=peer_hdr)
        assert r_peer.status_code == 200
        assert r_peer.json()["debrief"] is None

        # Owner still sees latest own debrief
        r_own = await client.get(f"/api/v1/rep/private-debrief/{medcy_qid}", headers=rep_hdr)
        assert r_own.status_code == 200
        assert r_own.json()["debrief"]["coaching_id"] == p_data["coaching_id"]

        # Curator staging table untouched
        async with TestingSessionLocal() as s:
            logs_after = (await s.execute(text("SELECT COUNT(*) FROM rep_rejection_logs"))).scalar()
        assert logs_after == logs_before
        print("PASSED [C5]: Private Coach two-rep isolation, 403 role boundary, zero-transcript schema & 35% slab guard verified.")

    print("\n===========================================================")
    print("ALL FIELD REP COMPONENT 1-5 UNIT & GUARDRAIL TESTS PASSED!")
    print("===========================================================")

if __name__ == "__main__":
    asyncio.run(run_field_rep_unit_tests())
