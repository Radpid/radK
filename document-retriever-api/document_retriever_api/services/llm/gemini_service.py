import os
from typing import Optional

from document_retriever_api.core.logging import get_logger

logger = get_logger(__name__)

# Try to import google.generativeai, fall back to mock if not available
try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False
    logger.warning("google.generativeai not available, using mock responses")

class GeminiService:
    def __init__(self):
        self.api_key = os.getenv("GEMINI_API_KEY")
        if not self.api_key or not GEMINI_AVAILABLE:
            logger.warning("GEMINI_API_KEY not found or google.generativeai not available, using mock responses")
            self.api_key = None
            self.model = None
        else:
            genai.configure(api_key=self.api_key)
            self.model = genai.GenerativeModel('gemini-pro')

    async def chat_with_context(
        self, 
        message: str, 
        context: str, 
        patient_id: str
    ) -> str:
        """
        Generate a response using Gemini with document context.
        """
        try:
            if not self.api_key or not self.model:
                return self._get_mock_response(message, patient_id)
            
            # Prepare the prompt with context
            prompt = f"""
Sie sind ein medizinischer Assistent, der bei der Analyse von Patientendokumenten hilft.

Patient ID: {patient_id}

Kontext aus den Dokumenten:
{context}

Benutzerfrage: {message}

Bitte antworten Sie auf Deutsch und basierend auf den verfügbaren Dokumenten. 
Falls die Informationen in den Dokumenten nicht ausreichen, teilen Sie dies mit.
Seien Sie präzise und professionell in Ihrer Antwort.
"""

            # Generate response
            response = self.model.generate_content(prompt)
            return response.text
            
        except Exception as e:
            logger.error(f"Error generating Gemini response: {str(e)}")
            return self._get_mock_response(message, patient_id)

    def _get_mock_response(self, message: str, patient_id: str) -> str:
        """
        Return a mock response when Gemini API is not available.
        """
        return f"""Das ist eine Demo-Antwort für Patient {patient_id}.

Ihre Frage war: "{message}"

Die RAG-Integration mit Gemini API ist noch nicht vollständig konfiguriert. 
Für eine vollständige Funktionalität benötigen Sie:
1. Einen gültigen GEMINI_API_KEY in den Umgebungsvariablen
2. Die pgvector-Erweiterung für PostgreSQL
3. Vektorembeddings der Dokumente

Die Dokumente wurden erfolgreich verarbeitet und sind für die RAG-Suche verfügbar."""
