"""Tests for MCP server (6 canonical tools, ToolAnnotations, gates, delta) and strict evals."""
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

from core.cards import write_archive_cards  # noqa: E402
from core.evals import run_evals  # noqa: E402
from core.mine import mine_repository  # noqa: E402
from core.schema import card_id_for_signature  # noqa: E402
from core.workspace import Workspace, read_json  # noqa: E402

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


def _make_workspace(tmp_dir: Path) -> Workspace:
    td_root = tmp_dir / "projects" / "teardown-lab"
    repos_dir = td_root / "repos"
    clones_dir = tmp_dir / "clones"
    sandbox_dir = clones_dir / "_sandbox"
    scans_dir = sandbox_dir / "scans"
    mine_dir = sandbox_dir / "mine"
    baselines_dir = sandbox_dir / "baselines"
    for d in (repos_dir, clones_dir, sandbox_dir, scans_dir, mine_dir, baselines_dir):
        d.mkdir(parents=True, exist_ok=True)
    return Workspace(
        td_root=TD_ROOT,
        repos_dir=repos_dir,
        clones_dir=clones_dir,
        sandbox_dir=sandbox_dir,
        scans_dir=scans_dir,
        mine_dir=mine_dir,
        baselines_dir=baselines_dir,
        upstream_studies_dir=None,
    )


def _init_sample_repo(repo: Path, env: dict, *, with_license: bool = True) -> str:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, env, "init", "-q")
    if with_license:
        (repo / "LICENSE").write_text(
            "MIT License\n\nPermission is hereby granted, free of charge.\n",
            encoding="utf-8",
        )
    (repo / "src").mkdir(exist_ok=True)
    (repo / "src" / "guard.py").write_text(
        "def require_approval(user_id: str) -> bool:\n"
        "    # WHY: explicit approval prevents accidental destructive tool calls\n"
        "    return bool(user_id)\n",
        encoding="utf-8",
    )
    (repo / "tests").mkdir(exist_ok=True)
    (repo / "tests" / "test_guard.py").write_text(
        "from src.guard import require_approval\n\n"
        "def test_require_approval():\n"
        "    assert require_approval('u1')\n",
        encoding="utf-8",
    )
    (repo / "AGENTS.md").write_text(
        "# Rules\n- Never skip `require_approval` before deleting files; verify with `test_require_approval`.\n",
        encoding="utf-8",
    )
    _git(repo, env, "add", "-A")
    _git(repo, env, "commit", "-q", "-m", "feat: add approval guard (#1)")
    return _git(repo, env, "rev-parse", "HEAD")


class EvalsAndMineArtifactsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="td-eval-test-"))
        self.ws = _make_workspace(self.tmp)
        self.env = {
            **os.environ,
            "GIT_AUTHOR_NAME": "Dev",
            "GIT_AUTHOR_EMAIL": "dev@example.com",
            "GIT_COMMITTER_NAME": "Dev",
            "GIT_COMMITTER_EMAIL": "dev@example.com",
        }

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    @unittest.skipUnless(_HAS_MCP, "mcp SDK not installed in current interpreter")
    def test_eval_strict_passes_90_percent(self) -> None:
        res = run_evals(self.ws, strict=True, use_embeddings=False)
        self.assertTrue(res["ok"], res)
        self.assertGreaterEqual(res["accuracy"], 0.90)
        self.assertGreaterEqual(res["suites"]["plain_english_queries"]["total"], 12)
        self.assertGreaterEqual(res["suites"]["tool_routing"]["total"], 24)

    def test_cli_eval_strict_json(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(TD_ROOT / "bin" / "lab"), "eval", "--strict", "--no-embed", "--json"],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertTrue(data["ok"])
        self.assertGreaterEqual(data["accuracy"], 0.90)

    def test_mine_writes_ledger_cards_versions_and_pitches(self) -> None:
        repo = self.ws.clones_dir / "active-teardown" / "acme__demo"
        head = _init_sample_repo(repo, self.env, with_license=True)
        res = mine_repository(self.ws, "active-teardown/acme__demo", write_yield=True, pitch=True)
        self.assertEqual(res["source_commit"], head)
        self.assertTrue(res["top_pitches"])
        repo_dir = self.ws.repos_dir / "acme__demo"
        self.assertTrue((repo_dir / "ledger.jsonl").is_file())
        self.assertTrue((repo_dir / "archive" / "cards.jsonl").is_file())
        versions = read_json(repo_dir / "versions.json")
        self.assertEqual(versions["latest_commit"], head)
        self.assertEqual(len(versions["xray_history"]), 1)


@unittest.skipUnless(_HAS_MCP, "mcp SDK not installed in current interpreter")
class McpServerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="td-mcp-"))
        self.ws = _make_workspace(self.tmp)
        self.env = {
            **os.environ,
            "GIT_AUTHOR_NAME": "Dev",
            "GIT_AUTHOR_EMAIL": "dev@example.com",
            "GIT_COMMITTER_NAME": "Dev",
            "GIT_COMMITTER_EMAIL": "dev@example.com",
        }
        self.server = create_server(self.ws)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _call(self, name: str, args: dict) -> dict:
        _, structured = asyncio.run(self.server.call_tool(name, args))
        if isinstance(structured, dict) and "result" in structured and len(structured) == 1:
            return structured["result"]
        return structured

    def test_nine_canonical_tools_and_annotations(self) -> None:
        tools = asyncio.run(self.server.list_tools())
        by_name = {t.name: t for t in tools}
        expected = {
            "search_library": (True, False, True, False),
            "search_repo_archive": (True, False, True, False),
            "list_xrayed_repos": (True, False, True, False),
            "get_card": (True, False, True, False),
            "dismiss_card": (False, False, True, False),
            "judge_card": (False, False, True, False),
            "xray_repo": (False, False, False, True),
            "xray_repo_updates": (False, False, False, True),
            "keep_card": (False, False, True, False),
        }
        self.assertEqual(set(by_name.keys()), set(expected.keys()))
        for name, (ro, dest, idem, openw) in expected.items():
            ann = by_name[name].annotations
            self.assertIsNotNone(ann, f"{name} missing ToolAnnotations")
            self.assertEqual(ann.readOnlyHint, ro, name)
            self.assertEqual(ann.destructiveHint, dest, name)
            self.assertEqual(ann.idempotentHint, idem, name)
            self.assertEqual(ann.openWorldHint, openw, name)

    def test_xray_list_search_keep_and_delta_updates(self) -> None:
        repo = self.ws.clones_dir / "active-teardown" / "acme__harvest"
        head1 = _init_sample_repo(repo, self.env, with_license=True)

        # 1. xray_repo
        xr = self._call("xray_repo", {"repo_url_or_slug": "active-teardown/acme__harvest", "top_k": 5})
        self.assertEqual(xr["status"], "ok")
        self.assertEqual(xr["slug"], "acme__harvest")
        self.assertEqual(xr["source_commit"], head1)
        self.assertEqual(xr["license"], "MIT")
        self.assertTrue(xr["xrayed_at"])
        self.assertGreaterEqual(len(xr["top_pitches"]), 1)

        # 2. list_xrayed_repos
        listed = self._call("list_xrayed_repos", {"filter": "harvest"})
        self.assertEqual(listed["count"], 1)
        self.assertEqual(listed["repos"][0]["slug"], "acme__harvest")

        # 3. search_repo_archive
        arch = self._call("search_repo_archive", {"query": "approval guard", "repo_slug": "acme__harvest", "top_k": 5})
        self.assertGreaterEqual(arch["total_hits"], 1)

        # 4. keep_card (promote a card with >=2 citations to Gold Shelf)
        # Ensure we pick or seed a card with >=2 independent citations for promotion
        promo_id = card_id_for_signature("sig-9001")
        promotable_card = {
            "schema_version": 1,
            "card_id": promo_id,
            "slug": "acme__harvest",
            "unit_type": "guard",
            "signature_hash": "sig-9001",
            "front": {
                "title": "Require approval before deleting files",
                "what_it_solves": "Asks user permission before running destructive file deletions.",
                "what_breaks_without_it": "Unconfirmed deletions destroy user files.",
                "when_to_ask_for_it": "When exposing delete or shell tools.",
                "ask_your_agent_prompt": "Add require_approval guard.",
            },
            "back": {
                "technical_summary": "Enforce require_approval before destructive actions.",
                "implementation_rules": ["Require explicit approval before deleting files."],
                "citations": [
                    {"path": "src/guard.py", "lines": "1-3", "commit": head1},
                    {"path": "tests/test_guard.py", "lines": "1-4", "commit": head1},
                ],
                "verify": {"command": "pytest -q", "cases": ["rejects unapproved call"]},
            },
            "provenance": {
                "source_repo": "acme__harvest",
                "source_commit": head1,
                "license": "MIT",
                "xrayed_at": xr["xrayed_at"],
            },
            "score": {"net_score": 11.0},
        }
        repo_dir = self.ws.repos_dir / "acme__harvest"
        from core.cards import load_archive_cards

        existing_cards = load_archive_cards(repo_dir)
        write_archive_cards(repo_dir, existing_cards + [promotable_card])

        kept = self._call("keep_card", {"repo_slug": "acme__harvest", "card_id": promo_id, "export_skill": True})
        self.assertEqual(kept["status"], "ok")
        self.assertIn(promo_id, read_json(repo_dir / "versions.json")["kept_card_ids"])

        # 5. search_library finds the promoted Gold Shelf card
        lib = self._call("search_library", {"query": "ask permission before deleting files", "top_k": 5})
        self.assertGreaterEqual(lib["total_hits"], 1)
        self.assertEqual(lib["results"][0]["card_id"], promo_id)

        # 6. xray_repo_updates after a new commit
        (repo / "src" / "ratelimit.py").write_text(
            "def check_rate_limit(key: str) -> bool:\n"
            "    # WHY: prevent endpoint flooding\n"
            "    return bool(key)\n",
            encoding="utf-8",
        )
        _git(repo, self.env, "add", "-A")
        _git(repo, self.env, "commit", "-q", "-m", "feat: add rate limit guard (#2)")
        head2 = _git(repo, self.env, "rev-parse", "HEAD")

        upd = self._call("xray_repo_updates", {"repo_slug": "acme__harvest", "fetch_remote": False, "top_k": 5})
        self.assertEqual(upd["status"], "ok")
        self.assertEqual(upd["new_commit"], head2)
        self.assertGreaterEqual(upd["new_candidates_count"], 1)

    def test_keep_card_refuses_missing_license(self) -> None:
        slug = "acme__nolicense"
        repo_dir = self.ws.repos_dir / slug
        repo_dir.mkdir(parents=True, exist_ok=True)
        bad_id = card_id_for_signature("sig-nolicense-0001")
        write_archive_cards(
            repo_dir,
            [
                {
                    "schema_version": 1,
                    "card_id": bad_id,
                    "slug": slug,
                    "unit_type": "guard",
                    "front": {"title": "Unlicensed guard"},
                    "back": {
                        "citations": [
                            {"path": "a.py", "lines": "1", "commit": "abc"},
                            {"path": "b.py", "lines": "1", "commit": "abc"},
                        ]
                    },
                    "provenance": {"source_repo": slug, "source_commit": "abc", "license": "missing"},
                }
            ],
        )
        res = self._call("keep_card", {"repo_slug": slug, "card_id": bad_id})
        self.assertEqual(res["status"], "error")
        self.assertEqual(res["error_type"], "LicenseGateError")


if __name__ == "__main__":
    unittest.main()
