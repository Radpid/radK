from abc import ABC, abstractmethod
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


@dataclass
class ExamInfo:
    """Information about an exam."""
    patient_name: Optional[str] = None
    patient_id: Optional[str] = None
    examination: Optional[str] = None
    modality: Optional[str] = None
    question: Optional[str] = None
    information: Optional[str] = None
    study_instance_uid: Optional[str] = None
    accession_number: Optional[str] = None
    exam_date: Optional[datetime] = None
    status: Optional[str] = None
    additional_metadata: Optional[Dict[str, Any]] = None


class BaseExamRetriever(ABC):
    """Base class for exam information retrievers."""
    
    name: str
    
    @abstractmethod
    async def get_exam_info(
        self, 
        exam_id: str, 
        patient_id: Optional[str] = None,
        auth_params: Optional[Dict[str, Any]] = None
    ) -> ExamInfo:
        """Retrieve exam information by exam ID and optional patient ID.
        
        Args:
            exam_id: The exam identifier (e.g., accession number, study ID)
            patient_id: Optional patient identifier for additional validation
            auth_params: Optional authentication parameters
            
        Returns:
            ExamInfo object containing exam details
        """
        ...
    
    @abstractmethod
    async def list_exams(
        self, 
        patient_id: str,
        query_params: Optional[Dict[str, Any]] = None,
        auth_params: Optional[Dict[str, Any]] = None
    ) -> List[ExamInfo]:
        """List exams for a specific patient.
        
        Args:
            patient_id: The patient identifier
            query_params: Optional query parameters (date range, modality, etc.)
            auth_params: Optional authentication parameters
            
        Returns:
            List of ExamInfo objects
        """
        ...
    
    @abstractmethod
    async def authenticate(self, credentials: Optional[Dict[str, Any]] = None) -> bool:
        """Authenticate with the exam source.
        
        Args:
            credentials: Optional credentials for authentication
            
        Returns:
            True if authentication successful, False otherwise
        """
        ...
    
    def get_exam_info_sync(
        self, 
        exam_id: str, 
        patient_id: Optional[str] = None,
        auth_params: Optional[Dict[str, Any]] = None
    ) -> ExamInfo:
        """Synchronous version of get_exam_info method."""
        import asyncio
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                return asyncio.run(self.get_exam_info(exam_id, patient_id, auth_params))
            else:
                return loop.run_until_complete(self.get_exam_info(exam_id, patient_id, auth_params))
        except RuntimeError:
            return asyncio.run(self.get_exam_info(exam_id, patient_id, auth_params))
    
    def list_exams_sync(
        self, 
        patient_id: str,
        query_params: Optional[Dict[str, Any]] = None,
        auth_params: Optional[Dict[str, Any]] = None
    ) -> List[ExamInfo]:
        """Synchronous version of list_exams method."""
        import asyncio
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                return asyncio.run(self.list_exams(patient_id, query_params, auth_params))
            else:
                return loop.run_until_complete(self.list_exams(patient_id, query_params, auth_params))
        except RuntimeError:
            return asyncio.run(self.list_exams(patient_id, query_params, auth_params))
    
    def authenticate_sync(self, credentials: Optional[Dict[str, Any]] = None) -> bool:
        """Synchronous version of authenticate method."""
        import asyncio
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                return asyncio.run(self.authenticate(credentials))
            else:
                return loop.run_until_complete(self.authenticate(credentials))
        except RuntimeError:
            return asyncio.run(self.authenticate(credentials))
