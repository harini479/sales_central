from urllib.parse import quote_plus, unquote
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import declarative_base
from app.core.config import settings

Base = declarative_base()

def _build_async_db_url(raw_url: str) -> tuple[str, dict]:
    """
    Safely formats DATABASE_URL for asyncpg, encoding special characters in passwords
    (such as @ or #) and adding SSL when connecting to remote Supabase hosts.
    """
    url = raw_url.strip()
    if url.startswith("postgresql+asyncpg://"):
        scheme = "postgresql+asyncpg"
        rest = url[len("postgresql+asyncpg://"):]
    elif url.startswith("postgresql://"):
        scheme = "postgresql+asyncpg"
        rest = url[len("postgresql://"):]
    else:
        return url, {}

    connect_args: dict = {}
    if "@" in rest:
        userinfo, hostpart = rest.rsplit("@", 1)
        if ":" in userinfo:
            user, password = userinfo.split(":", 1)
            encoded_user = quote_plus(unquote(user))
            encoded_pass = quote_plus(unquote(password))
            url = f"{scheme}://{encoded_user}:{encoded_pass}@{hostpart}"
        else:
            url = f"{scheme}://{rest}"

        if "supabase.co" in hostpart or "pooler.supabase.com" in hostpart:
            connect_args["ssl"] = "require"
        if ":6543" in hostpart:
            # Required for Supabase PgBouncer Transaction Pooler
            connect_args["statement_cache_size"] = 0
    else:
        url = f"{scheme}://{rest}"

    return url, connect_args

db_url, db_connect_args = _build_async_db_url(settings.DATABASE_URL)

# Raw SQL query logging is explicitly disabled (echo=False) to protect PII & clinical privacy
engine = create_async_engine(
    db_url,
    echo=False,
    connect_args=db_connect_args,
    future=True
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False
)

async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
