from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta
import random

from document_retriever_api.services.exam.base import BaseExamRetriever, ExamInfo
import logging

logger = logging.getLogger(__name__)


class MockExamRetriever(BaseExamRetriever):
    """Mock exam retriever for testing purposes."""
    
    name = "mock"
    
    def __init__(self):
        self.mock_exams = {
            "ACC001": ExamInfo(
                patient_name="John Doe",
                patient_id="P001",
                examination="Chest X-Ray",
                modality="X-Ray",
                question="Chest pain evaluation",
                information="Patient complains of chest pain",
                study_instance_uid="1.2.3.4.5.6.7.8.9.1",
                accession_number="ACC001",
                exam_date=datetime.now() - timedelta(days=1),
                status="Completed",
                additional_metadata={"mock": True, "priority": "High"}
            ),
            "ACC002": ExamInfo(
                patient_name="Jane Smith",
                patient_id="P002",
                examination="MRI Brain",
                modality="MRI",
                question="Headache evaluation",
                information="Patient reports severe headaches",
                study_instance_uid="1.2.3.4.5.6.7.8.9.2",
                accession_number="ACC002",
                exam_date=datetime.now() - timedelta(days=2),
                status="Completed",
                additional_metadata={"mock": True, "priority": "Medium"}
            ),
            "ACC003": ExamInfo(
                patient_name="Bob Johnson",
                patient_id="P003",
                examination="CT Abdomen",
                modality="CT",
                question="Abdominal pain",
                information="Patient has abdominal pain",
                study_instance_uid="1.2.3.4.5.6.7.8.9.3",
                accession_number="ACC003",
                exam_date=datetime.now() - timedelta(days=3),
                status="In Progress",
                additional_metadata={"mock": True, "priority": "Low"}
            )
        }
        
        self.patient_exams = {
            "P001": ["ACC001"],
            "P002": ["ACC002"],
            "P003": ["ACC003"],
            "P004": ["ACC004", "ACC005"],
            "P005": ["ACC006"]
        }
    
    async def authenticate(self, credentials: Optional[Dict[str, Any]] = None) -> bool:
        """Mock authentication - always returns True."""
        logger.info("Mock authentication successful")
        return True
    
    async def get_exam_info(
        self, 
        exam_id: str, 
        patient_id: Optional[str] = None,
        auth_params: Optional[Dict[str, Any]] = None
    ) -> ExamInfo:
        """Get mock exam information by exam ID."""
        if exam_id not in self.mock_exams:
            raise ValueError(f"Exam {exam_id} not found in mock data")
        
        exam_info = self.mock_exams[exam_id]
        
        # Validate patient ID if provided
        if patient_id and exam_info.patient_id != patient_id:
            raise ValueError(f"Patient ID mismatch. Expected: {patient_id}, Found: {exam_info.patient_id}")
        
        logger.info(f"Retrieved mock exam info for {exam_id}")
        return exam_info
    
    async def list_exams(
        self, 
        patient_id: str,
        query_params: Optional[Dict[str, Any]] = None,
        auth_params: Optional[Dict[str, Any]] = None
    ) -> List[ExamInfo]:
        """List mock exams for a specific patient."""
        if patient_id not in self.patient_exams:
            return []
        
        exam_ids = self.patient_exams[patient_id]
        exams = []
        
        for exam_id in exam_ids:
            if exam_id in self.mock_exams:
                exams.append(self.mock_exams[exam_id])
            else:
                # Create additional mock exams if needed
                additional_exam = ExamInfo(
                    patient_name=f"Patient {patient_id}",
                    patient_id=patient_id,
                    examination=f"Additional Exam {exam_id}",
                    modality=random.choice(["X-Ray", "MRI", "CT", "Ultrasound"]),
                    question=f"Question for {exam_id}",
                    information=f"Information for {exam_id}",
                    study_instance_uid=f"1.2.3.4.5.6.7.8.9.{random.randint(10, 99)}",
                    accession_number=exam_id,
                    exam_date=datetime.now() - timedelta(days=random.randint(1, 30)),
                    status=random.choice(["Completed", "In Progress", "Scheduled"]),
                    additional_metadata={"mock": True, "generated": True}
                )
                exams.append(additional_exam)
        
        logger.info(f"Retrieved {len(exams)} mock exams for patient {patient_id}")
        return exams
