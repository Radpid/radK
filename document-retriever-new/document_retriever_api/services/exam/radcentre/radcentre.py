from fastapi import APIRouter, HTTPException, Depends, Request, Query   
from uuid import uuid4
import asyncio
import json
from datetime import date

import asyncio
import logging
from typing import Optional, Dict, Any, List, AsyncGenerator, Union
import httpx


from document_retriever_api.core.config import settings



logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def get_imaging_study_by_accession_nr_internal(accession_nr: str, httpx_client: httpx.AsyncClient, count: int = 250) -> Dict[str, Any]:
    """
    Internal function to fetch imaging study data by accession number.
    
    Args:
        accession_nr: The accession number
        httpx_client: The httpx client instance
        count: Maximum number of results to return (default: 250)
        
    Returns:
        Dictionary containing imaging study data
    """
    # Fetch ImagingStudy by accession number
    imaging_study_response = await httpx_client.get(f"{settings.fhir_base_url}/ImagingStudy?identifier=AccessionNr|{accession_nr}&_count={count}")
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


async def get_patient_data(patient_reference: str, httpx_client: httpx.AsyncClient) -> Dict[str, str]:
    """
    Fetch patient data by patient reference.
    
    Args:
        patient_reference: The patient reference
        httpx_client: The httpx client instance
        
    Returns:
        Dictionary containing patient name and ID
    """
    patient_response = await httpx_client.get(f"{settings.fhir_base_url}/{patient_reference}")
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


async def get_observations_by_study_id(study_id: str, httpx_client: httpx.AsyncClient, count: int = 250) -> List[Dict[str, Any]]:
    """
    Fetch all observations derived from an imaging study.
    
    Args:
        study_id: The imaging study ID
        httpx_client: The httpx client instance
        
    Returns:
        List of observation data
    """
    observations_response = await httpx_client.get(f"{settings.fhir_base_url}/Observation?derived-from={study_id}&_count={count}")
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

async def get_observations_by_study_id_raw(study_id: str, httpx_client: httpx.AsyncClient, count: int = 250) -> List[Dict[str, Any]]:
    observations_response = await httpx_client.get(f"{settings.fhir_base_url}/Observation?derived-from={study_id}&_count={count}")
    observations_response.raise_for_status()
    observations_data = observations_response.json()
    observations = [entry.get("resource") for entry in observations_data.get("entry", [])]
    return observations


def extract_observation_by_code(observations: List[Dict[str, Any]], code: str) -> str:
    """
    Extract a specific observation value by its code.
    
    Args:
        observations: List of observations
        code: The observation code to search for
        
    Returns:
        The observation value or "Unknown" if not found
    """
    return next(
        (obs.get("valueString", "Unknown") for obs in observations if obs.get("code") == code),
        "Unknown"
    )


@router.get("/exam-info/{accession_nr}")
async def get_imaging_study_by_accession_nr(
    accession_nr: str
) -> Optional[Dict[str, Any]]:
    """
    Get exam information by accession number.
    
    Args:
        accession_nr: The accession number
        
    Returns:
        Dictionary containing exam information
    """
    auth = (settings.fhir_username, settings.fhir_password)

    async with httpx.AsyncClient(auth=auth) as httpx_client:
        try:
            # Get imaging study data
            study_data = await get_imaging_study_by_accession_nr_internal(accession_nr, httpx_client)
            first_imaging_study = study_data["imaging_study"]
            study_instance_uid = study_data["study_instance_uid"]

            # Get patient data
            patient_reference = first_imaging_study["subject"]["reference"]
            patient_data = await get_patient_data(patient_reference, httpx_client)

            # Get observations
            observations = await get_observations_by_study_id(first_imaging_study['id'], httpx_client)

            # Extract specific observation values
            question = extract_observation_by_code(observations, "FRAGE")
            information = extract_observation_by_code(observations, "INDIK")
            examination = extract_observation_by_code(observations, "UNTER")

            modality = first_imaging_study.get("description", "Unknown")

            # Return the mapped ExamInfo
            return {
                "patientName": patient_data["patient_name"],
                "patientId": patient_data["patient_id"],
                "examination": examination,
                "modality": modality,
                "question": question,
                "information": information,
                "studyInstanceUid": study_instance_uid,
            }

        except httpx.HTTPStatusError as e:
            raise HTTPException(status_code=e.response.status_code, detail=f"HTTP error occurred: {e.response.text}")
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"An error occurred: {str(e)}")