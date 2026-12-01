import uuid
from typing import List, Optional
from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.api.dependencies import get_current_user_context, get_session_repo, get_patient_repo
from app.domain.interfaces.authorizer import UserSecurityContext
from app.infrastructure.repositories.session_repo import SessionRepo
from app.infrastructure.repositories.patient_repo import PatientRepo
from app.infrastructure.repositories.knowledge_repo_impl import ConditionRepoImpl
from app.infrastructure.repositories.routing_repo_impl import ProviderRepoImpl, TestCatalogRepoImpl, RxRepoImpl
from app.services.routing_engine.routing_orchestrator import RoutingOrchestrator
from app.services.routing_engine.rx_override_service import RxOverrideService
from app.infrastructure.models.session_model import CaseTreatmentPlan

router = APIRouter(prefix="/routing", tags=["Slice 3: Provider & Lab Router"])

class RoutingMatchRequest(BaseModel):
    session_id: str
    test_codes: Optional[List[str]] = None
    specialization_code: Optional[str] = "PARENTHOOD"

class BrandMedicineDTO(BaseModel):
    brand_name: str
    dosage_note: str

class RxOverrideRequest(BaseModel):
    session_id: str
    prescribed_tests: List[str]
    brand_medicines: List[BrandMedicineDTO]
    specialization_code: Optional[str] = "PARENTHOOD"

@router.post("/match")
async def match_providers(
    request: RoutingMatchRequest,
    context: UserSecurityContext = Depends(get_current_user_context),
    session_repo: SessionRepo = Depends(get_session_repo),
    patient_repo: PatientRepo = Depends(get_patient_repo),
    db: AsyncSession = Depends(get_db)
):
    session_id = uuid.UUID(request.session_id)
    case_session = await session_repo.get_session(session_id)
    if not case_session or case_session.advisor_user_id != context.user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found or unauthorized")

    patient = await patient_repo.get_by_id(case_session.patient_id) if case_session.patient_id else None
    pincode = patient.pincode if patient else "530026"

    provider_repo = ProviderRepoImpl(db)
    test_catalog_repo = TestCatalogRepoImpl(db)
    condition_repo = ConditionRepoImpl(db)

    orchestrator = RoutingOrchestrator(provider_repo, test_catalog_repo, condition_repo)
    response_payload = await orchestrator.route_initial_match(
        case_session=case_session,
        pincode=pincode,
        specialization_code=request.specialization_code or "PARENTHOOD",
        requested_test_codes=request.test_codes
    )

    # Update latest saved v1 treatment plan with routed providers if present
    latest_stmt = (
        select(CaseTreatmentPlan)
        .where(CaseTreatmentPlan.case_session_id == case_session.session_id)
        .order_by(CaseTreatmentPlan.version.desc())
    )
    res = await db.execute(latest_stmt)
    latest_plan = res.scalars().first()
    if latest_plan:
        latest_plan.routed_providers_json = response_payload
        await db.flush()

    return response_payload

@router.post("/rx-override")
async def apply_rx_override(
    request: RxOverrideRequest,
    context: UserSecurityContext = Depends(get_current_user_context),
    session_repo: SessionRepo = Depends(get_session_repo),
    patient_repo: PatientRepo = Depends(get_patient_repo),
    db: AsyncSession = Depends(get_db)
):
    session_id = uuid.UUID(request.session_id)
    case_session = await session_repo.get_session(session_id)
    if not case_session or case_session.advisor_user_id != context.user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found or unauthorized")

    patient = await patient_repo.get_by_id(case_session.patient_id) if case_session.patient_id else None
    pincode = patient.pincode if patient else "530026"

    provider_repo = ProviderRepoImpl(db)
    test_catalog_repo = TestCatalogRepoImpl(db)
    rx_repo = RxRepoImpl(db)

    service = RxOverrideService(provider_repo, test_catalog_repo, rx_repo)

    result = await service.execute_override(
        case_session=case_session,
        advisor_user_id=context.user_id,
        pincode=pincode,
        specialization_code=request.specialization_code or "PARENTHOOD",
        prescribed_tests=request.prescribed_tests,
        brand_medicines=[m.model_dump() for m in request.brand_medicines]
    )

    return result
