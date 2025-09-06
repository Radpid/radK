from abc import ABC, abstractmethod
from typing import Iterable, Optional, Dict, Any, List, Callable
from dataclasses import dataclass
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


@dataclass
class AuthenticationResult:
    """Result of authentication attempt with optional parameters."""
    success: bool
    parameters: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None


class RetrievedDocument:
    def __init__(self,
                 external_id: str,
                 status: Optional[str],
                 title: Optional[str],
                 title_long: Optional[str],
                 date: Optional[datetime],
                 bytes_blob: Optional[bytes],
                 metadata: Optional[dict],
                 retriever_metadata: Optional[dict]):
        
        self.external_id = external_id
        self.status = status or "Not in database"
        self.title = title
        self.title_long = title_long
        self.date = date
        self.bytes_blob = bytes_blob
        self.metadata = metadata or {}
        self.retriever_metadata = retriever_metadata or {}

class BaseDocumentRetriever(ABC):
    name: str

    @abstractmethod
    async def list(self, query: dict) -> Iterable[RetrievedDocument]:
        """List documents based on query parameters."""
        ...

    @abstractmethod
    async def fetch(
        self, 
        external_ids: List[str], 
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
        auth_params: Optional[Dict[str, Any]] = None
    ) -> List[RetrievedDocument]:
        """Fetch multiple documents by external IDs with optional progress tracking.
        
        Args:
            external_ids: List of external IDs to fetch
            progress_callback: Optional callback function(completed, total, current_id) for progress tracking
            auth_params: Optional authentication parameters
            
        Returns:
            List of RetrievedDocument objects
        """
        ...

    @abstractmethod
    async def authenticate(self, credentials: Optional[Dict[str, Any]] = None) -> AuthenticationResult:
        """Authenticate with the document source.
        
        Args:
            credentials: Optional credentials for authentication (e.g., username, password)
            
        Returns:
            AuthenticationResult with success status and optional parameters to store in token
        """
        ...

    def list_sync(self, query: dict) -> Iterable[RetrievedDocument]:
        """Synchronous version of list method."""
        import asyncio
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # If loop is running, we need to create a new one
                return asyncio.run(self.list(query))
            else:
                return loop.run_until_complete(self.list(query))
        except RuntimeError:
            # No event loop, create one
            return asyncio.run(self.list(query))

    def fetch_sync(
        self, 
        external_ids: List[str], 
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
        auth_params: Optional[Dict[str, Any]] = None
    ) -> List[RetrievedDocument]:
        """Synchronous version of fetch method."""
        import asyncio
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # If loop is running, we need to create a new one
                return asyncio.run(self.fetch(external_ids, progress_callback, auth_params))
            else:
                return loop.run_until_complete(self.fetch(external_ids, progress_callback, auth_params))
        except RuntimeError:
            # No event loop, create one
            return asyncio.run(self.fetch(external_ids, progress_callback, auth_params))

    def authenticate_sync(self, credentials: Optional[Dict[str, Any]] = None) -> AuthenticationResult:
        """Synchronous version of authenticate method."""
        import asyncio
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # If loop is running, we need to create a new one
                return asyncio.run(self.authenticate(credentials))
            else:
                return loop.run_until_complete(self.authenticate(credentials))
        except RuntimeError:
            # No event loop, create one
            return asyncio.run(self.authenticate(credentials))

    async def extract_summaries_and_tags(self, external_ids: List[str], auth_params: Optional[Dict[str, Any]] = None) -> str:
        """Extract summaries and tags from a list of documents.
        
        Args:
            external_ids: List of external IDs to process
            auth_params: Authentication parameters
            
        Returns:
            Task ID for the batch extraction task
        """
        from document_retriever_api.services.tasks.tasks import process_documents_batch
        
        try:
            # First, ensure all documents are downloaded using the fetch function
            logger.info(f"Ensuring {len(external_ids)} documents are downloaded before extraction")
            
            # Use the fetch method to download all documents at once
            documents = await self.fetch(external_ids, auth_params=auth_params)
            
            # Log successful downloads
            successful_downloads = [doc for doc in documents if doc.bytes_blob is not None]
            logger.info(f"Successfully downloaded {len(successful_downloads)} out of {len(external_ids)} documents")
            
            # Start batch extraction task
            task = process_documents_batch.delay([doc.external_id for doc in successful_downloads], self.name, "document_summary")
            
            logger.info(f"Started batch extraction task {task.id} for {len(external_ids)} documents")
            
            return task.id
            
        except Exception as e:
            logger.error(f"Failed to start batch extraction: {e}")
            raise

    async def extract_ocr(self, external_ids: List[str], auth_params: Optional[Dict[str, Any]] = None) -> str:
        """Extract OCR from a list of documents.
        
        Args:
            external_ids: List of external IDs to process
            auth_params: Authentication parameters
            
        Returns:
            Task ID for the batch OCR extraction task
        """
        # TODO: Implement OCR extraction task
        # For now, use the existing summaries and tags task as a placeholder
        from document_retriever_api.services.tasks.tasks import process_documents_batch
        
        try:
            # First, ensure all documents are downloaded using the fetch function
            logger.info(f"Ensuring {len(external_ids)} documents are downloaded before OCR extraction")
            
            # Use the fetch method to download all documents at once
            documents = await self.fetch(external_ids, auth_params=auth_params)
            
            # Log successful downloads
            successful_downloads = [doc for doc in documents if doc.bytes_blob is not None]
            logger.info(f"Successfully downloaded {len(successful_downloads)} out of {len(external_ids)} documents")
            
            # Start batch extraction task (using summaries task as placeholder for OCR)
            task = process_documents_batch.delay(external_ids, self.name, "text_extraction")
            
            logger.info(f"Started batch extraction task {task.id} for {len(external_ids)} documents")
            
            return task.id
            
        except Exception as e:
            logger.error(f"Failed to start batch extraction: {e}")
            raise

