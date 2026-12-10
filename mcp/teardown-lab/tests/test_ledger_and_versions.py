"""Unit tests for core/ledger.py and core/versions.py."""
from __future__ import annotations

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

from core.ledger import (  # noqa: E402
    append_or_upsert_ledger,
    build_ledger_from_candidates,
    count_independent_citations,
    load_ledger,
    verify_ledger_citations,
)
from core.mine import mine_repository  # noqa: E402
from core.versions import (  # noqa: E402
    load_versions,
    mark_card_dismissed,
    mark_card_kept,
    mine_delta,
    record_xray_snapshot,
)
from core.workspace import LEGACY_SLUGS, resolve_workspace  # noqa: E402


def _git(repo: Path, env: dict, *args: str) -> str:
    res = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )
    return res.stdout.strip()


class LedgerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="td-ledger-"))
        self.repo_dir = self.tmp / "repos" / "acme__demo"
        self.repo_dir.mkdir(parents=True)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_ledger_requires_two_independent_citations(self) -> None:
        ok, _ = verify_ledger_citations([])
        self.assertFalse(ok)
        self.assertEqual(count_independent_citations([]), 0)

        ok, _ = verify_ledger_citations([{"path": "src/a.py", "lines": "10-12"}])
        self.assertFalse(ok)

        # Duplicate identical pair -> 1
        dup = [
            {"path": "src/a.py", "lines": "10-12"},
            {"path": "src/a.py", "lines": "10-12"},
        ]
        self.assertEqual(count_independent_citations(dup), 1)
        ok, _ = verify_ledger_citations(dup)
        self.assertFalse(ok)

        # Too close (<5 lines apart) -> 1
        close = [
            {"path": "src/a.py", "lines": "10-12"},
            {"path": "src/a.py", "lines": "15-18"},
        ]
        self.assertEqual(count_independent_citations(close), 1)

        # >=5 lines apart on same file and same/no commit -> 1 (unified same-file rule)
        far = [
            {"path": "src/a.py", "lines": "10-12"},
            {"path": "src/a.py", "lines": "17-20"},
        ]
        self.assertEqual(count_independent_citations(far), 1)
        ok, _ = verify_ledger_citations(far)
        self.assertFalse(ok)

        # Distinct paths -> 2
        diff_files = [
            {"path": "src/a.py", "lines": "10-12"},
            {"path": "tests/test_a.py", "lines": "10-12"},
        ]
        ok, _ = verify_ledger_citations(diff_files)
        self.assertTrue(ok)

        # Distinct non-empty commits -> 2
        diff_commits = [
            {"path": "src/a.py", "lines": "10-12", "commit": "1111aaaa"},
            {"path": "src/a.py", "lines": "10-12", "commit": "2222bbbb"},
        ]
        ok, _ = verify_ledger_citations(diff_commits)
        self.assertTrue(ok)

    def test_build_and_upsert_ledger(self) -> None:
        candidates = [
            {
                "id": "c-0001",
                "family": "rules",
                "file": "AGENTS.md",
                "line_start": 4,
                "line_end": 4,
                "why": "Must run pytest before merge",
                "signature_hash": "sig_1111111111111111",
                "enforcement": {
                    "status": "enforced",
                    "evidence": [{"kind": "ci", "path": ".github/workflows/ci.yml", "line": 8}],
                },
                "provenance": {
                    "blame_sha": "deadbeef1234",
                    "related_commits": [{"sha": "cafebabe5678", "date": "2026-01-01", "subject": "fix"}],
                },
            },
            {
                "id": "c-0002",
                "family": "guards",
                "file": "src/auth.py",
                "line_start": 10,
                "line_end": 14,
                "why": "Require explicit approval",
                "signature_hash": "sig_2222222222222222",
                "peer_locations": ["src/admin.py:42"],
            },
        ]
        entries = build_ledger_from_candidates("acme__demo", "abc123456789", candidates)
        self.assertEqual([e["id"] for e in entries], ["L-0001", "L-0002"])
        self.assertGreaterEqual(count_independent_citations(entries[0]["citations"]), 2)
        self.assertGreaterEqual(count_independent_citations(entries[1]["citations"]), 2)

        path = append_or_upsert_ledger(self.repo_dir, entries)
        self.assertTrue(path.is_file())
        raw = path.read_bytes()
        self.assertNotIn(b"\r\n", raw)

        # Upsert L-0001 with updated claim
        updated = dict(entries[0])
        updated["claim"] = "Updated claim"
        append_or_upsert_ledger(self.repo_dir, [updated])
        loaded = load_ledger(self.repo_dir)
        self.assertEqual(len(loaded), 2)
        self.assertEqual(loaded[0]["claim"], "Updated claim")


class VersionsAndDeltaTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="td-vers-"))
        self.clones = self.tmp / "clones"
        (self.clones / "active-teardown").mkdir(parents=True)
        (self.clones / "_sandbox" / "scans").mkdir(parents=True)
        self.repos_dir = self.tmp / "projects" / "teardown-lab" / "repos"
        self.repos_dir.mkdir(parents=True)

        self.slug = "acme__delta"
        self.repo = self.clones / "active-teardown" / self.slug
        self.repo.mkdir(parents=True)
        self.env = {
            **os.environ,
            "GIT_AUTHOR_NAME": "Dev",
            "GIT_AUTHOR_EMAIL": "dev@example.com",
            "GIT_COMMITTER_NAME": "Dev",
            "GIT_COMMITTER_EMAIL": "dev@example.com",
        }
        _git(self.repo, self.env, "init", "-q")
        (self.repo / "LICENSE").write_text(
            "MIT License\n\nPermission is hereby granted, free of charge.\n",
            encoding="utf-8",
        )
        (self.repo / "AGENTS.md").write_text(
            "# Rules\n- Always run `pytest` before committing.\n",
            encoding="utf-8",
        )
        (self.repo / "src").mkdir()
        (self.repo / "src" / "app.py").write_text(
            "def _elicit_approval(user_id: str) -> bool:\n"
            "    return bool(user_id)\n",
            encoding="utf-8",
        )
        _git(self.repo, self.env, "add", "-A")
        _git(self.repo, self.env, "commit", "-q", "-m", "commit 1")
        self.commit_1 = _git(self.repo, self.env, "rev-parse", "HEAD")

        self.ws = resolve_workspace(self.tmp)
        self.repo_dir = self.ws.repos_dir / self.slug
        self.repo_dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_versions_history_and_delta_engine(self) -> None:
        # 1. Full mine + initial snapshot
        full_res = mine_repository(self.ws, self.slug)
        cand_path = self.ws.mine_dir / self.slug / "candidates.jsonl"
        cands_1 = [
            json.loads(line)
            for line in cand_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        v1 = record_xray_snapshot(
            self.repo_dir,
            self.slug,
            source_commit=full_res["source_commit"],
            mode="full",
            candidates=cands_1,
        )
        self.assertEqual(v1["latest_commit"], self.commit_1)
        self.assertEqual(v1["xray_history"][0]["xray_id"], "xray-0001")

        # Mark kept & dismissed cards; ensure preserved across delta
        mark_card_kept(self.repo_dir, self.slug, "card-acme__delta-0001")
        mark_card_dismissed(self.repo_dir, self.slug, "card-acme__delta-0002")

        # 2. Same-commit delta is a no-op
        noop = mine_delta(self.ws, self.slug)
        self.assertEqual(noop["status"], "up_to_date")
        self.assertEqual(noop["changed_files"], 0)
        self.assertEqual(noop["new_candidates"], [])
        self.assertEqual(len(load_versions(self.repo_dir, self.slug)["xray_history"]), 1)

        # 3. Commit 2 adds a new guard file while leaving src/app.py untouched
        (self.repo / "src" / "guards.py").write_text(
            "def authorize_destructive_action(role: str) -> bool:\n"
            "    return role == 'admin'\n",
            encoding="utf-8",
        )
        _git(self.repo, self.env, "add", "-A")
        _git(self.repo, self.env, "commit", "-q", "-m", "commit 2: add guard")
        commit_2 = _git(self.repo, self.env, "rev-parse", "HEAD")

        # Dry-run delta does not mutate versions.json or write delta file
        dry = mine_delta(self.ws, self.slug, dry_run=True)
        self.assertEqual(dry["status"], "ok")
        self.assertEqual(dry["changed_files"], 1)
        self.assertIsNone(dry["delta_file"])
        self.assertEqual(load_versions(self.repo_dir, self.slug)["latest_commit"], self.commit_1)

        # Real delta
        delta = mine_delta(self.ws, self.slug)
        self.assertEqual(delta["status"], "ok")
        self.assertEqual(delta["old_commit"], self.commit_1)
        self.assertEqual(delta["new_commit"], commit_2)
        self.assertEqual(delta["changed_files"], 1)
        self.assertEqual(delta["xray_id"], "xray-0002")
        self.assertTrue(Path(delta["delta_file"]).is_file())

        new_files = {c["file"] for c in delta["new_candidates"]}
        self.assertIn("src/guards.py", new_files)
        self.assertNotIn("src/app.py", new_files)

        v2 = load_versions(self.repo_dir, self.slug)
        self.assertEqual(v2["latest_commit"], commit_2)
        self.assertEqual(len(v2["xray_history"]), 2)
        self.assertEqual(v2["xray_history"][1]["base_commit"], self.commit_1)
        self.assertEqual(v2["xray_history"][1]["mode"], "delta")
        self.assertEqual(v2["kept_card_ids"], ["card-acme__delta-0001"])
        self.assertEqual(v2["dismissed_card_ids"], ["card-acme__delta-0002"])
        for c in delta["new_candidates"]:
            self.assertIn(c["signature_hash"], v2["seen_signatures"])

    def test_legacy_slug_without_versions_json(self) -> None:
        legacy_slug = sorted(LEGACY_SLUGS)[0]
        legacy_repo = self.clones / "active-teardown" / legacy_slug
        legacy_repo.mkdir(parents=True)
        _git(legacy_repo, self.env, "init", "-q")
        (legacy_repo / "a.py").write_text("x = 1\n", encoding="utf-8")
        _git(legacy_repo, self.env, "add", "-A")
        _git(legacy_repo, self.env, "commit", "-q", "-m", "c1")
        c1 = _git(legacy_repo, self.env, "rev-parse", "HEAD")

        (legacy_repo / "b.py").write_text("def require_auth():\n    return True\n", encoding="utf-8")
        _git(legacy_repo, self.env, "add", "-A")
        _git(legacy_repo, self.env, "commit", "-q", "-m", "c2")

        res = mine_delta(self.ws, legacy_slug, old_commit=c1)
        self.assertEqual(res["status"], "ok")
        self.assertFalse((self.ws.repos_dir / legacy_slug / "versions.json").is_file())


if __name__ == "__main__":
    unittest.main()
