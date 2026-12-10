#!/usr/bin/env python3
"""Baseline, execute, and diff post-install changes for repos in active-teardown/.

Standard library only (Python 3.10+). Stores baseline snapshots under
clones/_sandbox/baselines/ and durable SHA-256 evidence in repos/<slug>/evidence.json
so the cloned repo's git status stays clean.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

MANIFEST_NAMES = {
    "package.json",
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "bun.lock",
    "bun.lockb",
    "pyproject.toml",
    "requirements.txt",
    "uv.lock",
    "poetry.lock",
    "Pipfile.lock",
    "Cargo.toml",
    "Cargo.lock",
    "go.mod",
    "go.sum",
    ".env",
    ".env.local",
}
MAX_HASH_FILE_BYTES = 50 * 1024 * 1024


def run_git(repo: Path, *args: str) -> str:
    res = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    return res.stdout


def run_git_bytes(repo: Path, *args: str) -> bytes:
    res = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        check=True,
    )
    return res.stdout


def find_clones_root(repo: Path) -> Path:
    for base in [repo] + list(repo.parents):
        if (base / "_sandbox").is_dir() and (base / "active-teardown").is_dir():
            return base
    return repo.parent


def find_repos_dir(repo: Path, explicit: Optional[Path] = None) -> Optional[Path]:
    if explicit is not None:
        return explicit.expanduser().resolve()
    clones_root = find_clones_root(repo)
    cand = clones_root.parent / "projects" / "teardown-lab" / "repos"
    if cand.is_dir():
        return cand
    return None


def _load_run_state():
    try:
        from core import run_state
        return run_state
    except ImportError:
        pass
    here = Path(__file__).resolve()
    for base in here.parents:
        for cand in (base, base / "projects" / "teardown-lab"):
            if (cand / "core" / "run_state.py").is_file():
                if str(cand) not in sys.path:
                    sys.path.insert(0, str(cand))
                from core import run_state
                return run_state
    return None


def _persist_evidence(
    repo: Path,
    repos_dir: Optional[Path],
    kind: str,
    **kwargs,
) -> None:
    if repos_dir is None:
        return
    slug = repo.name
    if "__" not in slug and not (repos_dir / slug).is_dir():
        return
    rs = _load_run_state()
    if rs is None:
        return
    if kind == "baseline":
        rs.record_baseline_evidence(repos_dir, slug, kwargs["baseline_path"], kwargs["snap"])
    elif kind == "diff":
        rs.record_diff_evidence(repos_dir, slug, kwargs["report"])
    elif kind == "run":
        rs.record_install_run_evidence(repos_dir, slug, kwargs["run_info"], kwargs["report"])


def default_baseline_path(repo: Path) -> Path:
    repo = repo.resolve()
    clones_root = find_clones_root(repo)
    baselines = clones_root / "_sandbox" / "baselines"
    baselines.mkdir(parents=True, exist_ok=True)
    stage = repo.parent.name
    return baselines / f"{stage}--{repo.name}.json"


def sha256_path(path: Path) -> Optional[str]:
    try:
        if path.is_symlink():
            target = os.readlink(path).encode("utf-8", "replace")
            return "symlink:" + hashlib.sha256(target).hexdigest()
        if not path.is_file():
            return None
        if path.stat().st_size > MAX_HASH_FILE_BYTES:
            return f"oversize:{path.stat().st_size}"
        h = hashlib.sha256()
        with path.open("rb") as fh:
            while True:
                chunk = fh.read(65536)
                if not chunk:
                    break
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None


def parse_status_map(repo: Path) -> Tuple[Dict[str, str], List[str]]:
    raw = run_git_bytes(repo, "status", "--porcelain=v1", "-uall", "-z")
    tokens = raw.decode("utf-8", "replace").split("\0")
    dirty_map: Dict[str, str] = {}
    untracked: List[str] = []
    i = 0
    while i < len(tokens):
        entry = tokens[i]
        i += 1
        if not entry:
            continue
        code = entry[:2]
        path = entry[3:]
        if code == "??":
            untracked.append(path)
        else:
            dirty_map[path] = code.strip() or "M"
            if code[0] in ("R", "C") and i < len(tokens):
                # Skip original source path in -z rename/copy record
                i += 1
    return dirty_map, sorted(untracked)


def tracked_index_hashes(repo: Path) -> Dict[str, str]:
    raw = run_git(repo, "ls-files", "-s")
    out: Dict[str, str] = {}
    for line in raw.splitlines():
        if not line.strip():
            continue
        meta, _, path = line.partition("\t")
        parts = meta.split()
        if len(parts) >= 2:
            out[path] = parts[1]
    return out


def hash_worktree_targets(
    repo: Path,
    dirty_map: Dict[str, str],
    untracked: List[str],
    index_hashes: Dict[str, str],
) -> Dict[str, Optional[str]]:
    targets = set(dirty_map.keys()) | set(untracked)
    for path in index_hashes:
        if Path(path).name in MANIFEST_NAMES:
            targets.add(path)
    return {rel: sha256_path(repo / rel) for rel in sorted(targets)}


def top_level_untracked_sizes(repo: Path, new_untracked: List[str]) -> List[dict]:
    roots = sorted({p.split("/", 1)[0] for p in new_untracked})
    counts: Dict[str, int] = {}
    for p in new_untracked:
        top = p.split("/", 1)[0]
        counts[top] = counts.get(top, 0) + 1
    results = []
    for top in roots:
        target = repo / top
        size_bytes = 0
        if target.is_file():
            try:
                size_bytes = target.stat().st_size
            except OSError:
                size_bytes = 0
        elif target.is_dir():
            stack = [target]
            while stack:
                cur = stack.pop()
                try:
                    with os.scandir(cur) as it:
                        for entry in it:
                            try:
                                if entry.is_symlink():
                                    continue
                                if entry.is_file(follow_symlinks=False):
                                    size_bytes += entry.stat(follow_symlinks=False).st_size
                                elif entry.is_dir(follow_symlinks=False):
                                    stack.append(Path(entry.path))
                            except OSError:
                                pass
                except OSError:
                    pass
        results.append(
            {
                "name": top + ("/" if target.is_dir() else ""),
                "file_count": counts[top],
                "size_mb": round(size_bytes / (1024 * 1024), 2),
            }
        )
    return sorted(results, key=lambda x: -x["size_mb"])


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        json.dump(payload, fh, indent=2)
        fh.write("\n")


def take_snapshot(repo: Path, baseline_path: Path, *, force: bool = False) -> Tuple[dict, str]:
    repo = repo.resolve()
    if baseline_path.is_file() and not force:
        raise SystemExit(
            f"error: baseline already exists at {baseline_path}; pass --force to overwrite"
        )
    head = run_git(repo, "rev-parse", "HEAD").strip()
    branch = run_git(repo, "rev-parse", "--abbrev-ref", "HEAD").strip()
    dirty_map, untracked = parse_status_map(repo)
    index_hashes = tracked_index_hashes(repo)
    worktree_hashes = hash_worktree_targets(repo, dirty_map, untracked, index_hashes)
    dirty_list = sorted(f"{code} {path}" for path, code in dirty_map.items())
    snap = {
        "schema_version": 2,
        "captured_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "repo": str(repo),
        "head": head,
        "branch": branch,
        "dirty_tracked": dirty_list,
        "dirty_map": dirty_map,
        "untracked": untracked,
        "index_hashes": index_hashes,
        "worktree_hashes": worktree_hashes,
    }
    write_json(baseline_path, snap)
    digest = hashlib.sha256(baseline_path.read_bytes()).hexdigest()
    return snap, digest


def compute_diff(repo: Path, baseline_path: Path) -> dict:
    repo = repo.resolve()
    if not baseline_path.is_file():
        raise SystemExit(f"error: baseline not found at {baseline_path}; run `snapshot` first")
    baseline_bytes = baseline_path.read_bytes()
    baseline_sha256 = hashlib.sha256(baseline_bytes).hexdigest()
    base = json.loads(baseline_bytes.decode("utf-8"))

    head_now = run_git(repo, "rev-parse", "HEAD").strip()
    dirty_map_now, untracked_now = parse_status_map(repo)
    index_hashes_now = tracked_index_hashes(repo)
    diff_stat = run_git(repo, "diff", "--stat").strip()

    base_dirty_map: Dict[str, str] = dict(base.get("dirty_map") or {})
    if not base_dirty_map:
        for item in base.get("dirty_tracked", []):
            code, _, p = item.partition(" ")
            if p:
                base_dirty_map[p] = code
    base_untracked = set(base.get("untracked", []))
    base_wt: Dict[str, Optional[str]] = dict(base.get("worktree_hashes") or {})
    base_idx: Dict[str, str] = dict(base.get("index_hashes") or {})

    new_modified: List[str] = []
    changed_from_dirty_baseline: List[str] = []

    for path, code_now in sorted(dirty_map_now.items()):
        wt_now = sha256_path(repo / path)
        idx_now = index_hashes_now.get(path)
        if path not in base_dirty_map:
            new_modified.append(f"{code_now} {path}")
        else:
            wt_changed = (path in base_wt) and (wt_now != base_wt.get(path))
            idx_changed = idx_now != base_idx.get(path)
            code_changed = code_now != base_dirty_map.get(path)
            if wt_changed or idx_changed or code_changed:
                new_modified.append(f"{code_now} {path} (re-mutated since dirty baseline)")
                changed_from_dirty_baseline.append(path)

    for path in sorted(base_dirty_map):
        if path not in dirty_map_now:
            wt_now = sha256_path(repo / path)
            idx_now = index_hashes_now.get(path)
            if (path in base_wt and wt_now != base_wt.get(path)) or idx_now != base_idx.get(path):
                new_modified.append(f"CLEANED/COMMITTED {path}")
                changed_from_dirty_baseline.append(path)

    added_untracked = [u for u in untracked_now if u not in base_untracked]
    mutated_preexisting_untracked: List[str] = []
    for u in untracked_now:
        if u in base_untracked and u in base_wt:
            if sha256_path(repo / u) != base_wt.get(u):
                mutated_preexisting_untracked.append(u)

    manifest_hits = set()
    for m in new_modified:
        clean_path = m.split(" ", 1)[-1].replace(" (re-mutated since dirty baseline)", "")
        if Path(clean_path).name in MANIFEST_NAMES:
            manifest_hits.add(clean_path)
    for u in added_untracked + mutated_preexisting_untracked:
        if Path(u).name in MANIFEST_NAMES:
            manifest_hits.add(u)
    for rel, old_hash in base_wt.items():
        if Path(rel).name in MANIFEST_NAMES and sha256_path(repo / rel) != old_hash:
            manifest_hits.add(rel)

    return {
        "repo": str(repo),
        "baseline_file": str(baseline_path),
        "baseline_sha256": baseline_sha256,
        "baseline_head": base.get("head"),
        "current_head": head_now,
        "head_changed": base.get("head") != head_now,
        "new_modified_tracked": new_modified,
        "changed_from_dirty_baseline": sorted(set(changed_from_dirty_baseline)),
        "mutated_preexisting_untracked": sorted(set(mutated_preexisting_untracked)),
        "new_untracked_count": len(added_untracked),
        "new_untracked_roots": top_level_untracked_sizes(repo, added_untracked),
        "new_untracked_sample": added_untracked[:40],
        "manifest_or_lockfile_changes": sorted(manifest_hits),
        "git_diff_stat": diff_stat,
    }


def format_markdown(report: dict, run_info: Optional[dict] = None) -> str:
    lines = [
        f"## Post-install audit (`{Path(report['repo']).name}`)",
        "",
        f"- **HEAD:** `{report['current_head']}`"
        + (" (changed from baseline!)" if report["head_changed"] else " (unchanged)"),
        f"- **Baseline SHA-256:** `{report['baseline_sha256']}`",
    ]
    if run_info:
        lines.append(
            f"- **Command:** `{run_info['command']}` (exit `{run_info['exit_code']}`, {run_info['duration_s']}s)"
        )
        lines.append(f"- **Full log:** `{run_info['log_file']}`")
    lines.append("")
    lines.append("### Tracked files changed after install")
    if report["new_modified_tracked"]:
        lines.extend([f"- `{m}`" for m in report["new_modified_tracked"]])
    else:
        lines.append("- None")
    lines.append("")
    lines.append("### Pre-existing untracked files mutated in place")
    if report["mutated_preexisting_untracked"]:
        lines.extend([f"- `{u}`" for u in report["mutated_preexisting_untracked"]])
    else:
        lines.append("- None")
    lines.append("")
    lines.append("### Manifest / lockfile / env mutations")
    if report["manifest_or_lockfile_changes"]:
        lines.extend([f"- `{m}`" for m in report["manifest_or_lockfile_changes"]])
    else:
        lines.append("- None")
    lines.append("")
    lines.append(f"### New untracked artifacts ({report['new_untracked_count']} files)")
    if report["new_untracked_roots"]:
        lines.append("| Top-level path | Files | Size (MB) |")
        lines.append("|---|---:|---:|")
        for r in report["new_untracked_roots"]:
            lines.append(f"| `{r['name']}` | {r['file_count']} | {r['size_mb']} |")
    else:
        lines.append("- None")
    if report["git_diff_stat"]:
        lines.extend(["", "### `git diff --stat`", "", "```text", report["git_diff_stat"], "```"])
    return "\n".join(lines)


def _build_run_env(
    repo: Path,
    *,
    ignore_scripts: bool,
    isolate_home: bool,
) -> dict:
    env = dict(os.environ)
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"
    if ignore_scripts:
        env["npm_config_ignore_scripts"] = "true"
        env["YARN_ENABLE_SCRIPTS"] = "false"
        env["BUN_INSTALL_IGNORE_SCRIPTS"] = "1"
    if isolate_home:
        clones_root = find_clones_root(repo)
        sandbox_home = clones_root / "_sandbox" / "homes" / repo.name
        sandbox_home.mkdir(parents=True, exist_ok=True)
        env["HOME"] = str(sandbox_home)
        env["XDG_CONFIG_HOME"] = str(sandbox_home / ".config")
        env["XDG_CACHE_HOME"] = str(sandbox_home / ".cache")
    return env


def cmd_run(
    repo: Path,
    baseline_path: Path,
    cmd: List[str],
    timeout: int,
    as_json: bool,
    *,
    ignore_scripts: bool = False,
    isolate_home: bool = False,
    repos_dir: Optional[Path] = None,
) -> int:
    if not cmd:
        raise SystemExit("error: pass the install command after `--`, e.g. `-- pnpm install`")
    if cmd[0] == "--":
        cmd = cmd[1:]
    if not cmd:
        raise SystemExit("error: pass the install command after `--`, e.g. `-- pnpm install`")
    if not baseline_path.is_file():
        raise SystemExit(
            f"error: baseline not found at {baseline_path}; run `install_audit.py snapshot` BEFORE installing"
        )

    log_path = baseline_path.with_suffix(".install.log")
    env = _build_run_env(repo, ignore_scripts=ignore_scripts, isolate_home=isolate_home)
    t0 = time.monotonic()
    proc = subprocess.run(
        cmd,
        cwd=str(repo),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    elapsed = round(time.monotonic() - t0, 2)
    log_body = (
        f"$ {' '.join(cmd)}\nexit_code={proc.returncode} duration_s={elapsed}\n\n"
        f"--- STDOUT ---\n{proc.stdout}\n--- STDERR ---\n{proc.stderr}\n"
    )
    with log_path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(log_body)

    report = compute_diff(repo, baseline_path)
    stderr_tail: List[str] = proc.stderr.splitlines()[-25:]
    run_info = {
        "command": " ".join(cmd),
        "exit_code": proc.returncode,
        "duration_s": elapsed,
        "log_file": str(log_path),
        "stderr_tail": stderr_tail,
    }
    _persist_evidence(repo, repos_dir, "run", run_info=run_info, report=report)
    if as_json:
        print(json.dumps({"run": run_info, "diff": report}, indent=2))
    else:
        print(format_markdown(report, run_info))
        if proc.returncode != 0:
            print("\n### Install stderr tail\n\n```text")
            print("\n".join(stderr_tail))
            print("```")
    return proc.returncode


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("snapshot", help="capture pre-install baseline")
    s.add_argument("repo", type=Path)
    s.add_argument("--baseline", type=Path, default=None)
    s.add_argument("--force", action="store_true", help="overwrite an existing baseline file")
    s.add_argument("--repos-dir", type=Path, default=None)
    s.add_argument("--allow-unstaged", action="store_true", help="allow running outside active-teardown/ or contributing/")

    d = sub.add_parser("diff", help="compare current repo state against pre-install baseline")
    d.add_argument("repo", type=Path)
    d.add_argument("--baseline", type=Path, default=None)
    d.add_argument("--repos-dir", type=Path, default=None)
    d.add_argument("--allow-unstaged", action="store_true", help="allow running outside active-teardown/ or contributing/")
    d.add_argument("--json", action="store_true")

    r = sub.add_parser("run", help="execute install command against an existing baseline and diff")
    r.add_argument("repo", type=Path)
    r.add_argument("--baseline", type=Path, default=None)
    r.add_argument("--timeout", type=int, default=600)
    r.add_argument("--ignore-scripts", action="store_true", help="disable npm/yarn/bun lifecycle scripts during run")
    r.add_argument("--isolate-home", action="store_true", help="isolate HOME and XDG cache/config dirs into _sandbox/homes/")
    r.add_argument("--repos-dir", type=Path, default=None)
    r.add_argument("--allow-unstaged", action="store_true", help="allow running outside active-teardown/ or contributing/")
    r.add_argument("--json", action="store_true")
    r.add_argument("command", nargs=argparse.REMAINDER)

    args = ap.parse_args(argv)
    repo = args.repo.resolve()
    if not (repo / ".git").exists():
        raise SystemExit(f"error: {repo} is not a git repository")
    if not args.allow_unstaged and repo.parent.name not in ("active-teardown", "contributing"):
        raise SystemExit(
            f"error: {repo} is in '{repo.parent.name}/'; move to active-teardown/ or contributing/ before running install-audit {args.cmd} (or pass --allow-unstaged)"
        )
    baseline = args.baseline.resolve() if args.baseline else default_baseline_path(repo)
    repos_dir = find_repos_dir(repo, args.repos_dir)

    if args.cmd == "snapshot":
        snap, digest = take_snapshot(repo, baseline, force=args.force)
        _persist_evidence(repo, repos_dir, "baseline", baseline_path=baseline, snap=snap)
        print(
            f"Baseline saved: {baseline} (head={snap['head']}, sha256={digest}, "
            f"dirty={len(snap['dirty_tracked'])}, untracked={len(snap['untracked'])})"
        )
        return 0
    if args.cmd == "diff":
        report = compute_diff(repo, baseline)
        _persist_evidence(repo, repos_dir, "diff", report=report)
        print(json.dumps(report, indent=2) if args.json else format_markdown(report))
        return 0
    return cmd_run(
        repo,
        baseline,
        args.command,
        args.timeout,
        args.json,
        ignore_scripts=args.ignore_scripts,
        isolate_home=args.isolate_home,
        repos_dir=repos_dir,
    )


if __name__ == "__main__":
    sys.exit(main())
