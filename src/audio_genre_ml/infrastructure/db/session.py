from sqlalchemy import Engine, create_engine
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
