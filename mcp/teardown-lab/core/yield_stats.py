"""Funnel yield tracking (yield.json) and aggregate `lab stats` reporting."""
from __future__ import annotations

import datetime as dt
import json
import os
import statistics
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.workspace import Workspace, read_json


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def _count_drafted_units(ws: Workspace, slug: str) -> int:
    repo_dir = ws.repos_dir / slug
    if not repo_dir.is_dir():
        return 0
    skills = len(list(repo_dir.glob("skills/*/SKILL.md")))
    agents = len([p for p in (repo_dir / "agents").glob("*.md") if p.name not in ("README.md", "INDEX.md")]) if (repo_dir / "agents").is_dir() else 0
    typed_units = len(list(repo_dir.glob("units/*/unit.json")))
    return skills + agents + typed_units


def _count_published_units(ws: Workspace, slug: str) -> int:
    if not ws.upstream_studies_dir:
        return 0
    study_dir = ws.upstream_studies_dir / slug
    if not study_dir.is_dir():
        return 0
    skills = len(list(study_dir.glob("skills/*/SKILL.md")))
    agents = len([p for p in (study_dir / "agents").glob("*.md") if p.name not in ("README.md", "INDEX.md")]) if (study_dir / "agents").is_dir() else 0
    return skills + agents


def _tokens_and_turns(ws: Workspace, slug: str) -> tuple:
    run_data = read_json(ws.repos_dir / slug / "run.json")
    phases = run_data.get("phases") or {}
    tokens = 0
    turns = 0
    for info in phases.values():
        if isinstance(info, dict):
            if isinstance(info.get("tokens"), int):
                tokens += info["tokens"]
            if isinstance(info.get("turns"), int):
                turns += info["turns"]
    return tokens, turns


def build_yield_payload(
    ws: Workspace,
    *,
    slug: str,
    source_commit: Optional[str],
    license_id: str,
    readable_files: int,
    candidates_raw: int,
    candidates_found: int,
    by_family: Dict[str, int],
    rule_check_summary: dict,
    hubs_covered: int,
    hubs_total: int,
    prompt_injection_hits: int,
) -> dict:
    existing = read_json(ws.repos_dir / slug / "yield.json")
    drafted = _count_drafted_units(ws, slug)
    published = _count_published_units(ws, slug)
    tokens, turns = _tokens_and_turns(ws, slug)
    per_1k = round((candidates_found * 1000.0) / max(readable_files, 1), 1)

    return {
        "schema_version": 1,
        "slug": slug,
        "updated_at": utc_now(),
        "source_commit": source_commit,
        "license": license_id,
        "readable_files": readable_files,
        "candidates_raw": candidates_raw,
        "candidates_found": candidates_found,
        "candidates_per_1k_files": per_1k,
        "candidates_kept": int(existing.get("candidates_kept", 0)),
        "units_drafted": max(drafted, int(existing.get("units_drafted", 0))),
        "units_passed": int(existing.get("units_passed", 0)),
        "units_published": max(published, int(existing.get("units_published", 0))),
        "units_reused": int(existing.get("units_reused", 0)),
        "tokens_spent": tokens or int(existing.get("tokens_spent", 0)),
        "turns_spent": turns or int(existing.get("turns_spent", 0)),
        "hubs_covered": hubs_covered,
        "hubs_total": hubs_total,
        "prompt_injection_hits": prompt_injection_hits,
        "by_family": by_family,
        "rule_check_summary": {
            "total_rules": rule_check_summary.get("total_rules", 0),
            "enforced": rule_check_summary.get("enforced", 0),
            "partial": rule_check_summary.get("partial", 0),
            "unenforced": rule_check_summary.get("unenforced", 0),
            "with_failure_story": rule_check_summary.get("with_failure_story", 0),
        },
    }


def record_card_kept(repos_dir: Path, slug: str, *, passed_validation: bool = True) -> dict:
    """Atomically increment kept/drafted/passed/published counts in repos/<slug>/yield.json."""
    y_path = repos_dir / slug / "yield.json"
    y_path.parent.mkdir(parents=True, exist_ok=True)
    data = read_json(y_path) or {"schema_version": 1, "slug": slug}
    data["schema_version"] = int(data.get("schema_version") or 1)
    data["slug"] = slug
    data["updated_at"] = utc_now()
    data["candidates_kept"] = int(data.get("candidates_kept", 0)) + 1
    data["units_drafted"] = int(data.get("units_drafted", 0)) + 1
    if passed_validation:
        data["units_passed"] = int(data.get("units_passed", 0)) + 1
        data["units_published"] = int(data.get("units_published", 0)) + 1

    payload = json.dumps(data, indent=2) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=".yield-", suffix=".tmp", dir=str(y_path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(payload)
        os.replace(tmp_name, y_path)
    except (ImportError, OSError, ValueError, RuntimeError):
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return data


def collect_lab_stats(ws: Workspace, slug_filter: Optional[str] = None) -> dict:
    slugs = set()
    if ws.repos_dir.is_dir():
        for d in ws.repos_dir.iterdir():
            if d.is_dir() and not d.name.startswith(("_", ".")) and "__" in d.name:
                slugs.add(d.name)
    if ws.mine_dir.is_dir():
        for d in ws.mine_dir.iterdir():
            if d.is_dir() and not d.name.startswith(("_", ".")) and "__" in d.name:
                slugs.add(d.name)

    if slug_filter:
        slugs = {s for s in slugs if slug_filter.lower() in s.lower()}

    rows: List[dict] = []
    totals: Dict[str, Any] = {
        "repos_total": 0,
        "repos_mined": 0,
        "candidates_raw": 0,
        "candidates_found": 0,
        "candidates_kept": 0,
        "units_drafted": 0,
        "units_passed": 0,
        "units_published": 0,
        "units_reused": 0,
        "tokens_spent": 0,
        "rules_total": 0,
        "rules_enforced": 0,
        "rules_unenforced": 0,
        "rules_with_failure_story": 0,
    }
    densities: List[float] = []

    for slug in sorted(slugs):
        totals["repos_total"] += 1
        y_path = ws.repos_dir / slug / "yield.json"
        s_path = ws.mine_dir / slug / "summary.json"
        data = read_json(y_path) or read_json(s_path)
        if data:
            totals["repos_mined"] += 1
            for k in (
                "candidates_raw",
                "candidates_found",
                "candidates_kept",
                "units_drafted",
                "units_passed",
                "units_published",
                "units_reused",
                "tokens_spent",
            ):
                totals[k] += int(data.get(k, 0))
            rcs = data.get("rule_check_summary") or {}
            totals["rules_total"] += int(rcs.get("total_rules", 0))
            totals["rules_enforced"] += int(rcs.get("enforced", 0))
            totals["rules_unenforced"] += int(rcs.get("unenforced", 0))
            totals["rules_with_failure_story"] += int(rcs.get("with_failure_story", 0))
            if isinstance(data.get("candidates_per_1k_files"), (int, float)):
                densities.append(float(data["candidates_per_1k_files"]))
            rows.append({
                "slug": slug,
                "mined": True,
                "source": "repos/yield.json" if y_path.is_file() else "_sandbox/mine",
                "license": data.get("license", "unknown"),
                "candidates_found": data.get("candidates_found", 0),
                "candidates_per_1k": data.get("candidates_per_1k_files", 0),
                "kept": data.get("candidates_kept", 0),
                "drafted": data.get("units_drafted", 0),
                "published": data.get("units_published", 0),
                "rules_enforced": rcs.get("enforced", 0),
                "rules_total": rcs.get("total_rules", 0),
                "hubs": f"{data.get('hubs_covered', 0)}/{data.get('hubs_total', 0)}",
            })
        else:
            drafted = _count_drafted_units(ws, slug)
            published = _count_published_units(ws, slug)
            totals["units_drafted"] += drafted
            totals["units_published"] += published
            rows.append({
                "slug": slug,
                "mined": False,
                "source": "unmined",
                "license": "unknown",
                "candidates_found": 0,
                "candidates_per_1k": 0,
                "kept": 0,
                "drafted": drafted,
                "published": published,
                "rules_enforced": 0,
                "rules_total": 0,
                "hubs": "0/0",
            })

    totals["median_candidates_per_1k_files"] = round(statistics.median(densities), 1) if densities else 0.0
    return {"totals": totals, "repos": rows}


def format_stats_table(stats: dict) -> str:
    t = stats["totals"]
    lines = [
        "# teardown-lab extraction funnel",
        "",
        (
            f"- **Repos:** {t['repos_mined']}/{t['repos_total']} mined | "
            f"**Candidates:** {t['candidates_found']} grouped ({t['candidates_raw']} raw, "
            f"median {t['median_candidates_per_1k_files']}/1k files)"
        ),
        (
            f"- **Units:** {t['candidates_kept']} kept -> {t['units_drafted']} drafted -> "
            f"{t['units_passed']} passed -> {t['units_published']} published ({t['units_reused']} reused)"
        ),
        (
            f"- **Rules:** {t['rules_enforced']}/{t['rules_total']} enforced, "
            f"{t['rules_unenforced']} unenforced, {t['rules_with_failure_story']} with failure story"
        ),
        "",
        "| Repo | Source | License | Candidates (/1k) | Rules (enf/tot) | Drafted | Published | Hubs |",
        "|---|---|---|---:|---:|---:|---:|---:|",
    ]
    for r in stats["repos"]:
        cand_col = f"{r['candidates_found']} ({r['candidates_per_1k']})" if r["mined"] else "-"
        rules_col = f"{r['rules_enforced']}/{r['rules_total']}" if r["mined"] else "-"
        lines.append(
            f"| `{r['slug']}` | {r['source']} | {r['license']} | {cand_col} | {rules_col} | "
            f"{r['drafted']} | {r['published']} | {r['hubs']} |"
        )
    return "\n".join(lines)
