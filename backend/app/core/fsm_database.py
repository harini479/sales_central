from typing import Optional, AsyncGenerator
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from app.core.config import settings
from app.core.database import _build_async_db_url

_fsm_engine = None
_FsmSessionLocal = None

if settings.FSM_DATABASE_URL:
    fsm_url, fsm_connect_args = _build_async_db_url(settings.FSM_DATABASE_URL)
    _fsm_engine = create_async_engine(
        fsm_url,
        echo=False,
        connect_args=fsm_connect_args,
        future=True
    )
    _FsmSessionLocal = async_sessionmaker(
        bind=_fsm_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False
    )

async def get_fsm_db() -> AsyncGenerator[Optional[AsyncSession], None]:
    """
    Yields an AsyncSession connected to the separate FSM Supabase DB if configured,
    otherwise yields None so services gracefully fall back to DEMO_FALLBACK / local fsm_app.
    """
    if not _FsmSessionLocal:
        yield None
        return

    async with _FsmSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
