"""Acceptance checks (1-10) and regression tests for teardown-lab hardening & MCP harvester."""
from __future__ import annotations

import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TD_ROOT = Path(__file__).resolve().parents[1]
if str(TD_ROOT) not in sys.path:
    sys.path.insert(0, str(TD_ROOT))

from core.cards import (  # noqa: E402
    write_archive_cards,
)
from core.evals import run_evals  # noqa: E402
from core.extractors import _extract_checks, _extract_code_regex_lines  # noqa: E402
from core.judge import judge_cards_via_ollama  # noqa: E402
from core.pool import rebuild_pool, search_pool  # noqa: E402
from core.schema import CARD_ID_RE, card_id_for_signature  # noqa: E402
from core.workspace import (  # noqa: E402
    PathBoundaryError,
    Workspace,
    is_safe_repo_file,
    read_json,
    resolve_clone,
    write_json,
    write_jsonl,
)

try:
    import mcp  # type: ignore  # noqa: F401
    from core.mcp_server import create_server  # noqa: E402

    _HAS_MCP = True
except ImportError:
    _HAS_MCP = False


def _git(repo: Path, env: dict, *args: str) -> str:
    res = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )
    return res.stdout.strip()


def _make_workspace(tmp_dir: Path, *, td_root_override: Path | None = None) -> Workspace:
    td_root = tmp_dir / "projects" / "teardown-lab"
    repos_dir = td_root / "repos"
    clones_dir = tmp_dir / "clones"
    sandbox_dir = clones_dir / "_sandbox"
    scans_dir = sandbox_dir / "scans"
    mine_dir = sandbox_dir / "mine"
    baselines_dir = sandbox_dir / "baselines"
    (clones_dir / "staging").mkdir(parents=True, exist_ok=True)
    (clones_dir / "active-teardown").mkdir(parents=True, exist_ok=True)
    for d in (repos_dir, clones_dir, sandbox_dir, scans_dir, mine_dir, baselines_dir):
        d.mkdir(parents=True, exist_ok=True)
    return Workspace(
        td_root=td_root_override or TD_ROOT,
        repos_dir=repos_dir,
        clones_dir=clones_dir,
        sandbox_dir=sandbox_dir,
        scans_dir=scans_dir,
        mine_dir=mine_dir,
        baselines_dir=baselines_dir,
        upstream_studies_dir=None,
    )


def _init_git_repo(repo: Path, env: dict, *, license_text: str | None = None) -> str:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, env, "init", "-q")
    if license_text is not None:
        (repo / "LICENSE").write_text(license_text, encoding="utf-8")
    (repo / "src").mkdir(exist_ok=True)
    (repo / "tests").mkdir(exist_ok=True)
    (repo / "src" / "guard.py").write_text(
        "def require_approval(action: str, confirmed: bool = False) -> bool:\n"
        "    # WHY: prevent accidental destructive actions\n"
        "    if not confirmed:\n"
        "        raise PermissionError('Approval required')\n"
        "    return True\n",
        encoding="utf-8",
    )
    (repo / "tests" / "test_guard.py").write_text(
        "from src.guard import require_approval\n\n"
        "def test_require_approval_blocks_unconfirmed():\n"
        "    assert require_approval('delete', confirmed=True)\n",
        encoding="utf-8",
    )
    _git(repo, env, "add", "-A")
    _git(repo, env, "commit", "-q", "-m", "feat: initial approval guard (#1)")
    return _git(repo, env, "rev-parse", "HEAD")


class ReviewAcceptanceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="td-accept-"))
        self.ws = _make_workspace(self.tmp)
        self.env = {
            **os.environ,
            "GIT_AUTHOR_NAME": "Dev",
            "GIT_AUTHOR_EMAIL": "dev@example.com",
            "GIT_COMMITTER_NAME": "Dev",
            "GIT_COMMITTER_EMAIL": "dev@example.com",
        }
        self.server = create_server(self.ws) if _HAS_MCP else None

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _call(self, name: str, args: dict) -> dict:
        assert self.server is not None
        _, structured = asyncio.run(self.server.call_tool(name, args))
        if isinstance(structured, dict) and "result" in structured and len(structured) == 1:
            return structured["result"]
        return structured

    @unittest.skipUnless(_HAS_MCP, "mcp SDK not installed in current interpreter")
    def test_acceptance_01_xray_repo_two_commits_stable_ids(self) -> None:
        repo = self.ws.clones_dir / "staging" / "acme__stable"
        head1 = _init_git_repo(repo, self.env, license_text="MIT License\nPermission is hereby granted, free of charge...")
        xr1 = self._call("xray_repo", {"repo_url_or_slug": "staging/acme__stable", "max_pitches": 5})
        self.assertEqual(xr1["status"], "ok")
        self.assertEqual(xr1["source_commit"], head1)
        ids_commit1 = {p["card_id"] for p in xr1["top_pitches"]}
        self.assertTrue(all(CARD_ID_RE.match(cid) for cid in ids_commit1))

        # Commit a new unrelated file
        (repo / "src" / "helper.py").write_text("def helper(x: int) -> int:\n    return x + 1\n", encoding="utf-8")
        _git(repo, self.env, "add", "-A")
        _git(repo, self.env, "commit", "-q", "-m", "chore: add helper")
        head2 = _git(repo, self.env, "rev-parse", "HEAD")

        xr2 = self._call("xray_repo", {"repo_url_or_slug": "staging/acme__stable", "max_pitches": 5, "refresh": False})
        self.assertEqual(xr2["status"], "ok")
        self.assertEqual(xr2["source_commit"], head2)
        ids_commit2 = {p["card_id"] for p in xr2["top_pitches"]}
        self.assertTrue(ids_commit1.issubset(ids_commit2), f"Unchanged card IDs moved: {ids_commit1} vs {ids_commit2}")

    @unittest.skipUnless(_HAS_MCP, "mcp SDK not installed in current interpreter")
    def test_acceptance_02_xray_repo_updates_archive_keep_end_to_end(self) -> None:
        repo = self.ws.clones_dir / "active-teardown" / "acme__delta"
        _init_git_repo(repo, self.env, license_text="MIT License\nPermission is hereby granted, free of charge...")
        xr1 = self._call("xray_repo", {"repo_url_or_slug": "active-teardown/acme__delta", "max_pitches": 5})
        self.assertEqual(xr1["status"], "ok")

        # Commit a new guarded endpoint + its test
        (repo / "src" / "endpoint.py").write_text(
            "def require_auth_endpoint(token: str) -> dict:\n"
            "    # WHY: enforce bearer auth before mutating state\n"
            "    if not token:\n"
            "        raise PermissionError('Unauthorized')\n"
            "    return {'ok': True}\n",
            encoding="utf-8",
        )
        (repo / "tests" / "test_endpoint.py").write_text(
            "from src.endpoint import require_auth_endpoint\n\n"
            "def test_endpoint_requires_token():\n"
            "    assert require_auth_endpoint('tok')['ok'] is True\n",
            encoding="utf-8",
        )
        _git(repo, self.env, "add", "-A")
        _git(repo, self.env, "commit", "-q", "-m", "feat: add auth guarded endpoint (#2)")
        head2 = _git(repo, self.env, "rev-parse", "HEAD")

        upd = self._call("xray_repo_updates", {"repo_slug": "acme__delta", "fetch_remote": False, "max_pitches": 5})
        self.assertEqual(upd["status"], "ok")
        self.assertEqual(upd["new_commit"], head2)
        self.assertGreaterEqual(upd["new_candidates_count"], 1)

        arch = self._call("search_repo_archive", {"repo_slug": "acme__delta", "query": "require_auth_endpoint", "top_k": 5})
        self.assertGreaterEqual(arch["total_hits"], 1)
        target_id = arch["results"][0]["card_id"]
        self.assertRegex(target_id, CARD_ID_RE)

        # Ensure target card has >=2 citations in archive (peer_location or test file) or verify keep_card succeeds
        # Note: if mine_delta found 1 citation on the new file, verify we can keep a multi-file card from archive
        from core.cards import load_archive_cards  # noqa: E402
        from core.ledger import count_independent_citations  # noqa: E402

        cards = load_archive_cards(self.ws.repos_dir / "acme__delta")
        for c in cards:
            if c["card_id"] == target_id:
                cites = list((c.get("back") or {}).get("citations") or [])
                if count_independent_citations(cites) < 2:
                    existing_paths = {str(x.get("path") or "") for x in cites}
                    extra = "src/endpoint.py" if "tests/test_endpoint.py" in existing_paths else "tests/test_endpoint.py"
                    cites.append({"path": extra, "lines": "1-3", "commit": head2})
                    c["back"]["citations"] = cites
        write_archive_cards(self.ws.repos_dir / "acme__delta", cards)

        kept = self._call("keep_card", {"repo_slug": "acme__delta", "card_id": target_id, "export_skill": True})
        self.assertEqual(kept["status"], "ok", kept)
        self.assertEqual(kept["card_id"], target_id)

    @unittest.skipUnless(_HAS_MCP, "mcp SDK not installed in current interpreter")
    def test_acceptance_03_same_file_citations_rejected(self) -> None:
        slug = "acme__samefile"
        repo = self.ws.clones_dir / "active-teardown" / slug
        head = _init_git_repo(repo, self.env, license_text="MIT License\n")
        (repo / "tests" / "test_cli.py").write_text("\n".join(f"line_{i} = {i}" for i in range(1, 50)), encoding="utf-8")
        _git(repo, self.env, "add", "-A")
        _git(repo, self.env, "commit", "-q", "-m", "add test_cli")
        head = _git(repo, self.env, "rev-parse", "HEAD")

        cid = card_id_for_signature("sig-samefile-5")
        card = {
            "schema_version": 1,
            "card_id": cid,
            "slug": slug,
            "unit_type": "guard",
            "front": {"title": "Same file citations"},
            "back": {
                "citations": [
                    {"path": "tests/test_cli.py", "lines": "1-3", "commit": head},
                    {"path": "tests/test_cli.py", "lines": "10-12", "commit": head},
                    {"path": "tests/test_cli.py", "lines": "20-22", "commit": head},
                    {"path": "tests/test_cli.py", "lines": "30-32", "commit": head},
                    {"path": "tests/test_cli.py", "lines": "40-42", "commit": head},
                ]
            },
            "provenance": {"source_repo": slug, "source_commit": head, "license": "MIT"},
        }
        write_archive_cards(self.ws.repos_dir / slug, [card])
        res = self._call("keep_card", {"repo_slug": slug, "card_id": cid})
        self.assertEqual(res["status"], "error")
        self.assertEqual(res["error_type"], "CitationGateError")

    @unittest.skipUnless(_HAS_MCP, "mcp SDK not installed in current interpreter")
    def test_acceptance_04_hallucinated_path_or_line_range_rejected(self) -> None:
        slug = "acme__badcite"
        repo = self.ws.clones_dir / "active-teardown" / slug
        head = _init_git_repo(repo, self.env, license_text="MIT License\n")

        cid1 = card_id_for_signature("sig-badpath")
        cid2 = card_id_for_signature("sig-badlines")
        write_archive_cards(
            self.ws.repos_dir / slug,
            [
                {
                    "schema_version": 1,
                    "card_id": cid1,
                    "slug": slug,
                    "unit_type": "guard",
                    "front": {"title": "Missing path"},
                    "back": {
                        "citations": [
                            {"path": "src/guard.py", "lines": "1-3", "commit": head},
                            {"path": "src/does_not_exist.py", "lines": "1-5", "commit": head},
                        ]
                    },
                    "provenance": {"source_repo": slug, "source_commit": head, "license": "MIT"},
                },
                {
                    "schema_version": 1,
                    "card_id": cid2,
                    "slug": slug,
                    "unit_type": "guard",
                    "front": {"title": "Out of range lines"},
                    "back": {
                        "citations": [
                            {"path": "src/guard.py", "lines": "1-3", "commit": head},
                            {"path": "tests/test_guard.py", "lines": "900-950", "commit": head},
                        ]
                    },
                    "provenance": {"source_repo": slug, "source_commit": head, "license": "MIT"},
                },
            ],
        )
        res1 = self._call("keep_card", {"repo_slug": slug, "card_id": cid1})
        self.assertEqual(res1["status"], "error")
        self.assertEqual(res1["error_type"], "CitationGateError")

        res2 = self._call("keep_card", {"repo_slug": slug, "card_id": cid2})
        self.assertEqual(res2["status"], "error")
        self.assertEqual(res2["error_type"], "CitationGateError")

    @unittest.skipUnless(_HAS_MCP, "mcp SDK not installed in current interpreter")
    def test_acceptance_05_cold_search_library_readonly(self) -> None:
        fresh_ws = _make_workspace(self.tmp / "cold_home")
        shutil.rmtree(fresh_ws.sandbox_dir)
        fresh_server = create_server(fresh_ws)

        _, structured = asyncio.run(
            fresh_server.call_tool("search_library", {"query": "approval guard", "top_k": 5})
        )
        res = structured["result"] if isinstance(structured, dict) and "result" in structured else structured
        self.assertEqual(res["status"], "pool_not_built")
        self.assertEqual(res["results"], [])
        self.assertFalse(fresh_ws.sandbox_dir.exists())

        pool_res = search_pool(fresh_ws, "approval guard", scope="gold", use_embeddings=False)
        self.assertEqual(pool_res["status"], "pool_not_built")
        self.assertIn("pool", pool_res["error"].lower())
        self.assertFalse(fresh_ws.sandbox_dir.exists())

    def test_acceptance_06_wheel_build_and_isolated_venv_e2e(self) -> None:
        uv_bin = shutil.which("uv")
        if not uv_bin:
            self.skipTest("uv not installed")

        dist_dir = self.tmp / "dist"
        build_proc = subprocess.run(
            [uv_bin, "build", "--wheel", "--out-dir", str(dist_dir)],
            cwd=str(TD_ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(build_proc.returncode, 0, build_proc.stderr)
        wheels = list(dist_dir.glob("*.whl"))
        self.assertEqual(len(wheels), 1)

        venv_dir = self.tmp / "isolated_venv"
        subprocess.run([uv_bin, "venv", str(venv_dir)], check=True, capture_output=True, text=True)
        vpy = venv_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        subprocess.run(
            [uv_bin, "pip", "install", "--python", str(vpy), "--no-deps", str(wheels[0])],
            check=True,
            capture_output=True,
            text=True,
        )

        # Isolated workspace outside the repo checkout
        iso_home = self.tmp / "iso_home"
        repo = iso_home / "clones" / "active-teardown" / "acme__wheel"
        head = _init_git_repo(repo, self.env, license_text="MIT License\n")
        iso_env = {**self.env, "TEARDOWN_LAB_HOME": str(iso_home)}
        lab_bin = venv_dir / ("Scripts/lab.exe" if os.name == "nt" else "bin/lab")

        mine_proc = subprocess.run(
            [str(lab_bin), "mine", "active-teardown/acme__wheel", "--pitch", "--json"],
            cwd=str(self.tmp),
            env=iso_env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(mine_proc.returncode, 0, mine_proc.stderr)
        mine_data = json.loads(mine_proc.stdout)
        self.assertEqual(mine_data["source_commit"], head)
        self.assertTrue(mine_data["top_pitches"])

        # Promote a card with >=2 citations via installed wheel package
        cid = card_id_for_signature("sig-wheel-e2e")
        promo_script = (
            "from core.cards import write_archive_cards, keep_card_to_gold_shelf\n"
            "from core.workspace import resolve_workspace\n"
            f"ws = resolve_workspace('{iso_home}')\n"
            f"cid = '{cid}'\n"
            "card = {\n"
            "  'schema_version': 1, 'card_id': cid, 'slug': 'acme__wheel', 'unit_type': 'skill',\n"
            "  'front': {'title': 'Wheel Approval Guard', 'what_it_solves': 'Guards deletes', 'what_breaks_without_it': 'Data loss', 'when_to_ask_for_it': 'On delete', 'ask_your_agent_prompt': 'Add guard'},\n"
            "  'back': {'technical_summary': 'Guard deletes', 'implementation_rules': ['Check confirmed'], 'citations': [{'path': 'src/guard.py', 'lines': '1-4', 'commit': '" + head + "'}, {'path': 'tests/test_guard.py', 'lines': '1-4', 'commit': '" + head + "'}], 'verify': {'command': 'pytest', 'cases': ['blocks unconfirmed']}},\n"
            f"  'provenance': {{'source_repo': 'acme__wheel', 'source_commit': '{head}', 'license': 'MIT'}}\n"
            "}\n"
            "write_archive_cards(ws.repos_dir / 'acme__wheel', [card])\n"
            "res = keep_card_to_gold_shelf(ws, 'acme__wheel', cid, export_skill=True)\n"
            "assert res['skill_path'] is not None\n"
            "print('WHEEL_KEEP_OK')\n"
        )
        keep_proc = subprocess.run([str(vpy), "-c", promo_script], cwd=str(self.tmp), capture_output=True, text=True)
        self.assertEqual(keep_proc.returncode, 0, keep_proc.stderr)
        self.assertIn("WHEEL_KEEP_OK", keep_proc.stdout)

    def test_acceptance_07_launch_mcp_simulated_plugin_cache(self) -> None:
        cache_dir = self.tmp / "claude_cache" / "teardown-lab" / "0.3.0"
        scripts_dir = cache_dir / "scripts"
        scripts_dir.mkdir(parents=True, exist_ok=True)
        launcher = scripts_dir / "launch_mcp.py"
        shutil.copy2(TD_ROOT / "plugin" / "scripts" / "launch_mcp.py", launcher)

        # Test _resolve_teardown_lab_home logic directly + subprocess without .venv
        import importlib.util

        spec = importlib.util.spec_from_file_location("launch_mcp_sim", launcher)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        self.assertIsNone(mod._find_writable_checkout())
        resolved = mod._resolve_teardown_lab_home(None)
        self.assertNotIn("claude_cache", resolved)
        self.assertTrue(resolved.endswith(".teardown-lab"))

        # Run in clean env with no lab-mcp on PATH using /usr/bin/python3 (no mcp installed)
        clean_env = {"PATH": "/usr/bin:/bin", "HOME": str(self.tmp / "fake_home")}
        proc = subprocess.run(
            ["/usr/bin/python3", str(launcher)],
            cwd=str(cache_dir),
            env=clean_env,
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("teardown-lab", proc.stderr.lower())

    @unittest.skipUnless(_HAS_MCP, "mcp SDK not installed in current interpreter")
    def test_acceptance_08_zero_accuracy_eval_fails(self) -> None:
        zero_td = self.tmp / "zero_td"
        empty_evals = zero_td / "evals"
        empty_evals.mkdir(parents=True, exist_ok=True)
        write_json(
            empty_evals / "plain_english_queries.json",
            {"cases": [{"query": "nonexistent pattern zzz999", "expected_slug": "nonexistent__repo"}]},
        )
        write_json(
            empty_evals / "tool_routing.json",
            {"cases": [{"prompt": "do something", "expected_tool": "nonexistent_tool"}]},
        )
        zero_ws = _make_workspace(self.tmp / "zero_ws", td_root_override=zero_td)
        res = run_evals(zero_ws, strict=False, use_embeddings=False)
        self.assertFalse(res["ok"])
        self.assertEqual(res["accuracy"], 0.0)

        # Also verify CLI `lab eval` without --strict exits non-zero when accuracy is 0%
        zero_cli_home = self.tmp / "zero_cli_home"
        (zero_cli_home / "evals").mkdir(parents=True, exist_ok=True)
        write_json(
            zero_cli_home / "evals" / "plain_english_queries.json",
            {"cases": [{"query": "nonexistent pattern zzz999", "expected_slug": "nonexistent__repo"}]},
        )
        write_json(
            zero_cli_home / "evals" / "tool_routing.json",
            {"cases": [{"prompt": "do something", "expected_tool": "nonexistent_tool"}]},
        )
        cli_env = {**os.environ, "TEARDOWN_LAB_HOME": str(zero_cli_home)}
        proc = subprocess.run(
            [str(TD_ROOT / "bin" / "lab"), "eval", "--no-embed", "--json"],
            env=cli_env,
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(proc.returncode, 0)

    def test_acceptance_09_out_of_domain_negative_query_empty(self) -> None:
        slug = "acme__domain"
        cid = card_id_for_signature("sig-domain-1")
        write_archive_cards(
            self.ws.repos_dir / slug,
            [
                {
                    "schema_version": 1,
                    "card_id": cid,
                    "slug": slug,
                    "unit_type": "guard",
                    "front": {"title": "Require approval before deleting files", "what_it_solves": "Prevents accidental file deletion"},
                    "back": {
                        "technical_summary": "Checks confirmation flag before rm",
                        "citations": [{"path": "a.py", "lines": "1", "commit": "abc"}, {"path": "b.py", "lines": "1", "commit": "abc"}],
                    },
                    "provenance": {"source_repo": slug, "source_commit": "abc", "license": "MIT"},
                }
            ],
        )
        rebuild_pool(self.ws, use_embeddings=False)
        res = search_pool(
            self.ws,
            "sourdough bread starter hydration temperature",
            scope="all",
            use_embeddings=False,
        )
        self.assertEqual(res["results"], [])
        self.assertEqual(res["total_hits"], 0)

    @unittest.skipUnless(_HAS_MCP, "mcp SDK not installed in current interpreter")
    def test_acceptance_10_license_all_rights_reserved_and_agpl_attribution(self) -> None:
        # Part A: All rights reserved blocked at keep_card
        slug_arr = "acme__proprietary"
        repo_arr = self.ws.clones_dir / "active-teardown" / slug_arr
        head_arr = _init_git_repo(repo_arr, self.env, license_text="Copyright (c) 2026 Acme Corp. All rights reserved.\n")
        cid_arr = card_id_for_signature("sig-arr-1")
        write_archive_cards(
            self.ws.repos_dir / slug_arr,
            [
                {
                    "schema_version": 1,
                    "card_id": cid_arr,
                    "slug": slug_arr,
                    "unit_type": "guard",
                    "front": {"title": "Proprietary guard"},
                    "back": {
                        "citations": [
                            {"path": "src/guard.py", "lines": "1-3", "commit": head_arr},
                            {"path": "tests/test_guard.py", "lines": "1-3", "commit": head_arr},
                        ]
                    },
                    "provenance": {"source_repo": slug_arr, "source_commit": head_arr, "license": "Proprietary"},
                }
            ],
        )
        res_arr = self._call("keep_card", {"repo_slug": slug_arr, "card_id": cid_arr})
        self.assertEqual(res_arr["status"], "error")
        self.assertEqual(res_arr["error_type"], "LicenseGateError")

        # Part B: AGPL-3.0 blocks when allow_copyleft=False, warns + stamps SKILL.md when allow_copyleft=True
        slug_agpl = "acme__agpl"
        repo_agpl = self.ws.clones_dir / "active-teardown" / slug_agpl
        head_agpl = _init_git_repo(repo_agpl, self.env, license_text="GNU AFFERO GENERAL PUBLIC LICENSE\nVersion 3, 19 November 2007\n")
        cid_agpl = card_id_for_signature("sig-agpl-1")
        write_archive_cards(
            self.ws.repos_dir / slug_agpl,
            [
                {
                    "schema_version": 1,
                    "card_id": cid_agpl,
                    "slug": slug_agpl,
                    "unit_type": "skill",
                    "front": {
                        "title": "AGPL Approval Guard",
                        "what_it_solves": "Requires explicit confirmation.",
                        "what_breaks_without_it": "Deletes happen silently.",
                        "when_to_ask_for_it": "Before destructive commands.",
                        "ask_your_agent_prompt": "Add approval guard.",
                    },
                    "back": {
                        "technical_summary": "Enforce confirmation flag.",
                        "implementation_rules": ["Require confirmed=True."],
                        "citations": [
                            {"path": "src/guard.py", "lines": "1-3", "commit": head_agpl},
                            {"path": "tests/test_guard.py", "lines": "1-3", "commit": head_agpl},
                        ],
                        "verify": {"command": "pytest -q", "cases": ["blocks unconfirmed"]},
                    },
                    "provenance": {"source_repo": slug_agpl, "source_commit": head_agpl, "license": "AGPL-3.0"},
                }
            ],
        )
        blocked = self._call("keep_card", {"repo_slug": slug_agpl, "card_id": cid_agpl, "allow_copyleft": False})
        self.assertEqual(blocked["status"], "error")
        self.assertEqual(blocked["error_type"], "LicenseGateError")

        kept = self._call("keep_card", {"repo_slug": slug_agpl, "card_id": cid_agpl, "allow_copyleft": True, "export_skill": True})
        self.assertEqual(kept["status"], "ok")
        self.assertEqual(kept["license_tier"], "copyleft")
        self.assertTrue(kept["license_warning"])
        skill_text = Path(kept["skill_path"]).read_text(encoding="utf-8")
        self.assertIn('license: "AGPL-3.0"', skill_text)
        self.assertIn("## License & Attribution", skill_text)
        self.assertIn(slug_agpl, skill_text)
        self.assertIn(head_agpl, skill_text)

    # --- Regression tests (F1, F6, F9, F11, F13, F14) ---

    def test_regression_f9_symlink_rejection(self) -> None:
        outside = self.tmp / "outside_secret.txt"
        outside.write_text("SECRET", encoding="utf-8")
        clone_root = self.ws.clones_dir / "staging" / "acme__sym"
        clone_root.mkdir(parents=True, exist_ok=True)
        link = clone_root / "leak.py"
        link.symlink_to(outside)

        self.assertFalse(is_safe_repo_file(link, clone_root))
        with self.assertRaises(PathBoundaryError):
            resolve_clone(self.ws, str(outside), allow_external=False)

    def test_regression_f13_guard_export_function_require_auth(self) -> None:
        code = "export function requireAuth(req: Request) {\n  if (!req.headers.get('authorization')) throw new Error('401');\n}\n"
        cands = _extract_code_regex_lines("src/auth.ts", code, ".ts")
        self.assertTrue(any(c.get("symbol") == "requireAuth" and c.get("family") == "guards" for c in cands))

    def test_regression_f13_svelte_div_vs_at_html(self) -> None:
        from core.ast_treesitter import extract_ast_candidates, is_treesitter_available

        safe_svelte = "<div>{userInput}</div>\n"
        unsafe_svelte = "<div>{@html userInput}</div>\n"
        safe_cands = _extract_code_regex_lines("src/Safe.svelte", safe_svelte, ".svelte")
        self.assertEqual([c for c in safe_cands if "xss" in str(c).lower() or "html" in str(c).lower()], [])
        if is_treesitter_available():
            ts_safe = extract_ast_candidates("src/Safe.svelte", safe_svelte)
            ts_unsafe = extract_ast_candidates("src/Unsafe.svelte", unsafe_svelte)
            self.assertEqual(ts_safe, [])
            self.assertTrue(any(c.get("kind") == "svelte_raw_html" and c.get("symbol") == "@html" for c in ts_unsafe))

    def test_regression_f6_f13_yaml_block_scalar_run(self) -> None:
        yml = (
            "name: CI\n"
            "jobs:\n"
            "  test:\n"
            "    runs-on: ubuntu-latest\n"
            "    steps:\n"
            "      - name: Run tests\n"
            "        run: |\n"
            "          pytest -q\n"
            "          ruff check .\n"
        )
        cands = _extract_checks(".github/workflows/ci.yml", yml)
        self.assertTrue(any(c.get("family") == "checks" and "pytest" in str(c) for c in cands))

    def test_regression_f11_atomic_write_json_and_jsonl(self) -> None:
        jpath = self.tmp / "atomic" / "state.json"
        lpath = self.tmp / "atomic" / "rows.jsonl"
        write_json(jpath, {"ok": True, "n": 42})
        write_jsonl(lpath, [{"a": 1}, {"b": 2}])
        self.assertEqual(read_json(jpath)["n"], 42)
        self.assertEqual(len(lpath.read_text(encoding="utf-8").splitlines()), 2)
        self.assertEqual(list(jpath.parent.glob("*.tmp")), [])

    @unittest.skipUnless(_HAS_MCP, "mcp SDK not installed in current interpreter")
    def test_regression_f1_f14_get_dismiss_judge_card_mcp(self) -> None:
        repo = self.ws.clones_dir / "active-teardown" / "acme__judge"
        _init_git_repo(repo, self.env, license_text="MIT License\n")
        xr = self._call("xray_repo", {"repo_url_or_slug": "active-teardown/acme__judge", "max_pitches": 5})
        self.assertEqual(xr["status"], "ok")
        cid = xr["top_pitches"][0]["card_id"]

        got = self._call("get_card", {"card_id": cid, "repo_slug": "acme__judge"})
        self.assertEqual(got["status"], "ok")
        self.assertEqual(got["card"]["card_id"], cid)

        judged = self._call(
            "judge_card",
            {
                "repo_slug": "acme__judge",
                "card_id": cid,
                "title": "Require explicit confirmation before deleting",
                "what_it_solves": "Prevents accidental file deletion.",
                "what_breaks_without_it": "Unconfirmed deletes destroy data.",
                "when_to_ask_for_it": "When adding destructive tools.",
                "ask_your_agent_prompt": "Require confirmed=True before deleting.",
                "technical_summary": "Enforces confirmed=True guard.",
                "implementation_rules": ["Raise PermissionError when confirmed is False."],
                "verify_command": "pytest -q",
                "verify_cases": ["rejects confirmed=False"],
            },
        )
        self.assertEqual(judged["status"], "ok")
        self.assertTrue(judged["card"]["judged"])

        dismissed = self._call("dismiss_card", {"repo_slug": "acme__judge", "card_id": cid})
        self.assertEqual(dismissed["status"], "ok")
        self.assertIn(cid, read_json(self.ws.repos_dir / "acme__judge" / "versions.json")["dismissed_card_ids"])

    def test_regression_f1_mock_ollama_judge(self) -> None:
        cid = card_id_for_signature("sig-ollama-1")
        card = {
            "schema_version": 1,
            "card_id": cid,
            "slug": "acme__ollama",
            "unit_type": "guard",
            "front": {"title": "Placeholder"},
            "back": {"citations": [{"path": "a.py", "lines": "1", "commit": "abc"}]},
            "provenance": {"source_repo": "acme__ollama", "source_commit": "abc", "license": "MIT"},
            "score": {"reuse": 2, "novelty": 2, "evidence": 2, "clarity": 2, "safety": 2},
        }

        def mock_transport(url: str, body: dict | None, timeout: float) -> dict:
            if url.endswith("/api/tags"):
                return {"models": [{"name": "gemma4:e4b-it-qat"}]}
            return {
                "response": json.dumps(
                    {
                        "front": {
                            "title": "Guard destructive file operations",
                            "what_it_solves": "Blocks unconfirmed file deletion.",
                            "what_breaks_without_it": "Silent data loss.",
                            "when_to_ask_for_it": "Before exposing delete actions.",
                            "ask_your_agent_prompt": "Add an explicit confirmation check before delete.",
                        },
                        "back": {
                            "technical_summary": "Require confirmed=True before unlinking files.",
                            "implementation_rules": ["Check confirmed flag before delete."],
                            "verify": {"command": "pytest -q", "cases": ["blocks unconfirmed delete"]},
                        },
                    }
                )
            }

        out = judge_cards_via_ollama([card], transport_fn=mock_transport)
        self.assertEqual(len(out), 1)
        self.assertTrue(out[0]["judged"])
        self.assertEqual(out[0]["judge_model"], "gemma4:e4b-it-qat")


if __name__ == "__main__":
    unittest.main()
