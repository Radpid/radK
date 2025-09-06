"""
Pydantic models for the Document Retriever API Client.
"""

from typing import Optional, List, Dict, Any, Union
from datetime import datetime
from pydantic import BaseModel, Field, validator


class LoginRequest(BaseModel):
    """Model for login request."""
    username: str = Field(..., description="Username for authentication")
    password: str = Field(..., description="Password for authentication")
    role: Optional[str] = Field("user", description="User role")
    retriever_credentials: Optional[Dict[str, Any]] = Field(None, description="Retriever authentication credentials")


class TokenResponse(BaseModel):
    """Model for authentication token response."""
    access_token: str = Field(..., description="JWT access token")
    token_type: str = Field(..., description="Token type (usually 'bearer')")
    user: Optional[str] = Field(None, description="Username")
    role: Optional[str] = Field(None, description="User role")


class DocumentMetadata(BaseModel):
    """Model for document metadata."""
    external_id: str = Field(..., description="External document ID")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Document metadata")
    has_content: Optional[bool] = Field(None, description="Whether document has content")


class DocumentListResponse(BaseModel):
    """Model for document list response."""
    source: str = Field(..., description="Document source")
    documents: List[DocumentMetadata] = Field(..., description="List of documents")
    total: int = Field(..., description="Total number of documents")


class DocumentFetchResponse(BaseModel):
    """Model for document fetch response."""
    source: str = Field(..., description="Document source")
    documents: List[Dict[str, Any]] = Field(..., description="List of fetched documents")
    total_requested: int = Field(..., description="Total number of documents requested")
    total_retrieved: int = Field(..., description="Total number of documents retrieved")
    successful: int = Field(..., description="Number of successfully retrieved documents")


class TaskResponse(BaseModel):
    """Model for task response."""
    message: str = Field(..., description="Task message")
    task_id: str = Field(..., description="Task ID")
    total_documents: int = Field(..., description="Total number of documents")


class TaskStatus(BaseModel):
    """Model for task status."""
    task_id: str = Field(..., description="Task ID")
    status: str = Field(..., description="Task status (pending, processing, completed, failed, cancelled)")
    result: Optional[Dict[str, Any]] = Field(None, description="Task result")
    error: Optional[str] = Field(None, description="Error message if task failed")
    exc_type: Optional[str] = Field(None, description="Exception type if task failed")
    exc_message: Optional[str] = Field(None, description="Exception message if task failed")


class HealthResponse(BaseModel):
    """Model for health check response."""
    status: str = Field(..., description="Health status")
    service: Optional[str] = Field(None, description="Service name")
    database: Optional[str] = Field(None, description="Database status")


class DocumentSchema(BaseModel):
    """Model for document schema."""
    id: Optional[int] = Field(None, description="Document ID")
    external_id: str = Field(..., description="External document ID")
    source: str = Field(..., description="Document source")
    patient_id: str = Field(..., description="Patient ID")
    title: Optional[str] = Field(None, description="Document title")
    summary: Optional[str] = Field(None, description="Summary of the Document")
    content: Optional[str] = Field(None, description="Content (Markdown) of the Document")
    description: Optional[str] = Field(None, description="Document description")
    file_path: Optional[str] = Field(None, description="File path")
    file_size: Optional[int] = Field(None, description="File size in bytes")
    mime_type: Optional[str] = Field(None, description="MIME type")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Document metadata")
    status: Optional[str] = Field(None, description="Document status")
    created_at: Optional[datetime] = Field(None, description="Creation timestamp")
    updated_at: Optional[datetime] = Field(None, description="Last update timestamp")


class DeleteResponse(BaseModel):
    """Model for delete response."""
    message: str = Field(..., description="Delete message")
    file_deleted: Optional[bool] = Field(None, description="Whether file was deleted")
    file_note: Optional[str] = Field(None, description="File deletion note")


class ClientConfig(BaseModel):
    """Model for client configuration."""
    base_url: str = Field(..., description="API base URL")
    timeout: int = Field(30, description="Request timeout in seconds")
    retries: int = Field(3, description="Number of retry attempts")
    verify_ssl: bool = Field(True, description="Whether to verify SSL certificates")
    headers: Dict[str, str] = Field(default_factory=dict, description="Additional headers")
    
    @validator('base_url')
    def validate_base_url(cls, v):
        """Validate base URL format."""
        if not v.startswith(('http://', 'https://')):
            raise ValueError('base_url must start with http:// or https://')
        return v.rstrip('/')
    
    @validator('timeout')
    def validate_timeout(cls, v):
        """Validate timeout value."""
        if v <= 0:
            raise ValueError('timeout must be positive')
        return v
    
    @validator('retries')
    def validate_retries(cls, v):
        """Validate retries value."""
        if v < 0:
            raise ValueError('retries must be non-negative')
        return v
