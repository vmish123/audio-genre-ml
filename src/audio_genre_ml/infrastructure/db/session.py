from sqlalchemy import Engine, create_engine, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import Session, sessionmaker


def create_sync_engine(database_url: str) -> Engine:
    """Создаёт синхронный движок SQLAlchemy."""
    return create_engine(database_url, pool_pre_ping=True)


def create_sync_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Создаёт фабрику синхронных сессий SQLAlchemy."""
    return sessionmaker(bind=engine, expire_on_commit=False)


def create_async_db_engine(async_database_url: str) -> AsyncEngine:
    """Создаёт асинхронный движок SQLAlchemy и asyncpg."""
    return create_async_engine(async_database_url, pool_pre_ping=True)


def create_async_session_factory(
    engine: AsyncEngine,
) -> async_sessionmaker[AsyncSession]:
    """Создаёт фабрику асинхронных сессий SQLAlchemy."""
    return async_sessionmaker(bind=engine, expire_on_commit=False)


class SqlAlchemyAsyncHealthChecker:
    """Реализация AsyncDatabaseHealthChecker поверх async SQLAlchemy."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def is_healthy(self) -> bool:
        """Проверяет соединение с PostgreSQL запросом SELECT 1."""
        try:
            async with self._session_factory() as session:
                await session.execute(text("SELECT 1"))
            return True
        except Exception:
            return False
