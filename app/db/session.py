from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings

settings = get_settings()
database_url = settings.sqlalchemy_database_url

engine_options = {"future": True, "pool_pre_ping": True}
if database_url.startswith("postgresql+"):
    engine_options.update(pool_size=3, max_overflow=2)

engine = create_async_engine(database_url, **engine_options)
SessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)


async def get_db_session() -> AsyncSession:
    async with SessionLocal() as session:
        yield session
