from typing import Protocol, Dict, Any, Optional
from app.domain.interfaces.authorizer import UserSecurityContext

class IIntakeOptionHandler(Protocol):
    @property
    def option_key(self) -> str:
        ...

    async def handle(
        self,
        context: UserSecurityContext,
        session_id: Optional[str],
        message: str
    ) -> Dict[str, Any]:
        ...
