"""SQLite pool indexing, record collection, and optional fastembed embeddings.

Python 3.9+ stdlib compatible with optional ``fastembed`` acceleration.
Never embeds personal absolute paths.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sqlite3
import struct
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from core.schema import card_id_for_signature
from core.workspace import Workspace

EMBED_MODEL_NAME = "BAAI/bge-small-en-v1.5"
DEFAULT_EMBED_DIM = 384

_EMBEDDING_MODELS: Dict[str, object] = {}

_STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "do", "does", "for",
    "from", "how", "in", "into", "is", "it", "its", "keep", "make", "my",
    "of", "on", "or", "prevent", "stop", "that", "the", "this", "to", "use",
    "using", "when", "with", "without", "your",
})

_SYN_FRAME = ("stream", "batch", "coalesce", "frame", "debounce")
_SYN_FRAME_THROTTLE = _SYN_FRAME + ("throttle",)
_SYN_GUARD = ("elicit", "approval", "guard", "destructive", "pretooluse")
_SYN_STORE = ("sqlite", "session", "persistence", "local", "storage")
_SYN_RATE = ("ratelimit", "throttle", "quota", "backoff")
_SYN_INJECT = ("sanitize", "escape", "validate", "prompt_injection")

SYNONYM_MAP: Dict[str, Tuple[str, ...]] = {
    "flicker": _SYN_FRAME, "flickering": _SYN_FRAME, "jitter": _SYN_FRAME, "stutter": _SYN_FRAME,
    "lag": _SYN_FRAME_THROTTLE, "lagging": _SYN_FRAME_THROTTLE,
    "delete": _SYN_GUARD, "deleting": _SYN_GUARD, "permission": _SYN_GUARD,
    "approve": _SYN_GUARD, "approval": _SYN_GUARD, "confirm": _SYN_GUARD, "destructive": _SYN_GUARD,
    "save": _SYN_STORE, "saving": _SYN_STORE, "persist": _SYN_STORE,
    "history": ("sqlite", "session", "persistence", "local", "version"),
    "offline": ("sqlite", "session", "persistence", "local", "fallback"),
    "rate": _SYN_RATE, "spam": _SYN_RATE, "flood": _SYN_RATE, "limit": ("ratelimit", "throttle", "quota"),
    "secret": ("redact", "sanitize", "credential", "env", "keychain"),
    "leak": ("redact", "sanitize", "credential", "secret"),
    "token": ("auth", "credential", "timingsafe", "secret"),
    "crash": ("retry", "timeout", "backoff", "fallback", "error"),
    "hang": ("timeout", "cancel", "abort", "retry"),
    "inject": _SYN_INJECT, "injection": _SYN_INJECT,
}

_TOKEN_RE = re.compile(r"[a-z0-9_]+")
_EmbedFn = Callable[[Sequence[str]], Iterable[Sequence[float]]]
_POOL_ERRORS = (ImportError, OSError, ValueError, RuntimeError, sqlite3.Error)


def pool_db_path(ws: Workspace) -> Path:
    """Return the derived SQLite pool path under ``_sandbox/pool.sqlite``."""
    return ws.sandbox_dir / "pool.sqlite"


def is_fastembed_available() -> bool:
    """Return True if ``fastembed.TextEmbedding`` is importable."""
    try:
        from fastembed import TextEmbedding  # type: ignore  # noqa: F401
        return True
    except _POOL_ERRORS:
        return False


def _get_embedding_model(
    model_name: str = EMBED_MODEL_NAME,
    *,
    local_only: bool = False,
) -> Optional[object]:
    """Return a cached TextEmbedding instance, avoiding downloads when ``local_only=True``."""
    cached = _EMBEDDING_MODELS.get(model_name)
    if cached is not None:
        return cached
    if not is_fastembed_available():
        return None
    try:
        from fastembed import TextEmbedding  # type: ignore

        try:
            model = TextEmbedding(model_name=model_name, local_files_only=True)
        except _POOL_ERRORS:
            if local_only:
                return None
            model = TextEmbedding(model_name=model_name)
        _EMBEDDING_MODELS[model_name] = model
        return model
    except _POOL_ERRORS:
        return None


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _normalize_vector(vec: Sequence[float]) -> List[float]:
    floats = [float(x) for x in vec]
    norm = math.sqrt(sum(x * x for x in floats))
    if norm <= 0.0:
        return floats
    return [x / norm for x in floats]


def _pack_vector(vec: Sequence[float]) -> bytes:
    return struct.pack(f"<{len(vec)}f", *vec)


def _flatten_str_or_list(value: object) -> str:
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, list):
        parts = [_flatten_str_or_list(item) for item in value]
        return " ".join(p for p in parts if p)
    if isinstance(value, dict):
        parts = [_flatten_str_or_list(v) for v in value.values()]
        return " ".join(p for p in parts if p)
    return ""


def _join_nonempty(*parts: object) -> str:
    return " ".join(_flatten_str_or_list(p) if not isinstance(p, str) else p.strip() for p in parts if (p.strip() if isinstance(p, str) else _flatten_str_or_list(p)))


def _compute_content_hash(unit_type: str, title: str, front_text: str, back_text: str, tags: str) -> str:
    return hashlib.sha256(f"{unit_type}\n{title}\n{front_text}\n{back_text}\n{tags}".encode("utf-8")).hexdigest()[:16]


def _normalize_record(raw: dict, *, scope: str, default_slug: str) -> Optional[dict]:
    if not isinstance(raw, dict):
        return None
    sig = str(raw.get("signature_hash") or "").strip()
    raw_cid = str(raw.get("card_id") or "").strip()
    card_id = raw_cid or (card_id_for_signature(sig) if sig else str(raw.get("id") or "").strip())
    if not card_id:
        return None

    slug = str(raw.get("slug") or raw.get("source_repo") or default_slug).strip()
    unit_type = str(raw.get("unit_type") or raw.get("usual_unit_type") or "invariant").strip()
    raw_prov = raw.get("provenance")
    prov: Dict[str, Any] = raw_prov if isinstance(raw_prov, dict) else {}
    raw_score = raw.get("score")
    score_obj: Dict[str, Any] = raw_score if isinstance(raw_score, dict) else {}
    try:
        net_score = float(score_obj.get("net_score", raw.get("net_score", 0.0)) or 0.0)
    except (TypeError, ValueError):
        net_score = 0.0

    raw_front = raw.get("front")
    front: Dict[str, Any] = raw_front if isinstance(raw_front, dict) else {}
    raw_back = raw.get("back")
    back: Dict[str, Any] = raw_back if isinstance(raw_back, dict) else {}
    if front or back:
        title = str(front.get("title") or raw.get("title") or card_id).strip()
        front_text = _join_nonempty(title, front.get("what_it_solves"), front.get("what_breaks_without_it"), front.get("when_to_ask_for_it"), front.get("ask_your_agent_prompt"))
        back_text = _join_nonempty(back.get("technical_summary"), back.get("implementation_rules"), back.get("verify"), raw.get("file"), raw.get("symbol"))
        tags = _join_nonempty(unit_type, slug, raw.get("tags"), raw.get("tokens"))
    else:
        family, kind, symbol = str(raw.get("family") or "").strip(), str(raw.get("kind") or "").strip(), str(raw.get("symbol") or "").strip()
        title = " ".join(p for p in (f"{family}:{kind}".strip(":"), symbol) if p) or card_id
        front_text = _join_nonempty(title, str(raw.get("why") or ""))
        back_text = _join_nonempty(str(raw.get("snippet") or ""), str(raw.get("file") or ""), symbol, raw.get("tokens"))
        tags = _join_nonempty(family, kind, unit_type, slug, raw.get("tokens"))

    return {
        "card_id": card_id, "scope": scope, "is_gold": 1 if scope == "gold" else 0, "slug": slug,
        "unit_type": unit_type,
        "source_commit": str(raw.get("source_commit") or prov.get("source_commit") or "").strip(),
        "xrayed_at": str(raw.get("xrayed_at") or prov.get("xrayed_at") or "").strip(),
        "net_score": net_score,
        "content_hash": _compute_content_hash(unit_type, title, front_text, back_text, tags),
        "title": title, "front_text": front_text, "back_text": back_text, "tags": tags,
        "embed_text": "\n".join(p for p in (title, front_text, back_text, tags) if p),
        "payload_json": json.dumps(raw, ensure_ascii=False),
    }


def _collect_jsonl_archive(
    jsonl_path: Path,
    slug: str,
    gold_card_ids: Set[str],
    seen_keys: Set[Tuple[str, str, str]],
    records: List[dict],
) -> int:
    added = 0
    for line in jsonl_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            raw = json.loads(line)
        except json.JSONDecodeError:
            continue
        rec = _normalize_record(raw, scope="archive", default_slug=slug)
        if rec is None or rec["card_id"] in gold_card_ids:
            continue
        key = (rec["card_id"], rec["scope"], rec["slug"])
        if key not in seen_keys:
            seen_keys.add(key)
            records.append(rec)
            added += 1
    return added


def _collect_pool_records(ws: Workspace) -> Tuple[List[dict], int, int]:
    """Collect Gold Shelf and Back-Archive records, deduplicating Gold card_ids out of Archive."""
    records: List[dict] = []
    seen_keys: Set[Tuple[str, str, str]] = set()
    gold_card_ids: Set[str] = set()
    gold_count = 0
    archive_count = 0
    archived_slugs: Set[str] = set()

    if ws.repos_dir.is_dir():
        repo_dirs = [d for d in sorted(ws.repos_dir.iterdir()) if d.is_dir() and not d.name.startswith(("_", "."))]
        for repo_dir in repo_dirs:
            cards_dir = repo_dir / "cards"
            if not cards_dir.is_dir():
                continue
            for card_path in sorted(cards_dir.glob("*.json")):
                try:
                    raw = json.loads(card_path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    continue
                rec = _normalize_record(raw, scope="gold", default_slug=repo_dir.name)
                if rec is None:
                    continue
                key = (rec["card_id"], rec["scope"], rec["slug"])
                if key not in seen_keys:
                    seen_keys.add(key)
                    gold_card_ids.add(rec["card_id"])
                    records.append(rec)
                    gold_count += 1

        for repo_dir in repo_dirs:
            arch_path = repo_dir / "archive" / "cards.jsonl"
            if arch_path.is_file():
                archived_slugs.add(repo_dir.name)
                archive_count += _collect_jsonl_archive(arch_path, repo_dir.name, gold_card_ids, seen_keys, records)

    if ws.mine_dir.is_dir():
        for mine_dir in sorted(ws.mine_dir.iterdir()):
            if not mine_dir.is_dir() or mine_dir.name.startswith(("_", ".")) or mine_dir.name in archived_slugs:
                continue
            cand_path = mine_dir / "candidates.jsonl"
            if cand_path.is_file():
                archive_count += _collect_jsonl_archive(cand_path, mine_dir.name, gold_card_ids, seen_keys, records)

    return records, gold_count, archive_count


_collect_records = _collect_pool_records


def _compute_embeddings(
    texts: Sequence[str],
    *,
    use_embeddings: bool,
    embed_fn: Optional[_EmbedFn],
    local_only: bool = False,
) -> Tuple[List[List[float]], str, str]:
    """Return ``(vectors, mode, model_name)``."""
    if not use_embeddings:
        return [], "fts5_only", EMBED_MODEL_NAME
    if not texts:
        if embed_fn is not None or _get_embedding_model(EMBED_MODEL_NAME, local_only=local_only) is not None:
            return [], "hybrid", EMBED_MODEL_NAME
        return [], "fts5_only", EMBED_MODEL_NAME

    if embed_fn is not None:
        try:
            vecs = [_normalize_vector(v) for v in embed_fn(texts)]
            if len(vecs) == len(texts) and vecs and len(vecs[0]) > 0:
                return vecs, "hybrid", EMBED_MODEL_NAME
        except _POOL_ERRORS:
            return [], "fts5_only", EMBED_MODEL_NAME
        return [], "fts5_only", EMBED_MODEL_NAME

    model = _get_embedding_model(EMBED_MODEL_NAME, local_only=local_only)
    embed_method = getattr(model, "embed", None) if model is not None else None
    if embed_method is None:
        return [], "fts5_only", EMBED_MODEL_NAME
    try:
        vecs = [_normalize_vector(v) for v in embed_method(list(texts))]
        if len(vecs) == len(texts) and vecs and len(vecs[0]) > 0:
            return vecs, "hybrid", EMBED_MODEL_NAME
    except _POOL_ERRORS:
        return [], "fts5_only", EMBED_MODEL_NAME
    return [], "fts5_only", EMBED_MODEL_NAME


def _create_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS cards_store (
          card_id TEXT NOT NULL, scope TEXT NOT NULL, slug TEXT NOT NULL,
          is_gold INTEGER NOT NULL DEFAULT 0, unit_type TEXT NOT NULL,
          source_commit TEXT, xrayed_at TEXT, content_hash TEXT NOT NULL DEFAULT '',
          payload_json TEXT NOT NULL, PRIMARY KEY (card_id, scope, slug)
        );
        CREATE VIRTUAL TABLE IF NOT EXISTS cards_fts USING fts5(
          card_id UNINDEXED, slug UNINDEXED, unit_type, title, front_text, back_text, tags,
          tokenize = 'porter unicode61'
        );
        CREATE VIRTUAL TABLE IF NOT EXISTS archive_fts USING fts5(
          card_id UNINDEXED, slug UNINDEXED, unit_type, title, front_text, back_text, tags,
          tokenize = 'porter unicode61'
        );
        CREATE TABLE IF NOT EXISTS embeddings (
          card_id TEXT NOT NULL, scope TEXT NOT NULL, slug TEXT NOT NULL,
          content_hash TEXT NOT NULL DEFAULT '', model TEXT NOT NULL, dim INTEGER NOT NULL,
          vector BLOB NOT NULL, vector_json TEXT NOT NULL DEFAULT '[]',
          PRIMARY KEY (card_id, scope, slug)
        );
        CREATE INDEX IF NOT EXISTS idx_embeddings_scope_slug ON embeddings(scope, slug);
        CREATE INDEX IF NOT EXISTS idx_cards_store_scope_slug ON cards_store(scope, slug);
        CREATE INDEX IF NOT EXISTS idx_cards_store_card_id ON cards_store(card_id);
        """
    )


def _load_existing_embeddings(db_path: Path) -> Dict[Tuple[str, str], List[float]]:
    """Read existing ``(card_id, content_hash) -> vector`` from current pool.sqlite."""
    if not db_path.is_file():
        return {}
    cached: Dict[Tuple[str, str], List[float]] = {}
    try:
        conn = sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True)
    except sqlite3.Error:
        return {}
    try:
        rows = conn.execute("SELECT card_id, content_hash, model, dim, vector_json FROM embeddings").fetchall()
        for card_id, content_hash, model, dim, vector_json in rows:
            if not content_hash or model != EMBED_MODEL_NAME:
                continue
            try:
                vec = json.loads(vector_json)
            except (TypeError, json.JSONDecodeError):
                continue
            if isinstance(vec, list) and len(vec) == int(dim) and len(vec) > 0:
                cached[(str(card_id), str(content_hash))] = [float(x) for x in vec]
    except sqlite3.Error:
        return {}
    finally:
        conn.close()
    return cached


def rebuild_pool(ws: Workspace, *, use_embeddings: bool = True, embed_fn: Optional[_EmbedFn] = None) -> dict:
    """Atomically and incrementally rebuild ``_sandbox/pool.sqlite`` from Gold Shelf and Back-Archive."""
    db_path = pool_db_path(ws)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    records, gold_count, archive_count = _collect_pool_records(ws)
    existing_vecs = _load_existing_embeddings(db_path) if use_embeddings else {}

    vectors_by_idx: List[Optional[List[float]]] = [
        existing_vecs.get((rec["card_id"], rec["content_hash"])) if use_embeddings else None
        for rec in records
    ]
    missing_indices = [i for i, v in enumerate(vectors_by_idx) if v is None] if use_embeddings else []
    reused_count = sum(1 for v in vectors_by_idx if v is not None)
    computed_count, mode, model_name = 0, "fts5_only", EMBED_MODEL_NAME

    if use_embeddings:
        if missing_indices or not records:
            missing_texts = [records[i]["embed_text"] for i in missing_indices]
            new_vecs, mode, model_name = _compute_embeddings(missing_texts, use_embeddings=True, embed_fn=embed_fn, local_only=False)
            if missing_indices and mode == "hybrid" and len(new_vecs) == len(missing_indices):
                for idx, vec in zip(missing_indices, new_vecs):
                    vectors_by_idx[idx] = vec
                computed_count = len(missing_indices)
            elif missing_indices:
                vectors_by_idx, reused_count, mode = [None] * len(records), 0, "fts5_only"
        else:
            mode = "hybrid"

    final_vectors = [v for v in vectors_by_idx if v is not None]
    has_all_vectors = bool(records) and len(final_vectors) == len(records)
    dim = len(final_vectors[0]) if final_vectors else DEFAULT_EMBED_DIM

    fd, tmp_name = tempfile.mkstemp(prefix="pool.", suffix=".sqlite.tmp", dir=str(db_path.parent))
    os.close(fd)
    tmp_path = Path(tmp_name)

    try:
        conn = sqlite3.connect(str(tmp_path))
        try:
            _create_schema(conn)
            for rec in records:
                conn.execute(
                    "INSERT INTO cards_store (card_id, scope, slug, is_gold, unit_type, source_commit, xrayed_at, content_hash, payload_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (rec["card_id"], rec["scope"], rec["slug"], rec["is_gold"], rec["unit_type"], rec["source_commit"], rec["xrayed_at"], rec["content_hash"], rec["payload_json"]),
                )
                target_fts = "cards_fts" if rec["scope"] == "gold" else "archive_fts"
                conn.execute(
                    f"INSERT INTO {target_fts} (card_id, slug, unit_type, title, front_text, back_text, tags) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (rec["card_id"], rec["slug"], rec["unit_type"], rec["title"], rec["front_text"], rec["back_text"], rec["tags"]),
                )
            embedded_count = 0
            if has_all_vectors:
                for rec, vec_opt in zip(records, vectors_by_idx):
                    if vec_opt is None:
                        continue
                    conn.execute(
                        "INSERT INTO embeddings (card_id, scope, slug, content_hash, model, dim, vector, vector_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (rec["card_id"], rec["scope"], rec["slug"], rec["content_hash"], model_name, len(vec_opt), _pack_vector(vec_opt), json.dumps(vec_opt)),
                    )
                    embedded_count += 1
            conn.executemany(
                "INSERT INTO meta (key, value) VALUES (?, ?)",
                [
                    ("mode", mode), ("model", model_name), ("dim", str(dim)),
                    ("gold_count", str(gold_count)), ("archive_count", str(archive_count)),
                    ("embedded_count", str(embedded_count)), ("reused_embeddings", str(reused_count)),
                    ("computed_embeddings", str(computed_count)), ("rebuilt_at", _utc_now_iso()),
                ],
            )
            conn.commit()
        finally:
            conn.close()
        os.replace(str(tmp_path), str(db_path))
    except _POOL_ERRORS:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise

    return {
        "status": "ok", "db_path": str(db_path), "mode": mode, "model": model_name,
        "dim": dim, "gold_count": gold_count, "archive_count": archive_count,
        "embedded_count": embedded_count, "reused_embeddings": reused_count, "computed_embeddings": computed_count,
    }
