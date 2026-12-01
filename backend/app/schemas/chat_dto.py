import uuid
from typing import Optional, List, Dict, Any
from pydantic import BaseModel

class QuickOption(BaseModel):
    id: str
    label: str

class ChatStartResponse(BaseModel):
    greeting: str
    quick_options: List[QuickOption]

class IntakeRequest(BaseModel):
    session_id: Optional[str] = None
    selected_option: str  # NEW_PATIENT, EXISTING_PATIENT, FEEDBACK
    message: str

class IntakeResponse(BaseModel):
    session_id: Optional[str] = None
    conversation_state: str
    extracted_patient_id: Optional[str] = None
    reply_message: str
    handoff_target: Optional[str] = None  # COMPONENT_3B_CONDITION, SAVED_PLAN_VIEW, COMPONENT_6_RX_OVERRIDE, COMPONENT_8_FEEDBACK
    sub_options: Optional[List[Dict[str, str]]] = None
    saved_plan_data: Optional[Dict[str, Any]] = None
    family_members: Optional[List[Dict[str, str]]] = None
