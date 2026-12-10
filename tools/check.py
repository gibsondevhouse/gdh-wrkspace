#!/usr/bin/env python3
"""One command that runs every check this workspace has.

    python tools/check.py            run everything on the public workspace
    python tools/check.py --private  run everything on the private workspace
    python tools/check.py --list     list the checks
    python tools/check.py --only indexed,paths

Exit code 0 means every check passed. Standard library only.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wscommon as ws  # noqa: E402


# ---------------------------------------------------------------- checks ----
# Each check takes the repo root and returns a list of problem strings.

def _validate_doc_frontmatter(r: str, fm: dict | None, allowed_kinds: set[str], in_decisions: bool) -> list[str]:
    if fm is None:
        return [f"{r}: no frontmatter"]
    problems = []
    for k in ws.REQUIRED_KEYS:
        if k not in fm or fm[k] in ("", []):
            problems.append(f"{r}: frontmatter missing `{k}`")
    kind = fm.get("kind")
    if kind and kind not in allowed_kinds:
        problems.append(f"{r}: kind `{kind}` not one of {sorted(allowed_kinds)}")
    allowed = ws.DECISION_STATUSES if in_decisions else ws.DOC_STATUSES
    st = fm.get("status")
    if st and st not in allowed:
        problems.append(f"{r}: status `{st}` not one of {sorted(allowed)}")
    if in_decisions and kind and kind != "decision":
        problems.append(f"{r}: a file in decisions/ must have kind `decision`")
    for k in ("created", "updated"):
        v = fm.get(k)
        if isinstance(v, str) and v and not ws.DATE_RE.match(v):
            problems.append(f"{r}: `{k}` must be YYYY-MM-DD, got `{v}`")
    return problems


def check_frontmatter(root: Path) -> list[str]:
    problems = []
    for p in ws.iter_markdown(root, ws.DOC_DIRS):
        if p.name in ws.EXEMPT_NAMES or ws.is_agent_file(root, p):
            continue
        fm = ws.parse_frontmatter(p.read_text(encoding="utf-8"))
        in_decisions = p.relative_to(root).parts[0] == "decisions"
        problems += _validate_doc_frontmatter(ws.rel(root, p), fm, ws.KINDS, in_decisions)
    return problems


def check_indexed(root: Path) -> list[str]:
    index = root / "INDEX.md"
    if not index.exists():
        return ["INDEX.md is missing"]
    text = index.read_text(encoding="utf-8")
    problems = []
    for p in ws.iter_markdown(root, ws.DOC_DIRS):
        if p.name in ws.EXEMPT_NAMES or p.name.startswith("_") or ws.is_agent_file(root, p):
            continue
        # A study's supporting files are reached through its note.
        parts = p.relative_to(root).parts
        if parts[0] == "studies" and p.name != "note.md":
            continue
        r = ws.rel(root, p)
        if f"]({r})" not in text:
            problems.append(f"{r}: not linked from INDEX.md")
    return problems


def check_paths(root: Path) -> list[str]:
    problems = []
    for p in ws.iter_markdown(root, ws.SHIPPED_DIRS) + [root / n for n in ("README.md", "AGENTS.md", "INDEX.md")]:
        if not p.exists():
            continue
        for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if ws.PERSONAL_PATH_RE.search(line):
                problems.append(f"{ws.rel(root, p)}:{i}: personal absolute path; put it in config/settings.local.json")
    return problems


def _tracked_files(root: Path) -> list[str] | None:
    try:
        out = subprocess.run(
            ["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    return [f for f in out.decode("utf-8", "replace").split("\0") if f]


def _text_candidates(root: Path) -> list[Path]:
    tracked = _tracked_files(root)
    if tracked is None:
        files = []
        for d in ws.SHIPPED_DIRS:
            if (root / d).exists():
                files += [p for p in (root / d).rglob("*") if p.is_file()]
        files += [p for p in root.iterdir() if p.is_file()]
    else:
        files = [root / f for f in tracked]
    exts = {".md", ".py", ".json", ".js", ".ts", ".txt", ".yml", ".yaml", ".toml", ".css", ".html", ".sh", ""}
    return [p for p in files if p.suffix.lower() in exts and p.exists() and not ws.is_ignored_path(p)]


def check_line_endings(root: Path) -> list[str]:
    problems = []
    for p in _text_candidates(root):
        data = p.read_bytes()
        if b"\r\n" in data:
            problems.append(f"{ws.rel(root, p)}: CRLF line endings; must be LF")
    return problems


def check_reserved_names(root: Path) -> list[str]:
    problems = []
    for d in ws.SHIPPED_DIRS:
        base = root / d
        if not base.exists():
            continue
        for p in base.rglob("*"):
            if ws.is_ignored_path(p):
                continue
            if p.name in ws.RESERVED_NAMES:
                problems.append(f"{ws.rel(root, p)}: `{p.name}` is only allowed at the repo root")
    return problems


def check_skills(root: Path) -> list[str]:
    """Every skill passes the specification and the house rules (tools/validate.py)."""
    import validate
    if not (root / "agentkit" / "skills").exists():
        return ["agentkit/skills/ is missing"]
    problems = []
    for label, errors, _warnings in validate.validate(root):
        problems += [f"{label}: {e}" for e in errors]
    return problems


_HEX_COMMIT_RE = re.compile(r"^[0-9a-fA-F]{7,40}$")
_CITATION_RE = re.compile(r"(?:[A-Za-z0-9_./-]+\.[A-Za-z0-9]+:\d+|`[0-9a-f]{7,40}`|#\d+)")
_TOKEN_EST_RE = re.compile(r"\b\d[\d,.\-~kKmM]*\s*tokens?\b", re.IGNORECASE)
_TURN_EST_RE = re.compile(r"\b\d[\d\-~]*\s*turns?\b", re.IGNORECASE)
_CLONE_ARTIFACT_DIRS = ("node_modules", ".venv", "venv", ".next", ".turbo", "target")
_STAGE_FOLDERS = {"staging", "active-teardown", "contributing", "_sandbox"}
_LEGACY_TEARDOWN_SLUGS = frozenset({
    "comfy-org__comfy-mcp",
    "kanakkholwal__baby-ui",
    "kanakkholwal__college-ecosystem",
    "kanakkholwal__orbit",
})
_VALID_RUN_STATUSES = {"planned", "in_progress", "completed", "partial"}
_HEX64_RE = re.compile(r"^[0-9a-fA-F]{64}$")


def _validate_agent_common(
    root: Path,
    path: Path,
    *,
    require_tools_model_sections: bool,
    require_source_meta: bool,
) -> list[str]:
    import validate
    return validate.check_agent(
        path,
        require_tools_model_sections=require_tools_model_sections,
        require_source_meta=require_source_meta,
        label=ws.rel(root, path),
    )


def check_agents(root: Path) -> list[str]:
    problems: list[str] = []
    targets: list[tuple[Path, bool]] = []
    ak_agents = root / "agentkit" / "agents"
    if ak_agents.is_dir():
        for p in sorted(ak_agents.glob("*.md")):
            if p.name not in ws.EXEMPT_NAMES and not p.name.startswith("_"):
                targets.append((p, False))
    studies = root / "studies"
    if studies.is_dir():
        for p in sorted(studies.glob("*/agents/*.md")):
            if p.name not in ws.EXEMPT_NAMES and not p.name.startswith("_"):
                targets.append((p, True))
    for p, req_meta in targets:
        problems += _validate_agent_common(
            root, p, require_tools_model_sections=False, require_source_meta=req_meta
        )
    return problems


def check_private(root: Path) -> list[str]:
    tracked = _tracked_files(root)
    if tracked is None:
        return []  # not a git repo yet; nothing can be tracked
    problems = []
    for f in tracked:
        top = f.split("/", 1)[0]
        if top in ws.PRIVATE_DIRS and f != f"{top}/README.md":
            problems.append(f"{f}: tracked by git but {top}/ is private")
        if f.startswith("config/") and ".local." in f:
            problems.append(f"{f}: per-machine settings must not be tracked")
    return problems


def check_secrets(root: Path) -> list[str]:
    problems = []
    for p in _text_candidates(root):
        if p.name in ("check.py", "wscommon.py", "test_check.py"):
            continue
        for i, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if ws.SECRET_RE.search(line):
                problems.append(f"{ws.rel(root, p)}:{i}: looks like a secret")
    return problems


def check_layout(root: Path) -> list[str]:
    problems = []
    for d in ws.LAYOUT_DIRS:
        p = root / d
        if not p.is_dir():
            problems.append(f"{d}/: missing (documented in docs/layout.md)")
        elif not (p / "README.md").exists():
            problems.append(f"{d}/README.md: missing; every documented folder has one")
    for n in ("README.md", "AGENTS.md", "CLAUDE.md", "INDEX.md", "LICENSE", ".gitattributes", ".gitignore", ".editorconfig"):
        if not (root / n).exists():
            problems.append(f"{n}: missing at the root")
    return problems


def check_tests(root: Path) -> list[str]:
    suite = unittest.defaultTestLoader.discover(str(root / "tools" / "tests"), top_level_dir=str(root / "tools"))
    with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
        result = unittest.TextTestRunner(stream=sink, verbosity=0).run(suite)
    problems = [f"test: {t.id()}" for t, _ in result.failures + result.errors]
    if result.testsRun == 0:
        problems.append("tests: none found in tools/tests/")
    return problems


# -------------------------------------------------------- private checks ----
# Run against the private workspace (`gdh-dev` or `private/`) with `--private`.

TEXT_EXTS = {".md", ".py", ".json", ".js", ".ts", ".txt", ".yml", ".yaml", ".toml", ".css", ".html", ".sh", ""}


def _unignored_files(root: Path) -> list[str] | None:
    if not (root / ".git").exists():
        return None
    try:
        out = subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
            cwd=root, capture_output=True, check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    return [f for f in out.decode("utf-8", "replace").split("\0") if f]


def _private_text_candidates(proot: Path) -> list[Path]:
    listed = _unignored_files(proot)
    if listed is None:
        files = []
        for d in ws.PRIVATE_DOC_DIRS:
            if (proot / d).exists():
                files += [p for p in (proot / d).rglob("*") if p.is_file()]
        if (proot / "clones" / "README.md").is_file():
            files.append(proot / "clones" / "README.md")
        files += [p for p in proot.iterdir() if p.is_file()]
    else:
        files = [proot / f for f in listed]
    return [p for p in files if p.suffix.lower() in TEXT_EXTS and p.exists() and not ws.is_ignored_path(p)]


def check_private_layout(proot: Path) -> list[str]:
    if not proot.is_dir():
        return [f"{proot}: private workspace root does not exist"]
    problems = []
    for d in ws.PRIVATE_LAYOUT_DIRS:
        p = proot / d
        if not p.is_dir():
            problems.append(f"{d}/: missing in private workspace")
        elif not (p / "README.md").exists():
            problems.append(f"{d}/README.md: missing; every documented folder has one")
    for n in ("README.md", "AGENTS.md", "CLAUDE.md", "INDEX.md", ".gitattributes", ".gitignore", ".editorconfig"):
        if not (proot / n).exists():
            problems.append(f"{n}: missing at the root")
    for n in ("people/INDEX.md", "people/identities.json", "projects/INDEX.md"):
        if not (proot / n).exists():
            problems.append(f"{n}: missing")
    return problems


def _is_legacy_append_only(parts: tuple[str, ...], fm: dict | None) -> bool:
    """Append-only snapshots and growth notes written before the 2026-12-07 split
    carry the pre-split schema and must not be rewritten (gdh-dev/AGENTS.md)."""
    if fm is None or "title" in fm:
        return False
    if "snapshots" in parts and ("handle" in fm or "team" in fm):
        stamp = fm.get("last_updated") or fm.get("first_seen") or ""
        return isinstance(stamp, str) and bool(ws.DATE_RE.match(stamp)) and stamp < "2026-12-07"
    if parts[:2] == ("xp", "growth"):
        stamp = fm.get("date") or ""
        return (
            isinstance(stamp, str)
            and bool(ws.DATE_RE.match(stamp))
            and stamp < "2026-12-07"
            and all(fm.get(k) for k in ("repo", "kind", "rubric_version"))
        )
    return False


def check_private_frontmatter(proot: Path) -> list[str]:
    problems = []
    for p in ws.iter_markdown(proot, ws.PRIVATE_DOC_DIRS):
        if p.name in ws.EXEMPT_NAMES or ws.is_agent_file(proot, p):
            continue
        parts = p.relative_to(proot).parts
        # Verbatim generalized decision originals kept for historical context.
        if parts[:3] == ("projects", "_shared", "decisions"):
            continue
        fm = ws.parse_frontmatter(p.read_text(encoding="utf-8"))
        if _is_legacy_append_only(parts, fm):
            continue
        problems += _validate_doc_frontmatter(ws.rel(proot, p), fm, ws.PRIVATE_KINDS, "decisions" in parts)
    return problems


def check_private_indexed(proot: Path) -> list[str]:
    root_idx = proot / "INDEX.md"
    people_idx = proot / "people" / "INDEX.md"
    projects_idx = proot / "projects" / "INDEX.md"
    missing = [ws.rel(proot, p) for p in (root_idx, people_idx, projects_idx) if not p.exists()]
    if missing:
        return [f"{m} is missing" for m in missing]
    root_text = root_idx.read_text(encoding="utf-8")
    people_text = people_idx.read_text(encoding="utf-8")
    projects_text = projects_idx.read_text(encoding="utf-8")
    problems = []
    for sub in ("people/INDEX.md", "projects/INDEX.md"):
        if f"]({sub})" not in root_text:
            problems.append(f"{sub}: not linked from INDEX.md")
    for p in ws.iter_markdown(proot, ws.PRIVATE_DOC_DIRS):
        parts = p.relative_to(proot).parts
        if p.name in ws.EXEMPT_NAMES or p.name == "INDEX.md" or ws.is_agent_file(proot, p):
            continue
        if "snapshots" in parts:
            continue
        r = ws.rel(proot, p)
        linked = f"]({r})" in root_text
        if not linked and parts[0] == "people":
            linked = f"]({ws.rel(proot / 'people', p)})" in people_text
        if not linked and parts[0] == "projects":
            linked = f"]({ws.rel(proot / 'projects', p)})" in projects_text
        if not linked and parts[0] == "projects" and len(parts) > 3 and parts[2] == "repos":
            repos_idx = proot / "projects" / parts[1] / "repos" / "INDEX.md"
            if repos_idx.exists():
                repos_idx_linked = (
                    f"]({ws.rel(proot, repos_idx)})" in root_text
                    or f"]({ws.rel(proot / 'projects', repos_idx)})" in projects_text
                )
                if repos_idx_linked:
                    linked = f"]({ws.rel(repos_idx.parent, p)})" in repos_idx.read_text(encoding="utf-8")
        if not linked:
            problems.append(f"{r}: not linked from INDEX.md, people/INDEX.md or projects/INDEX.md")
    return problems


def check_private_line_endings(proot: Path) -> list[str]:
    problems = []
    for p in _private_text_candidates(proot):
        if b"\r\n" in p.read_bytes():
            problems.append(f"{ws.rel(proot, p)}: CRLF line endings; must be LF")
    return problems


def check_private_reserved_names(proot: Path) -> list[str]:
    problems = []
    for d in ws.PRIVATE_DOC_DIRS:
        base = proot / d
        if not base.exists():
            continue
        for p in base.rglob("*"):
            if ws.is_ignored_path(p):
                continue
            if p.name in ws.RESERVED_NAMES:
                problems.append(f"{ws.rel(proot, p)}: `{p.name}` is only allowed at the repo root")
    return problems


def check_private_skills(proot: Path) -> list[str]:
    """Every private project skill passes the Agent Skills specification."""
    import validate
    projects = proot / "projects"
    if not projects.is_dir():
        return []
    problems = []
    patterns = (
        (sorted(projects.glob("*/skills/*/SKILL.md")), 2, False),
        (sorted(projects.glob("*/repos/*/skills/*/SKILL.md")), 4, True),
    )
    for matches, proj_depth, is_generated in patterns:
        for skill_md in matches:
            proj_dir = skill_md.parents[proj_depth]
            skill_dir = skill_md.parent
            if proj_dir.name.startswith("_") or skill_dir.name.startswith("_"):
                continue
            errors, _warnings = validate.check_skill(
                skill_dir,
                house=(proj_dir.name == "teardown-lab"),
                generated=is_generated,
            )
            label = ws.rel(proot, skill_dir)
            problems += [f"{label}: {e}" for e in errors]
    return problems


def check_private_agents(proot: Path) -> list[str]:
    projects = proot / "projects"
    if not projects.is_dir():
        return []
    problems: list[str] = []
    patterns = (
        (sorted(projects.glob("*/agents/*.md")), 1, False),
        (sorted(projects.glob("*/repos/*/agents/*.md")), 3, True),
    )
    for matches, proj_depth, is_generated in patterns:
        for agent_md in matches:
            proj_dir = agent_md.parents[proj_depth]
            if proj_dir.name.startswith("_") or agent_md.name in ws.EXEMPT_NAMES or agent_md.name.startswith("_"):
                continue
            strict = is_generated or proj_dir.name == "teardown-lab"
            problems += _validate_agent_common(
                proot,
                agent_md,
                require_tools_model_sections=strict,
                require_source_meta=is_generated,
            )
    return problems


def _git_porcelain(repo: Path) -> list[str]:
    try:
        res = subprocess.run(
            ["git", "-C", str(repo), "status", "--porcelain=v1"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except OSError:
        return []
    if res.returncode != 0:
        return []
    return [line for line in res.stdout.splitlines() if line.strip()]


def _extract_section(text: str, heading: str) -> str:
    in_sec = False
    out: list[str] = []
    for line in text.splitlines():
        if line.startswith("## "):
            if in_sec:
                break
            if line.strip() == heading:
                in_sec = True
                continue
        elif in_sec:
            out.append(line)
    return "\n".join(out)


def _check_clone_stages(proot: Path, td_dir: Path) -> list[str]:
    clones = proot / "clones"
    if not clones.is_dir():
        return []
    problems: list[str] = []
    if (clones / "_MANIFEST.md").exists():
        problems.append("clones/_MANIFEST.md: deprecated manifest must be removed")
    for child in sorted(clones.iterdir()):
        if not child.is_dir() or child.name.startswith(".") or child.name in _STAGE_FOLDERS:
            continue
        if (child / ".git").exists():
            problems.append(f"clones/{child.name}: root clone outside staging/, active-teardown/, or contributing/")

    staging = clones / "staging"
    if staging.is_dir():
        for repo in sorted(staging.iterdir()):
            if not repo.is_dir() or repo.name.startswith("."):
                continue
            for art in _CLONE_ARTIFACT_DIRS:
                if (repo / art).exists():
                    problems.append(f"clones/staging/{repo.name}: contains `{art}` (staging must remain clean)")
            if (repo / ".git").exists() and _git_porcelain(repo):
                problems.append(f"clones/staging/{repo.name}: dirty git working tree in staging/")

    active = clones / "active-teardown"
    if active.is_dir():
        for repo in sorted(active.iterdir()):
            if not repo.is_dir() or repo.name.startswith("."):
                continue
            has_art = any((repo / art).exists() for art in _CLONE_ARTIFACT_DIRS)
            dirty_tracked = (
                any(not line.startswith("??") for line in _git_porcelain(repo))
                if (repo / ".git").exists()
                else False
            )
            if has_art or dirty_tracked:
                baseline = clones / "_sandbox" / "baselines" / f"active-teardown--{repo.name}.json"
                evidence_file = td_dir / "repos" / repo.name / "evidence.json"
                install_doc = td_dir / "repos" / repo.name / "install.md"
                if not ((baseline.is_file() or evidence_file.is_file()) and install_doc.is_file()):
                    problems.append(
                        f"clones/active-teardown/{repo.name}: unbaselined/undocumented install artifacts or dirty files "
                        "(require baseline/evidence.json and repos/<slug>/install.md)"
                    )
    return problems


def _check_teardown_sync_and_hooks(proot: Path, td_dir: Path) -> list[str]:
    clones = proot / "clones"
    if not (clones / "AGENTS.md").is_file():
        return []
    problems: list[str] = []
    import sync
    suite = sync.Suite("teardown-lab", td_dir, clones, sync.project_destinations(td_dir), True)
    entries, _notes = sync.compare(suite)
    for e in entries:
        if e.state in ("differs", "suite_only", "target_only"):
            problems.append(f"teardown-lab sync drift ({e.state}): {e.unit}")
    if (td_dir / "hooks" / "guard_install.py").is_file():
        hook_dst = clones / ".claude" / "hooks" / "guard_install.py"
        settings_dst = clones / ".claude" / "settings.json"
        if not hook_dst.is_file():
            problems.append("clones/.claude/hooks/guard_install.py: missing installed hook")
        if not settings_dst.is_file():
            problems.append("clones/.claude/settings.json: missing settings.json")
        else:
            stext = settings_dst.read_text(encoding="utf-8", errors="replace")
            if "guard_install.py" not in stext:
                problems.append("clones/.claude/settings.json: does not reference guard_install.py")
            if ws.PERSONAL_PATH_RE.search(stext):
                problems.append("clones/.claude/settings.json: personal absolute path; use ${CLAUDE_PROJECT_DIR:-.}")
    return problems


def _commits_match(a: str, b: str) -> bool:
    if not a or not b:
        return False
    return a == b or a.startswith(b) or b.startswith(a)


def _check_repo_substance(proot: Path, td_dir: Path) -> list[str]:
    repos_dir = td_dir / "repos"
    if not repos_dir.is_dir():
        return []
    problems: list[str] = []
    for repo_dir in sorted(repos_dir.iterdir()):
        if not repo_dir.is_dir() or repo_dir.name.startswith(("_", ".")) or "__" not in repo_dir.name:
            continue

        td_md = repo_dir / "teardown.md"
        plan_md = repo_dir / "plan.md"
        inst_md = repo_dir / "install.md"
        playbook_dir = repo_dir / "playbook"
        has_playbook_docs = playbook_dir.is_dir() and any(playbook_dir.glob("*.md"))
        doc_commits: dict[str, str] = {}
        td_text = ""
        inst_text = ""

        if td_md.is_file():
            r = ws.rel(proot, td_md)
            td_text = td_md.read_text(encoding="utf-8")
            fm = ws.parse_frontmatter(td_text) or {}
            src_repo = fm.get("source_repo") or fm.get("metadata.source_repo")
            src_commit = str(fm.get("source_commit") or fm.get("metadata.source_commit") or "")
            if not isinstance(src_repo, str) or not src_repo.strip():
                problems.append(f"{r}: missing `source_repo`")
            if not _HEX_COMMIT_RE.match(src_commit):
                problems.append(f"{r}: `source_commit` must be 7-40 hex chars, got {src_commit!r}")
            else:
                doc_commits[r] = src_commit
            low = td_text.lower()
            for part in ("rulebook", "checks", "proof of done", "skills", "memory", "the loop"):
                if part not in low:
                    problems.append(f"{r}: missing 6-part agent system section `{part}`")
            if len(_CITATION_RE.findall(td_text)) < 5:
                problems.append(f"{r}: needs at least 5 file:line, commit, or PR citations")

        if plan_md.is_file():
            r = ws.rel(proot, plan_md)
            text = plan_md.read_text(encoding="utf-8")
            fm = ws.parse_frontmatter(text) or {}
            src_repo = fm.get("source_repo") or fm.get("metadata.source_repo")
            src_commit = str(fm.get("source_commit") or fm.get("metadata.source_commit") or "")
            if not isinstance(src_repo, str) or not src_repo.strip():
                problems.append(f"{r}: missing `source_repo`")
            if not _HEX_COMMIT_RE.match(src_commit):
                problems.append(f"{r}: `source_commit` must be 7-40 hex chars, got {src_commit!r}")
            else:
                doc_commits[r] = src_commit
            if "## Selectable phases" not in text:
                problems.append(f"{r}: missing `## Selectable phases`")
            if "## Skip list" not in text:
                problems.append(f"{r}: missing `## Skip list`")
            sec = _extract_section(text, "## Selectable phases")
            table_rows = [ln.strip() for ln in sec.splitlines() if ln.strip().startswith("|")]
            data_rows: list[str] = []
            seen_header = False
            for row in table_rows:
                cells = [c.strip() for c in row.strip("|").split("|")]
                if all(re.match(r"^:?-{2,}:?$", c) for c in cells if c):
                    seen_header = True
                    continue
                if not seen_header:
                    seen_header = True
                    continue
                data_rows.append(row)
            for idx, row in enumerate(data_rows, 1):
                if not (_TOKEN_EST_RE.search(row) and _TURN_EST_RE.search(row)):
                    problems.append(f"{r}: phase table row {idx} missing token and/or turn estimate")

        if inst_md.is_file():
            r = ws.rel(proot, inst_md)
            inst_text = inst_md.read_text(encoding="utf-8")
            fm = ws.parse_frontmatter(inst_text) or {}
            src_repo = fm.get("source_repo") or fm.get("metadata.source_repo")
            src_commit = str(fm.get("source_commit") or fm.get("metadata.source_commit") or "")
            if not isinstance(src_repo, str) or not src_repo.strip():
                problems.append(f"{r}: missing `source_repo`")
            if not _HEX_COMMIT_RE.match(src_commit):
                problems.append(f"{r}: `source_commit` must be 7-40 hex chars, got {src_commit!r}")
            else:
                doc_commits[r] = src_commit
            low = inst_text.lower()
            if "command" not in low or "exit" not in low:
                problems.append(f"{r}: must record install command and exit status")
            if "tracked" not in low or "untracked" not in low:
                problems.append(f"{r}: must record tracked and untracked mutations")

        run_json = repo_dir / "run.json"
        evidence_json = repo_dir / "evidence.json"
        is_legacy = (repo_dir.name in _LEGACY_TEARDOWN_SLUGS) and not run_json.is_file()
        has_any_doc = td_md.is_file() or plan_md.is_file() or inst_md.is_file() or has_playbook_docs
        if is_legacy or not has_any_doc:
            continue

        run_rel = ws.rel(proot, repo_dir / "run.json")
        if not run_json.is_file():
            problems.append(f"{run_rel}: missing per-run state file `run.json`")
            continue
        try:
            run_data = json.loads(run_json.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            problems.append(f"{run_rel}: invalid JSON ({exc})")
            continue
        if not isinstance(run_data, dict):
            problems.append(f"{run_rel}: must be a JSON object")
            continue

        if run_data.get("schema_version") != 1:
            problems.append(f"{run_rel}: `schema_version` must be 1")
        if run_data.get("slug") != repo_dir.name:
            problems.append(f"{run_rel}: `slug` ({run_data.get('slug')!r}) must match folder ({repo_dir.name!r})")
        run_commit = str(run_data.get("source_commit") or "")
        if not _HEX_COMMIT_RE.match(run_commit):
            problems.append(f"{run_rel}: `source_commit` must be 7-40 hex chars, got {run_commit!r}")
        else:
            for doc_r, d_commit in doc_commits.items():
                if not _commits_match(run_commit, d_commit):
                    problems.append(f"{doc_r}: `source_commit` ({d_commit}) does not match {run_rel} ({run_commit})")

        run_status = run_data.get("status")
        if run_status not in _VALID_RUN_STATUSES:
            problems.append(f"{run_rel}: `status` ({run_status!r}) must be one of {sorted(_VALID_RUN_STATUSES)}")

        selected = run_data.get("selected_phases")
        skipped = run_data.get("skipped_phases")
        fired = run_data.get("fired_lenses")
        phases = run_data.get("phases")
        if not isinstance(selected, list) or not isinstance(skipped, list) or not isinstance(fired, list) or not isinstance(phases, dict):
            problems.append(f"{run_rel}: `selected_phases`, `skipped_phases`, `fired_lenses` must be lists and `phases` a dict")
            continue

        for lens in fired:
            cid = f"C:{lens}"
            if cid not in selected and cid not in skipped:
                problems.append(f"{run_rel}: fired lens `{lens}` must appear in `selected_phases` or `skipped_phases`")

        if run_status == "completed":
            for p_id in selected:
                p_info = phases.get(p_id)
                if not isinstance(p_info, dict) or p_info.get("status") != "done":
                    problems.append(f"{run_rel}: status is `completed` but selected phase `{p_id}` is not `done`")

        ev_data: dict = {}
        ev_rel = ws.rel(proot, evidence_json)
        if evidence_json.is_file():
            try:
                parsed_ev = json.loads(evidence_json.read_text(encoding="utf-8"))
                if isinstance(parsed_ev, dict):
                    ev_data = parsed_ev
                else:
                    problems.append(f"{ev_rel}: must be a JSON object")
            except (OSError, json.JSONDecodeError) as exc:
                problems.append(f"{ev_rel}: invalid JSON ({exc})")

        phase_a_done = isinstance(phases.get("A"), dict) and phases["A"].get("status") == "done"
        if inst_md.is_file() or phase_a_done:
            if not inst_md.is_file():
                problems.append(f"{ws.rel(proot, inst_md)}: Phase A is done but `install.md` is missing")
            if not evidence_json.is_file():
                problems.append(f"{ev_rel}: Phase A / `install.md` requires `evidence.json`")
            else:
                b_sha = str(((ev_data.get("install") or {}).get("baseline_sha256")) or "")
                if not _HEX64_RE.match(b_sha):
                    problems.append(f"{ev_rel}: missing 64-hex `install.baseline_sha256`")
                elif inst_md.is_file() and b_sha[:12].lower() not in inst_text.lower():
                    problems.append(f"{ws.rel(proot, inst_md)}: must cite baseline SHA-256 prefix `{b_sha[:12]}` from `evidence.json`")

        if td_md.is_file():
            td_rel = ws.rel(proot, td_md)
            if (inst_md.is_file() or phase_a_done) and "(install.md)" not in td_text and "(./install.md)" not in td_text:
                problems.append(f"{td_rel}: must link to `install.md` when Phase A ran")

            cand_sec = _extract_section(td_text, "## Extraction candidates") or _extract_section(td_text, "## Skill and agent candidates")
            if not cand_sec.strip():
                problems.append(f"{td_rel}: missing non-empty `## Extraction candidates` section")

            for p_id in selected:
                if not isinstance(p_id, str) or not p_id.startswith("C:"):
                    continue
                p_info = phases.get(p_id) if isinstance(phases.get(p_id), dict) else {}
                if p_info.get("status") != "done" and run_status != "completed":
                    continue
                pb_rel = p_info.get("playbook")
                if not isinstance(pb_rel, str) or not pb_rel.startswith("playbook/") or not pb_rel.endswith(".md"):
                    problems.append(f"{run_rel}: phase `{p_id}` must record `playbook: playbook/<name>.md`")
                    continue
                pb_path = repo_dir / pb_rel
                if not pb_path.is_file():
                    problems.append(f"{ws.rel(proot, pb_path)}: missing playbook file for `{p_id}`")
                    continue
                pb_text = pb_path.read_text(encoding="utf-8")
                if len(_CITATION_RE.findall(pb_text)) < 2:
                    problems.append(f"{ws.rel(proot, pb_path)}: playbook needs at least 2 file:line, commit, or PR citations")
                if f"({pb_rel})" not in td_text and f"(./{pb_rel})" not in td_text:
                    problems.append(f"{td_rel}: must link to `{pb_rel}` for `{p_id}`")
    return problems


def check_private_teardown_lab(proot: Path) -> list[str]:
    td_dir = proot / "projects" / "teardown-lab"
    if not td_dir.is_dir():
        return []
    return (
        _check_clone_stages(proot, td_dir)
        + _check_teardown_sync_and_hooks(proot, td_dir)
        + _check_repo_substance(proot, td_dir)
    )


def check_private_git(proot: Path) -> list[str]:
    problems = []
    if (proot / ".git").exists():
        tracked = _tracked_files(proot) or []
        for f in tracked:
            top = f.split("/", 1)[0]
            if top == "clones" and f != "clones/README.md":
                problems.append(f"{f}: tracked by git but clones/ is disposable")
            if (f.startswith("config/") and ".local." in f) or f.endswith(".local.md"):
                problems.append(f"{f}: per-machine settings must not be tracked")
            name = f.rsplit("/", 1)[-1]
            if (name == ".env" or name.startswith(".env.")) and name != ".env.example":
                problems.append(f"{f}: environment file must not be tracked")
    for d in ws.PRIVATE_DOC_DIRS:
        base = proot / d
        if not base.is_dir():
            continue
        for git_entry in base.rglob(".git"):
            if ws.is_ignored_path(git_entry):
                continue
            problems.append(f"{ws.rel(proot, git_entry.parent)}: nested .git repository inside {d}/")
    return problems


def check_private_secrets(proot: Path) -> list[str]:
    problems = []
    for p in _private_text_candidates(proot):
        for i, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if ws.SECRET_RE.search(line):
                problems.append(f"{ws.rel(proot, p)}:{i}: looks like a secret")
    return problems


CHECKS = [
    ("layout", check_layout),
    ("frontmatter", check_frontmatter),
    ("indexed", check_indexed),
    ("paths", check_paths),
    ("line-endings", check_line_endings),
    ("reserved-names", check_reserved_names),
    ("skills", check_skills),
    ("agents", check_agents),
    ("private", check_private),
    ("secrets", check_secrets),
    ("tests", check_tests),
]

PRIVATE_CHECKS = [
    ("layout", check_private_layout),
    ("frontmatter", check_private_frontmatter),
    ("indexed", check_private_indexed),
    ("line-endings", check_private_line_endings),
    ("reserved-names", check_private_reserved_names),
    ("skills", check_private_skills),
    ("agents", check_private_agents),
    ("teardown-lab", check_private_teardown_lab),
    ("private", check_private_git),
    ("secrets", check_private_secrets),
]


def run(root: Path, only: set[str] | None = None, checks=None) -> int:
    suite = checks or CHECKS
    failed = 0
    for name, fn in suite:
        if only and name not in only:
            continue
        problems = fn(root)
        mark = "ok  " if not problems else "FAIL"
        print(f"[{mark}] {name}")
        for pr in problems:
            print(f"       {pr}")
        failed += bool(problems)
    print()
    if failed:
        print(f"{failed} check(s) failed.")
        return 1
    print("All checks passed.")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--private", action="store_true", help="check the private workspace (private_root) instead")
    ap.add_argument("--list", action="store_true", help="list the checks and exit")
    ap.add_argument("--only", help="comma-separated check names to run")
    ap.add_argument("--root", type=Path, default=ws.ROOT, help=argparse.SUPPRESS)
    ap.add_argument("--private-root", type=Path, default=None, help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    suite = PRIVATE_CHECKS if a.private else CHECKS
    if a.list:
        for name, _ in suite:
            print(name)
        return 0
    only = set(a.only.split(",")) if a.only else None
    root = a.root.resolve()
    if a.private:
        target = (a.private_root or ws.private_root(root)).resolve()
        return run(target, only, PRIVATE_CHECKS)
    return run(root, only, CHECKS)


if __name__ == "__main__":
    sys.exit(main())
