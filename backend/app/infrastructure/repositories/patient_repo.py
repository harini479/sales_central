import uuid
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.infrastructure.models.patient_model import AdvisorPatient
from app.domain.interfaces.repositories import IPatientRepo

class PatientRepo(IPatientRepo):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_patient(
        self,
        advisor_user_id: uuid.UUID,
        patient_name: str,
        patient_phone_encrypted: str,
        patient_phone_hash: str,
        pincode: str
    ) -> AdvisorPatient:
        patient = AdvisorPatient(
            advisor_user_id=advisor_user_id,
            patient_name=patient_name.strip(),
            patient_phone_encrypted=patient_phone_encrypted,
            patient_phone_hash=patient_phone_hash,
            pincode=pincode.strip()
        )
        self.session.add(patient)
        await self.session.flush()
        return patient

    async def find_by_phone_hash(
        self,
        advisor_user_id: uuid.UUID,
        phone_hash: str
    ) -> List[AdvisorPatient]:
        stmt = select(AdvisorPatient).where(
            AdvisorPatient.advisor_user_id == advisor_user_id,
            AdvisorPatient.patient_phone_hash == phone_hash
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_id(self, patient_id: uuid.UUID) -> Optional[AdvisorPatient]:
        stmt = select(AdvisorPatient).where(AdvisorPatient.patient_id == patient_id)
        result = await self.session.execute(stmt)
        return result.scalars().first()
