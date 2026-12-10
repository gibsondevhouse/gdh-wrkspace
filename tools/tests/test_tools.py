"""Tests for tools/validate.py, tools/sync.py, tools/clone.py and tools/git_facts.py.

Run: python -m unittest discover -s tools/tests -t tools
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import clone
import git_facts
import sync
import validate
import wscommon as ws

GOOD = 'Does a thing. USE FOR: doing the thing. DO NOT USE FOR: other things (use other-skill).'
BODY = "# Title\n\n## Steps\n\n1. Do it.\n\n## Gotchas\n\n- None.\n\n## Verify\n\n- It worked.\n"


def write_skill(root: Path, folder: str, front: str, body: str = BODY) -> Path:
    d = root / folder
    d.mkdir(parents=True, exist_ok=True)
    ws.write_text(d / "SKILL.md", f"---\n{front}\n---\n\n{body}")
    return d


class Frontmatter(unittest.TestCase):
    def test_quoted_values_and_nested_metadata(self):
        fields, n = validate.read_frontmatter('---\nname: my-skill\ndescription: "Has: a colon"\nmetadata:\n  source_repo: "a/b"\n---\n# Body\n')
        self.assertEqual(fields["description"], "Has: a colon")
        self.assertEqual(fields["metadata"], {"source_repo": "a/b"})
        self.assertEqual(n, 1)

    def test_block_text_folds(self):
        fields, _ = validate.read_frontmatter("---\nname: x\ndescription: >\n  first line\n  second line\n---\n")
        self.assertEqual(fields["description"], "first line second line")

    def test_rejects_missing_fence(self):
        with self.assertRaises(ValueError):
            validate.read_frontmatter("# Just a heading\n")


class CheckSkill(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="ws-skill-"))

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_good_skill_passes_house_rules(self):
        d = write_skill(self.root, "my-skill", f'name: my-skill\ndescription: "{GOOD}"')
        self.assertEqual(validate.check_skill(d, house=True), ([], []))

    def test_name_must_match_folder(self):
        d = write_skill(self.root, "my-skill", f'name: other\ndescription: "{GOOD}"')
        errors, _ = validate.check_skill(d)
        self.assertTrue(any("folder is 'my-skill'" in e for e in errors))

    def test_house_rules_are_warnings_for_adopted_skills_and_errors_for_ours(self):
        d = write_skill(self.root, "s", 'name: s\ndescription: "Does a thing."', body="# T\n\n## Steps\n")
        errors, warnings = validate.check_skill(d, house=False)
        self.assertEqual(errors, [])
        self.assertTrue(any("DO NOT USE FOR" in w for w in warnings))
        self.assertTrue(any("Gotchas" in w for w in warnings))
        errors, _ = validate.check_skill(d, house=True)
        self.assertTrue(any("DO NOT USE FOR" in e for e in errors))

    def test_generated_skill_needs_metadata(self):
        d = write_skill(self.root, "g", f'name: g\ndescription: "{GOOD}"')
        errors, _ = validate.check_skill(d, house=True, generated=True)
        self.assertEqual(len([e for e in errors if "metadata." in e]), 3)

    def test_unknown_field_and_long_description(self):
        d = write_skill(self.root, "u", f'name: u\ndescription: "{GOOD}"\ncolour: blue')
        errors, _ = validate.check_skill(d, house=True)
        self.assertTrue(any("'colour'" in e for e in errors))
        d = write_skill(self.root, "l", f'name: l\ndescription: "{"x" * 1100}"')
        errors, _ = validate.check_skill(d)
        self.assertTrue(any("1100 characters" in e for e in errors))


class Sync(unittest.TestCase):
    """A throwaway workspace with one general skill and one project suite."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="ws-sync-"))
        self.private = Path(tempfile.mkdtemp(prefix="ws-private-"))
        self.home = Path(tempfile.mkdtemp(prefix="ws-home-"))
        self.project = self.root / "work" / "my-app"
        self.project.mkdir(parents=True)
        (self.root / "config").mkdir()
        write_skill(self.root / "agentkit", "skills/general-thing", f'name: general-thing\ndescription: "{GOOD}"')
        suite = self.private / "projects" / "my-app"
        write_skill(suite, "skills/do-thing", f'name: do-thing\ndescription: "{GOOD}"')
        ws.write_text(suite / "instructions.md", "# rules\n")
        os.environ["WORKSPACE_HOSTNAME"] = "test-box"
        settings = {"version": 2, "machines": {"test-box": {
            "private_root": self.private.as_posix(),
            "skill_targets": [(self.home / "skills").as_posix()],
            "projects": {"my-app": self.project.as_posix()},
        }}}
        ws.write_text(self.root / "config" / "settings.local.json", json.dumps(settings))

    def tearDown(self):
        os.environ.pop("WORKSPACE_HOSTNAME", None)
        for d in (self.root, self.private, self.home):
            shutil.rmtree(d, ignore_errors=True)

    def test_suites_are_general_plus_private_projects(self):
        self.assertEqual(sync.suite_names(self.root), ["general", "my-app"])

    def test_general_push_uses_configured_targets(self):
        self.assertEqual(sync.main(["--root", str(self.root), "push", "general", "--apply"]), 0)
        self.assertTrue((self.home / "skills" / "general-thing" / "SKILL.md").exists())

    def test_project_push_installs_instructions_and_claude_stub(self):
        self.assertEqual(sync.main(["--root", str(self.root), "push", "my-app"]), 0)
        self.assertFalse((self.project / "AGENTS.md").exists(), "dry run writes nothing")
        self.assertEqual(sync.main(["--root", str(self.root), "push", "my-app", "--apply"]), 0)
        self.assertEqual((self.project / "AGENTS.md").read_text(encoding="utf-8"), "# rules\n")
        self.assertEqual((self.project / "CLAUDE.md").read_text(encoding="utf-8"), "@AGENTS.md\n")
        self.assertTrue((self.project / ".agents" / "skills" / "do-thing" / "SKILL.md").exists())
        self.assertTrue((self.project / ".claude" / "skills" / "do-thing" / "SKILL.md").exists())

    def test_push_refuses_a_broken_skill(self):
        write_skill(self.private / "projects" / "my-app", "skills/bad", 'name: Bad\ndescription: "x"')
        self.assertEqual(sync.main(["--root", str(self.root), "push", "my-app", "--apply"]), 1)
        self.assertFalse((self.project / "AGENTS.md").exists())

    def test_pull_takes_only_newer_installed_copies(self):
        sync.main(["--root", str(self.root), "push", "my-app", "--apply"])
        src = self.private / "projects" / "my-app" / "skills" / "do-thing" / "SKILL.md"
        installed = self.project / ".agents" / "skills" / "do-thing" / "SKILL.md"
        ws.write_text(installed, src.read_text(encoding="utf-8") + "edited\n")
        older, newer = src.stat().st_mtime - 100, src.stat().st_mtime + 100
        os.utime(installed, (older, older))
        todo, skipped, _ = sync.pull_plan(sync.compare(sync.get_suite(self.root, "my-app"))[0])
        self.assertEqual(todo, [])
        self.assertEqual([e.dst for e in skipped], [installed])
        os.utime(installed, (newer, newer))
        sync.main(["--root", str(self.root), "pull", "my-app", "--apply"])
        self.assertIn("edited", src.read_text(encoding="utf-8"))

    def test_import_adopts_a_skill_folder(self):
        outside = write_skill(Path(tempfile.mkdtemp(prefix="ws-out-")), "adopted", f'name: adopted\ndescription: "{GOOD}"')
        self.assertEqual(sync.main(["--root", str(self.root), "import", "general", str(outside), "--apply"]), 0)
        self.assertTrue((self.root / "agentkit" / "skills" / "adopted" / "SKILL.md").exists())
        shutil.rmtree(outside.parent, ignore_errors=True)

    def test_line_ending_differences_are_not_changes(self):
        a, b = self.root / "a.md", self.root / "b.md"
        a.write_bytes(b"one\r\ntwo\r\n")
        b.write_bytes(b"one\ntwo\n")
        self.assertTrue(sync.same_content(a, b))

    def test_hooks_settings_sync_and_secondary_target_only(self):
        suite = self.private / "projects" / "my-app"
        ws.write_text(
            suite / "destinations.json",
            json.dumps({
                "skills": [".agents/skills", ".claude/skills"],
                "agents": [".claude/agents"],
                "hooks": [".claude/hooks"],
                "settings": [".claude"],
            }),
        )
        (suite / "hooks").mkdir(parents=True, exist_ok=True)
        ws.write_text(suite / "hooks" / "guard.py", "#!/usr/bin/env python3\n")
        ws.write_text(suite / "hooks" / "guard.md", "# Doc only\n")
        (suite / "settings").mkdir(parents=True, exist_ok=True)
        ws.write_text(suite / "settings" / "settings.json", '{"hooks": {}}\n')

        self.assertEqual(sync.main(["--root", str(self.root), "push", "my-app", "--apply"]), 0)
        self.assertTrue((self.project / ".claude" / "hooks" / "guard.py").is_file())
        self.assertFalse((self.project / ".claude" / "hooks" / "guard.md").exists())
        self.assertTrue((self.project / ".claude" / "settings.json").is_file())

        # Local runtime settings.local.json must be ignored; rogue skill in secondary dir must be target_only.
        ws.write_text(self.project / ".claude" / "settings.local.json", "{}\n")
        rogue = self.project / ".claude" / "skills" / "rogue-skill"
        rogue.mkdir(parents=True)
        ws.write_text(rogue / "SKILL.md", f'---\nname: rogue-skill\ndescription: "{GOOD}"\n---\n# R\n')

        entries, notes = sync.compare(sync.get_suite(self.root, "my-app"))
        states = {e.key: e.state for e in entries}
        self.assertNotIn("settings/settings.local.json", states)
        self.assertEqual(states.get("skills/rogue-skill/SKILL.md"), "target_only")
        self.assertFalse(any("hooks are installed by hand" in n for n in notes))

        # Personal path in settings.json blocks push.
        ws.write_text(suite / "settings" / "settings.json", '{"cmd": "/Users/sam/hook.py"}\n')
        self.assertEqual(sync.main(["--root", str(self.root), "push", "my-app", "--apply"]), 1)

    def test_check_agent_rejects_bash_on_readonly_roles(self):
        agent = self.root / "agentkit" / "agents" / "repo-cartographer.md"
        agent.parent.mkdir(parents=True, exist_ok=True)
        ws.write_text(
            agent,
            "---\nname: repo-cartographer\ndescription: Maps repo\ntools: Read, Grep, Glob, Bash\nmodel: inherit\n---\n"
            "## What you are given\nx\n## What to do\ny\n## Limits\nz\n## What to return\nw\n",
        )
        errs = validate.check_agent(agent, require_tools_model_sections=True)
        self.assertTrue(any("read-only role" in e and "Bash" in e for e in errs), errs)


class Clone(unittest.TestCase):
    def test_slug_from_urls(self):
        for url in ("https://github.com/Owner/Repo.git", "https://github.com/Owner/Repo", "git@github.com:Owner/Repo.git", "Owner/Repo"):
            self.assertEqual(clone.slug_of(url), "owner__repo", url)

    def test_rejects_garbage(self):
        with self.assertRaises(ValueError):
            clone.slug_of("not a url")

    def test_clone_url_expands_shorthand(self):
        self.assertEqual(clone.clone_url("o/r"), "https://github.com/o/r")
        self.assertEqual(clone.clone_url("https://x/o/r"), "https://x/o/r")


class GitFacts(unittest.TestCase):
    def setUp(self):
        self.repo = Path(tempfile.mkdtemp(prefix="ws-git-"))
        env = {**os.environ, "GIT_AUTHOR_NAME": "Sam Dev", "GIT_AUTHOR_EMAIL": "sam@example.com",
               "GIT_COMMITTER_NAME": "Sam Dev", "GIT_COMMITTER_EMAIL": "sam@example.com"}
        run = lambda *a: subprocess.run(["git", "-C", str(self.repo), *a], check=True, capture_output=True, env=env)
        run("init", "-q")
        (self.repo / "src").mkdir()
        (self.repo / "src" / "a.py").write_text("x = 1\n", encoding="utf-8")
        run("add", "-A")
        run("commit", "-q", "-m", "first")
        (self.repo / "src" / "b.py").write_text("y = 2\n", encoding="utf-8")
        run("add", "-A")
        run("commit", "-q", "-m", "second")

    def tearDown(self):
        shutil.rmtree(self.repo, ignore_errors=True)

    def test_counts_authors_and_paths(self):
        f = git_facts.facts(self.repo)
        self.assertEqual(f["commits"], 2)
        self.assertEqual(f["merges"], 0)
        self.assertEqual(len(f["authors"]), 1)
        self.assertEqual(f["authors"][0]["commits"], 2)
        self.assertEqual(f["authors"][0]["top_paths"], ["src"])
        self.assertIn("sam@example.com", f["unmatched"])

    def test_identities_match_a_handle(self):
        f = git_facts.facts(self.repo, identities={"sam@example.com": "samdev"})
        self.assertEqual(f["authors"][0]["handle"], "samdev")
        self.assertEqual(f["unmatched"], [])


if __name__ == "__main__":
    unittest.main()
