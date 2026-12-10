"""teardown-lab CLI (`lab mine`, `lab stats`, `lab pool`, `lab synthesize`, `lab eval`, `lab doctor`).

Standard library only (Python 3.9+) at import time; optional dependencies
(`tree_sitter`, `fastembed`, `mcp`) are probed or loaded lazily.
Never embeds personal absolute paths.
"""
from __future__ import annotations

import argparse
import importlib
import json
import re
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.cards import (
    DEFAULT_TEMPLATES_DIR,
    build_cards_for_candidates,
    load_archive_cards,
    load_gold_cards,
    select_top_pitches,
)
from core.evals import run_evals
from core.judge import judge_cards_via_ollama, persist_judged_card
from core.mine import mine_repository
from core.plugin_sync import PLUGIN_SYNC_PAIRS, check_plugin_parity, sync_plugin_bundle
from core.pool import rebuild_pool, search_pool, synthesize_cross_repo
from core.schema import CARD_ID_RE
from core.versions import mark_card_dismissed, mine_delta
from core.workspace import Workspace, resolve_clone, resolve_workspace
from core.yield_stats import collect_lab_stats, format_stats_table


def _cmd_mine(ws: Workspace, args: argparse.Namespace) -> int:
    if args.delta:
        res = mine_delta(
            ws,
            args.target,
            old_commit=args.since,
            dry_run=args.dry_run,
        )
        if args.pitch:
            new_cands = res.get("new_candidates") or []
            cards = build_cards_for_candidates(res["slug"], new_cands)
            res["top_pitches"] = select_top_pitches(cards, k=args.top)
        if args.json:
            print(json.dumps(res, indent=2))
            return 0
        print(
            f"Delta {res['slug']} ({res.get('old_commit', '')[:12]}..{res.get('new_commit', '')[:12]}): "
            f"status={res['status']}, changed_files={res['changed_files']}, "
            f"new_candidates={res.get('new_candidates_count', len(res.get('new_candidates') or []))}"
        )
        if args.pitch and res.get("top_pitches"):
            _print_pitches(res["top_pitches"])
        return 0

    write_yield: Optional[bool] = None
    if args.write_yield:
        write_yield = True
    elif args.sandbox_only:
        write_yield = False
    else:
        from core.workspace import LEGACY_SLUGS, resolve_clone

        slug, _, _ = resolve_clone(ws, args.target)
        if not (slug in LEGACY_SLUGS and not (ws.repos_dir / slug / "run.json").is_file()):
            write_yield = True

    res = mine_repository(
        ws,
        args.target,
        dry_run=args.dry_run,
        write_yield=write_yield,
        max_log_s_queries=args.max_blame_rules,
        pitch=True,
        top_k=args.top,
    )
    if args.json:
        print(json.dumps(res, indent=2))
        return 0

    rcs = res["rule_check_summary"]
    print(f"Mined {res['slug']} ({res['stage']}, commit={(res['source_commit'] or 'none')[:12]}, license={res['license']})")
    print(
        f"  candidates: {res['candidates_found']} grouped ({res['candidates_raw']} raw, "
        f"{res['candidates_per_1k_files']}/1k readable files across {res['readable_files']} files)"
    )
    print(
        f"  rules: {rcs['total_rules']} total ({rcs['enforced']} enforced, "
        f"{rcs['partial']} partial, {rcs['unenforced']} unenforced, {rcs['with_failure_story']} with failure story)"
    )
    print(f"  hub coverage: {res['hubs_covered']}/{res['hubs_total']}")
    fams = ", ".join(f"{k}={v}" for k, v in res["by_family"].items() if v > 0)
    print(f"  families: {fams or 'none'}")
    if args.pitch and res.get("top_pitches"):
        _print_pitches(res["top_pitches"])
    if res["dry_run"]:
        print("  dry-run: no files written")
    else:
        for fp in res["files_written"]:
            print(f"  wrote: {fp}")
    return 0


def _print_pitches(pitches: List[dict]) -> None:
    print("  top pitches:")
    for idx, card in enumerate(pitches, 1):
        front = card.get("front") or {}
        score = (card.get("score") or {}).get("net_score", 0.0)
        print(f"    {idx}. [{card.get('unit_type')}] {front.get('title')} (id={card.get('card_id')}, score={score})")


def _cmd_stats(ws: Workspace, args: argparse.Namespace) -> int:
    stats = collect_lab_stats(ws, slug_filter=args.slug)
    if args.json:
        print(json.dumps(stats, indent=2))
    else:
        print(format_stats_table(stats))
    return 0


def _cmd_pool(ws: Workspace, args: argparse.Namespace) -> int:
    if args.pool_cmd == "rebuild":
        res = rebuild_pool(ws, use_embeddings=not args.no_embed)
        if args.json:
            print(json.dumps(res, indent=2))
        else:
            print(
                f"Rebuilt pool ({res['mode']}): gold={res['gold_count']}, "
                f"archive={res['archive_count']}, embedded={res['embedded_count']}"
            )
        return 0

    if args.pool_cmd == "search":
        res = search_pool(
            ws,
            args.query,
            scope=args.scope,
            slug=args.repo,
            top_k=args.top,
            use_embeddings=not args.no_embed,
        )
        if args.json:
            print(json.dumps(res, indent=2))
        else:
            print(f"Search ({res['mode']}, scope={res['scope']}): {res['total_hits']} hit(s)")
            for idx, item in enumerate(res["results"], 1):
                title = ((item.get("card") or {}).get("front") or {}).get("title") or item["card_id"]
                print(
                    f"  {idx}. [{item['scope']}:{item['unit_type']}] {title} "
                    f"(slug={item['slug']}, rrf={item['rrf_score']})"
                )
        return 0

    raise SystemExit(f"error: unknown pool subcommand: {args.pool_cmd}")


def _cmd_synthesize(ws: Workspace, args: argparse.Namespace) -> int:
    res = synthesize_cross_repo(
        ws,
        min_repos=args.min_repos,
        min_sim=args.min_sim,
        write=args.write,
    )
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"Synthesis clusters: {res['cluster_count']} (min_repos={res['min_repos']}, min_sim={res['min_sim']})")
        for p in res["proposals"]:
            print(f"  - {p['proposal_id']}: {p['title']} ({p['repo_count']} repos, sim={p['max_similarity']})")
        if res["written_path"]:
            print(f"  wrote: {res['written_path']}")
    return 0


def _cmd_eval(ws: Workspace, args: argparse.Namespace) -> int:
    eval_kwargs: Dict[str, Any] = {"strict": args.strict, "use_embeddings": not args.no_embed}
    if getattr(args, "ollama_routing", False):
        eval_kwargs["ollama_routing"] = True
    res = run_evals(ws, **eval_kwargs)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(
            f"Eval ({res['search_mode']}): {res['passed']}/{res['total']} "
            f"({res['accuracy'] * 100:.1f}%, strict={res['strict']}, ok={res['ok']})"
        )
        for name, suite in res["suites"].items():
            print(f"  {name}: {suite['passed']}/{suite['total']} ({suite['accuracy'] * 100:.1f}%)")
    return 0 if bool(res.get("ok")) else 1


def _venv_python_path(ws: Workspace) -> Optional[Path]:
    import os

    venv_dir = ws.td_root / ".venv"
    if not venv_dir.is_dir():
        return None
    if os.name == "nt":
        cand = venv_dir / "Scripts" / "python.exe"
    else:
        cand = venv_dir / "bin" / "python"
    return cand if cand.is_file() else None


def _probe_optional_module(module_name: str, *, venv_py: Optional[Path]) -> dict:
    try:
        mod = importlib.import_module(module_name)
        ver = getattr(mod, "__version__", "installed")
        return {"name": module_name, "ok": True, "detail": str(ver)}
    except Exception:
        if venv_py is not None and Path(sys.executable).resolve() != venv_py.resolve():
            res = subprocess.run(
                [
                    str(venv_py),
                    "-c",
                    f"import {module_name}; print(getattr({module_name}, '__version__', 'installed'))",
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            if res.returncode == 0:
                ver = res.stdout.strip() or "installed"
                return {"name": module_name, "ok": True, "detail": f"{ver} (in .venv)"}
        return {"name": module_name, "ok": False, "detail": "missing"}


def _probe_mcp_server(ws: Workspace, *, venv_py: Optional[Path]) -> dict:
    try:
        from core.mcp_server import create_server, list_tool_contracts

        server = create_server(ws)
        contracts = list_tool_contracts()
        return {
            "name": "mcp_server",
            "ok": server is not None and len(contracts) >= 9,
            "detail": f"{len(contracts)} tools registered",
        }
    except Exception as exc:
        if venv_py is not None and Path(sys.executable).resolve() != venv_py.resolve():
            code = (
                "import sys; sys.path.insert(0, %r); "
                "from core.mcp_server import create_server, list_tool_contracts; "
                "s = create_server(); c = list_tool_contracts(); "
                "print(len(c))"
            ) % str(ws.td_root)
            res = subprocess.run(
                [str(venv_py), "-c", code],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            if res.returncode == 0:
                cnt = res.stdout.strip() or "?"
                return {"name": "mcp_server", "ok": True, "detail": f"{cnt} tools registered (in .venv)"}
        return {"name": "mcp_server", "ok": False, "detail": f"import/register failed: {exc}"}


def _find_uv() -> Optional[str]:
    found = shutil.which("uv")
    if found:
        return found
    for cand in (Path.home() / ".local" / "bin" / "uv", Path("/opt/homebrew/bin/uv")):
        if cand.is_file():
            return str(cand)
    return None


def _cmd_doctor(ws: Workspace, args: argparse.Namespace) -> int:
    checks: List[dict] = []
    in_venv = sys.prefix != getattr(sys, "base_prefix", sys.prefix)
    venv_py = _venv_python_path(ws)

    # 1. Python
    py_ver = ".".join(str(x) for x in sys.version_info[:3])
    checks.append({"name": "python", "ok": sys.version_info >= (3, 9), "detail": py_ver})

    # 2. .venv Python (when in checkout)
    in_checkout = (ws.td_root / "pyproject.toml").is_file()
    if in_checkout:
        checks.append({
            "name": "venv_python",
            "ok": venv_py is not None,
            "detail": str(venv_py) if venv_py is not None else "missing (.venv not found)",
        })

    # 3. SQLite + FTS5
    fts5_ok = False
    sqlite_ver = sqlite3.sqlite_version
    try:
        con = sqlite3.connect(":memory:")
        con.execute("CREATE VIRTUAL TABLE _t USING fts5(x)")
        con.close()
        fts5_ok = True
    except sqlite3.Error:
        fts5_ok = False
    checks.append({"name": "sqlite_fts5", "ok": fts5_ok, "detail": f"sqlite {sqlite_ver}"})

    # 4. git
    git_path = shutil.which("git")
    checks.append({"name": "git", "ok": bool(git_path), "detail": git_path or "missing"})

    # 5. gh (optional)
    gh_path = shutil.which("gh")
    checks.append({"name": "gh_optional", "ok": True, "detail": gh_path or "not installed (optional)"})

    # 6. Workspace paths
    ws_ok = ws.td_root.is_dir() and ws.repos_dir.is_dir() and ws.clones_dir.is_dir()
    checks.append({
        "name": "workspace",
        "ok": ws_ok,
        "detail": f"td_root={ws.td_root.name}, repos={ws.repos_dir.is_dir()}, clones={ws.clones_dir.is_dir()}",
    })

    # 7. Templates
    tpl_ok = DEFAULT_TEMPLATES_DIR.is_dir() and (DEFAULT_TEMPLATES_DIR / "invariant.md").is_file()
    tpl_count = len(list(DEFAULT_TEMPLATES_DIR.glob("*.md"))) if DEFAULT_TEMPLATES_DIR.is_dir() else 0
    checks.append({
        "name": "templates",
        "ok": tpl_ok,
        "detail": f"{DEFAULT_TEMPLATES_DIR.name} ({tpl_count} templates)" if tpl_ok else "missing",
    })

    # 8. sync status (optional when gdh-wrkspace/tools/sync.py is sibling)
    sync_script = ws.td_root.parents[2] / "gdh-wrkspace" / "tools" / "sync.py" if len(ws.td_root.parents) >= 3 else None
    if sync_script and sync_script.is_file():
        res = subprocess.run(
            [sys.executable, str(sync_script), "status", "teardown-lab"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        summary_line = next(
            (ln.strip() for ln in reversed(res.stdout.splitlines()) if re.match(r"^\d+\s+same,\s+\d+\s+differ\b", ln.strip())),
            "checked",
        )
        drift_ok = (
            res.returncode == 0
            and "0 differ" in summary_line
            and "0 only in suite" in summary_line
            and "0 only in target" in summary_line
        )
        checks.append({"name": "sync_status", "ok": drift_ok, "detail": summary_line})

    # 9-11. Required runtime packages
    for pkg in ("tree_sitter", "fastembed", "mcp"):
        checks.append(_probe_optional_module(pkg, venv_py=venv_py))

    # 12. mcp_server import + tool registration
    checks.append(_probe_mcp_server(ws, venv_py=venv_py))

    # 13. uv
    uv_path = _find_uv()
    checks.append({
        "name": "uv",
        "ok": bool(uv_path) if in_venv else True,
        "detail": uv_path or "not installed (optional)",
    })

    # 14. plugin_parity (when plugin/ directory exists)
    if (ws.td_root / "plugin").is_dir():
        parity = check_plugin_parity(ws.td_root)
        drifted = parity.get("drifted") or []
        checks.append({
            "name": "plugin_parity",
            "ok": bool(parity.get("ok")),
            "detail": f"{len(PLUGIN_SYNC_PAIRS)} pairs in sync" if parity.get("ok") else f"drifted: {', '.join(drifted)}",
        })

    all_ok = all(c["ok"] for c in checks)
    payload = {"ok": all_ok, "checks": checks}
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        for c in checks:
            mark = "ok  " if c["ok"] else "FAIL"
            print(f"[{mark}] {c['name']}: {c['detail']}")
    return 0 if all_ok else 1


def _resolve_slug_for_cli(ws: Workspace, target: str) -> str:
    if (ws.repos_dir / target).is_dir():
        return target
    slug, _, _ = resolve_clone(ws, target)
    return slug


def _cmd_judge(ws: Workspace, args: argparse.Namespace) -> int:
    slug = _resolve_slug_for_cli(ws, args.target)
    repo_dir = ws.repos_dir / slug
    archive = load_archive_cards(repo_dir)
    if args.card_id:
        selected = [c for c in archive if c.get("card_id") == args.card_id]
        if not selected:
            raise SystemExit(f"error: card_id {args.card_id} not found in archive for {slug}")
    else:
        unjudged = [c for c in archive if not c.get("judged")]
        pool_cards = unjudged or archive
        selected = select_top_pitches(pool_cards, k=max(1, int(args.top)))

    if not selected:
        payload = {"status": "ok", "slug": slug, "judged_count": 0, "cards": []}
        print(json.dumps(payload, indent=2) if args.json else f"No archive cards found for {slug}")
        return 0

    judged = judge_cards_via_ollama(
        selected,
        host=args.ollama_host,
        model=args.ollama_model,
    )
    persisted: List[dict] = []
    for jc in judged:
        persisted.append(
            persist_judged_card(
                ws,
                slug,
                str(jc["card_id"]),
                jc,
                judge_model=str(jc.get("judge_model") or "ollama"),
            )
        )
    rebuild_pool(ws)
    if args.json:
        print(json.dumps({"status": "ok", "slug": slug, "judged_count": len(persisted), "cards": persisted}, indent=2))
    else:
        print(f"Judged {len(persisted)} card(s) for {slug}:")
        for c in persisted:
            print(f"  - {c['card_id']}: {(c.get('front') or {}).get('title')}")
    return 0


def _cmd_dismiss(ws: Workspace, args: argparse.Namespace) -> int:
    if not CARD_ID_RE.match(args.card_id):
        raise SystemExit(f"error: invalid card_id: {args.card_id}")
    versions = mark_card_dismissed(ws.repos_dir / args.slug, args.slug, args.card_id)
    if args.json:
        print(json.dumps({"status": "ok", "slug": args.slug, "card_id": args.card_id, "dismissed_card_ids": versions.get("dismissed_card_ids", [])}, indent=2))
    else:
        print(f"Dismissed {args.card_id} for {args.slug}")
    return 0


def _cmd_card(ws: Workspace, args: argparse.Namespace) -> int:
    if not CARD_ID_RE.match(args.card_id):
        raise SystemExit(f"error: invalid card_id: {args.card_id}")

    def _find_in(rdir: Path) -> Optional[dict]:
        for c in load_gold_cards(rdir):
            if c.get("card_id") == args.card_id:
                return c
        for c in load_archive_cards(rdir):
            if c.get("card_id") == args.card_id:
                return c
        return None

    found: Optional[dict] = None
    if args.repo:
        found = _find_in(ws.repos_dir / args.repo)
    elif ws.repos_dir.is_dir():
        for rdir in sorted(ws.repos_dir.iterdir()):
            if not rdir.is_dir() or rdir.name.startswith(("_", ".")):
                continue
            found = _find_in(rdir)
            if found is not None:
                break

    if found is None:
        raise SystemExit(f"error: card not found: {args.card_id}")

    if args.json:
        print(json.dumps(found, indent=2))
    else:
        front = found.get("front") or {}
        back = found.get("back") or {}
        print(f"{found.get('card_id')} [{found.get('unit_type')}] ({found.get('slug')})")
        print(f"  title: {front.get('title')}")
        print(f"  solves: {front.get('what_it_solves')}")
        print(f"  breaks: {front.get('what_breaks_without_it')}")
        print(f"  judged: {bool(found.get('judged'))}, citations: {len(back.get('citations') or [])}")
    return 0


def _cmd_sync_plugin(ws: Workspace, args: argparse.Namespace) -> int:
    if args.check:
        res = check_plugin_parity(ws.td_root)
    else:
        res = sync_plugin_bundle(ws.td_root)
    if args.json:
        print(json.dumps(res, indent=2))
    elif args.check:
        if res["ok"]:
            print(f"plugin parity ok ({len(PLUGIN_SYNC_PAIRS)} pairs in sync)")
        else:
            print(f"plugin parity drifted: {', '.join(res.get('drifted') or [])}")
    else:
        print(
            f"sync-plugin: copied={len(res['copied'])}, "
            f"unchanged={len(res['unchanged'])}, missing={len(res['missing'])}"
        )
    return 0 if res.get("ok") else 1


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="teardown-lab CLI")
    ap.add_argument("--home", type=Path, default=None, help="override workspace root (or set TEARDOWN_LAB_HOME)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    # lab mine
    m = sub.add_parser("mine", help="run deterministic candidate extractors and rule miners on a clone")
    m.add_argument("target", help="clone path, <stage>/<slug>, or <slug>")
    m.add_argument("--delta", action="store_true", help="mine only new/changed files since --since or latest_commit")
    m.add_argument("--since", default=None, help="base commit SHA for --delta")
    m.add_argument("--pitch", action="store_true", help="include top pitch cards in text output")
    m.add_argument("--top", type=int, default=5, help="max pitch cards to select")
    m.add_argument("--dry-run", action="store_true", help="compute candidates without writing any files")
    m.add_argument("--json", action="store_true", help="print compact JSON summary")
    m.add_argument("--max-blame-rules", type=int, default=25, help="max git log -S provenance queries per run")
    m_mode = m.add_mutually_exclusive_group()
    m_mode.add_argument("--write-yield", action="store_true", help="write repos/<slug>/ artifacts even for legacy slugs")
    m_mode.add_argument("--sandbox-only", action="store_true", help="write only to _sandbox/mine/<slug>/")

    # lab stats
    s = sub.add_parser("stats", help="show extraction funnel metrics across mined repositories")
    s.add_argument("slug", nargs="?", default=None, help="optional slug substring filter")
    s.add_argument("--json", action="store_true")

    # lab pool
    p = sub.add_parser("pool", help="rebuild or search the hybrid FTS5 + fastembed pool")
    psub = p.add_subparsers(dest="pool_cmd", required=True)

    pr = psub.add_parser("rebuild", help="rebuild _sandbox/pool.sqlite")
    pr.add_argument("--no-embed", action="store_true", help="skip fastembed vectors (FTS5 only)")
    pr.add_argument("--json", action="store_true")

    ps = psub.add_parser("search", help="search Gold Shelf or Back-Archive")
    ps.add_argument("query", help="plain-English or keyword query")
    ps.add_argument("--scope", choices=("gold", "archive", "all"), default="gold")
    ps.add_argument("--repo", default=None, help="optional repo slug filter")
    ps.add_argument("--top", type=int, default=5)
    ps.add_argument("--no-embed", action="store_true")
    ps.add_argument("--json", action="store_true")

    # lab synthesize
    syn = sub.add_parser("synthesize", help="cluster near-duplicate patterns across repos")
    syn.add_argument("--min-repos", type=int, default=2)
    syn.add_argument("--min-sim", type=float, default=0.72)
    syn.add_argument("--write", action="store_true", help="write repos/_synthesis/proposals.json")
    syn.add_argument("--json", action="store_true")

    # lab eval
    ev = sub.add_parser("eval", help="run plain-English search and MCP tool routing evals")
    ev.add_argument("--strict", action="store_true", help="fail unless accuracy >= 0.90")
    ev.add_argument("--no-embed", action="store_true")
    ev.add_argument("--ollama-routing", action="store_true", help="score live local Ollama MCP tool selection")
    ev.add_argument("--json", action="store_true")

    # lab sync-plugin
    sp = sub.add_parser("sync-plugin", help="check or sync canonical hooks and skills into plugin/")
    sp.add_argument("--check", action="store_true", help="check parity without modifying plugin/")
    sp.add_argument("--json", action="store_true")

    # lab doctor
    d = sub.add_parser("doctor", help="check runtime, SQLite FTS5, git, workspace, optional packages, and sync health")
    d.add_argument("--json", action="store_true")

    # lab judge
    j = sub.add_parser("judge", help="judge archive cards via local Ollama and persist to archive/Gold Shelf")
    j.add_argument("target", help="repo slug, <stage>/<slug>, or clone path")
    j.add_argument("--card-id", default=None, help="specific card_id to judge")
    j.add_argument("--top", type=int, default=5, help="number of top cards to judge when --card-id is omitted")
    j.add_argument("--ollama-host", default="http://127.0.0.1:11434", help="Ollama base URL")
    j.add_argument("--ollama-model", default=None, help="Ollama model name (defaults to first available)")
    j.add_argument("--json", action="store_true")

    # lab dismiss
    dm = sub.add_parser("dismiss", help="dismiss a pitched card for a repository")
    dm.add_argument("slug", help="repository slug")
    dm.add_argument("card_id", help="card-<sig12> identifier")
    dm.add_argument("--json", action="store_true")

    # lab card
    cd = sub.add_parser("card", help="inspect a full Two-Sided Card by card_id")
    cd.add_argument("card_id", help="card-<sig12> identifier")
    cd.add_argument("--repo", default=None, help="optional repository slug")
    cd.add_argument("--json", action="store_true")

    return ap


def main(argv: Optional[List[str]] = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    ws = resolve_workspace(args.home)

    if args.cmd == "mine":
        return _cmd_mine(ws, args)
    if args.cmd == "stats":
        return _cmd_stats(ws, args)
    if args.cmd == "pool":
        return _cmd_pool(ws, args)
    if args.cmd == "synthesize":
        return _cmd_synthesize(ws, args)
    if args.cmd == "eval":
        return _cmd_eval(ws, args)
    if args.cmd == "judge":
        return _cmd_judge(ws, args)
    if args.cmd == "dismiss":
        return _cmd_dismiss(ws, args)
    if args.cmd == "card":
        return _cmd_card(ws, args)
    if args.cmd == "sync-plugin":
        return _cmd_sync_plugin(ws, args)
    return _cmd_doctor(ws, args)


if __name__ == "__main__":
    sys.exit(main())
