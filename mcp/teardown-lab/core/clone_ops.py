"""Safe git clone and repository lifecycle operations for teardown-lab.

Standard library only (Python 3.10+). Never runs repository hooks or submodules.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Optional, Tuple

from core.run_state import record_prune_receipt
from core.workspace import (
    CLONE_STAGES,
    CloneNotFoundError,
    GitCommandError,
    ValidationFailedError,
    Workspace,
    resolve_clone,
)

STAGES = ("staging", "active-teardown", "contributing")
PRUNE_DIRS = (
    "node_modules",
    ".venv",
    "venv",
    ".next",
    "dist",
    "build",
    "target",
    ".turbo",
    ".svelte-kit",
    "__pycache__",
)
URL_RE = re.compile(
    r"^(?:https?://[^/]+/|git@[^:]+:)?(?P<owner>[A-Za-z0-9_.-]+)/(?P<repo>[A-Za-z0-9_.-]+?)(?:\.git)?/?$"
)


def hooks_null_path() -> str:
    """Return the platform-appropriate null hooks path for git clone."""
    return "NUL" if os.name == "nt" else "/dev/null"


def slug_of(url: str) -> str:
    """Extract canonical <owner>__<repo> slug from a git URL or owner/repo."""
    m = URL_RE.match(url.strip())
    if not m:
        raise ValidationFailedError(f"cannot parse owner/repo from {url!r}")
    return f"{m.group('owner').lower()}__{m.group('repo').lower()}"


def clone_url(url: str) -> str:
    """Normalize owner/repo shorthand to an HTTPS GitHub URL."""
    stripped = url.strip()
    return stripped if "://" in stripped or stripped.startswith("git@") else f"https://github.com/{stripped}"


def find_clones_root(explicit: Optional[Path] = None) -> Path:
    """Locate the clones root directory containing staging/ and active-teardown/."""
    if explicit is not None:
        return explicit.expanduser().resolve()
    cwd = Path.cwd().resolve()
    for base in [cwd] + list(cwd.parents):
        if (base / "staging").is_dir() and (base / "active-teardown").is_dir():
            return base
        if (base / "clones" / "staging").is_dir():
            return base / "clones"
    here = Path(__file__).resolve()
    for base in here.parents:
        if (base / "staging").is_dir() and (base / "active-teardown").is_dir():
            return base
        if (base / "clones" / "staging").is_dir():
            return base / "clones"
    raise SystemExit("error: could not locate clones root with staging/ and active-teardown/")


def run_git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    """Run a read-only or safe git subcommand against a repository."""
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=check,
    )


def remote_url(repo: Path, name: str) -> Optional[str]:
    """Return the configured URL for a git remote, or None if missing."""
    res = run_git(repo, "remote", "get-url", name, check=False)
    return res.stdout.strip() if res.returncode == 0 else None


def repo_summary(repo: Path, stage: str) -> dict[str, Any]:
    """Return a JSON-serializable git status summary for a cloned repository."""
    head = run_git(repo, "rev-parse", "HEAD", check=False).stdout.strip()
    branch = run_git(repo, "rev-parse", "--abbrev-ref", "HEAD", check=False).stdout.strip()
    status_lines = [
        line for line in run_git(repo, "status", "--porcelain=v1", check=False).stdout.splitlines() if line
    ]
    untracked = sum(1 for line in status_lines if line.startswith("??"))
    dirty = len(status_lines) - untracked
    return {
        "stage": stage,
        "slug": repo.name,
        "path": str(repo),
        "branch": branch or None,
        "head": head or None,
        "origin": remote_url(repo, "origin"),
        "upstream": remote_url(repo, "upstream"),
        "dirty_tracked": dirty,
        "untracked": untracked,
    }


def clone_or_locate_repo(
    ws: Workspace,
    target: str,
    *,
    stage: str = "staging",
    fetch_remote: bool = False,
    blobless: bool = False,
) -> Tuple[str, Path, str]:
    """Locate an existing clone or clone a new repository into ``ws.clones_dir``.

    Defaults to full clones (no ``--filter=blob:none``) unless ``blobless=True``,
    and disables git hooks via ``core.hooksPath``.
    """
    if stage not in CLONE_STAGES:
        raise ValidationFailedError(f"invalid clone stage {stage!r}; expected one of {CLONE_STAGES}")

    try:
        slug, repo, actual_stage = resolve_clone(ws, target)
    except CloneNotFoundError:
        if not URL_RE.match(target.strip()):
            raise
        slug = slug_of(target)
        try:
            slug, repo, actual_stage = resolve_clone(ws, slug)
        except CloneNotFoundError:
            dest = ws.clones_dir / stage / slug
            dest.parent.mkdir(parents=True, exist_ok=True)
            cmd = [
                "git",
                "clone",
                "--no-recurse-submodules",
                "--config",
                f"core.hooksPath={hooks_null_path()}",
            ]
            if blobless:
                cmd.append("--filter=blob:none")
            cmd.extend([clone_url(target), str(dest)])
            res = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            if res.returncode != 0:
                msg = res.stderr.strip() or res.stdout.strip() or f"git clone failed ({res.returncode})"
                raise GitCommandError(msg)
            return slug, dest.resolve(), stage

    if fetch_remote:
        res = subprocess.run(
            ["git", "-C", str(repo), "fetch", "--all", "--tags", "--no-recurse-submodules"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if res.returncode != 0:
            msg = res.stderr.strip() or res.stdout.strip() or f"git fetch failed ({res.returncode})"
            raise GitCommandError(msg)

    return slug, repo, actual_stage


def list_clones(clones_root: Path, stage: Optional[str] = None) -> list[dict[str, Any]]:
    """List cloned repositories across stage folders (and legacy root when stage is None)."""
    stages = [stage] if stage else list(STAGES)
    items: list[dict[str, Any]] = []
    for st in stages:
        stage_dir = clones_root / st
        if not stage_dir.is_dir():
            continue
        for entry in sorted(stage_dir.iterdir()):
            if entry.is_dir() and (entry / ".git").exists():
                items.append(repo_summary(entry, st))
    if not stage:
        for entry in sorted(clones_root.iterdir()):
            if entry.is_dir() and entry.name not in set(STAGES) | {"_sandbox"} and (entry / ".git").exists():
                items.append(repo_summary(entry, "legacy-root"))
    return items


def move_clone(clones_root: Path, slug: str, from_stage: str, to_stage: str) -> dict[str, Any]:
    """Move a clone directory between stage folders (or from legacy-root)."""
    src = (clones_root / slug) if from_stage == "legacy-root" else (clones_root / from_stage / slug)
    dst = clones_root / to_stage / slug
    if not src.exists():
        raise SystemExit(f"error: source does not exist: {src}")
    if dst.exists():
        raise SystemExit(f"error: destination already exists: {dst}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dst))
    return repo_summary(dst, to_stage)


def _dir_size_bytes(path: Path) -> int:
    total = 0
    for dirpath, _dirnames, filenames in os.walk(path, followlinks=False):
        for name in filenames:
            fp = Path(dirpath) / name
            try:
                total += fp.lstat().st_size
            except OSError:
                pass
    return total


def prune_clone(
    clones_root: Path,
    slug: str,
    *,
    stage: str = "active-teardown",
    dry_run: bool = False,
) -> dict[str, Any]:
    """Remove heavy untracked build/dependency directories from a clone and record a receipt."""
    repo = clones_root / stage / slug
    if not (repo / ".git").exists():
        raise SystemExit(f"error: clone not found: {repo}")
    res = run_git(repo, "ls-files", "-z", check=False)
    tracked = [p for p in res.stdout.split("\0") if p] if res.returncode == 0 else []
    prune_set = set(PRUNE_DIRS)
    pruned: list[str] = []
    skipped_tracked: list[str] = []
    freed_bytes = 0

    for dirpath, dirnames, _filenames in os.walk(repo, topdown=True, followlinks=False):
        if ".git" in dirnames:
            dirnames.remove(".git")
        for dname in list(dirnames):
            if dname not in prune_set:
                continue
            dpath = Path(dirpath) / dname
            rel_dir = dpath.relative_to(repo).as_posix()
            has_tracked = any(t == rel_dir or t.startswith(rel_dir + "/") for t in tracked)
            if has_tracked:
                skipped_tracked.append(rel_dir)
                continue
            freed_bytes += _dir_size_bytes(dpath)
            pruned.append(rel_dir)
            if not dry_run:
                shutil.rmtree(dpath)
            dirnames.remove(dname)

    status = repo_summary(repo, stage)
    freed_mb = round(freed_bytes / (1024 * 1024), 2)
    payload: dict[str, Any] = {
        "dry_run": dry_run,
        "pruned_dirs": pruned,
        "skipped_tracked": skipped_tracked,
        "freed_bytes": freed_bytes,
        "freed_mb": freed_mb,
        "status": status,
    }
    if not dry_run:
        baselines_dir = clones_root / "_sandbox" / "baselines"
        baselines_dir.mkdir(parents=True, exist_ok=True)
        receipt: dict[str, Any] = {
            "pruned_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            "slug": slug,
            "stage": stage,
            "head": status["head"],
            "pruned_dirs": pruned,
            "freed_mb": freed_mb,
        }
        receipt_path = baselines_dir / f"{stage}--{slug}.pruned.json"
        with receipt_path.open("w", encoding="utf-8", newline="\n") as fh:
            json.dump(receipt, fh, indent=2)
            fh.write("\n")
        repos_dir = clones_root.parent / "projects" / "teardown-lab" / "repos"
        if (repos_dir / slug).is_dir():
            record_prune_receipt(repos_dir, slug, receipt, receipt_path)
    return payload


def cmd_clone(clones_root: Path, args: argparse.Namespace) -> int:
    """Handle the `clone` CLI subcommand."""
    slug = args.name or slug_of(args.url)
    dest = clones_root / args.stage / slug
    dest.parent.mkdir(parents=True, exist_ok=True)
    if (dest / ".git").exists():
        run_git(dest, "fetch", "--all", "--tags", "--no-recurse-submodules")
    else:
        cmd = ["git", "clone", "--no-recurse-submodules", "--config", f"core.hooksPath={hooks_null_path()}"]
        if args.blobless:
            cmd.append("--filter=blob:none")
        subprocess.run(cmd + [clone_url(args.url), str(dest)], check=True)
    if args.upstream:
        up_url = clone_url(args.upstream)
        if remote_url(dest, "upstream"):
            run_git(dest, "remote", "set-url", "upstream", up_url)
        else:
            run_git(dest, "remote", "add", "upstream", up_url)
        run_git(dest, "fetch", "upstream", "--no-recurse-submodules", check=False)
    print(json.dumps(repo_summary(dest, args.stage), indent=2))
    return 0


def cmd_move(clones_root: Path, args: argparse.Namespace) -> int:
    """Handle the `move` CLI subcommand."""
    print(json.dumps(move_clone(clones_root, args.slug, args.from_stage, args.to_stage), indent=2))
    return 0


def cmd_list(clones_root: Path, args: argparse.Namespace) -> int:
    """Handle the `list` CLI subcommand."""
    items = list_clones(clones_root, stage=args.stage)
    if args.json:
        print(json.dumps(items, indent=2))
        return 0
    if not items:
        print("No clones found.")
        return 0
    for item in items:
        state = f"dirty:{item['dirty_tracked']} untracked:{item['untracked']}"
        head_short = (item["head"] or "?")[:8]
        up = f" upstream={item['upstream']}" if item["upstream"] else ""
        print(f"[{item['stage']}] {item['slug']} ({item['branch']}@{head_short}) {state}{up}")
    return 0


def cmd_prune(clones_root: Path, args: argparse.Namespace) -> int:
    """Handle the `prune` CLI subcommand."""
    payload = prune_clone(clones_root, args.slug, stage=args.stage, dry_run=args.dry_run)
    print(json.dumps(payload, indent=2))
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    """CLI entrypoint for managing cloned repositories across stages."""
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--clones-root", type=Path, default=None)
    sub = ap.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("clone", help="clone a fork or repo into a stage folder")
    c.add_argument("url", help="fork URL or owner/repo")
    c.add_argument("--stage", choices=STAGES, default="staging")
    c.add_argument("--upstream", help="optional upstream URL or owner/repo to add as 'upstream' remote")
    c.add_argument("--name", help="override target folder name (default: <owner>__<repo>)")
    c.add_argument(
        "--blobless",
        action="store_true",
        help="use partial blobless clone (--filter=blob:none) instead of full clone",
    )

    m = sub.add_parser("move", help="move a clone between stage folders")
    m.add_argument("slug")
    m.add_argument("from_stage", choices=list(STAGES) + ["legacy-root"])
    m.add_argument("to_stage", choices=STAGES)

    lst = sub.add_parser("list", help="list clones across stage folders")
    lst.add_argument("--stage", choices=STAGES)
    lst.add_argument("--json", action="store_true")

    p = sub.add_parser("prune", help="remove heavy untracked build/dep directories from a clone")
    p.add_argument("slug", help="clone folder name (<owner>__<repo>)")
    p.add_argument("--stage", choices=STAGES, default="active-teardown")
    p.add_argument("--dry-run", action="store_true", help="report what would be removed without deleting")

    args = ap.parse_args(argv)
    root = find_clones_root(args.clones_root)
    if args.cmd == "clone":
        return cmd_clone(root, args)
    if args.cmd == "move":
        return cmd_move(root, args)
    if args.cmd == "prune":
        return cmd_prune(root, args)
    return cmd_list(root, args)


if __name__ == "__main__":
    sys.exit(main())
