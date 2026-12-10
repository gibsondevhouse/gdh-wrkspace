"""Official MCP server exposing the 9 canonical teardown-harvester tools.

Requires `mcp` SDK (`>=1.6.0`). Never embeds personal absolute paths.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import mcp.types as types
from mcp.server.fastmcp import FastMCP

from core.mcp_handlers import (
    handle_dismiss_card,
    handle_get_card,
    handle_judge_card,
    handle_keep_card,
    handle_list_xrayed_repos,
    handle_search_library,
    handle_search_repo_archive,
    handle_xray_repo,
    handle_xray_repo_updates,
)
from core.workspace import Workspace, resolve_workspace

TOOL_CONTRACTS: List[Dict[str, Any]] = [
    {
        "name": "search_library",
        "description": "Search the Gold Shelf (or archive/all) library of reusable skills, guards, invariants, and patterns. Strictly read-only.",
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
    {
        "name": "search_repo_archive",
        "description": "Search unpromoted Back-Archive cards for a repository, returning card-<sig12> IDs. Strictly read-only.",
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
    {
        "name": "list_xrayed_repos",
        "description": "List repositories that have been X-rayed or mined in teardown-lab, with commit, license, and card counts.",
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
    {
        "name": "get_card",
        "description": "Fetch a full Two-Sided Card by card_id with code_excerpt, test_excerpt, provenance, citations, judged status, and license_tier.",
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
    {
        "name": "dismiss_card",
        "description": "Mark a pitched card as dismissed for a repository so it is excluded from future top pitches.",
        "annotations": {
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
    {
        "name": "judge_card",
        "description": "Persist LLM-judged Two-Sided Card front/back fields and re-index the search pool.",
        "annotations": {
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
    {
        "name": "xray_repo",
        "description": "Safely clone (hooks off) or refresh a repo, statically pre-scan and mine at live HEAD without executing repo code, rebuild the pool, and pitch top cards.",
        "annotations": {
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": True,
        },
    },
    {
        "name": "xray_repo_updates",
        "description": "Run a delta X-ray on an already-cloned repository since its last snapshot, persist new cards, rebuild the pool, and pitch top new cards.",
        "annotations": {
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": True,
        },
    },
    {
        "name": "keep_card",
        "description": "Promote an archive card to the Gold Shelf (enforcing trust, license, and >=2 citation gates) and optionally export a SKILL.md.",
        "annotations": {
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
]

_CONTRACTS_BY_NAME: Dict[str, Dict[str, Any]] = {c["name"]: c for c in TOOL_CONTRACTS}


def list_tool_contracts() -> List[Dict[str, Any]]:
    """Return canonical MCP tool metadata and ToolAnnotations contracts for evals."""
    return [
        {
            "name": c["name"],
            "description": c["description"],
            "annotations": dict(c["annotations"]),
        }
        for c in TOOL_CONTRACTS
    ]


def _tool_annotations(name: str) -> types.ToolAnnotations:
    return types.ToolAnnotations(**_CONTRACTS_BY_NAME[name]["annotations"])


def _package_version() -> str:
    """Report the package version, not the MCP SDK version."""
    try:
        from importlib.metadata import version
        return version("teardown-lab")
    except Exception:
        return "0.3.0"


def create_server(ws: Optional[Workspace] = None) -> FastMCP:
    """Create and configure the teardown-lab FastMCP server."""
    workspace = ws or resolve_workspace()
    mcp = FastMCP("teardown-lab")
    mcp._mcp_server.version = _package_version()

    @mcp.tool(name="search_library", description=_CONTRACTS_BY_NAME["search_library"]["description"], annotations=_tool_annotations("search_library"))
    def search_library(query: str, top_k: int = 5, scope: str = "gold", offset: int = 0, compact: bool = True) -> Dict[str, Any]:
        return handle_search_library(workspace, query, top_k=top_k, scope=scope, offset=offset, compact=compact)

    @mcp.tool(name="search_repo_archive", description=_CONTRACTS_BY_NAME["search_repo_archive"]["description"], annotations=_tool_annotations("search_repo_archive"))
    def search_repo_archive(repo_slug: str, query: str = "", top_k: int = 10, offset: int = 0, compact: bool = True) -> Dict[str, Any]:
        return handle_search_repo_archive(workspace, repo_slug, query=query, top_k=top_k, offset=offset, compact=compact)

    @mcp.tool(name="list_xrayed_repos", description=_CONTRACTS_BY_NAME["list_xrayed_repos"]["description"], annotations=_tool_annotations("list_xrayed_repos"))
    def list_xrayed_repos(filter: Optional[str] = None) -> Dict[str, Any]:
        return handle_list_xrayed_repos(workspace, filter=filter)

    @mcp.tool(name="get_card", description=_CONTRACTS_BY_NAME["get_card"]["description"], annotations=_tool_annotations("get_card"))
    def get_card(card_id: str, repo_slug: Optional[str] = None) -> Dict[str, Any]:
        return handle_get_card(workspace, card_id, repo_slug=repo_slug)

    @mcp.tool(name="dismiss_card", description=_CONTRACTS_BY_NAME["dismiss_card"]["description"], annotations=_tool_annotations("dismiss_card"))
    def dismiss_card(repo_slug: str, card_id: str) -> Dict[str, Any]:
        return handle_dismiss_card(workspace, repo_slug, card_id)

    @mcp.tool(name="judge_card", description=_CONTRACTS_BY_NAME["judge_card"]["description"], annotations=_tool_annotations("judge_card"))
    def judge_card(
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
        return handle_judge_card(workspace, repo_slug, card_id, title, what_it_solves, what_breaks_without_it, when_to_ask_for_it, ask_your_agent_prompt, technical_summary, implementation_rules, verify_command=verify_command, verify_cases=verify_cases, judge_model=judge_model)

    @mcp.tool(name="xray_repo", description=_CONTRACTS_BY_NAME["xray_repo"]["description"], annotations=_tool_annotations("xray_repo"))
    def xray_repo(repo_url_or_slug: str, max_pitches: int = 5, stage: str = "staging", refresh: bool = True, auto_judge_ollama: bool = False) -> Dict[str, Any]:
        return handle_xray_repo(workspace, repo_url_or_slug, max_pitches=max_pitches, stage=stage, refresh=refresh, auto_judge_ollama=auto_judge_ollama)

    @mcp.tool(name="xray_repo_updates", description=_CONTRACTS_BY_NAME["xray_repo_updates"]["description"], annotations=_tool_annotations("xray_repo_updates"))
    def xray_repo_updates(repo_slug: str, max_pitches: int = 5, since_commit: Optional[str] = None, fetch_remote: bool = True) -> Dict[str, Any]:
        return handle_xray_repo_updates(workspace, repo_slug, max_pitches=max_pitches, since_commit=since_commit, fetch_remote=fetch_remote)

    @mcp.tool(name="keep_card", description=_CONTRACTS_BY_NAME["keep_card"]["description"], annotations=_tool_annotations("keep_card"))
    def keep_card(repo_slug: str, card_id: str, export_skill: bool = True, allow_copyleft: bool = True, allow_tainted: bool = False) -> Dict[str, Any]:
        return handle_keep_card(workspace, repo_slug, card_id, export_skill=export_skill, allow_copyleft=allow_copyleft, allow_tainted=allow_tainted)

    return mcp


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="teardown-lab MCP stdio server")
    ap.add_argument("--home", type=Path, default=None, help="override workspace root (or set TEARDOWN_LAB_HOME)")
    args = ap.parse_args(argv)
    ws = resolve_workspace(args.home)
    server = create_server(ws)
    server.run(transport="stdio")
    return 0


if __name__ == "__main__":
    sys.exit(main())
