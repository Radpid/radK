# Hybrid Search with Query Decomposition

This document explains the new hybrid search functionality that combines vector search with fuzzy search using intelligent query decomposition.

## Overview

The hybrid search system automatically breaks down complex user queries into simpler sub-queries and performs parallel searches using both vector embeddings and fuzzy trigram matching. This approach provides more comprehensive and accurate search results by:

1. **Query Decomposition**: Breaking complex queries into focused sub-questions
2. **Parallel Search**: Executing multiple searches simultaneously for better performance
3. **Hybrid Scoring**: Combining vector similarity with fuzzy text matching
4. **Intelligent Ranking**: Deduplicating and ranking results based on relevance scores

## API Endpoints

### 1. Chunk-Level Search
```
POST /retriever/{source}/{patient_id}/chunks
```

Performs hybrid search at the chunk level, returning individual text chunks with their relevance scores.

**Request Body:**
```json
{
  "query": "Complex medical query about diabetes treatment",
  "external_ids": ["doc1", "doc2"]  // Optional: restrict to specific documents
}
```

**Response:**
```json
{
  "query": "Original query",
  "decomposed_query": {
    "sub_queries": [
      {
        "query": "Diabetes Typ 2 Behandlungsoptionen",
        "focus": "Grundlegende Therapieansätze für Diabetes Typ 2",
        "priority": 1
      }
    ],
    "search_keywords": ["Diabetes Typ 2", "Behandlung", "Therapie"],
    "main_intent": "Query intent description",
    "search_strategy": "Search strategy description"
  },
  "total_chunks_found": 25,
  "search_config": {
    "k_vec": 300,
    "k_fzy": 300,
    "w_vec": 0.85,
    "w_fzy": 0.15,
    "trigram_threshold": 0.3
  },
  "results": [
    {
      "chunk_id": 123,
      "document_id": 456,
      "patient_id": "P123",
      "chunk_sequence_index": 1,
      "content": "Chunk content...",
      "hybrid_score": 0.85,
      "vec_score": 0.82,
      "fzy_score": 0.78,
      "normalized_score": 0.85,
      "sub_query": "Sub-query that found this chunk",
      "sub_query_priority": 1,
      "sub_query_focus": "Focus area of the sub-query"
    }
  ],
  "search_summary": {
    "sub_queries_executed": 4,
    "total_searches_performed": 4,
    "hybrid_search_enabled": true,
    "fuzzy_search_enabled": true
  }
}
```

### 2. Document-Level Search
```
POST /retriever/{source}/{patient_id}/documents
```

Performs hybrid search at the document level, returning entire documents ranked by relevance.

**Request Body:** Same as chunk search
**Response:** Similar structure but with document-level results

## How It Works

### 1. Query Decomposition
The system uses an LLM (Gemini 2.0 Flash Lite) to break down complex queries:

- **Sub-queries**: Up to 10 focused questions derived from the original query
- **Priorities**: Each sub-query gets a priority (1-10) indicating importance
- **Keywords**: Extracted terms for fuzzy matching
- **Search Strategy**: Guidance on how to approach the search

### 2. Parallel Search Execution
For each sub-query:
1. Generate vector embedding using the Embedder service
2. Execute hybrid search with VectorStore
3. Combine vector similarity (85%) with fuzzy matching (15%)
4. Add metadata about which sub-query found each result

### 3. Result Aggregation
1. **Deduplication**: Remove duplicate chunks/documents
2. **Score Normalization**: Ensure scores are in 0-1 range
3. **Ranking**: Sort by normalized hybrid scores
4. **Metadata Enrichment**: Add sub-query context to results

## Configuration

The search uses optimized parameters:

```python
VectorSearchConfig(
    k_vec=300,           # Vector search candidates
    k_fzy=300,           # Fuzzy search candidates  
    w_vec=0.85,          # Vector weight
    w_fzy=0.15,          # Fuzzy weight
    limit_docs=50,        # Maximum documents to return
    trigram_threshold=0.3, # Fuzzy matching threshold
    set_trgm_threshold_session=True
)
```

## Use Cases

### Medical Queries
- **Complex**: "What are the treatment options for diabetes type 2 in elderly patients with cardiovascular disease?"
- **Decomposed into**:
  - Diabetes type 2 treatment options (priority 1)
  - Elderly patient considerations (priority 2)
  - Cardiovascular comorbidity management (priority 2)
  - Medication safety in seniors (priority 3)

### Research Queries
- **Complex**: "Find studies about the effectiveness of immunotherapy in treating advanced melanoma with brain metastases"
- **Decomposed into**:
  - Immunotherapy effectiveness (priority 1)
  - Advanced melanoma treatment (priority 1)
  - Brain metastases management (priority 2)
  - Clinical trial outcomes (priority 3)

## Benefits

1. **Better Coverage**: Multiple search angles catch more relevant content
2. **Improved Relevance**: Focused sub-queries find more specific information
3. **Performance**: Parallel execution reduces total search time
4. **Transparency**: Users can see how their query was interpreted
5. **Flexibility**: Works with both chunk-level and document-level searches

## Error Handling

The system gracefully handles:
- Failed query decomposition
- Embedding generation errors
- Individual search failures
- Missing or malformed responses

Failed sub-queries are logged and skipped, ensuring the overall search continues.

## Monitoring

Each search provides detailed metadata:
- Number of sub-queries executed
- Total searches performed
- Search configuration used
- Performance metrics

This information helps optimize search parameters and troubleshoot issues.

## Future Enhancements

Potential improvements:
- **Dynamic Weighting**: Adjust vector/fuzzy weights based on query type
- **Query Expansion**: Add synonyms and related terms automatically
- **Result Clustering**: Group results by sub-query for better organization
- **Learning**: Adapt decomposition strategies based on user feedback
