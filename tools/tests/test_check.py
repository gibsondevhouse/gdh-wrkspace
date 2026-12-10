"""Tests for tools/check.py, tools/new.py and tools/sync.py.

Run: python -m unittest discover -s tools/tests -t tools
Each test builds a tiny workspace in a temp folder so nothing touches the real one.
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import check
import new as newtool
import wscommon as ws

REAL_ROOT = Path(__file__).resolve().parents[2]


def fixture_root() -> Path:
    """A copy of the real shell's shipped parts, so tests see the real templates."""
    tmp = Path(tempfile.mkdtemp(prefix="ws-"))
    for d in ("docs", "knowledge", "decisions", "agentkit", "studies", "mcp", "templates", "tools", "config", "clones", "private"):
        src = REAL_ROOT / d
        if src.exists():
            shutil.copytree(
            src,
            tmp / d,
            ignore=shutil.ignore_patterns("__pycache__", ".venv", ".mypy_cache", ".pytest_cache", ".ruff_cache", "*.local.json", "*.pyc"),
        )
    for n in ("README.md", "AGENTS.md", "CLAUDE.md", "INDEX.md", "LICENSE", ".gitattributes", ".gitignore", ".editorconfig"):
        shutil.copy2(REAL_ROOT / n, tmp / n)
    return tmp


class Frontmatter(unittest.TestCase):
    def test_parses_scalars_lists_and_nested(self):
        fm = ws.parse_frontmatter("---\ntitle: A thing\nkind: guide\ntags: [a, b]\nmetadata:\n  created: 2026-01-01\n---\nbody\n")
        self.assertEqual(fm["title"], "A thing")
        self.assertEqual(fm["tags"], ["a", "b"])
        self.assertEqual(fm["metadata.created"], "2026-01-01")

    def test_none_without_fence(self):
        self.assertIsNone(ws.parse_frontmatter("# Just a heading\n"))

    def test_empty_value_is_allowed(self):
        fm = ws.parse_frontmatter("---\nsupersedes:\nstatus: accepted\n---\n")
        self.assertEqual(fm["supersedes"], [])
        self.assertEqual(fm["status"], "accepted")


class Patterns(unittest.TestCase):
    def test_personal_paths_are_caught(self):
        for s in ("/Users/sam/Documents/x", "/home/sam/x", "/Volumes/drive/repo", "C:\\Users\\sam\\x", "C:/Users/sam/x"):
            self.assertTrue(ws.PERSONAL_PATH_RE.search(s), s)

    def test_generic_paths_are_fine(self):
        for s in ("U:\\", "/Volumes/<drive>", "knowledge/security/x.md", "~/.claude/skills", "C:/code/my-app"):
            self.assertFalse(ws.PERSONAL_PATH_RE.search(s), s)

    def test_secret_shapes(self):
        self.assertTrue(ws.SECRET_RE.search("key = AKIA" + "ABCDEFGHIJKLMNOP"))
        self.assertTrue(ws.SECRET_RE.search("-----BEGIN RSA PRIVATE KEY-----"))
        self.assertFalse(ws.SECRET_RE.search("the key lives in .env, never here"))

    def test_slugify(self):
        self.assertEqual(ws.slugify("Web Security: Baseline!"), "web-security-baseline")


class Checks(unittest.TestCase):
    def setUp(self):
        self.root = fixture_root()

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_shell_passes_every_check(self):
        for name, fn in check.CHECKS:
            if name == "tests":
                continue
            self.assertEqual(fn(self.root), [], name)

    def test_unindexed_document_fails(self):
        p = self.root / "knowledge" / "security" / "orphan.md"
        ws.write_text(p, "---\ntitle: Orphan\nkind: guide\nstatus: draft\ncreated: 2026-01-01\nupdated: 2026-01-01\n---\n# Orphan\n")
        self.assertEqual(check.check_frontmatter(self.root), [])
        self.assertTrue(any("orphan.md" in m for m in check.check_indexed(self.root)))

    def test_missing_frontmatter_fails(self):
        p = self.root / "knowledge" / "data" / "bare.md"
        ws.write_text(p, "# Bare\n")
        self.assertTrue(any("bare.md" in m and "no frontmatter" in m for m in check.check_frontmatter(self.root)))

    def test_bad_kind_and_status_fail(self):
        p = self.root / "knowledge" / "data" / "bad.md"
        ws.write_text(p, "---\ntitle: Bad\nkind: essay\nstatus: accepted\ncreated: 2026-1-1\nupdated: 2026-01-01\n---\n")
        msgs = "\n".join(check.check_frontmatter(self.root))
        self.assertIn("kind `essay`", msgs)
        self.assertIn("status `accepted`", msgs)
        self.assertIn("must be YYYY-MM-DD", msgs)

    def test_personal_path_fails(self):
        p = self.root / "docs" / "principles.md"
        ws.write_text(p, p.read_text(encoding="utf-8") + "\nSee /Users/sam/secret/notes.md\n")
        self.assertTrue(any("principles.md" in m for m in check.check_paths(self.root)))

    def test_crlf_fails(self):
        p = self.root / "docs" / "glossary.md"
        p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))
        self.assertTrue(any("glossary.md" in m for m in check.check_line_endings(self.root)))

    def test_reserved_name_outside_root_fails(self):
        ws.write_text(self.root / "agentkit" / "instructions" / "AGENTS.md", "x\n")
        self.assertTrue(check.check_reserved_names(self.root))

    def test_skill_name_must_match_folder(self):
        d = self.root / "agentkit" / "skills" / "my-skill"
        shutil.copytree(self.root / "agentkit" / "skills" / "_template", d)
        msgs = check.check_skills(self.root)
        self.assertTrue(any("folder is 'my-skill'" in m for m in msgs), msgs)
        text = (d / "SKILL.md").read_text(encoding="utf-8").replace("name: skill-name", "name: my-skill", 1)
        ws.write_text(d / "SKILL.md", text)
        self.assertEqual(check.check_skills(self.root), [])

    def test_layout_missing_readme_fails(self):
        os.remove(self.root / "knowledge" / "testing" / "README.md")
        self.assertTrue(any("knowledge/testing/README.md" in m for m in check.check_layout(self.root)))


class NewTool(unittest.TestCase):
    def setUp(self):
        self.root = fixture_root()

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_new_guide_is_indexed_and_passes(self):
        self.assertEqual(newtool.main(["guide", "data", "Zebra test guide", "--root", str(self.root)]), 0)
        p = self.root / "knowledge" / "data" / "zebra-test-guide.md"
        self.assertTrue(p.exists())
        fm = ws.parse_frontmatter(p.read_text(encoding="utf-8"))
        self.assertEqual(fm["title"], "Zebra test guide")
        self.assertEqual(fm["kind"], "guide")
        self.assertIn("(knowledge/data/zebra-test-guide.md)", (self.root / "INDEX.md").read_text(encoding="utf-8"))
        self.assertNotIn("*(nothing yet)*", (self.root / "INDEX.md").read_text(encoding="utf-8").split("### Data")[1].split("###")[0])
        self.assertFalse(any("zebra-test-guide" in m for m in check.check_frontmatter(self.root)))
        self.assertFalse(any("zebra-test-guide" in m for m in check.check_indexed(self.root)))

    def test_new_decision_gets_next_number(self):
        self.assertEqual(newtool.main(["decision", "Try the thing", "--root", str(self.root)]), 0)
        new = sorted((self.root / "decisions").glob("*-try-the-thing.md"))
        self.assertEqual(len(new), 1)
        self.assertFalse(any("try-the-thing" in m for m in check.check_frontmatter(self.root)))
        self.assertFalse(any("try-the-thing" in m for m in check.check_indexed(self.root)))

    def test_new_study_and_skill(self):
        self.assertEqual(newtool.main(["study", "owner__repo", "--root", str(self.root)]), 0)
        self.assertTrue((self.root / "studies" / "owner__repo" / "note.md").exists())
        self.assertFalse(any("owner__repo" in m for m in check.check_indexed(self.root)))
        newtool.main(["skill", "review-change", "--root", str(self.root)])
        self.assertEqual(check.check_skills(self.root), [])

    def test_refuses_to_overwrite(self):
        newtool.main(["guide", "data", "Zebra twice", "--root", str(self.root)])
        self.assertEqual(newtool.main(["guide", "data", "Zebra twice", "--root", str(self.root)]), 2)

    def test_private_overlay(self):
        newtool.main(["private", "--root", str(self.root)])
        self.assertTrue((self.root / "private" / "people" / "identities.json").exists())
        self.assertTrue((self.root / "private" / "xp" / "growth").is_dir())


def private_fixture_root() -> Path:
    """A minimal valid private workspace (`gdh-dev` layout)."""
    tmp = Path(tempfile.mkdtemp(prefix="ws-priv-"))
    for d in ws.PRIVATE_LAYOUT_DIRS:
        (tmp / d).mkdir(parents=True, exist_ok=True)
        ws.write_text(tmp / d / "README.md", f"# {d}/\n")
    for n in ("README.md", "AGENTS.md", "CLAUDE.md", ".gitattributes", ".gitignore", ".editorconfig"):
        ws.write_text(tmp / n, f"# {n}\n")
    ws.write_text(tmp / "people" / "identities.json", '{\n  "version": 1,\n  "handles": {}\n}\n')
    fm_doc = lambda title, kind="reference", status="current": (
        f"---\ntitle: {title}\nkind: {kind}\nstatus: {status}\ncreated: 2026-12-07\nupdated: 2026-12-09\n---\n# {title}\n"
    )
    ws.write_text(
        tmp / "INDEX.md",
        "# Private index\n\n"
        "- [People index](people/INDEX.md)\n"
        "- [Projects index](projects/INDEX.md)\n"
        "- [Profile](xp/profile.md)\n"
        "- [Machine](config/tool-inventory-box.md)\n",
    )
    ws.write_text(tmp / "people" / "INDEX.md", fm_doc("People index") + "\n- [sam](sam/profile.md)\n")
    (tmp / "people" / "sam" / "snapshots").mkdir(parents=True)
    ws.write_text(tmp / "people" / "sam" / "profile.md", fm_doc("sam"))
    ws.write_text(
        tmp / "people" / "sam" / "snapshots" / "2026-12-05.md",
        "---\nhandle: sam\nkind: dev\nfirst_seen: 2026-12-05\nlast_updated: 2026-12-05\nrubric_version: 0.2.0\n---\n# sam\n",
    )
    ws.write_text(
        tmp / "projects" / "INDEX.md",
        fm_doc("Projects index")
        + "\n- [Brief](demo/brief.md)\n"
        + "- [ADR 0001](demo/decisions/0001-demo.md)\n"
        + "- [Audit](demo/audits/gate.md)\n",
    )
    (tmp / "projects" / "demo" / "decisions").mkdir(parents=True)
    (tmp / "projects" / "demo" / "audits").mkdir(parents=True)
    (tmp / "projects" / "demo" / "skills" / "demo-skill").mkdir(parents=True)
    ws.write_text(tmp / "projects" / "demo" / "brief.md", fm_doc("demo"))
    ws.write_text(tmp / "projects" / "demo" / "instructions.md", "# Demo rules\n")
    ws.write_text(tmp / "projects" / "demo" / "decisions" / "0001-demo.md", fm_doc("Demo ADR", kind="decision", status="accepted"))
    ws.write_text(tmp / "projects" / "demo" / "audits" / "gate.md", fm_doc("Gate", kind="audit"))
    ws.write_text(
        tmp / "projects" / "demo" / "skills" / "demo-skill" / "SKILL.md",
        '---\nname: demo-skill\ndescription: "Demo skill."\n---\n# Demo\n',
    )
    ws.write_text(tmp / "xp" / "profile.md", fm_doc("My profile"))
    ws.write_text(tmp / "config" / "tool-inventory-box.md", fm_doc("Tool inventory: box"))
    return tmp


class PrivateChecks(unittest.TestCase):
    def setUp(self):
        self.proot = private_fixture_root()

    def tearDown(self):
        shutil.rmtree(self.proot, ignore_errors=True)

    def test_valid_private_workspace_passes(self):
        for name, fn in check.PRIVATE_CHECKS:
            self.assertEqual(fn(self.proot), [], name)
        self.assertEqual(check.main(["--private", "--private-root", str(self.proot)]), 0)

    def test_unindexed_private_doc_fails(self):
        ws.write_text(
            self.proot / "projects" / "demo" / "notes.md",
            "---\ntitle: Notes\nkind: reference\nstatus: current\ncreated: 2026-12-09\nupdated: 2026-12-09\n---\n# Notes\n",
        )
        self.assertEqual(check.check_private_frontmatter(self.proot), [])
        self.assertTrue(any("projects/demo/notes.md" in m for m in check.check_private_indexed(self.proot)))

    def test_missing_private_frontmatter_fails(self):
        ws.write_text(self.proot / "xp" / "inventory.md", "# Bare inventory\n")
        self.assertTrue(any("xp/inventory.md" in m for m in check.check_private_frontmatter(self.proot)))

    def test_reserved_name_and_nested_git_fail(self):
        ws.write_text(self.proot / "projects" / "demo" / "AGENTS.md", "# wrong name\n")
        self.assertTrue(any("AGENTS.md" in m for m in check.check_private_reserved_names(self.proot)))
        (self.proot / "projects" / "demo" / ".git").mkdir()
        self.assertTrue(any("nested .git" in m for m in check.check_private_git(self.proot)))

    def test_broken_private_skill_and_secret_fail(self):
        ws.write_text(
            self.proot / "projects" / "demo" / "skills" / "demo-skill" / "SKILL.md",
            '---\nname: wrong-name\ndescription: "Mismatch."\n---\n',
        )
        self.assertTrue(any("demo-skill" in m for m in check.check_private_skills(self.proot)))
        ws.write_text(self.proot / "drafts" / "leak.txt", "token = AKIA" + "ABCDEFGHIJKLMNOP\n")
        self.assertTrue(any("drafts/leak.txt" in m for m in check.check_private_secrets(self.proot)))

    def test_sharded_project_repos_index_and_skills(self):
        fm_doc = lambda title, kind="reference", status="current": (
            f"---\ntitle: {title}\nkind: {kind}\nstatus: {status}\ncreated: 2026-12-07\nupdated: 2026-12-09\n---\n# {title}\n"
        )
        proj_idx = self.proot / "projects" / "INDEX.md"
        ws.write_text(proj_idx, proj_idx.read_text(encoding="utf-8") + "- [Demo repos](demo/repos/INDEX.md)\n")
        repos_dir = self.proot / "projects" / "demo" / "repos"
        repo_dir = repos_dir / "acme__app"
        (repo_dir / "skills" / "s1").mkdir(parents=True)
        (repo_dir / "agents").mkdir(parents=True)
        ws.write_text(repos_dir / "INDEX.md", fm_doc("Demo repos"))
        ws.write_text(repo_dir / "teardown.md", fm_doc("acme__app teardown"))
        ws.write_text(
            repo_dir / "skills" / "s1" / "SKILL.md",
            '---\nname: s1\ndescription: "Repo skill."\n---\n# s1\n',
        )
        ws.write_text(
            repo_dir / "agents" / "a1.md",
            '---\nname: a1\ndescription: "Repo agent."\ntools: Read\nmodel: inherit\n---\n# a1\n',
        )
        self.assertEqual(check.check_private_frontmatter(self.proot), [])
        self.assertEqual(check.check_private_skills(self.proot), [])
        self.assertTrue(
            any("projects/demo/repos/acme__app/teardown.md" in m for m in check.check_private_indexed(self.proot))
        )
        ws.write_text(
            repos_dir / "INDEX.md",
            fm_doc("Demo repos") + "\n- [acme__app](acme__app/teardown.md)\n",
        )
        self.assertEqual(check.check_private_indexed(self.proot), [])
        ws.write_text(
            repo_dir / "skills" / "s1" / "SKILL.md",
            '---\nname: wrong-name\ndescription: "Repo skill."\n---\n# s1\n',
        )
        self.assertTrue(any("s1" in m for m in check.check_private_skills(self.proot)))

    def test_private_agents_enforces_teardown_lab_and_least_privilege(self):
        pr_agent = self.proot / "projects" / "program-review" / "agents" / "rp-sme.md"
        pr_agent.parent.mkdir(parents=True)
        ws.write_text(pr_agent, "---\nname: rp-sme\ndescription: Program SME\n---\n# SME\n")
        self.assertEqual(check.check_private_agents(self.proot), [])

        td_agent = self.proot / "projects" / "teardown-lab" / "agents" / "my-auditor.md"
        td_agent.parent.mkdir(parents=True)
        ws.write_text(td_agent, "---\nname: my-auditor\ndescription: Audits things\ntools: Read, Edit\nmodel: inherit\n---\n")
        errs = check.check_private_agents(self.proot)
        self.assertTrue(any("read-only role" in e for e in errs), errs)
        self.assertTrue(any("## What you are given" in e for e in errs), errs)

        ws.write_text(
            td_agent,
            "---\nname: my-auditor\ndescription: Audits things\ntools: Read, Grep\nmodel: inherit\n---\n"
            "## What you are given\nx\n## What to do\ny\n## Limits\nz\n## What to return\nw\n",
        )
        self.assertEqual(check.check_private_agents(self.proot), [])

        gen_agent = self.proot / "projects" / "teardown-lab" / "repos" / "acme__app" / "agents" / "app-reviewer.md"
        gen_agent.parent.mkdir(parents=True)
        ws.write_text(
            gen_agent,
            "---\nname: app-reviewer\ndescription: Reviews app\ntools: Read\nmodel: inherit\n---\n"
            "## What you are given\nx\n## What to do\ny\n## Limits\nz\n## What to return\nw\n",
        )
        errs = check.check_private_agents(self.proot)
        self.assertTrue(any("source_repo" in e for e in errs), errs)
        ws.write_text(
            gen_agent,
            "---\nname: app-reviewer\ndescription: Reviews app\ntools: Read\nmodel: inherit\n"
            "metadata:\n  source_repo: acme/app\n  source_commit: abcdef1\n---\n"
            "## What you are given\nx\n## What to do\ny\n## Limits\nz\n## What to return\nw\n",
        )
        self.assertEqual(check.check_private_agents(self.proot), [])

    def test_private_teardown_lab_clones_and_substance(self):
        td = self.proot / "projects" / "teardown-lab"
        (td / "repos" / "acme__app").mkdir(parents=True)
        (self.proot / "clones" / "staging" / "acme__app" / "node_modules").mkdir(parents=True)
        (self.proot / "clones" / "active-teardown" / "acme__app" / "node_modules").mkdir(parents=True)
        (self.proot / "clones" / "foo__bar" / ".git").mkdir(parents=True)
        ws.write_text(self.proot / "clones" / "_MANIFEST.md", "# old\n")

        errs = "\n".join(check.check_private_teardown_lab(self.proot))
        self.assertIn("_MANIFEST.md", errs)
        self.assertIn("root clone", errs)
        self.assertIn("clones/staging/acme__app", errs)
        self.assertIn("clones/active-teardown/acme__app", errs)

        shutil.rmtree(self.proot / "clones" / "staging" / "acme__app" / "node_modules")
        shutil.rmtree(self.proot / "clones" / "foo__bar")
        os.remove(self.proot / "clones" / "_MANIFEST.md")

        baseline = self.proot / "clones" / "_sandbox" / "baselines" / "active-teardown--acme__app.json"
        baseline.parent.mkdir(parents=True)
        ws.write_text(baseline, "{}\n")
        b_sha = "a" * 64
        ws.write_text(
            td / "repos" / "acme__app" / "evidence.json",
            json.dumps({
                "schema_version": 1,
                "slug": "acme__app",
                "install": {"baseline_sha256": b_sha},
            }) + "\n",
        )
        ws.write_text(
            td / "repos" / "acme__app" / "run.json",
            json.dumps({
                "schema_version": 1,
                "slug": "acme__app",
                "source_commit": "abcdef123",
                "status": "completed",
                "fired_lenses": ["testing-qa-dissect"],
                "selected_phases": ["A", "B", "C:testing-qa-dissect", "D"],
                "skipped_phases": [],
                "phases": {
                    "A": {"status": "done"},
                    "B": {"status": "done"},
                    "C:testing-qa-dissect": {"status": "done", "playbook": "playbook/testing.md"},
                    "D": {"status": "done"},
                },
            }) + "\n",
        )
        (td / "repos" / "acme__app" / "playbook").mkdir(parents=True)
        ws.write_text(
            td / "repos" / "acme__app" / "playbook" / "testing.md",
            "---\ntitle: Testing\nkind: reference\nstatus: current\ncreated: 2026-12-10\nupdated: 2026-12-10\n---\n"
            "Uses vitest (`vitest.config.ts:1`) and fixtures (`tests/setup.ts:10`).\n",
        )
        ws.write_text(
            td / "repos" / "acme__app" / "install.md",
            "---\ntitle: Install\nkind: reference\nstatus: current\ncreated: 2026-12-10\nupdated: 2026-12-10\n"
            "source_repo: acme/app\nsource_commit: abcdef123\n---\n"
            f"Baseline `{b_sha[:12]}`. Command `pnpm install` exit 0. Tracked: none. Untracked: node_modules/.\n",
        )
        ws.write_text(
            td / "repos" / "acme__app" / "plan.md",
            "---\ntitle: Plan\nkind: reference\nstatus: current\ncreated: 2026-12-10\nupdated: 2026-12-10\n"
            "source_repo: acme/app\nsource_commit: abcdef123\n---\n"
            "## Selectable phases\n| Phase | Est |\n|---|---|\n| B | ~3k tokens, 2 turns |\n\n## Skip list\n- lockfiles\n",
        )
        ws.write_text(
            td / "repos" / "acme__app" / "teardown.md",
            "---\ntitle: Teardown\nkind: study\nstatus: current\ncreated: 2026-12-10\nupdated: 2026-12-10\n"
            "source_repo: acme/app\nsource_commit: abcdef123\n---\n"
            "See [install.md](install.md) and [playbook/testing.md](playbook/testing.md).\n"
            "Rulebook (`AGENTS.md:1`), Checks (`package.json:10`), Proof of done (`AGENTS.md:5`), "
            "Skills (`a.ts:1`), Memory (`b.ts:2`), The loop (`ci.yml:3`).\n\n"
            "## Extraction candidates\n- None warranted.\n",
        )
        self.assertEqual(check.check_private_teardown_lab(self.proot), [])

        # Negative checks: missing install.md link and missing Extraction candidates fail.
        ws.write_text(
            td / "repos" / "acme__app" / "teardown.md",
            "---\ntitle: Teardown\nkind: study\nstatus: current\ncreated: 2026-12-10\nupdated: 2026-12-10\n"
            "source_repo: acme/app\nsource_commit: abcdef123\n---\n"
            "Rulebook (`AGENTS.md:1`), Checks (`package.json:10`), Proof of done (`AGENTS.md:5`), "
            "Skills (`a.ts:1`), Memory (`b.ts:2`), The loop (`ci.yml:3`).\n",
        )
        errs = "\n".join(check.check_private_teardown_lab(self.proot))
        self.assertIn("install.md", errs)
        self.assertIn("Extraction candidates", errs)
        self.assertIn("playbook/testing.md", errs)

        # Negative check: missing run.json on non-legacy slug fails.
        os.remove(td / "repos" / "acme__app" / "run.json")
        errs = "\n".join(check.check_private_teardown_lab(self.proot))
        self.assertIn("run.json", errs)

    def test_private_teardown_lab_target_only_and_settings_path_fail(self):
        td = self.proot / "projects" / "teardown-lab"
        (td / "skills" / "s1").mkdir(parents=True)
        ws.write_text(
            td / "skills" / "s1" / "SKILL.md",
            '---\nname: s1\ndescription: "S. USE FOR: a. DO NOT USE FOR: b."\n---\n## Gotchas\n- x\n## Verify\n- y\n',
        )
        ws.write_text(
            td / "destinations.json",
            json.dumps({"skills": [".agents/skills", ".claude/skills"], "hooks": [".claude/hooks"], "settings": [".claude"]}),
        )
        (td / "hooks").mkdir(parents=True)
        ws.write_text(td / "hooks" / "guard_install.py", "# hook\n")
        (td / "settings").mkdir(parents=True)
        ws.write_text(td / "settings" / "settings.json", '{"command": "python3 .claude/hooks/guard_install.py"}\n')

        clones = self.proot / "clones"
        ws.write_text(td / "instructions.md", "# rules\n")
        ws.write_text(clones / "AGENTS.md", "# rules\n")
        for d in (".agents/skills/s1", ".claude/skills/s1"):
            (clones / d).mkdir(parents=True)
            ws.write_text(clones / d / "SKILL.md", (td / "skills" / "s1" / "SKILL.md").read_text(encoding="utf-8"))
        (clones / ".claude" / "hooks").mkdir(parents=True)
        ws.write_text(clones / ".claude" / "hooks" / "guard_install.py", "# hook\n")
        ws.write_text(clones / ".claude" / "settings.json", '{"command": "python3 .claude/hooks/guard_install.py"}\n')
        self.assertEqual(check.check_private_teardown_lab(self.proot), [])

        # Rogue target_only skill in secondary .claude/skills/ fails.
        (clones / ".claude" / "skills" / "rogue").mkdir(parents=True)
        ws.write_text(clones / ".claude" / "skills" / "rogue" / "SKILL.md", "---\nname: rogue\ndescription: x\n---\n")
        errs = "\n".join(check.check_private_teardown_lab(self.proot))
        self.assertIn("target_only", errs)
        self.assertIn("rogue", errs)

    def test_commands_and_templates_are_agent_files(self):
        td = self.proot / "projects" / "teardown-lab"
        (td / "commands").mkdir(parents=True, exist_ok=True)
        (td / "templates").mkdir(parents=True, exist_ok=True)
        ws.write_text(td / "commands" / "mine.md", "# /mine\n")
        ws.write_text(td / "templates" / "guard.md", "# Guard template\n")
        self.assertTrue(ws.is_agent_file(self.proot, td / "commands" / "mine.md"))
        self.assertTrue(ws.is_agent_file(self.proot, td / "templates" / "guard.md"))
        self.assertEqual(check.check_private_frontmatter(self.proot), [])
        self.assertEqual(check.check_private_indexed(self.proot), [])


if __name__ == "__main__":
    unittest.main()
