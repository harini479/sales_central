from typing import Dict, Any, List, Optional
import uuid
from app.domain.interfaces.routing_repo import IProviderRepo, ITestCatalogRepo
from app.domain.interfaces.knowledge_repo import IConditionRepo
from app.services.routing_engine.provider_matcher import ProviderMatcher
from app.services.routing_engine.single_stop_optimizer import SingleStopOptimizer
from app.infrastructure.models.session_model import CaseSession

class RoutingOrchestrator:
    """
    Coordinates initial provider matching & single-stop diagnostic optimization.
    Ensures only Step 2 (DIAGNOSTIC) test codes are sent to SingleStopOptimizer,
    filtering out Step 1 doctor consultation codes (e.g. CONS_OBGYN, CONS_GEN).
    """
    def __init__(
        self,
        provider_repo: IProviderRepo,
        test_catalog_repo: ITestCatalogRepo,
        condition_repo: Optional[IConditionRepo] = None
    ):
        self.provider_repo = provider_repo
        self.test_catalog_repo = test_catalog_repo
        self.condition_repo = condition_repo

    async def route_initial_match(
        self,
        case_session: CaseSession,
        pincode: str,
        specialization_code: str,
        requested_test_codes: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        # 1. Resolve diagnostic test codes: prefer Step 2 DIAGNOSTIC codes from condition if omitted
        raw_codes = list(requested_test_codes or [])
        if not raw_codes and self.condition_repo and case_session.resolved_condition_id:
            steps = await self.condition_repo.get_care_loop_steps(case_session.resolved_condition_id)
            for s in steps:
                if s.stage_type == "DIAGNOSTIC":
                    raw_codes.extend(s.indicative_test_codes or [])

        # Strictly exclude Step 1 consultation codes (CONS_*) from diagnostic lab routing
        diagnostic_codes = [c for c in raw_codes if not c.strip().upper().startswith("CONS_")]

        # 2. Geofenced Provider Matching + Prior Hospital Exclusion + Zero-Partner Suppression
        matcher = ProviderMatcher(self.provider_repo)
        matched = await matcher.match_providers(
            pincode=pincode,
            specialization_code=specialization_code,
            previous_hospital_name=case_session.previous_hospital_name
        )

        if matched["is_zero_partner"]:
            return {
                "routing_mode": "NO_PARTNER_AVAILABLE",
                "doctors": [],
                "lab_bundle": None,
                "pharmacies": [],
                "fallback_notice": matched["fallback_notice"]
            }

        # 3. Single-Stop Lab Optimization on diagnostic tests only
        required_tests = await self.test_catalog_repo.get_tests_by_codes(diagnostic_codes)
        candidate_labs = matched["labs"]
        test_ids = [t.test_id for t in required_tests]
        lab_ids = [l.provider_id for l in candidate_labs]
        capabilities = await self.test_catalog_repo.get_capabilities_for_tests(test_ids, lab_ids)

        lab_bundle = SingleStopOptimizer.optimize(required_tests, candidate_labs, capabilities)
        physical_lab = lab_bundle["physical_lab"]
        home_lab = lab_bundle["home_collection_lab"]

        return {
            "routing_mode": lab_bundle["routing_mode"],
            "doctors": [{"provider_id": str(d.provider_id), "name": d.provider_name} for d in matched["doctors"]],
            "lab_bundle": {
                "physical_imaging_lab": physical_lab.provider_name if physical_lab else None,
                "home_collection_lab": home_lab.provider_name if home_lab else None,
                "total_walk_in_cost": lab_bundle["total_walk_in_cost"],
                "total_affiliate_cost": lab_bundle["total_affiliate_cost"],
                "net_patient_savings": lab_bundle["net_patient_savings"],
                "covered_tests": lab_bundle["covered_tests"],
                "unmapped_tests": lab_bundle["unmapped_tests"]
            },
            "pharmacies": [{"provider_id": str(ph.provider_id), "name": ph.provider_name} for ph in matched["pharmacies"]],
            "fallback_notice": matched["fallback_notice"]
        }
