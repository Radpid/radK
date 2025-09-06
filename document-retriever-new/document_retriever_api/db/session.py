from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine
from typing import AsyncGenerator
from document_retriever_api.core.config import settings
import asyncio
from contextlib import asynccontextmanager

engine = create_async_engine(
    settings.database_url, 
    pool_pre_ping=True,
    pool_size=20,  # Adjust based on your worker count
    max_overflow=30,  # Allow additional connections
    pool_recycle=3600,  # Recycle connections every hour
)
SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


sync_engine = create_engine(
    settings.database_url.replace('+asyncpg', '+psycopg2'),
    pool_pre_ping=True,
    pool_size=20,
    max_overflow=30,
    pool_recycle=3600,
)

SyncSessionLocal = sessionmaker(sync_engine, expire_on_commit=False)




async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency to get database session."""
    async with SessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


@asynccontextmanager
async def get_async_db_session():
    """
    Context manager for database sessions in Celery tasks.
    Properly handles session lifecycle and connection pooling.
    """
    session = SessionLocal()
    try:
        yield session
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    finally:
        await session.close()


async def execute_in_transaction(operation, *args, **kwargs):
    """
    Execute a database operation within a transaction.
    Automatically handles commit/rollback and session cleanup.
    
    Args:
        operation: Async function that takes a session as first argument
        *args: Arguments to pass to the operation
        **kwargs: Keyword arguments to pass to the operation
    
    Returns:
        Result of the operation
    """
    async with get_async_db_session() as session:
        return await operation(session, *args, **kwargs)


# For synchronous Celery tasks (if needed)
def get_sync_db_session():
    """
    Get a synchronous database session for Celery tasks.
    Use this only if you need synchronous database operations.
    """
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    
    sync_engine = create_engine(
        settings.database_url.replace('+asyncpg', '+psycopg2'),
        pool_pre_ping=True,
        pool_size=20,
        max_overflow=30,
        pool_recycle=3600,
    )
    SyncSessionLocal = sessionmaker(sync_engine, expire_on_commit=False)
    
    return SyncSessionLocal()
