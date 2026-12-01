import re
import uuid
from typing import Dict, Any, Optional
from app.domain.interfaces.intake_handler import IIntakeOptionHandler
from app.domain.interfaces.authorizer import UserSecurityContext
from app.domain.interfaces.repositories import IPatientRepo, ISessionRepo
from app.core.security.cipher import PhoneSecurity

class FeedbackIntakeHandler(IIntakeOptionHandler):
    def __init__(self, patient_repo: IPatientRepo, session_repo: ISessionRepo):
        self.patient_repo = patient_repo
        self.session_repo = session_repo

    @property
    def option_key(self) -> str:
        return "FEEDBACK"

    async def handle(
        self,
        context: UserSecurityContext,
        session_id: Optional[str],
        message: str
    ) -> Dict[str, Any]:
        """
        Post-Care Feedback intake.
        Saves recovery status, prescription changes, and notes directly into staging without running condition extraction.
        """
        parsed_session_id = uuid.UUID(session_id) if session_id else None
        active_session = None
        if parsed_session_id:
            active_session = await self.session_repo.get_session(parsed_session_id)

        # Fallback: create session if none existed
        if not active_session:
            active_session = await self.session_repo.create_session(
                advisor_user_id=context.user_id,
                entry_option="FEEDBACK",
                conversation_state="FEEDBACK_SUBMITTED"
            )
        else:
            await self.session_repo.update_state(active_session.session_id, "FEEDBACK_SUBMITTED")

        # Parse recovery status & comments from text
        # Simple extraction: if contains 'good'/'recovered'/'improving' or default
        recovery_status = "RECOVERED" if any(w in message.lower() for w in ["good", "recovered", "improved", "better"]) else "IN_PROGRESS"
        
        saved_log = await self.session_repo.save_feedback(
            case_session_id=active_session.session_id,
            advisor_user_id=context.user_id,
            recovery_status=recovery_status,
            discrepancy_notes=message,
            service_feedback=message
        )

        return {
            "session_id": str(active_session.session_id),
            "conversation_state": "FEEDBACK_SUBMITTED",
            "extracted_patient_id": str(active_session.patient_id) if active_session.patient_id else None,
            "reply_message": "Post-care feedback has been logged directly into Clinical Curator staging (Component 8).",
            "handoff_target": "COMPONENT_8_FEEDBACK"
        }
