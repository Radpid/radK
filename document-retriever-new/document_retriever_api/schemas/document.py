from pydantic import BaseModel
from typing import Optional, Dict, Any, List
from datetime import datetime


class DocumentBase(BaseModel):
    source: str
    external_id: str
    patient_id: str


class DocumentCreate(DocumentBase):
    pass


class DocumentUpdate(BaseModel):
    title: Optional[str] = None
    title_long: Optional[str] = None
    date: Optional[datetime] = None
    status: Optional[Dict[str, str]] = None
    document_metadata: Optional[Dict[str, Any]] = None
    retriever_metadata: Optional[Dict[str, Any]] = None
    content: Optional[str] = None
    summary: Optional[str] = None
    tags: Optional[Dict[str, Any]] = None
    # chunks field removed - now stored in separate chunks table
    file_path: Optional[str] = None
    file_size: Optional[int] = None
    checksum: Optional[str] = None
    error_message: Optional[str] = None


class DocumentInDB(DocumentBase):
    id: int
    title: Optional[str] = None
    title_long: Optional[str] = None
    date: Optional[datetime] = None
    status: Optional[Dict[str, str]] = None
    document_metadata: Optional[Dict[str, Any]] = None
    retriever_metadata: Optional[Dict[str, Any]] = None
    content: Optional[str] = None
    summary: Optional[str] = None
    tags: Optional[Dict[str, Any]] = None
    # chunks field removed - now stored in separate chunks table
    file_path: Optional[str] = None
    file_size: Optional[int] = None
    checksum: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class Document(DocumentInDB):
    pass


class BatchExtractionProgress(BaseModel):
    """Progress information for batch extraction tasks."""
    status: str
    total_documents: int
    processed_count: int
    successful_count: int
    failed_count: int
    current_document: Optional[str] = None
    results: list[Dict[str, Any]] = []
    progress_percentage: int


class TaskStatus(BaseModel):
    task_id: str
    status: str
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    exc_type: Optional[str] = None
    exc_message: Optional[str] = None


class DocumentList(BaseModel):
    documents: list[Document]
    total: int
    page: int
    size: int
    pages: int
