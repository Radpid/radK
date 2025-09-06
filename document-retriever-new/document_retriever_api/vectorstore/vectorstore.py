# app/vectorstore.py
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Optional

from sqlalchemy import text
from document_retriever_api.db.session import SyncSessionLocal


@dataclass
class VectorSearchConfig:
    # Candidate pool sizes
    k_vec: int = 200
    k_fzy: int = 200

    # Fusion weights (only vector + trigram)
    w_vec: float = 0.9
    w_fzy: float = 0.1  # ignored if fuzzy disabled

    # How many documents to return
    limit_docs: int = 20

    # Trigram similarity threshold (0..1). Lower = fuzzier.
    trigram_threshold: float = 0.25

    # If True, set similarity threshold per-session for pg_trgm.
    set_trgm_threshold_session: bool = False


class VectorStore:
    """
    Postgres/ParadeDB-backed search over chunk embeddings (+ optional trigram fuzzy).
    - ANN on chunks.embedding via pgvector
    - optional fuzzy via pg_trgm similarity(content, :q)
    - filters by patient_id and/or subset of document_ids
    - aggregates to documents (best chunk score per document)
    """

    def __init__(self, config: Optional[VectorSearchConfig] = None):
        self.config = config or VectorSearchConfig()

    def search_docs(
        self,
        query_text: str,
        query_embedding: list[float],
        patient_id: Optional[str] = None,
        restrict_doc_ids: Optional[Iterable[int]] = None,
        use_fuzzy: bool = True,
        limit_docs: Optional[int] = None,
        k_vec: Optional[int] = None,
        k_fzy: Optional[int] = None,
        w_vec: Optional[float] = None,
        w_fzy: Optional[float] = None,
        trigram_threshold: Optional[float] = None,
    ) -> list[dict[str, Any]]:
        """
        Return top documents ranked by fused (vector [+ fuzzy]) scores.

        Parameters let you override config per-call.
        """
        cfg = self._override_config(
            limit_docs=limit_docs, k_vec=k_vec, k_fzy=k_fzy,
            w_vec=w_vec, w_fzy=w_fzy, trigram_threshold=trigram_threshold
        )

        where = ["TRUE"]
                # Ensure query_embedding is a list, not numpy array
        if hasattr(query_embedding, 'tolist'):
            query_embedding = query_embedding.tolist()
        params: dict[str, Any] = {
            "q": query_text,
            "q_embedding": query_embedding,
            "k_vec": cfg.k_vec,
            "k_fzy": cfg.k_fzy,
            "w_vec": cfg.w_vec,
            "w_fzy": cfg.w_fzy,
            "limit_docs": cfg.limit_docs,
            "trgm_thresh": cfg.trigram_threshold,
        }

        if patient_id:
            where.append("c.patient_id = :patient_id")
            params["patient_id"] = patient_id

        if restrict_doc_ids:
            where.append("c.document_id = ANY(:doc_ids)")
            params["doc_ids"] = list(restrict_doc_ids)

        where_sql = " AND ".join(where)

        # Build the SQL dynamically so we don’t pay for fuzzy when it’s off.
        vec_cte = f"""
        vec AS (
          SELECT c.id, c.document_id,
                 1 - (c.embedding <=> :q_embedding::vector(768)) AS vec_score
          FROM chunks c
          WHERE {where_sql}
          ORDER BY c.embedding <=> :q_embedding::vector(768)
          LIMIT :k_vec
        )
        """

        if use_fuzzy:
            fzy_cte = f"""
            fzy AS (
              SELECT c.id, c.document_id,
                     similarity(c.content, :q) AS fzy_score
              FROM chunks c
              WHERE {where_sql}
                AND similarity(c.content, :q) >= :trgm_thresh
              ORDER BY fzy_score DESC
              LIMIT :k_fzy
            ),
            """
            uni = """
            uni AS (
              SELECT id, document_id FROM vec
              UNION
              SELECT id, document_id FROM fzy
            ),
            scored AS (
              SELECT
                u.document_id,
                COALESCE(v.vec_score, 0)::float8 AS vec_score,
                COALESCE(f.fzy_score, 0)::float8 AS fzy_score,
                COALESCE(v.vec_score,0)::float8 * :w_vec
                + COALESCE(f.fzy_score,0)::float8 * :w_fzy AS hybrid_score
              FROM uni u
              LEFT JOIN vec v ON v.id = u.id
              LEFT JOIN fzy f ON f.id = u.id
            )
            """
            ctes = f"WITH {vec_cte}, {fzy_cte} {uni} "
        else:
            # Vector-only path: no UNION, no fuzzy weight
            uni = """
            scored AS (
              SELECT
                v.document_id,
                v.vec_score,
                v.vec_score AS hybrid_score
              FROM vec v
            )
            """
            ctes = f"WITH {vec_cte} {uni} "

        sql = ctes + """
        , doc_scores AS (
          SELECT
            document_id,
            MAX(hybrid_score) AS doc_score,
            MAX(vec_score)    AS best_vec_score
            -- best_fzy_score is implicit; only present when fuzzy is on
          FROM scored
          GROUP BY document_id
        )
        SELECT d.id   AS document_id,
               d.title,
               d.patient_id,
               d.date,
               d.document_metadata AS document_metadata,
               s.doc_score,
               s.best_vec_score
               -- If you want best_fzy_score when fuzzy is on, LEFT JOIN scored for max(fzy_score)
        FROM doc_scores s
        JOIN documents d ON d.id = s.document_id
        ORDER BY s.doc_score DESC
        LIMIT :limit_docs;
        """

        with SyncSessionLocal() as s:
            if self.config.set_trgm_threshold_session and use_fuzzy:
                s.execute(text(f"SET pg_trgm.similarity_threshold = {cfg.trigram_threshold}"))

            rows = s.execute(text(sql), params).mappings().all()
            return [dict(r) for r in rows]

    def search_chunks(
        self,
        query_text: str,
        query_embedding: list[float],
        patient_id: Optional[str] = None,
        restrict_doc_ids: Optional[Iterable[int]] = None,
        use_fuzzy: bool = True,
        k_vec: Optional[int] = None,
        k_fzy: Optional[int] = None,
        w_vec: Optional[float] = None,
        w_fzy: Optional[float] = None,
        trigram_threshold: Optional[float] = None,
        limit_chunks: int = 50,
    ) -> list[dict[str, Any]]:
        """
        Return top *chunks* directly (no doc aggregation), useful for
        snippet previews or downstream reranking.
        """
        cfg = self._override_config(
            k_vec=k_vec, k_fzy=k_fzy, w_vec=w_vec, w_fzy=w_fzy,
            trigram_threshold=trigram_threshold
        )

        where = ["TRUE"]
                # Ensure query_embedding is a list, not numpy array
        if hasattr(query_embedding, 'tolist'):
            query_embedding = query_embedding.tolist()
        params: dict[str, Any] = {
            "q": query_text,
            "q_embedding": query_embedding,
            "k_vec": cfg.k_vec,
            "k_fzy": cfg.k_fzy,
            "w_vec": cfg.w_vec,
            "w_fzy": cfg.w_fzy,
            "trgm_thresh": cfg.trigram_threshold,
            "limit_chunks": limit_chunks,
        }

        if patient_id:
            where.append("c.patient_id = :patient_id")
            params["patient_id"] = patient_id

        if restrict_doc_ids:
            where.append("c.document_id = ANY(:doc_ids)")
            params["doc_ids"] = list(restrict_doc_ids)

        where_sql = " AND ".join(where)

        vec_cte = f"""
        vec AS (
          SELECT c.id, c.document_id, c.patient_id, c.chunk_sequence_index, c.content,
                 1 - (c.embedding <=> :q_embedding::vector(768)) AS vec_score
          FROM chunks c
          WHERE {where_sql}
          ORDER BY c.embedding <=> :q_embedding::vector(768)
          LIMIT :k_vec
        )
        """

        if use_fuzzy:
            fzy_cte = f"""
            fzy AS (
              SELECT c.id, c.document_id, c.patient_id, c.chunk_sequence_index, c.content,
                     similarity(c.content, :q) AS fzy_score
              FROM chunks c
              WHERE {where_sql}
                AND similarity(c.content, :q) >= :trgm_thresh
              ORDER BY fzy_score DESC
              LIMIT :k_fzy
            ),
            """
            sql = f"""
            WITH {vec_cte}, {fzy_cte}
            uni AS (
              SELECT id, document_id, patient_id, chunk_sequence_index, content, vec_score, NULL::float8 AS fzy_score FROM vec
              UNION ALL
              SELECT id, document_id, patient_id, chunk_sequence_index, content, NULL::float8, fzy_score FROM fzy
            )
            SELECT
              u.id AS chunk_id,
              u.document_id,
              u.patient_id,
              u.chunk_sequence_index,
              u.content,
              COALESCE(u.vec_score,0)::float8 * :w_vec + COALESCE(u.fzy_score,0)::float8 * :w_fzy AS hybrid_score,
              u.vec_score,
              u.fzy_score
            FROM uni u
            ORDER BY hybrid_score DESC
            LIMIT :limit_chunks;
            """
        else:
            sql = f"""
            WITH {vec_cte}
            SELECT
              v.id    AS chunk_id,
              v.document_id,
              v.patient_id,
              v.chunk_sequence_index,
              v.content,
              v.vec_score AS hybrid_score,
              v.vec_score,
              NULL::float8 AS fzy_score
            FROM vec v
            ORDER BY v.vec_score DESC
            LIMIT :limit_chunks;
            """

        with SyncSessionLocal() as s:
            if self.config.set_trgm_threshold_session and use_fuzzy:
                s.execute(text(f"SET pg_trgm.similarity_threshold = {cfg.trigram_threshold}"))

            rows = s.execute(text(sql), params).mappings().all()
            return [dict(r) for r in rows]

    # ---------- helpers ----------

    def _override_config(
        self,
        *,
        limit_docs: Optional[int] = None,
        k_vec: Optional[int] = None,
        k_fzy: Optional[int] = None,
        w_vec: Optional[float] = None,
        w_fzy: Optional[float] = None,
        trigram_threshold: Optional[float] = None,
    ) -> VectorSearchConfig:
        cfg = VectorSearchConfig(**vars(self.config))
        if limit_docs is not None:
            cfg.limit_docs = limit_docs
        if k_vec is not None:
            cfg.k_vec = k_vec
        if k_fzy is not None:
            cfg.k_fzy = k_fzy
        if w_vec is not None:
            cfg.w_vec = w_vec
        if w_fzy is not None:
            cfg.w_fzy = w_fzy
        if trigram_threshold is not None:
            cfg.trigram_threshold = trigram_threshold
        return cfg
