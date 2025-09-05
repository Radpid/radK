"""
Custom exceptions for the Document Retriever API Client.
"""

from typing import Optional, Dict, Any


class DocumentRetrieverError(Exception):
    """Base exception for all Document Retriever API Client errors."""
    
    def __init__(self, message: str, status_code: Optional[int] = None, details: Optional[Dict[str, Any]] = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.details = details or {}


class AuthenticationError(DocumentRetrieverError):
    """Raised when authentication fails."""
    
    def __init__(self, message: str = "Authentication failed", status_code: Optional[int] = None, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, status_code, details)


class DocumentNotFoundError(DocumentRetrieverError):
    """Raised when a document is not found."""
    
    def __init__(self, source: str, external_id: str, status_code: Optional[int] = None):
        message = f"Document {external_id} not found in source {source}"
        super().__init__(message, status_code, {"source": source, "external_id": external_id})


class APIError(DocumentRetrieverError):
    """Raised when the API returns an error."""
    
    def __init__(self, message: str, status_code: Optional[int] = None, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, status_code, details)


class TaskError(DocumentRetrieverError):
    """Raised when a task operation fails."""
    
    def __init__(self, task_id: str, message: str, status_code: Optional[int] = None, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, status_code, details)
        self.task_id = task_id


class ValidationError(DocumentRetrieverError):
    """Raised when input validation fails."""
    
    def __init__(self, message: str, field: Optional[str] = None, value: Optional[Any] = None):
        details = {}
        if field:
            details["field"] = field
        if value is not None:
            details["value"] = value
        super().__init__(message, None, details)


class ConnectionError(DocumentRetrieverError):
    """Raised when connection to the API fails."""
    
    def __init__(self, message: str = "Failed to connect to API", details: Optional[Dict[str, Any]] = None):
        super().__init__(message, None, details)


class TimeoutError(DocumentRetrieverError):
    """Raised when a request times out."""
    
    def __init__(self, message: str = "Request timed out", timeout: Optional[float] = None):
        details = {}
        if timeout is not None:
            details["timeout"] = timeout
        super().__init__(message, None, details)
