from typing import Dict, Any, Optional, List
from app.domain.interfaces.intake_handler import IIntakeOptionHandler
from app.domain.interfaces.authorizer import UserSecurityContext
from app.domain.exceptions import ValidationError

class IntakeRouter:
    """
    Open/Closed Dispatcher for Component 3A.
    Dispatches to registered IIntakeOptionHandler strategies without branching logic.
    """
    def __init__(self, handlers: List[IIntakeOptionHandler]):
        self._handlers: Dict[str, IIntakeOptionHandler] = {
            h.option_key: h for h in handlers
        }

    def register_handler(self, handler: IIntakeOptionHandler) -> None:
        self._handlers[handler.option_key] = handler

    async def route_intake(
        self,
        context: UserSecurityContext,
        selected_option: str,
        session_id: Optional[str],
        message: str
    ) -> Dict[str, Any]:
        normalized_option = selected_option.strip().upper()
        handler = self._handlers.get(normalized_option)
        if not handler:
            valid_keys = ", ".join(self._handlers.keys())
            raise ValidationError(f"Invalid option '{selected_option}'. Valid options: {valid_keys}")

        return await handler.handle(context, session_id, message)
