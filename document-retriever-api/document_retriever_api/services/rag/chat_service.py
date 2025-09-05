from typing import Dict, List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import and_

from document_retriever_api.core.logging import get_logger
from document_retriever_api.db.models.document import Document
from document_retriever_api.services.llm.gemini_service import GeminiService

logger = get_logger(__name__)

class ChatService:
    def __init__(self, db: Session):
        self.db = db
        self.gemini_service = GeminiService()

    async def chat_with_patient_documents(
        self, 
        source: str, 
        patient_id: str, 
        message: str, 
        user_id: int
    ) -> Dict[str, any]:
        """
        Chat with RAG system using patient documents.
        """
        try:
            # 1. Retrieve relevant documents for the patient
            relevant_docs = await self._retrieve_relevant_documents(
                source, patient_id, message
            )
            
            if not relevant_docs:
                return {
                    "answer": "Entschuldigung, ich konnte keine relevanten Dokumente für diesen Patienten finden. Bitte stellen Sie sicher, dass die Dokumente verarbeitet wurden.",
                    "sources": []
                }
            
            # 2. Prepare context from documents
            context = self._prepare_context(relevant_docs)
            
            # 3. Generate response using Gemini
            response = await self.gemini_service.chat_with_context(
                message=message,
                context=context,
                patient_id=patient_id
            )
            
            # 4. Extract sources
            sources = [doc.document_metadata.get("filename", doc.external_id) for doc in relevant_docs]
            
            return {
                "answer": response,
                "sources": sources
            }
            
        except Exception as e:
            logger.error(f"Error in chat_with_patient_documents: {str(e)}")
            return {
                "answer": "Entschuldigung, es gab einen Fehler beim Verarbeiten Ihrer Anfrage. Bitte versuchen Sie es erneut.",
                "sources": []
            }

    async def _retrieve_relevant_documents(
        self, 
        source: str, 
        patient_id: str, 
        message: str
    ) -> List[Document]:
        """
        Retrieve relevant documents for the patient based on the message.
        For now, we'll return all processed documents for the patient.
        In a full implementation, this would use vector similarity search.
        """
        try:
            # Get all processed documents for the patient
            documents = self.db.query(Document).filter(
                and_(
                    Document.source == source,
                    Document.document_metadata["patient_id"].astext == patient_id,
                    Document.status == "processed",
                    Document.content.isnot(None),
                    Document.content != "",
                    Document.content != "No content in result"
                )
            ).all()
            
            logger.info(f"Found {len(documents)} processed documents for patient {patient_id}")
            return documents
            
        except Exception as e:
            logger.error(f"Error retrieving documents: {str(e)}")
            return []

    def _prepare_context(self, documents: List[Document]) -> str:
        """
        Prepare context from documents for the LLM.
        """
        context_parts = []
        
        for doc in documents:
            filename = doc.document_metadata.get("filename", doc.external_id)
            content = doc.content or ""
            summary = doc.summary or ""
            
            # Truncate content if too long
            if len(content) > 2000:
                content = content[:2000] + "..."
            
            doc_context = f"""
Dokument: {filename}
Zusammenfassung: {summary}
Inhalt: {content}
---
"""
            context_parts.append(doc_context)
        
        return "\n".join(context_parts)
