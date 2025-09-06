"""
Document processing tasks with automatic chunk creation and embedding generation.

This module handles:
- Document processing using task strategies
- Automatic chunk creation from document content
- Batch embedding generation for chunks using Google Gemini
- Database storage of documents and chunks with proper relationships
"""
import hashlib
import os
import json
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from document_retriever_api.workers.worker import celery_app
from document_retriever_api.services.retrieval import REGISTRY
from tenacity import retry, stop_after_attempt, wait_exponential
from document_retriever_api.core.logging import get_logger
from typing import List, Dict, Any, Tuple
from document_retriever_api.services.document_processor.document_processor import DocumentProcessor
from document_retriever_api.schemas.document import DocumentUpdate
from document_retriever_api.services.tasks.task_strategies import TASK_STRATEGIES
from document_retriever_api.db.models.chunk import Chunk
from document_retriever_api.llm.embeddings.embedder import Embedder

logger = get_logger(__name__)

# Create storage directory
STORAGE_DIR = Path("/tmp/documents")
STORAGE_DIR.mkdir(exist_ok=True)




# Maximum number of concurrent document processing tasks
MAX_CONCURRENT_PROCESSES = 10


def check_task_cancellation(task_instance):
    """Check if the current task should be cancelled."""
    if task_instance.request.called_directly:
        return False
    
    # Check if task was revoked
    if hasattr(task_instance.request, 'revoked') and task_instance.request.revoked:
        return True
    
    # Check if task was terminated
    if hasattr(task_instance.request, 'terminated') and task_instance.request.terminated:
        return True
    
    return False





def process_single_document(external_id: str, source: str, batch_id: str, task_type: str = "document_summary") -> Dict[str, Any]:
    """Process a single document using the specified strategy.
    
    Args:
        external_id: The external ID of the document to process
        source: The source of the document
        batch_id: The batch ID for tagging
        task_type: The type of processing task to use
        
    Returns:
        Dictionary containing the processing result
    """
    from document_retriever_api.db.models.document import Document
    from sqlalchemy import select
    from document_retriever_api.db.session import get_sync_db_session
    from document_retriever_api.core.config import settings
    from document_retriever_api.vectorstore.qdrant_client import QdrantVectorstore
    
    try:
        
        vectorstore = QdrantVectorstore()

        with get_sync_db_session() as session:
            # Get the document
            result = session.execute(
                select(Document).where(
                    Document.external_id == external_id,
                    Document.source == source
                )
            )
            document = result.scalar_one_or_none()
            
            if not document:
                logger.warning(f"Document {external_id} not found")
                return {
                    "external_id": external_id,
                    "status": "failed",
                    "error": "Document not found"
                }
            
            if not document.file_path:
                logger.warning(f"Document {external_id} has no file path")
                return {
                    "external_id": external_id,
                    "status": "failed",
                    "error": "Document has no file path"
                }
            
            # Read the file
            try:
                with open(document.file_path, "rb") as f:
                    file_bytes = f.read()
            except Exception as e:
                logger.error(f"Failed to read file {document.file_path}: {e}")
                return {
                    "external_id": external_id,
                    "status": "failed",
                    "error": f"Failed to read file: {e}"
                }
            
            # Determine file extension
            file_path = Path(document.file_path)
            extension = file_path.suffix.lower()
            
            # Get the processing strategy
            if task_type not in TASK_STRATEGIES:
                logger.error(f"Unknown task type: {task_type}")
                return {
                    "external_id": external_id,
                    "status": "failed",
                    "error": f"Unknown task type: {task_type}"
                }
            
            strategy = TASK_STRATEGIES[task_type]

                            # Prepare document data for the strategy
            document_data = document.to_dict()
            
            # Check if processing is needed using the strategy
            if not strategy.should_process(document_data):
                logger.info(f"Document {external_id} already processed for task type {task_type}")
                return {
                    "external_id": external_id,
                    "status": "completed",
                    "message": f"Already processed for {task_type}",
                    "document": document.to_dict()
                }
            
            # Create processing task using the strategy
            try:
                processing_task = strategy.create_task()
            except Exception as e:
                logger.error(f"Failed to create processing task: {e}")
                return {
                    "external_id": external_id,
                    "status": "failed",
                    "error": f"Failed to create processing task: {e}"
                }
            
            # Process the document
            try:
                processing_result = DocumentProcessor.process(
                    file_bytes=file_bytes,
                    extension=extension,
                    processing_task=processing_task
                )
                

                # Process the result using the strategy
                success, updates, chunks = strategy.process_result(processing_result, source, batch_id, document_data)


                
                # Apply the updates to the document
                if success:
                    for field, value in updates.model_dump(exclude_unset=True).items():
                        setattr(document, field, value)
                    
                    # Store chunks in the database if any were created
                    # Initialize chunk_objects to empty list to ensure it's always defined
                    chunk_objects = []
                    chunk_texts = []
                    
                    try:
                        if chunks and len(chunks) > 0:
                            logger.info(f"Creating {len(chunks)} chunks for document {external_id}")
                            
                            # Create chunk objects and collect them for batch processing
                            for chunk_data in chunks:
                                # Set the document_id since the document might not be committed yet
                                chunk_data.document_id = document.id
                                chunk = Chunk(**chunk_data.model_dump())
                                chunk_objects.append(chunk)
                                chunk_texts.append(chunk_data.content)
                                session.add(chunk)
                            
                            logger.info(f"Successfully created {len(chunks)} chunks for document {external_id}")
                            
                            # Generate embeddings for all chunks in batch
                            if any(chunk_texts):  # Only generate embeddings if we have actual content
                                try:
                                    logger.info(f"Generating embeddings for {len(chunk_texts)} chunks")
                                    success = vectorstore.upsert_points(
                                        collection_name=settings.qdrant_default_collection,
                                        texts=chunk_texts,
                                        payloads=[chunk_data.to_dict() for chunk_data in chunk_objects]
                                    )
                                    # embedder = Embedder()
                                    # embeddings = embedder.embed_texts_sync(chunk_texts)
                                    
                                    # # Update chunks with their embeddingsco
                                    # for chunk_obj, embedding in zip(chunk_objects, embeddings):
                                    #     chunk_obj.embedding = embedding.tolist()
                                    if success:
                                        logger.info(f"Successfully generated embeddings for {len(chunks)} chunks")
                                    else:
                                        logger.error(f"Failed to generate embeddings for {len(chunks)} chunks")
                                        logger.warning("Chunks will be saved without embeddings - vector search will not be available")
                                        # Continue without embeddings - chunks will still be saved
                                    logger.info(f"Successfully generated embeddings for {len(chunks)} chunks")
                                except Exception as e:
                                    logger.error(f"Failed to generate embeddings for chunks: {e}")
                                    logger.warning("Chunks will be saved without embeddings - vector search will not be available")
                                    # Continue without embeddings - chunks will still be saved
                            else:
                                logger.info("No chunk content to embed - skipping embedding generation")
                        else:
                            logger.info(f"No chunks created for document {external_id}")
                    except Exception as e:
                        logger.error(f"Failed to commit changes: {e}")

                    # Commit the changes
                    session.commit()
                    
                    logger.info(f"Successfully processed document {external_id}")
                    
                    return {
                        "external_id": external_id,
                        "document": document.to_dict(),
                        "chunks": [chunk.to_dict() for chunk in chunk_objects],
                        "status": "completed"
                    }
                else:
                    return {
                        "external_id": external_id,
                        "status": "failed",
                        "error": updates.error_message
                    }
                
            except Exception as e:
                logger.error(f"Failed to process document {external_id}: {e}")
                session.rollback()
                return {
                    "external_id": external_id,
                    "status": "failed",
                    "error": str(e)
                }
                
    except Exception as e:
        logger.error(f"Failed to process document {external_id}: {e}")
        return {
            "external_id": external_id,
            "status": "failed",
            "error": str(e)
        }


@celery_app.task(name="document_retriever_api.services.tasks.tasks.process_documents_batch", bind=True)
@retry(wait=wait_exponential(min=1, max=60), stop=stop_after_attempt(3))
def process_documents_batch(self, external_ids: List[str], source: str, task_type: str):
    """Extract summaries and tags from multiple documents in parallel."""
    logger.info(f"Starting parallel batch extraction for {len(external_ids)} documents from {source} with task type {task_type}")
    
    total_documents = len(external_ids)
    results = []
    successful_count = 0
    failed_count = 0
    processed_count = 0
    
    # Use the first external_id as batch_id for tagging
    batch_id = external_ids[0] if external_ids else "unknown"
    
    # Initial progress update
    self.update_state(
        state="PROGRESS",
        meta={
            "status": "processing",
            "total_documents": total_documents,
            "processed_count": 0,
            "successful_count": 0,
            "failed_count": 0,
            "current_document": None,
            "results": [],
            "progress_percentage": 0
        }
    )
    
    try:
        # Process documents in parallel using ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=MAX_CONCURRENT_PROCESSES) as executor:
            # Submit all tasks
            future_to_external_id = {
                executor.submit(process_single_document, external_id, source, batch_id, task_type): external_id
                for external_id in external_ids
            }
            
            # Process completed tasks as they finish
            for future in as_completed(future_to_external_id):
                # Check for cancellation
                if check_task_cancellation(self):
                    logger.info(f"Task {self.request.id} was cancelled during parallel processing")
                    # Cancel remaining futures
                    for f in future_to_external_id:
                        f.cancel()
                    
                    self.update_state(
                        state="FAILURE",
                        meta={
                            "status": "cancelled",
                            "total_documents": total_documents,
                            "processed_count": processed_count,
                            "successful_count": successful_count,
                            "failed_count": failed_count,
                            "results": results,
                            "progress_percentage": int((processed_count / total_documents) * 100),
                            "error": "Task was cancelled by user"
                        }
                    )
                    raise Exception("Task was cancelled by user")
                
                # Get the result
                try:
                    result = future.result()
                    results.append(result)
                    
                    if result["status"] == "completed":
                        successful_count += 1
                    else:
                        failed_count += 1
                    
                    processed_count += 1
                    
                    # Update progress
                    self.update_state(
                        state="PROGRESS",
                        meta={
                            "status": "processing",
                            "total_documents": total_documents,
                            "processed_count": processed_count,
                            "successful_count": successful_count,
                            "failed_count": failed_count,
                            "current_document": future_to_external_id[future],
                            "results": results,
                            "progress_percentage": int((processed_count / total_documents) * 100)
                        }
                    )
                    
                except Exception as e:
                    external_id = future_to_external_id[future]
                    logger.error(f"Exception occurred while processing document {external_id}: {e}")
                    
                    error_result = {
                        "external_id": external_id,
                        "status": "failed",
                        "error": str(e)
                    }
                    results.append(error_result)
                    failed_count += 1
                    processed_count += 1
        
        logger.info(f"Parallel batch extraction completed. Successful: {successful_count}, Failed: {failed_count}")
        
        final_result = {
            "status": "completed",
            "total_documents": total_documents,
            "successful_count": successful_count,
            "failed_count": failed_count,
            "results": results,
            "progress_percentage": 100
        }
        
        return final_result
        
    except Exception as e:
        logger.error(f"Parallel batch extraction failed with error: {e}", exc_info=True)
        
        # Update task state with failure information
        self.update_state(
            state="FAILURE",
            meta={
                "exc_type": type(e).__name__,
                "exc_message": str(e),
                "error": f"Parallel batch extraction failed: {str(e)}",
                "total_documents": total_documents,
                "processed_count": processed_count,
                "successful_count": successful_count,
                "failed_count": failed_count,
                "results": results
            }
        )
        
        # Re-raise the exception
        raise
