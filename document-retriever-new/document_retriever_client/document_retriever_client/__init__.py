"""
Document Retriever API Client

A Python client library for interacting with the Document Retriever API.
"""

from .client import DocumentRetrieverClient
from .exceptions import (
    AuthenticationError,
    DocumentNotFoundError,
    APIError,
    TaskError,
    ValidationError,
)

__version__ = "0.1.0"
__all__ = [
    "DocumentRetrieverClient",
    "AuthenticationError",
    "DocumentNotFoundError", 
    "APIError",
    "TaskError",
    "ValidationError",
]
