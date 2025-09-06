import json
import hashlib
import aiohttp
import xmltodict
from pathlib import Path
from datetime import date, datetime, timedelta
from typing import Optional, Dict, Any, List, Iterable, AsyncGenerator, Callable
from pydantic import BaseModel, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..base import BaseDocumentRetriever, RetrievedDocument, AuthenticationResult
from document_retriever_api.core.config import settings
from document_retriever_api.core.logging import get_logger
from document_retriever_api.db.models.document import Document
from document_retriever_api.db.session import SessionLocal
from .synedra_utils import (
    create_date_range_string, create_file_path, create_session_cookie,
    get_file_id_by_document_id, download_document_file
)

logger = get_logger(__name__)


class DocumentQueryBody(BaseModel):
    """Query parameters for Synedra document search."""
    document_class_code_value: Optional[str] = ""#"Arztbriefe/Berichte - allg."
    document_class_fk: Optional[List[str]] = ["114", "115", "116", "123", "124", "125", "129", "130", "131", "132", "133", "134", "135", "136", "137", "161", "167", "170", "171", "172", "180", "181", "182", "187", "209", "211"]
    document_type_fk: Optional[str] = "GENERIC_CONTAINER"
    document_class_coding_scheme: Optional[str] = "MEDUNA"
    document_created_when_start: Optional[date] = date.today() - timedelta(days=5 * 365)
    document_created_when_stop: Optional[date] = date.today()
    document_created_when: Optional[str] = None

    @model_validator(mode="after")
    def normalize_date_range(self):
        start = self.document_created_when_start
        stop = self.document_created_when_stop

        # If start is set but stop is not, default to today
        if start and not stop:
            stop = date.today()
            self.document_created_when_stop = stop

        # Validate order
        if start and stop and start > stop:
            raise ValueError("document_created_when_start must be before or equal to document_created_when_stop")

        # Set document_created_when (the formatted string)
        if start:
            self.document_created_when = f"{start.strftime('%Y-%m-%d')};{stop.strftime('%Y-%m-%d')}"
        else:
            self.document_created_when = create_date_range_string(delta_years=5)

        return self


class SynedraRetriever(BaseDocumentRetriever):
    name = "synedra"

    def __init__(self):
        self.base_url = settings.synedra_base_url
        self.api_key = getattr(settings, 'synedra_api_key', None)
        self.document_folder = settings.document_folder

    async def authenticate(self, credentials: Optional[Dict[str, Any]] = None) -> AuthenticationResult:
        """Authenticate with Synedra API using session cookies or API key."""
        try:
            # If credentials are provided, use session-based authentication
            if credentials and 'username' in credentials and 'password' in credentials:
                return await self._authenticate_with_session(credentials)
            else:
                # Fall back to API key authentication
                return await self._authenticate_with_api_key()
        except Exception as e:
            logger.error(f"Synedra authentication failed: {e}")
            return AuthenticationResult(
                success=False,
                error_message=str(e)
            )

    async def _authenticate_with_session(self, credentials: Dict[str, Any]) -> AuthenticationResult:
        """Authenticate using session cookies."""
        try:
            session_cookies = await create_session_cookie(
                credentials["username"],
                credentials["password"],
                credentials.get("user_function", "RAD RDia - Standard Lesen")
            )
            
            if session_cookies:
                session_params = {
                    **session_cookies,
                    "auth_type": "session",
                    "user_function": credentials.get("user_function", "RAD RDia - Standard Lesen")
                }
                
                logger.info(f"Synedra session authentication successful for user {credentials['username']}")
                return AuthenticationResult(
                    success=True,
                    parameters=session_params
                )
            else:
                return AuthenticationResult(
                    success=False,
                    error_message="No session cookie received from server"
                )
                
        except Exception as e:
            logger.error(f"Synedra session authentication failed: {e}")
            return AuthenticationResult(
                success=False,
                error_message=str(e)
            )

    async def _authenticate_with_api_key(self) -> AuthenticationResult:
        """Authenticate using API key."""
        try:
            if not self.api_key:
                return AuthenticationResult(
                    success=False,
                    error_message="No API key configured"
                )
            
            # Test API key by making a simple request
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}/session/current", ssl=False) as response:
                    if response.status == 200:
                        logger.info("Synedra API key authentication successful")
                        return AuthenticationResult(
                            success=True,
                            parameters={"auth_type": "api_key"}
                        )
                    else:
                        return AuthenticationResult(
                            success=False,
                            error_message=f"API key verification failed with status {response.status}"
                        )
        except Exception as e:
            logger.error(f"Synedra API key authentication failed: {e}")
            return AuthenticationResult(
                success=False,
                error_message=str(e)
            )

    def _get_auth_headers(self, auth_params: Optional[Dict[str, Any]] = None) -> Dict[str, str]:
        """Get appropriate headers based on authentication parameters."""
        headers = {}
        
        if auth_params and auth_params.get("auth_type") == "session":
            # Use session cookie authentication
            session_cookie = auth_params.get("aim-session-cookie")
            if session_cookie:
                headers["Cookie"] = f"aim-session-cookie={session_cookie}"
        elif self.api_key:
            # Fall back to API key authentication
            headers["Authorization"] = f"Bearer {self.api_key}"
            
        return headers

    def _get_document_title(self, doc_metadata: Dict[str, Any]) -> str:
        """Get document title from metadata."""
        producer_info = doc_metadata.get("producer_information", "Kein Titel in Metadata")
        parts = producer_info.split(" - ")
        return parts[1] if len(parts) > 1 else producer_info
    
    def _get_document_title_long(self, doc_metadata: Dict[str, Any]) -> str:
        """Get document title long from metadata."""
        return f"Dokument: {doc_metadata.get('description', '')} - Erzeuger: {doc_metadata.get('producer_information', '')} - Anforderer: {doc_metadata.get('orderer_information', '')} - Erstellt am: {doc_metadata.get('inserted_when', '')}"
    
    def _get_document_date(self, doc_metadata: Dict[str, Any]) -> Optional[datetime]:
        """Get document date from metadata."""
        date_str = doc_metadata.get("inserted_when", "")
        if not date_str:
            return None
        
        try:
            # Parse the date string - it's in format "2025-08-27 22:31:35"
            return datetime.strptime(date_str, "%Y-%m-%d %H:%M:%S")
        except (ValueError, TypeError):
            # If parsing fails, return None
            return None

    async def list(self, query: dict, auth_params: Optional[Dict[str, Any]] = None) -> AsyncGenerator[RetrievedDocument, None]:
        """List documents from Synedra based on query parameters."""
        try:
            # Parse query parameters
            piz = query.get("patient_id")
            if not piz:
                raise ValueError("PIZ (patient ID) is required for Synedra queries")

            # Parse document query body
            doc_query = DocumentQueryBody(**query.get("document_query", {}))

            document_class_fk = doc_query.document_class_fk
            doc_query.document_class_fk = ""
            
            # Get documents from Synedra
            documents = await self._fetch_documents_for_piz(piz, doc_query, auth_params)
            logger.info(f"Found {len(documents)} documents for PIZ {piz}")

            # Yield each document
            for doc in documents:
                document_class = doc.get("document_class_fk", "")
                if document_class_fk and document_class in document_class_fk:
                    yield RetrievedDocument(
                        external_id=doc.get("id"),
                        status="Not in database",
                        title=self._get_document_title(doc),
                        title_long=self._get_document_title_long(doc),
                        date=self._get_document_date(doc),
                        bytes_blob=None,  # Don't fetch content in list
                        metadata=doc,
                        retriever_metadata=doc
                    )
                
                
        except Exception as e:
            logger.error(f"Synedra list failed: {e}")
            raise


    async def _fetch_single(self, external_id: str, auth_params: Optional[Dict[str, Any]] = None) -> RetrievedDocument:
        """Fetch a single document from Synedra."""
        try:
            # Check if document already exists in database and file is downloaded
            async with SessionLocal() as session:
                result = await session.execute(
                    select(Document).where(
                        Document.external_id == external_id,
                        Document.source == "synedra"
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

            # Document not in database or file missing, proceed with download
            # Get document metadata first
            doc_metadata = await self._get_document_metadata(external_id, auth_params)
            if not doc_metadata:
                raise ValueError(f"Document {external_id} not found")

            # Get file ID for the document
            file_id = await get_file_id_by_document_id(external_id, auth_params)
            if not file_id:
                raise ValueError(f"No file found for document {external_id}")

            # Download the file
            patient_id = doc_metadata.get("patient_id", "unknown")
            file_path = create_file_path(file_id, patient_id)
            
            download_result = await download_document_file(file_id, file_path, auth_params)
            if not download_result["success"]:
                raise ValueError(f"Failed to download file: {download_result['error']}")

            # Read the file content
            with open(file_path, "rb") as f:
                file_content = f.read()

            # Save document to database
            async with SessionLocal() as session:
                # Check if document already exists (might have been created by another process)
                result = await session.execute(
                    select(Document).where(
                        Document.external_id == external_id,
                        Document.source == "synedra"
                    )
                )
                existing_doc = result.scalar_one_or_none()
                
                if existing_doc:
                    # Update existing document
                    existing_doc.update_status("synedra_ingestion", "completed")
                    existing_doc.title = self._get_document_title(doc_metadata)
                    existing_doc.title_long = self._get_document_title_long(doc_metadata)
                    existing_doc.date = self._get_document_date(doc_metadata)
                    existing_doc.document_metadata = doc_metadata
                    existing_doc.file_path = str(file_path)
                    existing_doc.file_size = len(file_content)
                    existing_doc.checksum = hashlib.sha256(file_content).hexdigest()
                    existing_doc.error_message = None
                    document = existing_doc
                else:
                    # Create new document
                    document = Document(
                        source="synedra",
                        external_id=external_id,
                        patient_id=patient_id,
                        title=self._get_document_title(doc_metadata),
                        title_long=self._get_document_title_long(doc_metadata),
                        date=self._get_document_date(doc_metadata),
                        status={"synedra_ingestion": "completed"},
                        document_metadata=doc_metadata,
                        file_path=str(file_path),
                        file_size=len(file_content),
                        checksum=hashlib.sha256(file_content).hexdigest()
                    )
                    session.add(document)
                
                await session.commit()
                await session.refresh(document)
                logger.info(f"Document {external_id} saved to database with file at {file_path}")

            return RetrievedDocument(
                external_id=external_id,
                status="Completed",
                title=self._get_document_title(doc_metadata),
                title_long=self._get_document_title_long(doc_metadata),
                date=self._get_document_date(doc_metadata),
                bytes_blob=file_content,
                metadata=doc_metadata,
                retriever_metadata=doc_metadata
            )
            
        except Exception as e:
            logger.error(f"Synedra fetch failed for {external_id}: {e}")
            raise

    async def fetch(
        self, 
        external_ids: List[str], 
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
        auth_params: Optional[Dict[str, Any]] = None
    ) -> List[RetrievedDocument]:
        """Fetch multiple documents from Synedra by external IDs with optional progress tracking."""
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

    


    async def _fetch_documents_for_piz(self, piz: str, doc_query: DocumentQueryBody, auth_params: Optional[Dict[str, Any]] = None) -> List[Dict]:
        """Fetch documents for a specific PIZ with given query parameters."""
        headers = self._get_auth_headers(auth_params)
        headers['Accept'] = 'application/xml'

        # Check if document_class_fk is an array and not empty
        if doc_query.document_class_fk and isinstance(doc_query.document_class_fk, list) and len(doc_query.document_class_fk) > 0:
            # Set document_class_code_value to empty string when document_class_fk array is provided
            doc_query.document_class_code_value = ""
            
            # Perform separate searches for each document_class_fk and combine results
            all_documents = []
            
            for doc_class_fk in doc_query.document_class_fk:
                query_params = {
                    "patient_id": piz,
                    "document_is_deleted": 0,
                    "document_class_fk": doc_class_fk,
                    "document_type_fk": doc_query.document_type_fk,
                    "document_class_code_value": doc_query.document_class_code_value,
                    "document_class_coding_scheme": doc_query.document_class_coding_scheme,
                    "document_created_when": doc_query.document_created_when,
                    "sortProperty": "document_created_when",
                    "sortOrder": "DESC"
                }
                
                documents = await self._fetch_documents_for_params(query_params, auth_params, headers)
                all_documents.extend(documents)
            
            # Remove duplicates based on document ID
            seen_ids = set()
            unique_documents = []
            for doc in all_documents:
                doc_id = doc.get('id') or doc.get('document_id')
                if doc_id and doc_id not in seen_ids:
                    seen_ids.add(doc_id)
                    unique_documents.append(doc)
            
            return unique_documents
        else:
            # Original logic for single search
            query_params = {
                "patient_id": piz,
                "document_is_deleted": 0,
                "document_class_fk": doc_query.document_class_fk,
                "document_type_fk": doc_query.document_type_fk,
                "document_class_code_value": doc_query.document_class_code_value,
                "document_class_coding_scheme": doc_query.document_class_coding_scheme,
                "document_created_when": doc_query.document_created_when,
                "sortProperty": "document_created_when",
                "sortOrder": "DESC"
            }
            
            return await self._fetch_documents_for_params(query_params, auth_params, headers)

    async def _fetch_documents_for_params(self, query_params: dict, auth_params: Optional[Dict[str, Any]], headers: dict) -> List[Dict]:
        """Helper function to fetch documents for given query parameters."""
        url = f"{self.base_url}/document.xml"

        try:
            async with aiohttp.ClientSession(cookies=auth_params) as session:
                async with session.get(url, headers=headers, params=query_params, ssl=False) as response:
                    if response.status != 200:
                        error_detail = await response.text()
                        if response.status == 401:
                            logger.error(f"Unauthorized access: {error_detail}")
                            raise ValueError("Unauthorized access to Synedra.")
                        logger.error(f"Failed to fetch documents (HTTP {response.status}): {error_detail}")
                        raise ValueError(f"Failed to fetch documents: {error_detail}")

                    content = await response.text()
                    try:
                        result = xmltodict.parse(content)
                    except Exception as parse_error:
                        logger.error(f"XML parsing error: {parse_error}")
                        raise ValueError(f"XML parsing failed: {parse_error}")

                    raw_documents = result["results"].get("result", [])
                    if not isinstance(raw_documents, list):
                        raw_documents = [raw_documents]

                    documents = []
                    for doc in raw_documents:
                        doc_id = doc['id']
                        
                        # Get file ID for the document
                        try:
                            file_id = await get_file_id_by_document_id(doc_id, auth_params)
                        except Exception as e:
                            logger.warning(f"Failed to get file ID for document {doc_id}: {e}")
                            file_id = None

                        # Create document metadata
                        doc_metadata = {
                            "file_id": file_id,
                            **{key: (None if value == 'null' else value) for key, value in doc.items()}
                        }
                        
                        documents.append(doc_metadata)

                    return documents

        except aiohttp.ClientError as client_error:
            logger.error(f"Network error occurred: {client_error}")
            raise ValueError(f"Network error: {client_error}")
        except Exception as e:
            logger.error(f"Unexpected error: {e}", exc_info=True)
            raise ValueError(f"Unexpected error: {e}")

    async def _get_document_metadata(self, external_id: str, auth_params: Optional[Dict[str, Any]] = None) -> Optional[Dict]:
        """Get metadata for a specific document."""
        headers = self._get_auth_headers(auth_params)
        headers['Accept'] = 'application/xml'

        url = f"{self.base_url}/document.xml"
        params = {
            "id": external_id,
            "document_is_deleted": 0
        }

        try:
            async with aiohttp.ClientSession(cookies=auth_params) as session:
                async with session.get(url, headers=headers, params=params, ssl=False) as response:
                    if response.status == 200:
                        content = await response.text()
                        result = xmltodict.parse(content)
                        raw_documents = result["results"].get("result", [])
                        
                        if raw_documents:
                            doc = raw_documents[0] if isinstance(raw_documents, list) else raw_documents
                            return {key: (None if value == 'null' else value) for key, value in doc.items()}
                    
                    return None
        except Exception as e:
            logger.error(f"Failed to get document metadata for {external_id}: {e}")
            return None

    async def prepare_document_file(self, document: Document, auth_params: Optional[Dict[str, Any]] = None) -> Optional[Path]:
        """Prepare a document file for processing by ensuring it exists on disk."""
        if not document:
            logger.warning("Document is None — skipping")
            return None

        # Extract file_id and piz from document metadata
        metadata = document.document_metadata or {}
        file_id = metadata.get("file_id")
        piz = metadata.get("patient_id")
        
        if not file_id or not piz:
            logger.warning(f"Document {document.external_id} missing file_id or patient_id in metadata")
            return None

        needs_download = False

        if not document.file_path:
            logger.info(f"Document {document.external_id} is missing file_path, preparing to download")
            file_path = create_file_path(file_id, piz)
            needs_download = True
        else:
            file_path = Path(document.file_path)
            if not file_path.exists():
                logger.warning(f"File path {file_path} does not exist. Redownloading")
                file_path = create_file_path(file_id, piz)
                needs_download = True

        if needs_download:
            download_result = await download_document_file(file_id, file_path, auth_params)

            if not download_result["success"]:
                logger.warning(f"⚠️ Download failed for document {document.external_id} (file_id: {file_id}) - {download_result['error']}")
                return None
            
            logger.info(f"Download successful for document {document.external_id} (file_id: {file_id})")

            if download_result["file_path"] is None or not Path(download_result["file_path"]).exists():
                logger.warning(f"⚠️ Download failed for document {document.external_id} (file_id: {file_id}) - file path is None or does not exist")
                return None
            
            # Update document with file path
            document.file_path = str(file_path)
        else:
            logger.info(f"Document {document.external_id} already downloaded and present")

        if not Path(file_path).exists():
            logger.warning(f"File path {file_path} still not found after download. Skipping.")
            return None

        return file_path

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        pass


