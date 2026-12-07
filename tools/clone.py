#!/usr/bin/env python3
"""Clone a repo into clones/ for study.

    python tools/clone.py <url or owner/repo> [--full]

- Clones into clones/<owner>__<repo>/, lowercase.
- Keeps the full commit history (git_facts.py needs it) but skips the file
  contents of old commits (`--filter=blob:none`) to stay small on a USB drive.
  `--full` fetches everything.
- Never runs anything from the repo: no submodules, no hooks, no installs.
- If the repo is already cloned, fetches instead of cloning again.
- Prints the clone's path and its HEAD commit. Standard library only.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wscommon as ws  # noqa: E402

URL_RE = re.compile(r"^(?:https?://[^/]+/|git@[^:]+:)?(?P<owner>[A-Za-z0-9_.-]+)/(?P<repo>[A-Za-z0-9_.-]+?)(?:\.git)?/?$")


def slug_of(url: str) -> str:
    """`https://github.com/Owner/Repo.git` or `Owner/Repo` -> `owner__repo`."""
    m = URL_RE.match(url.strip())
    if not m:
        raise ValueError(f"cannot read an owner and repo from {url!r}")
    return f"{m.group('owner').lower()}__{m.group('repo').lower()}"


def clone_url(url: str) -> str:
    return url if "://" in url or url.startswith("git@") else f"https://github.com/{url}"


def head_of(path: Path) -> str:
    return subprocess.run(["git", "-C", str(path), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()


def clone(root: Path, url: str, full: bool = False) -> Path:
    dest = root / "clones" / slug_of(url)
    if (dest / ".git").exists():
        subprocess.run(["git", "-C", str(dest), "fetch", "--all", "--tags", "--no-recurse-submodules"], check=True)
    else:
        dest.parent.mkdir(parents=True, exist_ok=True)
        cmd = ["git", "clone", "--no-recurse-submodules", "--config", "core.hooksPath=/dev/null"]
        if not full:
            cmd.append("--filter=blob:none")
        subprocess.run(cmd + [clone_url(url), str(dest)], check=True)
    return dest


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url", help="a clone URL, or owner/repo on GitHub")
    ap.add_argument("--full", action="store_true", help="fetch every blob, not only recent ones")
    ap.add_argument("--root", type=Path, default=ws.ROOT, help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    try:
        dest = clone(a.root.resolve(), a.url, a.full)
    except (ValueError, subprocess.CalledProcessError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 2
    print(ws.rel(a.root.resolve(), dest))
    print(head_of(dest))
    print("Read it; never run it. Record the commit in the study's source_commit.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
