"""Embedding service using Google Gemini."""

from typing import List, Optional
from google.genai import Client
import numpy as np

from document_retriever_api.core.config import settings
from document_retriever_api.core.logging import get_logger
from document_retriever_api.llm.llm_factory import LLMFactory

logger = get_logger(__name__)


class Embedder:
    """Embedding service using Google Gemini."""
    
    def __init__(self, client: Optional[Client] = None):
        """
        Initialize the embedder.
        
        Args:
            client: Gemini client (uses default if not provided)
        """
        self.client = client or LLMFactory.create_default_client()
        self.model = settings.embedding_model
    

    def embed_texts_sync(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for multiple texts.
        
        Args:
            texts: List of input texts to embed
            
        Returns:
            List of embedding vectors
        """
        try:
            logger.info(f"Generating embeddings for {len(texts)} texts")
            response = self.client.models.embed_content(
                model=self.model,
                contents=texts
            )
            return np.array([embedding.values for embedding in response.embeddings], dtype="float32")
        except Exception as e:
            logger.error(f"Error generating embeddings: {e}")
            raise

    
    def embed_query_sync(self, query: str) -> List[float]:
        """
        Generate embedding for a query (optimized for retrieval).
        
        Args:
            query: Query text to embed
            
        Returns:
            Embedding vector as list of floats
        """
        try:
            response = self.client.models.embed_content(
                model=self.model,
                contents=[query]
            )
            return np.array(response.embeddings[0].values, dtype="float32")
        except Exception as e:
            logger.error(f"Error generating query embedding: {e}")
            raise
    
    def cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """
        Calculate cosine similarity between two vectors.
        
        Args:
            vec1: First vector
            vec2: Second vector
            
        Returns:
            Cosine similarity score
        """
        vec1_array = np.array(vec1)
        vec2_array = np.array(vec2)
        
        dot_product = np.dot(vec1_array, vec2_array)
        norm1 = np.linalg.norm(vec1_array)
        norm2 = np.linalg.norm(vec2_array)
        
        if norm1 == 0 or norm2 == 0:
            return 0.0
        
        return dot_product / (norm1 * norm2)
