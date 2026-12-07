#!/usr/bin/env python3
"""One command that runs every check this workspace has.

    python tools/check.py            run everything
    python tools/check.py --list     list the checks
    python tools/check.py --only indexed,paths

Exit code 0 means every check passed. Standard library only.
"""
from __future__ import annotations

import argparse
import contextlib
import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wscommon as ws  # noqa: E402


# ---------------------------------------------------------------- checks ----
# Each check takes the repo root and returns a list of problem strings.

def check_frontmatter(root: Path) -> list[str]:
    problems = []
    for p in ws.iter_markdown(root, ws.DOC_DIRS):
        if p.name in ws.EXEMPT_NAMES or ws.is_agent_file(root, p):
            continue
        text = p.read_text(encoding="utf-8")
        fm = ws.parse_frontmatter(text)
        r = ws.rel(root, p)
        if fm is None:
            problems.append(f"{r}: no frontmatter")
            continue
        for k in ws.REQUIRED_KEYS:
            if k not in fm or fm[k] in ("", []):
                problems.append(f"{r}: frontmatter missing `{k}`")
        kind = fm.get("kind")
        if kind and kind not in ws.KINDS:
            problems.append(f"{r}: kind `{kind}` not one of {sorted(ws.KINDS)}")
        in_decisions = p.relative_to(root).parts[0] == "decisions"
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
    return [p for p in files if p.suffix.lower() in exts and p.exists() and "__pycache__" not in p.parts]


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


CHECKS = [
    ("layout", check_layout),
    ("frontmatter", check_frontmatter),
    ("indexed", check_indexed),
    ("paths", check_paths),
    ("line-endings", check_line_endings),
    ("reserved-names", check_reserved_names),
    ("skills", check_skills),
    ("private", check_private),
    ("secrets", check_secrets),
    ("tests", check_tests),
]


def run(root: Path, only: set[str] | None = None) -> int:
    failed = 0
    for name, fn in CHECKS:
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
    ap.add_argument("--list", action="store_true", help="list the checks and exit")
    ap.add_argument("--only", help="comma-separated check names to run")
    ap.add_argument("--root", type=Path, default=ws.ROOT, help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    if a.list:
        for name, _ in CHECKS:
            print(name)
        return 0
    only = set(a.only.split(",")) if a.only else None
    return run(a.root.resolve(), only)


if __name__ == "__main__":
    sys.exit(main())
