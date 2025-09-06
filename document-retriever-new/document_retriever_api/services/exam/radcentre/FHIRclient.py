FHIR_USERNAME = "radfr"
FHIR_PASSWORD = "c453B43263b9ad6fec657dfcbca49c85"

FHIR_BASE_URL = "https://krz-smile-t.ukl.uni-freiburg.de:8010/"
RESOURCE_PATH = "ImagingStudy"


import requests
from requests.auth import HTTPBasicAuth
from typing import Optional, Dict, Any, List
from fhir.resources.bundle import Bundle
from fhir.resources.imagingstudy import ImagingStudy
from fhir.resources.patient import Patient
from fhir.resources.observation import Observation
from datetime import date
from dateutil.parser import parse
from datetime import timezone
import logging

logger = logging.getLogger(__name__)

class FHIRClient:
    def __init__(self, base_url: str = FHIR_BASE_URL):
        self.base_url = base_url.rstrip('/')
        self.auth = HTTPBasicAuth(FHIR_USERNAME, FHIR_PASSWORD)
        self.headers = {
            "Accept": "application/fhir+json"
        }

    def _get(self, path: str) -> Dict[str, Any]:
        url = f"{self.base_url}/{path.lstrip('/')}"
        print(f"GET {url}")
        response = requests.get(url, headers=self.headers, auth=self.auth)
        response.raise_for_status()
        return response.json()
    
    def ensure_timezone(self, resource: dict) -> dict:
        """
        Recursively ensure datetime fields include timezone if they have a time component.
        """
        if isinstance(resource, dict):
            for key, value in resource.items():
                if isinstance(value, str) and "T" in value and not value.endswith("Z") and not "+" in value:
                    try:
                        dt = parse(value)
                        if dt.tzinfo is None:
                            resource[key] = dt.replace(tzinfo=timezone.utc).isoformat()
                    except Exception:
                        pass  # ignore parse failures
                elif isinstance(value, dict):
                    resource[key] = self.ensure_timezone(value)
                elif isinstance(value, list):
                    resource[key] = [self.ensure_timezone(item) for item in value]
        return resource

    def get_resource_by_reference(self, reference: str) -> Dict[str, Any]:
        """
        Fetch a FHIR resource given a relative reference like 'Patient/123'.
        """
        return self._get(reference)

    def search_imaging_studies_by_date(self, input_date: date, count: int = 100) -> list[ImagingStudy]:
        """
        Search ImagingStudy resources by a specific date.
        """
        date_str = input_date.strftime('%Y-%m-%d')
        query = f"ImagingStudy?_sort=-started&status=available&started=eq{date_str}&_count={count}"
        bundle_json = self._get(query)

        bundle = Bundle(**self.ensure_timezone(bundle_json))
        imaging_studies = [
            ImagingStudy(**entry.resource.dict())
            for entry in bundle.entry or []
        ]

        return imaging_studies

    def get_observations_for_study(self, accession_number: str) -> List[Observation]:
        """
        Get observations for a specific study.
        """
        query = f"ImagingStudy?identifier=AccessionNr|{accession_number}"
        imaging_study_json = self._get(query)
        logger.info(f"ImagingStudy: {imaging_study_json}")
        imaging_study = ImagingStudy(**self.ensure_timezone(imaging_study_json))
        return imaging_study

    def get_patient_from_imaging_study(self, imaging_study: ImagingStudy) -> Optional[Patient]:
        """
        Given an ImagingStudy, fetch the referenced Patient resource.
        """
        if not imaging_study.subject or not imaging_study.subject.reference:
            print("No subject reference found in ImagingStudy.")
            return None

        patient_json = self.get_resource_by_reference(imaging_study.subject.reference)
        return Patient(**patient_json)
    
    def create_study_table_entries(self, input_date: date) -> List[Dict[str, Any]]:
        table_entries = []
        studies = self.search_imaging_studies_by_date(input_date)

        for entry in studies:
            patient: Patient | None = self.get_patient_from_imaging_study(entry)

            table_entry = {
                "id": entry.id,
                "dateTime": self.get_imaging_study_datetime(entry),
                "accessionNr": self.get_imaging_study_accession_number(entry),
                "description": entry.description or "No description",
                "patientName": (
                    self.get_patient_name_from_resource(patient) if patient else "Unknown"
                ),
                "patientBD": (
                    self.get_patient_birthdate(patient) if patient else "Invalid birthdate"
                ),
                "status": entry.status or "Unknown"
            }

            table_entries.append(table_entry)

        return table_entries
    
    @staticmethod
    def get_patient_name_from_resource(patient: Patient) -> str:
        names = patient.name
        if not names:
            return "Unnamed Patient"

        official = next((n for n in names if n.use == "official"), names[0])
        given = " ".join(official.given or [])
        family = official.family or ""
        return f"{given} {family}".strip()
    
    @staticmethod
    def get_imaging_study_accession_number(imaging_study: ImagingStudy) -> str:
        try:
            identifiers = imaging_study.identifier or []
            for identifier in identifiers:
                if identifier.system == 'AccessionNr' and identifier.value:
                    return identifier.value

            raise ValueError("Missing or invalid AccessionNr identifier")

        except Exception as e:
            print(f"Error formatting ImagingStudy accession number: {e}")
            return "Invalid ImagingStudy"
        
    @staticmethod
    def get_patient_birthdate(patient: Patient) -> str:
        try:
            birth_date = patient.birthDate
            if not birth_date:
                raise ValueError("Missing birthDate")
            return str(birth_date)
        except Exception as e:
            print(f"Error formatting patient birthdate: {e}")
            return "Invalid birthdate"
        
    @staticmethod
    def get_imaging_study_datetime(imaging_study: ImagingStudy) -> str:
        return imaging_study.started.isoformat() if imaging_study.started else "Unknown"