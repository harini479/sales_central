import re
import uuid
from typing import Dict, Any, Optional
from app.domain.interfaces.intake_handler import IIntakeOptionHandler
from app.domain.interfaces.authorizer import UserSecurityContext
from app.domain.interfaces.repositories import IPatientRepo, ISessionRepo
from app.core.security.cipher import PhoneSecurity

class NewPatientIntakeHandler(IIntakeOptionHandler):
    def __init__(self, patient_repo: IPatientRepo, session_repo: ISessionRepo):
        self.patient_repo = patient_repo
        self.session_repo = session_repo

    @property
    def option_key(self) -> str:
        return "NEW_PATIENT"

    def _parse_intake_text(self, text: str) -> Dict[str, Optional[str]]:
        """
        Parses text in English or Tinglish.
        Supports comma-separated or key-value structures like:
        'Lakshmi, 9848011223, 530026' or 'Kotha patient Lakshmi, 9848011223, pincode 530026'
        """
        # Find 10-digit phone
        phone_match = re.search(r'\b(?:\+91[- ]?)?([6-9]\d{9})\b', text)
        phone = phone_match.group(1) if phone_match else None

        # Find 6-digit Indian pincode
        pincode_match = re.search(r'\b([1-9]\d{5})\b', text)
        pincode = pincode_match.group(1) if pincode_match else None

        # Extract name: clean out phone, pincode, and common keywords like 'kotha patient', 'patient', 'pincode'
        cleaned = text
        if phone_match:
            cleaned = cleaned.replace(phone_match.group(0), "")
        if pincode_match:
            cleaned = cleaned.replace(pincode_match.group(0), "")

        # Remove known marker words
        cleaned = re.sub(r'(?i)\b(kotha\s+patient|new\s+patient|patient|name|pincode|phone|mobile|pin)\b', '', cleaned)
        # Remove punctuation delimiters
        parts = [p.strip() for p in re.split(r'[,:|-]', cleaned) if p.strip()]
        name = parts[0] if parts else None

        return {"name": name, "phone": phone, "pincode": pincode}

    async def handle(
        self,
        context: UserSecurityContext,
        session_id: Optional[str],
        message: str
    ) -> Dict[str, Any]:
        parsed = self._parse_intake_text(message)
        name, phone, pincode = parsed["name"], parsed["phone"], parsed["pincode"]

        if not name or not phone or not pincode:
            missing = []
            if not name: missing.append("Patient Name")
            if not phone: missing.append("10-digit Phone Number")
            if not pincode: missing.append("6-digit Pincode")
            return {
                "session_id": session_id,
                "conversation_state": "AWAITING_NEW_PATIENT_INFO",
                "extracted_patient_id": None,
                "reply_message": f"Please provide the missing details: {', '.join(missing)} (e.g., 'Lakshmi, 9848011223, 530026')",
                "handoff_target": None
            }

        # Encrypt and hash phone
        phone_encrypted = PhoneSecurity.encrypt_phone(phone)
        phone_hash = PhoneSecurity.hash_phone(phone)

        # Register or retrieve patient
        patient = await self.patient_repo.create_patient(
            advisor_user_id=context.user_id,
            patient_name=name,
            patient_phone_encrypted=phone_encrypted,
            patient_phone_hash=phone_hash,
            pincode=pincode
        )

        # Create or update case session
        parsed_session_id = uuid.UUID(session_id) if session_id else None
        if parsed_session_id:
            case_session = await self.session_repo.update_state(
                session_id=parsed_session_id,
                new_state="AWAITING_CONDITION",
                patient_id=patient.patient_id
            )
        else:
            case_session = await self.session_repo.create_session(
                advisor_user_id=context.user_id,
                entry_option="NEW_PATIENT",
                patient_id=patient.patient_id,
                conversation_state="AWAITING_CONDITION"
            )

        return {
            "session_id": str(case_session.session_id),
            "conversation_state": "AWAITING_CONDITION",
            "extracted_patient_id": str(patient.patient_id),
            "reply_message": f"Patient '{patient.patient_name}' registered successfully. Please describe the health condition or concern.",
            "handoff_target": "COMPONENT_3B_CONDITION"
        }
