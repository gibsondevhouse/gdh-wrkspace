"""Evidence ledger management, independent-citation verification, and git-show checks.

Standard library only (Python 3.9+). Never embeds personal absolute paths.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from core.schema import card_id_for_signature
from core.workspace import CitationGateError, repo_lock, write_jsonl

LEDGER_FILENAME = "ledger.jsonl"


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _is_valid_citation_path(path: object) -> bool:
    p = str(path or "").strip()
    return bool(p and not p.startswith("("))


def _parse_line_span(raw_lines: object) -> Optional[Tuple[int, int]]:
    if raw_lines is None:
        return None
    if isinstance(raw_lines, int):
        return (raw_lines, raw_lines) if raw_lines >= 1 else None
    if isinstance(raw_lines, (tuple, list)) and len(raw_lines) >= 1:
        try:
            start = int(raw_lines[0])
            end = int(raw_lines[1]) if len(raw_lines) > 1 else start
            return (min(start, end), max(start, end))
        except (TypeError, ValueError):
            return None
    text = str(raw_lines).strip()
    if not text:
        return None
    for sep in ("-", "\u2013"):
        if sep in text:
            parts = [p.strip() for p in text.split(sep, 1)]
            if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
                a, b = int(parts[0]), int(parts[1])
                return (min(a, b), max(a, b))
    if text.isdigit():
        val = int(text)
        return (val, val)
    return None


def _extract_span(citation: dict) -> Optional[Tuple[int, int]]:
    if "lines" in citation:
        span = _parse_line_span(citation.get("lines"))
        if span is not None:
            return span
    if "line_start" in citation:
        start = citation.get("line_start")
        end = citation.get("line_end", start)
        return _parse_line_span((start, end))
    if "line" in citation:
        return _parse_line_span(citation.get("line"))
    return None


def _citations_independent(a: dict, b: dict) -> bool:
    path_a = str(a.get("path") or "").strip()
    path_b = str(b.get("path") or "").strip()
    if path_a != path_b:
        return True

    commit_a = str(a.get("commit") or "").strip()
    commit_b = str(b.get("commit") or "").strip()
    if commit_a and commit_b and commit_a != commit_b:
        return True

    return False


def count_independent_citations(citations: List[dict]) -> int:
    """Count mutually independent citations.

    Two citations count as independent iff they reference:
    - distinct valid file paths, OR
    - distinct non-empty git commits.

    Pseudo-paths starting with '(' (e.g. '(repo)') and empty paths are rejected.
    """
    if not citations:
        return 0

    accepted: List[dict] = []
    for cit in citations:
        if not isinstance(cit, dict):
            continue
        path = str(cit.get("path") or "").strip()
        if not _is_valid_citation_path(path):
            continue
        if all(_citations_independent(cit, prev) for prev in accepted):
            accepted.append(cit)
    return len(accepted)


def verify_ledger_citations(
    citations: List[dict],
    min_citations: int = 2,
) -> Tuple[bool, str]:
    """Verify that citations meet the minimum independent-citation gate."""
    count = count_independent_citations(citations)
    if count >= min_citations:
        return True, f"ok ({count} independent citations)"
    return False, (
        f"insufficient independent citations: found {count}, required {min_citations}"
    )


def read_git_blob_lines(
    repo_path: Path,
    commit: str,
    rel_path: str,
    start_line: int,
    end_line: int,
) -> dict:
    """Read a line range from ``commit:rel_path`` using ``git show``."""
    rel_norm = str(rel_path or "").strip().replace("\\", "/")
    if not _is_valid_citation_path(rel_norm) or rel_norm.startswith("/") or ".." in Path(rel_norm).parts:
        raise CitationGateError(f"invalid citation path: {rel_path!r}")

    commit_s = str(commit or "").strip()
    if not commit_s:
        raise CitationGateError(f"missing commit for citation {rel_norm}")

    try:
        s = int(start_line)
        e = int(end_line)
    except (TypeError, ValueError) as exc:
        raise CitationGateError(f"invalid line range {start_line}-{end_line}") from exc
    if s < 1 or e < s:
        raise CitationGateError(f"invalid line range {s}-{e} for {rel_norm}")

    try:
        res = subprocess.run(
            ["git", "-C", str(repo_path), "show", f"{commit_s}:{rel_norm}"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise CitationGateError(f"git show failed for {commit_s}:{rel_norm}: {exc}") from exc

    if res.returncode != 0:
        err = res.stderr.strip() or f"exit {res.returncode}"
        raise CitationGateError(f"git show {commit_s}:{rel_norm} failed: {err}")

    all_lines = res.stdout.splitlines()
    total_lines = len(all_lines)
    if s > total_lines or e > total_lines:
        raise CitationGateError(
            f"line range {s}-{e} out of bounds for {rel_norm} (total_lines={total_lines})"
        )

    text = "\n".join(all_lines[s - 1 : e])
    sha256 = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return {
        "path": rel_norm,
        "commit": commit_s,
        "start_line": s,
        "end_line": e,
        "text": text,
        "total_lines": total_lines,
        "sha256": sha256,
    }


def verify_citations_at_commit(
    repo_path: Path,
    source_commit: str,
    citations: List[dict],
) -> dict:
    """Verify every citation against git history and enforce independence."""
    snippets: List[dict] = []
    errors: List[str] = []

    for cit in citations or []:
        if not isinstance(cit, dict):
            errors.append("citation entry must be a dict")
            continue
        rel_path = str(cit.get("path") or "").strip()
        if not _is_valid_citation_path(rel_path):
            errors.append(f"invalid citation path: {rel_path!r}")
            continue
        commit_s = str(cit.get("commit") or source_commit or "").strip()
        span = _extract_span(cit) or (1, 1)
        try:
            blob = read_git_blob_lines(repo_path, commit_s, rel_path, span[0], span[1])
            snippets.append(blob)
        except CitationGateError as exc:
            errors.append(str(exc))

    verified_cits = [
        {"path": s["path"], "commit": s["commit"], "lines": f"{s['start_line']}-{s['end_line']}"}
        for s in snippets
    ]
    indep_count = count_independent_citations(verified_cits)
    if not errors and indep_count < 2:
        errors.append(
            f"insufficient independent verified citations: found {indep_count}, required 2"
        )

    evidence_hash = ""
    if snippets:
        digest_src = "|".join(
            f"{s['path']}@{s['commit']}:{s['start_line']}-{s['end_line']}:{s['sha256']}"
            for s in snippets
        )
        evidence_hash = hashlib.sha256(digest_src.encode("utf-8")).hexdigest()

    return {
        "ok": len(errors) == 0 and indep_count >= 2,
        "verified_count": len(snippets),
        "evidence_hash": evidence_hash,
        "snippets": snippets,
        "errors": errors,
    }


def _deterministic_ledger_id(slug: str, card_id: str, fallback_key: str) -> str:
    if card_id.startswith("card-"):
        return f"L-{card_id[5:]}"
    digest = hashlib.sha256(f"{slug}|{card_id}|{fallback_key}".encode("utf-8")).hexdigest()[:12]
    return f"L-{digest}"


def load_ledger(repo_dir: Path) -> List[dict]:
    """Load `repos/<slug>/ledger.jsonl` rows."""
    ledger_path = repo_dir / LEDGER_FILENAME
    if not ledger_path.is_file():
        return []
    rows: List[dict] = []
    try:
        text = ledger_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            rows.append(obj)
    return rows


def append_or_upsert_ledger(
    repo_dir: Path,
    entries: List[dict],
    *,
    prune_stale: bool = False,
) -> Path:
    """Upsert ledger entries by `id` and write deterministic LF-terminated JSONL.

    When ``prune_stale=True``, orphaned ``L-*`` rows from prior full mines are removed.
    """
    ledger_path = repo_dir / LEDGER_FILENAME
    with repo_lock(repo_dir):
        existing = load_ledger(repo_dir)
        if prune_stale:
            existing = [
                row
                for row in existing
                if not str(row.get("id") or "").startswith("L-")
            ]

        now = _utc_now_iso()
        by_id: Dict[str, dict] = {}
        extra: List[dict] = []

        for item in existing + list(entries):
            if not isinstance(item, dict):
                continue
            row = dict(item)
            row.setdefault("schema_version", 1)
            row.setdefault("created_at", now)
            if not row.get("card_id"):
                sigs = row.get("signature_hashes") or []
                if sigs:
                    row["card_id"] = card_id_for_signature(str(sigs[0]))
            if not row.get("ledger_id") and row.get("card_id"):
                row["ledger_id"] = _deterministic_ledger_id(
                    str(row.get("slug") or ""),
                    str(row.get("card_id") or ""),
                    str(row.get("id") or ""),
                )
            entry_id = str(row.get("id") or "").strip()
            if entry_id:
                by_id[entry_id] = row
            else:
                extra.append(row)

        merged = sorted(by_id.values(), key=lambda r: str(r.get("id", ""))) + extra
        write_jsonl(ledger_path, merged)
    return ledger_path


def _format_lines(start: int, end: int) -> str:
    s = max(1, int(start))
    e = max(s, int(end))
    return f"{s}-{e}" if e != s else str(s)


def _add_unique_citation(citations: List[dict], cit: dict) -> None:
    key = (
        str(cit.get("path") or ""),
        str(cit.get("lines") or ""),
        str(cit.get("commit") or ""),
    )
    for existing in citations:
        ekey = (
            str(existing.get("path") or ""),
            str(existing.get("lines") or ""),
            str(existing.get("commit") or ""),
        )
        if key == ekey:
            return
    citations.append(cit)


def build_ledger_from_candidates(
    slug: str,
    source_commit: Optional[str],
    candidates: List[dict],
) -> List[dict]:
    """Build `L-0001..` ledger rows from grouped candidate records.

    Pairs each candidate's primary `file:lines` citation with secondary citations
    from `enforcement.evidence`, `peer_locations`, or `provenance` commits.
    """
    now = _utc_now_iso()
    rows: List[dict] = []

    for idx, cand in enumerate(candidates, 1):
        citations: List[dict] = []
        rel_file = str(cand.get("file") or "").strip()
        line_start = int(cand.get("line_start") or 1)
        line_end = int(cand.get("line_end") or line_start)
        primary_lines = _format_lines(line_start, line_end)

        if _is_valid_citation_path(rel_file):
            primary: dict = {"path": rel_file, "lines": primary_lines}
            if source_commit:
                primary["commit"] = source_commit
            _add_unique_citation(citations, primary)

        # Secondary 1: enforcement.evidence
        enforcement = cand.get("enforcement") or {}
        for ev in enforcement.get("evidence") or []:
            if not isinstance(ev, dict):
                continue
            ev_path = str(ev.get("path") or "").strip()
            if not _is_valid_citation_path(ev_path):
                continue
            ev_line = int(ev.get("line") or 1)
            ev_cit: dict = {"path": ev_path, "lines": str(max(1, ev_line))}
            if source_commit:
                ev_cit["commit"] = source_commit
            _add_unique_citation(citations, ev_cit)

        # Secondary 2: peer_locations ("path:line")
        for loc in cand.get("peer_locations") or []:
            loc_str = str(loc).strip()
            if ":" not in loc_str:
                continue
            p_path, p_line = loc_str.rsplit(":", 1)
            p_path = p_path.strip()
            p_line = p_line.strip()
            if not _is_valid_citation_path(p_path):
                continue
            peer_cit: dict = {"path": p_path, "lines": p_line or "1"}
            if source_commit:
                peer_cit["commit"] = source_commit
            _add_unique_citation(citations, peer_cit)

        # Secondary 3: provenance commits (blame_sha & related_commits)
        if _is_valid_citation_path(rel_file):
            prov = cand.get("provenance") or {}
            blame_sha = str(prov.get("blame_sha") or "").strip()
            if blame_sha and blame_sha != (source_commit or ""):
                _add_unique_citation(
                    citations,
                    {
                        "path": rel_file,
                        "lines": primary_lines,
                        "commit": blame_sha,
                    },
                )
            for rc in prov.get("related_commits") or []:
                if not isinstance(rc, dict):
                    continue
                rc_sha = str(rc.get("sha") or "").strip()
                if not rc_sha:
                    continue
                _add_unique_citation(
                    citations,
                    {
                        "path": rel_file,
                        "lines": primary_lines,
                        "commit": rc_sha,
                    },
                )

        claim = str(
            cand.get("why") or cand.get("snippet") or cand.get("symbol") or ""
        ).strip()[:240]
        cand_id = str(cand.get("id") or "").strip()
        sig_hash = str(cand.get("signature_hash") or "").strip()
        card_id = str(cand.get("card_id") or "").strip() or (
            card_id_for_signature(sig_hash) if sig_hash else ""
        )
        ledger_id = _deterministic_ledger_id(slug, card_id, f"L-{idx:04d}")

        rows.append({
            "schema_version": 1,
            "id": f"L-{idx:04d}",
            "ledger_id": ledger_id,
            "card_id": card_id,
            "slug": slug,
            "claim": claim,
            "lens": str(cand.get("family") or "general"),
            "candidate_ids": [cand_id] if cand_id else [],
            "signature_hashes": [sig_hash] if sig_hash else [],
            "citations": citations,
            "created_at": now,
        })

    return rows
