"""Unit-testable handler implementations for the 9 canonical teardown-harvester MCP tools."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.cards import (
    build_cards_for_candidates,
    keep_card_to_gold_shelf,
    load_archive_cards,
    load_gold_cards,
    select_top_pitches,
)
from core.clone_ops import clone_or_locate_repo
from core.judge import judge_cards_via_ollama, persist_judged_card
from core.ledger import append_or_upsert_ledger, build_ledger_from_candidates
from core.mine import mine_repository
from core.pool import pool_db_path, rebuild_pool, search_pool
from core.schema import CARD_ID_RE
from core.versions import (
    load_versions,
    mark_card_dismissed,
    mine_delta,
    upsert_archive_cards,
)
from core.workspace import (
    HarvesterError,
    PathBoundaryError,
    ValidationFailedError,
    Workspace,
    classify_license,
    read_json,
    resolve_clone,
)


def _error_response(exc: BaseException) -> Dict[str, Any]:
    return {
        "status": "error",
        "error": str(exc),
        "error_type": type(exc).__name__,
    }


def _validate_slug(slug: str) -> str:
    clean = str(slug or "").strip()
    if not clean or "/" in clean or "\\" in clean or ".." in clean:
        raise PathBoundaryError(f"invalid repo slug: {slug!r}")
    return clean


def _validate_card_id(card_id: str) -> str:
    clean = str(card_id or "").strip()
    if not CARD_ID_RE.match(clean):
        raise ValidationFailedError(f"invalid card_id: {card_id!r}")
    return clean


def _compact_pitch(card: dict) -> dict:
    front = card.get("front") or {}
    back = card.get("back") or {}
    prov = card.get("provenance") or {}
    score = card.get("score") or {}
    return {
        "card_id": card.get("card_id"),
        "slug": card.get("slug"),
        "unit_type": card.get("unit_type"),
        "title": front.get("title"),
        "what_it_solves": front.get("what_it_solves"),
        "what_breaks_without_it": front.get("what_breaks_without_it"),
        "when_to_ask_for_it": front.get("when_to_ask_for_it"),
        "ask_your_agent_prompt": front.get("ask_your_agent_prompt"),
        "citations": back.get("citations") or [],
        "verify": back.get("verify") or {},
        "net_score": score.get("net_score", 0.0),
        "judged": bool(card.get("judged")),
        "license": prov.get("license"),
        "license_tier": card.get("license_tier"),
        "source_commit": prov.get("source_commit"),
    }


def _format_search_hit(item: dict, *, compact: bool) -> dict:
    if not compact:
        return item
    card = item.get("card") or {}
    front = card.get("front") or {}
    score = card.get("score") or {}
    return {
        "card_id": item.get("card_id"),
        "scope": item.get("scope"),
        "slug": item.get("slug"),
        "unit_type": item.get("unit_type"),
        "rrf_score": item.get("rrf_score"),
        "title": front.get("title"),
        "what_it_solves": front.get("what_it_solves"),
        "when_to_ask_for_it": front.get("when_to_ask_for_it"),
        "net_score": score.get("net_score", 0.0),
        "judged": bool(card.get("judged")),
        "license_tier": card.get("license_tier"),
    }


def _find_card_in_repo(repo_dir: Path, card_id: str) -> Optional[dict]:
    gold_path = repo_dir / "cards" / f"{card_id}.json"
    if gold_path.is_file():
        data = read_json(gold_path)
        if data:
            return data
    for c in load_archive_cards(repo_dir):
        if c.get("card_id") == card_id:
            return c
    return None


def _promote_sandbox_candidate_if_present(
    ws: Workspace,
    slug: str,
    card_id: str,
) -> bool:
    cand_path = ws.mine_dir / slug / "candidates.jsonl"
    if not cand_path.is_file():
        return False
    cands: List[dict] = []
    for line in cand_path.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if not s:
            continue
        try:
            obj = json.loads(s)
            if isinstance(obj, dict):
                cands.append(obj)
        except json.JSONDecodeError:
            continue
    if not cands:
        return False

    repo_path: Optional[Path] = None
    try:
        _, repo_path, _ = resolve_clone(ws, slug)
    except HarvesterError:
        repo_path = None

    cards = build_cards_for_candidates(slug, cands, repo_path=repo_path)
    match = next((c for c in cards if c.get("card_id") == card_id), None)
    if match is None:
        return False
    upsert_archive_cards(ws.repos_dir / slug, [match])
    return True


def handle_search_library(
    workspace: Workspace,
    query: str,
    top_k: int = 5,
    scope: str = "gold",
    offset: int = 0,
    compact: bool = True,
) -> Dict[str, Any]:
    """Search the Gold Shelf (or archive/all) library of reusable cards."""
    try:
        if not pool_db_path(workspace).is_file():
            return {
                "status": "pool_not_built",
                "query": query,
                "scope": scope,
                "total_hits": 0,
                "results": [],
            }
        clamped_k = max(1, min(int(top_k), 25))
        off = max(0, int(offset))
        res = search_pool(
            workspace,
            query,
            scope=scope,
            top_k=clamped_k,
            offset=off,
        )
        results = res.get("results") or []
        return {
            "status": "ok",
            "query": res["query"],
            "scope": res["scope"],
            "mode": res["mode"],
            "total_hits": res["total_hits"],
            "offset": off,
            "results": [_format_search_hit(r, compact=compact) for r in results],
        }
    except (HarvesterError, SystemExit, KeyError, ValueError) as exc:
        return _error_response(exc)


def handle_search_repo_archive(
    workspace: Workspace,
    repo_slug: str,
    query: str = "",
    top_k: int = 10,
    offset: int = 0,
    compact: bool = True,
) -> Dict[str, Any]:
    """Search unpromoted Back-Archive cards for a repository."""
    try:
        slug = _validate_slug(repo_slug)
        clamped_k = max(1, min(int(top_k), 50))
        off = max(0, int(offset))
        q = (query or "").strip()

        if q and pool_db_path(workspace).is_file():
            res = search_pool(
                workspace,
                q,
                scope="archive",
                slug=slug,
                top_k=clamped_k,
                offset=off,
            )
            results = res.get("results") or []
            return {
                "status": "ok",
                "query": q,
                "repo_slug": slug,
                "mode": res["mode"],
                "total_hits": res["total_hits"],
                "offset": off,
                "results": [_format_search_hit(r, compact=compact) for r in results],
            }

        repo_dir = workspace.repos_dir / slug
        cards = load_archive_cards(repo_dir)
        versions = load_versions(repo_dir, slug)
        kept = set(versions.get("kept_card_ids") or [])
        dismissed = set(versions.get("dismissed_card_ids") or [])
        unpromoted = [
            c for c in cards
            if c.get("card_id") not in kept and c.get("card_id") not in dismissed
        ]

        if q:
            needle = q.lower()
            filtered = []
            for c in unpromoted:
                front = c.get("front") or {}
                back = c.get("back") or {}
                hay = " ".join([
                    str(c.get("card_id") or ""),
                    str(front.get("title") or ""),
                    str(front.get("what_it_solves") or ""),
                    str(back.get("technical_summary") or ""),
                ]).lower()
                if needle in hay:
                    filtered.append(c)
            unpromoted = filtered

        unpromoted.sort(
            key=lambda c: (-float((c.get("score") or {}).get("net_score") or 0.0), str(c.get("card_id") or ""))
        )
        sliced_cards = unpromoted[off : off + clamped_k]
        items = [
            {
                "card_id": c.get("card_id"),
                "scope": "archive",
                "slug": slug,
                "unit_type": c.get("unit_type"),
                "rrf_score": None,
                "card": c,
            }
            for c in sliced_cards
        ]
        return {
            "status": "ok",
            "query": q,
            "repo_slug": slug,
            "mode": "archive_scan",
            "total_hits": len(unpromoted),
            "offset": off,
            "results": [_format_search_hit(it, compact=compact) for it in items],
        }
    except (HarvesterError, SystemExit, KeyError, ValueError) as exc:
        return _error_response(exc)


def handle_list_xrayed_repos(
    workspace: Workspace,
    filter: Optional[str] = None,
) -> Dict[str, Any]:
    """List repositories that have been X-rayed or mined in teardown-lab."""
    try:
        needle = (filter or "").strip().lower()
        repos: List[dict] = []
        if workspace.repos_dir.is_dir():
            for repo_dir in sorted(workspace.repos_dir.iterdir()):
                if not repo_dir.is_dir() or repo_dir.name.startswith(("_", ".")):
                    continue
                slug = repo_dir.name
                if needle and needle not in slug.lower():
                    continue
                versions = load_versions(repo_dir, slug)
                yield_data = read_json(repo_dir / "yield.json")
                archive_cards = load_archive_cards(repo_dir)
                gold_cards = load_gold_cards(repo_dir)
                repos.append({
                    "slug": slug,
                    "latest_commit": versions.get("latest_commit") or yield_data.get("source_commit"),
                    "latest_xrayed_at": versions.get("latest_xrayed_at") or yield_data.get("updated_at"),
                    "license": yield_data.get("license") or "unknown",
                    "candidates_found": yield_data.get("candidates_found", len(archive_cards)),
                    "archive_cards_count": len(archive_cards),
                    "gold_cards_count": len(gold_cards),
                    "kept_count": len(versions.get("kept_card_ids") or []),
                })
        return {"status": "ok", "count": len(repos), "repos": repos}
    except (HarvesterError, SystemExit, KeyError, ValueError) as exc:
        return _error_response(exc)


def handle_get_card(
    workspace: Workspace,
    card_id: str,
    repo_slug: Optional[str] = None,
) -> Dict[str, Any]:
    """Fetch a full Two-Sided Card by card_id."""
    try:
        cid = _validate_card_id(card_id)
        found: Optional[dict] = None
        if repo_slug is not None:
            slug = _validate_slug(repo_slug)
            found = _find_card_in_repo(workspace.repos_dir / slug, cid)
        elif workspace.repos_dir.is_dir():
            for repo_dir in sorted(workspace.repos_dir.iterdir()):
                if not repo_dir.is_dir() or repo_dir.name.startswith(("_", ".")):
                    continue
                found = _find_card_in_repo(repo_dir, cid)
                if found is not None:
                    break

        if found is None:
            raise KeyError(f"card not found: {cid}")

        back = found.get("back") or {}
        prov = found.get("provenance") or {}
        lic_tier = found.get("license_tier") or classify_license(str(prov.get("license") or "missing"))["tier"]
        return {
            "status": "ok",
            "card_id": found.get("card_id"),
            "slug": found.get("slug"),
            "unit_type": found.get("unit_type"),
            "judged": bool(found.get("judged")),
            "license_tier": lic_tier,
            "code_excerpt": back.get("code_excerpt", ""),
            "test_excerpt": back.get("test_excerpt", ""),
            "provenance": prov,
            "citations": back.get("citations") or [],
            "card": found,
        }
    except (HarvesterError, SystemExit, KeyError, ValueError) as exc:
        return _error_response(exc)


def handle_dismiss_card(
    workspace: Workspace,
    repo_slug: str,
    card_id: str,
) -> Dict[str, Any]:
    """Mark a pitched card as dismissed for a repository."""
    try:
        slug = _validate_slug(repo_slug)
        cid = _validate_card_id(card_id)
        versions = mark_card_dismissed(workspace.repos_dir / slug, slug, cid)
        return {
            "status": "ok",
            "slug": slug,
            "card_id": cid,
            "dismissed_card_ids": versions.get("dismissed_card_ids") or [],
        }
    except (HarvesterError, SystemExit, KeyError, ValueError) as exc:
        return _error_response(exc)


def handle_judge_card(
    workspace: Workspace,
    repo_slug: str,
    card_id: str,
    title: str,
    what_it_solves: str,
    what_breaks_without_it: str,
    when_to_ask_for_it: str,
    ask_your_agent_prompt: str,
    technical_summary: str,
    implementation_rules: List[str],
    verify_command: str = "",
    verify_cases: Optional[List[str]] = None,
    judge_model: str = "mcp-host-agent",
) -> Dict[str, Any]:
    """Persist LLM-judged Two-Sided Card front/back fields and re-index the pool."""
    try:
        slug = _validate_slug(repo_slug)
        cid = _validate_card_id(card_id)
        payload = {
            "front": {
                "title": title,
                "what_it_solves": what_it_solves,
                "what_breaks_without_it": what_breaks_without_it,
                "when_to_ask_for_it": when_to_ask_for_it,
                "ask_your_agent_prompt": ask_your_agent_prompt,
            },
            "back": {
                "technical_summary": technical_summary,
                "implementation_rules": implementation_rules,
                "verify": {
                    "status": "extracted_unexecuted" if verify_command.strip() else "unverified",
                    "command": verify_command.strip(),
                    "cases": list(verify_cases or []),
                },
            },
        }
        updated = persist_judged_card(
            workspace,
            slug,
            cid,
            payload,
            judge_model=judge_model,
        )
        rebuild_pool(workspace)
        return {
            "status": "ok",
            "slug": slug,
            "card_id": cid,
            "judged": True,
            "judge_model": updated.get("judge_model"),
            "card": updated,
        }
    except (HarvesterError, SystemExit, KeyError, ValueError) as exc:
        return _error_response(exc)


def handle_xray_repo(
    workspace: Workspace,
    repo_url_or_slug: str,
    max_pitches: int = 5,
    stage: str = "staging",
    refresh: bool = True,
    auto_judge_ollama: bool = False,
) -> Dict[str, Any]:
    """Safely clone (hooks off) or refresh a repo, statically mine it, rebuild pool, and pitch top cards."""
    try:
        target = repo_url_or_slug.strip()
        clamped_k = max(1, min(int(max_pitches), 10))
        slug, _, actual_stage = clone_or_locate_repo(
            workspace,
            target,
            stage=stage,
            fetch_remote=refresh,
        )
        res = mine_repository(
            workspace,
            f"{actual_stage}/{slug}",
            dry_run=False,
            write_yield=True,
            pitch=True,
            top_k=clamped_k,
        )
        pitches = list(res.get("top_pitches") or [])
        if auto_judge_ollama and pitches:
            judged_cards = judge_cards_via_ollama(pitches)
            persisted: List[dict] = []
            for jc in judged_cards:
                persisted.append(
                    persist_judged_card(
                        workspace,
                        slug,
                        str(jc["card_id"]),
                        jc,
                        judge_model=str(jc.get("judge_model") or "ollama"),
                    )
                )
            pitches = persisted

        rebuild_pool(workspace)
        versions = load_versions(workspace.repos_dir / slug, slug)
        lic_info = classify_license(str(res.get("license") or "missing"))
        compact_pitches = [_compact_pitch(c) for c in pitches]
        return {
            "status": "ok",
            "slug": res["slug"],
            "stage": res["stage"],
            "source_commit": res["source_commit"],
            "xrayed_at": versions.get("latest_xrayed_at"),
            "license": res["license"],
            "license_spdx": lic_info["spdx"],
            "license_tier": lic_info["tier"],
            "license_warning": lic_info["warning"],
            "prompt_injection_hits": res.get("prompt_injection_hits", 0),
            "skipped_injection_count": res.get("skipped_injection_count", 0),
            "candidates_found": res["candidates_found"],
            "pitches": compact_pitches,
            "top_pitches": compact_pitches,
        }
    except (HarvesterError, SystemExit, KeyError, ValueError) as exc:
        return _error_response(exc)


def handle_xray_repo_updates(
    workspace: Workspace,
    repo_slug: str,
    max_pitches: int = 5,
    since_commit: Optional[str] = None,
    fetch_remote: bool = True,
) -> Dict[str, Any]:
    """Run a delta X-ray on an already-cloned repository since its last snapshot."""
    try:
        slug = _validate_slug(repo_slug)
        clamped_k = max(1, min(int(max_pitches), 10))
        delta = mine_delta(
            workspace,
            slug,
            old_commit=since_commit,
            fetch_remote=fetch_remote,
            dry_run=False,
        )
        if delta.get("status") == "up_to_date":
            return {
                "status": "up_to_date",
                "slug": delta["slug"],
                "old_commit": delta.get("old_commit"),
                "new_commit": delta.get("new_commit"),
                "changed_files": 0,
                "new_candidates_count": 0,
                "pitches": [],
                "top_pitches": [],
            }

        repo_dir = workspace.repos_dir / delta["slug"]
        _, repo_path, _ = resolve_clone(workspace, delta["slug"])
        new_cands = delta.get("new_candidates") or []

        ledger_rows = build_ledger_from_candidates(
            delta["slug"],
            delta.get("new_commit"),
            new_cands,
        )
        if ledger_rows:
            append_or_upsert_ledger(repo_dir, ledger_rows, prune_stale=False)

        ledger_by_card_id: Dict[str, List[str]] = {}
        for lrow in ledger_rows:
            cid = str(lrow.get("card_id") or "").strip()
            lid = str(lrow.get("ledger_id") or "").strip()
            if cid and lid:
                ledger_by_card_id.setdefault(cid, []).append(lid)

        cards = build_cards_for_candidates(
            delta["slug"],
            new_cands,
            repo_path=repo_path,
            ledger_by_card_id=ledger_by_card_id or None,
        )
        if cards:
            upsert_archive_cards(repo_dir, cards)
            rebuild_pool(workspace)

        versions = load_versions(repo_dir, delta["slug"])
        pitches = select_top_pitches(
            cards,
            k=clamped_k,
            kept_ids=set(versions.get("kept_card_ids") or []),
            dismissed_ids=set(versions.get("dismissed_card_ids") or []),
        )
        compact_pitches = [_compact_pitch(c) for c in pitches]
        return {
            "status": delta["status"],
            "slug": delta["slug"],
            "old_commit": delta.get("old_commit"),
            "new_commit": delta.get("new_commit"),
            "changed_files": delta.get("changed_files", 0),
            "new_candidates_count": delta.get("new_candidates_count", len(new_cands)),
            "xray_id": delta.get("xray_id"),
            "pitches": compact_pitches,
            "top_pitches": compact_pitches,
        }
    except (HarvesterError, SystemExit, KeyError, ValueError) as exc:
        return _error_response(exc)


def handle_keep_card(
    workspace: Workspace,
    repo_slug: str,
    card_id: str,
    export_skill: bool = True,
    allow_copyleft: bool = True,
    allow_tainted: bool = False,
) -> Dict[str, Any]:
    """Promote an archive card to the Gold Shelf and optionally export a SKILL.md."""
    try:
        slug = _validate_slug(repo_slug)
        cid = _validate_card_id(card_id)
        try:
            result = keep_card_to_gold_shelf(
                workspace,
                slug,
                cid,
                export_skill=export_skill,
                allow_copyleft=allow_copyleft,
                allow_tainted=allow_tainted,
            )
        except KeyError:
            if _promote_sandbox_candidate_if_present(workspace, slug, cid):
                result = keep_card_to_gold_shelf(
                    workspace,
                    slug,
                    cid,
                    export_skill=export_skill,
                    allow_copyleft=allow_copyleft,
                    allow_tainted=allow_tainted,
                )
            else:
                raise

        rebuild_pool(workspace)
        return {"status": "ok", **result}
    except (HarvesterError, SystemExit, KeyError, ValueError) as exc:
        return _error_response(exc)
