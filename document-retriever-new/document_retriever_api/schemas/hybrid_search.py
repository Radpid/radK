from pydantic import BaseModel
from typing import List, Dict, Any, Optional


class SubQuery(BaseModel):
    query: str
    focus: str
    priority: int


class DecomposedQuery(BaseModel):
    sub_queries: List[SubQuery]
    search_keywords: List[str]
    main_intent: str
    search_strategy: str


class SearchConfig(BaseModel):
    k_vec: int
    k_fzy: int
    w_vec: float
    w_fzy: float
    trigram_threshold: float


class SearchSummary(BaseModel):
    sub_queries_executed: int
    total_searches_performed: int
    hybrid_search_enabled: bool
    fuzzy_search_enabled: bool


class HybridSearchResult(BaseModel):
    chunk_id: int
    document_id: int
    patient_id: str
    chunk_sequence_index: int
    content: str
    hybrid_score: float
    vec_score: Optional[float]
    fzy_score: Optional[float]
    normalized_score: float
    sub_query: str
    sub_query_priority: int
    sub_query_focus: str


class HybridSearchResponse(BaseModel):
    query: str
    decomposed_query: DecomposedQuery
    total_chunks_found: int
    search_config: SearchConfig
    results: List[HybridSearchResult]
    search_summary: SearchSummary
