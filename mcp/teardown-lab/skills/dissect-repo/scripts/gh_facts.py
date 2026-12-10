#!/usr/bin/env python3
"""Read-only GitHub PR, review-comment, and issue miner via `gh`.

Standard library only (Python 3.10+). Resolves `upstream` remote first on forks,
then falls back to `origin`. Never writes or posts to GitHub.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional

GH_RE = re.compile(r"github\.com[:/](?P<owner>[A-Za-z0-9_.-]+)/(?P<repo>[A-Za-z0-9_.-]+?)(?:\.git)?$")


def resolve_nwo(repo: Path, preferred_remote: Optional[str]) -> str:
    remotes = [preferred_remote] if preferred_remote else ["upstream", "origin"]
    for name in remotes:
        res = subprocess.run(
            ["git", "-C", str(repo), "remote", "get-url", name],
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode == 0:
            m = GH_RE.search(res.stdout.strip())
            if m:
                return f"{m.group('owner')}/{m.group('repo')}"
    raise SystemExit("error: could not extract GitHub owner/repo from git remotes")


def run_gh(*args: str) -> Any:
    res = subprocess.run(
        ["gh", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(res.stderr.strip() or f"gh {' '.join(args)} failed")
    return json.loads(res.stdout) if res.stdout.strip() else []


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("repo", type=Path)
    ap.add_argument("--remote", choices=["upstream", "origin"], default=None)
    ap.add_argument("--limit", type=int, default=20)
    args = ap.parse_args(argv)

    if not shutil.which("gh"):
        print(json.dumps({"error": "gh CLI not installed"}))
        return 1

    nwo = resolve_nwo(args.repo.resolve(), args.remote)
    out: Dict[str, Any] = {"repo": nwo, "closed_unmerged_prs": [], "merged_prs": [], "review_comments": [], "errors": []}

    try:
        prs = run_gh(
            "pr", "list", "-R", nwo, "--state", "closed", "--limit", str(args.limit),
            "--json", "number,title,mergedAt,closedAt,url,labels",
        )
        for pr in prs:
            if pr.get("mergedAt"):
                out["merged_prs"].append(pr)
            else:
                out["closed_unmerged_prs"].append(pr)
    except RuntimeError as err:
        out["errors"].append(f"pr list: {err}")

    try:
        comments = run_gh(
            "api",
            f"repos/{nwo}/pulls/comments?sort=created&direction=desc&per_page={args.limit}",
        )
        for c in comments:
            body = (c.get("body") or "").strip().replace("\r\n", "\n")
            out["review_comments"].append(
                {
                    "path": c.get("path"),
                    "line": c.get("line") or c.get("original_line"),
                    "url": c.get("html_url"),
                    "excerpt": body[:280],
                }
            )
    except RuntimeError as err:
        out["errors"].append(f"review comments: {err}")

    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
