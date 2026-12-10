#!/usr/bin/env python3
"""Build and query the teardown-lab unified 3-memory repository catalog.

Standard library only (Python 3.9+).
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Optional

FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n", re.DOTALL)
AGENT_SUBDIRS = {"skills", "agents", "hooks", "workflows"}
EXEMPT_DOC_NAMES = {"README.md", "TEMPLATE.md", "INDEX.md"}
CLONE_STAGES = ("contributing", "active-teardown", "staging")
LOCAL_MILESTONE_ORDER = (
    "pruned",
    "extracted",
    "dissected",
    "partial",
    "audited",
    "planned",
    "scanned",
    "staged",
)


def _read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def _parse_frontmatter(text: str) -> dict[str, Any]:
    m = FRONTMATTER_RE.match(text)
    if not m:
        return {}
    out: dict[str, Any] = {}
    parent: Optional[str] = None
    for raw in m.group(1).splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip())
        line = raw.strip()
        if line.startswith("- "):
            key = parent if indent else "_list"
            if key:
                out.setdefault(key, [])
                if isinstance(out[key], list):
                    out[key].append(line[2:].strip().strip("'\""))
            continue
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        key, value = key.strip(), value.strip()
        if indent and parent:
            key = f"{parent}.{key}"
        else:
            parent = key
        if value.startswith("[") and value.endswith("]"):
            out[key] = [v.strip().strip("'\"") for v in value[1:-1].split(",") if v.strip()]
        elif value == "":
            out[key] = [] if key not in out else out[key]
        else:
            out[key] = value.strip("'\"")
    return out


def _default_dirs() -> tuple[Path, Path, Path, Path, Path]:
    here = Path(__file__).resolve()
    for base in here.parents:
        if (base / "repos").is_dir() and (base / "brief.md").is_file():
            gdh_dev = base.parents[1]
            clones = gdh_dev / "clones"
            return (
                base / "repos",
                clones,
                clones / "_sandbox" / "scans",
                clones / "_sandbox" / "baselines",
                gdh_dev.parent / "gdh-wrkspace" / "studies",
            )
    cwd = Path.cwd().resolve()
    for base in [cwd] + list(cwd.parents):
        if (base / "projects" / "teardown-lab" / "repos").is_dir():
            clones = base / "clones"
            return (
                base / "projects" / "teardown-lab" / "repos",
                clones,
                clones / "_sandbox" / "scans",
                clones / "_sandbox" / "baselines",
                base.parent / "gdh-wrkspace" / "studies",
            )
        if (base / "repos").is_dir() and (base / "brief.md").is_file():
            gdh_dev = base.parents[1]
            clones = gdh_dev / "clones"
            return (
                base / "repos",
                clones,
                clones / "_sandbox" / "scans",
                clones / "_sandbox" / "baselines",
                gdh_dev.parent / "gdh-wrkspace" / "studies",
            )
    raise SystemExit("error: could not locate teardown-lab/repos directory")


def _read_triggers(scans_dir: Path, slug: str) -> tuple[list[str], list[str]]:
    trig_path = scans_dir / slug / "triggers.json"
    if not trig_path.is_file():
        return [], []
    try:
        data = json.loads(trig_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return [], []
    triggers: list[str] = []
    tags: list[str] = []
    if isinstance(data, list):
        triggers = [str(x) for x in data if x]
    elif isinstance(data, dict):
        for k in ("triggers", "stack_triggers", "stack"):
            val = data.get(k)
            if isinstance(val, list):
                triggers.extend(str(x) for x in val if x)
            elif isinstance(val, dict):
                triggers.extend(str(key) for key, enabled in val.items() if enabled)
        raw_tags = data.get("tags")
        if isinstance(raw_tags, list):
            tags.extend(str(x) for x in raw_tags if x)
    return sorted(set(triggers)), sorted(set(tags))


def _collect_skills_and_agents(base_dir: Path) -> tuple[list[str], list[str]]:
    skills: list[str] = []
    agents: list[str] = []
    if not base_dir.is_dir():
        return skills, agents
    for skill_md in sorted(base_dir.glob("skills/*/SKILL.md")):
        fm = _parse_frontmatter(skill_md.read_text(encoding="utf-8"))
        skills.append(str(fm.get("name") or skill_md.parent.name))
    if (base_dir / "agents").is_dir():
        for agent_md in sorted((base_dir / "agents").glob("*.md")):
            if agent_md.name in EXEMPT_DOC_NAMES or agent_md.name.startswith("_"):
                continue
            fm = _parse_frontmatter(agent_md.read_text(encoding="utf-8"))
            agents.append(str(fm.get("name") or agent_md.stem))
    return skills, agents


def _clone_info(clones_dir: Path, slug: str) -> tuple[str, Optional[str]]:
    for stage in CLONE_STAGES:
        candidate = clones_dir / stage / slug
        if candidate.is_dir():
            head: Optional[str] = None
            if (candidate / ".git").exists():
                res = subprocess.run(
                    ["git", "-C", str(candidate), "rev-parse", "HEAD"],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    check=False,
                )
                if res.returncode == 0:
                    head = res.stdout.strip() or None
            return stage, head
    return "none", None


def _valid_slugs_in(folder: Path) -> set[str]:
    if not folder.is_dir():
        return set()
    return {
        child.name
        for child in folder.iterdir()
        if child.is_dir() and not child.name.startswith(("_", ".")) and "__" in child.name
    }


def _collect_slug(
    slug: str,
    repos_dir: Path,
    clones_dir: Path,
    scans_dir: Path,
    baselines_dir: Path,
    upstream_studies_dir: Path,
) -> tuple[dict[str, Any], list[Path]]:
    owner, repo = slug.split("__", 1)
    repo_dir = repos_dir / slug
    upstream_dir = upstream_studies_dir / slug

    stages: list[str] = []
    if repo_dir.is_dir():
        for doc_name in ("plan", "install", "teardown"):
            if (repo_dir / f"{doc_name}.md").is_file():
                stages.append(doc_name)
        playbook_files = sorted((repo_dir / "playbook").glob("*.md")) if (repo_dir / "playbook").is_dir() else []
        if playbook_files:
            stages.append("playbook")

    local_skills, local_agents = _collect_skills_and_agents(repo_dir)
    if local_skills:
        stages.append("skills")
    if local_agents:
        stages.append("agents")

    upstream_skills, upstream_agents = _collect_skills_and_agents(upstream_dir)
    skills = sorted(set(local_skills) | set(upstream_skills))
    agents = sorted(set(local_agents) | set(upstream_agents))

    source_commit: Optional[str] = None
    doc_status: Optional[str] = None
    fm_tags: list[str] = []
    for candidate in (
        repo_dir / "teardown.md",
        repo_dir / "plan.md",
        repo_dir / "install.md",
        upstream_dir / "note.md",
    ):
        if not candidate.is_file():
            continue
        fm = _parse_frontmatter(candidate.read_text(encoding="utf-8"))
        if not source_commit:
            sc = fm.get("source_commit") or fm.get("metadata.source_commit")
            if isinstance(sc, str) and sc:
                source_commit = sc
        if candidate.parent == repo_dir and not doc_status:
            st = fm.get("status")
            if isinstance(st, str) and st in ("current", "draft"):
                doc_status = st
        raw_tags = fm.get("tags")
        if isinstance(raw_tags, list):
            fm_tags.extend(str(t) for t in raw_tags if t)

    stack_triggers, scan_tags = _read_triggers(scans_dir, slug)
    all_tags = sorted(set(fm_tags) | set(scan_tags))

    non_agent_docs: list[Path] = []
    if repo_dir.is_dir():
        for md in sorted(repo_dir.rglob("*.md")):
            rel_parts = md.relative_to(repo_dir).parts
            if rel_parts[0] in AGENT_SUBDIRS:
                continue
            if md.name in EXEMPT_DOC_NAMES:
                continue
            non_agent_docs.append(md)

    run_data = _read_json(repo_dir / "run.json")
    ev_data = _read_json(repo_dir / "evidence.json")
    run_status = str(run_data.get("status") or ("legacy" if non_agent_docs else "none"))
    if not source_commit and isinstance(run_data.get("source_commit"), str):
        source_commit = run_data["source_commit"]

    clone_stage, clone_head = _clone_info(clones_dir, slug)
    is_scanned = (
        (scans_dir / slug / "triggers.json").is_file()
        or (scans_dir / slug / "token_map.json").is_file()
        or bool((ev_data.get("scans") or {}).get("files"))
    )
    is_planned = (repo_dir / "plan.md").is_file()
    is_audited = (
        (repo_dir / "install.md").is_file()
        or (baselines_dir.is_dir() and any(baselines_dir.glob(f"*--{slug}.json")))
        or bool((ev_data.get("install") or {}).get("baseline_sha256"))
    )
    has_teardown = (repo_dir / "teardown.md").is_file()
    if run_data:
        is_dissected = has_teardown and run_status == "completed"
        is_partial = (not is_dissected) and (run_status in ("partial", "in_progress") or has_teardown)
    else:
        is_dissected = has_teardown
        is_partial = False
    is_local_extracted = bool(local_skills or local_agents)
    is_pruned = (
        (baselines_dir.is_dir() and any(baselines_dir.glob(f"*--{slug}.pruned.json")))
        or bool((ev_data.get("prune") or {}).get("pruned_at"))
    )
    is_graduated = (upstream_dir / "note.md").is_file()

    checkpoints = {
        "staged": clone_stage != "none",
        "scanned": is_scanned,
        "planned": is_planned,
        "audited": is_audited,
        "partial": is_partial,
        "dissected": is_dissected,
        "extracted": bool(skills or agents),
        "pruned": is_pruned,
        "graduated": is_graduated,
    }
    local_checkpoints = dict(checkpoints)
    local_checkpoints["extracted"] = is_local_extracted

    lifecycle_state = "graduated"
    for milestone in LOCAL_MILESTONE_ORDER:
        if local_checkpoints[milestone]:
            lifecycle_state = milestone
            break

    selected_phases = list(run_data.get("selected_phases") or [])
    phases_map = run_data.get("phases") or {}
    completed_phases = [
        p for p in selected_phases if isinstance(phases_map.get(p), dict) and phases_map[p].get("status") == "done"
    ]

    entry = {
        "slug": slug,
        "owner": owner,
        "repo": repo,
        "clone_stage": clone_stage,
        "clone_head": clone_head,
        "source_commit": source_commit or clone_head,
        "doc_status": doc_status or "none",
        "run_status": run_status,
        "selected_phases": selected_phases,
        "completed_phases": completed_phases,
        "lifecycle_state": lifecycle_state,
        "checkpoints": checkpoints,
        "upstream_study": f"gdh-wrkspace/studies/{slug}/note.md" if is_graduated else None,
        "stages": stages,
        "docs": [f"{slug}/{md.relative_to(repo_dir).as_posix()}" for md in non_agent_docs],
        "stack_triggers": stack_triggers,
        "tags": all_tags,
        "skills": skills,
        "agents": agents,
        "local_skills": local_skills,
        "upstream_skills": upstream_skills,
        "local_agents": local_agents,
        "upstream_agents": upstream_agents,
    }
    return entry, non_agent_docs


def _render_index(repos_dir: Path, entries: list[tuple[dict[str, Any], list[Path]]], today: str) -> str:
    idx_path = repos_dir / "INDEX.md"
    created = "2026-12-10"
    if idx_path.is_file():
        existing_fm = _parse_frontmatter(idx_path.read_text(encoding="utf-8"))
        if isinstance(existing_fm.get("created"), str) and existing_fm["created"]:
            created = existing_fm["created"]

    lines = [
        "---",
        "title: Teardown repos index",
        "kind: reference",
        "status: current",
        f"created: {created}",
        f"updated: {today}",
        "---",
        "",
        "# Teardown repos index",
        "",
        "Auto-maintained index of sharded teardowns under `repos/<owner>__<repo>/`.",
        "",
    ]

    local_dossiers = [(e, docs) for e, docs in entries if docs]
    staged_only = [e for e, docs in entries if not docs and e["clone_stage"] != "none"]
    graduated_only = [e for e, docs in entries if not docs and e["clone_stage"] == "none" and e["checkpoints"]["graduated"]]

    lines.append("## Local teardown dossiers")
    lines.append("")
    if not local_dossiers:
        lines.append("*(none yet)*")
        lines.append("")
    else:
        for entry, docs in local_dossiers:
            slug = entry["slug"]
            meta_bits = [entry["lifecycle_state"], f"doc:{entry['doc_status']}"]
            if entry.get("run_status") not in (None, "none", "legacy"):
                meta_bits.append(f"run:{entry['run_status']}")
            if entry["clone_stage"] != "none":
                meta_bits.append(f"clone:{entry['clone_stage']}")
            if entry["source_commit"]:
                meta_bits.append(f"`{entry['source_commit'][:10]}`")
            lines.append(f"### {slug} ({', '.join(meta_bits)})")
            lines.append("")
            for md in docs:
                rel = f"{slug}/{md.relative_to(repos_dir / slug).as_posix()}"
                label = md.relative_to(repos_dir / slug).as_posix()
                lines.append(f"- [{label}]({rel})")
            lines.append("")

    if staged_only:
        lines.append("## Staged clones (pending dossier)")
        lines.append("")
        for entry in staged_only:
            head = f" (`{entry['clone_head'][:10]}`)" if entry.get("clone_head") else ""
            lines.append(f"- `{entry['slug']}` — stage: `{entry['clone_stage']}`, state: `{entry['lifecycle_state']}`{head}")
        lines.append("")

    if graduated_only:
        lines.append("## Upstream graduated studies (gdh-wrkspace/studies/)")
        lines.append("")
        for entry in graduated_only:
            skills_str = f", skills: {', '.join(entry['upstream_skills'])}" if entry["upstream_skills"] else ""
            agents_str = f", agents: {', '.join(entry['upstream_agents'])}" if entry["upstream_agents"] else ""
            lines.append(f"- `{entry['slug']}` — `{entry['upstream_study']}`{skills_str}{agents_str}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def cmd_build(args: argparse.Namespace) -> int:
    names = ("repos_dir", "clones_dir", "scans_dir", "baselines_dir", "upstream_studies_dir")
    values = [getattr(args, name, None) for name in names]
    defaults = _default_dirs() if any(value is None for value in values) else (None,) * len(names)
    repos_dir, clones_dir, scans_dir, baselines_dir, upstream_studies_dir = (
        (value or default).expanduser().resolve() for value, default in zip(values, defaults)
    )
    repos_dir.mkdir(parents=True, exist_ok=True)

    slugs = set(_valid_slugs_in(repos_dir)) | set(_valid_slugs_in(upstream_studies_dir))
    for stage in CLONE_STAGES:
        slugs |= _valid_slugs_in(clones_dir / stage)

    entries: list[tuple[dict[str, Any], list[Path]]] = []
    for slug in sorted(slugs):
        entries.append(_collect_slug(slug, repos_dir, clones_dir, scans_dir, baselines_dir, upstream_studies_dir))

    today = _dt.date.today().isoformat()
    catalog = {
        "generated_at": today,
        "count": len(entries),
        "repos": [entry for entry, _ in entries],
    }
    catalog_path = repos_dir / "catalog.json"
    _write_lf(catalog_path, json.dumps(catalog, indent=2) + "\n")
    _write_lf(repos_dir / "INDEX.md", _render_index(repos_dir, entries, today))
    print(json.dumps({"catalog": str(catalog_path), "count": len(entries)}, indent=2))
    return 0


def cmd_query(args: argparse.Namespace) -> int:
    default_repos, _, _, _, _ = _default_dirs()
    repos_dir = (args.repos_dir or default_repos).expanduser().resolve()
    catalog_path = repos_dir / "catalog.json"
    if not catalog_path.is_file():
        raise SystemExit(f"error: catalog not found: {catalog_path} (run `catalog.py build` first)")

    data = json.loads(catalog_path.read_text(encoding="utf-8"))
    results = list(data.get("repos") or [])

    if args.stack:
        needle = args.stack.lower()
        results = [
            r for r in results
            if any(needle in s.lower() for s in (r.get("stack_triggers") or []) + (r.get("tags") or []))
        ]
    if args.owner:
        needle = args.owner.lower()
        results = [r for r in results if needle in str(r.get("owner", "")).lower()]
    if args.skill:
        needle = args.skill.lower()
        results = [r for r in results if any(needle in s.lower() for s in (r.get("skills") or []))]
    if args.agent:
        needle = args.agent.lower()
        results = [r for r in results if any(needle in a.lower() for a in (r.get("agents") or []))]
    if args.state:
        needle = args.state.lower()
        results = [r for r in results if str(r.get("lifecycle_state", "")).lower() == needle]
    if args.stage:
        needle = args.stage.lower()
        results = [r for r in results if str(r.get("clone_stage", "")).lower() == needle]

    if args.json:
        print(json.dumps(results, indent=2))
        return 0
    if not results:
        print("No matching repos.")
        return 0
    for r in results:
        stages = ",".join(r.get("stages") or []) or "none"
        print(
            f"{r['slug']} [{r.get('lifecycle_state', '?')}] clone={r.get('clone_stage', 'none')} "
            f"stages={stages} skills={len(r.get('skills') or [])} agents={len(r.get('agents') or [])}"
        )
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build", help="scan repos/, clones/, _sandbox/, and upstream studies to write catalog.json and INDEX.md")
    b.add_argument("--repos-dir", type=Path, default=None)
    b.add_argument("--clones-dir", type=Path, default=None)
    b.add_argument("--scans-dir", type=Path, default=None)
    b.add_argument("--baselines-dir", type=Path, default=None)
    b.add_argument("--upstream-studies-dir", type=Path, default=None)

    q = sub.add_parser("query", help="filter repos/catalog.json without reading markdown files")
    q.add_argument("--repos-dir", type=Path, default=None)
    q.add_argument("--stack", help="filter by stack trigger or tag")
    q.add_argument("--owner", help="filter by repository owner")
    q.add_argument("--skill", help="filter by extracted skill substring")
    q.add_argument("--agent", help="filter by extracted agent substring")
    q.add_argument("--state", help="filter by lifecycle_state")
    q.add_argument("--stage", help="filter by clone_stage")
    q.add_argument("--json", action="store_true")

    args = ap.parse_args(argv)
    if args.cmd == "build":
        return cmd_build(args)
    return cmd_query(args)


if __name__ == "__main__":
    sys.exit(main())
