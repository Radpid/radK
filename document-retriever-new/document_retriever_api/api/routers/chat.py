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


@router.post("/retriever/{source}/{patient_id}/answer")
async def get_answer_from_documents(
    source: str,
    patient_id: str,
    query: str,
    external_ids: List[str] = Body(default=[], description="List of external IDs to extract relevant documents from for patient. If empty, all documents for the patient will be used."),
    session: AsyncSession = Depends(get_async_db_session),
    current_user: User = Depends(get_current_active_user),
    retriever_auth_params: Optional[dict] = Depends(get_retriever_auth_params)
):
    """Get answer from documents for a patient."""
    try:
        logger.info(f"Getting answer from documents for patient {patient_id} with query {query}")
        logger.info(f"Starting to get relevant documents")
        document_scores = await get_relevant_documents(source, patient_id, query, external_ids, session, current_user, retriever_auth_params)
        logger.info(f"Got relevant documents")
        
        # Extract document IDs from the response
        # The get_relevant_documents function now returns structured reranker responses
        relevant_document_ids = []
        if "response" in document_scores and document_scores["response"]:
            # The response now contains structured reranker outputs for each document
            reranker_responses = document_scores["response"]
            for response in reranker_responses:
                if response and isinstance(response, dict) and response.get("should_read_full", False):
                    # Extract document_id from the reranker response
                    doc_id = response.get("document_id")
                    if doc_id:
                        relevant_document_ids.append(doc_id)
        else:
            # Fallback: if no structured response, use the provided external_ids
            relevant_document_ids = external_ids if external_ids else []
            
        logger.info(f"Retrieved {len(relevant_document_ids)} relevant documents for patient {patient_id}")

        if not relevant_document_ids:
            return {
                "message": f"No relevant documents found for patient {patient_id}",
                "documents": [],
                "answer": "Keine relevanten Dokumente gefunden, um die Frage zu beantworten.",
                "total_documents": 0
            }

        # Get full document content using OCR extraction
        # Call the retriever's extract_ocr method directly
        if source not in REGISTRY:
            raise HTTPException(400, f"Unknown source '{source}'")
        
        retriever_class = REGISTRY[source]
        retriever = retriever_class()
        
        # Get authentication parameters for this specific source
        source_auth_params = None
        if retriever_auth_params and source in retriever_auth_params:
            source_auth_params = retriever_auth_params[source]
        
        # Extract OCR using the retriever
        full_documents_task_id = await retriever.extract_ocr(relevant_document_ids, source_auth_params)
        logger.info(f"Started OCR extraction task {full_documents_task_id} for {len(relevant_document_ids)} documents for patient {patient_id}")

        # Wait for OCR task completion
        received_documents = []
        max_wait_time = 300  # 5 minutes timeout
        wait_time = 0
        while wait_time < max_wait_time:
            task_status = await get_task_status(full_documents_task_id)
            if task_status["status"] == "completed":
                if task_status["result"] and "results" in task_status["result"]:
                    received_documents = [result.get("document") for result in task_status["result"].get("results", [])]
                logger.info(f"Got {len(received_documents)} full documents")
                break
            elif task_status["status"] in ["failed", "cancelled"]:
                logger.error(f"OCR extraction task {full_documents_task_id} failed with status: {task_status["status"]}")
                raise HTTPException(500, f"OCR extraction failed: {task_status["status"]}")
            else:
                logger.info(f"OCR extraction task {full_documents_task_id} is not completed yet, status: {task_status["status"]}")
                await asyncio.sleep(2)
                wait_time += 2

        if not received_documents:
            logger.warning(f"No documents received from OCR task {full_documents_task_id}")
            return {
                "message": f"Failed to retrieve document content for patient {patient_id}",
                "documents": [],
                "answer": "Konnte den Inhalt der relevanten Dokumente nicht abrufen.",
                "total_documents": 0
            }

        # Prepare document content for the answer prompt
        document_content = []
        for document in received_documents:
            doc_content = f"""
Dokument-ID: {document.get('external_id', 'Unbekannt')}
Titel: {document.get('title_long', 'Kein Titel')}
Inhalt: {document.get('content', 'Kein Inhalt verfügbar')}
---
"""
            document_content.append(doc_content)

        documents_text = "\n".join(document_content)
        logger.info(f"Prepared {len(received_documents)} documents for answer generation")

        # Generate answer using the LLM with the answer prompt
        prompt_loader = PromptLoader(settings.prompt_dir)
        context = "Es geht um die Tumorboardvorbereitung einer Patientin."
        patient_context = "Frau Mustermann, geboren am 01.01.1963, hat eine komplexe medizinische Vorgeschichte, die von einer primären Krebserkrankung und deren Metastasierung sowie akuten Komplikationen geprägt ist."
        prompt = prompt_loader.format_prompt("answer_with_context", documents=documents_text, question=query, patient_context=patient_context, context=context)
        
        llm_factory = LLMFactory()
        answer_response = llm_factory.generate_content(
            client=llm_factory.create_default_client(), 
            model='gemini-2.5-flash', 
            contents=prompt
        )

        tokens = llm_factory.count_tokens(
            client=llm_factory.create_default_client(),
            model='gemini-2.5-flash',
            input_text=prompt,
            response_text=answer_response
        )
        
        logger.info(f"Generated answer for patient {patient_id}")

        return {
            "message": f"Successfully generated answer for patient {patient_id}",
            "documents": received_documents,
            "answer": answer_response,
            "total_documents": len(received_documents),
            "query": query,
            "patient_id": patient_id,
            "tokens": tokens
        }
        
    except Exception as e:
        logger.error(f"Failed to generate answer for patient {patient_id}: {e}")
        raise HTTPException(500, f"Failed to generate answer: {str(e)}")


@router.post("/retriever/{source}/{patient_id}/answer_with_vectorstore")
async def get_answer_from_documents_with_vectorstore(
    source: str,
    patient_id: str,
    query: str,
    external_ids: List[str] = Body(default=[], description="List of external IDs to extract relevant documents from for patient. If empty, all documents for the patient will be used."),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    retriever_auth_params: Optional[dict] = Depends(get_retriever_auth_params)
):
    """Get answer from documents for a patient."""
    try:
        logger.info(f"Getting answer from documents for patient {patient_id} with query {query}")
        logger.info(f"Starting to get relevant documents")
        vectorstore_response = await hybrid_search_chunks(source, patient_id, query, external_ids, session, current_user, retriever_auth_params)
        logger.info(f"Got relevant documents")
        
        # Extract document IDs from the response
        # The get_relevant_documents function now returns structured reranker responses
        relevant_chunks = []
        logger.info(len(vectorstore_response["results"]))
        if "results" in vectorstore_response and vectorstore_response["results"]:
            # The response now contains structured reranker outputs for each document
            vectorstore_chunks = vectorstore_response["results"]
            for chunk in vectorstore_chunks:
                if chunk["score"] > 0.15:
                    if 'payload' in chunk and 'document_id' in chunk['payload']:
                        relevant_chunks.append({"document_id": chunk['payload']['document_id'], "score": chunk["score"], "content": chunk["payload"]["content"]})
        else:
            # Fallback: if no structured response, use the provided external_ids
            relevant_chunks = []
            
        logger.info(f"Retrieved {len(relevant_chunks)} relevant documents for patient {patient_id}")
        logger.info(f"Queries performed: {vectorstore_response['search_summary']['sub_queries']}")

        if not relevant_chunks:
            return {
                "message": f"No relevant documents found for patient {patient_id}",
                "documents": [],
                "answer": "Keine relevanten Dokumente gefunden, um die Frage zu beantworten.",
                "total_documents": 0
            }


        from sqlalchemy import select
        from document_retriever_api.db.models.document import Document
        

        # Prepare document content for the answer prompt
        document_content = []
        for chunk in relevant_chunks:
            document_id = chunk.get('document_id')
            chunk_content = chunk.get('content', 'Kein Inhalt verfügbar')
            async with session as db:
                result = await db.execute(select(Document).where(Document.id == document_id))
                document = result.scalars().one_or_none()
            if document:
                doc_title = document.title_long
                doc_external_id = document.external_id
                doc_summary = document.summary
            else:
                doc_title = 'Unbekannt'
                doc_external_id = 'Unbekannt'
                doc_summary = 'Unbekannt'
                
            doc_content = f"""
Dokument-ID: {doc_external_id}
Titel: {doc_title}
Zusammenfassung:
{doc_summary}
Chunk-Inhalt:
{chunk_content}
---
    """
            document_content.append(doc_content)

        titles = []
        async with session as db:
            result = await db.execute(select(Document).where(Document.patient_id == patient_id))
            documents = result.scalars().all()
            for document in documents:
                titles.append(f"""
Dokument-ID: {document.id}
Titel: {document.title_long}
Metadaten: {document.document_metadata}
---
""")

        titles_text = "\n\n".join(titles)
        documents_text = "\n\n".join(document_content)
        logger.info(f"Prepared {len(document_content)} chunks for answer generation")

        prompt_loader = PromptLoader(settings.prompt_dir)
        prompt = prompt_loader.format_prompt("check_if_chunks_are_enough", chunks=documents_text, question=query, titles=titles_text)
        
        llm_factory = LLMFactory()
        chunks_response = llm_factory.generate_content(
            client=llm_factory.create_default_client(), 
            schema=prompt_loader.get_output_schema("check_if_chunks_are_enough"),
            model='gemini-2.5-flash-lite', 
            contents=prompt
        )
        logger.info(f"Chunks response: {chunks_response}")

        tokens = llm_factory.count_tokens(
            client=llm_factory.create_default_client(),
            model='gemini-2.5-flash-lite',
            input_text=prompt,
            response_text=chunks_response
        )

        logger.info(f"Tokens: {tokens}")

        if chunks_response.get("can_answer_question") == True:
            prompt = prompt_loader.format_prompt("answer_short", documents=documents_text, question=query)
            answer_response = llm_factory.generate_content(
                client=llm_factory.create_default_client(), 
                model='gemini-2.5-flash', 
                contents=prompt
            )

            tokens = llm_factory.count_tokens(
                client=llm_factory.create_default_client(),
                model='gemini-2.5-flash',
                input_text=prompt,
                response_text=answer_response
            )
            logger.info(f"Tokens: {tokens}")

            return {
                "message": f"Successfully prepared {len(document_content)} chunks for answer generation",
                #"documents": document_content,
                "total_documents": len(document_content),
                "query": query,
                "patient_id": patient_id,
                "answer": answer_response
            }
        else:
            documents_to_investigate = chunks_response.get("documents_to_investigate")
            return {
                "message": f"Successfully prepared {len(document_content)} chunks for answer generation",
                "documents": document_content,
                "total_documents": len(document_content),
                "query": query,
                "patient_id": patient_id,
                "documents_to_investigate": documents_to_investigate
            }

        return {
            "message": f"Successfully prepared {len(document_content)} chunks for answer generation",
            "documents": document_content,
            "total_documents": len(document_content),
            "query": query,
            "patient_id": patient_id
        }
        
    except Exception as e:
        logger.error(f"Failed to generate answer for patient {patient_id}: {e}")
        raise HTTPException(500, f"Failed to generate answer: {str(e)}")


@router.post("/{source}/{patient_id}/answer")
async def get_answer_from_chunks(
    source: str,
    patient_id: str,
    query: str,
    external_ids: List[str] = Body(default=[], description="List of external IDs to extract relevant documents from for patient. If empty, all documents for the patient will be used."),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    retriever_auth_params: Optional[dict] = Depends(get_retriever_auth_params)
):
    """Get answer from documents for a patient."""
    try:
        logger.info(f"Getting answer from documents for patient {patient_id} with query {query}")
        logger.info(f"Starting to get relevant chunks")
        
        # Get relevant chunks using the hybrid search
        chunks_response = await hybrid_search_chunks(source, patient_id, query, external_ids, session, current_user, retriever_auth_params)
        logger.info(f"Got relevant chunks")
        
        # Extract chunks from the response
        relevant_chunks = []
        if "results" in chunks_response and chunks_response["results"]:
            relevant_chunks = chunks_response["results"]

        logger.info(f"Retrieved {len(relevant_chunks)} relevant chunks for patient {patient_id}")

        if not relevant_chunks:
            return {
                "message": f"No relevant chunks found for patient {patient_id}",
                "documents": [],
                "answer": "Keine relevanten Dokumente gefunden, um die Frage zu beantworten.",
                "total_documents": 0
            }

        # Extract unique document IDs from chunks
        document_ids = set()
        for chunk in relevant_chunks:
            if 'payload' in chunk and 'document_id' in chunk['payload']:
                document_ids.add(chunk['payload']['document_id'])
        
        logger.info(f"Found {len(document_ids)} unique document IDs from chunks")

        # Query the Document database to get title_long for each document
        documents_data = {}
        if document_ids:
            from sqlalchemy import select
            from document_retriever_api.db.models.document import Document
            
            result = await session.execute(
                select(Document).where(Document.id.in_(document_ids))
            )
            documents = result.scalars().all()
            
            for doc in documents:
                documents_data[doc.id] = {
                    'external_id': doc.external_id,
                    'title_long': doc.title_long,
                    'title': doc.title,
                    'source': doc.source,
                    'patient_id': doc.patient_id
                }

        # Prepare document content for the answer prompt
        document_content = []
        for chunk in relevant_chunks:
            if 'payload' in chunk:
                chunk_payload = chunk['payload']
                document_id = chunk_payload.get('document_id')
                chunk_content = chunk_payload.get('content', 'Kein Inhalt verfügbar')
                
                # Get document metadata
                doc_metadata = documents_data.get(document_id, {})
                doc_title = doc_metadata.get('title_long', doc_metadata.get('title', 'Kein Titel'))
                doc_external_id = doc_metadata.get('external_id', 'Unbekannt')
                
                doc_content = f"""
Dokument-ID: {doc_external_id}
Titel: {doc_title}
Chunk-Inhalt: {chunk_content}
---
"""
                document_content.append(doc_content)

        documents_text = "\n".join(document_content)
        logger.info(f"Prepared {len(document_content)} chunks for answer generation")

        # Generate answer using the LLM with the answer prompt
        prompt_loader = PromptLoader(settings.prompt_dir)
        prompt = prompt_loader.format_prompt("answer_short", documents=documents_text, question=query)
        
        llm_factory = LLMFactory()
        answer_response = llm_factory.generate_content(
            client=llm_factory.create_default_client(), 
            model='gemini-2.0-flash-lite', 
            contents=prompt
        )
        
        logger.info(f"Generated answer for patient {patient_id}")

        return {
            "message": f"Successfully generated answer for patient {patient_id}",
            "chunks": relevant_chunks,
            "documents": list(documents_data.values()),
            "answer": answer_response,
            "total_chunks": len(relevant_chunks),
            "total_documents": len(documents_data),
            "query": query,
            "patient_id": patient_id
        }
        
    except Exception as e:
        logger.error(f"Failed to generate answer for patient {patient_id}: {e}")
        raise HTTPException(500, f"Failed to generate answer: {str(e)}")


# Helper function that was referenced in the first endpoint
async def get_relevant_documents(source, patient_id, query, external_ids, session, current_user, retriever_auth_params):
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
