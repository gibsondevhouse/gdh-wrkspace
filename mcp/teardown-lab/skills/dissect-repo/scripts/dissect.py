#!/usr/bin/env python3
"""Read-only static dissector for a cloned repository.

Standard library only (Python 3.9+). Never executes repo code or build scripts.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, List

IGNORE_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    ".next",
    "dist",
    "build",
    "target",
    ".turbo",
    ".svelte-kit",
}

AGENT_PATTERNS = (
    "AGENTS.md",
    "CLAUDE.md",
    "GEMINI.md",
    ".cursorrules",
    ".cursor",
    ".github/copilot-instructions.md",
    ".agents",
    ".claude",
    ".github/workflows",
    ".husky",
    ".lefthook.yml",
    ".pre-commit-config.yaml",
    "CONTRIBUTING.md",
    "SECURITY.md",
)

MANIFEST_NAMES = {
    "package.json",
    "pnpm-workspace.yaml",
    "turbo.json",
    "pyproject.toml",
    "requirements.txt",
    "Cargo.toml",
    "go.mod",
    "Gemfile",
    "Makefile",
    "Justfile",
    "Dockerfile",
    "docker-compose.yml",
    "docker-compose.yaml",
    "compose.yaml",
}


def run_git(repo: Path, *args: str) -> str:
    res = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return res.stdout.strip()


def walk_repo(repo: Path) -> dict:
    ext_counts: Counter = Counter()
    top_dirs: Counter = Counter()
    manifests: List[str] = []
    tests: List[str] = []
    decisions: List[str] = []
    total_files = 0

    for dirpath, dirnames, filenames in os.walk(repo):
        dirnames[:] = sorted(d for d in dirnames if d not in IGNORE_DIRS)
        rel_dir = Path(dirpath).relative_to(repo)
        for fname in sorted(filenames):
            total_files += 1
            rel_path = (rel_dir / fname).as_posix() if str(rel_dir) != "." else fname
            top = rel_path.split("/", 1)[0]
            top_dirs[top] += 1
            suffix = Path(fname).suffix.lower() or "(no-ext)"
            ext_counts[suffix] += 1

            if fname in MANIFEST_NAMES or fname.startswith("Dockerfile") or fname.startswith("requirements"):
                manifests.append(rel_path)
            lower = rel_path.lower()
            if (
                "/test" in f"/{lower}"
                or "/__tests__/" in f"/{lower}"
                or ".test." in lower
                or ".spec." in lower
                or fname.startswith("test_")
                or fname in ("pytest.ini", "vitest.config.ts", "vitest.config.js", "playwright.config.ts")
            ):
                tests.append(rel_path)
            if "/adr" in f"/{lower}" or "/decisions" in f"/{lower}" or "postmortem" in lower:
                decisions.append(rel_path)

    return {
        "total_files": total_files,
        "top_level_counts": dict(top_dirs.most_common(20)),
        "extensions": dict(ext_counts.most_common(15)),
        "manifests": sorted(manifests)[:50],
        "test_files_count": len(tests),
        "test_sample": sorted(tests)[:25],
        "decision_or_postmortem_docs": sorted(decisions)[:25],
    }


def inspect_agent_surface(repo: Path) -> Dict[str, List[str]]:
    found: Dict[str, List[str]] = {}
    for pat in AGENT_PATTERNS:
        p = repo / pat
        if p.is_file():
            found[pat] = [pat]
        elif p.is_dir():
            items = sorted(
                sub.relative_to(repo).as_posix()
                for sub in p.rglob("*")
                if sub.is_file() and "__pycache__" not in sub.parts
            )
            found[pat] = items[:40]
    return found


def parse_package_jsons(repo: Path, manifest_paths: List[str]) -> List[dict]:
    out = []
    for rel in manifest_paths:
        if Path(rel).name != "package.json":
            continue
        p = repo / rel
        try:
            data = json.loads(p.read_text(encoding="utf-8", errors="replace"))
        except (OSError, json.JSONDecodeError):
            continue
        out.append(
            {
                "path": rel,
                "name": data.get("name"),
                "packageManager": data.get("packageManager"),
                "scripts": data.get("scripts") or {},
                "dependencies": sorted((data.get("dependencies") or {}).keys()),
                "devDependencies": sorted((data.get("devDependencies") or {}).keys()),
            }
        )
    return out[:15]


def git_signals(repo: Path) -> dict:
    if not (repo / ".git").exists():
        return {"is_git": False}
    head = run_git(repo, "rev-parse", "HEAD")
    branch = run_git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    commit_count = run_git(repo, "rev-list", "--count", "HEAD")
    reverts = run_git(repo, "log", "-n", "15", "--grep=revert", "-i", "--oneline")
    recent = run_git(repo, "log", "-n", "15", "--oneline")
    return {
        "is_git": True,
        "head": head,
        "branch": branch,
        "commit_count": int(commit_count) if commit_count.isdigit() else None,
        "origin": run_git(repo, "remote", "get-url", "origin") or None,
        "upstream": run_git(repo, "remote", "get-url", "upstream") or None,
        "recent_reverts": reverts.splitlines() if reverts else [],
        "recent_commits": recent.splitlines() if recent else [],
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("repo", type=Path)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    repo = args.repo.resolve()
    if not repo.is_dir():
        raise SystemExit(f"error: directory not found: {repo}")

    walk = walk_repo(repo)
    report = {
        "repo": str(repo),
        "slug": repo.name,
        "git": git_signals(repo),
        "agent_surface": inspect_agent_surface(repo),
        "package_jsons": parse_package_jsons(repo, walk["manifests"]),
        "walk": walk,
    }
    if args.json:
        print(json.dumps(report, indent=2))
        return 0

    g = report["git"]
    print(f"# Static dissection: {repo.name}")
    print(f"- **HEAD:** `{g.get('head')}` ({g.get('branch')}, {g.get('commit_count')} commits)")
    print(f"- **Files (excluding deps/build):** {walk['total_files']} | **Tests found:** {walk['test_files_count']}")
    print(f"- **Top extensions:** {walk['extensions']}")
    print(f"- **Manifests:** {', '.join(walk['manifests'][:15]) or 'none'}")
    print(f"- **Agent/CI surface:** {', '.join(report['agent_surface'].keys()) or 'none found'}")
    print(f"- **Decision/postmortem docs:** {', '.join(walk['decision_or_postmortem_docs']) or 'none found'}")
    if g.get("recent_reverts"):
        print("- **Recent reverts:**")
        for line in g["recent_reverts"][:5]:
            print(f"  - `{line}`")
    return 0


if __name__ == "__main__":
    sys.exit(main())
