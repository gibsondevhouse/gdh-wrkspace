"""Two-Sided Card builder, archive/gold-shelf storage, pitch selector, and Gold Shelf promoter.

Standard library only (Python 3.9+). Never embeds personal absolute paths.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import AbstractSet, Any, Callable, Dict, List, Optional, Set, Tuple

from core.card_render import (
    DEFAULT_TEMPLATES_DIR, _atomic_write_text, _render_skill_md,
    _resolve_collision_safe_skill_name, _resolve_default_templates_dir,
    _resolve_templates_dir, _to_kebab_name, _validate_exported_skill, render_unit_markdown,
)
from core.ledger import count_independent_citations, read_git_blob_lines, verify_citations_at_commit
from core.schema import CARD_ID_RE, FAMILY_DEFAULT_UNIT, UNIT_TYPES, card_id_for_signature
from core.score import score_candidate
from core.workspace import (
    CLONE_STAGES, CitationGateError, HarvesterError, LicenseGateError, PathBoundaryError,
    TaintedCardError, ValidationFailedError, Workspace, classify_license, is_safe_repo_file,
    read_json, repo_lock, write_json, write_jsonl,
)

__all__ = [
    "BLOCKED_LICENSES", "DEFAULT_TEMPLATES_DIR", "_resolve_default_templates_dir",
    "_resolve_templates_dir", "_atomic_write_text", "_render_skill_md",
    "_resolve_collision_safe_skill_name", "_to_kebab_name", "_validate_exported_skill",
    "render_unit_markdown", "check_license_gate", "build_card_from_candidate",
    "build_cards_for_candidates", "write_archive_cards", "load_archive_cards",
    "load_gold_cards", "select_top_pitches", "keep_card_to_gold_shelf",
]

BLOCKED_LICENSES = frozenset({"", "missing", "unknown"})
_RATIONALE_PREFIX_RE = re.compile(r"^(?:WHY|SECURITY|TRADEOFF|INVARIANT)\s*:\s*", re.IGNORECASE)
_TEST_CI_MARKERS = ("test", "spec", "__tests__", ".github/workflows", "ci/", "evals/")

_EXT_TO_LANG: Dict[str, str] = {
    ".py": "python", ".pyi": "python", ".ts": "typescript", ".tsx": "tsx",
    ".js": "javascript", ".jsx": "jsx", ".mjs": "javascript", ".cjs": "javascript",
    ".svelte": "svelte", ".vue": "vue", ".go": "go", ".rs": "rust", ".rb": "ruby",
    ".java": "java", ".kt": "kotlin", ".swift": "swift", ".sh": "bash",
    ".bash": "bash", ".zsh": "zsh", ".yml": "yaml", ".yaml": "yaml",
    ".json": "json", ".toml": "toml", ".md": "markdown", ".sql": "sql",
    ".css": "css", ".scss": "scss", ".html": "html",
}


def _infer_language(file_path: str) -> str:
    return _EXT_TO_LANG.get(Path(file_path).suffix.lower(), "")


def _is_pseudo_or_empty_path(path: str) -> bool:
    cleaned = str(path or "").strip()
    return not cleaned or cleaned.startswith("(")


def _is_test_or_ci_path(path: str) -> bool:
    low = str(path or "").replace("\\", "/").lower()
    return any(marker in low for marker in _TEST_CI_MARKERS)


def _parse_line_range(lines_str: str) -> Tuple[int, int]:
    cleaned = str(lines_str or "").strip()
    if "-" in cleaned:
        a, b = cleaned.split("-", 1)
        if a.strip().isdigit() and b.strip().isdigit():
            s, e = int(a.strip()), int(b.strip())
            return max(1, min(s, e)), max(1, max(s, e))
    if cleaned.isdigit():
        val = max(1, int(cleaned))
        return val, val
    return 1, 1


def _cap_excerpt(text: str, *, max_lines: int = 45, max_chars: int = 2400) -> str:
    if not text:
        return ""
    lines = text.splitlines()
    kept: List[str] = []
    total_chars = 0
    for line in lines[:max_lines]:
        add_len = len(line) + (1 if kept else 0)
        if total_chars + add_len > max_chars:
            break
        kept.append(line)
        total_chars += add_len
    result = "\n".join(kept)
    if len(lines) > len(kept):
        result = f"{result}\n# ... (truncated)" if result else ""
    return result


def _safe_read_working_tree_lines(repo_path: Path, rel_path: str, start_line: int, end_line: int) -> Optional[dict]:
    if _is_pseudo_or_empty_path(rel_path):
        return None
    rel = Path(rel_path)
    if rel.is_absolute() or ".." in rel.parts:
        return None
    cand = repo_path / rel
    if not is_safe_repo_file(repo_path, cand) or not cand.is_file():
        return None
    try:
        all_lines = cand.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    s = max(1, int(start_line))
    if not all_lines or s > len(all_lines):
        return None
    e = min(len(all_lines), max(s, int(end_line)))
    text = "\n".join(all_lines[s - 1 : e])
    return {
        "path": rel_path, "commit": "", "start_line": s, "end_line": e,
        "text": text, "total_lines": len(all_lines),
        "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
    }


def _extract_span_for_citation(
    repo_path: Path, commit: str, citation: dict, *, context_lines: int = 3, max_lines: int = 45,
) -> Optional[dict]:
    rel_path = str(citation.get("path") or "").strip()
    if _is_pseudo_or_empty_path(rel_path):
        return None
    s, e = _parse_line_range(str(citation.get("lines") or "1"))
    span_s = max(1, s - context_lines)
    span_e = min(span_s + max_lines - 1, e + context_lines)
    cit_commit = str(citation.get("commit") or commit or "").strip()
    if cit_commit:
        try:
            return read_git_blob_lines(repo_path, cit_commit, rel_path, span_s, span_e)
        except (HarvesterError, OSError):
            pass
    return _safe_read_working_tree_lines(repo_path, rel_path, span_s, span_e)


def check_license_gate(
    license_id: Optional[str], *, allow_copyleft: bool = False,
) -> Tuple[bool, str]:
    """Validate that a repository license is permitted for Gold Shelf promotion."""
    if license_id is None:
        return False, "license is missing (None); cannot promote to Gold Shelf"
    cleaned = str(license_id).strip()
    if cleaned.lower() in BLOCKED_LICENSES:
        return False, f"license '{cleaned}' is blocked; cannot promote to Gold Shelf"
    info = classify_license(cleaned)
    tier = info.get("tier", "blocked")
    if tier == "blocked":
        return False, str(info.get("warning") or f"license '{cleaned}' is blocked; cannot promote to Gold Shelf")
    if tier == "copyleft" and not allow_copyleft:
        return False, str(info.get("warning") or f"copyleft license '{info.get('spdx', cleaned)}' requires allow_copyleft=True")
    return True, f"license ok: {info.get('spdx', cleaned)}"


def _normalize_citation(raw: dict, default_commit: str = "") -> dict:
    path = str(raw.get("path") or raw.get("file") or "").strip()
    lines = str(raw.get("lines") or "").strip()
    if not lines:
        start, end = raw.get("line_start"), raw.get("line_end")
        if start is not None and end is not None and int(end) > int(start):
            lines = f"{int(start)}-{int(end)}"
        elif start is not None:
            lines = str(int(start))
        else:
            lines = "1"
    commit = str(raw.get("commit") or default_commit or "").strip()
    return {"path": path, "lines": lines, "commit": commit}


def _independent_citation_count(citations: List[dict]) -> int:
    return count_independent_citations(citations)


def _humanize_phrase(text: str) -> str:
    return _RATIONALE_PREFIX_RE.sub("", (text or "").strip()).rstrip(".")


def _default_verify_for_candidate(candidate: dict) -> dict:
    existing = candidate.get("verify")
    if isinstance(existing, dict):
        cmd = str(existing.get("command") or "").strip()
        if cmd and not cmd.startswith("grep -n ."):
            return {
                "status": str(existing.get("status") or "extracted_unexecuted"),
                "command": cmd,
                "cases": [str(c) for c in (existing.get("cases") or [])],
            }
    enf_cmd = str((candidate.get("enforcement") or {}).get("command") or candidate.get("check_command") or "").strip()
    if enf_cmd and not enf_cmd.startswith("grep -n ."):
        return {"status": "extracted_unexecuted", "command": enf_cmd, "cases": []}
    return {"status": "unverified", "command": "", "cases": []}


def _extract_card_excerpts(
    repo_path: Optional[Path],
    commit: str,
    norm_citations: List[dict],
    candidate: dict,
    language: str,
) -> Tuple[str, str, str, str]:
    code_excerpt = str(candidate.get("snippet") or "").strip()
    evidence_hash = str(candidate.get("evidence_hash") or "").strip()
    test_excerpt = ""
    if repo_path is not None and norm_citations:
        primary_cit = norm_citations[0]
        primary_span = _extract_span_for_citation(repo_path, commit, primary_cit)
        if primary_span is not None:
            code_excerpt = _cap_excerpt(primary_span["text"], max_lines=45, max_chars=2400)
            evidence_hash = str(primary_span.get("sha256") or "")
            if not language:
                language = _infer_language(primary_cit["path"])
        for cit in norm_citations[1:]:
            if _is_test_or_ci_path(cit["path"]):
                test_span = _extract_span_for_citation(repo_path, commit, cit, max_lines=30)
                if test_span is not None:
                    test_excerpt = _cap_excerpt(test_span["text"], max_lines=30, max_chars=1600)
                    break
    return language, code_excerpt, test_excerpt, evidence_hash


def build_card_from_candidate(
    candidate: dict, citations: List[dict], score_dict: dict, *,
    xrayed_at: str, card_index: int = 1, repo_path: Optional[Path] = None,
    ledger_by_card_id: Optional[Dict[str, List[str]]] = None,
) -> dict:
    """Build a canonical Two-Sided Card dict from a mined candidate and score."""
    slug = str(candidate.get("slug") or "unknown__repo")
    family = str(candidate.get("family") or "rules")
    kind = str(candidate.get("kind") or "pattern")
    unit_type = str(candidate.get("usual_unit_type") or FAMILY_DEFAULT_UNIT.get(family, "invariant"))
    if unit_type not in UNIT_TYPES:
        unit_type = "invariant"

    file_path = str(candidate.get("file") or "").strip()
    sig_hash = str(candidate.get("signature_hash") or "").strip()
    card_id = card_id_for_signature(sig_hash or f"{slug}|{family}|{kind}|{file_path}|{card_index}")
    commit = str(candidate.get("source_commit") or "").strip()
    norm_citations = [
        _normalize_citation(c, default_commit=commit) for c in citations
        if isinstance(c, dict) and not _is_pseudo_or_empty_path(str(c.get("path") or c.get("file") or ""))
    ]

    symbol = str(candidate.get("symbol") or "").strip()
    why_clean = _humanize_phrase(str(candidate.get("why") or ""))
    display_file = file_path or "the codebase"
    kind_label = kind.replace("_", " ").replace("-", " ")

    if why_clean:
        title = (why_clean[0].upper() + why_clean[1:])[:96]
    elif symbol:
        title = f"Enforce {kind_label} via {symbol}"[:96]
    else:
        title = f"Apply {kind_label} {unit_type}"[:96]

    rules: List[str] = []
    if why_clean:
        rules.append(f"Enforce: {why_clean}.")
    if symbol:
        rules.append(f"Keep `{symbol}` boundary explicit and covered by automated checks.")
    if not rules:
        rules.append(f"Follow the {kind_label} contract observed in `{display_file}`.")

    language, code_excerpt, test_excerpt, evidence_hash = _extract_card_excerpts(
        repo_path, commit, norm_citations, candidate, _infer_language(file_path),
    )
    cand_prov = candidate.get("provenance") or {}
    cand_enf = candidate.get("enforcement") or {}
    license_spdx = str(candidate.get("license") or "missing")
    lic_info = classify_license(license_spdx)
    ledger_ids = (
        list(ledger_by_card_id.get(card_id, [])) if ledger_by_card_id is not None
        else list(candidate.get("ledger_ids") or [])
    )

    return {
        "schema_version": 1, "card_id": card_id, "slug": slug, "unit_type": unit_type,
        "signature_hash": sig_hash, "ledger_ids": ledger_ids,
        "prompt_injection_flag": bool(candidate.get("prompt_injection_flag")),
        "license_tier": lic_info["tier"], "license_warning": lic_info["warning"],
        "judged": False, "judge_model": None, "judged_at": None,
        "front": {
            "title": title,
            "what_it_solves": f"{why_clean}." if why_clean else f"Provides a repeatable {unit_type} for {kind_label} in {display_file}.",
            "what_breaks_without_it": f"Without this {unit_type}, {kind_label} issues in {display_file} can cause silent regressions or unsafe behavior.",
            "when_to_ask_for_it": f"When building or reviewing code that relies on {kind_label} patterns similar to {display_file}.",
            "ask_your_agent_prompt": f"Apply the {unit_type} pattern from {card_id} ({title}) to this project and run its verification check.",
        },
        "back": {
            "technical_summary": (
                f"{family}:{kind} ({unit_type}) anchored at `{display_file}`"
                + (f" (`{symbol}`)" if symbol else "") + (f" — {why_clean}." if why_clean else ".")
            ),
            "implementation_rules": rules, "language": language,
            "code_excerpt": code_excerpt, "test_excerpt": test_excerpt,
            "evidence_hash": evidence_hash,
            "provenance": {
                "blame_sha": str(cand_prov.get("blame_sha") or ""),
                "blame_author": str(cand_prov.get("blame_author") or ""),
                "blame_summary": str(cand_prov.get("blame_summary") or cand_prov.get("commit_subject") or ""),
                "has_failure_story": bool(cand_prov.get("has_failure_story")),
                "failure_story": str(cand_prov.get("failure_story") or ""),
                "enforcement_status": str(cand_enf.get("status") or "unknown"),
                "enforcement_evidence": list(cand_enf.get("evidence") or []),
            },
            "citations": norm_citations,
            "verify": _default_verify_for_candidate(candidate),
        },
        "provenance": {"source_repo": slug, "source_commit": commit, "license": license_spdx, "xrayed_at": xrayed_at},
        "score": dict(score_dict),
    }


def _citations_from_candidate(candidate: dict) -> List[dict]:
    commit = str(candidate.get("source_commit") or "").strip()
    citations: List[dict] = []
    main_file = str(candidate.get("file") or "").strip()
    if not _is_pseudo_or_empty_path(main_file):
        citations.append(_normalize_citation({
            "path": main_file,
            "line_start": candidate.get("line_start", 1),
            "line_end": candidate.get("line_end", candidate.get("line_start", 1)),
            "commit": commit,
        }))
    for ev in (candidate.get("enforcement") or {}).get("evidence") or []:
        if isinstance(ev, dict):
            ev_path = str(ev.get("path") or "").strip()
            if not _is_pseudo_or_empty_path(ev_path):
                citations.append({"path": ev_path, "lines": str(max(1, int(ev.get("line") or 1))), "commit": commit})
    for loc in candidate.get("peer_locations") or []:
        parts = str(loc).rsplit(":", 1)
        p_path = parts[0].strip()
        p_line = parts[1].strip() if len(parts) == 2 and parts[1].strip().isdigit() else "1"
        if not _is_pseudo_or_empty_path(p_path):
            citations.append({"path": p_path, "lines": p_line, "commit": commit})
    return citations


def build_cards_for_candidates(
    slug: str, candidates: List[dict], *,
    hub_paths: Optional[Set[str]] = None, xrayed_at: Optional[str] = None,
    similarity_fn: Optional[Callable[[dict], float]] = None,
    repo_path: Optional[Path] = None, ledger_by_card_id: Optional[Dict[str, List[str]]] = None,
    include_tainted: bool = False,
) -> List[dict]:
    """Convert eligible candidates into scored Two-Sided Cards."""
    ts = xrayed_at or datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    cards: List[dict] = []
    idx = 0
    for cand in candidates:
        if (not include_tainted and cand.get("prompt_injection_flag") is True) or _is_pseudo_or_empty_path(str(cand.get("file") or "")):
            continue
        idx += 1
        row = dict(cand)
        row.setdefault("slug", slug)
        sim = float(similarity_fn(row)) if similarity_fn is not None else 0.0
        score_dict = score_candidate(row, hub_paths=hub_paths, pool_similarity=sim)
        cards.append(build_card_from_candidate(
            row, _citations_from_candidate(row), score_dict,
            xrayed_at=ts, card_index=idx, repo_path=repo_path, ledger_by_card_id=ledger_by_card_id,
        ))
    return cards


def write_archive_cards(repo_dir: Path, cards: List[dict]) -> Path:
    """Write cards to `repos/<slug>/archive/cards.jsonl` with LF endings."""
    out_path = Path(repo_dir) / "archive" / "cards.jsonl"
    write_jsonl(out_path, cards)
    return out_path


def load_archive_cards(repo_dir: Path) -> List[dict]:
    """Load all cards from `repos/<slug>/archive/cards.jsonl`."""
    path = Path(repo_dir) / "archive" / "cards.jsonl"
    if not path.is_file():
        return []
    cards: List[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        raw = line.strip()
        if not raw:
            continue
        try:
            obj = json.loads(raw)
            if isinstance(obj, dict):
                cards.append(obj)
        except json.JSONDecodeError:
            continue
    return cards


def load_gold_cards(repo_dir: Path) -> List[dict]:
    """Load promoted Gold Shelf cards from `repos/<slug>/cards/*.json`."""
    cards_dir = Path(repo_dir) / "cards"
    if not cards_dir.is_dir():
        return []
    loaded: List[dict] = []
    for path in sorted(cards_dir.glob("*.json")):
        data = read_json(path)
        if data:
            loaded.append(data)
    return loaded


def select_top_pitches(
    cards: List[dict], *, k: int = 5,
    kept_ids: AbstractSet[str] = frozenset(), dismissed_ids: AbstractSet[str] = frozenset(),
) -> List[dict]:
    """Select top-k diverse pitch cards, preferring >=2 citations and max 2 per unit_type."""
    if k <= 0:
        return []
    excluded = set(kept_ids) | set(dismissed_ids)
    eligible = [c for c in cards if c.get("card_id") not in excluded]

    def _sort_key(card: dict) -> Tuple[int, float, str]:
        cits = (card.get("back") or {}).get("citations") or []
        has_two = 1 if count_independent_citations(cits) >= 2 else 0
        net = float((card.get("score") or {}).get("net_score") or 0.0)
        return (-has_two, -net, str(card.get("card_id") or ""))

    ranked = sorted(eligible, key=_sort_key)
    selected: List[dict] = []
    selected_ids: Set[str] = set()
    type_counts: Dict[str, int] = {}

    for card in ranked:
        if len(selected) >= k:
            break
        ut = str(card.get("unit_type") or "invariant")
        if type_counts.get(ut, 0) >= 2:
            continue
        selected.append(card)
        selected_ids.add(str(card.get("card_id") or ""))
        type_counts[ut] = type_counts.get(ut, 0) + 1

    if len(selected) < k:
        for card in ranked:
            if len(selected) >= k:
                break
            cid = str(card.get("card_id") or "")
            if cid not in selected_ids:
                selected.append(card)
                selected_ids.add(cid)
    return selected


def _update_versions_kept(repo_dir: Path, slug: str, card_id: str) -> None:
    v_path = repo_dir / "versions.json"
    data: Dict[str, Any] = read_json(v_path) if v_path.is_file() else {
        "schema_version": 1, "slug": slug, "kept_card_ids": [], "dismissed_card_ids": [],
    }
    raw_kept = data.get("kept_card_ids")
    kept = list(raw_kept) if isinstance(raw_kept, list) else []
    if card_id not in kept:
        kept.append(card_id)
    data["kept_card_ids"] = kept
    write_json(v_path, data)


def _find_clone_repo_path(ws: Workspace, slug: str) -> Optional[Path]:
    for stage in CLONE_STAGES:
        cand = ws.clones_dir / stage / slug
        if cand.is_dir():
            return cand
    return None


def _record_yield_and_evidence(ws: Workspace, slug: str, passed_validation: bool) -> None:
    try:
        from core import yield_stats

        record_fn = getattr(yield_stats, "record_card_kept", None)
        if callable(record_fn):
            record_fn(ws.repos_dir, slug, passed_validation=passed_validation)
    except Exception:
        pass
    repo_dir = ws.repos_dir / slug
    if (repo_dir / "run.json").is_file():
        rs_path = ws.td_root / "skills" / "dissect-repo" / "scripts" / "run_state.py"
        if rs_path.is_file():
            try:
                spec = importlib.util.spec_from_file_location("td_run_state", str(rs_path))
                if spec is not None and spec.loader is not None:
                    mod = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(mod)
                    if callable(rec_ev := getattr(mod, "record_evidence", None)):
                        rec_ev(ws.repos_dir, slug)
            except Exception:
                pass


def keep_card_to_gold_shelf(
    ws: Workspace, slug: str, card_id: str, *,
    export_skill: bool = True, allow_copyleft: bool = False,
    allow_tainted: bool = False, repo_path: Optional[Path] = None,
) -> dict:
    """Promote an archive card to the Gold Shelf after enforcing trust, license & citation gates."""
    if not CARD_ID_RE.match(str(card_id or "")):
        raise ValidationFailedError(f"invalid card_id: {card_id!r}")
    if not slug or "/" in slug or "\\" in slug or ".." in slug:
        raise PathBoundaryError(f"invalid repo slug: {slug!r}")

    repo_dir = ws.repos_dir / slug
    with repo_lock(repo_dir):
        card = next((c for c in load_archive_cards(repo_dir) if c.get("card_id") == card_id), None)
        if card is None:
            raise KeyError(f"card not found in archive for {slug}: {card_id}")

        card = dict(card)
        unit_type = str(card.get("unit_type") or "")
        if unit_type not in UNIT_TYPES:
            raise ValidationFailedError(f"invalid unit_type: {unit_type!r}")
        if card.get("prompt_injection_flag") and not allow_tainted:
            raise TaintedCardError(f"card {card_id} is flagged for prompt injection; pass allow_tainted=True to override")

        prov = dict(card.get("provenance") or {})
        lic_spdx = str(prov.get("license") or "missing")
        lic_ok, lic_msg = check_license_gate(lic_spdx, allow_copyleft=allow_copyleft)
        if not lic_ok:
            raise LicenseGateError(lic_msg)
        lic_info = classify_license(lic_spdx)
        if lic_info["tier"] == "copyleft":
            card["graduation_blocked"] = True
        card["license_tier"] = lic_info["tier"]
        card["license_warning"] = lic_info.get("warning")

        back = dict(card.get("back") or {})
        citations = list(back.get("citations") or [])
        cit_count = count_independent_citations(citations)
        if cit_count < 2:
            raise CitationGateError(f"card {card_id} has {cit_count} independent citation(s); at least 2 required")

        resolved_repo = Path(repo_path) if repo_path is not None else _find_clone_repo_path(ws, slug)
        source_commit = str(prov.get("source_commit") or "").strip()
        if resolved_repo is not None and (repo_path is not None or (resolved_repo / ".git").exists()):
            if not source_commit:
                raise CitationGateError(f"card {card_id} missing source_commit for git verification")
            ver = verify_citations_at_commit(resolved_repo, source_commit, citations)
            if not ver.get("ok"):
                errs = "; ".join(str(e) for e in (ver.get("errors") or ["unverified"]))
                raise CitationGateError(f"citation verification failed for {card_id}: {errs}")
            back["evidence_hash"] = ver["evidence_hash"]
            card["evidence_hash"] = ver["evidence_hash"]
            card["back"] = back

        card_json_path = repo_dir / "cards" / f"{card_id}.json"
        card_md_path = repo_dir / "cards" / f"{card_id}.md"
        write_json(card_json_path, card)
        _atomic_write_text(card_md_path, render_unit_markdown(card))
        _update_versions_kept(repo_dir, slug, card_id)

        skill_path: Optional[Path] = None
        if export_skill and unit_type in ("skill", "workflow"):
            raw_title = str((card.get("front") or {}).get("title") or card_id)
            base_kebab = _to_kebab_name(raw_title, fallback=_to_kebab_name(card_id))
            skill_name = _resolve_collision_safe_skill_name(repo_dir, base_kebab, card_id)
            skill_path = repo_dir / "skills" / skill_name / "SKILL.md"
            _atomic_write_text(skill_path, _render_skill_md(card, skill_name))
            try:
                _validate_exported_skill(skill_path, skill_name)
            except Exception:
                skill_path.unlink(missing_ok=True)
                raise

        _record_yield_and_evidence(ws, slug, passed_validation=True)
        return {
            "card_id": card_id, "slug": slug,
            "card_path": str(card_json_path), "markdown_path": str(card_md_path),
            "skill_path": str(skill_path) if skill_path is not None else None,
            "license_tier": lic_info["tier"], "license_warning": lic_info.get("warning"),
            "graduation_blocked": bool(card.get("graduation_blocked", False)),
        }
