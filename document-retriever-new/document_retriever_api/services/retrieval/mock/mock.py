import os
import hashlib
from pathlib import Path
from typing import Optional, Dict, Any, List, Iterable, AsyncGenerator, Callable
from datetime import datetime
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..base import BaseDocumentRetriever, RetrievedDocument, AuthenticationResult
from document_retriever_api.core.logging import get_logger
from document_retriever_api.db.models.document import Document
from document_retriever_api.db.session import SessionLocal
from document_retriever_api.core.config import settings

logger = get_logger(__name__)


class MockRetriever(BaseDocumentRetriever):
    name = "mock"

    def __init__(self):
        # Path to the mock data directory
        self.data_dir = Path(__file__).parent / "data"
        self.document_folder = Path(settings.document_folder) / "mock"

    async def authenticate(self, credentials: Optional[Dict[str, Any]] = None) -> AuthenticationResult:
        """Mock authentication - always succeeds."""
        logger.info("Mock authentication successful")
        return AuthenticationResult(
            success=True,
            parameters={"auth_type": "mock"}
        )

    async def list(self, query: dict, auth_params: Optional[Dict[str, Any]] = None) -> AsyncGenerator[RetrievedDocument, None]:
        """List documents from mock data based on query parameters."""
        try:
            # Parse query parameters
            patient_id = query.get("patient_id")
            if not patient_id:
                raise ValueError("PIZ (patient ID) is required for mock queries")

            # Get the patient directory
            patient_dir = self.data_dir / str(patient_id)
            if not patient_dir.exists():
                logger.warning(f"Patient directory {patient_dir} does not exist")
                return

            # List all PDF files in the patient directory
            pdf_files = list(patient_dir.glob("*.pdf"))
            
            for pdf_file in pdf_files:
                # Extract external_id from filename (last part before .pdf)
                filename = pdf_file.stem  # filename without extension
                external_id = filename.split("_")[-1] if "_" in filename else filename
                
                # Create metadata
                metadata = {
                    "filename": pdf_file.name,
                    "patient_id": patient_id,
                    "file_path": str(pdf_file),
                    "file_size": pdf_file.stat().st_size,
                    "created_at": datetime.fromtimestamp(pdf_file.stat().st_ctime).isoformat(),
                    "modified_at": datetime.fromtimestamp(pdf_file.stat().st_mtime).isoformat()
                }
                
                yield RetrievedDocument(
                    external_id=external_id,
                    status="completed",
                    title=filename,
                    title_long=filename,
                    date=datetime.fromtimestamp(pdf_file.stat().st_ctime),
                    bytes_blob=None,  # Don't fetch content in list
                    metadata=metadata,
                    retriever_metadata=metadata
                )
                
        except Exception as e:
            logger.error(f"Mock list failed: {e}")
            raise

    async def _fetch_single(self, external_id: str, auth_params: Optional[Dict[str, Any]] = None) -> RetrievedDocument:
        """Fetch a single document from mock data with database storage."""
        try:
            # Check if document already exists in database and file is accessible
            async with SessionLocal() as session:
                result = await session.execute(
                    select(Document).where(
                        Document.external_id == external_id,
                        Document.source == "mock"
                    )
                )
                existing_doc = result.scalar_one_or_none()
                
                if existing_doc and existing_doc.file_path and Path(existing_doc.file_path).exists():
                    logger.info(f"Document {external_id} already exists in database with file at {existing_doc.file_path}")
                    
                    # Read the existing file
                    with open(existing_doc.file_path, "rb") as f:
                        file_content = f.read()
                    
                    return RetrievedDocument(
                        external_id=external_id,
                        status="Already in database",
                        title=existing_doc.title,
                        title_long=existing_doc.title_long,
                        date=existing_doc.date,
                        bytes_blob=file_content,
                        metadata=existing_doc.document_metadata or {},
                        retriever_metadata=existing_doc.retriever_metadata or {}
                    )

            # Document not in database or file missing, proceed with search and storage
            # Search for the file across all patient directories
            document_found = False
            pdf_file = None
            metadata = {}
            
            for patient_dir in self.data_dir.iterdir():
                if not patient_dir.is_dir():
                    continue
                    
                # Look for files that end with the external_id
                matching_files = list(patient_dir.glob(f"*_{external_id}.pdf"))
                if matching_files:
                    pdf_file = matching_files[0]
                    
                    # Read the file content
                    with open(pdf_file, "rb") as f:
                        file_content = f.read()
                    
                    # Create metadata
                    metadata = {
                        "filename": pdf_file.name,
                        "patient_id": patient_dir.name,
                        "file_path": str(pdf_file),
                        "file_size": len(file_content),
                        "created_at": datetime.fromtimestamp(pdf_file.stat().st_ctime).isoformat(),
                        "modified_at": datetime.fromtimestamp(pdf_file.stat().st_mtime).isoformat()
                    }
                    
                    document_found = True
                    break
            
            if not document_found:
                raise ValueError(f"Document {external_id} not found in mock data")

            # Save document to database
            async with SessionLocal() as session:
                # Check if document already exists (might have been created by another process)
                result = await session.execute(
                    select(Document).where(
                        Document.external_id == external_id,
                        Document.source == "mock"
                    )
                )
                existing_doc = result.scalar_one_or_none()
                
                if existing_doc:
                    # Update existing document
                    existing_doc.update_status("ingestion", "completed")
                    existing_doc.document_metadata = metadata
                    existing_doc.file_path = str(pdf_file)
                    existing_doc.file_size = len(file_content)
                    existing_doc.checksum = hashlib.sha256(file_content).hexdigest()
                    existing_doc.error_message = None
                    document = existing_doc
                else:
                    # Create new document
                    document = Document(
                        source="mock",
                        external_id=external_id,
                        patient_id=metadata["patient_id"],
                        status={"ingestion": "completed"},
                        document_metadata=metadata,
                        file_path=str(pdf_file),
                        file_size=len(file_content),
                        checksum=hashlib.sha256(file_content).hexdigest()
                    )
                    session.add(document)
                
                await session.commit()
                await session.refresh(document)
                logger.info(f"Document {external_id} saved to database with file at {pdf_file}")

            return RetrievedDocument(
                external_id=external_id,
                status="Completed",
                title=metadata.get("filename", ""),
                title_long=metadata.get("filename", ""),
                date=datetime.fromisoformat(metadata.get("created_at", "")) if metadata.get("created_at") else None,
                bytes_blob=file_content,
                metadata=metadata,
                retriever_metadata=metadata
            )
            
        except Exception as e:
            logger.error(f"Mock fetch failed for {external_id}: {e}")
            raise

    async def fetch(
        self, 
        external_ids: List[str], 
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
        auth_params: Optional[Dict[str, Any]] = None
    ) -> List[RetrievedDocument]:
        """Fetch multiple documents from mock data by external IDs with optional progress tracking."""
        documents = []
        total = len(external_ids)
        
        for i, external_id in enumerate(external_ids):
            try:
                document = await self._fetch_single(external_id, auth_params)
                documents.append(document)
                
                if progress_callback:
                    progress_callback(i + 1, total, external_id)
                    
            except Exception as e:
                # Log error but continue with other documents
                logger.error(f"Failed to fetch document {external_id}: {e}")
                
                # Create a document with error information
                error_doc = RetrievedDocument(
                    external_id=external_id,
                    status=f"error: {str(e)}",
                    title=None,
                    title_long=None,
                    date=None,
                    bytes_blob=None,
                    metadata={},
                    retriever_metadata={}
                )
                documents.append(error_doc)
                
                if progress_callback:
                    progress_callback(i + 1, total, external_id)
        
        return documents

    async def prepare_document_file(self, document: Document, auth_params: Optional[Dict[str, Any]] = None) -> Optional[Path]:
        """Prepare a document file for processing by ensuring it exists on disk."""
        if not document:
            logger.warning("Document is None — skipping")
            return None

        # Extract file path from document metadata
        metadata = document.document_metadata or {}
        file_path_str = metadata.get("file_path")
        
        if not file_path_str:
            logger.warning(f"Document {document.external_id} missing file_path in metadata")
            return None

        file_path = Path(file_path_str)
        
        if not file_path.exists():
            logger.warning(f"File path {file_path} does not exist for document {document.external_id}")
            return None

        logger.info(f"Document {document.external_id} file is ready at {file_path}")
        return file_path

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        pass
