from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from document_retriever_api.api.routers import health, documents, auth, tasks, exams, vectorstore, chat, agent
from document_retriever_api.core.config import settings
from document_retriever_api.core.logging import get_logger
import time
import uuid
from document_retriever_api.vectorstore.qdrant_client import QdrantVectorstore

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events."""
    # Startup
    logger.info("Starting Document Loading API")
    logger.info(f"Checking if collection {settings.qdrant_default_collection} exists")
    if not QdrantVectorstore().collection_exists(settings.qdrant_default_collection):
        logger.info(f"Collection {settings.qdrant_default_collection} does not exist, creating it")
        QdrantVectorstore().create_collection(settings.qdrant_default_collection)
    else:
        logger.info(f"Collection {settings.qdrant_default_collection} already exists")
    yield
    # Shutdown
    logger.info("Shutting down Document Loading API")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title=settings.app_name,
        description="Document Loading API with authentication and task management",
        version="0.1.0",
        lifespan=lifespan
    )
    
    # Add middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Configure appropriately for production
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["*"]  # Configure appropriately for production
    )
    
    # Add request logging middleware
    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        request_id = str(uuid.uuid4())
        start_time = time.time()
        
        # Add request ID to request state
        request.state.request_id = request_id
        
        # Log request
        logger.info(
            f"Request started",
            extra={
                "request_id": request_id,
                "method": request.method,
                "url": str(request.url),
                "client_ip": request.client.host if request.client else None,
            }
        )
        
        response = await call_next(request)
        
        # Log response
        process_time = time.time() - start_time
        logger.info(
            f"Request completed",
            extra={
                "request_id": request_id,
                "status_code": response.status_code,
                "process_time": process_time,
            }
        )
        
        return response
    
    # Include routers
    app.include_router(health.router, prefix="/health", tags=["health"])
    app.include_router(auth.router, prefix="/auth", tags=["authentication"])
    app.include_router(documents.router, prefix="/documents", tags=["documents"])
    app.include_router(tasks.router, prefix="/tasks", tags=["tasks"])
    app.include_router(exams.router, prefix="/exams", tags=["exams"])
    app.include_router(vectorstore.router, prefix="/vectorstore", tags=["vectorstore"])
    app.include_router(chat.router, prefix="/chat", tags=["chat"])
    app.include_router(agent.router, prefix="/agent", tags=["agent"])
    
    return app


app = create_app()
