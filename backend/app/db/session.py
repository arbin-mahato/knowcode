from collections.abc import AsyncGenerator

from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

from app.core.config import settings

Base = declarative_base()

# Async engine for FastAPI requests
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    future=True,
    pool_pre_ping=True,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

# Synchronous engine and session for synchronous services (AgentTools, Copilot, Webhooks)
sync_engine = create_engine(
    settings.DATABASE_URL_SYNC,
    echo=False,
    pool_pre_ping=True,
)

SyncSessionLocal = sessionmaker(
    bind=sync_engine,
    class_=Session,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


def get_sync_db():
    session = SyncSessionLocal()
    try:
        yield session
    finally:
        session.close()


async def check_db_health() -> dict[str, str | bool]:
    """Check database connection and pgvector extension status."""
    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(text("SELECT 1;"))
            row = result.scalar()
            if row != 1:
                return {"status": "unhealthy", "message": "Unexpected scalar response"}

            # Verify pgvector extension
            ext_check = await session.execute(
                text("SELECT extname FROM pg_extension WHERE extname = 'vector';")
            )
            has_pgvector = ext_check.scalar() is not None

            return {
                "status": "healthy",
                "pgvector_installed": has_pgvector,
            }
    except Exception as e:  # noqa: BLE001
        return {"status": "unhealthy", "error": str(e)}
