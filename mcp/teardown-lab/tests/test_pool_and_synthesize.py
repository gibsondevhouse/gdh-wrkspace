"""Unit tests for core/pool.py (hybrid FTS5 + fastembed RRF + cross-repo synthesis)."""
from __future__ import annotations

import json
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from typing import List, Sequence

TD_ROOT = Path(__file__).resolve().parents[1]
if str(TD_ROOT) not in sys.path:
    sys.path.insert(0, str(TD_ROOT))

from core.pool import (  # noqa: E402
    DEFAULT_EMBED_DIM,
    expand_query_tokens,
    is_fastembed_available,
    max_pool_similarity,
    pool_db_path,
    rebuild_pool,
    search_pool,
    synthesize_cross_repo,
)
from core.workspace import Workspace  # noqa: E402


def _make_workspace(root: Path) -> Workspace:
    td_root = root / "projects" / "teardown-lab"
    repos_dir = td_root / "repos"
    clones_dir = root / "clones"
    sandbox_dir = clones_dir / "_sandbox"
    scans_dir = sandbox_dir / "scans"
    mine_dir = sandbox_dir / "mine"
    baselines_dir = sandbox_dir / "baselines"
    for d in (repos_dir, clones_dir, sandbox_dir, scans_dir, mine_dir, baselines_dir):
        d.mkdir(parents=True, exist_ok=True)
    return Workspace(
        td_root=td_root,
        repos_dir=repos_dir,
        clones_dir=clones_dir,
        sandbox_dir=sandbox_dir,
        scans_dir=scans_dir,
        mine_dir=mine_dir,
        baselines_dir=baselines_dir,
        upstream_studies_dir=None,
    )


def _gold_card(
    *,
    card_id: str,
    slug: str,
    unit_type: str,
    title: str,
    what_it_solves: str,
    technical_summary: str,
    source_commit: str = "abc12345",
    xrayed_at: str = "2026-12-10T10:00:00Z",
) -> dict:
    return {
        "card_id": card_id,
        "slug": slug,
        "unit_type": unit_type,
        "source_commit": source_commit,
        "xrayed_at": xrayed_at,
        "front": {
            "title": title,
            "what_it_solves": what_it_solves,
            "what_breaks_without_it": "Users see broken behavior.",
            "when_to_ask_for_it": "When building interactive apps.",
            "ask_your_agent_prompt": f"Apply {title}.",
        },
        "back": {
            "technical_summary": technical_summary,
            "implementation_rules": [technical_summary],
            "verify": ["pytest -q"],
        },
        "provenance": {
            "source_repo": slug,
            "source_commit": source_commit,
            "xrayed_at": xrayed_at,
        },
    }


def _mock_embed_fn(texts: Sequence[str]) -> List[List[float]]:
    """Deterministic 384-dim semantic mock embedding function."""
    vecs: List[List[float]] = []
    for text in texts:
        low = text.lower()
        v = [0.0] * DEFAULT_EMBED_DIM
        if any(w in low for w in ("flicker", "stream", "debounce", "coalesce", "frame", "batch")):
            v[0] = 1.0
        if any(w in low for w in ("permission", "delete", "elicit", "approval", "destructive", "guard")):
            v[1] = 1.0
        if any(w in low for w in ("sqlite", "offline", "history", "session", "persistence", "save")):
            v[2] = 1.0
        if any(w in low for w in ("rate", "spam", "ratelimit", "throttle", "quota")):
            v[3] = 1.0
        if sum(v) == 0.0:
            v[4] = 1.0
        vecs.append(v)
    return vecs


class PoolAndSynthesizeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="td-pool-"))
        self.ws = _make_workspace(self.tmp)

        # Repo 1: Gold Shelf + Back-Archive
        r1_cards = self.ws.repos_dir / "acme__chat" / "cards"
        r1_arch = self.ws.repos_dir / "acme__chat" / "archive"
        r1_cards.mkdir(parents=True)
        r1_arch.mkdir(parents=True)

        (r1_cards / "c-0001.json").write_text(
            json.dumps(
                _gold_card(
                    card_id="c-0001",
                    slug="acme__chat",
                    unit_type="skill",
                    title="Stream chunk frame coalescer",
                    what_it_solves="Keeps streamed UI updates smooth without visual tearing.",
                    technical_summary="Batch token chunks with requestAnimationFrame debounce before DOM commit.",
                )
            ),
            encoding="utf-8",
        )
        (r1_cards / "c-0002.json").write_text(
            json.dumps(
                _gold_card(
                    card_id="c-0002",
                    slug="acme__chat",
                    unit_type="guard",
                    title="PreToolUse destructive approval gate",
                    what_it_solves="Requires human confirmation before irreversible actions.",
                    technical_summary="Enforce elicit approval guard in PreToolUse hook before destructive writes.",
                )
            ),
            encoding="utf-8",
        )
        arch_rows = [
            _gold_card(
                card_id="c-0010",
                slug="acme__chat",
                unit_type="invariant",
                title="Local SQLite session persistence",
                what_it_solves="Keeps conversation state available locally across restarts.",
                technical_summary="Store session turns in local sqlite persistence table.",
            ),
            _gold_card(
                card_id="c-0011",
                slug="acme__chat",
                unit_type="guard",
                title="API ratelimit throttle quota",
                what_it_solves="Prevents runaway request bursts.",
                technical_summary="Enforce per-user ratelimit throttle quota middleware.",
            ),
        ]
        (r1_arch / "cards.jsonl").write_text(
            "\n".join(json.dumps(r) for r in arch_rows) + "\n",
            encoding="utf-8",
        )

        # Repo 2: Gold Shelf + _sandbox/mine fallback (no archive/cards.jsonl)
        r2_cards = self.ws.repos_dir / "beta__agent" / "cards"
        r2_cards.mkdir(parents=True)
        (r2_cards / "c-0001.json").write_text(
            json.dumps(
                _gold_card(
                    card_id="c-0001",
                    slug="beta__agent",
                    unit_type="guard",
                    title="PreToolUse destructive approval gate",
                    what_it_solves="Requires human confirmation before irreversible actions.",
                    technical_summary="Enforce elicit approval guard in PreToolUse hook before destructive writes.",
                )
            ),
            encoding="utf-8",
        )

        r2_mine = self.ws.mine_dir / "beta__agent"
        r2_mine.mkdir(parents=True)
        mine_row = {
            "id": "c-0001",
            "family": "guards",
            "kind": "sandbox_guard",
            "usual_unit_type": "guard",
            "file": "src/sandbox.py",
            "line_start": 10,
            "line_end": 20,
            "symbol": "check_sandbox",
            "signature_hash": "sig_sandbox123",
            "why": "Sandbox path traversal check prevents escaping workspace.",
            "snippet": "if not resolved.is_relative_to(root): raise ValueError()",
            "tokens": ["sandbox", "path", "traversal"],
            "slug": "beta__agent",
            "source_commit": "def67890",
        }
        (r2_mine / "candidates.jsonl").write_text(json.dumps(mine_row) + "\n", encoding="utf-8")

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_atomic_rebuild_and_scopes(self) -> None:
        self.assertIsInstance(is_fastembed_available(), bool)
        summary = rebuild_pool(self.ws, use_embeddings=False)
        self.assertEqual(summary["status"], "ok")
        self.assertEqual(summary["mode"], "fts5_only")
        self.assertEqual(summary["gold_count"], 3)
        self.assertEqual(summary["archive_count"], 3)  # 2 from acme archive + 1 from beta mine fallback

        db_path = pool_db_path(self.ws)
        self.assertTrue(db_path.is_file())
        leftover_tmps = list(db_path.parent.glob("*.sqlite.tmp"))
        self.assertEqual(leftover_tmps, [])

        conn = sqlite3.connect(str(db_path))
        try:
            tables = {
                row[0]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type IN ('table', 'view')"
                ).fetchall()
            }
            for expected in ("meta", "cards_store", "cards_fts", "archive_fts", "embeddings"):
                self.assertIn(expected, tables)
        finally:
            conn.close()

    def test_gold_vs_archive_search_and_readonly_cold_check(self) -> None:
        db_path = pool_db_path(self.ws)
        self.assertFalse(db_path.exists())

        # Cold search_pool is strictly read-only when pool.sqlite is missing
        cold_res = search_pool(
            self.ws,
            "approval destructive",
            scope="gold",
            use_embeddings=False,
        )
        self.assertFalse(db_path.exists())
        self.assertEqual(cold_res["status"], "pool_not_built")
        self.assertEqual(cold_res["results"], [])

        # Explicit rebuild populates pool.sqlite
        rebuild_pool(self.ws, use_embeddings=False)
        gold_res = search_pool(
            self.ws,
            "approval destructive",
            scope="gold",
            use_embeddings=False,
        )
        self.assertTrue(db_path.is_file())
        self.assertEqual(gold_res["mode"], "fts5_only")
        self.assertEqual(gold_res["scope"], "gold")
        self.assertGreaterEqual(len(gold_res["results"]), 1)
        self.assertTrue(all(r["scope"] == "gold" for r in gold_res["results"]))

        arch_res = search_pool(
            self.ws,
            "sandbox path traversal",
            scope="archive",
            slug="beta__agent",
            use_embeddings=False,
        )
        self.assertEqual(len(arch_res["results"]), 1)
        self.assertEqual(arch_res["results"][0]["scope"], "archive")
        self.assertEqual(arch_res["results"][0]["slug"], "beta__agent")

        all_res = search_pool(
            self.ws,
            "sqlite session",
            scope="all",
            unit_type="invariant",
            use_embeddings=False,
        )
        self.assertEqual(len(all_res["results"]), 1)
        self.assertEqual(all_res["results"][0]["card_id"], "c-0010")

    def test_plain_english_query_expansion(self) -> None:
        rebuild_pool(self.ws, use_embeddings=False)
        tokens = expand_query_tokens("stop chat text from flickering")
        for expected in ("stream", "batch", "coalesce", "frame", "debounce"):
            self.assertIn(expected, tokens)

        res = search_pool(
            self.ws,
            "stop chat text from flickering",
            scope="gold",
            use_embeddings=False,
        )
        self.assertGreaterEqual(len(res["results"]), 1)
        self.assertEqual(res["results"][0]["card_id"], "c-0001")
        self.assertEqual(res["results"][0]["slug"], "acme__chat")

        perm_res = search_pool(
            self.ws,
            "ask permission before deleting",
            scope="gold",
            use_embeddings=False,
        )
        self.assertGreaterEqual(len(perm_res["results"]), 1)
        self.assertEqual(perm_res["results"][0]["unit_type"], "guard")

        rate_res = search_pool(
            self.ws,
            "prevent api spam",
            scope="archive",
            use_embeddings=False,
        )
        self.assertGreaterEqual(len(rate_res["results"]), 1)
        self.assertEqual(rate_res["results"][0]["card_id"], "c-0011")

    def test_rrf_fusion_with_deterministic_mock_embed_fn(self) -> None:
        rebuild_res = rebuild_pool(self.ws, use_embeddings=True, embed_fn=_mock_embed_fn)
        self.assertEqual(rebuild_res["mode"], "hybrid")
        self.assertEqual(rebuild_res["embedded_count"], 6)
        self.assertEqual(rebuild_res["dim"], DEFAULT_EMBED_DIM)

        hybrid_res = search_pool(
            self.ws,
            "stop chat text from flickering",
            scope="gold",
            use_embeddings=True,
            embed_fn=_mock_embed_fn,
        )
        self.assertEqual(hybrid_res["mode"], "hybrid")
        self.assertGreaterEqual(len(hybrid_res["results"]), 1)
        top = hybrid_res["results"][0]
        self.assertEqual(top["card_id"], "c-0001")
        self.assertEqual(top["slug"], "acme__chat")
        self.assertIsNotNone(top["fts_rank"])
        self.assertIsNotNone(top["vec_rank"])
        self.assertGreater(top["cosine_sim"], 0.9)
        expected_rrf = round((1.0 / (60 + top["fts_rank"])) + (1.0 / (60 + top["vec_rank"])), 6)
        self.assertEqual(top["rrf_score"], expected_rrf)

        sim_high = max_pool_similarity(self.ws, "coalesce stream frame", embed_fn=_mock_embed_fn)
        self.assertGreater(sim_high, 0.9)

        def _failing_embed(_texts: Sequence[str]) -> List[List[float]]:
            raise RuntimeError("offline")

        pool_db_path(self.ws).unlink(missing_ok=True)
        degraded = rebuild_pool(self.ws, use_embeddings=True, embed_fn=_failing_embed)
        self.assertEqual(degraded["mode"], "fts5_only")

    def test_synthesize_cross_repo_clustering(self) -> None:
        rebuild_pool(self.ws, use_embeddings=True, embed_fn=_mock_embed_fn)
        syn = synthesize_cross_repo(self.ws, min_repos=2, min_sim=0.72, write=True)
        self.assertEqual(syn["status"], "ok")
        self.assertGreaterEqual(syn["cluster_count"], 1)

        prop = syn["proposals"][0]
        self.assertIn("acme__chat", prop["repos"])
        self.assertIn("beta__agent", prop["repos"])
        self.assertEqual(prop["repo_count"], 2)

        written = Path(syn["written_path"])
        self.assertTrue(written.is_file())
        loaded = json.loads(written.read_text(encoding="utf-8"))
        self.assertEqual(loaded["cluster_count"], syn["cluster_count"])


if __name__ == "__main__":
    unittest.main()
