"""Versioned X-ray history and PR delta mining (`mine_delta`).

Standard library only (Python 3.9+). Never embeds personal absolute paths.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from core.extractors import extract_all_other_families
from core.mine import _ensure_scan_context, _load_pre_scan_module
from core.miners_rules import (
    _is_rulebook_path,
    attach_rule_enforcement,
    attach_rule_provenance,
    extract_rule_statements,
)
from core.schema import group_and_assign_ids
from core.workspace import (
    LEGACY_SLUGS,
    GitCommandError,
    Workspace,
    detect_license,
    read_json,
    repo_lock,
    resolve_clone,
    run_git,
    write_json,
    write_jsonl,
)

VERSIONS_FILENAME = "versions.json"
ARCHIVE_CARDS_REL = Path("archive") / "cards.jsonl"


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _default_versions(slug: str) -> dict:
    return {
        "schema_version": 1,
        "slug": slug,
        "latest_commit": None,
        "latest_xrayed_at": None,
        "xray_history": [],
        "seen_signatures": [],
        "kept_card_ids": [],
        "dismissed_card_ids": [],
    }


def load_versions(repo_dir: Path, slug: str) -> dict:
    """Load `repos/<slug>/versions.json` or return a fresh schema v1 structure."""
    path = repo_dir / VERSIONS_FILENAME
    data = read_json(path)
    if not data:
        return _default_versions(slug)

    merged = _default_versions(slug)
    merged.update(data)
    if not merged.get("slug"):
        merged["slug"] = slug
    for list_key in ("xray_history", "seen_signatures", "kept_card_ids", "dismissed_card_ids"):
        if not isinstance(merged.get(list_key), list):
            merged[list_key] = []
    return merged


def save_versions(repo_dir: Path, data: dict) -> Path:
    """Persist `repos/<slug>/versions.json` with LF formatting."""
    path = repo_dir / VERSIONS_FILENAME
    write_json(path, data)
    return path


def record_xray_snapshot(
    repo_dir: Path,
    slug: str,
    *,
    source_commit: str,
    mode: str,
    candidates: List[dict],
    base_commit: Optional[str] = None,
    changed_files: int = 0,
) -> dict:
    """Record a full or delta X-ray snapshot in `versions.json`.

    Updates `latest_commit`, `latest_xrayed_at`, `xray_history`, and
    `seen_signatures` while preserving `kept_card_ids` and `dismissed_card_ids`.
    """
    versions = load_versions(repo_dir, slug)
    now = _utc_now_iso()

    prev_seen = set(versions.get("seen_signatures") or [])
    cand_sigs = [
        str(c["signature_hash"])
        for c in candidates
        if isinstance(c, dict) and c.get("signature_hash")
    ]
    new_count = len({sig for sig in cand_sigs if sig not in prev_seen})

    versions["seen_signatures"] = sorted(prev_seen | set(cand_sigs))
    versions["latest_commit"] = source_commit
    versions["latest_xrayed_at"] = now

    xray_id = f"xray-{len(versions['xray_history']) + 1:04d}"
    entry: dict = {
        "xray_id": xray_id,
        "source_commit": source_commit,
        "xrayed_at": now,
        "mode": mode,
        "candidates_found": len(candidates),
        "new_candidates": new_count,
        "kept_count": len(versions.get("kept_card_ids") or []),
        "dismissed_count": len(versions.get("dismissed_card_ids") or []),
    }
    if base_commit is not None:
        entry["base_commit"] = base_commit
    if mode == "delta" or changed_files:
        entry["changed_files"] = int(changed_files)

    versions["xray_history"].append(entry)
    save_versions(repo_dir, versions)
    return versions


def git_changed_files(repo: Path, old_commit: str, new_commit: str) -> List[str]:
    """Return paths added/copied/modified/renamed between old_commit..new_commit."""
    rc_diff, diff_out = run_git(
        repo,
        "diff",
        "--name-only",
        "--diff-filter=ACMR",
        f"{old_commit}..{new_commit}",
        timeout=15,
    )
    if rc_diff != 0:
        raise GitCommandError(
            f"git diff {old_commit}..{new_commit} failed (exit {rc_diff})"
        )
    return [ln.strip() for ln in diff_out.splitlines() if ln.strip()]


def upsert_archive_cards(repo_artifact_dir: Path, new_cards: List[dict]) -> Path:
    """Atomically upsert cards into ``archive/cards.jsonl`` keyed by ``card_id``."""
    archive_path = repo_artifact_dir / ARCHIVE_CARDS_REL
    with repo_lock(repo_artifact_dir):
        by_key: Dict[str, dict] = {}
        extra: List[dict] = []
        if archive_path.is_file():
            try:
                raw_text = archive_path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                raw_text = ""
            for line in raw_text.splitlines():
                s = line.strip()
                if not s:
                    continue
                try:
                    obj = json.loads(s)
                except json.JSONDecodeError:
                    continue
                if isinstance(obj, dict):
                    key = str(obj.get("card_id") or obj.get("id") or "").strip()
                    if key:
                        by_key[key] = obj
                    else:
                        extra.append(obj)

        for card in new_cards:
            if not isinstance(card, dict):
                continue
            key = str(card.get("card_id") or card.get("id") or "").strip()
            if key:
                by_key[key] = dict(card)
            else:
                extra.append(dict(card))

        merged = [by_key[k] for k in sorted(by_key)] + extra
        write_jsonl(archive_path, merged)
    return archive_path


def mark_card_kept(repo_dir: Path, slug: str, card_id: str) -> dict:
    """Add `card_id` to `kept_card_ids` (and remove from `dismissed_card_ids`)."""
    versions = load_versions(repo_dir, slug)
    kept = list(versions.get("kept_card_ids") or [])
    if card_id not in kept:
        kept.append(card_id)
    dismissed = [cid for cid in (versions.get("dismissed_card_ids") or []) if cid != card_id]
    versions["kept_card_ids"] = kept
    versions["dismissed_card_ids"] = dismissed
    save_versions(repo_dir, versions)
    return versions


def mark_card_dismissed(repo_dir: Path, slug: str, card_id: str) -> dict:
    """Add `card_id` to `dismissed_card_ids`."""
    versions = load_versions(repo_dir, slug)
    dismissed = list(versions.get("dismissed_card_ids") or [])
    if card_id not in dismissed:
        dismissed.append(card_id)
    versions["dismissed_card_ids"] = dismissed
    save_versions(repo_dir, versions)
    return versions


def mine_delta(
    ws: Workspace,
    target: str,
    *,
    old_commit: Optional[str] = None,
    new_commit: str = "HEAD",
    fetch_remote: bool = False,
    dry_run: bool = False,
) -> dict:
    """Mine only newly added or modified patterns between `old_commit..new_commit`."""
    slug, repo, stage = resolve_clone(ws, target)
    repo_dir = ws.repos_dir / slug
    versions_path = repo_dir / VERSIONS_FILENAME
    versions = load_versions(repo_dir, slug)

    if fetch_remote:
        run_git(repo, "fetch", "--no-recurse-submodules", timeout=30)

    base_ref = old_commit or versions.get("latest_commit")
    if not base_ref:
        raise ValueError(
            f"no base commit available for {slug}; pass old_commit or record an initial snapshot"
        )

    rc_old, resolved_old = run_git(repo, "rev-parse", base_ref)
    resolved_old = resolved_old if rc_old == 0 and resolved_old else base_ref

    rc_new, resolved_new = run_git(repo, "rev-parse", new_commit)
    resolved_new_commit = resolved_new if rc_new == 0 and resolved_new else new_commit

    if resolved_old == resolved_new_commit:
        return {
            "status": "up_to_date",
            "slug": slug,
            "old_commit": resolved_old,
            "new_commit": resolved_new_commit,
            "changed_files": 0,
            "new_candidates": [],
        }

    changed_paths = git_changed_files(repo, resolved_old, resolved_new_commit)
    changed_set = set(changed_paths)

    pre_scan = _load_pre_scan_module(ws)
    scan_ctx = _ensure_scan_context(ws, slug, repo, pre_scan, dry_run=dry_run)
    records, _, _ = pre_scan.walk_files(repo)

    raw_rows: List[dict] = []
    if changed_set:
        rule_records = [
            rec for rec in records if rec[0] in changed_set or _is_rulebook_path(rec[0])
        ]
        other_records = [rec for rec in records if rec[0] in changed_set]

        rule_rows = extract_rule_statements(rule_records)
        attach_rule_provenance(repo, rule_rows, scan_ctx["git_gh"])
        _, unenforced_absences = attach_rule_enforcement(rule_rows, records)
        other_rows = extract_all_other_families(
            other_records,
            scan_ctx["git_gh"],
            scan_ctx["triggers"],
        )
        raw_rows = rule_rows + other_rows + unenforced_absences

    license_id = detect_license(repo)
    grouped = group_and_assign_ids(
        raw_rows,
        slug=slug,
        source_commit=resolved_new_commit,
        license_id=license_id,
    )

    seen = set(versions.get("seen_signatures") or [])
    new_candidates = [c for c in grouped if c.get("signature_hash") not in seen]

    old8 = resolved_old[:8]
    new8 = resolved_new_commit[:8]
    delta_path = ws.mine_dir / slug / f"delta_{old8}..{new8}.jsonl"
    if not dry_run:
        write_jsonl(delta_path, new_candidates)

    is_legacy_without_versions = slug in LEGACY_SLUGS and not versions_path.is_file()
    xray_id: Optional[str] = None
    if not dry_run and not is_legacy_without_versions:
        updated = record_xray_snapshot(
            repo_dir,
            slug,
            source_commit=resolved_new_commit,
            mode="delta",
            candidates=grouped,
            base_commit=resolved_old,
            changed_files=len(changed_paths),
        )
        if updated.get("xray_history"):
            xray_id = updated["xray_history"][-1].get("xray_id")

    return {
        "status": "ok",
        "slug": slug,
        "stage": stage,
        "dry_run": dry_run,
        "old_commit": resolved_old,
        "new_commit": resolved_new_commit,
        "changed_files": len(changed_paths),
        "changed_paths": changed_paths,
        "candidates_found": len(grouped),
        "new_candidates_count": len(new_candidates),
        "new_candidates": new_candidates,
        "delta_file": None if dry_run else str(delta_path),
        "xray_id": xray_id,
    }
