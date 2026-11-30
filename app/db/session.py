from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings

settings = get_settings()

connect_args = {"ssl": "require"} if settings.database_ssl and settings.sqlalchemy_database_url.startswith("postgresql+") else {}
engine = create_async_engine(settings.sqlalchemy_database_url, future=True, connect_args=connect_args)
SessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)


async def get_db_session() -> AsyncSession:
    async with SessionLocal() as session:
        yield session

