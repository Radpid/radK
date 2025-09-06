from typing import Optional, Dict, Any, List
import httpx
from fastapi import HTTPException

from document_retriever_api.services.exam.base import BaseExamRetriever, ExamInfo
from document_retriever_api.core.config import settings
import logging

logger = logging.getLogger(__name__)


class RadCentreExamRetriever(BaseExamRetriever):
    """RadCentre exam information retriever."""
    
    name = "radcentre"
    
    def __init__(self):
        self.base_url = settings.fhir_base_url.rstrip('/')
        self.auth = (settings.fhir_username, settings.fhir_password)
    
    async def authenticate(self, credentials: Optional[Dict[str, Any]] = None) -> bool:
        """Authenticate with RadCentre FHIR server."""
        try:
            async with httpx.AsyncClient(auth=self.auth) as client:
                # Try to make a simple request to test authentication
                response = await client.get(f"{self.base_url}/Patient?_count=1")
                response.raise_for_status()
                return True
        except Exception as e:
            logger.error(f"Authentication failed for RadCentre: {e}")
            return False
    
    async def get_exam_info(
        self, 
        exam_id: str, 
        patient_id: Optional[str] = None,
        auth_params: Optional[Dict[str, Any]] = None
    ) -> ExamInfo:
        """Get exam information by accession number."""
        try:
            async with httpx.AsyncClient(auth=self.auth) as client:
                # Get imaging study data
                study_data = await self._get_imaging_study_by_accession_nr(exam_id, client)
                first_imaging_study = study_data["imaging_study"]
                study_instance_uid = study_data["study_instance_uid"]

                # Get patient data
                patient_reference = first_imaging_study["subject"]["reference"]
                patient_data = await self._get_patient_data(patient_reference, client)

                # Validate patient ID if provided
                if patient_id and patient_data["patient_id"] != patient_id:
                    raise HTTPException(
                        status_code=400, 
                        detail=f"Patient ID mismatch. Expected: {patient_id}, Found: {patient_data['patient_id']}"
                    )

                # Get observations
                observations = await self._get_observations_by_study_id(first_imaging_study['id'], client)

                # Extract specific observation values
                question = self._extract_observation_by_code(observations, "FRAGE")
                information = self._extract_observation_by_code(observations, "INDIK")
                examination = self._extract_observation_by_code(observations, "UNTER")

                modality = first_imaging_study.get("description", "Unknown")
                
                # Extract exam date if available
                exam_date = None
                if "started" in first_imaging_study:
                    try:
                        exam_date = first_imaging_study["started"]
                    except:
                        pass

                return ExamInfo(
                    patient_name=patient_data["patient_name"],
                    patient_id=patient_data["patient_id"],
                    examination=examination,
                    modality=modality,
                    question=question,
                    information=information,
                    study_instance_uid=study_instance_uid,
                    accession_number=exam_id,
                    exam_date=exam_date,
                    status=first_imaging_study.get("status", "Unknown"),
                    additional_metadata={
                        "imaging_study_id": first_imaging_study.get("id"),
                        "number_of_series": len(first_imaging_study.get("series", [])),
                        "number_of_instances": first_imaging_study.get("numberOfInstances", 0)
                    }
                )

        except httpx.HTTPStatusError as e:
            raise HTTPException(status_code=e.response.status_code, detail=f"HTTP error occurred: {e.response.text}")
        except Exception as e:
            logger.error(f"Error retrieving exam info for {exam_id}: {e}")
            raise HTTPException(status_code=500, detail=f"An error occurred: {str(e)}")
    
    async def list_exams(
        self, 
        patient_id: str,
        query_params: Optional[Dict[str, Any]] = None,
        auth_params: Optional[Dict[str, Any]] = None
    ) -> List[ExamInfo]:
        """List exams for a specific patient."""
        try:
            async with httpx.AsyncClient(auth=self.auth) as client:
                # Search for imaging studies by patient reference
                patient_response = await client.get(f"{self.base_url}/Patient?identifier=UKF-PIZ|{patient_id}")
                patient_response.raise_for_status()
                patient_data = patient_response.json()
                
                if not patient_data.get("entry"):
                    return []
                
                patient_id_fhir = patient_data["entry"][0]["resource"]["id"]
                
                # Search for imaging studies for this patient
                studies_response = await client.get(f"{self.base_url}/ImagingStudy?patient={patient_id_fhir}&_count=100")
                studies_response.raise_for_status()
                studies_data = studies_response.json()
                
                exams = []
                for entry in studies_data.get("entry", []):
                    study = entry.get("resource", {})
                    if study:
                        # Get accession number
                        accession_number = next(
                            (id["value"] for id in study.get("identifier", []) 
                             if id.get("system") == "AccessionNr"),
                            None
                        )
                        
                        if accession_number:
                            # Get basic exam info without full details
                            exam_info = ExamInfo(
                                patient_id=patient_id,
                                study_instance_uid=next(
                                    (id["value"] for id in study.get("identifier", []) 
                                     if id.get("system") == "SIUID"),
                                    None
                                ),
                                accession_number=accession_number,
                                modality=study.get("description", "Unknown"),
                                exam_date=study.get("started"),
                                status=study.get("status", "Unknown"),
                                additional_metadata={
                                    "imaging_study_id": study.get("id"),
                                    "number_of_series": len(study.get("series", [])),
                                    "number_of_instances": study.get("numberOfInstances", 0)
                                }
                            )
                            exams.append(exam_info)
                
                return exams
                
        except httpx.HTTPStatusError as e:
            raise HTTPException(status_code=e.response.status_code, detail=f"HTTP error occurred: {e.response.text}")
        except Exception as e:
            logger.error(f"Error listing exams for patient {patient_id}: {e}")
            raise HTTPException(status_code=500, detail=f"An error occurred: {str(e)}")
    
    async def _get_imaging_study_by_accession_nr(self, accession_nr: str, httpx_client: httpx.AsyncClient, count: int = 250) -> Dict[str, Any]:
        """Internal function to fetch imaging study data by accession number."""
        imaging_study_response = await httpx_client.get(f"{self.base_url}/ImagingStudy?identifier=AccessionNr|{accession_nr}&_count={count}")
        imaging_study_response.raise_for_status()
        imaging_study_data = imaging_study_response.json()
        first_imaging_study = (
            imaging_study_data.get("entry", [{}])[0].get("resource")
        )

        if not first_imaging_study:
            raise HTTPException(status_code=404, detail=f"No imaging study found for accession number: {accession_nr}")

        study_instance_uid = next(
            (identifier["value"] for identifier in first_imaging_study.get("identifier", []) 
             if identifier.get("system") == "SIUID"),
            None
        )

        return {
            "imaging_study": first_imaging_study,
            "study_instance_uid": study_instance_uid
        }

    async def _get_patient_data(self, patient_reference: str, httpx_client: httpx.AsyncClient) -> Dict[str, str]:
        """Fetch patient data by patient reference."""
        patient_response = await httpx_client.get(f"{self.base_url}/{patient_reference}")
        patient_response.raise_for_status()
        patient = patient_response.json()

        patient_name = patient.get("name", [{}])[0].get("given", [""])[0] + " " + patient.get("name", [{}])[0].get("family", "")
        patient_id = next(
            (id["value"] for id in patient.get("identifier", []) if id.get("system") == "UKF-PIZ"),
            "Unknown"
        )

        return {
            "patient_name": patient_name,
            "patient_id": patient_id
        }

    async def _get_observations_by_study_id(self, study_id: str, httpx_client: httpx.AsyncClient, count: int = 250) -> List[Dict[str, Any]]:
        """Fetch all observations derived from an imaging study."""
        observations_response = await httpx_client.get(f"{self.base_url}/Observation?derived-from={study_id}&_count={count}")
        observations_response.raise_for_status()
        observations_data = observations_response.json()

        observations = []
        for entry in observations_data.get("entry", []):
            resource = entry.get("resource", {})
            if resource:
                observation = {
                    "id": resource.get("id"),
                    "code": resource.get("code", {}).get("coding", [{}])[0].get("code"),
                    "display": resource.get("code", {}).get("coding", [{}])[0].get("display"),
                    "valueString": resource.get("valueString"),
                    "valueQuantity": resource.get("valueQuantity"),
                    "effectiveDateTime": resource.get("effectiveDateTime"),
                    "issued": resource.get("issued"),
                    "status": resource.get("status")
                }
                observations.append(observation)

        return observations

    def _extract_observation_by_code(self, observations: List[Dict[str, Any]], code: str) -> str:
        """Extract a specific observation value by its code."""
        return next(
            (obs.get("valueString", "Unknown") for obs in observations if obs.get("code") == code),
            "Unknown"
        )
