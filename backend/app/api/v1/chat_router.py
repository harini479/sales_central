from fastapi import APIRouter, Depends, HTTPException, status
from app.schemas.chat_dto import ChatStartResponse, IntakeRequest, IntakeResponse
from app.services.intake.router import IntakeRouter
from app.domain.interfaces.authorizer import UserSecurityContext
from app.api.dependencies import get_intake_router, get_current_user_context
from app.domain.exceptions import ValidationError

router = APIRouter(prefix="/chat", tags=["Chat & Intake"])

@router.post("/start", response_model=ChatStartResponse)
async def start_chat(
    context: UserSecurityContext = Depends(get_current_user_context)
):
    """
    Returns the initial greeting and the 3 quick-reply options as required by auth.docx Component 3A.
    """
    return ChatStartResponse(
        greeting=f"Welcome back, {context.full_name}! How would you like to proceed?",
        quick_options=[
            {"id": "NEW_PATIENT", "label": "1. New Patient Plan"},
            {"id": "EXISTING_PATIENT", "label": "2. Existing Patient"},
            {"id": "FEEDBACK", "label": "3. Post-Care Feedback"}
        ]
    )

@router.post("/intake", response_model=IntakeResponse)
async def intake(
    request: IntakeRequest,
    context: UserSecurityContext = Depends(get_current_user_context),
    intake_router: IntakeRouter = Depends(get_intake_router)
):
    """
    Component 3A state handler.
    Processes selected_option: NEW_PATIENT | EXISTING_PATIENT | FEEDBACK
    """
    try:
        result = await intake_router.route_intake(
            context=context,
            selected_option=request.selected_option,
            session_id=request.session_id,
            message=request.message
        )
        return IntakeResponse(**result)
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e)
        )
