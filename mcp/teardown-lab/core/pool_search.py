"""Read-only FTS5 + optional vector RRF search over the SQLite pool.

Python 3.9+ stdlib compatible with optional ``fastembed`` acceleration.
Never embeds personal absolute paths.
"""
from __future__ import annotations

import json
import math
import sqlite3
import struct
from typing import Dict, List, Optional, Sequence, Set, Tuple

from core.pool_index import (
    SYNONYM_MAP,
    _STOPWORDS,
    _TOKEN_RE,
    _EmbedFn,
    _compute_embeddings,
    _normalize_record,
    pool_db_path,
)
from core.workspace import Workspace

RRF_K = 60
MIN_VECTOR_COSINE = 0.62


def _unpack_vector(blob: bytes, dim: int) -> List[float]:
    if dim <= 0 or len(blob) != dim * 4:
        return []
    return list(struct.unpack(f"<{dim}f", blob))


def _cosine_sim(a: Sequence[float], b: Sequence[float]) -> float:
    if not a or len(a) != len(b):
        return 0.0
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    if na <= 0.0 or nb <= 0.0:
        return 0.0
    return sum(x * y for x, y in zip(a, b)) / (na * nb)


def _tokenize_text(text: str) -> Set[str]:
    return {
        tok
        for tok in _TOKEN_RE.findall(text.lower())
        if len(tok) > 1 and tok not in _STOPWORDS
    }


def _jaccard_sim(a: Set[str], b: Set[str]) -> float:
    if not a or not b:
        return 0.0
    union = len(a | b)
    return (len(a & b) / union) if union else 0.0


def expand_query_tokens(query: str) -> List[str]:
    """Tokenize and expand a plain-English query using ``SYNONYM_MAP``."""
    raw_tokens = _TOKEN_RE.findall(query.lower())
    expanded: List[str] = []
    seen: Set[str] = set()
    for tok in raw_tokens:
        if len(tok) <= 1 or tok in _STOPWORDS:
            continue
        if tok not in seen:
            seen.add(tok)
            expanded.append(tok)
        for syn in SYNONYM_MAP.get(tok, ()):
            for sub in _TOKEN_RE.findall(syn.lower()):
                if sub and sub not in seen:
                    seen.add(sub)
                    expanded.append(sub)
    return expanded


def _build_fts_or_query(tokens: Sequence[str]) -> str:
    safe = [t for t in tokens if _TOKEN_RE.fullmatch(t)]
    if not safe:
        return ""
    return " OR ".join(f'"{t}"' for t in safe)


def _fts_search(
    conn: sqlite3.Connection,
    *,
    fts_query: str,
    scope: str,
    slug: Optional[str],
    unit_type: Optional[str],
) -> Dict[Tuple[str, str, str], int]:
    if not fts_query:
        return {}

    scopes = ("gold", "archive") if scope == "all" else (scope,)
    ranked: List[Tuple[float, Tuple[str, str, str]]] = []

    for sc in scopes:
        table = "cards_fts" if sc == "gold" else "archive_fts"
        where_parts = [f"{table} MATCH ?"]
        params: List[object] = [fts_query]
        if slug:
            where_parts.append("slug = ?")
            params.append(slug)
        if unit_type:
            where_parts.append("unit_type = ?")
            params.append(unit_type)
        sql = (
            f"SELECT card_id, slug, bm25({table}, 0.0, 0.0, 1.5, 5.0, 2.5, 1.0, 2.0) AS score "
            f"FROM {table} WHERE {' AND '.join(where_parts)} "
            f"ORDER BY score ASC"
        )
        try:
            rows = conn.execute(sql, params).fetchall()
        except sqlite3.OperationalError:
            rows = []
        for card_id, row_slug, bm25_score in rows:
            ranked.append((float(bm25_score), (str(card_id), sc, str(row_slug))))

    ranked.sort(key=lambda item: (item[0], item[1]))
    ranks: Dict[Tuple[str, str, str], int] = {}
    for idx, (_, key) in enumerate(ranked, 1):
        ranks[key] = idx
    return ranks


def _vector_search(
    conn: sqlite3.Connection,
    *,
    query: str,
    scope: str,
    slug: Optional[str],
    unit_type: Optional[str],
    embed_fn: Optional[_EmbedFn],
) -> Tuple[Dict[Tuple[str, str, str], int], Dict[Tuple[str, str, str], float], bool]:
    scopes = ("gold", "archive") if scope == "all" else (scope,)
    placeholders = ",".join("?" for _ in scopes)
    where_parts = [f"e.scope IN ({placeholders})"]
    params: List[object] = list(scopes)
    if slug:
        where_parts.append("e.slug = ?")
        params.append(slug)
    if unit_type:
        where_parts.append("c.unit_type = ?")
        params.append(unit_type)

    sql = (
        "SELECT e.card_id, e.scope, e.slug, e.dim, e.vector "
        "FROM embeddings e "
        "JOIN cards_store c ON e.card_id = c.card_id AND e.scope = c.scope AND e.slug = c.slug "
        f"WHERE {' AND '.join(where_parts)}"
    )
    rows = conn.execute(sql, params).fetchall()
    if not rows:
        return {}, {}, False

    q_vecs, _, _ = _compute_embeddings(
        [query],
        use_embeddings=True,
        embed_fn=embed_fn,
        local_only=True,
    )
    if not q_vecs:
        return {}, {}, False
    q_vec = q_vecs[0]

    scored: List[Tuple[float, Tuple[str, str, str]]] = []
    for card_id, row_scope, row_slug, dim, blob in rows:
        vec = _unpack_vector(blob, int(dim))
        if not vec or len(vec) != len(q_vec):
            continue
        sim = _cosine_sim(q_vec, vec)
        if sim >= MIN_VECTOR_COSINE:
            scored.append((sim, (str(card_id), str(row_scope), str(row_slug))))

    scored.sort(key=lambda item: (-item[0], item[1]))
    ranks: Dict[Tuple[str, str, str], int] = {}
    sims: Dict[Tuple[str, str, str], float] = {}
    for idx, (sim, key) in enumerate(scored, 1):
        ranks[key] = idx
        sims[key] = sim
    return ranks, sims, True


def search_pool(
    ws: Workspace,
    query: str,
    *,
    scope: str = "gold",
    slug: Optional[str] = None,
    unit_type: Optional[str] = None,
    top_k: int = 10,
    offset: int = 0,
    compact: bool = False,
    use_embeddings: bool = True,
    embed_fn: Optional[_EmbedFn] = None,
) -> dict:
    """Strictly read-only search over Gold Shelf and/or Back-Archive using weighted FTS5 + optional vector RRF."""
    if scope not in ("gold", "archive", "all"):
        raise ValueError(f"Invalid scope: {scope!r} (expected 'gold', 'archive', or 'all')")

    safe_offset = max(0, int(offset))
    safe_top_k = max(1, int(top_k))

    db_path = pool_db_path(ws)
    if not db_path.is_file():
        return {
            "query": query,
            "scope": scope,
            "status": "pool_not_built",
            "error": "Search pool has not been built yet. Run `xray_repo` or `lab pool rebuild` first.",
            "mode": "none",
            "total_hits": 0,
            "offset": safe_offset,
            "results": [],
        }

    expanded = expand_query_tokens(query)
    fts_query = _build_fts_or_query(expanded)

    conn = sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True)
    try:
        fts_ranks = _fts_search(
            conn,
            fts_query=fts_query,
            scope=scope,
            slug=slug,
            unit_type=unit_type,
        )

        vec_ranks: Dict[Tuple[str, str, str], int] = {}
        vec_sims: Dict[Tuple[str, str, str], float] = {}
        used_vectors = False
        if use_embeddings:
            vec_ranks, vec_sims, used_vectors = _vector_search(
                conn,
                query=query,
                scope=scope,
                slug=slug,
                unit_type=unit_type,
                embed_fn=embed_fn,
            )

        all_keys = set(fts_ranks.keys()) | set(vec_ranks.keys())
        fused: List[Tuple[float, float, int, Tuple[str, str, str]]] = []
        for key in all_keys:
            r_fts = fts_ranks.get(key)
            r_vec = vec_ranks.get(key)
            rrf = (1.0 / (RRF_K + r_fts) if r_fts is not None else 0.0) + (
                1.0 / (RRF_K + r_vec) if r_vec is not None else 0.0
            )
            cos_sim = vec_sims.get(key, 0.0)
            is_gold = 1 if key[1] == "gold" else 0
            fused.append((rrf, cos_sim, is_gold, key))

        if scope == "all":
            by_card_id: Dict[str, Tuple[float, float, int, Tuple[str, str, str]]] = {}
            for item in fused:
                cid = item[3][0]
                prev = by_card_id.get(cid)
                if prev is None or (item[2], item[0], item[1]) > (prev[2], prev[0], prev[1]):
                    by_card_id[cid] = item
            fused = list(by_card_id.values())

        fused.sort(key=lambda item: (-item[0], -item[1], -item[2], item[3]))
        total_hits = len(fused)

        results: List[dict] = []
        for rrf, cos_sim, is_gold, key in fused[safe_offset : safe_offset + safe_top_k]:
            card_id, row_scope, row_slug = key
            row = conn.execute(
                """
                SELECT unit_type, source_commit, xrayed_at, payload_json
                FROM cards_store
                WHERE card_id = ? AND scope = ? AND slug = ?
                """,
                (card_id, row_scope, row_slug),
            ).fetchone()
            if row is None:
                continue
            r_unit_type, source_commit, xrayed_at, payload_json = row
            try:
                card_payload = json.loads(payload_json)
            except json.JSONDecodeError:
                card_payload = {}

            front = card_payload.get("front") if isinstance(card_payload.get("front"), dict) else {}
            score_obj = card_payload.get("score") if isinstance(card_payload.get("score"), dict) else {}
            item_out: dict = {
                "card_id": card_id,
                "scope": row_scope,
                "slug": row_slug,
                "is_gold": bool(is_gold),
                "unit_type": r_unit_type,
                "title": str(front.get("title") or card_payload.get("title") or card_payload.get("why") or card_id),
                "net_score": float(score_obj.get("net_score", card_payload.get("net_score", 0.0)) or 0.0),
                "source_commit": source_commit or "",
                "xrayed_at": xrayed_at or "",
                "rrf_score": round(rrf, 6),
                "fts_rank": fts_ranks.get(key),
                "vec_rank": vec_ranks.get(key),
                "cosine_sim": round(vec_sims[key], 4) if key in vec_sims else None,
            }
            if compact:
                if front.get("what_it_solves"):
                    item_out["what_it_solves"] = front.get("what_it_solves")
            else:
                item_out["card"] = card_payload
            results.append(item_out)
    finally:
        conn.close()

    return {
        "query": query,
        "expanded_tokens": expanded,
        "scope": scope,
        "status": "ok",
        "mode": "hybrid" if used_vectors else "fts5_only",
        "total_hits": total_hits,
        "offset": safe_offset,
        "results": results,
    }


def max_pool_similarity(
    ws: Workspace,
    text: str,
    *,
    embed_fn: Optional[_EmbedFn] = None,
) -> float:
    """Return maximum cosine (or token Jaccard fallback) similarity against pooled cards."""
    if not text or not text.strip():
        return 0.0
    db_path = pool_db_path(ws)
    if not db_path.is_file():
        return 0.0

    conn = sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True)
    try:
        emb_rows = conn.execute("SELECT dim, vector FROM embeddings").fetchall()
        if emb_rows:
            q_vecs, _, _ = _compute_embeddings(
                [text],
                use_embeddings=True,
                embed_fn=embed_fn,
                local_only=True,
            )
            if q_vecs:
                q_vec = q_vecs[0]
                best = 0.0
                for dim, blob in emb_rows:
                    vec = _unpack_vector(blob, int(dim))
                    if len(vec) == len(q_vec):
                        sim = _cosine_sim(q_vec, vec)
                        if sim > best:
                            best = sim
                return max(0.0, min(1.0, round(best, 4)))

        q_tokens = _tokenize_text(text)
        if not q_tokens:
            return 0.0
        best_j = 0.0
        for (payload_json,) in conn.execute("SELECT payload_json FROM cards_store").fetchall():
            try:
                raw = json.loads(payload_json)
            except json.JSONDecodeError:
                continue
            rec = _normalize_record(raw, scope="gold", default_slug="")
            if rec is None:
                continue
            sim = _jaccard_sim(q_tokens, _tokenize_text(rec["embed_text"]))
            if sim > best_j:
                best_j = sim
        return max(0.0, min(1.0, round(best_j, 4)))
    finally:
        conn.close()
