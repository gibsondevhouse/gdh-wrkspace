"""Deterministic 5-axis candidate scorer with pool similarity penalty.

Standard library only (Python 3.9+). Never embeds personal absolute paths.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Optional, Set, Tuple

from core.schema import FAMILY_DEFAULT_UNIT

_RATIONALE_RE = re.compile(r"\b(?:why|security|tradeoff|invariant)\s*:", re.IGNORECASE)
_TEST_PATH_RE = re.compile(r"(?:^|/)(?:tests?|__tests__)/|(?:\.test\.|\.spec\.|^test_)", re.IGNORECASE)
_VENDOR_DIRS: Set[str] = {
    "vendor", "third_party", "Pods", "node_modules", ".venv", "venv",
    "dist", "build", "out", "coverage", ".yarn", ".pnp", ".next", "target",
}
_PORTABLE_UNIT_TYPES: Set[str] = {"guard", "invariant", "schema", "skill", "workflow", "eval"}
_GENERIC_ABSENCE_SYMBOLS: Set[str] = {"catch", "except:pass", "unsafe", "@html", "continue-on-error"}
_HARDCODED_RE = re.compile(r"(?:localhost|127\.0\.0\.1|/Users/|/home/|CHANGELOG_INTERNAL)", re.IGNORECASE)


def _clamp_axis(value: int) -> int:
    return max(0, min(3, int(value)))


def _is_test_path(path: str) -> bool:
    return bool(_TEST_PATH_RE.search(path))


def _is_vendor_path(path: str) -> bool:
    if not path or path.startswith("("):
        return True
    return any(part in _VENDOR_DIRS for part in Path(path).parts)


def _peer_locations(candidate: dict) -> Tuple[Set[str], Set[str], Set[str], Set[Tuple[str, str]]]:
    """Return (all_files, source_files, test_files, source_locations) across primary + peer_locations."""
    all_files: Set[str] = set()
    source_files: Set[str] = set()
    test_files: Set[str] = set()
    source_locs: Set[Tuple[str, str]] = set()

    def _add(path_part: str, line_part: str) -> None:
        if not path_part:
            return
        all_files.add(path_part)
        if _is_vendor_path(path_part):
            return
        if _is_test_path(path_part):
            test_files.add(path_part)
        else:
            source_files.add(path_part)
            source_locs.add((path_part, line_part))

    main_file = str(candidate.get("file") or "").strip()
    main_line = str(candidate.get("line_start") or "1")
    _add(main_file, main_line)

    for loc in candidate.get("peer_locations") or []:
        parts = str(loc).split(":", 1)
        p = parts[0].strip()
        ln = parts[1].strip() if len(parts) > 1 else ""
        _add(p, ln)

    return all_files, source_files, test_files, source_locs


def compute_pool_similarity_penalty(pool_similarity: float) -> float:
    """Return deduplication penalty (0.0, 1.5, or 3.0) from max pool similarity."""
    sim = float(pool_similarity or 0.0)
    if sim >= 0.90:
        return 3.0
    if sim >= 0.75:
        return 1.5
    return 0.0


def score_candidate(
    candidate: dict,
    *,
    hub_paths: Optional[Set[str]] = None,
    pool_similarity: float = 0.0,
) -> dict:
    """Score a mined candidate on 5 orthogonal 0-3 axes minus pool similarity penalty."""
    family = str(candidate.get("family") or "")
    kind = str(candidate.get("kind") or "")
    why = str(candidate.get("why") or "")
    snippet = str(candidate.get("snippet") or "")
    symbol = str(candidate.get("symbol") or "").strip()
    unit_type = str(candidate.get("usual_unit_type") or FAMILY_DEFAULT_UNIT.get(family, "invariant"))
    tokens = candidate.get("tokens") or []
    files, source_files, test_files, source_locs = _peer_locations(candidate)

    # 1. Recurrence (0-3): distinct non-test, non-vendor source files
    occ = int(candidate.get("occurrence_count") or 1)
    if len(source_files) >= 3:
        recurrence = 3
    elif len(source_files) == 2:
        recurrence = 2
    elif len(source_files) == 1 and (len(source_locs) >= 2 or len(test_files) >= 1 or occ >= 2):
        recurrence = 1
    else:
        recurrence = 0

    # 2. Non-defaultness (0-3): baseline 0; +2 failure story, +1 enforced rule, +1 explicit rationale/decision/guard
    provenance = candidate.get("provenance") or {}
    has_failure_story = bool(provenance.get("has_failure_story"))
    enforcement = candidate.get("enforcement") or {}
    enforced = enforcement.get("status") == "enforced"
    enforced_by = set(enforcement.get("enforced_by") or [])
    has_rationale = bool(_RATIONALE_RE.search(why) or _RATIONALE_RE.search(snippet)) or family in {"decisions", "guards"}

    non_default = 0
    if has_failure_story:
        non_default += 2
    if enforced:
        non_default += 1
    if has_rationale:
        non_default += 1
    non_default = _clamp_axis(non_default)

    # 3. Cost / impact (0-3): +1 hub, +1 execution/trust boundary guard/contract/invariant, +1 multi-module or CI/hook
    in_hub = bool(hub_paths and (files & set(hub_paths)))
    is_boundary = (
        family in {"guards", "contracts"}
        or (family == "rules" and unit_type in {"guard", "invariant"})
        or kind in {"ci_step", "git_hook", "ts_strict_flag"}
    )
    has_ci_hook = enforced or bool(enforced_by & {"ci", "hook"}) or kind in {"ci_step", "git_hook"}
    cost = _clamp_axis(
        (1 if in_hub else 0)
        + (1 if is_boundary else 0)
        + (1 if (len(source_files) >= 2 or has_ci_hook) else 0)
    )

    # 4. Portability (0-3)
    portability = 2 if unit_type in _PORTABLE_UNIT_TYPES else 1
    clean_sym = bool(symbol) and symbol not in _GENERIC_ABSENCE_SYMBOLS
    if clean_sym and (len(tokens) >= 2 or family in {"contracts", "guards", "surfaces"}):
        portability += 1
    if (
        (family == "absences" and not clean_sym)
        or kind in {"decision_doc", "closed_unmerged_pr", "revert_commit", "decision_commit"}
        or bool(_HARDCODED_RE.search(f"{snippet} {why}"))
    ):
        portability -= 1
    portability = _clamp_axis(portability)

    # 5. Testability (0-3): 3 concrete test/CI/hook, 2 AST/schema, 1 prose/rubric, 0 unverified absence
    has_linked_check = (
        enforced
        or bool(enforced_by & {"ci", "hook", "test"})
        or bool(test_files)
        or family in {"checks", "evals"}
        or bool(candidate.get("verify"))
    )
    is_ast_or_schema = (
        family in {"contracts", "guards", "surfaces"}
        or unit_type == "schema"
        or "ast:tree-sitter" in tokens
    )
    if family == "absences" and not has_linked_check:
        testability = 0
    elif has_linked_check:
        testability = 3
    elif is_ast_or_schema:
        testability = 2
    else:
        testability = 1

    penalty = compute_pool_similarity_penalty(pool_similarity)
    raw_total = recurrence + non_default + cost + portability + testability
    net_score = round(float(raw_total) - penalty, 2)

    return {
        "recurrence": recurrence,
        "non_default": non_default,
        "cost": cost,
        "portability": portability,
        "testability": testability,
        "pool_similarity_penalty": penalty,
        "net_score": net_score,
    }
