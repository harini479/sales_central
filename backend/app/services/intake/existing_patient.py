import re
import uuid
from typing import Dict, Any, Optional
from app.domain.interfaces.intake_handler import IIntakeOptionHandler
from app.domain.interfaces.authorizer import UserSecurityContext
from app.domain.interfaces.repositories import IPatientRepo, ISessionRepo
from app.core.security.cipher import PhoneSecurity

class ExistingPatientIntakeHandler(IIntakeOptionHandler):
    def __init__(self, patient_repo: IPatientRepo, session_repo: ISessionRepo):
        self.patient_repo = patient_repo
        self.session_repo = session_repo

    @property
    def option_key(self) -> str:
        return "EXISTING_PATIENT"

    async def handle(
        self,
        context: UserSecurityContext,
        session_id: Optional[str],
        message: str
    ) -> Dict[str, Any]:
        # Check if message contains UUID (family member chosen) or phone number
        # 1. Family selection check
        uuid_match = re.search(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', message.lower())
        if uuid_match:
            chosen_patient_id = uuid.UUID(uuid_match.group(0))
            patient = await self.patient_repo.get_by_id(chosen_patient_id)
            if patient and patient.advisor_user_id == context.user_id:
                return await self._load_saved_plan(context, session_id, patient)

        # 2. Extract phone number
        phone_match = re.search(r'\b(?:\+91[- ]?)?([6-9]\d{9})\b', message)
        if not phone_match:
            return {
                "session_id": session_id,
                "conversation_state": "AWAITING_PATIENT_LOOKUP",
                "extracted_patient_id": None,
                "reply_message": "Please enter the patient's registered 10-digit phone number.",
                "handoff_target": None
            }

        phone = phone_match.group(1)
        phone_hash = PhoneSecurity.hash_phone(phone)

        # Lookup scoped strictly to advisor_user_id
        matching_patients = await self.patient_repo.find_by_phone_hash(context.user_id, phone_hash)

        if not matching_patients:
            return {
                "session_id": session_id,
                "conversation_state": "AWAITING_PATIENT_LOOKUP",
                "extracted_patient_id": None,
                "reply_message": f"No existing patients found for phone number ending in {phone[-4:]} under your account.",
                "handoff_target": None
            }

        # If multiple family members share the phone -> Disambiguation
        if len(matching_patients) > 1:
            family_list = [
                {"patient_id": str(p.patient_id), "patient_name": p.patient_name}
                for p in matching_patients
            ]
            names_formatted = ", ".join([f"'{p.patient_name}' (ID: {p.patient_id})" for p in matching_patients])
            return {
                "session_id": session_id,
                "conversation_state": "AWAITING_FAMILY_DISAMBIGUATION",
                "extracted_patient_id": None,
                "reply_message": f"Multiple family members found for this phone: {names_formatted}. Please select the intended patient.",
                "handoff_target": None,
                "family_members": family_list
            }

        # Single patient found
        patient = matching_patients[0]
        return await self._load_saved_plan(context, session_id, patient)

    async def _load_saved_plan(
        self,
        context: UserSecurityContext,
        session_id: Optional[str],
        patient: Any
    ) -> Dict[str, Any]:
        # Zero-LLM direct DB reload
        saved_plan = await self.session_repo.get_latest_plan_by_patient(patient.patient_id)

        # Create or update session
        parsed_session_id = uuid.UUID(session_id) if session_id else None
        if parsed_session_id:
            case_session = await self.session_repo.update_state(
                session_id=parsed_session_id,
                new_state="ACTIVE_GUIDANCE",
                patient_id=patient.patient_id
            )
        else:
            case_session = await self.session_repo.create_session(
                advisor_user_id=context.user_id,
                entry_option="EXISTING_PATIENT",
                patient_id=patient.patient_id,
                conversation_state="ACTIVE_GUIDANCE"
            )

        plan_data = None
        if saved_plan:
            plan_data = {
                "plan_snapshot_id": str(saved_plan.plan_snapshot_id),
                "condition_id": str(saved_plan.condition_id),
                "direct_answer": saved_plan.direct_answer_json,
                "talk_track": saved_plan.talk_track_json,
                "routed_providers": saved_plan.routed_providers_json,
                "is_overridden_by_rx": saved_plan.is_overridden_by_rx,
                "version": saved_plan.version
            }

        sub_options = [
            {"id": "VIEW_SAVED_PLAN", "label": "View Saved Plan"},
            {"id": "UPDATE_RX_OVERRIDE", "label": "Update Doctor Rx Override"}
        ]

        reply = f"Found patient record for '{patient.patient_name}'. Loaded latest treatment plan snapshot (Zero LLM)."
        if not saved_plan:
            reply = f"Found patient record for '{patient.patient_name}', but no prior treatment plan is on file."

        return {
            "session_id": str(case_session.session_id),
            "conversation_state": "ACTIVE_GUIDANCE",
            "extracted_patient_id": str(patient.patient_id),
            "reply_message": reply,
            "handoff_target": "SAVED_PLAN_VIEW" if saved_plan else "COMPONENT_3B_CONDITION",
            "sub_options": sub_options,
            "saved_plan_data": plan_data
        }
