import os
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query, Body
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from document_retriever_api.db.session import get_db
from document_retriever_api.db.models.document import Document
from document_retriever_api.db.models.user import User
from document_retriever_api.schemas.document import (
    Document as DocumentSchema, DocumentList
)
from document_retriever_api.api.deps import get_current_active_user, get_retriever_auth_params
from document_retriever_api.services.retrieval import REGISTRY

from document_retriever_api.core.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)






# @router.get("/", response_model=DocumentList)
# async def list_documents(
#     skip: int = Query(0, ge=0),
#     limit: int = Query(100, ge=1, le=1000),
#     source: Optional[str] = None,
#     status: Optional[str] = None,
#     current_user: User = Depends(get_current_active_user),
#     db: AsyncSession = Depends(get_db)
# ):
#     """List documents from database."""
#     query = select(Document)
    
#     if source:
#         query = query.where(Document.source == source)
#     if status:
#         query = query.where(Document.status == status)
    
#     # Get total count
#     count_query = select(func.count()).select_from(query.subquery())
#     total_result = await db.execute(count_query)
#     total = total_result.scalar()
    
#     # Get paginated results
#     query = query.offset(skip).limit(limit).order_by(Document.created_at.desc())
#     result = await db.execute(query)
#     documents = result.scalars().all()
    
#     pages = (total + limit - 1) // limit if total > 0 else 0
    
#     return DocumentList(
#         documents=[DocumentSchema.from_orm(doc) for doc in documents],
#         total=total,
#         page=skip // limit + 1,
#         size=limit,
#         pages=pages
#     )

# @router.get("/sources/list")
# async def list_sources():
#     """List available document sources."""
#     sources = []
#     for name, retriever_class in REGISTRY.items():
#         sources.append({
#             "name": name,
#             "description": retriever_class.__doc__ or f"Document retriever for {name}"
#         })
    
#     return {"sources": sources}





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
    offset: int = Query(0, ge=0, description="Offset for pagination"),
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
        query_params["offset"] = offset
        query_params["patient_id"] = patient_id
        
        # Get authentication parameters for this specific source
        source_auth_params = None
        if retriever_auth_params and source in retriever_auth_params:
            source_auth_params = retriever_auth_params[source]
        # List documents from the retriever
        documents = []
        total_count = 0
        idx = 0
        async for doc in retriever.list(query_params, auth_params=source_auth_params):
            # If retriever doesn't implement paging, emulate with offset/limit here
            if idx >= offset and len(documents) < limit:
                documents.append({
                    "external_id": doc.external_id,
                    "metadata": doc.metadata,
                    "has_content": doc.bytes_blob is not None
                })
            idx += 1
            total_count += 1
        
        logger.info(f"Retrieved {len(documents)} documents from {source} for user {current_user.username}")
        return {
            "source": source,
            "documents": documents,
            "total": total_count,
            "count": len(documents),
            "offset": offset,
            "limit": limit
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
        for doc in documents:
            if doc and doc.bytes_blob:
                results.append({
                    "external_id": doc.external_id,
                    "metadata": doc.metadata,
                    "file_size": len(doc.bytes_blob),
                    "content_available": True
                })
            else:
                # Document not found or has no content
                results.append({
                    "external_id": doc.external_id,
                    "metadata": doc.metadata if doc else {},
                    "file_size": 0,
                    "content_available": False,
                    "error": "Document not found or has no content"
                })
        
        logger.info(f"Retrieved {len(documents)} documents from {source} for user {current_user.username}")
        
        return {
            "source": source,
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





