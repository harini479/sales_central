import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pytest
import pytest_asyncio
import uuid
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.pool import StaticPool
from sqlalchemy import event

from app.core.database import Base, get_db
from app.main import app
from app.core.security.password import PasswordHandler
from app.infrastructure.models.tenant_model import Tenant
from app.infrastructure.models.user_model import User

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"

test_engine = create_async_engine(
    TEST_DB_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

@event.listens_for(test_engine.sync_engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()

TestingSessionLocal = async_sessionmaker(
    bind=test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False
)

@pytest_asyncio.fixture(autouse=True)
async def prepare_database():
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

@pytest_asyncio.fixture
async def db_session():
    async with TestingSessionLocal() as session:
        yield session

@pytest_asyncio.fixture
async def client(db_session: AsyncSession):
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
    app.dependency_overrides.clear()

@pytest_asyncio.fixture
async def seed_data(db_session: AsyncSession):
    # 1. Tenants: Apollo Vizag & Apollo Hyderabad
    vizag_tenant = Tenant(
        tenant_id=uuid.uuid4(),
        org_name="Apollo Hospitals",
        branch_name="Vizag Branch",
        city="Visakhapatnam",
        status="ACTIVE"
    )
    hyd_tenant = Tenant(
        tenant_id=uuid.uuid4(),
        org_name="Apollo Hospitals",
        branch_name="Hyderabad Branch",
        city="Hyderabad",
        status="ACTIVE"
    )
    db_session.add_all([vizag_tenant, hyd_tenant])
    await db_session.flush()

    # 2. Users:
    rep_user = User(
        user_id=uuid.uuid4(),
        email="rep.vizag@apollo.com",
        password_hash=PasswordHandler.hash_password("Pass123!"),
        full_name="Ramesh Kumar",
        role="INTERNAL_FIELD_REP",
        tenant_id=vizag_tenant.tenant_id,
        status="ACTIVE"
    )

    advisor_user = User(
        user_id=uuid.uuid4(),
        email="advisor@example.com",
        password_hash=PasswordHandler.hash_password("Advisor123!"),
        full_name="Harini Advisor",
        role="ADVISOR",
        tenant_id=None,
        referral_slug="HARINI2026",
        status="ACTIVE"
    )

    db_session.add_all([rep_user, advisor_user])
    await db_session.commit()

    return {
        "vizag_tenant": vizag_tenant,
        "hyd_tenant": hyd_tenant,
        "rep_user": rep_user,
        "advisor_user": advisor_user
    }
