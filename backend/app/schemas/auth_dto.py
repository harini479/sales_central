import uuid
from typing import Optional, List
from pydantic import BaseModel, EmailStr

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    user_name: str
    referral_slug: Optional[str] = None

class UserContextDTO(BaseModel):
    user_id: uuid.UUID
    email: str
    role: str
    full_name: str
    tenant_id: Optional[uuid.UUID] = None
    access_tiers: List[str]
    referral_slug: Optional[str] = None
