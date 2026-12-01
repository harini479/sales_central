from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.v1.router import api_v1_router
from app.core.config import settings

app = FastAPI(
    title="Sales Central Modular Monolith API",
    description="Slice 1: Auth, Tenant Gateway & 3-Option Intake Router (Component 3A)",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_v1_router)

@app.get("/health", tags=["Health"])
async def health_check():
    return {"status": "healthy", "slice": 1, "environment": settings.ENVIRONMENT}
