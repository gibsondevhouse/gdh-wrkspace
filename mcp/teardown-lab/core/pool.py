"""Hybrid SQLite FTS5 + optional fastembed search pool and cross-repo synthesis.

Facade re-exporting indexing (``core.pool_index``), search (``core.pool_search``),
and cross-repo synthesis (``core.pool_synthesize``).
"""
from __future__ import annotations

from core.pool_index import (
    DEFAULT_EMBED_DIM,
    EMBED_MODEL_NAME,
    SYNONYM_MAP,
    is_fastembed_available,
    pool_db_path,
    rebuild_pool,
)
from core.pool_search import (
    MIN_VECTOR_COSINE,
    RRF_K,
    expand_query_tokens,
    max_pool_similarity,
    search_pool,
)
from core.pool_synthesize import (
    synthesize_cross_repo,
)

__all__ = [
    "DEFAULT_EMBED_DIM",
    "EMBED_MODEL_NAME",
    "MIN_VECTOR_COSINE",
    "RRF_K",
    "SYNONYM_MAP",
    "expand_query_tokens",
    "is_fastembed_available",
    "max_pool_similarity",
    "pool_db_path",
    "rebuild_pool",
    "search_pool",
    "synthesize_cross_repo",
]
