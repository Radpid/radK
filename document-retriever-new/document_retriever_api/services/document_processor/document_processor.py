import io
import time
import logging
from typing import Callable, Optional, Union, Dict, Any, List, TypeVar, Generic
import threading
import tempfile

from document_retriever_api.llm.llm_factory import get_genai_client, LLMFactory
from document_retriever_api.core.config import settings
from google.genai import types
from pydantic import BaseModel, Field
from .processing_tasks import ProcessingTask

# Type variable for structured data
T = TypeVar('T', bound=BaseModel)

logger = logging.getLogger(__name__)



class DocumentProcessingResult(BaseModel, Generic[T]):
    """Result of document processing with both text and structured data."""
    text_content: str = Field(description="Raw extracted text content")
    structured_data: Optional[Any] = Field(description="Structured summary and metadata", default=None)
    processing_time: float = Field(description="Time taken to process the document in seconds")
    model_used: str = Field(description="Model used for processing")
    success: bool = Field(description="Whether processing was successful")
    error_message: Optional[str] = Field(description="Error message if processing failed", default=None)


class DocumentProcessor:
    """
    A document loader that processes file bytes and extracts text
    based on the file extension.
    """

    @staticmethod
    def process(
        file_bytes: bytes,
        extension: str,
        processing_task: ProcessingTask,
        **kwargs,
    ) -> Union[str, DocumentProcessingResult[Any]]:
        """
        Generic function that selects the appropriate loader based on file extension.
        
        Args:
            file_bytes: File bytes to process
            extension: File extension (e.g., '.pdf', '.docx')
            processing_task: ProcessingTask object containing all processing configuration
            **kwargs: Additional arguments to pass to the processor
        """

        extension = extension.lower()

        # Use standard loader
        processor_function = DocumentProcessor._get_processor(extension)
        if processor_function is None:
            raise ValueError(f"Unsupported file format: {extension}")
        
        # Pass processing task to PDF processor
        if extension == ".pdf":
            return processor_function(file_bytes, processing_task=processing_task, **kwargs)
        
        # For non-PDF files, just return the text content
        return processor_function(file_bytes)

    @staticmethod
    def _get_processor(extension: str) -> Callable[[bytes], str]:
        """
        Returns the appropriate document extraction function based on file extension.

        Supported extensions:
        - .pdf  -> process_pdf
        - .txt  -> process_txt
        - .md   -> process_md
        """

        loaders = {
            ".pdf": DocumentProcessor.process_pdf,
            ".txt": DocumentProcessor.process_txt,
            ".md": DocumentProcessor.process_md,
        }

        return loaders.get(extension, None)


    @staticmethod
    def process_pdf(
        file_bytes: bytes,
        processing_task: ProcessingTask,
        **kwargs
    ) -> Union[str, DocumentProcessingResult[Any]]:
        """
        Extract text from PDF using Google GenAI with processing task configuration.
        
        Args:
            file_bytes: PDF file bytes
            processing_task: ProcessingTask object containing all processing configuration
            **kwargs: Additional parameters to pass to generate_content
            
        Returns:
            Extracted text in markdown format or DocumentProcessingResult if structured_output=True
        """
        # Get all parameters from processing task
        task_params = processing_task.get_processing_params()
        structured_output = task_params.get("structured_output", False)
        model = task_params.get("model", "gemini-2.5-flash")
        temperature = task_params.get("temperature", 0.0)
        max_output_tokens = task_params.get("max_output_tokens", 8192)
        
        # Get prompt from task
        final_prompt = processing_task.get_prompt_for_processing()
        
        # Get output schema for structured output
        output_schema = processing_task.get_output_schema() if structured_output else None
        
        # Get default configuration from settings
        default_config = LLMFactory.get_default_llm_config()
        
        # Use provided values or defaults from settings
        final_model = model or default_config["model"]
        final_temperature = temperature if temperature is not None else default_config["temperature"]
        final_top_p = default_config["top_p"]  # Use default since not in task
        final_top_k = default_config["top_k"]  # Use default since not in task
        final_max_output_tokens = max_output_tokens if max_output_tokens is not None else default_config["max_output_tokens"]
        
        try:
            start_time = time.time()
            
            # Get genai client using the factory
            client = get_genai_client()
            
            logger.info(f"Processing PDF with model: {final_model}, temperature: {final_temperature}")
            
            # Prepare content with PDF file
            contents = [
                types.Part.from_bytes(
                    data=file_bytes,
                    mime_type='application/pdf',
                ),
                final_prompt
            ]
            
            # Use the enhanced LLM factory method for structured output
            if structured_output and output_schema:
                # Generate structured output
                structured_data = LLMFactory.generate_content(
                    client=client,
                    model=final_model,
                    contents=contents,
                    schema=output_schema,
                    temperature=final_temperature,
                    top_p=final_top_p,
                    top_k=final_top_k,
                    max_output_tokens=final_max_output_tokens,
                    **kwargs
                )
                
                # End timing
                end_time = time.time()
                elapsed_time = end_time - start_time
                
                # Create result object
                result = DocumentProcessingResult[Any](
                    text_content=str(structured_data) if structured_data else "",
                    structured_data=structured_data,
                    processing_time=elapsed_time,
                    model_used=final_model,
                    success=True
                )
                
                logger.info(f"PDF processing completed successfully in {elapsed_time:.2f}s with structured output")
                return result
                
            else:
                # Generate text-only output
                logger.info(f"Generating content with max_output_tokens={final_max_output_tokens}")
                text_content = LLMFactory.generate_content(
                    client=client,
                    model=final_model,
                    contents=contents,
                    schema=None,  # No structured output
                    temperature=final_temperature,
                    top_p=final_top_p,
                    top_k=final_top_k,
                    max_output_tokens=final_max_output_tokens,
                    **kwargs
                )
                
                # End timing
                end_time = time.time()
                elapsed_time = end_time - start_time
                
                logger.info(f"PDF processing completed in {elapsed_time:.2f}s, result type: {type(text_content)}, length: {len(text_content) if text_content else 0}")
                
                # Check for empty or None response
                if not text_content:
                    logger.warning(f"LLM returned empty response. This might be due to:")
                    logger.warning(f"  - Token limit too low (current: {final_max_output_tokens})")
                    logger.warning(f"  - Content filtering")
                    logger.warning(f"  - Model errors")
                    return None
                
                return text_content
                
        except Exception as e:
            logger.error(f"Error processing PDF with GenAI: {e}")
            if structured_output and output_schema:
                return DocumentProcessingResult[Any](
                    text_content="",
                    structured_data=None,
                    processing_time=time.time() - start_time if 'start_time' in locals() else 0,
                    model_used=final_model if 'final_model' in locals() else "unknown",
                    success=False,
                    error_message=str(e)
                )
            else:
                return ""

    @staticmethod
    def process_txt(file_bytes: bytes) -> str:
        """Extract text from a TXT file (from bytes)."""
        try:
            return file_bytes.decode("utf-8", errors="ignore")
        except Exception as e:
            logger.error(f"Error reading TXT file: {e}")
            return ""

    @staticmethod
    def process_md(file_bytes: bytes) -> str:
        """Extract text from a Markdown (MD) file (from bytes)."""
        try:
            return file_bytes.decode("utf-8", errors="ignore")
        except Exception as e:
            logger.error(f"Error reading Markdown file: {e}")
            return ""




    @staticmethod
    def compress_text(text: str, extension: str) -> str:
        """Compress text from a file (from bytes)."""
        try:
            if extension == ".pdf":
                return text
            elif extension == ".docx":
                return text
            elif extension == ".txt":
                return text
                
        except Exception as e:
            logger.error(f"Error compressing text: {e}")
            return ""