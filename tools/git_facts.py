#!/usr/bin/env python3
"""Pull facts about a repo from its git history. Reads only; runs nothing from the repo.

    python tools/git_facts.py <path-to-repo> [--since YYYY-MM-DD] [--identities <identities.json>]

Prints JSON:
  head, commits, first, last, tags, merges, authors: [{handle?, names, emails,
  commits, first, last, top_paths}], unmatched: [names/emails with no handle]

`--identities` is the private people/identities.json that maps every name and
email seen in git to one handle ({"handles": {"<handle>": ["Name", "email", ...]}}).
Without it, every author is unmatched. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

SEP = "\x1f"
REC = "\x1e"


def git(path: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True, check=True, encoding="utf-8", errors="replace").stdout


def load_identities(path: Path | None) -> dict:
    """{name or email (lowercase) -> handle}"""
    if not path or not Path(path).is_file():
        return {}
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    out = {}
    for handle, ids in (data.get("handles") or {}).items():
        for i in ids:
            out[str(i).lower()] = handle
    return out


def facts(path: Path, since: str | None = None, identities: dict | None = None) -> dict:
    identities = identities or {}
    args = ["log", f"--format={REC}%H{SEP}%an{SEP}%ae{SEP}%as{SEP}%P", "--name-only"]
    if since:
        args.append(f"--since={since}")
    raw = git(path, *args)
    commits = 0
    merges = 0
    dates = []
    by_author: dict = defaultdict(lambda: {"names": set(), "emails": set(), "commits": 0, "dates": [], "paths": Counter()})
    for rec in raw.split(REC):
        if not rec.strip():
            continue
        head, _, files = rec.partition("\n")
        sha, name, email, date, parents = head.split(SEP)
        commits += 1
        if len(parents.split()) > 1:
            merges += 1
        dates.append(date)
        key = email.lower() or name.lower()
        a = by_author[key]
        a["names"].add(name)
        a["emails"].add(email)
        a["commits"] += 1
        a["dates"].append(date)
        for f in files.split("\n"):
            f = f.strip()
            if f:
                a["paths"][f.split("/")[0]] += 1
    authors = []
    unmatched = []
    for a in by_author.values():
        handle = next((identities[i.lower()] for i in list(a["names"]) + list(a["emails"]) if i.lower() in identities), None)
        if not handle:
            unmatched += sorted(a["names"] | a["emails"])
        authors.append({
            "handle": handle,
            "names": sorted(a["names"]),
            "emails": sorted(a["emails"]),
            "commits": a["commits"],
            "first": min(a["dates"]),
            "last": max(a["dates"]),
            "top_paths": [p for p, _ in a["paths"].most_common(5)],
        })
    authors.sort(key=lambda x: -x["commits"])
    tags = [t for t in git(path, "tag", "--list").split("\n") if t.strip()]
    return {
        "repo": str(path),
        "head": git(path, "rev-parse", "HEAD").strip(),
        "commits": commits,
        "merges": merges,
        "first": min(dates) if dates else None,
        "last": max(dates) if dates else None,
        "tags": len(tags),
        "authors": authors,
        "unmatched": sorted(set(unmatched)),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", type=Path)
    ap.add_argument("--since", help="only commits after this date, YYYY-MM-DD")
    ap.add_argument("--identities", type=Path, help="people/identities.json from the private workspace")
    a = ap.parse_args(argv)
    if not (a.path / ".git").exists():
        print(f"error: {a.path} is not a git repository", file=sys.stderr)
        return 2
    try:
        print(json.dumps(facts(a.path.resolve(), a.since, load_identities(a.identities)), indent=2))
    except subprocess.CalledProcessError as err:
        print(f"error: git failed: {err.stderr or err}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
