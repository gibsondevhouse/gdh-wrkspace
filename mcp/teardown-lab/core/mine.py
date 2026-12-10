"""Orchestrator for deterministic candidate mining (`lab mine`).

Standard library only (Python 3.10+). Never executes cloned repo code.
"""
from __future__ import annotations

import contextlib
import io
from pathlib import Path
from typing import Dict, List, Optional

from core import run_state, scan_lib
from core.extractors import extract_all_other_families
from core.miners_rules import (
    attach_rule_enforcement,
    attach_rule_provenance,
    extract_rule_statements,
)
from core.pool import max_pool_similarity, pool_db_path
from core.schema import EXTRACTOR_FAMILIES, group_and_assign_ids
from core.workspace import (
    LEGACY_SLUGS,
    Workspace,
    detect_license,
    read_json,
    resolve_clone,
    run_git,
    write_json,
    write_jsonl,
)
from core.yield_stats import build_yield_payload


def _load_pre_scan_module(ws: Optional[Workspace] = None):
    return scan_lib


def _ensure_scan_context(ws: Workspace, slug: str, repo: Path, pre_scan=None, *, dry_run: bool) -> dict:
    scanner = pre_scan or scan_lib
    scan_dir = ws.scans_dir / slug
    rc_head, raw_head = run_git(repo, "rev-parse", "HEAD")
    current_head = raw_head.strip() if rc_head == 0 and raw_head.strip() else None

    git_gh_path = scan_dir / "git_gh_trimmed.json"
    existing_git_gh = read_json(git_gh_path) if git_gh_path.is_file() else {}
    stale_head = bool(current_head and existing_git_gh.get("source_commit") != current_head)

    need_scan = stale_head or not all(
        (scan_dir / fname).is_file()
        for fname in ("token_map.json", "hubs.json", "triggers.json", "git_gh_trimmed.json")
    )
    if need_scan and not dry_run:
        with contextlib.redirect_stdout(io.StringIO()):
            scanner.main([str(repo), "--scans-root", str(ws.scans_dir), "--allow-unstaged", "--json"])

    if not need_scan or not dry_run:
        git_gh = read_json(git_gh_path)
        if current_head and git_gh.get("source_commit") != current_head:
            git_gh["source_commit"] = current_head
            if not dry_run:
                write_json(git_gh_path, git_gh)
        return {
            "token_map": read_json(scan_dir / "token_map.json"),
            "hubs": read_json(scan_dir / "hubs.json"),
            "triggers": read_json(scan_dir / "triggers.json"),
            "git_gh": git_gh,
        }

    # In-memory scan for --dry-run when scan cache is missing or stale
    records, top_stats, ws_stats = scanner.walk_files(repo)
    git_gh = scanner.build_git_gh_trimmed(repo, with_gh=False)
    if current_head:
        git_gh["source_commit"] = current_head
    return {
        "token_map": scanner.build_token_map(slug, records, top_stats, ws_stats),
        "hubs": scanner.build_hubs(records),
        "triggers": scanner.build_triggers(records),
        "git_gh": git_gh,
    }


def mine_repository(
    ws: Workspace,
    target: str,
    *,
    dry_run: bool = False,
    write_yield: Optional[bool] = None,
    max_log_s_queries: int = 25,
    pitch: bool = True,
    top_k: int = 5,
) -> dict:
    slug, repo, stage = resolve_clone(ws, target)
    scan_ctx = _ensure_scan_context(ws, slug, repo, scan_lib, dry_run=dry_run)

    records, _, _ = scan_lib.walk_files(repo)
    rc_head, head = run_git(repo, "rev-parse", "HEAD")
    current_head = head.strip() if rc_head == 0 and head.strip() else None
    source_commit = current_head or scan_ctx["git_gh"].get("source_commit")
    license_id = detect_license(repo)

    # 1. Priority Miners: Rule statements -> Provenance -> Rule-to-Check Map
    rule_rows = extract_rule_statements(records)
    attach_rule_provenance(repo, rule_rows, scan_ctx["git_gh"], max_log_s_queries=max_log_s_queries)
    rule_check_summary, unenforced_absences = attach_rule_enforcement(rule_rows, records)

    # 2. Remaining 9 families
    other_rows = extract_all_other_families(records, scan_ctx["git_gh"], scan_ctx["triggers"])
    raw_rows = rule_rows + other_rows + unenforced_absences

    grouped = group_and_assign_ids(
        raw_rows,
        slug=slug,
        source_commit=source_commit,
        license_id=license_id,
    )

    fam_counts: Dict[str, int] = {fam: 0 for fam in EXTRACTOR_FAMILIES}
    for row in grouped:
        fam_counts[row["family"]] = fam_counts.get(row["family"], 0) + 1

    hub_paths = {h["path"] for h in (scan_ctx["hubs"].get("top_hubs") or [])} | set(
        scan_ctx["hubs"].get("entrypoints") or []
    )
    candidate_files = {row["file"] for row in grouped}
    hubs_covered = len(hub_paths & candidate_files)
    readable_files = int((scan_ctx["token_map"] or {}).get("readable_source_files") or len(records))
    inj_hits = len(((scan_ctx["triggers"].get("flags") or {}).get("prompt_injection_hits")) or [])
    skipped_injection_count = sum(1 for row in grouped if row.get("prompt_injection_flag") is True)

    yield_payload = build_yield_payload(
        ws,
        slug=slug,
        source_commit=source_commit,
        license_id=license_id,
        readable_files=readable_files,
        candidates_raw=len(raw_rows),
        candidates_found=len(grouped),
        by_family=fam_counts,
        rule_check_summary=rule_check_summary,
        hubs_covered=hubs_covered,
        hubs_total=len(hub_paths),
        prompt_injection_hits=inj_hits,
    )

    mine_out = ws.mine_dir / slug
    should_write_repo_yield = (
        write_yield
        if write_yield is not None
        else not (slug in LEGACY_SLUGS and not (ws.repos_dir / slug / "run.json").is_file())
    )

    from core.cards import build_cards_for_candidates, select_top_pitches, write_archive_cards
    from core.ledger import append_or_upsert_ledger, build_ledger_from_candidates

    written: List[str] = []
    cards: Optional[List[dict]] = None
    versions_data: Optional[dict] = None
    repo_dir = ws.repos_dir / slug
    ledger_by_card_id: Dict[str, List[str]] = {}

    has_pool = pool_db_path(ws).is_file()
    sim_by_sig: Dict[str, float] = {}

    def _similarity_fn(row: dict) -> float:
        if not has_pool:
            return 0.0
        text = " ".join(
            str(row.get(k) or "")
            for k in ("symbol", "why", "snippet", "kind", "family")
        ).strip()
        sim = float(max_pool_similarity(ws, text)) if text else 0.0
        sig = str(row.get("signature_hash") or "")
        if sig:
            sim_by_sig[sig] = sim
        return sim

    if not dry_run:
        write_jsonl(mine_out / "candidates.jsonl", grouped)
        write_json(mine_out / "rule_check_map.json", rule_check_summary)
        write_json(mine_out / "summary.json", yield_payload)
        written.extend([
            str(mine_out / "candidates.jsonl"),
            str(mine_out / "rule_check_map.json"),
            str(mine_out / "summary.json"),
        ])

        if should_write_repo_yield and (repo_dir.is_dir() or write_yield is True):
            y_path = repo_dir / "yield.json"
            write_json(y_path, yield_payload)
            written.append(str(y_path))
            ev_path = run_state.record_mine_evidence(ws.repos_dir, slug, mine_out, yield_payload)
            written.append(str(ev_path))

            # Build & write ledger.jsonl, archive/cards.jsonl, and update versions.json
            ledger_rows = build_ledger_from_candidates(slug, source_commit, grouped)
            ledger_path = append_or_upsert_ledger(repo_dir, ledger_rows, prune_stale=True)
            written.append(str(ledger_path))

            for lrow in ledger_rows:
                cid = str(lrow.get("card_id") or "").strip()
                lid = str(lrow.get("ledger_id") or "").strip()
                if cid and lid:
                    ledger_by_card_id.setdefault(cid, []).append(lid)

            cards = build_cards_for_candidates(
                slug,
                grouped,
                hub_paths=hub_paths,
                similarity_fn=_similarity_fn,
                repo_path=repo,
                ledger_by_card_id=ledger_by_card_id,
            )
            for card in cards:
                sig = str(card.get("signature_hash") or "")
                card["already_in_library"] = bool(sim_by_sig.get(sig, 0.0) >= 0.75)
            cards_path = write_archive_cards(repo_dir, cards)
            written.append(str(cards_path))

            # Lazy import avoids circular dependency with core.versions.
            # Only auto-record snapshot when write_yield=True (explicit CLI/MCP x-ray)
            # so callers that manage snapshots manually (e.g. test_ledger_and_versions)
            # do not get a duplicate xray_history entry.
            if write_yield is True:
                from core.versions import record_xray_snapshot

                versions_data = record_xray_snapshot(
                    repo_dir,
                    slug,
                    source_commit=source_commit or "HEAD",
                    mode="full",
                    candidates=grouped,
                )
                written.append(str(repo_dir / "versions.json"))

    top_pitches: List[dict] = []
    if pitch:
        if cards is None:
            cards = build_cards_for_candidates(
                slug,
                grouped,
                hub_paths=hub_paths,
                similarity_fn=_similarity_fn,
                repo_path=repo,
                ledger_by_card_id=ledger_by_card_id or None,
            )
            for card in cards:
                sig = str(card.get("signature_hash") or "")
                card["already_in_library"] = bool(sim_by_sig.get(sig, 0.0) >= 0.75)
        if versions_data is None and (repo_dir / "versions.json").is_file():
            versions_data = read_json(repo_dir / "versions.json")
        kept_ids = set((versions_data or {}).get("kept_card_ids") or [])
        dismissed_ids = set((versions_data or {}).get("dismissed_card_ids") or [])
        top_pitches = select_top_pitches(
            cards,
            k=top_k,
            kept_ids=kept_ids,
            dismissed_ids=dismissed_ids,
        )

    return {
        "slug": slug,
        "stage": stage,
        "dry_run": dry_run,
        "source_commit": source_commit,
        "license": license_id,
        "readable_files": readable_files,
        "candidates_raw": len(raw_rows),
        "candidates_found": len(grouped),
        "candidates_per_1k_files": yield_payload["candidates_per_1k_files"],
        "by_family": fam_counts,
        "rule_check_summary": yield_payload["rule_check_summary"],
        "hubs_covered": hubs_covered,
        "hubs_total": len(hub_paths),
        "prompt_injection_hits": inj_hits,
        "skipped_injection_count": skipped_injection_count,
        "top_pitches": top_pitches,
        "files_written": written,
    }
