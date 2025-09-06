"""BM25 embedding service using FastEmbed."""

from typing import List, Optional, Dict, Tuple
import numpy as np
from fastembed import SparseTextEmbedding
import threading

from document_retriever_api.core.logging import get_logger
from document_retriever_api.core.config import settings

logger = get_logger(__name__)


class BM25Embedder:
    """BM25 embedding service using FastEmbed."""
    
    # Class-level storage for shared models
    _models: Dict[Tuple[str, str], SparseTextEmbedding] = {}
    _models_lock = threading.Lock()
    
    def __init__(self, model_name: str = "Qdrant/bm25", language: Optional[str] = None):
        """
        Initialize the BM25 embedder.
        
        Args:
            model_name: Name of the BM25 model to use
            language: Language for text processing (defaults to settings.embedding_language)
        """
        self.model_name = model_name
        self.language = language or settings.embedding_language
        
        # Use shared model instance to avoid reloading
        self.model = self._get_or_create_model(model_name, self.language)
        
        logger.info(f"Initialized BM25 embedder with model: {model_name} for language: {self.language}")
        logger.info(f"Model language: {self.model.model.language}, Stopwords: {len(self.model.model.stopwords)}")
    
    @classmethod
    def _get_or_create_model(cls, model_name: str, language: str) -> SparseTextEmbedding:
        """
        Get existing model instance or create new one if it doesn't exist.
        Thread-safe implementation using locks.
        
        Args:
            model_name: Name of the BM25 model
            language: Language for the model
            
        Returns:
            SparseTextEmbedding instance
        """
        model_key = (model_name, language)
        
        with cls._models_lock:
            if model_key not in cls._models:
                logger.info(f"Loading new SparseTextEmbedding model: {model_name} for language: {language}")
                cls._models[model_key] = SparseTextEmbedding(model_name, language=language)
            else:
                logger.info(f"Reusing existing SparseTextEmbedding model: {model_name} for language: {language}")
            
            return cls._models[model_key]
    

    def embed_texts_sync(self, texts: List[str]) -> List[List[float]]:
        """
        Generate BM25 embeddings for multiple texts.
        
        Args:
            texts: List of input texts to embed
            
        Returns:
            List of BM25 embedding vectors
        """
        try:
            logger.info(f"Generating BM25 embeddings for {len(texts)} texts")
            embeddings = list(self.model.passage_embed(texts))
            return embeddings
        except Exception as e:
            logger.error(f"Error generating BM25 embeddings: {e}")
            raise

    
    def embed_query_sync(self, query: str) -> List[float]:
        """
        Generate BM25 embedding for a query (optimized for retrieval).
        
        Args:
            query: Query text to embed
            
        Returns:
            BM25 embedding vector as list of floats
        """
        try:
            embeddings = list(self.model.passage_embed([query]))
            return embeddings[0]
        except Exception as e:
            logger.error(f"Error generating BM25 query embedding: {e}")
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
