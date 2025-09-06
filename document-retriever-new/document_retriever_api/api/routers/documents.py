import os
import asyncio
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, Body
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from document_retriever_api.db.session import get_db, get_async_db_session
from document_retriever_api.db.models.document import Document
from document_retriever_api.db.models.user import User
from document_retriever_api.schemas.document import (
    Document as DocumentSchema, DocumentList
)
from document_retriever_api.schemas.hybrid_search import HybridSearchResponse
from document_retriever_api.api.deps import get_current_active_user, get_retriever_auth_params
from document_retriever_api.services.retrieval import REGISTRY
from document_retriever_api.llm.prompt_loader import PromptLoader
from document_retriever_api.core.logging import get_logger
from document_retriever_api.llm.llm_factory import LLMFactory
from document_retriever_api.llm.llm_processor import LLMProcessor
from document_retriever_api.core.config import settings
from document_retriever_api.api.routers.tasks import get_task_status
from document_retriever_api.api.routers.vectorstore import hybrid_search_chunks


router = APIRouter()
logger = get_logger(__name__)


@router.get("/{source}/{external_id}/metadata", response_model=DocumentSchema)
async def get_document(
    source: str,
    external_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Get document details from database."""
    result = await db.execute(
        select(Document).where(Document.external_id == external_id, Document.source == source)
    )
    document = result.scalar_one_or_none()
    
    if not document:
        raise HTTPException(404, f"Document {external_id} not found in source {source}")
    
    return DocumentSchema.from_orm(document)


@router.get("/{source}/{external_id}/file")
async def get_document_file(
    source: str,
    external_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Get document file from file_path for browser viewing."""
    result = await db.execute(
        select(Document).where(Document.external_id == external_id, Document.source == source)
    )
    document = result.scalar_one_or_none()
    
    if not document:
        raise HTTPException(404, f"Document {external_id} not found in source {source}")
    
    if not document.file_path:
        raise HTTPException(404, f"No file path available for document {external_id}")
    
    if not os.path.exists(document.file_path):
        raise HTTPException(404, f"File not found at path: {document.file_path}")
    
    # Return the file for browser viewing
    return FileResponse(
        path=document.file_path,
        filename=os.path.basename(document.file_path),
        media_type='application/octet-stream'
    )


@router.delete("/{source}/{external_id}")
async def delete_document(
    source: str,
    external_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Delete a document and its source file if it exists."""
    result = await db.execute(
        select(Document).where(Document.external_id == external_id, Document.source == source)
    )
    document = result.scalar_one_or_none()
    
    if not document:
        raise HTTPException(404, f"Document {external_id} not found in source {source}")
    
    # Delete the source file if it exists
    file_deleted = False
    if document.file_path and os.path.exists(document.file_path):
        try:
            os.remove(document.file_path)
            file_deleted = True
            logger.info(f"Source file {document.file_path} deleted for document {external_id}")
        except OSError as e:
            logger.warning(f"Failed to delete source file {document.file_path}: {e}")
    
    # Delete the document from database
    await db.delete(document)
    await db.commit()
    
    logger.info(f"Document {external_id} from source {source} deleted by user {current_user.username}")
    
    response = {"message": "Document deleted successfully"}
    if file_deleted:
        response["file_deleted"] = True
    else:
        response["file_deleted"] = False
        if document.file_path:
            response["file_note"] = "Source file was not found or could not be deleted"
    
    return response


@router.post("/retriever/{source}/{patient_id}/list")
async def list_retriever_documents(
    source: str,
    patient_id: str,
    query: Optional[dict] = Body(None, description="Search query parameters as JSON"),
    limit: int = Query(50, ge=1, le=100, description="Maximum number of documents to return"),
    current_user: User = Depends(get_current_active_user),
    retriever_auth_params: Optional[dict] = Depends(get_retriever_auth_params)
):
    """List documents directly from a retriever source using stored authentication."""
    if source not in REGISTRY:
        raise HTTPException(400, f"Unknown source '{source}'")
    
    try:
        # Get the retriever class and create an instance
        retriever_class = REGISTRY[source]
        retriever = retriever_class()
        
        # Prepare query parameters
        query_params = query or {}
        query_params["limit"] = limit
        query_params["patient_id"] = patient_id
        
        # Get authentication parameters for this specific source
        source_auth_params = None
        if retriever_auth_params and source in retriever_auth_params:
            source_auth_params = retriever_auth_params[source]
        # List documents from the retriever
        documents = []
        external_ids_results = []
        async for doc in retriever.list(query_params, auth_params=source_auth_params):
            documents.append({
                "external_id": doc.external_id,
                "title": doc.title,
                "title_long": doc.title_long,
                "date": doc.date,
                "status": doc.status,
                "metadata": doc.metadata,
                "has_content": doc.bytes_blob is not None
            })
            external_ids_results.append(doc.external_id)
        logger.info(f"Retrieved {len(documents)} documents from {source} for user {current_user.username}")
        return {
            "source": source,
            "external_ids_results": external_ids_results,
            "documents": documents,
            "total": len(documents)
        }
        
    except Exception as e:
        logger.error(f"Failed to list documents from {source}: {e}")
        raise HTTPException(500, f"Failed to retrieve documents from {source}: {str(e)}")

@router.post("/retriever/{source}/fetch")
async def fetch_retriever_document(
    source: str,
    external_ids: List[str] = Body(..., description="List of external IDs to fetch"),
    current_user: User = Depends(get_current_active_user),
    retriever_auth_params: Optional[dict] = Depends(get_retriever_auth_params)
):
    """Fetch multiple documents from a retriever source by external IDs."""
    if source not in REGISTRY:
        raise HTTPException(400, f"Unknown source '{source}'")
    
    try:
        # Get the retriever class and create an instance
        retriever_class = REGISTRY[source]
        retriever = retriever_class()
        
        # Get authentication parameters for this specific source
        source_auth_params = None
        if retriever_auth_params and source in retriever_auth_params:
            source_auth_params = retriever_auth_params[source]
        
        # Fetch the documents
        documents = await retriever.fetch(external_ids, auth_params=source_auth_params)
        
        # Process results
        results = []
        external_ids_results = []
        for doc in documents:
            if doc and doc.bytes_blob:
                results.append({
                    "external_id": doc.external_id,
                    "title": doc.title,
                    "title_long": doc.title_long,
                    "date": doc.date,
                    "status": doc.status,
                    "metadata": doc.metadata,
                    "file_size": len(doc.bytes_blob),
                    "content_available": True
                })
                external_ids_results.append(doc.external_id)
            else:
                # Document not found or has no content
                results.append({
                    "external_id": doc.external_id,
                    "title": doc.title,
                    "title_long": doc.title_long,
                    "date": doc.date,
                    "status": doc.status,
                    "metadata": doc.metadata if doc else {},
                    "file_size": 0,
                    "content_available": False,
                    "error": "Document not found or has no content"
                })
                external_ids_results.append(doc.external_id)
        logger.info(f"Retrieved {len(documents)} documents from {source} for user {current_user.username}")
        
        return {
            "source": source,
            "external_ids_results": external_ids_results,
            "documents": results,
            "total_requested": len(external_ids),
            "total_retrieved": len(documents),
            "successful": len([r for r in results if r["content_available"]])
        }
        
    except Exception as e:
        logger.error(f"Failed to fetch documents from {source}: {e}")
        raise HTTPException(500, f"Failed to fetch documents from {source}: {str(e)}")



@router.post("/retriever/{source}/summarize")
async def extract_document_summaries(
    source: str,
    external_ids: List[str] = Body(..., description="List of external IDs to extract summaries from"),
    current_user: User = Depends(get_current_active_user),
    retriever_auth_params: Optional[dict] = Depends(get_retriever_auth_params)
):
    """Extract summaries and tags from a list of documents."""
    try:
        # Get authentication parameters for Synedra
        retriever_class = REGISTRY[source]
        retriever = retriever_class()
        
        # Get authentication parameters for this specific source
        source_auth_params = None
        if retriever_auth_params and source in retriever_auth_params:
            source_auth_params = retriever_auth_params[source]
        
        # Extract summaries and tags
        task_id = await retriever.extract_summaries_and_tags(external_ids, source_auth_params)
        
        logger.info(f"Started batch extraction task {task_id} for {len(external_ids)} documents for user {current_user.username}")
        
        return {
            "message": f"Started batch extraction for {len(external_ids)} documents",
            "task_id": task_id,
            "total_documents": len(external_ids)
        }
        
    except Exception as e:
        logger.error(f"Failed to start extraction: {e}")
        raise HTTPException(500, f"Failed to start extraction: {str(e)}")
    

@router.post("/retriever/{source}/extract")
async def extract_document_ocr(
    source: str,
    external_ids: List[str] = Body(..., description="List of external IDs to extract summaries from"),
    current_user: User = Depends(get_current_active_user),
    retriever_auth_params: Optional[dict] = Depends(get_retriever_auth_params)
):
    """Extract OCR from a list of documents."""
    try:
        # Get authentication parameters for Synedra
        retriever_class = REGISTRY[source]
        retriever = retriever_class()
        
        # Get authentication parameters for this specific source
        source_auth_params = None
        if retriever_auth_params and source in retriever_auth_params:
            source_auth_params = retriever_auth_params[source]
        
        # Extract OCR
        task_id = await retriever.extract_ocr(external_ids, source_auth_params)
        
        logger.info(f"Started batch extraction task {task_id} for {len(external_ids)} documents for user {current_user.username}")
        
        return {
            "message": f"Started batch OCR extraction for {len(external_ids)} documents",
            "task_id": task_id,
            "total_documents": len(external_ids)
        }
        
    except Exception as e:
        logger.error(f"Failed to start OCR extraction: {e}")
        raise HTTPException(500, f"Failed to start OCR extraction: {str(e)}")
    



@router.post("/retriever/{source}/{patient_id}/relevant")
async def get_relevant_documents(
    source: str,
    patient_id: str,
    query: str,
    external_ids: List[str] = Body(default=[], description="List of external IDs to extract relevant documents from for patient. If empty, all documents for the patient will be used."),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    retriever_auth_params: Optional[dict] = Depends(get_retriever_auth_params)
):
    """Get relevant documents for a patient."""
    try:
        summary_documents = []
        tasks = []

        async with session as db:
            # Build the query based on the parameters
            query_conditions = [Document.patient_id == patient_id]
            
            # Handle source filtering
            if source != "all":
                query_conditions.append(Document.source == source)
            
            # Handle external_ids filtering
            if external_ids:
                query_conditions.append(Document.external_id.in_(external_ids))
            
            # Execute the query
            result = await db.execute(
                select(Document).where(*query_conditions)
            )
            documents = result.scalars().all()

        
        

            
            for document in documents:
                summary_documents.append(f"""
Dokument-ID: {document.external_id}
Titel: {document.title}
Zusammenfassung:
{document.summary}
---
""")
                
            for document in documents:
                content = f"""
Titel: {document.title_long}
Inhalt:
{document.summary}
"""
                tasks.append(
                    {
                        "prompt_name": "reranker",
                        "prompt_args": {"query": query, "document_content": content, "document_id": document.external_id},
                        "model": "gemini-2.0-flash-lite"
                    }
                )

        llm_processor = LLMProcessor()
        response = llm_processor.process_batch(
            tasks=tasks,
            structured_output=True
        )
        
        summary_documents_string = "\n".join(summary_documents)
        # prompt_loader = PromptLoader(settings.prompt_dir)
        # prompt = prompt_loader.format_prompt("batch_reranker", query=query, document_list=summary_documents_string)
        # schema = prompt_loader.get_output_schema("batch_reranker")
        # llm_factory = LLMFactory()
        # response = llm_factory.generate_content(client=llm_factory.create_default_client(), model='gemini-2.0-flash-lite', contents=prompt, schema=schema)
        print(response)
        
        return {
            "message": f"Retrieved {len(documents)} relevant documents for patient {patient_id}",
            "documents": summary_documents_string,
            "response": response,
            "total_documents": len(documents)
        }
        
    except Exception as e:
        logger.error(f"Failed to retrieve relevant documents: {e}")
        raise HTTPException(500, f"Failed to retrieve relevant documents: {str(e)}")








