"""Late interaction embedding service using FastEmbed."""

from typing import List, Optional, Dict, Any, Tuple
import numpy as np
from fastembed import LateInteractionTextEmbedding

from rag_api.core.logging import get_logger

logger = get_logger(__name__)


class LateInteractionEmbedder:
    """Late interaction embedding service using FastEmbed."""
    
    def __init__(self, model_name: str = "colbert-ir/colbertv2.0"):
        """
        Initialize the late interaction embedder.
        
        Args:
            model_name: Name of the late interaction model to use
        """
        self.model_name = model_name
        self.model = LateInteractionTextEmbedding(model_name)
        logger.info(f"Initialized late interaction embedder with model: {model_name}")
    

    def embed_texts_sync(self, texts: List[str]) -> List[List[float]]:
        """
        Generate late interaction embeddings for multiple texts (passages).
        
        Args:
            texts: List of input texts to embed (typically passages/documents)
            
        Returns:
            List of late interaction embedding vectors for storage
        """
        try:
            logger.info(f"Generating late interaction embeddings for {len(texts)} texts")
            # For passages, we use passage_embed which creates token-level embeddings
            # These are optimized for storage and later interaction with queries
            embeddings = list(self.model.passage_embed(texts))
            return embeddings
        except Exception as e:
            logger.error(f"Error generating late interaction embeddings: {e}")
            raise

    
    def embed_query_sync(self, query: str) -> List[float]:
        """
        Generate late interaction embedding for a query.
        
        Args:
            query: Query text to embed
            
        Returns:
            Late interaction embedding vector as list of floats
        """
        try:
            # For queries, we use query_embed which creates token-level embeddings
            # optimized for matching against stored passages
            embeddings = list(self.model.query_embed([query]))
            return embeddings[0]
        except Exception as e:
            logger.error(f"Error generating late interaction query embedding: {e}")
            raise
    
    def compute_late_interaction_scores(self, query: str, passages: List[str]) -> List[float]:
        """
        Compute late interaction similarity scores between query and passages.
        This is the core late interaction functionality.
        
        Args:
            query: Query text
            passages: List of passage texts to score against
            
        Returns:
            List of similarity scores for each passage
        """
        try:
            logger.info(f"Computing late interaction scores for query against {len(passages)} passages")
            
            # Use the model's built-in similarity computation
            # This performs the actual late interaction between query and passages
            scores = list(self.model.similarity(query, passages))
            return scores
            
        except Exception as e:
            logger.error(f"Error computing late interaction scores: {e}")
            raise
    
    def rank_passages(self, query: str, passages: List[str], top_k: int = 10) -> List[Tuple[int, float]]:
        """
        Rank passages by late interaction similarity to query.
        
        Args:
            query: Query text
            passages: List of passage texts to rank
            top_k: Number of top results to return
            
        Returns:
            List of (passage_index, score) tuples, sorted by score descending
        """
        try:
            scores = self.compute_late_interaction_scores(query, passages)
            
            # Create (index, score) pairs and sort by score
            ranked_results = [(i, score) for i, score in enumerate(scores)]
            ranked_results.sort(key=lambda x: x[1], reverse=True)
            
            return ranked_results[:top_k]
            
        except Exception as e:
            logger.error(f"Error ranking passages: {e}")
            raise
    
    def cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """
        Calculate cosine similarity between two vectors.
        Note: This is a fallback method and doesn't leverage late interaction.
        Use compute_late_interaction_scores() for proper late interaction scoring.
        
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
