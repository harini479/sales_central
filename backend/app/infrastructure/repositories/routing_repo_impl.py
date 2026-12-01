import uuid
from typing import Optional, List, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from app.infrastructure.models.routing import (
    PartnerProvider, DiagnosticTestCatalog, ProviderTestCapability,
    PrescriptionOverride, LabRoutingBundle
)
from app.infrastructure.models.session_model import CaseSession, CaseTreatmentPlan
from app.domain.interfaces.routing_repo import IProviderRepo, ITestCatalogRepo, IRxRepo

class ProviderRepoImpl(IProviderRepo):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_verified_providers(
        self,
        pincode: str,
        specialization_code: str,
        exclude_hospital_name: Optional[str] = None
    ) -> List[PartnerProvider]:
        stmt = select(PartnerProvider).where(
            PartnerProvider.is_verified == True,
            PartnerProvider.is_active == True,
            PartnerProvider.specialization_code == specialization_code
        )
        result = await self.session.execute(stmt)
        all_active = result.scalars().all()

        filtered = []
        for p in all_active:
            # Check geofence
            is_serviceable = (pincode == p.pincode) or (pincode in (p.serviceable_pincodes or []))
            if not is_serviceable:
                continue

            # Check exclusion of dissatisfied previous hospital
            if exclude_hospital_name:
                clean_ex = exclude_hospital_name.strip().lower()
                clean_pname = p.provider_name.strip().lower()
                if clean_ex in clean_pname or clean_pname in clean_ex:
                    continue  # Exclude!

            filtered.append(p)
        return filtered

    async def get_by_id(self, provider_id: uuid.UUID) -> Optional[PartnerProvider]:
        stmt = select(PartnerProvider).where(PartnerProvider.provider_id == provider_id)
        result = await self.session.execute(stmt)
        return result.scalars().first()

class TestCatalogRepoImpl(ITestCatalogRepo):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_tests_by_codes(self, codes: List[str]) -> List[DiagnosticTestCatalog]:
        clean_codes = [c.strip().upper() for c in codes]
        stmt = select(DiagnosticTestCatalog).where(DiagnosticTestCatalog.test_code.in_(clean_codes))
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def resolve_canonical_tests(self, test_names: List[str]) -> Dict[str, Any]:
        stmt = select(DiagnosticTestCatalog)
        result = await self.session.execute(stmt)
        all_catalog_tests = result.scalars().all()

        mapped_tests: List[DiagnosticTestCatalog] = []
        unmapped_notes: List[str] = []

        for name in test_names:
            norm_name = name.strip().lower()
            found = False
            for t in all_catalog_tests:
                if norm_name == t.canonical_name.lower() or norm_name == t.test_code.lower():
                    mapped_tests.append(t)
                    found = True
                    break
                # Check aliases
                for alias in (t.aliases or []):
                    if norm_name == alias.lower():
                        mapped_tests.append(t)
                        found = True
                        break
                if found:
                    break

            if not found:
                unmapped_notes.append(name.strip())

        return {
            "mapped_tests": mapped_tests,
            "unmapped_notes": unmapped_notes
        }

    async def get_capabilities_for_tests(
        self,
        test_ids: List[uuid.UUID],
        candidate_provider_ids: List[uuid.UUID]
    ) -> List[ProviderTestCapability]:
        if not test_ids or not candidate_provider_ids:
            return []
        stmt = select(ProviderTestCapability).where(
            ProviderTestCapability.test_id.in_(test_ids),
            ProviderTestCapability.provider_id.in_(candidate_provider_ids),
            ProviderTestCapability.is_confirmed == True
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

class RxRepoImpl(IRxRepo):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def save_override_and_bundle(
        self,
        case_session_id: uuid.UUID,
        advisor_user_id: uuid.UUID,
        prescribed_test_ids: List[str],
        unmapped_test_notes: List[str],
        exact_brand_medicines: List[Dict[str, str]],
        routing_mode: str,
        physical_lab_id: Optional[uuid.UUID],
        home_collection_lab_id: Optional[uuid.UUID],
        total_walk_in_cost: float,
        total_affiliate_cost: float,
        net_patient_savings: float
    ) -> Dict[str, Any]:
        # 1. Insert PrescriptionOverride
        override = PrescriptionOverride(
            case_session_id=case_session_id,
            advisor_user_id=advisor_user_id,
            prescribed_test_ids=prescribed_test_ids,
            unmapped_test_notes=unmapped_test_notes,
            exact_brand_medicines=exact_brand_medicines
        )
        self.session.add(override)
        await self.session.flush()

        # 2. Insert LabRoutingBundle
        bundle = LabRoutingBundle(
            case_session_id=case_session_id,
            override_id=override.override_id,
            routing_mode=routing_mode,
            physical_lab_id=physical_lab_id,
            home_collection_lab_id=home_collection_lab_id,
            total_walk_in_cost=total_walk_in_cost,
            total_affiliate_cost=total_affiliate_cost,
            net_patient_savings=net_patient_savings
        )
        self.session.add(bundle)
        await self.session.flush()

        # 3. Update CaseSession state to 'RX_OVERRIDDEN'
        case_session_stmt = select(CaseSession).where(CaseSession.session_id == case_session_id)
        res = await self.session.execute(case_session_stmt)
        cs = res.scalars().first()
        if cs:
            cs.conversation_state = "RX_OVERRIDDEN"

        # 4. Save new CaseTreatmentPlan version (v2) with is_overridden_by_rx = true
        latest_plan_stmt = select(CaseTreatmentPlan).where(CaseTreatmentPlan.case_session_id == case_session_id).order_by(CaseTreatmentPlan.version.desc())
        plan_res = await self.session.execute(latest_plan_stmt)
        latest_plan = plan_res.scalars().first()

        new_version = (latest_plan.version + 1) if latest_plan else 2
        cond_id = latest_plan.condition_id if latest_plan else uuid.uuid4()
        direct_ans = dict(latest_plan.direct_answer_json) if latest_plan and latest_plan.direct_answer_json else {}
        direct_ans["rx_override_tests"] = prescribed_test_ids
        direct_ans["brand_medicines"] = exact_brand_medicines

        new_plan = CaseTreatmentPlan(
            case_session_id=case_session_id,
            condition_id=cond_id,
            direct_answer_json=direct_ans,
            talk_track_json=latest_plan.talk_track_json if latest_plan else {},
            routed_providers_json={
                "routing_mode": routing_mode,
                "physical_lab_id": str(physical_lab_id) if physical_lab_id else None,
                "home_collection_lab_id": str(home_collection_lab_id) if home_collection_lab_id else None,
                "total_affiliate_cost": total_affiliate_cost,
                "net_patient_savings": net_patient_savings
            },
            is_overridden_by_rx=True,
            version=new_version
        )
        self.session.add(new_plan)
        await self.session.flush()

        return {
            "override_id": str(override.override_id),
            "bundle_id": str(bundle.bundle_id),
            "routing_mode": routing_mode,
            "version": new_version
        }
