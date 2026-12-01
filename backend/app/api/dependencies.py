import uuid
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.security.tokens import TokenManager
from app.infrastructure.repositories.user_repo import UserRepo
from app.infrastructure.repositories.patient_repo import PatientRepo
from app.infrastructure.repositories.session_repo import SessionRepo
from app.services.auth_service import AuthService
from app.services.tenant_gateway import TenantGateway
from app.services.intake.new_patient import NewPatientIntakeHandler
from app.services.intake.existing_patient import ExistingPatientIntakeHandler
from app.services.intake.feedback import FeedbackIntakeHandler
from app.services.intake.router import IntakeRouter
from app.domain.interfaces.authorizer import UserSecurityContext
from app.domain.exceptions import AuthenticationError, AuthorizationError

security_bearer = HTTPBearer(auto_error=True)

def get_user_repo(db: AsyncSession = Depends(get_db)) -> UserRepo:
    return UserRepo(db)

def get_patient_repo(db: AsyncSession = Depends(get_db)) -> PatientRepo:
    return PatientRepo(db)

def get_session_repo(db: AsyncSession = Depends(get_db)) -> SessionRepo:
    return SessionRepo(db)

def get_auth_service(user_repo: UserRepo = Depends(get_user_repo)) -> AuthService:
    return AuthService(user_repo)

def get_tenant_gateway(user_repo: UserRepo = Depends(get_user_repo)) -> TenantGateway:
    return TenantGateway(user_repo)

def get_intake_router(
    patient_repo: PatientRepo = Depends(get_patient_repo),
    session_repo: SessionRepo = Depends(get_session_repo)
) -> IntakeRouter:
    return IntakeRouter([
        NewPatientIntakeHandler(patient_repo, session_repo),
        ExistingPatientIntakeHandler(patient_repo, session_repo),
        FeedbackIntakeHandler(patient_repo, session_repo)
    ])

async def get_current_user_context(
    credentials: HTTPAuthorizationCredentials = Depends(security_bearer),
    tenant_gateway: TenantGateway = Depends(get_tenant_gateway)
) -> UserSecurityContext:
    token = credentials.credentials
    try:
        payload = TokenManager.decode_access_token(token)
        user_id_str = payload.get("sub")
        if not user_id_str:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token payload"
            )
        user_id = uuid.UUID(user_id_str)
        context = await tenant_gateway.resolve_context(user_id)
        return context
    except (AuthenticationError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"}
        )
    except AuthorizationError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e)
        )

def require_role(*allowed_roles: str):
    async def _role_guard(
        context: UserSecurityContext = Depends(get_current_user_context)
    ) -> UserSecurityContext:
        if context.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access restricted to {', '.join(allowed_roles)}"
            )
        return context
    return _role_guard
