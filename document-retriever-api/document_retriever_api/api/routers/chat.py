from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from sqlalchemy.orm import Session

from document_retriever_api.api.deps import get_current_user_db
from document_retriever_api.db.session import get_db
from document_retriever_api.core.logging import get_logger
from document_retriever_api.db.models.user import User
from document_retriever_api.services.rag.chat_service import ChatService

router = APIRouter()
logger = get_logger(__name__)

class ChatRequest(BaseModel):
    message: str

class ChatResponse(BaseModel):
    response: str
    sources: Optional[List[str]] = None

@router.post("/{source}/{patient_id}", response_model=ChatResponse)
async def chat_with_patient_documents(
    source: str,
    patient_id: str,
    request: ChatRequest,
    current_user: User = Depends(get_current_user_db),
    db: Session = Depends(get_db)
):
    """
    Chat with RAG system using patient documents.
    """
    try:
        logger.info(f"Chat request from user {current_user.username} for patient {patient_id} in source {source}")
        
        # Initialize chat service
        chat_service = ChatService(db)
        
        # Get chat response using RAG
        response = await chat_service.chat_with_patient_documents(
            source=source,
            patient_id=patient_id,
            message=request.message,
            user_id=current_user.id
        )
        
        return ChatResponse(
            response=response["answer"],
            sources=response.get("sources", [])
        )
        
    except Exception as e:
        logger.error(f"Chat error: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Fehler beim Verarbeiten der Chat-Anfrage: {str(e)}"
        )
