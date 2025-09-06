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
from concurrent.futures import ThreadPoolExecutor, as_completed

router = APIRouter()
logger = get_logger(__name__)


@router.post("/{source}/{patient_id}/chunks")
async def hybrid_search_chunks(
    source: str,
    patient_id: str,
    query: str,
    external_ids: List[str] = Body(default=[], description="List of external IDs to restrict search to. If empty, all documents for the patient will be searched."),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    retriever_auth_params: Optional[dict] = Depends(get_retriever_auth_params)
):
    """Perform hybrid vector + fuzzy search using query decomposition for optimal document retrieval."""
    try:
        # Step 1: Decompose the complex query

        summaries = []
        async with session as db:
            result = await db.execute(select(Document).where(Document.patient_id == patient_id))
            documents = result.scalars().all()
            for document in documents:
                summaries.append(f"""
Titel: {document.title_long}
Zusammenfassung:
{document.summary}
---
""")
        patient_context = ""
        patient_context = "\n\n".join(summaries)

        prompt_loader = PromptLoader(settings.prompt_dir)
        prompt = prompt_loader.format_prompt("query_decomposer", query=query, patient_context=patient_context)
        schema = prompt_loader.get_output_schema("query_decomposer")
        
        query_decomposer_response = LLMFactory().generate_content(
            client=LLMFactory().create_default_client(),
            model='gemini-2.0-flash-lite',
            contents=prompt,
            schema=schema
        )
        
        if not query_decomposer_response:
            raise HTTPException(500, "Failed to decompose query")
        
        # Parse the decomposed query
        logger.info(f"Query decomposed into {len(query_decomposer_response.get('sub_queries', []))} sub-queries")
        
        # Step 2: Initialize vector store with optimized config
        from document_retriever_api.vectorstore.qdrant_client import QdrantVectorstore

        vectorstore = QdrantVectorstore()
        
        
        # Step 3: Perform parallel searches for each sub-query
        def search_sub_query(sub_query):
            """Search for a single sub-query."""
            sub_query_text = sub_query['query']
            priority = sub_query['priority']
            
            sub_results = vectorstore.retrieve(
                collection_name=settings.qdrant_default_collection,
                source=source,
                patient_id=patient_id,
                query=sub_query_text,
                limit=20,
                score_threshold=0.3,
                filter_condition=None,
                metadata_filter=None,
                use_dense=True,
                use_bm25=True,
                alpha=0.5
            )
            
            # Add priority to each result for later ranking
            for result in sub_results:
                result['sub_query_priority'] = priority
                result['sub_query_text'] = sub_query_text
            
            return sub_results
        
        # Execute sub-queries concurrently
        results = []
        sub_queries = query_decomposer_response.get('sub_queries', [])
        
        if sub_queries:
            with ThreadPoolExecutor(max_workers=min(len(sub_queries), 5)) as executor:
                # Submit all sub-query searches
                future_to_sub_query = {
                    executor.submit(search_sub_query, sub_query): sub_query 
                    for sub_query in sub_queries
                }
                
                # Collect results as they complete
                for future in as_completed(future_to_sub_query):
                    try:
                        sub_results = future.result()
                        results.extend(sub_results)
                    except Exception as e:
                        sub_query = future_to_sub_query[future]
                        logger.error(f"Error searching sub-query '{sub_query['query']}': {e}")
                        # Continue with other sub-queries even if one fails
            

        
        # Step 5: Deduplicate and rank results
        # Group by chunk_id to avoid duplicates
        chunk_results = {}
        #logger.info(f"Results: {results}")
        for result in results:
            chunk_id = result['id']
            if chunk_id not in chunk_results:
                chunk_results[chunk_id] = result
            else:
                # If we have multiple results for the same chunk, keep the best score
                if result['score'] > chunk_results[chunk_id]['score']:
                    chunk_results[chunk_id] = result
        
        # Convert back to list and sort by score
        final_results = list(chunk_results.values())
        final_results.sort(key=lambda x: x['score'], reverse=True)
        
        # Step 6: Prepare response with metadata
        response_data = {
            "query": query,
            "decomposed_query": query_decomposer_response,
            "total_chunks_found": len(final_results),
            "results": final_results[:20],  # Limit to top 50 results
            "search_summary": {
                "sub_queries": query_decomposer_response.get('sub_queries', []),
                "sub_queries_executed": len(query_decomposer_response.get('sub_queries', [])),
                "total_searches_performed": len(query_decomposer_response.get('sub_queries', [])),
                "hybrid_search_enabled": True,
                "fuzzy_search_enabled": True
            }
        }
        
        logger.info(f"Hybrid search completed for patient {patient_id}, found {len(final_results)} unique chunks")
        
        return response_data
        
    except Exception as e:
        logger.error(f"Failed to perform hybrid search: {e}")
        raise HTTPException(500, f"Failed to perform hybrid search: {str(e)}")
    

