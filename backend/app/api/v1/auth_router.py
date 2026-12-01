from fastapi import APIRouter, Depends, HTTPException, status
from app.schemas.auth_dto import LoginRequest, TokenResponse
from app.services.auth_service import AuthService
from app.api.dependencies import get_auth_service
from app.domain.exceptions import AuthenticationError

router = APIRouter(prefix="/auth", tags=["Authentication"])

@router.post("/login", response_model=TokenResponse)
async def login(
    creds: LoginRequest,
    auth_service: AuthService = Depends(get_auth_service)
):
    try:
        return await auth_service.authenticate(creds)
    except AuthenticationError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e)
        )
