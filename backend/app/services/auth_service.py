import uuid
from app.domain.interfaces.repositories import IUserRepo
from app.core.security.password import PasswordHandler
from app.core.security.tokens import TokenManager
from app.domain.exceptions import AuthenticationError
from app.schemas.auth_dto import LoginRequest, TokenResponse

class AuthService:
    def __init__(self, user_repo: IUserRepo):
        self.user_repo = user_repo

    async def authenticate(self, creds: LoginRequest) -> TokenResponse:
        user = await self.user_repo.get_by_email(creds.email)
        if not user or user.status != "ACTIVE":
            raise AuthenticationError("Invalid email or password")

        if not PasswordHandler.verify_password(creds.password, user.password_hash):
            raise AuthenticationError("Invalid email or password")

        payload = {
            "sub": str(user.user_id),
            "role": user.role,
            "email": user.email
        }
        token = TokenManager.create_access_token(payload)

        return TokenResponse(
            access_token=token,
            role=user.role,
            user_name=user.full_name,
            referral_slug=user.referral_slug
        )
