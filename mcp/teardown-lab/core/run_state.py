#!/usr/bin/env python3
"""Manage per-repo teardown run state (run.json) and durable audit digests (evidence.json).

Standard library only (Python 3.10+).
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional

VALID_PHASE_STATUSES = {"pending", "in_progress", "done", "skipped", "failed"}
VALID_RUN_STATUSES = {"planned", "in_progress", "completed", "partial"}
CORE_PHASES = {"scan", "mine", "plan", "A", "B", "D"}
SCAN_FILENAMES = (
    "token_map.json",
    "skeleton.txt",
    "hubs.json",
    "triggers.json",
    "git_gh_trimmed.json",
)


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def sha256_file(path: Path) -> Optional[str]:
    if not path.is_file():
        return None
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        json.dump(payload, fh, indent=2)
        fh.write("\n")


def read_json(path: Path) -> dict:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def find_repos_dir(hint: Optional[Path] = None) -> Optional[Path]:
    if hint is not None:
        return hint.expanduser().resolve()
    for base in [Path(__file__).resolve()] + list(Path(__file__).resolve().parents):
        if (base / "repos").is_dir() and (base / "brief.md").is_file():
            return base / "repos"
        if (base / "projects" / "teardown-lab" / "repos").is_dir():
            return base / "projects" / "teardown-lab" / "repos"
    cwd = Path.cwd().resolve()
    for base in [cwd] + list(cwd.parents):
        if (base / "projects" / "teardown-lab" / "repos").is_dir():
            return base / "projects" / "teardown-lab" / "repos"
        if (base / "repos").is_dir() and (base / "brief.md").is_file():
            return base / "repos"
    return None


def find_clones_dir(repos_dir: Optional[Path] = None) -> Optional[Path]:
    if repos_dir is not None:
        for base in repos_dir.parents:
            if (base / "clones" / "_sandbox").is_dir():
                return base / "clones"
    for base in [Path(__file__).resolve()] + list(Path(__file__).resolve().parents):
        if (base / "clones" / "_sandbox").is_dir():
            return base / "clones"
    cwd = Path.cwd().resolve()
    for base in [cwd] + list(cwd.parents):
        if (base / "_sandbox").is_dir() and (base / "active-teardown").is_dir():
            return base
        if (base / "clones" / "_sandbox").is_dir():
            return base / "clones"
    return None


# ------------------------------------------------------------------ evidence


def _load_evidence(repos_dir: Path, slug: str) -> dict:
    path = repos_dir / slug / "evidence.json"
    data = read_json(path)
    if not data:
        data = {"schema_version": 1, "slug": slug}
    data["schema_version"] = 1
    data["slug"] = slug
    data["updated_at"] = utc_now()
    return data


def record_scan_evidence(
    repos_dir: Path,
    slug: str,
    scan_dir: Path,
    source_commit: Optional[str] = None,
) -> Path:
    ev = _load_evidence(repos_dir, slug)
    files: Dict[str, dict] = {}
    for fname in SCAN_FILENAMES:
        fp = scan_dir / fname
        if fp.is_file():
            files[fname] = {
                "sha256": sha256_file(fp),
                "bytes": fp.stat().st_size,
            }
    ev["scans"] = {
        "captured_at": utc_now(),
        "source_commit": source_commit,
        "scan_dir": scan_dir.name,
        "files": files,
    }
    out = repos_dir / slug / "evidence.json"
    write_json(out, ev)
    return out


def record_baseline_evidence(
    repos_dir: Path,
    slug: str,
    baseline_path: Path,
    snap: dict,
) -> Path:
    ev = _load_evidence(repos_dir, slug)
    install = ev.setdefault("install", {})
    install["baseline_sha256"] = sha256_file(baseline_path)
    install["baseline_file"] = baseline_path.name
    install["baseline_captured_at"] = snap.get("captured_at")
    install["head"] = snap.get("head")
    install["dirty_tracked_count"] = len(snap.get("dirty_tracked") or [])
    install["untracked_count"] = len(snap.get("untracked") or [])
    install["worktree_hashed_files"] = len(snap.get("worktree_hashes") or {})
    out = repos_dir / slug / "evidence.json"
    write_json(out, ev)
    return out


def record_diff_evidence(repos_dir: Path, slug: str, diff_report: dict) -> Path:
    ev = _load_evidence(repos_dir, slug)
    install = ev.setdefault("install", {})
    if diff_report.get("baseline_sha256"):
        install["baseline_sha256"] = diff_report["baseline_sha256"]
    install["latest_diff"] = {
        "captured_at": utc_now(),
        "baseline_sha256": diff_report.get("baseline_sha256"),
        "head_changed": diff_report.get("head_changed"),
        "new_modified_tracked": diff_report.get("new_modified_tracked") or [],
        "changed_from_dirty_baseline": diff_report.get("changed_from_dirty_baseline") or [],
        "mutated_preexisting_untracked": diff_report.get("mutated_preexisting_untracked") or [],
        "manifest_or_lockfile_changes": diff_report.get("manifest_or_lockfile_changes") or [],
        "new_untracked_count": diff_report.get("new_untracked_count", 0),
        "new_untracked_roots": diff_report.get("new_untracked_roots") or [],
    }
    out = repos_dir / slug / "evidence.json"
    write_json(out, ev)
    return out


def record_install_run_evidence(
    repos_dir: Path,
    slug: str,
    run_info: dict,
    diff_report: dict,
) -> Path:
    ev = _load_evidence(repos_dir, slug)
    install = ev.setdefault("install", {})
    runs = install.setdefault("runs", [])
    log_path = Path(run_info["log_file"]) if run_info.get("log_file") else None
    runs.append(
        {
            "ran_at": utc_now(),
            "command": run_info.get("command"),
            "exit_code": run_info.get("exit_code"),
            "duration_s": run_info.get("duration_s"),
            "log_file": log_path.name if log_path else None,
            "log_sha256": sha256_file(log_path) if log_path else None,
        }
    )
    out = repos_dir / slug / "evidence.json"
    write_json(out, ev)
    return record_diff_evidence(repos_dir, slug, diff_report)


def record_prune_evidence(
    repos_dir: Path,
    slug: str,
    receipt: dict,
    receipt_path: Path,
) -> Path:
    ev = _load_evidence(repos_dir, slug)
    ev["prune"] = {
        "pruned_at": receipt.get("pruned_at") or utc_now(),
        "stage": receipt.get("stage"),
        "head": receipt.get("head"),
        "pruned_dirs": receipt.get("pruned_dirs") or [],
        "freed_mb": receipt.get("freed_mb", 0),
        "receipt_file": receipt_path.name,
        "receipt_sha256": sha256_file(receipt_path),
    }
    out = repos_dir / slug / "evidence.json"
    write_json(out, ev)
    return out


record_prune_receipt = record_prune_evidence


def record_mine_evidence(
    repos_dir: Path,
    slug: str,
    mine_dir: Path,
    summary: dict,
) -> Path:
    ev = _load_evidence(repos_dir, slug)
    files: Dict[str, dict] = {}
    for fname in ("candidates.jsonl", "rule_check_map.json"):
        fp = mine_dir / fname
        if fp.is_file():
            files[fname] = {
                "sha256": sha256_file(fp),
                "bytes": fp.stat().st_size,
            }
    ev["mine"] = {
        "mined_at": utc_now(),
        "source_commit": summary.get("source_commit"),
        "license": summary.get("license"),
        "candidates_found": summary.get("candidates_found", 0),
        "candidates_raw": summary.get("candidates_raw", 0),
        "files": files,
    }
    out = repos_dir / slug / "evidence.json"
    write_json(out, ev)
    return out


ARTIFACT_FILENAMES = (
    "ledger.jsonl",
    "archive/cards.jsonl",
    "versions.json",
    "yield.json",
)


def record_evidence(
    repos_dir: Path,
    slug: str,
    *,
    clones_dir: Optional[Path] = None,
) -> Path:
    """Sync _sandbox/ digests and repos/<slug>/ artifact digests into evidence.json."""
    resolved_clones = clones_dir if clones_dir is not None else find_clones_dir(repos_dir)
    if resolved_clones is not None:
        scan_dir = resolved_clones / "_sandbox" / "scans" / slug
        if scan_dir.is_dir():
            git_data = read_json(scan_dir / "git_gh_trimmed.json")
            record_scan_evidence(repos_dir, slug, scan_dir, source_commit=git_data.get("source_commit"))
        baselines_dir = resolved_clones / "_sandbox" / "baselines"
        if baselines_dir.is_dir():
            for bp in sorted(baselines_dir.glob(f"*--{slug}.json")):
                snap = read_json(bp)
                if snap:
                    record_baseline_evidence(repos_dir, slug, bp, snap)
            for pp in sorted(baselines_dir.glob(f"*--{slug}.pruned.json")):
                rec = read_json(pp)
                if rec:
                    record_prune_evidence(repos_dir, slug, rec, pp)

    ev = _load_evidence(repos_dir, slug)
    repo_dir = repos_dir / slug
    artifact_files: Dict[str, dict] = {}
    for rel in ARTIFACT_FILENAMES:
        fp = repo_dir / rel
        if fp.is_file():
            artifact_files[rel] = {
                "sha256": sha256_file(fp),
                "bytes": fp.stat().st_size,
            }
    cards_dir = repo_dir / "cards"
    if cards_dir.is_dir():
        for cp in sorted(cards_dir.glob("*.json")):
            if cp.is_file():
                rel = f"cards/{cp.name}"
                artifact_files[rel] = {
                    "sha256": sha256_file(cp),
                    "bytes": cp.stat().st_size,
                }

    ev["artifacts"] = {
        "captured_at": utc_now(),
        "files": artifact_files,
    }
    out = repo_dir / "evidence.json"
    write_json(out, ev)
    return out


# ------------------------------------------------------------------ run.json


def _is_valid_phase_id(phase_id: str) -> bool:
    if phase_id in CORE_PHASES:
        return True
    return phase_id.startswith("C:") and len(phase_id) > 2


def compute_run_status(
    selected_phases: List[str],
    phases: Dict[str, dict],
    *,
    finalize_partial: bool = False,
) -> str:
    if not selected_phases:
        return "planned"
    statuses = [phases.get(p, {}).get("status", "pending") for p in selected_phases]
    if all(s == "done" for s in statuses):
        return "completed"
    if finalize_partial and any(s == "done" for s in statuses):
        return "partial"
    if any(s == "done" for s in statuses) and all(s in ("done", "skipped", "failed") for s in statuses):
        return "partial"
    if any(s in ("done", "in_progress", "failed") for s in statuses):
        return "in_progress"
    return "planned"


def _parse_csv(raw: Optional[str]) -> List[str]:
    if not raw:
        return []
    return [item.strip() for item in raw.split(",") if item.strip()]


def init_run(
    repos_dir: Path,
    slug: str,
    *,
    source_repo: Optional[str] = None,
    source_commit: Optional[str] = None,
    selected: Optional[List[str]] = None,
    skipped: Optional[List[str]] = None,
    fired_lenses: Optional[List[str]] = None,
    scans_dir: Optional[Path] = None,
) -> dict:
    if "__" not in slug:
        raise SystemExit(f"error: slug must be <owner>__<repo>, got {slug!r}")
    owner, repo = slug.split("__", 1)
    if not source_repo:
        source_repo = f"{owner}/{repo}"

    trig_data = read_json(scans_dir / slug / "triggers.json") if scans_dir else {}
    git_data = read_json(scans_dir / slug / "git_gh_trimmed.json") if scans_dir else {}

    if not source_commit:
        source_commit = git_data.get("source_commit")
    if not source_commit:
        raise SystemExit("error: --source-commit is required (or run pre_scan.py first)")

    if fired_lenses is None:
        fired_lenses = list(trig_data.get("triggers") or [])

    sel_list = list(dict.fromkeys(selected or []))
    skip_list = list(dict.fromkeys(skipped or []))

    for p in sel_list + skip_list:
        if not _is_valid_phase_id(p):
            raise SystemExit(f"error: invalid phase id {p!r}; expected one of A, B, D, C:<lens>")

    for lens in fired_lenses:
        cid = f"C:{lens}"
        if cid not in sel_list and cid not in skip_list:
            skip_list.append(cid)

    phases: Dict[str, dict] = {
        "scan": {"status": "done" if (scans_dir and (scans_dir / slug / "triggers.json").is_file()) else "pending"},
        "plan": {"status": "done" if (repos_dir / slug / "plan.md").is_file() else "pending"},
    }
    for p in sel_list:
        phases[p] = {"status": "pending"}
    for p in skip_list:
        if p not in phases:
            phases[p] = {"status": "skipped"}

    payload = {
        "schema_version": 1,
        "slug": slug,
        "source_repo": source_repo,
        "source_commit": source_commit,
        "created_at": utc_now(),
        "updated_at": utc_now(),
        "status": compute_run_status(sel_list, phases),
        "fired_lenses": fired_lenses,
        "selected_phases": sel_list,
        "skipped_phases": skip_list,
        "phases": phases,
    }
    write_json(repos_dir / slug / "run.json", payload)
    if scans_dir and (scans_dir / slug).is_dir():
        record_scan_evidence(repos_dir, slug, scans_dir / slug, source_commit=source_commit)
    return payload


def update_phase(
    repos_dir: Path,
    slug: str,
    phase_id: str,
    status: str,
    *,
    playbook: Optional[str] = None,
    tokens: Optional[int] = None,
    turns: Optional[int] = None,
    decision: Optional[str] = None,
    finalize_partial: bool = False,
) -> dict:
    run_path = repos_dir / slug / "run.json"
    if not run_path.is_file():
        raise SystemExit(f"error: run.json not found at {run_path}; run `run_state.py init {slug}` first")
    if status not in VALID_PHASE_STATUSES:
        raise SystemExit(f"error: invalid status {status!r}")
    if not _is_valid_phase_id(phase_id):
        raise SystemExit(f"error: invalid phase id {phase_id!r}")

    data = read_json(run_path)
    phases = data.setdefault("phases", {})
    entry = phases.setdefault(phase_id, {})
    entry["status"] = status
    entry["updated_at"] = utc_now()
    if playbook is not None:
        entry["playbook"] = playbook
    if tokens is not None:
        entry["tokens"] = tokens
    if turns is not None:
        entry["turns"] = turns
    if decision is not None:
        entry["decision"] = decision

    sel = list(data.get("selected_phases") or [])
    skip = list(data.get("skipped_phases") or [])
    if status == "skipped":
        if phase_id not in skip:
            skip.append(phase_id)
    elif phase_id not in CORE_PHASES - {"A", "B", "D"} and phase_id not in sel and phase_id not in skip:
        sel.append(phase_id)

    data["selected_phases"] = sel
    data["skipped_phases"] = skip
    data["updated_at"] = utc_now()
    data["status"] = compute_run_status(sel, phases, finalize_partial=finalize_partial)
    write_json(run_path, data)
    return data


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    i = sub.add_parser("init", help="initialize repos/<slug>/run.json and scan evidence")
    i.add_argument("slug")
    i.add_argument("--source-repo", default=None)
    i.add_argument("--source-commit", default=None)
    i.add_argument("--select", default="", help="comma-separated selected phases, e.g. A,B,C:mcp-server-dissect,D")
    i.add_argument("--skip", default="", help="comma-separated skipped phases")
    i.add_argument("--fired-lenses", default=None, help="override fired lenses CSV (default: from triggers.json)")
    i.add_argument("--repos-dir", type=Path, default=None)
    i.add_argument("--scans-dir", type=Path, default=None)

    p = sub.add_parser("phase", help="update a phase status in repos/<slug>/run.json")
    p.add_argument("slug")
    p.add_argument("phase_id")
    p.add_argument("--status", required=True, choices=sorted(VALID_PHASE_STATUSES))
    p.add_argument("--playbook", default=None)
    p.add_argument("--tokens", type=int, default=None)
    p.add_argument("--turns", type=int, default=None)
    p.add_argument("--decision", default=None)
    p.add_argument("--finalize-partial", action="store_true")
    p.add_argument("--repos-dir", type=Path, default=None)

    e = sub.add_parser("record-evidence", help="sync _sandbox/ scan/baseline/prune digests into evidence.json")
    e.add_argument("slug")
    e.add_argument("--repos-dir", type=Path, default=None)
    e.add_argument("--clones-dir", type=Path, default=None)

    s = sub.add_parser("show", help="display run.json and evidence.json for a slug")
    s.add_argument("slug")
    s.add_argument("--repos-dir", type=Path, default=None)
    s.add_argument("--json", action="store_true")

    args = ap.parse_args(argv)
    repos_dir = find_repos_dir(args.repos_dir)
    if repos_dir is None:
        raise SystemExit("error: could not locate teardown-lab/repos directory (pass --repos-dir)")

    if args.cmd == "init":
        clones_dir = find_clones_dir(repos_dir)
        scans_dir = args.scans_dir.expanduser().resolve() if args.scans_dir else (clones_dir / "_sandbox" / "scans" if clones_dir else None)
        fired = _parse_csv(args.fired_lenses) if args.fired_lenses is not None else None
        payload = init_run(
            repos_dir,
            args.slug,
            source_repo=args.source_repo,
            source_commit=args.source_commit,
            selected=_parse_csv(args.select),
            skipped=_parse_csv(args.skip),
            fired_lenses=fired,
            scans_dir=scans_dir,
        )
        print(json.dumps(payload, indent=2))
        return 0

    if args.cmd == "phase":
        payload = update_phase(
            repos_dir,
            args.slug,
            args.phase_id,
            args.status,
            playbook=args.playbook,
            tokens=args.tokens,
            turns=args.turns,
            decision=args.decision,
            finalize_partial=args.finalize_partial,
        )
        print(json.dumps(payload, indent=2))
        return 0

    if args.cmd == "record-evidence":
        clones_dir = args.clones_dir.expanduser().resolve() if args.clones_dir else find_clones_dir(repos_dir)
        record_evidence(repos_dir, args.slug, clones_dir=clones_dir)
        print(json.dumps(read_json(repos_dir / args.slug / "evidence.json"), indent=2))
        return 0

    out = {
        "run": read_json(repos_dir / args.slug / "run.json"),
        "evidence": read_json(repos_dir / args.slug / "evidence.json"),
    }
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
