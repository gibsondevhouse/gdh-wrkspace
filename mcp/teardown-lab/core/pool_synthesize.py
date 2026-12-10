"""Cross-repo pattern clustering and synthesis card generation.

Python 3.9+ stdlib compatible. Never embeds personal absolute paths.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from typing import Dict, List, Optional, Set, Tuple

from core.pool_index import (
    _flatten_str_or_list,
    _normalize_record,
    _utc_now_iso,
    pool_db_path,
    rebuild_pool,
)
from core.pool_search import _cosine_sim, _jaccard_sim, _tokenize_text, _unpack_vector
from core.schema import UNIT_TYPES
from core.workspace import Workspace, write_json


def _kebab_slug(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return cleaned[:48] or "shared-pattern"


def _extract_citations_for_member(raw: dict, slug: str, source_commit: str) -> List[dict]:
    raw_back = raw.get("back")
    back = raw_back if isinstance(raw_back, dict) else {}
    raw_cits_val = back.get("citations")
    raw_cits = raw_cits_val if isinstance(raw_cits_val, list) else []
    out: List[dict] = []
    for cit in raw_cits:
        if not isinstance(cit, dict):
            continue
        path = str(cit.get("path") or "").strip()
        if not path or path.startswith("("):
            continue
        entry = dict(cit)
        entry["source_repo"] = slug
        if not entry.get("commit") and source_commit:
            entry["commit"] = source_commit
        out.append(entry)
    if not out:
        fpath = str(raw.get("file") or "").strip()
        if fpath and not fpath.startswith("("):
            ls = raw.get("line_start", 1)
            le = raw.get("line_end", ls)
            out.append({
                "path": fpath,
                "lines": f"{ls}-{le}",
                "commit": source_commit,
                "source_repo": slug,
            })
    return out


def synthesize_cross_repo(
    ws: Workspace,
    *,
    min_repos: int = 2,
    min_sim: float = 0.72,
    write: bool = False,
) -> dict:
    """Cluster near-duplicate patterns across ``>= min_repos`` distinct slugs and emit merged synthesis cards."""
    db_path = pool_db_path(ws)
    if not db_path.is_file():
        rebuild_pool(ws, use_embeddings=False)

    conn = sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True)
    try:
        store_rows = conn.execute(
            """
            SELECT card_id, scope, slug, unit_type, source_commit, xrayed_at, payload_json
            FROM cards_store
            ORDER BY is_gold DESC, slug, card_id
            """
        ).fetchall()

        emb_map: Dict[Tuple[str, str, str], List[float]] = {}
        for card_id, scope, slug, dim, blob in conn.execute(
            "SELECT card_id, scope, slug, dim, vector FROM embeddings"
        ).fetchall():
            vec = _unpack_vector(blob, int(dim))
            if vec:
                emb_map[(str(card_id), str(scope), str(slug))] = vec
    finally:
        conn.close()

    items: List[dict] = []
    seen_per_repo_sig: Set[Tuple[str, str]] = set()
    for card_id, scope, slug, unit_type, source_commit, xrayed_at, payload_json in store_rows:
        try:
            raw = json.loads(payload_json)
        except json.JSONDecodeError:
            continue
        sig = str(raw.get("signature_hash") or card_id)
        if (slug, sig) in seen_per_repo_sig:
            continue
        seen_per_repo_sig.add((slug, sig))
        rec = _normalize_record(raw, scope=scope, default_slug=slug)
        if rec is None:
            continue
        title_tokens = _tokenize_text(rec["title"])
        sig_tokens = _tokenize_text(str(raw.get("signature_hash") or "")) | _tokenize_text(
            _flatten_str_or_list(raw.get("tokens"))
        )
        items.append(
            {
                "card_id": card_id,
                "scope": scope,
                "slug": slug,
                "unit_type": unit_type if unit_type in UNIT_TYPES else "invariant",
                "source_commit": source_commit or "",
                "xrayed_at": xrayed_at or "",
                "net_score": rec["net_score"],
                "title": rec["title"],
                "tokens": _tokenize_text(rec["embed_text"]),
                "bucket_tokens": title_tokens | sig_tokens,
                "vector": emb_map.get((card_id, scope, slug)),
                "raw": raw,
            }
        )

    n = len(items)
    # 1. Bucket by rare signature/title tokens to avoid full O(n^2) pairwise checks
    df: Dict[str, int] = {}
    for it in items:
        for tok in it["bucket_tokens"]:
            df[tok] = df.get(tok, 0) + 1

    max_df = max(3, int(0.4 * n)) if n >= 10 else n + 1
    buckets: Dict[str, List[int]] = {}
    for idx, it in enumerate(items):
        rare = [tok for tok in it["bucket_tokens"] if df.get(tok, 0) <= max_df]
        if not rare:
            rare = list(it["bucket_tokens"])
        for tok in rare:
            buckets.setdefault(tok, []).append(idx)

    candidate_pairs: Set[Tuple[int, int]] = set()
    for idxs in buckets.values():
        if len(idxs) < 2:
            continue
        for pos_a in range(len(idxs)):
            ia = idxs[pos_a]
            for pos_b in range(pos_a + 1, len(idxs)):
                ib = idxs[pos_b]
                if items[ia]["slug"] == items[ib]["slug"]:
                    continue
                pair = (ia, ib) if ia < ib else (ib, ia)
                candidate_pairs.add(pair)

    adj: List[List[Tuple[int, float]]] = [[] for _ in range(n)]
    for i, j in candidate_pairs:
        jacc = _jaccard_sim(items[i]["tokens"], items[j]["tokens"])
        vi = items[i]["vector"]
        vj = items[j]["vector"]
        if vi is not None and vj is not None and len(vi) == len(vj):
            cos = _cosine_sim(vi, vj)
            sim = max(cos, jacc)
        else:
            sim = jacc
        if sim >= min_sim:
            adj[i].append((j, sim))
            adj[j].append((i, sim))

    # 2. Pick highest-net_score card as cluster anchor (star-clustering prevents single-link chaining)
    order = sorted(
        range(n),
        key=lambda idx: (
            -items[idx]["net_score"],
            0 if items[idx]["scope"] == "gold" else 1,
            items[idx]["slug"],
            items[idx]["card_id"],
        ),
    )
    assigned = [False] * n
    raw_clusters: List[Tuple[List[int], float]] = []
    for anchor in order:
        if assigned[anchor] or not adj[anchor]:
            continue
        neighbors = [(nxt, sim) for nxt, sim in adj[anchor] if not assigned[nxt]]
        if not neighbors:
            continue
        comp = [anchor] + [nxt for nxt, _ in neighbors]
        distinct_slugs = {items[idx]["slug"] for idx in comp}
        if len(distinct_slugs) < min_repos:
            continue
        max_edge = max(sim for _, sim in neighbors)
        for idx in comp:
            assigned[idx] = True
        raw_clusters.append((comp, max_edge))

    raw_clusters.sort(
        key=lambda c: (
            -len({items[idx]["slug"] for idx in c[0]}),
            -items[c[0][0]]["net_score"],
            -c[1],
            items[c[0][0]]["title"],
        )
    )

    now_iso = _utc_now_iso()
    proposals: List[dict] = []
    synth_cards: List[dict] = []
    for idx, (comp, max_edge) in enumerate(raw_clusters, 1):
        members = [items[k] for k in comp]
        sorted_slugs = sorted({m["slug"] for m in members})
        rep = members[0]
        unit_type = rep["unit_type"] if rep["unit_type"] in UNIT_TYPES else "invariant"
        synthesized_from = [m["card_id"] for m in members]

        synth_seed = "|".join(sorted(f"{m['slug']}:{m['card_id']}" for m in members))
        hash12 = hashlib.sha256(synth_seed.encode("utf-8")).hexdigest()[:12]
        synth_card_id = f"card-synth-{hash12}"

        rep_raw = rep["raw"]
        rep_front = dict(rep_raw.get("front")) if isinstance(rep_raw.get("front"), dict) else {}
        rep_back = dict(rep_raw.get("back")) if isinstance(rep_raw.get("back"), dict) else {}

        combined_citations: List[dict] = []
        seen_cit_keys: Set[Tuple[str, str]] = set()
        combined_rules: List[str] = []
        seen_rules: Set[str] = set()
        for m in members:
            for cit in _extract_citations_for_member(m["raw"], m["slug"], m["source_commit"]):
                ck = (str(cit.get("source_repo") or m["slug"]), str(cit.get("path") or ""))
                if ck not in seen_cit_keys:
                    seen_cit_keys.add(ck)
                    combined_citations.append(cit)
            m_back = m["raw"].get("back") if isinstance(m["raw"].get("back"), dict) else {}
            for rule in m_back.get("implementation_rules") or []:
                r_str = str(rule).strip()
                if r_str and r_str not in seen_rules:
                    seen_rules.add(r_str)
                    combined_rules.append(r_str)

        synth_card = {
            "card_id": synth_card_id,
            "slug": "_synthesis",
            "unit_type": unit_type,
            "source_commit": rep["source_commit"],
            "xrayed_at": now_iso,
            "synthesized_from": synthesized_from,
            "source_repos": sorted_slugs,
            "front": {
                "title": str(rep_front.get("title") or rep["title"]),
                "what_it_solves": str(rep_front.get("what_it_solves") or rep_raw.get("why") or rep["title"]),
                "what_breaks_without_it": str(rep_front.get("what_breaks_without_it") or "Cross-repo invariant violation."),
                "when_to_ask_for_it": str(rep_front.get("when_to_ask_for_it") or f"When implementing {rep['title']}."),
                "ask_your_agent_prompt": str(rep_front.get("ask_your_agent_prompt") or f"Apply {rep['title']}."),
            },
            "back": {
                "technical_summary": str(rep_back.get("technical_summary") or rep["title"]),
                "implementation_rules": combined_rules or [rep["title"]],
                "citations": combined_citations,
                "verify": rep_back.get("verify") or {"command": "extracted_unexecuted", "cases": []},
            },
            "provenance": {
                "source_repo": "_synthesis",
                "source_repos": sorted_slugs,
                "source_commit": rep["source_commit"],
                "xrayed_at": now_iso,
            },
            "score": {
                "net_score": round(max(m["net_score"] for m in members), 4),
            },
        }
        synth_cards.append(synth_card)

        proposals.append(
            {
                "proposal_id": f"syn-{idx:03d}",
                "card_id": synth_card_id,
                "title": rep["title"],
                "unit_type": unit_type,
                "repos": sorted_slugs,
                "repo_count": len(sorted_slugs),
                "max_similarity": round(max_edge, 4),
                "synthesized_from": synthesized_from,
                "suggested_target": f"gdh-wrkspace/agentkit/{unit_type}s/{_kebab_slug(rep['title'])}",
                "members": [
                    {
                        "card_id": m["card_id"],
                        "slug": m["slug"],
                        "scope": m["scope"],
                        "unit_type": m["unit_type"],
                        "source_commit": m["source_commit"],
                        "net_score": m["net_score"],
                    }
                    for m in members
                ],
            }
        )

    written_path: Optional[str] = None
    written_cards: List[str] = []
    if write:
        synth_dir = ws.repos_dir / "_synthesis"
        cards_out_dir = synth_dir / "cards"
        for scard in synth_cards:
            cpath = cards_out_dir / f"{scard['card_id']}.json"
            write_json(cpath, scard)
            written_cards.append(str(cpath))

        out_path = synth_dir / "proposals.json"
        write_json(
            out_path,
            {
                "generated_at": now_iso,
                "min_repos": min_repos,
                "min_sim": min_sim,
                "cluster_count": len(proposals),
                "proposals": proposals,
            },
        )
        written_path = str(out_path)

    return {
        "status": "ok",
        "min_repos": min_repos,
        "min_sim": min_sim,
        "cluster_count": len(proposals),
        "proposals": proposals,
        "cards": synth_cards,
        "written_path": written_path,
        "written_cards": written_cards,
    }
