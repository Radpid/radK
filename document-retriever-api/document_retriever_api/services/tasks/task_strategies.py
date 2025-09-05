from typing import Dict, Any
from document_retriever_api.schemas.document import DocumentUpdate
from document_retriever_api.services.document_processor.processing_tasks import create_task


class TaskStrategy:
    """Base class for document processing strategies."""
    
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
    
    def process_result(self, processing_result, source: str, batch_id: str, document_data: dict) -> DocumentUpdate:
        """Process the result and return the document updates.
        
        Args:
            processing_result: The result from the processing task
            source: The source of the document
            batch_id: The batch ID for tagging
            document_data: Current document data as dictionary
            
        Returns:
            DocumentUpdate: The updates to apply to the document
        """
        raise NotImplementedError


class SummaryTaskStrategy(TaskStrategy):
    """Strategy for processing document summaries."""
    
    def create_task(self):
        """Create the document summary processing task."""
        return create_task("document_summary", model="gemini-2.5-flash-lite")
    
    def should_process(self, document_data: dict) -> bool:
        """Check if summary processing is needed."""
        # Check if summary and tags are already present
        return document_data.get("summary") is None or document_data.get("tags") is None
    
    def process_result(self, processing_result, source: str, batch_id: str, document_data: dict) -> DocumentUpdate:
        """Process the summary result and return document updates."""
        if hasattr(processing_result, 'structured_data') and processing_result.structured_data:
            # Structured output
            structured_data = processing_result.structured_data
            summary = structured_data["summary"] if "summary" in structured_data else "No summary in result"
            tags = {
                "source": source,
                "document_type": structured_data["document_type"] if "document_type" in structured_data else "No document type in result",
                "confidence_score": structured_data["confidence_score"] if "confidence_score" in structured_data else "No confidence score in result",
                "tags": structured_data["tags"] if "tags" in structured_data else "No tags in result",
                "processed": True,
                "batch_id": batch_id
            }
        else:
            # Fallback to text-only output
            summary = processing_result if isinstance(processing_result, str) else "No summary in result"
            tags = {
                "source": source,
                "processed": True,
                "batch_id": batch_id,
                "processing_note": "Used text-only processing"
            }
        
        return DocumentUpdate(
            summary=summary,
            tags=tags,
            status="processed"
        )


class TextExtractionTaskStrategy(TaskStrategy):
    """Strategy for processing text extraction from documents."""
    
    def create_task(self):
        """Create the text extraction processing task."""
        return create_task("text_extraction", model="gemini-2.5-flash")
    
    def should_process(self, document_data: dict) -> bool:
        """Check if text extraction is needed."""
        # Check if content is already present
        return document_data.get("content") is None
    
    def process_result(self, processing_result, source: str, batch_id: str, document_data: dict) -> DocumentUpdate:
        """Process the text extraction result and return document updates."""
        # Extract OCR text from processing_result
        ocr_text = processing_result
        
        # Update document with OCR content
        return DocumentUpdate(
            content=ocr_text,
            status="processed",
        )


# Registry of processing strategies
TASK_STRATEGIES = {
    "document_summary": SummaryTaskStrategy(),
    "text_extraction": TextExtractionTaskStrategy(),
}
