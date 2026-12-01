from fastapi import APIRouter
from app.api.v1.auth_router import router as auth_router
from app.api.v1.chat_router import router as chat_router
from app.api.v1.condition_router import router as condition_router
from app.api.v1.routing_router import router as routing_router
from app.api.v1.field_rep_router import router as field_rep_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(auth_router)
api_v1_router.include_router(chat_router)
api_v1_router.include_router(condition_router)
api_v1_router.include_router(routing_router)
api_v1_router.include_router(field_rep_router)
