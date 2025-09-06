from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from document_retriever_api.db.session import get_db
from document_retriever_api.core.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)


@router.get("/live")
async def live():
    """Liveness check endpoint."""
    return {"status": "ok", "service": "document-retriever-api"}


@router.get("/ready")
async def ready(db: AsyncSession = Depends(get_db)):
    """Readiness check endpoint."""
    try:
        # Test database connection
        await db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected"}
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        return {"status": "error", "database": "disconnected"}
