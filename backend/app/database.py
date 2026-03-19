from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import text
from app.config import settings

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    connect_args={"check_same_thread": False},
)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


async def init_db():
    """Create all tables on first launch, and migrate schema for existing DBs."""
    async with engine.begin() as conn:
        from app.models import Package, QuestionUnit, ProofreadTask, ProofreadResult  # noqa
        await conn.run_sync(Base.metadata.create_all)

        # ── Safe migrations (idempotent) ──
        migrations = [
            "ALTER TABLE proofread_results ADD COLUMN previous_ai_output TEXT",
            "ALTER TABLE proofread_results ADD COLUMN retry_count INTEGER DEFAULT 0",
        ]
        for sql in migrations:
            try:
                await conn.execute(text(sql))
            except Exception:
                pass  # Column already exists

