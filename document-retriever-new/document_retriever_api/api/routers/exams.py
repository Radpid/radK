import os
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, Body

from document_retriever_api.core.logging import get_logger
from document_retriever_api.core.config import settings
from document_retriever_api.services.exam import REGISTRY
from document_retriever_api.services.exam.base import ExamInfo

router = APIRouter()
logger = get_logger(__name__)


@router.get("/{source}/{patient_id}/{exam_id}/metadata")
async def get_exam_metadata(
    source: str,
    patient_id: str,
    exam_id: str
):
    """Get exam metadata from the specified source."""
    if source not in REGISTRY:
        raise HTTPException(status_code=400, detail=f"Unsupported source: {source}")
    
    try:
        # Get the exam retriever class and instantiate it
        retriever_class = REGISTRY[source]
        retriever = retriever_class()
        
        # Get exam information
        exam_info = await retriever.get_exam_info(exam_id, patient_id)
        
        return {
            "source": source,
            "exam_info": exam_info
        }
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error retrieving exam metadata: {e}")
        raise HTTPException(status_code=500, detail=f"An error occurred: {str(e)}")


@router.get("/{source}/{patient_id}/exams")
async def list_patient_exams(
    source: str,
    patient_id: str,
    query_params: Optional[Dict[str, Any]] = None
):
    """List all exams for a patient from the specified source."""
    if source not in REGISTRY:
        raise HTTPException(status_code=400, detail=f"Unsupported source: {source}")
    
    try:
        # Get the exam retriever class and instantiate it
        retriever_class = REGISTRY[source]
        retriever = retriever_class()
        
        # List exams for the patient
        exams = await retriever.list_exams(patient_id, query_params)
        
        return {
            "source": source,
            "patient_id": patient_id,
            "exams": exams,
            "count": len(exams)
        }
        
    except Exception as e:
        logger.error(f"Error listing patient exams: {e}")
        raise HTTPException(status_code=500, detail=f"An error occurred: {str(e)}")


@router.get("/{source}/exam/{exam_id}")
async def get_exam_info(
    source: str,
    exam_id: str,
    patient_id: Optional[str] = Query(None, description="Optional patient ID for validation")
):
    """Get exam information by exam ID from the specified source."""
    if source not in REGISTRY:
        raise HTTPException(status_code=400, detail=f"Unsupported source: {source}")
    
    try:
        # Get the exam retriever class and instantiate it
        retriever_class = REGISTRY[source]
        retriever = retriever_class()
        
        # Get exam information
        exam_info = await retriever.get_exam_info(exam_id, patient_id)
        
        return {
            "source": source,
            "exam_info": exam_info
        }
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error retrieving exam info: {e}")
        raise HTTPException(status_code=500, detail=f"An error occurred: {str(e)}")


@router.get("/sources")
async def get_available_sources():
    """Get list of available exam sources."""
    return {
        "sources": list(REGISTRY.keys()),
        "count": len(REGISTRY)
    }
    