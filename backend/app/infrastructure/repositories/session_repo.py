import uuid
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from app.infrastructure.models.session_model import CaseSession, CaseTreatmentPlan, OutcomeFeedbackLog
from app.domain.interfaces.repositories import ISessionRepo

class SessionRepo(ISessionRepo):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_session(
        self,
        advisor_user_id: uuid.UUID,
        entry_option: str,
        patient_id: Optional[uuid.UUID] = None,
        conversation_state: str = "AWAITING_NEW_PATIENT_INFO"
    ) -> CaseSession:
        cs = CaseSession(
            advisor_user_id=advisor_user_id,
            entry_option=entry_option,
            patient_id=patient_id,
            conversation_state=conversation_state
        )
        self.session.add(cs)
        await self.session.flush()
        return cs

    async def get_session(self, session_id: uuid.UUID) -> Optional[CaseSession]:
        stmt = select(CaseSession).where(CaseSession.session_id == session_id)
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def update_state(
        self,
        session_id: uuid.UUID,
        new_state: str,
        patient_id: Optional[uuid.UUID] = None
    ) -> Optional[CaseSession]:
        session_obj = await self.get_session(session_id)
        if session_obj:
            session_obj.conversation_state = new_state
            if patient_id:
                session_obj.patient_id = patient_id
            await self.session.flush()
        return session_obj

    async def get_latest_plan_by_patient(self, patient_id: uuid.UUID) -> Optional[CaseTreatmentPlan]:
        # Find plans linked through case_sessions with this patient_id
        stmt = (
            select(CaseTreatmentPlan)
            .join(CaseSession, CaseTreatmentPlan.case_session_id == CaseSession.session_id)
            .where(CaseSession.patient_id == patient_id)
            .order_by(desc(CaseTreatmentPlan.created_at))
        )
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def save_feedback(
        self,
        case_session_id: uuid.UUID,
        advisor_user_id: uuid.UUID,
        recovery_status: str,
        discrepancy_notes: Optional[str] = None,
        service_feedback: Optional[str] = None
    ) -> OutcomeFeedbackLog:
        feedback = OutcomeFeedbackLog(
            case_session_id=case_session_id,
            advisor_user_id=advisor_user_id,
            recovery_status=recovery_status,
            prescription_discrepancy_notes=discrepancy_notes,
            service_feedback=service_feedback
        )
        self.session.add(feedback)
        await self.session.flush()
        return feedback
