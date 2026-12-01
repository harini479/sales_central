import uuid
from typing import Dict, Any, List, Optional
from collections import defaultdict
from app.infrastructure.models.routing import PartnerProvider, DiagnosticTestCatalog, ProviderTestCapability

class SingleStopOptimizer:
    """
    Single-Stop Physical Lab Optimizer.
    Priority 1: Lowest-cost verified lab covering 100% of required tests (SINGLE_PHYSICAL_STOP).
    Priority 2: 1 Physical Imaging Center + 1 Doorstep Home-Collection Lab (HYBRID_IMAGING_PLUS_HOME_BLOOD).
    Priority 3: Partial coverage with unmapped test flags (PARTIAL_COVERAGE).
    Priority 4: No verified partner (NO_PARTNER_AVAILABLE).
    Never sends a patient to two physical diagnostic facilities in one episode.
    """
    @staticmethod
    def optimize(
        required_tests: List[DiagnosticTestCatalog],
        candidate_labs: List[PartnerProvider],
        capabilities: List[ProviderTestCapability]
    ) -> Dict[str, Any]:
        if not candidate_labs or not required_tests:
            return {
                "routing_mode": "NO_PARTNER_AVAILABLE",
                "physical_lab": None,
                "home_collection_lab": None,
                "total_walk_in_cost": 0.00,
                "total_affiliate_cost": 0.00,
                "net_patient_savings": 0.00,
                "covered_tests": [],
                "unmapped_tests": [t.canonical_name for t in required_tests]
            }

        required_test_ids = {t.test_id for t in required_tests}
        walk_in_cost_map = {t.test_id: float(t.standard_walk_in_rate) for t in required_tests}
        test_obj_map = {t.test_id: t for t in required_tests}

        # Map: lab_id -> {test_id: affiliate_rate}
        lab_rates = defaultdict(dict)
        for cap in capabilities:
            lab_rates[cap.provider_id][cap.test_id] = float(cap.affiliate_rate)

        lab_by_id = {lab.provider_id: lab for lab in candidate_labs}

        # --- Priority 1: Check for SINGLE_PHYSICAL_STOP ---
        full_coverage_candidates = []
        for lab in candidate_labs:
            rates = lab_rates[lab.provider_id]
            if required_test_ids.issubset(rates.keys()):
                total_affiliate = sum(rates[tid] for tid in required_test_ids)
                full_coverage_candidates.append((total_affiliate, lab))

        if full_coverage_candidates:
            full_coverage_candidates.sort(key=lambda x: x[0])  # Lowest cost first
            best_cost, best_lab = full_coverage_candidates[0]
            total_walk_in = sum(walk_in_cost_map.values())
            return {
                "routing_mode": "SINGLE_PHYSICAL_STOP",
                "physical_lab": best_lab,
                "home_collection_lab": None,
                "total_walk_in_cost": round(total_walk_in, 2),
                "total_affiliate_cost": round(best_cost, 2),
                "net_patient_savings": round(total_walk_in - best_cost, 2),
                "covered_tests": [t.canonical_name for t in required_tests],
                "unmapped_tests": []
            }

        # --- Priority 2: Check for HYBRID_IMAGING_PLUS_HOME_BLOOD ---
        imaging_tests = [t for t in required_tests if t.test_tier == "SPECIALIZED_IMAGING"]
        pathology_tests = [t for t in required_tests if t.test_tier == "ROUTINE_PATHOLOGY"]

        imaging_test_ids = {t.test_id for t in imaging_tests}
        pathology_test_ids = {t.test_id for t in pathology_tests}

        # Find imaging physical centers covering all imaging tests
        imaging_candidates = []
        for lab in candidate_labs:
            rates = lab_rates[lab.provider_id]
            if imaging_test_ids.issubset(rates.keys()):
                cost = sum(rates[tid] for tid in imaging_test_ids)
                imaging_candidates.append((cost, lab))

        # Find doorstep home collection labs covering all pathology tests
        home_candidates = []
        for lab in candidate_labs:
            if lab.supports_home_collection:
                rates = lab_rates[lab.provider_id]
                if pathology_test_ids.issubset(rates.keys()):
                    cost = sum(rates[tid] for tid in pathology_test_ids)
                    home_candidates.append((cost, lab))

        if imaging_candidates and home_candidates:
            imaging_candidates.sort(key=lambda x: x[0])
            home_candidates.sort(key=lambda x: x[0])

            img_cost, img_lab = imaging_candidates[0]
            home_cost, home_lab = home_candidates[0]

            total_affiliate = img_cost + home_cost
            total_walk_in = sum(walk_in_cost_map.values())

            return {
                "routing_mode": "HYBRID_IMAGING_PLUS_HOME_BLOOD",
                "physical_lab": img_lab,
                "home_collection_lab": home_lab,
                "total_walk_in_cost": round(total_walk_in, 2),
                "total_affiliate_cost": round(total_affiliate, 2),
                "net_patient_savings": round(total_walk_in - total_affiliate, 2),
                "covered_tests": [t.canonical_name for t in required_tests],
                "unmapped_tests": []
            }

        # --- Priority 3: Fallback Partial Coverage ---
        # Pick lab with most covered tests
        best_lab = None
        max_covered = -1
        for lab in candidate_labs:
            rates = lab_rates[lab.provider_id]
            covered = len(required_test_ids.intersection(rates.keys()))
            if covered > max_covered:
                max_covered = covered
                best_lab = lab

        if best_lab and max_covered > 0:
            rates = lab_rates[best_lab.provider_id]
            covered_ids = required_test_ids.intersection(rates.keys())
            total_affiliate = sum(rates[tid] for tid in covered_ids)
            total_walk_in = sum(walk_in_cost_map[tid] for tid in covered_ids)
            covered_names = [test_obj_map[tid].canonical_name for tid in covered_ids]
            unmapped_names = [test_obj_map[tid].canonical_name for tid in (required_test_ids - covered_ids)]

            return {
                "routing_mode": "PARTIAL_COVERAGE",
                "physical_lab": best_lab,
                "home_collection_lab": None,
                "total_walk_in_cost": round(total_walk_in, 2),
                "total_affiliate_cost": round(total_affiliate, 2),
                "net_patient_savings": round(total_walk_in - total_affiliate, 2),
                "covered_tests": covered_names,
                "unmapped_tests": unmapped_names
            }

        return {
            "routing_mode": "NO_PARTNER_AVAILABLE",
            "physical_lab": None,
            "home_collection_lab": None,
            "total_walk_in_cost": 0.00,
            "total_affiliate_cost": 0.00,
            "net_patient_savings": 0.00,
            "covered_tests": [],
            "unmapped_tests": [t.canonical_name for t in required_tests]
        }
