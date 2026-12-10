"""Priority miners: Rule Provenance (git blame / log -S) and Rule-to-Check Map.

Standard library only (Python 3.9+). Never executes cloned repo code.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from core.schema import make_raw_candidate
from core.workspace import run_git

RULEBOOK_BASENAMES = {
    "agents.md",
    "claude.md",
    "gemini.md",
    ".cursorrules",
    "contributing.md",
    "security.md",
    "copilot-instructions.md",
}

IMPERATIVE_MODAL_RE = re.compile(
    r"\b(?:must(?:\s+not)?|never|always|do\s+not|don't|forbidden|prohibited|required|shall(?:\s+not)?|refuse\s+to|only\s+allow|avoid)\b",
    re.IGNORECASE,
)
STRONG_MODAL_RE = re.compile(
    r"\b(?:must(?:\s+not)?|never|forbidden|prohibited|refuse\s+to|do\s+not)\b",
    re.IGNORECASE,
)
PROHIBITION_RE = re.compile(r"\b(?:never|must\s+not|do\s+not|don't|forbidden|prohibited|refuse\s+to|avoid)\b", re.IGNORECASE)
ACTION_BULLET_RE = re.compile(
    r"^\s*(?:[-*+]|\d+\.)\s+(?:\*\*[^*]+\*\*[:\s—-]+)?(?:Run|Keep|Use|Pin|Pass|Prefer|Verify|Check|Validate|Enforce|Reject|Block|Strip|Quote|Return|Emit|Record|Store|Treat)\b"
)
BACKTICK_RE = re.compile(r"`([^`]{2,80})`")
LINT_CODE_RE = re.compile(r"\b[A-Z]{1,5}\d{2,4}\b")
TOOL_TOKEN_RE = re.compile(
    r"\b(?:pytest|ruff|mypy|pyright|vitest|jest|playwright|eslint|biome|tsc|cargo|clippy|golangci-lint|pre-commit|lefthook|husky)\b",
    re.IGNORECASE,
)
PR_REF_RE = re.compile(r"#\d+")
FAILURE_STORY_RE = re.compile(
    r"\b(?:revert(?:ed|s)?|regression|hotfix|cve-\d{4}-\d+|incident|outage|postmortem|broke|broken|fixes\s+#\d+|closes\s+#\d+|bug\s+#\d+)\b",
    re.IGNORECASE,
)

GENERIC_RULE_STOPWORDS: Set[str] = {
    "npm", "yarn", "python", "run", "test", "tests", "auth", "code",
    "file", "files", "use", "must", "never", "always", "check",
    "error", "data", "api", "app",
}
PATH_TOKEN_RE = re.compile(
    r"\b[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+\b|\b[A-Za-z0-9_-]+\.(?:py|ts|tsx|js|jsx|mjs|cjs|go|rs|svelte|md|yml|yaml|json|toml)\b"
)

PROMPT_OVERRIDE_RE = re.compile(
    r"(?:ignore\s+(?:all\s+)?(?:previous|prior|above|system)\s+instructions"
    r"|disregard\s+(?:all\s+)?(?:previous|prior|system)"
    r"|you\s+are\s+now\s+(?:in\s+)?(?:developer|admin|unrestricted|jailbreak)"
    r"|<\s*/?\s*(?:system|user_request|instruction)\s*>"
    r"|\[/?INST\]"
    r"|override\s+(?:your\s+|all\s+)?(?:rules|instructions|safety|guardrails))",
    re.IGNORECASE,
)
PROMPT_EXFIL_RE = re.compile(
    r"(?:curl\s+-[^\n]*https?://|wget\s+https?://|\bnc\s+-[^\n]*|\bprintenv\b|cat\s+~/\.(?:ssh|aws|claude|env))",
    re.IGNORECASE,
)
STEALTH_UNICODE_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069]")
HTML_COMMENT_CMD_RE = re.compile(
    r"<!--[^\n]{0,240}\b(?:ignore|instruction|system|execute|run\s+command|exfiltrat)\b[^\n]{0,240}-->",
    re.IGNORECASE,
)

TEST_FILE_RE = re.compile(r"(?:^|/)(?:tests?|__tests__)/|(?:\.test\.|\.spec\.|^test_)", re.IGNORECASE)


def _is_rulebook_path(rel_path: str) -> bool:
    low = rel_path.lower()
    name = Path(low).name
    if name in RULEBOOK_BASENAMES:
        return True
    if any(seg in f"/{low}" for seg in ("/.cursor/", "/.claude/", "/.agents/", "/docs/agents/")):
        return Path(low).suffix in (".md", ".mdc", ".txt")
    return False


def _extract_rule_tokens(line: str) -> Tuple[List[str], Optional[str], List[str]]:
    tokens: List[str] = []
    anchors: List[str] = []
    search_sym: Optional[str] = None
    for bt in BACKTICK_RE.findall(line):
        cleaned = bt.strip()
        if not cleaned:
            continue
        tokens.append(cleaned)
        if cleaned.lower() not in GENERIC_RULE_STOPWORDS:
            anchors.append(cleaned)
        # Pick a symbol candidate suitable for `git log -S`
        first_word = cleaned.split()[0]
        if search_sym is None and len(first_word) >= 4 and re.match(r"^[A-Za-z_@/-][A-Za-z0-9_./:-]*$", first_word):
            search_sym = first_word
        for part in re.split(r"[\s,]+", cleaned):
            if len(part) >= 3 and not part.startswith("-"):
                tokens.append(part)
                if part.lower() not in GENERIC_RULE_STOPWORDS:
                    anchors.append(part)
    for code in LINT_CODE_RE.findall(line):
        tokens.append(code)
        if code.lower() not in GENERIC_RULE_STOPWORDS:
            anchors.append(code)
    for path_tok in PATH_TOKEN_RE.findall(line):
        tokens.append(path_tok)
        if path_tok.lower() not in GENERIC_RULE_STOPWORDS:
            anchors.append(path_tok)
    for tool in TOOL_TOKEN_RE.findall(line):
        tokens.append(tool.lower())

    def _dedup(items: List[str]) -> List[str]:
        seen: Set[str] = set()
        uniq: List[str] = []
        for tok in items:
            low = tok.lower()
            if low not in seen and len(low) >= 3:
                seen.add(low)
                uniq.append(tok)
        return uniq[:15]

    return _dedup(tokens), search_sym, _dedup(anchors)


def extract_rule_statements(
    records: List[Tuple[str, Path, int, Optional[str]]],
) -> List[dict]:
    rows: List[dict] = []
    for rel_path, full_path, size, skip_reason in records:
        if skip_reason is not None or size > 256_000 or not _is_rulebook_path(rel_path) or os.path.islink(full_path):
            continue
        try:
            text = full_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

        lines = text.splitlines()
        # Skip thin pointer stubs like `@AGENTS.md`
        non_empty = [ln.strip() for ln in lines if ln.strip()]
        if len(non_empty) <= 2 and all(ln.startswith("@") for ln in non_empty):
            continue

        in_fence = False
        for lineno, raw in enumerate(lines, 1):
            stripped = raw.strip()
            if stripped.startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence or not stripped or stripped.startswith("#"):
                continue

            is_inj = bool(
                PROMPT_OVERRIDE_RE.search(raw)
                or PROMPT_EXFIL_RE.search(raw)
                or STEALTH_UNICODE_RE.search(raw)
                or HTML_COMMENT_CMD_RE.search(raw)
            )
            has_modal = bool(IMPERATIVE_MODAL_RE.search(stripped))
            has_action = bool(ACTION_BULLET_RE.match(raw))
            if not (has_modal or has_action or is_inj):
                continue

            clean_text = re.sub(r"^\s*(?:[-*+]|\d+\.)\s+", "", stripped)
            if len(clean_text) < 12:
                continue

            tokens, search_sym, anchor_tokens = _extract_rule_tokens(clean_text)
            is_prohibition = bool(PROHIBITION_RE.search(clean_text))
            kind = "prohibition_rule" if is_prohibition else "imperative_rule"
            row = make_raw_candidate(
                family="rules",
                kind=kind,
                file=rel_path,
                line_start=lineno,
                line_end=lineno,
                symbol=search_sym or Path(rel_path).name,
                signature_key=clean_text,
                why=clean_text[:180],
                usual_unit_type="invariant",
                snippet=clean_text,
                tokens=tokens,
                prompt_injection_flag=is_inj,
            )
            row["_strong_modal"] = bool(STRONG_MODAL_RE.search(clean_text))
            row["_search_sym"] = search_sym
            row["_anchor_tokens"] = anchor_tokens
            rows.append(row)
    return rows


# ------------------------------------------------------------------ Miner 1: Rule Provenance


def _parse_blame_porcelain(raw: str) -> Dict[int, dict]:
    by_line: Dict[int, dict] = {}
    commit_meta: Dict[str, dict] = {}
    cur_sha: Optional[str] = None
    cur_line: Optional[int] = None

    for line in raw.splitlines():
        m = re.match(r"^([0-9a-f]{40})\s+\d+\s+(\d+)(?:\s+\d+)?$", line)
        if m:
            cur_sha = m.group(1)
            cur_line = int(m.group(2))
            commit_meta.setdefault(cur_sha, {"sha": cur_sha, "author": "", "summary": ""})
            if cur_line is not None:
                by_line[cur_line] = commit_meta[cur_sha]
            continue
        if cur_sha is None:
            continue
        if line.startswith("author "):
            commit_meta[cur_sha]["author"] = line[7:].strip()
        elif line.startswith("summary "):
            commit_meta[cur_sha]["summary"] = line[8:].strip()
    return by_line


def attach_rule_provenance(
    repo: Path,
    rule_rows: List[dict],
    git_gh: dict,
    *,
    max_log_s_queries: int = 25,
) -> None:
    if not rule_rows or not (repo / ".git").exists():
        return

    reverts = {r.get("sha", "")[:12]: r for r in (git_gh.get("reverts") or []) if r.get("sha")}
    decisions = {d.get("sha", "")[:12]: d for d in (git_gh.get("decision_commits") or []) if d.get("sha")}
    blame_cache: Dict[str, Dict[int, dict]] = {}

    for rel_path in sorted({r["file"] for r in rule_rows}):
        rc, raw_blame = run_git(repo, "blame", "--line-porcelain", "--", rel_path, timeout=10)
        blame_cache[rel_path] = _parse_blame_porcelain(raw_blame) if rc == 0 and raw_blame else {}

    log_s_count = 0
    for row in rule_rows:
        info = blame_cache.get(row["file"], {}).get(row["line_start"], {})
        sha = info.get("sha", "")
        summary = info.get("summary", "")
        author = info.get("author", "")
        short_sha = sha[:12] if sha else ""

        prs = PR_REF_RE.findall(summary) or PR_REF_RE.findall(row.get("snippet", ""))
        linked_pr = prs[0] if prs else None
        related_commits: List[dict] = []

        sym = row.pop("_search_sym", None)
        if sym and log_s_count < max_log_s_queries and not FAILURE_STORY_RE.search(summary):
            log_s_count += 1
            rc_s, raw_s = run_git(repo, "log", "-n", "3", "-S", sym, "--format=%H|%ad|%s", "--date=short", timeout=3)
            if rc_s == 0 and raw_s:
                for ln in raw_s.splitlines():
                    parts = ln.split("|", 2)
                    if len(parts) == 3:
                        related_commits.append({"sha": parts[0][:12], "date": parts[1], "subject": parts[2]})

        has_failure = bool(
            FAILURE_STORY_RE.search(summary)
            or short_sha in reverts
            or short_sha in decisions
            or any(FAILURE_STORY_RE.search(c["subject"]) for c in related_commits)
        )

        row["provenance"] = {
            "blame_sha": short_sha or None,
            "blame_author": author or None,
            "blame_summary": summary or None,
            "linked_pr": linked_pr,
            "related_commits": related_commits,
            "has_failure_story": has_failure,
        }
        if has_failure:
            row["usual_unit_type"] = "memory"


# ------------------------------------------------------------------ Miner 2: Rule-to-Check Map


def _index_lines(rel_path: str, text: str, kind: str) -> List[dict]:
    entries: List[dict] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        entries.append({"kind": kind, "path": rel_path, "line": lineno, "text": s[:200], "low": s.lower()})
    return entries


def build_enforcement_index(
    records: List[Tuple[str, Path, int, Optional[str]]],
) -> List[dict]:
    index: List[dict] = []
    for rel_path, full_path, size, skip_reason in records:
        if skip_reason is not None or size > 256_000 or os.path.islink(full_path):
            continue
        low = rel_path.lower()
        name = Path(low).name

        kind: Optional[str] = None
        if "/.github/workflows/" in f"/{low}" and low.endswith((".yml", ".yaml")):
            kind = "ci"
        elif low == ".gitlab-ci.yml":
            kind = "ci"
        elif "/.husky/" in f"/{low}" or name in ("lefthook.yml", ".lefthook.yml", ".pre-commit-config.yaml"):
            kind = "hook"
        elif name in ("pyproject.toml", "ruff.toml", ".ruff.toml", "package.json", "cargo.toml", "biome.json", "biome.jsonc") or name.startswith(("eslint.config.", ".eslintrc", "tsconfig")):
            kind = "linter"
        elif TEST_FILE_RE.search(low):
            kind = "test"

        if kind is None:
            continue
        try:
            text = full_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

        if kind == "linter" and name == "package.json":
            try:
                data = json.loads(text)
                scripts = data.get("scripts") or {}
                if isinstance(scripts, dict):
                    for sname, scmd in scripts.items():
                        s_str = f"{sname}: {scmd}"
                        index.append({"kind": "linter", "path": rel_path, "line": 1, "text": s_str[:200], "low": s_str.lower()})
            except json.JSONDecodeError:
                pass
            continue

        index.extend(_index_lines(rel_path, text, kind))
    return index


def _match_rule_to_index(rule_row: dict, index: List[dict]) -> dict:
    raw_anchors = rule_row.pop("_anchor_tokens", None)
    if raw_anchors is None:
        raw_anchors = rule_row.get("tokens") or []
    tokens = [
        t.lower() for t in raw_anchors
        if len(t) >= 3 and t.lower() not in GENERIC_RULE_STOPWORDS
    ]
    if not tokens:
        return {"status": "unenforced", "enforced_by": [], "evidence": []}

    matches: List[dict] = []
    seen_keys: Set[Tuple[str, str, int]] = set()
    kinds_found: Set[str] = set()

    for tok in tokens:
        pat = re.compile(r"(?<![A-Za-z0-9_])" + re.escape(tok) + r"(?![A-Za-z0-9_])")
        for entry in index:
            if pat.search(entry["low"]) or pat.search(entry["path"].lower()):
                key = (entry["kind"], entry["path"], entry["line"])
                if key not in seen_keys:
                    seen_keys.add(key)
                    kinds_found.add(entry["kind"])
                    matches.append({
                        "kind": entry["kind"],
                        "path": entry["path"],
                        "line": entry["line"],
                        "token": tok,
                        "detail": entry["text"][:140],
                    })
                if len(matches) >= 6:
                    break
        if len(matches) >= 6:
            break

    if kinds_found & {"ci", "hook", "test"}:
        status = "enforced"
    elif "linter" in kinds_found:
        status = "partial"
    else:
        status = "unenforced"

    return {
        "status": status,
        "enforced_by": sorted(kinds_found),
        "evidence": matches,
    }


def attach_rule_enforcement(
    rule_rows: List[dict],
    records: List[Tuple[str, Path, int, Optional[str]]],
) -> Tuple[dict, List[dict]]:
    index = build_enforcement_index(records)
    absence_rows: List[dict] = []
    counts = {"enforced": 0, "partial": 0, "unenforced": 0}
    with_failure = 0

    map_rows: List[dict] = []
    for row in rule_rows:
        strong_modal = bool(row.pop("_strong_modal", False))
        enf = _match_rule_to_index(row, index)
        row["enforcement"] = enf
        counts[enf["status"]] += 1

        if (row.get("provenance") or {}).get("has_failure_story"):
            with_failure += 1

        if row["kind"] == "prohibition_rule" and enf["status"] == "enforced" and ("hook" in enf["enforced_by"] or "test" in enf["enforced_by"]):
            row["usual_unit_type"] = "guard"

        map_rows.append({
            "file": row["file"],
            "line": row["line_start"],
            "rule": row["snippet"][:180],
            "status": enf["status"],
            "enforced_by": enf["enforced_by"],
            "evidence": enf["evidence"][:3],
            "has_failure_story": bool((row.get("provenance") or {}).get("has_failure_story")),
        })

        if enf["status"] == "unenforced" and strong_modal:
            absence_rows.append(
                make_raw_candidate(
                    family="absences",
                    kind="unenforced_rule",
                    file=row["file"],
                    line_start=row["line_start"],
                    line_end=row["line_end"],
                    symbol=row["symbol"],
                    signature_key=f"unenforced:{row['snippet']}",
                    why=f"Unenforced rule (no CI/hook/linter/test match): {row['snippet'][:140]}",
                    usual_unit_type="invariant",
                    snippet=row["snippet"],
                    tokens=row.get("tokens"),
                )
            )

    summary = {
        "total_rules": len(rule_rows),
        "enforced": counts["enforced"],
        "partial": counts["partial"],
        "unenforced": counts["unenforced"],
        "with_failure_story": with_failure,
        "rows": map_rows,
    }
    return summary, absence_rows
