"""Tests for tools/check.py, tools/new.py and tools/sync.py.

Run: python -m unittest discover -s tools/tests -t tools
Each test builds a tiny workspace in a temp folder so nothing touches the real one.
"""
from __future__ import annotations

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
    for d in ("docs", "knowledge", "decisions", "agentkit", "studies", "templates", "tools", "config", "clones", "private"):
        src = REAL_ROOT / d
        if src.exists():
            shutil.copytree(src, tmp / d, ignore=shutil.ignore_patterns("__pycache__", "*.local.json", "*.pyc"))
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
        p.write_text("---\ntitle: Orphan\nkind: guide\nstatus: draft\ncreated: 2026-01-01\nupdated: 2026-01-01\n---\n# Orphan\n", encoding="utf-8", newline="\n")
        self.assertEqual(check.check_frontmatter(self.root), [])
        self.assertTrue(any("orphan.md" in m for m in check.check_indexed(self.root)))

    def test_missing_frontmatter_fails(self):
        p = self.root / "knowledge" / "data" / "bare.md"
        p.write_text("# Bare\n", encoding="utf-8", newline="\n")
        self.assertTrue(any("bare.md" in m and "no frontmatter" in m for m in check.check_frontmatter(self.root)))

    def test_bad_kind_and_status_fail(self):
        p = self.root / "knowledge" / "data" / "bad.md"
        p.write_text("---\ntitle: Bad\nkind: essay\nstatus: accepted\ncreated: 2026-1-1\nupdated: 2026-01-01\n---\n", encoding="utf-8", newline="\n")
        msgs = "\n".join(check.check_frontmatter(self.root))
        self.assertIn("kind `essay`", msgs)
        self.assertIn("status `accepted`", msgs)
        self.assertIn("must be YYYY-MM-DD", msgs)

    def test_personal_path_fails(self):
        p = self.root / "docs" / "principles.md"
        p.write_text(p.read_text(encoding="utf-8") + "\nSee /Users/sam/secret/notes.md\n", encoding="utf-8", newline="\n")
        self.assertTrue(any("principles.md" in m for m in check.check_paths(self.root)))

    def test_crlf_fails(self):
        p = self.root / "docs" / "glossary.md"
        p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))
        self.assertTrue(any("glossary.md" in m for m in check.check_line_endings(self.root)))

    def test_reserved_name_outside_root_fails(self):
        (self.root / "agentkit" / "instructions" / "AGENTS.md").write_text("x\n", encoding="utf-8", newline="\n")
        self.assertTrue(check.check_reserved_names(self.root))

    def test_skill_name_must_match_folder(self):
        d = self.root / "agentkit" / "skills" / "my-skill"
        shutil.copytree(self.root / "agentkit" / "skills" / "_template", d)
        msgs = check.check_skills(self.root)
        self.assertTrue(any("folder is 'my-skill'" in m for m in msgs), msgs)
        text = (d / "SKILL.md").read_text(encoding="utf-8").replace("name: skill-name", "name: my-skill", 1)
        (d / "SKILL.md").write_text(text, encoding="utf-8", newline="\n")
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


if __name__ == "__main__":
    unittest.main()
