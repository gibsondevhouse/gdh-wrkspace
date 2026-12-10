"""Deterministic evaluation runner for plain-English search, held-out mining, and MCP tool contracts.

Python 3.9+ stdlib compatible. Never embeds personal absolute paths.
"""
from __future__ import annotations

import asyncio
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List, Optional

from core.ledger import count_independent_citations
from core.pool import rebuild_pool, search_pool
from core.schema import UNIT_TYPES, validate_card_fields
from core.workspace import Workspace, write_json

STRICT_MIN_ACCURACY = 0.90
DEFAULT_MIN_ACCURACY = 0.80

_CARD_ID_RE = re.compile(r"\bcard-(?:(?:synth-)?[0-9a-f]{12}|[a-z0-9_.-]+-\d{4})\b", re.IGNORECASE)
_SLUG_RE = re.compile(r"\b[a-z0-9_.-]+__[a-z0-9_.-]+\b", re.IGNORECASE)
_URL_OR_SLASH_RE = re.compile(r"https?://\S+|\b[a-z0-9_.-]+/[a-z0-9_.-]+\b", re.IGNORECASE)

_EXPECTED_READONLY_HINTS: Dict[str, bool] = {
    "search_library": True, "search_repo_archive": True, "get_card": True,
    "list_xrayed_repos": True, "dismiss_card": False, "judge_card": False,
    "xray_repo": False, "xray_repo_updates": False, "keep_card": False,
}


def _fixture_cards(ws: Optional[Workspace] = None) -> List[dict]:
    """Load deterministic multi-domain Gold Shelf fixture corpus from `gold_cards.json`."""
    search_dirs: List[Path] = []
    if ws is not None:
        search_dirs.append(ws.td_root / "evals" / "fixtures")
    search_dirs.append(Path(__file__).resolve().parent / "_bundled_evals" / "fixtures")
    search_dirs.append(Path(__file__).resolve().parents[1] / "evals" / "fixtures")

    for d in search_dirs:
        cand = d / "gold_cards.json"
        if cand.is_file():
            data = json.loads(cand.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else list(data.get("cards") or [])
    raise FileNotFoundError("evals/fixtures/gold_cards.json not found in workspace or bundled paths")


def route_user_prompt(prompt: str) -> dict:
    """Deterministically route a plain-English user prompt to canonical teardown-harvester MCP tools."""
    text = (prompt or "").strip()
    low = text.lower()
    card_m = _CARD_ID_RE.search(text)
    slug_m = _SLUG_RE.search(text)
    url_m = _URL_OR_SLASH_RE.search(text)

    args: Dict[str, object] = {}
    if slug_m:
        args["repo_slug"] = slug_m.group(0).lower()
    if card_m:
        args["card_id"] = card_m.group(0)

    if any(k in low for k in ("dismiss ", "hide ", "ignore ")) and ("card" in low or card_m):
        return {"tool": "dismiss_card", "args": args}
    if any(k in low for k in ("judge ", "evaluate ", "score and rewrite")) and ("card" in low or card_m):
        return {"tool": "judge_card", "args": args}
    if any(k in low for k in ("show me the full card", "inspect card", "get_card", "code excerpt for")) and ("card" in low or card_m):
        return {"tool": "get_card", "args": args}
    if card_m or (
        any(k in low for k in ("keep ", "promote ", "save card", "approve and keep", "export its skill"))
        and any(k in low for k in ("card", "gold", "skill", "library"))
    ):
        return {"tool": "keep_card", "args": args}
    if any(k in low for k in ("delta", "updates", "since ", "what new patterns", "after the last", "re-xray", "pull latest")):
        return {"tool": "xray_repo_updates", "args": args}
    if (
        any(k in low for k in ("list ", "which repos", "what repos", "show me the inventory", "repositories have we"))
        and not any(k in low for k in ("search ", "find ", "archive cards"))
    ):
        return {"tool": "list_xrayed_repos", "args": args}
    if any(k in low for k in ("back-archive", "archive", "unpromoted")):
        return {"tool": "search_repo_archive", "args": args}
    if (
        url_m or any(k in low for k in ("x-ray", "xray", "clone and scan", "teardown xray"))
    ) and not any(k in low for k in ("library", "gold shelf", "archive")):
        if url_m:
            args["repo_url_or_slug"] = url_m.group(0)
        return {"tool": "xray_repo", "args": args}
    return {"tool": "search_library", "args": {"query": text}}


def _build_eval_workspace(tmp_dir: Path, ws: Optional[Workspace] = None) -> Workspace:
    td_root = tmp_dir / "projects" / "teardown-lab"
    repos_dir = td_root / "repos"
    clones_dir = tmp_dir / "clones"
    sandbox_dir = clones_dir / "_sandbox"
    scans_dir = sandbox_dir / "scans"
    mine_dir = sandbox_dir / "mine"
    baselines_dir = sandbox_dir / "baselines"
    for d in (repos_dir, clones_dir, sandbox_dir, scans_dir, mine_dir, baselines_dir):
        d.mkdir(parents=True, exist_ok=True)

    for card in _fixture_cards(ws):
        write_json(repos_dir / card["slug"] / "cards" / f"{card['card_id']}.json", card)

    return Workspace(
        td_root=td_root, repos_dir=repos_dir, clones_dir=clones_dir,
        sandbox_dir=sandbox_dir, scans_dir=scans_dir, mine_dir=mine_dir,
        baselines_dir=baselines_dir, upstream_studies_dir=None,
    )


def _evals_dir(ws: Workspace) -> Path:
    cand = ws.td_root / "evals"
    if cand.is_dir():
        return cand
    bundled = Path(__file__).resolve().parent / "_bundled_evals"
    if bundled.is_dir():
        return bundled
    return Path(__file__).resolve().parents[1] / "evals"


def _run_held_out_mine_eval(eval_ws: Workspace) -> dict:
    """Mine a held-out multi-file synthetic git repo and verify schema & citation invariants."""
    repo_dir = eval_ws.clones_dir / "staging" / "eval__heldout"
    (repo_dir / "src").mkdir(parents=True, exist_ok=True)
    (repo_dir / "tests").mkdir(parents=True, exist_ok=True)
    (repo_dir / "LICENSE").write_text("MIT License\nPermission is hereby granted, free of charge...", encoding="utf-8")
    (repo_dir / "src" / "webhook.py").write_text(
        "import hmac\n\ndef require_auth(sig: str, expected: str) -> bool:\n"
        "    if not hmac.compare_digest(sig, expected):\n        raise PermissionError('invalid signature')\n    return True\n",
        encoding="utf-8",
    )
    (repo_dir / "src" / "admin.py").write_text(
        "import hmac\n\ndef require_auth(tok: str, expected: str) -> bool:\n"
        "    if not hmac.compare_digest(tok, expected):\n        raise PermissionError('unauthorized')\n    return True\n",
        encoding="utf-8",
    )
    (repo_dir / "tests" / "test_webhook.py").write_text(
        "from src.webhook import require_auth\n\ndef test_ok():\n    assert require_auth('a', 'a')\n",
        encoding="utf-8",
    )
    for cmd in (
        ["git", "-C", str(repo_dir), "init"],
        ["git", "-C", str(repo_dir), "config", "user.email", "eval@example.com"],
        ["git", "-C", str(repo_dir), "config", "user.name", "Eval"],
        ["git", "-C", str(repo_dir), "add", "."],
        ["git", "-C", str(repo_dir), "commit", "-m", "init held-out eval repo"],
    ):
        subprocess.run(cmd, capture_output=True, text=True, check=True)

    from core.mine import mine_repository

    mine_res = mine_repository(eval_ws, "staging/eval__heldout", dry_run=False, write_yield=False, pitch=True, top_k=5)
    pitches = mine_res.get("top_pitches") or []
    schema_errors: List[str] = []
    max_indep_cits = 0
    for card in pitches:
        try:
            validate_card_fields(card)
        except ValueError as exc:
            schema_errors.append(str(exc))
        max_indep_cits = max(max_indep_cits, count_independent_citations((card.get("back") or {}).get("citations") or []))

    passed = mine_res.get("candidates_found", 0) >= 1 and len(pitches) >= 1 and not schema_errors
    return {
        "passed": passed,
        "candidates_found": mine_res.get("candidates_found", 0),
        "pitches_count": len(pitches),
        "max_independent_citations": max_indep_cits,
        "schema_errors": schema_errors,
    }


def _check_live_mcp_contracts(eval_ws: Workspace, expected_tools: set) -> dict:
    """Verify tool names and annotations against the live mcp_server."""
    from core import mcp_server

    live_tools: Dict[str, Optional[bool]] = {}
    if hasattr(mcp_server, "list_tool_contracts"):
        for entry in mcp_server.list_tool_contracts():
            live_tools[str(entry.get("name") or "")] = (entry.get("annotations") or {}).get("readOnlyHint")
    else:
        server = mcp_server.create_server(eval_ws)
        for t in asyncio.run(server.list_tools()):
            ann = getattr(t, "annotations", None)
            live_tools[t.name] = getattr(ann, "readOnlyHint", None) if ann is not None else None

    missing_tools = sorted(expected_tools - set(live_tools.keys()))
    annotation_mismatches: List[dict] = []
    for tool_name, expected_ro in _EXPECTED_READONLY_HINTS.items():
        if tool_name in live_tools and live_tools[tool_name] != expected_ro:
            annotation_mismatches.append({
                "tool": tool_name,
                "expected_readOnlyHint": expected_ro,
                "actual_readOnlyHint": live_tools[tool_name],
            })
    return {
        "passed": not missing_tools and not annotation_mismatches,
        "registered_tools": sorted(live_tools.keys()),
        "missing_tools": missing_tools,
        "annotation_mismatches": annotation_mismatches,
    }


def _score_ollama_routing(
    rt_cases: List[dict],
    *,
    host: str,
    model: Optional[str],
    timeout_sec: float = 30.0,
) -> dict:
    """Optionally score live local Ollama tool selection against `list_tool_contracts()`."""
    from core.judge import _default_ollama_transport
    from core.mcp_server import list_tool_contracts

    base_url = host.rstrip("/")
    contracts = list_tool_contracts()
    catalog_json = json.dumps(
        [{"name": c["name"], "description": c["description"], "readOnlyHint": (c.get("annotations") or {}).get("readOnlyHint")} for c in contracts],
        indent=2,
    )
    try:
        chosen_model = (model or "").strip()
        if not chosen_model:
            tags = _default_ollama_transport(f"{base_url}/api/tags", None, timeout_sec)
            models = tags.get("models") or []
            if not models or not isinstance(models[0], dict) or not models[0].get("name"):
                raise RuntimeError(f"No models returned by Ollama at {base_url}/api/tags")
            chosen_model = str(models[0]["name"])

        passed = 0
        failures: List[dict] = []
        for case in rt_cases:
            prompt_text = str(case.get("prompt") or "")
            expected_tool = str(case.get("expected_tool") or "")
            llm_prompt = (
                "Select the single best MCP tool from this catalog for the user request.\n"
                f"Catalog:\n{catalog_json}\n\nUser request: {prompt_text}\n"
                'Respond ONLY with JSON: {"tool": "<tool_name>"}'
            )
            resp = _default_ollama_transport(
                f"{base_url}/api/generate",
                {"model": chosen_model, "prompt": llm_prompt, "format": "json", "stream": False},
                timeout_sec,
            )
            raw = resp.get("response")
            payload = raw if isinstance(raw, dict) else json.loads(str(raw or "{}"))
            got_tool = str(payload.get("tool") or "").strip()
            if got_tool == expected_tool:
                passed += 1
            else:
                failures.append({"id": case.get("id"), "expected_tool": expected_tool, "got_tool": got_tool})

        total = len(rt_cases)
        return {
            "enabled": True, "model": chosen_model, "passed": passed, "total": total,
            "accuracy": round(passed / total, 4) if total else 0.0, "failures": failures,
        }
    except Exception as exc:
        return {"enabled": True, "model": model, "error": str(exc), "passed": 0, "total": len(rt_cases), "accuracy": 0.0, "failures": []}


def run_evals(
    ws: Workspace,
    *,
    strict: bool = False,
    use_embeddings: bool = True,
    ollama_routing: bool = False,
    ollama_host: str = "http://127.0.0.1:11434",
    ollama_model: Optional[str] = None,
) -> dict:
    """Run plain-English search, citation-independence, held-out mining, and MCP tool-routing evals."""
    edir = _evals_dir(ws)
    pe_cases = (json.loads((edir / "plain_english_queries.json").read_text(encoding="utf-8"))).get("cases") or []
    rt_cases = (json.loads((edir / "tool_routing.json").read_text(encoding="utf-8"))).get("cases") or []

    fixture_errors: List[str] = []
    for card in _fixture_cards(ws):
        try:
            validate_card_fields(card)
        except ValueError as exc:
            fixture_errors.append(f"{card.get('card_id')}: {exc}")
        if card.get("unit_type") not in UNIT_TYPES:
            fixture_errors.append(f"{card.get('card_id')}: invalid unit_type {card.get('unit_type')!r}")
        indep = count_independent_citations((card.get("back") or {}).get("citations") or [])
        if indep < 2:
            fixture_errors.append(f"{card.get('card_id')}: only {indep} independent citations (<2)")

    tmp_dir = Path(tempfile.mkdtemp(prefix="td-eval-"))
    pe_results: List[dict] = []
    pe_passed = pos_total = pos_top1 = neg_total = neg_passed = 0
    search_mode = "fts5_only"
    held_out_res: dict = {"passed": False}
    contract_res: dict = {"passed": False}

    try:
        eval_ws = _build_eval_workspace(tmp_dir, ws)
        search_mode = str(rebuild_pool(eval_ws, use_embeddings=use_embeddings).get("mode") or "fts5_only")

        for case in pe_cases:
            query = str(case.get("query") or "")
            expect_empty = bool(case.get("expect_empty", False))
            expected = set(case.get("expected_card_ids") or [])
            res = search_pool(eval_ws, query, scope="gold", top_k=3, use_embeddings=use_embeddings)
            got_ids = [r["card_id"] for r in res.get("results") or []]
            if expect_empty:
                neg_total += 1
                hit = got_ids == [] and int(res.get("total_hits", 0)) == 0
                if hit:
                    neg_passed += 1
            else:
                pos_total += 1
                hit = bool(expected & set(got_ids))
                if got_ids and got_ids[0] in expected:
                    pos_top1 += 1
            if hit:
                pe_passed += 1
            pe_results.append({
                "id": case.get("id"), "query": query, "expect_empty": expect_empty,
                "expected": sorted(expected), "got_top3": got_ids,
                "total_hits": res.get("total_hits", 0), "passed": hit,
            })

        held_out_res = _run_held_out_mine_eval(eval_ws)
        expected_tools = {str(c.get("expected_tool") or "") for c in rt_cases if c.get("expected_tool")}
        contract_res = _check_live_mcp_contracts(eval_ws, expected_tools)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    rt_results: List[dict] = []
    rt_passed = 0
    for case in rt_cases:
        prompt = str(case.get("prompt") or "")
        expected_tool = str(case.get("expected_tool") or "")
        routed = route_user_prompt(prompt)
        hit = routed["tool"] == expected_tool
        if hit:
            rt_passed += 1
        rt_results.append({
            "id": case.get("id"), "prompt": prompt,
            "expected_tool": expected_tool, "got_tool": routed["tool"], "passed": hit,
        })

    ollama_res: Optional[dict] = None
    if ollama_routing:
        ollama_res = _score_ollama_routing(rt_cases, host=ollama_host, model=ollama_model)

    pe_total, rt_total = len(pe_cases), len(rt_cases)
    total = pe_total + rt_total
    passed_total = pe_passed + rt_passed
    pe_acc = round(pe_passed / pe_total, 4) if pe_total else 0.0
    rt_acc = round(rt_passed / rt_total, 4) if rt_total else 0.0
    overall_acc = round(passed_total / total, 4) if total else 0.0
    precision_at_1 = round(pos_top1 / pos_total, 4) if pos_total else 0.0

    min_accuracy = STRICT_MIN_ACCURACY if strict else DEFAULT_MIN_ACCURACY
    ok = (
        total > 0 and overall_acc >= min_accuracy and pe_acc >= min_accuracy and rt_acc >= min_accuracy
        and not fixture_errors and bool(held_out_res.get("passed"))
        and (ollama_res is None or (not ollama_res.get("error") and ollama_res.get("accuracy", 0.0) >= min_accuracy))
    )

    return {
        "ok": ok, "strict": strict, "threshold": min_accuracy, "min_accuracy": min_accuracy,
        "search_mode": search_mode, "accuracy": overall_acc, "passed": passed_total, "total": total,
        "suites": {
            "plain_english_queries": {
                "passed": pe_passed, "total": pe_total, "accuracy": pe_acc,
                "precision_at_1": precision_at_1, "negative_passed": neg_passed, "negative_total": neg_total,
                "fixture_errors": fixture_errors, "failures": [r for r in pe_results if not r["passed"]],
            },
            "tool_routing": {
                "passed": rt_passed, "total": rt_total, "accuracy": rt_acc,
                "contract_checks": contract_res, "ollama_routing": ollama_res,
                "failures": [r for r in rt_results if not r["passed"]],
            },
            "held_out_mining": held_out_res,
        },
    }
