"""Qdrant vectorstore client wrapper."""

import uuid
from typing import List, Dict, Any, Optional, Tuple
from qdrant_client import QdrantClient, AsyncQdrantClient
from qdrant_client.models import (
    Distance, VectorParams, SparseVectorParams, PointStruct, Filter, FieldCondition, Prefetch, Fusion, FusionQuery, QueryResponse, SparseVector,
    MatchValue, MatchAny, MinShould, Range, GeoRadius, GeoBoundingBox, MultiVectorConfig, MultiVectorComparator, Modifier, NamedVector, ScoredPoint
)
from qdrant_client.http import models as rest

from document_retriever_api.core.config import settings
from document_retriever_api.core.logging import get_logger

from document_retriever_api.llm.embeddings import BM25Embedder, Embedder

logger = get_logger(__name__)


class QdrantVectorstore:
    """Qdrant vectorstore client wrapper."""
    
    def __init__(self, url: Optional[str] = None, api_key: Optional[str] = None):
        """
        Initialize Qdrant client.
        
        Args:
            url: Qdrant server URL
            api_key: Qdrant API key
        """
        self.url = url or settings.qdrant_url
        self.api_key = api_key or settings.qdrant_api_key
        self.client = QdrantClient(url=self.url, api_key=self.api_key)
        self.async_client = AsyncQdrantClient(url=self.url, api_key=self.api_key)

    def get_filter_from_dict(self, metadata_filter: Optional[Dict[str, Any]] = None) -> Filter:
        """
        Convert a dictionary-based filter to a Qdrant Filter object.
        
        Args:
            metadata_filter: Dictionary containing filter conditions
            
        Returns:
            Qdrant Filter object
            
        Examples:
            # Simple filter
            filter_dict = {"patient_id": "123", "document_type": "report"}
            
            # Complex filter with logical operators
            filter_dict = {
                "must": {"patient_id": "123"},
                "should": {"document_type": ["report", "note"]},
                "must_not": {"status": "archived"},
                "min_should": 1
            }
        """
        def to_conditions(d: Optional[Dict[str, Any]]) -> Optional[List[FieldCondition]]:
            if not d:
                return None
            conditions = []
            for k, v in d.items():
                if isinstance(v, list):
                    # Use MatchAny for list values
                    conditions.append(
                        FieldCondition(
                            key=f"metadata.{k}",
                            match=MatchAny(any=v)
                        )
                    )
                else:
                    # Use MatchValue for single values
                    conditions.append(
                        FieldCondition(
                            key=f"metadata.{k}",
                            match=MatchValue(value=v)
                        )
                    )
            return conditions

        if not metadata_filter:
            return Filter()

        valid_keys = {"must", "should", "must_not", "min_should"}
        if any(k in metadata_filter for k in valid_keys):
            must = to_conditions(metadata_filter.get("must"))
            should = to_conditions(metadata_filter.get("should"))
            must_not = to_conditions(metadata_filter.get("must_not"))
            min_should = metadata_filter.get("min_should")

            filter_kwargs = {
                "must": must,
                "should": should,
                "must_not": must_not,
            }

            if min_should is not None and should:
                filter_kwargs["min_should"] = MinShould(conditions=should, min_count=min_should)

            clean_filter = {k: v for k, v in filter_kwargs.items() if v is not None}
            return Filter(**clean_filter)

        else:
            # fallback: flat filter → must
            return Filter(
                must=to_conditions(metadata_filter)
            )

    
    def create_collection(
        self,
        collection_name: str
    ) -> bool:
        """
        Create a new collection with dense and sparse vectors.
        
        Args:
            collection_name: Collection name
            
        Returns:
            True if collection created successfully
        """

        embedder = Embedder()

        test_embedding = embedder.embed_query_sync("Hello, world!")

        dense_vector_size = len(test_embedding)

        logger.info(f"Dense vector size: {dense_vector_size}")

        try:
            # Base vectors configuration
            dense_vectors_config = {
                "dense": VectorParams(
                    size=dense_vector_size,
                    distance=Distance.COSINE
                ),
            }

            sparse_vectors_config = {
                "bm25": SparseVectorParams(
                    modifier=Modifier.IDF,
                )
            }
            
            
            self.client.create_collection(
                collection_name=collection_name,
                vectors_config=dense_vectors_config,
                sparse_vectors_config=sparse_vectors_config,
                timeout=30
            )
            logger.info(f"Created collection: {collection_name} with dense and bm25 vectors")
            return True
        except Exception as e:
            logger.error(f"Error creating collection {collection_name}: {e}")
            return False
    
    def delete_collection(self, collection_name: str) -> bool:
        """
        Delete a collection.
        
        Args:
            collection_name: Collection name
            
        Returns:
            True if collection deleted successfully
        """
        
        try:
            self.client.delete_collection(collection_name=collection_name)
            logger.info(f"Deleted collection: {collection_name}")
            return True
        except Exception as e:
            logger.error(f"Error deleting collection {collection_name}: {e}")
            return False
    
    def collection_exists(self, collection_name: str) -> bool:
        """
        Check if collection exists.
        
        Args:
            collection_name: Collection name
            
        Returns:
            True if collection exists
        """
        
        try:
            collections = self.client.get_collections()
            return any(col.name == collection_name for col in collections.collections)
        except Exception as e:
            logger.error(f"Error checking collection existence: {e}")
            return False
    
    def delete_points_by_document_id(
        self,
        collection_name: str,
        document_id: int
    ) -> bool:
        """
        Delete all points for a specific document from collection.
        
        Args:
            collection_name: Collection name
            document_id: Document ID to delete points for
            
        Returns:
            True if points deleted successfully
        """
        try:
            # Create filter to find all points for this document
            filter_condition = Filter(
                must=[
                    FieldCondition(
                        key="document_id",
                        match=MatchValue(value=document_id)
                    )
                ]
            )
            
            # Delete points matching the filter
            self.client.delete(
                collection_name=collection_name,
                points_selector=filter_condition
            )
            
            logger.info(f"Deleted all points for document {document_id} from {collection_name}")
            return True
        except Exception as e:
            logger.error(f"Error deleting points for document {document_id} from {collection_name}: {e}")
            return False

    def check_point_exists(
        self,
        collection_name: str,
        point_id: str
    ) -> bool:
        """
        Check if a point exists in the collection.
        
        Args:
            collection_name: Collection name
            point_id: Point ID to check
            
        Returns:
            True if point exists, False otherwise
        """
        try:
            point = self.client.retrieve(
                collection_name=collection_name,
                ids=[point_id]
            )
            return len(point) > 0
        except Exception as e:
            logger.warning(f"Error checking if point {point_id} exists: {e}")
            return False
    
    def get_collection_info(self, collection_name: str) -> Optional[Dict[str, Any]]:
        """
        Get collection information.
        
        Args:
            collection_id: Collection identifier
            
        Returns:
            Collection information or None
        """
        
        try:
            info = self.client.get_collection(collection_name=collection_name)
            return {
                "name": info.name,
                "vectors_count": info.vectors_count,
                "points_count": info.points_count,
                "segments_count": info.segments_count,
                "config": info.config.dict() if info.config else None
            }
        except Exception as e:
            logger.error(f"Error getting collection info for {collection_name}: {e}")
            return None

    def upsert_points(
        self,
        collection_name: str,
        texts: List[str],
        payloads: List[Dict[str, Any]],
        batch_size: int = 4,
        use_dense: bool = True,
        use_bm25: bool = True,
    ) -> bool:
        """
        Upsert points with multiple embedding types (dense, BM25, late interaction).
        
        Args:
            collection_name: Collection name
            texts: List of texts to embed
            payloads: List of payloads for each text
            batch_size: Batch size for processing
            use_dense: Whether to include dense embeddings
            use_bm25: Whether to include BM25 embeddings
            use_late_interaction: Whether to include late interaction embeddings
            
        Returns:
            True if points upserted successfully
        """
        try:
            import tqdm
            
            # Initialize embedders
            embedders = {}
            if use_dense:
                embedders["dense"] = Embedder()
            if use_bm25:
                embedders["bm25"] = BM25Embedder()
            
            if not embedders:
                logger.error("No embedders specified")
                return False
            
            # Process in batches
            total_batches = (len(texts) + batch_size - 1) // batch_size
            all_points = []
            
            for batch_idx in tqdm.tqdm(range(0, len(texts), batch_size), total=total_batches, desc="Processing batches"):
                batch_texts = texts[batch_idx:batch_idx + batch_size]
                batch_payloads = payloads[batch_idx:batch_idx + batch_size]
                
                # Generate embeddings for this batch
                batch_embeddings = {}
                for embedder_name, embedder in embedders.items():
                    try:
                        embeddings = embedder.embed_texts_sync(batch_texts)
                        batch_embeddings[embedder_name] = embeddings
                    except Exception as e:
                        logger.error(f"Error generating {embedder_name} embeddings: {e}")
                        return False
                
                # Create points for this batch
                batch_points = []
                for i, (text, payload) in enumerate(zip(batch_texts, batch_payloads)):
                    # Prepare vector dictionary
                    vectors = {}
                    
                    if use_dense and "dense" in batch_embeddings:
                        vectors["dense"] = batch_embeddings["dense"][i].tolist()
                    

                    if use_bm25 and "bm25" in batch_embeddings:
                        vectors["bm25"] = batch_embeddings["bm25"][i].as_object()
                    
                    
                    # Create point
                    point = PointStruct(
                        id=payload.get("vector_id", str(uuid.uuid4())),
                        vector=vectors,
                        payload=payload,
                    )
                    batch_points.append(point)
                
                all_points.extend(batch_points)
            
            # Upload all points to Qdrant
            if all_points:
                self.client.upsert(
                    collection_name=collection_name,
                    points=all_points
                )
                logger.info(f"Successfully upserted {len(all_points)} points with multiple embeddings to {collection_name}")
                return True
            else:
                logger.warning("No points to upsert")
                return False
                
        except Exception as e:
            logger.error(f"Error upserting points with multiple embeddings to {collection_name}: {e}")
            return False

    def retrieve(
        self,
        collection_name: str,
        source: str,
        patient_id: str,
        query: str,
        limit: int = 20,
        score_threshold: Optional[float] = None,
        filter_condition: Optional[Filter] = None,
        metadata_filter: Optional[Dict[str, Any]] = None,
        use_dense: bool = True,
        use_bm25: bool = False,
        alpha: float = 0.5
    ) -> List[Dict[str, Any]]:
        """
        Search using query string with automatic embedding generation.
        
        Args:
            collection_name: Collection name
            source: Source
            patient_id: Patient ID
            query: Query string
            limit: Maximum number of results
            score_threshold: Minimum similarity score
            filter_condition: Filter conditions (Qdrant Filter object)
            metadata_filter: Dictionary-based filter conditions
            use_dense: Whether to use dense embeddings
            use_bm25: Whether to use BM25 embeddings
            alpha: Weight for dense vs sparse search (0.0 = sparse only, 1.0 = dense only)
            
        Returns:
            List of search results
        """
        # Convert metadata_filter to Filter if provided
        if metadata_filter is not None and filter_condition is None:
            filter_condition = self.get_filter_from_dict(metadata_filter)
        
        # Ensure filter_condition exists and has must conditions
        if filter_condition is None:
            filter_condition = Filter(must=[])
        elif filter_condition.must is None:
            filter_condition.must = []
        
        # Always add patient_id and source as required filters
        filter_condition.must.append(FieldCondition(key="patient_id", match=MatchValue(value=patient_id)))
        filter_condition.must.append(FieldCondition(key="source", match=MatchValue(value=source)))
            
        try:
            # Initialize embedders
            embedders = {}
            if use_dense:
                embedders["dense"] = Embedder()
                # return self.search(
                #     collection_name=collection_name,
                #     query_vector=embedders["dense"].embed_query_sync(query).tolist(),
                # )
            if use_bm25:
                embedders["bm25"] = BM25Embedder()
            
            if not embedders:
                logger.error("No embedders specified")
                return []
            
            # Generate query embeddings
            query_embeddings = {}
            prefetch_list = []

            for embedder_name, embedder in embedders.items():
                try:
                    if embedder_name == "dense":
                        query_embeddings["dense"] = embedder.embed_query_sync(query).tolist()
                        #logger.info(f"Dense query embedding: {query_embeddings['dense']}")
                        prefetch_list.append(Prefetch(
                            query=query_embeddings["dense"],
                            filter=filter_condition,
                            using=embedder_name,
                            limit=limit * 3
                        ))
                    elif embedder_name == "bm25":
                        query_embeddings["bm25"] = embedder.embed_query_sync(query).as_object()
                        #logger.info(f"BM25 query embedding: {query_embeddings['bm25']}")
                        prefetch_list.append(Prefetch(
                            query=SparseVector(**query_embeddings["bm25"]),
                            filter=filter_condition,
                            using=embedder_name,
                            limit=limit * 3
                        ))
                except Exception as e:
                    logger.error(f"Error generating {embedder_name} embeddings: {e}")
                    return []
            if len(prefetch_list) > 0:
                results = self.client.query_points(
                    collection_name=collection_name,
                    prefetch=prefetch_list,
                    limit=limit,
                    query=FusionQuery(fusion=Fusion.RRF),
                    with_payload=True,
                    with_vectors=False,
                    #score_threshold=score_threshold,
                )

                #logger.info(f"Results: {results.points}")

                #for result in results.points:
                    #logger.info(f"Result: {result}")

                return [
                    {
                        "id": result.id,
                        "score": result.score,
                        "payload": result.payload
                    }
                    for result in results.points
                ]
            else:
                logger.error("No suitable embeddings available for search")
                return []
                
        except Exception as e:
            logger.error(f"Error in search with query in {collection_name}: {e}")
            return []
