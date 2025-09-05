import logging
import sys
from typing import Any
from document_retriever_api.core.config import settings

# Configure structured logging
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper()),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)

logger = logging.getLogger(settings.app_name)


def get_logger(name: str) -> logging.Logger:
    """Get a logger instance for the given name."""
    return logging.getLogger(f"{settings.app_name}.{name}")


def log_request_info(request_id: str, user: str, endpoint: str, method: str) -> None:
    """Log request information."""
    logger.info(
        "Request processed",
        extra={
            "request_id": request_id,
            "user": user,
            "endpoint": endpoint,
            "method": method,
        }
    )
