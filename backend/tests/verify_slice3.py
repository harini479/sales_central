import asyncio
import uuid
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.pool import StaticPool
from sqlalchemy import event, select

from app.core.database import Base, get_db
from app.main import app
from app.core.security.password import PasswordHandler
from app.infrastructure.models.user_model import User
from app.infrastructure.models.patient_model import AdvisorPatient
from app.infrastructure.models.session_model import CaseSession, CaseTreatmentPlan
from app.infrastructure.models.routing import (
    PartnerProvider, DiagnosticTestCatalog, ProviderTestCapability,
    PrescriptionOverride, LabRoutingBundle
)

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

async def run_slice3_tests():
    print("--- STARTING ACCEPTANCE VERIFICATION FOR SLICE 3 ---")

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("[INIT] Slice 3 Database Schema initialized.")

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
        # 1. Seed Master Catalog: Tests, Providers, Capabilities, User, Patient
        advisor_user_id = uuid.uuid4()
        patient_id = uuid.uuid4()
        session_id = uuid.uuid4()

        # Tests
        usg_test = DiagnosticTestCatalog(
            test_id=uuid.uuid4(),
            test_code="PELVIC_USG",
            canonical_name="Pelvic Ultrasound",
            aliases=["USG Pelvis", "Pelvic Scan"],
            test_tier="SPECIALIZED_IMAGING",
            standard_walk_in_rate=1500.00
        )
        tsh_test = DiagnosticTestCatalog(
            test_id=uuid.uuid4(),
            test_code="TSH",
            canonical_name="Thyroid Stimulating Hormone (TSH)",
            aliases=["TSH Blood Test", "Thyroid"],
            test_tier="ROUTINE_PATHOLOGY",
            standard_walk_in_rate=400.00
        )
        cbc_test = DiagnosticTestCatalog(
            test_id=uuid.uuid4(),
            test_code="CBC",
            canonical_name="Complete Blood Picture",
            aliases=["CBC Blood Test"],
            test_tier="ROUTINE_PATHOLOGY",
            standard_walk_in_rate=350.00
        )
        amh_test = DiagnosticTestCatalog(
            test_id=uuid.uuid4(),
            test_code="AMH",
            canonical_name="Anti-Mullerian Hormone (AMH)",
            aliases=["AMH Test"],
            test_tier="ROUTINE_PATHOLOGY",
            standard_walk_in_rate=1800.00
        )
        prolactin_test = DiagnosticTestCatalog(
            test_id=uuid.uuid4(),
            test_code="PROLACTIN",
            canonical_name="Serum Prolactin",
            aliases=["Prolactin"],
            test_tier="ROUTINE_PATHOLOGY",
            standard_walk_in_rate=600.00
        )

        # Providers in 530026
        # A. Doctor 1: Apollo Hospital Vizag
        doc_apollo = PartnerProvider(
            provider_id=uuid.uuid4(),
            provider_name="Apollo Hospital Vizag",
            provider_type="HOSPITAL",
            specialization_code="PARENTHOOD",
            pincode="530026",
            serviceable_pincodes=["530026", "530027"],
            is_verified=True,
            is_active=True
        )
        # B. Doctor 2: Care Hospital Vizag (Candidate for exclusion test)
        doc_care = PartnerProvider(
            provider_id=uuid.uuid4(),
            provider_name="Care Hospital Vizag",
            provider_type="HOSPITAL",
            specialization_code="PARENTHOOD",
            pincode="530026",
            serviceable_pincodes=["530026"],
            is_verified=True,
            is_active=True
        )
        # C. Lab 1 (Imaging Only physical center): Vijaya Diagnostics Gajuwaka
        lab_vijaya = PartnerProvider(
            provider_id=uuid.uuid4(),
            provider_name="Vijaya Diagnostics Gajuwaka",
            provider_type="DIAGNOSTIC_LAB",
            specialization_code="PARENTHOOD",
            pincode="530026",
            serviceable_pincodes=["530026"],
            supports_home_collection=False,
            is_verified=True,
            is_active=True
        )
        # D. Lab 2 (Doorstep Home Collection Pathology): Thyrocare Doorstep Vizag
        lab_thyrocare = PartnerProvider(
            provider_id=uuid.uuid4(),
            provider_name="Thyrocare Doorstep Vizag",
            provider_type="DIAGNOSTIC_LAB",
            specialization_code="PARENTHOOD",
            pincode="530026",
            serviceable_pincodes=["530026"],
            supports_home_collection=True,
            is_verified=True,
            is_active=True
        )
        # E. Pharmacy: MedPlus Gajuwaka
        pharmacy_medplus = PartnerProvider(
            provider_id=uuid.uuid4(),
            provider_name="MedPlus Gajuwaka",
            provider_type="PHARMACY",
            specialization_code="PARENTHOOD",
            pincode="530026",
            serviceable_pincodes=["530026"],
            is_verified=True,
            is_active=True
        )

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
                patient_phone_encrypted="enc_phone",
                patient_phone_hash="hash_phone",
                pincode="530026"
            )
            session.add(patient)
            await session.flush()

            cs = CaseSession(
                session_id=session_id,
                advisor_user_id=advisor_user_id,
                patient_id=patient_id,
                entry_option="NEW_PATIENT",
                conversation_state="ACTIVE_GUIDANCE",
                previous_hospital_name="Care Hospital Vizag"  # For exclusion test!
            )
            session.add(cs)
            await session.flush()

            session.add_all([usg_test, tsh_test, cbc_test, amh_test, prolactin_test])
            session.add_all([doc_apollo, doc_care, lab_vijaya, lab_thyrocare, pharmacy_medplus])
            await session.flush()

            # Capabilities:
            # Vijaya: PELVIC_USG (affiliate rate 950.00)
            cap1 = ProviderTestCapability(provider_id=lab_vijaya.provider_id, test_id=usg_test.test_id, affiliate_rate=950.00)
            # Thyrocare: TSH, CBC, AMH, PROLACTIN (affiliate rates)
            cap2 = ProviderTestCapability(provider_id=lab_thyrocare.provider_id, test_id=tsh_test.test_id, affiliate_rate=220.00)
            cap3 = ProviderTestCapability(provider_id=lab_thyrocare.provider_id, test_id=cbc_test.test_id, affiliate_rate=200.00)
            cap4 = ProviderTestCapability(provider_id=lab_thyrocare.provider_id, test_id=amh_test.test_id, affiliate_rate=1200.00)
            cap5 = ProviderTestCapability(provider_id=lab_thyrocare.provider_id, test_id=prolactin_test.test_id, affiliate_rate=380.00)
            session.add_all([cap1, cap2, cap3, cap4, cap5])
            await session.commit()
        print("[SEED] Test Catalog, Providers & Capabilities seeded.")

        # Authenticate Advisor
        login_res = await client.post("/api/v1/auth/login", json={"email": "advisor@example.com", "password": "Advisor123!"})
        token = login_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # TEST-S3-01: Zero-Partner Suppression
        print("\n--- TEST-S3-01: Zero-Partner Suppression ---")
        # Patient in unmapped pincode 999999
        unmapped_session_id = uuid.uuid4()
        async with TestingSessionLocal() as session:
            p_unmapped = AdvisorPatient(
                patient_id=uuid.uuid4(),
                advisor_user_id=advisor_user_id,
                patient_name="Remote Patient",
                patient_phone_encrypted="enc",
                patient_phone_hash="hash",
                pincode="999999"
            )
            session.add(p_unmapped)
            await session.flush()

            cs_unmapped = CaseSession(
                session_id=unmapped_session_id,
                advisor_user_id=advisor_user_id,
                patient_id=p_unmapped.patient_id,
                entry_option="NEW_PATIENT",
                conversation_state="ACTIVE_GUIDANCE"
            )
            session.add(cs_unmapped)
            await session.commit()

        zp_res = await client.post("/api/v1/routing/match", headers=headers, json={
            "session_id": str(unmapped_session_id),
            "test_codes": ["PELVIC_USG", "CBC"]
        })
        assert zp_res.status_code == 200
        zp_data = zp_res.json()
        assert zp_data["routing_mode"] == "NO_PARTNER_AVAILABLE"
        assert len(zp_data["doctors"]) == 0
        assert zp_data["lab_bundle"] is None
        assert "No verified partner facility is mapped in this area" in zp_data["fallback_notice"]
        print("PASSED: Zero-partner suppression active. Empty lists returned with fallback notice.")

        # TEST-S3-02: Prior Hospital Exclusion
        print("\n--- TEST-S3-02: Prior Hospital X Exclusion ---")
        # Session has previous_hospital_name = 'Care Hospital Vizag'
        match_res = await client.post("/api/v1/routing/match", headers=headers, json={
            "session_id": str(session_id),
            "test_codes": ["PELVIC_USG", "TSH", "CBC"]
        })
        assert match_res.status_code == 200
        match_data = match_res.json()
        doc_names = [d["name"] for d in match_data["doctors"]]
        assert "Care Hospital Vizag" not in doc_names, "Care Hospital Vizag should have been excluded!"
        assert "Apollo Hospital Vizag" in doc_names
        print(f"PASSED: Dissatisfied clinic excluded. Doctors returned: {doc_names}")

        # TEST-S3-03: Single-Stop vs. Hybrid Home-Collection Optimizer
        print("\n--- TEST-S3-03: Single-Stop vs. Hybrid Home-Collection Optimizer ---")
        # Vijaya has Imaging, Thyrocare has Blood with doorstep collection -> HYBRID_IMAGING_PLUS_HOME_BLOOD
        bundle = match_data["lab_bundle"]
        assert match_data["routing_mode"] == "HYBRID_IMAGING_PLUS_HOME_BLOOD"
        assert bundle["physical_imaging_lab"] == "Vijaya Diagnostics Gajuwaka"
        assert bundle["home_collection_lab"] == "Thyrocare Doorstep Vizag"
        assert bundle["total_walk_in_cost"] == 2250.00  # 1500 (USG) + 400 (TSH) + 350 (CBC)
        assert bundle["total_affiliate_cost"] == 1370.00  # 950 + 220 + 200
        assert bundle["net_patient_savings"] == 880.00
        print(f"PASSED: Hybrid Imaging + Doorstep Blood optimizer matched: {bundle['physical_imaging_lab']} + {bundle['home_collection_lab']}. Net patient savings: ₹{bundle['net_patient_savings']}.")

        # TEST-S3-04: Doctor Prescription Override & Exact Brand Fidelity
        print("\n--- TEST-S3-04: Doctor Prescription Override & Exact Brand Fidelity ---")
        override_res = await client.post("/api/v1/routing/rx-override", headers=headers, json={
            "session_id": str(session_id),
            "prescribed_tests": ["Pelvic Ultrasound", "TSH Blood Test", "CBC", "Anti-Mullerian Hormone (AMH)", "Prolactin", "Unlisted Urine Test X"],
            "brand_medicines": [
                {"brand_name": "Duphaston 10mg", "dosage_note": "1-0-1 for 10 days"},
                {"brand_name": "Susten 200mg", "dosage_note": "0-0-1 bedtime"}
            ]
        })
        assert override_res.status_code == 200
        ov_data = override_res.json()
        assert ov_data["status"] == "RX_OVERRIDDEN"
        assert ov_data["plan_snapshot_version"] >= 2
        # Exact brand preservation
        meds = ov_data["preserved_brand_medicines"]
        assert len(meds) == 2
        assert meds[0]["brand_name"] == "Duphaston 10mg"
        assert meds[1]["brand_name"] == "Susten 200mg"
        # Unmapped test note captured without error
        assert "Unlisted Urine Test X" in ov_data["unmapped_test_notes"]

        # Verify DB session state transitioned
        async with TestingSessionLocal() as session:
            stmt = select(CaseSession).where(CaseSession.session_id == session_id)
            res = await session.execute(stmt)
            updated_cs = res.scalars().first()
            assert updated_cs.conversation_state == "RX_OVERRIDDEN"
        print("PASSED: Rx override atomically committed with exact brand preservation (Duphaston & Susten), unmapped test notes captured, and state transitioned to RX_OVERRIDDEN.")

    print("\n=======================================================")
    print("ALL 4 SLICE 3 ACCEPTANCE CRITERIA VERIFIED & PASSED!")
    print("=======================================================")

if __name__ == "__main__":
    asyncio.run(run_slice3_tests())
