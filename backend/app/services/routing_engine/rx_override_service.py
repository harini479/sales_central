import uuid
from typing import Dict, Any, List, Optional
from app.domain.interfaces.routing_repo import IProviderRepo, ITestCatalogRepo, IRxRepo
from app.services.routing_engine.single_stop_optimizer import SingleStopOptimizer
from app.infrastructure.models.session_model import CaseSession

class RxOverrideService:
    """
    Doctor Prescription Override Service.
    Enforces exact brand medicine preservation (zero generic swapping).
    Resolves canonical test names and optimizes single-stop lab bundles atomically.
    """
    def __init__(
        self,
        provider_repo: IProviderRepo,
        test_catalog_repo: ITestCatalogRepo,
        rx_repo: IRxRepo
    ):
        self.provider_repo = provider_repo
        self.test_catalog_repo = test_catalog_repo
        self.rx_repo = rx_repo

    async def execute_override(
        self,
        case_session: CaseSession,
        advisor_user_id: uuid.UUID,
        pincode: str,
        specialization_code: str,
        prescribed_tests: List[str],
        brand_medicines: List[Dict[str, str]]
    ) -> Dict[str, Any]:
        # 1. Canonical Test Resolution
        resolution = await self.test_catalog_repo.resolve_canonical_tests(prescribed_tests)
        mapped_tests = resolution["mapped_tests"]
        unmapped_notes = resolution["unmapped_notes"]

        # 2. Get verified candidate labs in patient pincode
        candidate_providers = await self.provider_repo.get_verified_providers(
            pincode=pincode,
            specialization_code=specialization_code,
            exclude_hospital_name=case_session.previous_hospital_name
        )
        candidate_labs = [p for p in candidate_providers if p.provider_type == "DIAGNOSTIC_LAB"]

        # 3. Retrieve capabilities for mapped tests
        test_ids = [t.test_id for t in mapped_tests]
        lab_ids = [l.provider_id for l in candidate_labs]
        capabilities = await self.test_catalog_repo.get_capabilities_for_tests(test_ids, lab_ids)

        # 4. Optimize Lab Routing
        bundle = SingleStopOptimizer.optimize(mapped_tests, candidate_labs, capabilities)

        # 5. Atomic Commit (Prescription Override + Bundle + CaseTreatmentPlan v2 + Session State)
        physical_lab_id = bundle["physical_lab"].provider_id if bundle["physical_lab"] else None
        home_collection_lab_id = bundle["home_collection_lab"].provider_id if bundle["home_collection_lab"] else None

        commit_result = await self.rx_repo.save_override_and_bundle(
            case_session_id=case_session.session_id,
            advisor_user_id=advisor_user_id,
            prescribed_test_ids=[str(tid) for tid in test_ids],
            unmapped_test_notes=unmapped_notes,
            exact_brand_medicines=brand_medicines,  # Preserved verbatim, zero generic swap!
            routing_mode=bundle["routing_mode"],
            physical_lab_id=physical_lab_id,
            home_collection_lab_id=home_collection_lab_id,
            total_walk_in_cost=bundle["total_walk_in_cost"],
            total_affiliate_cost=bundle["total_affiliate_cost"],
            net_patient_savings=bundle["net_patient_savings"]
        )

        return {
            "status": "RX_OVERRIDDEN",
            "routing_mode": bundle["routing_mode"],
            "lab_bundle": {
                "physical_lab_id": str(physical_lab_id) if physical_lab_id else None,
                "physical_lab_name": bundle["physical_lab"].provider_name if bundle["physical_lab"] else None,
                "home_collection_lab_id": str(home_collection_lab_id) if home_collection_lab_id else None,
                "home_collection_lab_name": bundle["home_collection_lab"].provider_name if bundle["home_collection_lab"] else None,
                "total_walk_in_cost": bundle["total_walk_in_cost"],
                "total_affiliate_cost": bundle["total_affiliate_cost"],
                "net_patient_savings": bundle["net_patient_savings"]
            },
            "preserved_brand_medicines": brand_medicines,
            "unmapped_test_notes": unmapped_notes,
            "plan_snapshot_version": commit_result["version"]
        }
