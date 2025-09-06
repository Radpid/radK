from typing import Dict, Any, List, Tuple
import uuid
from document_retriever_api.schemas.document import DocumentUpdate
from document_retriever_api.schemas.chunk import ChunkCreate
from document_retriever_api.services.document_processor.processing_tasks import create_task
from document_retriever_api.core.consts import CHUNK_SEPARATOR
from document_retriever_api.services.deduplication.deduplication_service import DeduplicationService


class TaskStrategy:
    """Base class for document processing strategies."""
    
    @property
    def task_name(self) -> str:
        """Get the task name for this strategy."""
        raise NotImplementedError
    
    def create_task(self):
        """Create the specific processing task."""
        raise NotImplementedError
    
    def should_process(self, document_data: dict) -> bool:
        """Check if the document should be processed or if it's already complete.
        
        Args:
            document_data: Current document data as dictionary
            
        Returns:
            bool: True if the document should be processed, False if already complete
        """
        raise NotImplementedError
    
    def process_result(self, processing_result, source: str, batch_id: str, document_data: dict) -> Tuple[bool, DocumentUpdate, List[ChunkCreate]]:
        """Process the result and return the document updates and chunk data.
        
        Args:
            processing_result: The result from the processing task
            source: The source of the document
            batch_id: The batch ID for tagging
            document_data: Current document data as dictionary
            
        Returns:
            bool: True if the result was successful, False if not
            DocumentUpdate: The updates to apply to the document
            List[ChunkCreate]: List of chunks to create (empty for non-chunking strategies)
        """
        raise NotImplementedError
    
    def _get_status_update(self, current_status: dict, status_value: str) -> dict:
        """Get updated status dict with this task's status."""
        if current_status is None:
            current_status = {}
        updated_status = current_status.copy()
        updated_status[self.task_name] = status_value
        return updated_status


class SummaryTaskStrategy(TaskStrategy):
    """Strategy for processing document summaries."""
    
    @property
    def task_name(self) -> str:
        """Get the task name for this strategy."""
        return "document_summary"
    
    def create_task(self):
        """Create the document summary processing task."""
        return create_task("document_summary", model="gemini-2.5-flash-lite")
    
    def should_process(self, document_data: dict) -> bool:
        """Check if summary processing is needed."""
        # Check if summary and tags are already present
        current_status = document_data.get("status", {})
        return (document_data.get("summary") is None or 
                document_data.get("tags") is None or
                current_status.get(self.task_name) != "processed")
    
    def process_result(self, processing_result, source: str, batch_id: str, document_data: dict) -> Tuple[bool, DocumentUpdate, List[ChunkCreate]]:
        """Process the summary result and return document updates and chunk data."""
        if hasattr(processing_result, 'structured_data') and processing_result.structured_data:
            # Structured output
            structured_data = processing_result.structured_data
            summary = structured_data["content_overview"] if "content_overview" in structured_data else "No summary in result"

            tags ={ "tags": structured_data["tags"] if "tags" in structured_data else {}}
            document_metadata = {
                "document_type": structured_data["document_type"] if "document_type" in structured_data else "No document type in result",
                "keywords": structured_data["keywords"] if "keywords" in structured_data else "No keywords in result",
            }
            success = True
        else:
            # Fallback to text-only output
            summary = processing_result if isinstance(processing_result, str) else None
            tags = {
                "source": source,
                "processed": True,
                "batch_id": batch_id,
                "processing_note": "Used text-only processing"
            }
            success = summary is not None
        
        # Update status for this specific task
        current_status = document_data.get("status", {})
        updated_status = self._get_status_update(current_status, "processed" if success else "failed")
        
        return success, DocumentUpdate(
            summary=summary,
            tags=tags,
            document_metadata=document_metadata,
            status=updated_status,
            error_message=f"No summary in result" if not summary else None
        ), []  # No chunks for summary strategy


class TextExtractionTaskStrategy(TaskStrategy):
    """Strategy for processing text extraction from documents."""
    
    @property
    def task_name(self) -> str:
        """Get the task name for this strategy."""
        return "text_extraction"
    
    def __init__(self):
        self.chunk_separator = CHUNK_SEPARATOR
    
    def create_task(self):
        """Create the text extraction processing task."""
        return create_task("text_extraction", model="gemini-2.5-pro", max_output_tokens=32768, prompt_args={"chunk_separator": CHUNK_SEPARATOR})
    
    def should_process(self, document_data: dict) -> bool:
        """Check if text extraction is needed."""
        # Check if content is already present
        current_status = document_data.get("status", {})
        return (document_data.get("content") is None or
                current_status.get(self.task_name) != "processed")
    
    def process_result(self, processing_result, source: str, batch_id: str, document_data: dict) -> Tuple[bool, DocumentUpdate, List[ChunkCreate]]:
        """Process the text extraction result and return document updates and chunk data."""
        # Extract OCR text from processing_result
        ocr_text = processing_result
        
        # Split content into semantic chunks if chunk separators are present
        chunk_texts = self._split_into_chunks(ocr_text)

        ocr_text = ocr_text.replace(CHUNK_SEPARATOR, "")
        
        # Update status for this specific task
        current_status = document_data.get("status", {})
        if ocr_text:
            success = True
            updated_status = self._get_status_update(current_status, "processed")
        else:
            success = False
            updated_status = self._get_status_update(current_status, "failed")
        
        # Create chunk data for the new chunks table
        chunks = []
        if success and chunk_texts:
            for i, chunk_text in enumerate(chunk_texts):
                chunk = ChunkCreate(
                    source=source,
                    vector_id=str(uuid.uuid4()),
                    document_id=document_data.get("id"),  # Will be set when document is created
                    patient_id=document_data.get("patient_id"),
                    chunk_sequence_index=i,
                    content=chunk_text,
                    chunk_metadata={
                        "source": source,
                        "batch_id": batch_id,
                        "processing_note": "Created during text extraction"
                    }
                )
                chunks.append(chunk)
        
        return success, DocumentUpdate(
            content=ocr_text,
            status=updated_status,
            error_message=f"No OCR text found" if not ocr_text else None
        ), chunks
    
    def _split_into_chunks(self, text: str) -> List[str]:
        """Split text into semantic chunks using the chunk separator."""
        if not text or CHUNK_SEPARATOR not in text:
            # If no separators found, return the entire text as a single chunk
            return [text.strip()] if text and text.strip() else []
        
        # Split by chunk separator and clean up
        chunks = text.split(CHUNK_SEPARATOR)
        # Remove empty chunks and strip whitespace
        chunks = [chunk.strip() for chunk in chunks if chunk.strip()]
        
        return chunks


# Registry of processing strategies
TASK_STRATEGIES = {
    "document_summary": SummaryTaskStrategy(),
    "text_extraction": TextExtractionTaskStrategy(),
}
