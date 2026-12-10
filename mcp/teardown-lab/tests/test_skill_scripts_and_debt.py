"""Tests for skill scripts (TD-08) and tech-debt regressions (TD-01, TD-02, TD-04, TD-05, TD-09)."""
from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

TD_ROOT = Path(__file__).resolve().parents[1]
if str(TD_ROOT) not in sys.path:
    sys.path.insert(0, str(TD_ROOT))

import core.scan_lib as scan_lib  # noqa: E402
from core.mcp_handlers import handle_search_library  # noqa: E402
from core.plugin_sync import (  # noqa: E402
    PLUGIN_SYNC_PAIRS,
    check_plugin_parity,
    sync_plugin_bundle,
)
from core.pool import rebuild_pool  # noqa: E402
from core.schema import card_id_for_signature  # noqa: E402
from core.workspace import Workspace, read_json, write_json  # noqa: E402

SKILLS_DIR = TD_ROOT / "skills"
for _script_dir in (
    SKILLS_DIR / "graduate-upstream" / "scripts",
    SKILLS_DIR / "clone-intake" / "scripts",
    SKILLS_DIR / "extract-skill-agent" / "scripts",
    SKILLS_DIR / "dissect-repo" / "scripts",
    SKILLS_DIR / "teardown-plan" / "scripts",
):
    if str(_script_dir) not in sys.path:
        sys.path.insert(0, str(_script_dir))

import gh_facts  # noqa: E402
import graduate  # noqa: E402
import lab_clone  # noqa: E402
import pre_scan  # noqa: E402
import validate_agent  # noqa: E402


def _git_env() -> dict:
    return {
        **os.environ,
        "GIT_AUTHOR_NAME": "Dev",
        "GIT_AUTHOR_EMAIL": "dev@example.com",
        "GIT_COMMITTER_NAME": "Dev",
        "GIT_COMMITTER_EMAIL": "dev@example.com",
    }


def _git(repo: Path, env: dict, *args: str) -> str:
    res = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )
    return res.stdout.strip()


def _make_mock_wrkspace(root: Path) -> Path:
    ws_root = root / "gdh-wrkspace"
    tools_dir = ws_root / "tools"
    tools_dir.mkdir(parents=True, exist_ok=True)
    (tools_dir / "wscommon.py").write_text(
        "import re\n"
        "PERSONAL_PATH_RE = re.compile(r'(?:/Users/[A-Za-z0-9._-]+/|/home/[A-Za-z0-9._-]+/|/Volumes/[A-Za-z0-9._-]+/)')\n"
        "SECRET_RE = re.compile(r'(?:ghp_[A-Za-z0-9]{30,}|sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16})')\n",
        encoding="utf-8",
    )
    (tools_dir / "validate.py").write_text(
        "from pathlib import Path\n"
        "def check_skill(path, house=False, generated=False):\n"
        "    p = Path(path) / 'SKILL.md'\n"
        "    if not p.is_file():\n"
        "        return [f'{path}: missing SKILL.md'], []\n"
        "    return [], []\n",
        encoding="utf-8",
    )
    (ws_root / "agentkit" / "skills").mkdir(parents=True, exist_ok=True)
    (ws_root / "studies").mkdir(parents=True, exist_ok=True)
    return ws_root


class GraduateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="td-grad-test-"))
        self.ws_root = _make_mock_wrkspace(self.tmp)
        for mod in ("validate", "wscommon"):
            sys.modules.pop(mod, None)

    def tearDown(self) -> None:
        tools_str = str(self.ws_root / "tools")
        if tools_str in sys.path:
            sys.path.remove(tools_str)
        for mod in ("validate", "wscommon"):
            sys.modules.pop(mod, None)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _make_skill(self, name: str, body: str = "Clean skill instructions.\n") -> Path:
        skill_dir = self.tmp / "src" / name
        skill_dir.mkdir(parents=True, exist_ok=True)
        (skill_dir / "SKILL.md").write_text(
            f"---\nname: {name}\ndescription: Test skill\n---\n\n{body}",
            encoding="utf-8",
        )
        return skill_dir

    def _make_study_note(self, body: str = "Clean study note.\n") -> Path:
        note = self.tmp / "src" / "teardown.md"
        note.parent.mkdir(parents=True, exist_ok=True)
        note.write_text(f"# Study\n\n{body}", encoding="utf-8")
        return note

    def test_dry_run_and_apply_skill_and_study_note(self) -> None:
        skill_dir = self._make_skill("clean-helper")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = graduate.main([
                "promote",
                "--source", str(skill_dir),
                "--target-kind", "agentkit-skill",
                "--workspace", str(self.ws_root),
                "--json",
            ])
        self.assertEqual(rc, 0)
        dry_report = json.loads(buf.getvalue())
        self.assertTrue(dry_report["ok"])
        self.assertFalse(dry_report["applied"])
        target_skill = self.ws_root / "agentkit" / "skills" / "clean-helper"
        self.assertFalse(target_skill.exists())

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = graduate.main([
                "promote",
                "--source", str(skill_dir),
                "--target-kind", "agentkit-skill",
                "--workspace", str(self.ws_root),
                "--apply",
                "--json",
            ])
        self.assertEqual(rc, 0)
        apply_report = json.loads(buf.getvalue())
        self.assertTrue(apply_report["ok"])
        self.assertTrue(apply_report["applied"])
        self.assertTrue((target_skill / "SKILL.md").is_file())

        note_file = self._make_study_note()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = graduate.main([
                "promote",
                "--source", str(note_file),
                "--target-kind", "study-note",
                "--repo", "acme__demo",
                "--workspace", str(self.ws_root),
                "--apply",
                "--json",
            ])
        self.assertEqual(rc, 0)
        note_report = json.loads(buf.getvalue())
        self.assertTrue(note_report["ok"])
        self.assertTrue(note_report["applied"])
        self.assertTrue((self.ws_root / "studies" / "acme__demo" / "note.md").is_file())

    def test_collision_rejection(self) -> None:
        skill_dir = self._make_skill("dup-skill")
        existing = self.ws_root / "agentkit" / "skills" / "dup-skill"
        existing.mkdir(parents=True, exist_ok=True)
        (existing / "SKILL.md").write_text("---\nname: dup-skill\n---\n", encoding="utf-8")

        report = graduate.run_checks(
            ws_root=self.ws_root,
            source=skill_dir,
            target_kind="agentkit-skill",
            repo=None,
            name_override=None,
            force=False,
        )
        self.assertFalse(report["ok"])
        self.assertTrue(any("collision:" in err for err in report["errors"]))

    def test_privacy_rejections(self) -> None:
        personal_dir = self._make_skill("leak-path", body="Read /Users/" + "alice/private/file.txt\n")
        rep_path = graduate.run_checks(
            ws_root=self.ws_root,
            source=personal_dir,
            target_kind="agentkit-skill",
            repo=None,
            name_override=None,
            force=False,
        )
        self.assertFalse(rep_path["ok"])
        self.assertTrue(any("personal absolute path" in err for err in rep_path["errors"]))

        secret_token = "ghp_" + "A" * 36
        secret_dir = self._make_skill("leak-secret", body=f"Token: {secret_token}\n")
        rep_sec = graduate.run_checks(
            ws_root=self.ws_root,
            source=secret_dir,
            target_kind="agentkit-skill",
            repo=None,
            name_override=None,
            force=False,
        )
        self.assertFalse(rep_sec["ok"])
        self.assertTrue(any("secret-shaped token" in err for err in rep_sec["errors"]))

        people_dir = self._make_skill("leak-people", body="See people/" + "bob/profile.md\n")
        rep_ppl = graduate.run_checks(
            ws_root=self.ws_root,
            source=people_dir,
            target_kind="agentkit-skill",
            repo=None,
            name_override=None,
            force=False,
        )
        self.assertFalse(rep_ppl["ok"])
        self.assertTrue(any("private people/ reference" in err for err in rep_ppl["errors"]))


class LabCloneTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="td-clone-test-"))
        self.env = _git_env()
        self.clones_root = self.tmp / "clones"
        for stage in ("staging", "active-teardown", "contributing", "_sandbox"):
            (self.clones_root / stage).mkdir(parents=True, exist_ok=True)
        self.repos_dir = self.tmp / "projects" / "teardown-lab" / "repos"
        self.repos_dir.mkdir(parents=True, exist_ok=True)

        # Create bare remote repo from a seed checkout
        self.bare = self.tmp / "remotes" / "acme-demo.git"
        self.bare.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "init", "--bare", "-q", str(self.bare)], check=True, env=self.env)

        seed = self.tmp / "seed"
        seed.mkdir(parents=True, exist_ok=True)
        _git(seed, self.env, "init", "-q")
        (seed / "README.md").write_text("# Demo\n", encoding="utf-8")
        _git(seed, self.env, "add", "README.md")
        _git(seed, self.env, "commit", "-q", "-m", "init")
        _git(seed, self.env, "remote", "add", "origin", str(self.bare))
        _git(seed, self.env, "push", "-q", "origin", "HEAD")

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_clone_list_move_and_prune(self) -> None:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = lab_clone.main([
                "--clones-root", str(self.clones_root),
                "clone", f"file://{self.bare}",
                "--name", "acme__demo",
            ])
        self.assertEqual(rc, 0)
        cloned = self.clones_root / "staging" / "acme__demo"
        self.assertTrue((cloned / ".git").exists())

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = lab_clone.main(["--clones-root", str(self.clones_root), "list", "--json"])
        self.assertEqual(rc, 0)
        items = json.loads(buf.getvalue())
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["slug"], "acme__demo")
        self.assertEqual(items[0]["stage"], "staging")

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = lab_clone.main([
                "--clones-root", str(self.clones_root),
                "move", "acme__demo", "staging", "active-teardown",
            ])
        self.assertEqual(rc, 0)
        active_repo = self.clones_root / "active-teardown" / "acme__demo"
        self.assertTrue((active_repo / ".git").exists())
        self.assertFalse(cloned.exists())

        # Create untracked node_modules and repos/<slug> so prune writes evidence.json
        nm_pkg = active_repo / "node_modules" / "pkg"
        nm_pkg.mkdir(parents=True, exist_ok=True)
        (nm_pkg / "index.js").write_text("module.exports = 1;\n", encoding="utf-8")
        (self.repos_dir / "acme__demo").mkdir(parents=True, exist_ok=True)

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = lab_clone.main([
                "--clones-root", str(self.clones_root),
                "prune", "acme__demo",
                "--stage", "active-teardown",
            ])
        self.assertEqual(rc, 0)
        prune_out = json.loads(buf.getvalue())
        self.assertIn("node_modules", prune_out["pruned_dirs"])
        self.assertFalse((active_repo / "node_modules").exists())

        ev_path = self.repos_dir / "acme__demo" / "evidence.json"
        self.assertTrue(ev_path.is_file())
        ev = read_json(ev_path)
        self.assertIn("prune", ev)
        self.assertIn("node_modules", ev["prune"]["pruned_dirs"])


class ValidateAgentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="td-agent-test-"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _write_agent(self, filename: str, content: str) -> Path:
        p = self.tmp / filename
        p.write_text(content, encoding="utf-8")
        return p

    def test_valid_readonly_agent_passes(self) -> None:
        p = self._write_agent(
            "code-auditor.md",
            "---\n"
            "name: code-auditor\n"
            "description: Read-only security auditor.\n"
            "tools: [Read, Grep, Glob]\n"
            "model: sonnet\n"
            "---\n\n"
            "## What you are given\nPaths.\n\n"
            "## What to do\nInspect.\n\n"
            "## Limits\nRead-only.\n\n"
            "## What to return\nFindings.\n",
        )
        self.assertEqual(validate_agent.validate_agent_file(p), [])

    def test_readonly_agent_with_bash_fails(self) -> None:
        p = self._write_agent(
            "code-auditor.md",
            "---\n"
            "name: code-auditor\n"
            "description: Read-only security auditor.\n"
            "tools: [Read, Bash]\n"
            "model: sonnet\n"
            "---\n\n"
            "## What you are given\nPaths.\n\n"
            "## What to do\nInspect.\n\n"
            "## Limits\nRead-only.\n\n"
            "## What to return\nFindings.\n",
        )
        errs = validate_agent.validate_agent_file(p)
        self.assertTrue(any("read-only role" in e for e in errs), errs)

    def test_missing_section_fails(self) -> None:
        p = self._write_agent(
            "code-auditor.md",
            "---\n"
            "name: code-auditor\n"
            "description: Read-only security auditor.\n"
            "tools: [Read, Grep]\n"
            "model: sonnet\n"
            "---\n\n"
            "## What you are given\nPaths.\n\n"
            "## What to do\nInspect.\n\n"
            "## What to return\nFindings.\n",
        )
        errs = validate_agent.validate_agent_file(p)
        self.assertTrue(any("## Limits" in e for e in errs), errs)


class GhFactsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="td-gh-test-"))
        self.env = _git_env()

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_resolve_nwo_prefers_upstream_over_origin(self) -> None:
        repo = self.tmp / "fork"
        repo.mkdir(parents=True, exist_ok=True)
        _git(repo, self.env, "init", "-q")
        _git(repo, self.env, "remote", "add", "origin", "https://github.com/myfork/demo.git")
        self.assertEqual(gh_facts.resolve_nwo(repo, None), "myfork/demo")

        _git(repo, self.env, "remote", "add", "upstream", "git@github.com:upstream-org/demo.git")
        self.assertEqual(gh_facts.resolve_nwo(repo, None), "upstream-org/demo")

    def test_mocked_gh_json_parsing(self) -> None:
        repo = self.tmp / "repo"
        repo.mkdir(parents=True, exist_ok=True)
        _git(repo, self.env, "init", "-q")
        _git(repo, self.env, "remote", "add", "origin", "https://github.com/acme/demo.git")

        pr_payload = [
            {"number": 1, "title": "Merged PR", "mergedAt": "2026-01-01T00:00:00Z", "closedAt": "2026-01-01T00:00:00Z"},
            {"number": 2, "title": "Rejected PR", "mergedAt": None, "closedAt": "2026-01-02T00:00:00Z"},
        ]
        comment_payload = [
            {
                "path": "src/app.py",
                "line": 42,
                "html_url": "https://github.com/acme/demo/pull/1#discussion_r1",
                "body": "Please add a guard here.\r\nThanks!",
            }
        ]

        def fake_run_gh(*args: str):
            if args[0] == "pr":
                return pr_payload
            return comment_payload

        buf = io.StringIO()
        with (
            patch.object(gh_facts.shutil, "which", return_value="/usr/local/bin/gh"),
            patch.object(gh_facts, "run_gh", side_effect=fake_run_gh),
            contextlib.redirect_stdout(buf),
        ):
            rc = gh_facts.main([str(repo)])
        self.assertEqual(rc, 0)
        out = json.loads(buf.getvalue())
        self.assertEqual(out["repo"], "acme/demo")
        self.assertEqual([p["number"] for p in out["merged_prs"]], [1])
        self.assertEqual([p["number"] for p in out["closed_unmerged_prs"]], [2])
        self.assertEqual(len(out["review_comments"]), 1)
        self.assertEqual(out["review_comments"][0]["path"], "src/app.py")
        self.assertEqual(out["review_comments"][0]["line"], 42)
        self.assertEqual(out["review_comments"][0]["excerpt"], "Please add a guard here.\nThanks!")

    def test_missing_gh_exits_nonzero(self) -> None:
        repo = self.tmp / "repo-nogh"
        repo.mkdir(parents=True, exist_ok=True)
        buf = io.StringIO()
        with (
            patch.object(gh_facts.shutil, "which", return_value=None),
            contextlib.redirect_stdout(buf),
        ):
            rc = gh_facts.main([str(repo)])
        self.assertEqual(rc, 1)
        self.assertEqual(json.loads(buf.getvalue()), {"error": "gh CLI not installed"})


class DebtRegressionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="td-debt-test-"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_td01_pre_scan_delegates_to_core_scan_lib(self) -> None:
        self.assertIs(pre_scan.build_triggers, scan_lib.build_triggers)

    def test_td02_plugin_parity_and_sync_heal(self) -> None:
        repo_parity = check_plugin_parity(TD_ROOT)
        self.assertTrue(repo_parity["ok"], repo_parity)

        tmp_td = self.tmp / "td-copy"
        for src_rel, dst_rel in PLUGIN_SYNC_PAIRS:
            src_file = tmp_td / src_rel
            dst_file = tmp_td / dst_rel
            src_file.parent.mkdir(parents=True, exist_ok=True)
            dst_file.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(TD_ROOT / src_rel, src_file)
            shutil.copy2(TD_ROOT / dst_rel, dst_file)

        self.assertTrue(check_plugin_parity(tmp_td)["ok"])

        # Introduce drift in plugin/ copy
        drifted_dst = tmp_td / PLUGIN_SYNC_PAIRS[0][1]
        drifted_dst.write_text("# drifted\n", encoding="utf-8")
        drift_report = check_plugin_parity(tmp_td)
        self.assertFalse(drift_report["ok"])
        self.assertIn(PLUGIN_SYNC_PAIRS[0][1], drift_report["drifted"])

        sync_res = sync_plugin_bundle(tmp_td)
        self.assertTrue(sync_res["ok"])
        self.assertIn(PLUGIN_SYNC_PAIRS[0][1], sync_res["copied"])
        self.assertTrue(check_plugin_parity(tmp_td)["ok"])

    def test_td04_isolated_wheel_writes_evidence_outside_repo(self) -> None:
        uv_bin = shutil.which("uv")
        if not uv_bin:
            self.skipTest("uv not available in PATH")

        dist_dir = self.tmp / "dist"
        subprocess.run(
            [uv_bin, "build", "--wheel", "--out-dir", str(dist_dir)],
            cwd=str(TD_ROOT),
            check=True,
            capture_output=True,
            text=True,
        )
        wheels = list(dist_dir.glob("teardown_lab-*.whl"))
        self.assertTrue(wheels, f"no wheel built in {dist_dir}")

        venv_dir = self.tmp / "ext-venv"
        subprocess.run(
            [uv_bin, "venv", str(venv_dir)],
            cwd=str(self.tmp),
            check=True,
            capture_output=True,
            text=True,
        )
        venv_python = venv_dir / "bin" / "python"
        subprocess.run(
            [uv_bin, "pip", "install", "--python", str(venv_python), "--no-deps", str(wheels[0])],
            cwd=str(self.tmp),
            check=True,
            capture_output=True,
            text=True,
        )

        repos_dir = self.tmp / "isolated-repos"
        scan_dir = self.tmp / "isolated-scan"
        scan_dir.mkdir(parents=True, exist_ok=True)
        (scan_dir / "token_map.json").write_text('{"files": 3}\n', encoding="utf-8")

        script = (
            "from pathlib import Path\n"
            "from core.run_state import record_scan_evidence\n"
            f"out = record_scan_evidence(Path({str(repos_dir)!r}), 'acme__wheel', Path({str(scan_dir)!r}), 'abc1234')\n"
            "print(out)\n"
        )
        res = subprocess.run(
            [str(venv_python), "-c", script],
            cwd=str(self.tmp),
            check=True,
            capture_output=True,
            text=True,
        )
        ev_path = repos_dir / "acme__wheel" / "evidence.json"
        self.assertTrue(ev_path.is_file(), res.stdout)
        ev = read_json(ev_path)
        self.assertEqual(ev["slug"], "acme__wheel")
        self.assertIn("token_map.json", ev["scans"]["files"])

    def test_td05_td09_search_library_pagination_over_40_cards(self) -> None:
        repos_dir = self.tmp / "projects" / "teardown-lab" / "repos"
        clones_dir = self.tmp / "clones"
        sandbox_dir = clones_dir / "_sandbox"
        scans_dir = sandbox_dir / "scans"
        mine_dir = sandbox_dir / "mine"
        baselines_dir = sandbox_dir / "baselines"
        for d in (repos_dir, clones_dir, sandbox_dir, scans_dir, mine_dir, baselines_dir):
            d.mkdir(parents=True, exist_ok=True)

        ws = Workspace(
            td_root=TD_ROOT,
            repos_dir=repos_dir,
            clones_dir=clones_dir,
            sandbox_dir=sandbox_dir,
            scans_dir=scans_dir,
            mine_dir=mine_dir,
            baselines_dir=baselines_dir,
            upstream_studies_dir=None,
        )

        cards_dir = repos_dir / "acme__pool40" / "cards"
        cards_dir.mkdir(parents=True, exist_ok=True)
        for idx in range(40):
            sig = f"acme__pool40|invariant|rule_{idx}"
            card = {
                "card_id": card_id_for_signature(sig),
                "slug": "acme__pool40",
                "unit_type": "invariant",
                "source_commit": "deadbeef1234",
                "xrayed_at": "2026-12-10T00:00:00Z",
                "judged": True,
                "front": {
                    "title": f"Pagination guard invariant {idx}",
                    "what_it_solves": f"Ensures pagination offset handling works for item {idx}.",
                    "what_breaks_without_it": "Offset truncation.",
                    "when_to_ask_for_it": "When implementing search pagination.",
                    "ask_your_agent_prompt": "Apply pagination guard.",
                },
                "back": {
                    "technical_summary": "Pagination test card.",
                    "implementation_rules": [f"Preserve total_hits for pagination item {idx}."],
                    "citations": [{"path": f"src/mod_{idx}.py", "line_start": 1, "line_end": 5}],
                    "verify": {"command": "pytest", "cases": []},
                },
                "score": {"net_score": round(10.0 - idx * 0.1, 2)},
                "provenance": {"source_repo": "acme__pool40", "source_commit": "deadbeef1234"},
            }
            write_json(cards_dir / f"{card['card_id']}.json", card)

        rebuild_pool(ws, use_embeddings=False)

        res = handle_search_library(
            ws,
            "pagination guard",
            top_k=5,
            scope="gold",
            offset=30,
            compact=True,
        )
        self.assertEqual(res["status"], "ok", res)
        self.assertEqual(res["total_hits"], 40)
        self.assertEqual(res["offset"], 30)
        self.assertEqual(len(res["results"]), 5)


if __name__ == "__main__":
    unittest.main()
