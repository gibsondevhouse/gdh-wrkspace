#!/usr/bin/env python3
"""Scaffold a file from its template, fill the frontmatter, add the index line.

    python tools/new.py guide security "Web security baseline"
    python tools/new.py runbook frontend "Deploy a SvelteKit app"
    python tools/new.py decision "Skills are installed, never symlinked"
    python tools/new.py study owner__repo
    python tools/new.py skill my-skill
    python tools/new.py private            # create the private/ overlay folders

Kinds for knowledge/: guide, standard, checklist, runbook, reference.
Nothing is overwritten. Standard library only.
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wscommon as ws  # noqa: E402

KNOWLEDGE_KINDS = ("guide", "standard", "checklist", "runbook", "reference")


def fill(text: str, **values: str) -> str:
    for k, v in values.items():
        text = re.sub(rf"^{k}:.*$", f"{k}: {v}", text, count=1, flags=re.MULTILINE)
    return text


def add_index_line(root: Path, section_marker: str, line: str) -> None:
    """Insert `line` at the end of the INDEX.md section whose heading contains
    `section_marker` (for example `(knowledge/security/)`). Replaces a
    `*(nothing yet)*` placeholder when present."""
    index = root / "INDEX.md"
    lines = index.read_text(encoding="utf-8").split("\n")
    start = next((i for i, l in enumerate(lines) if l.startswith("#") and section_marker in l.replace("`", "")), None)
    if start is None:
        raise SystemExit(f"INDEX.md has no heading containing `{section_marker}`; add one")
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("#")), len(lines))
    body = lines[start + 1:end]
    if any("*(nothing yet)*" in l for l in body):
        body = [l for l in body if "*(nothing yet)*" not in l]
    # Insert after the last non-empty line of the section, keeping one blank line before the next heading.
    while body and body[-1].strip() == "":
        body.pop()
    body.append(line)
    body.append("")
    lines[start + 1:end] = body
    index.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def write_from_template(root: Path, template: Path, dest: Path, **values: str) -> None:
    if dest.exists():
        raise SystemExit(f"{ws.rel(root, dest)} already exists; nothing written")
    dest.parent.mkdir(parents=True, exist_ok=True)
    text = template.read_text(encoding="utf-8")
    text = fill(text, **values)
    title = values.get("title")
    if title:
        text = text.replace("<Title>", title, 1)
    dest.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote  {ws.rel(root, dest)}")


def new_knowledge(root: Path, kind: str, topic: str, title: str) -> None:
    if topic not in ws.TOPICS:
        raise SystemExit(f"topic must be one of: {', '.join(ws.TOPICS)}")
    slug = ws.slugify(title)
    dest = root / "knowledge" / topic / f"{slug}.md"
    d = ws.today()
    write_from_template(root, root / "templates" / f"{kind}.md", dest, title=title, created=d, updated=d, status="draft")
    add_index_line(root, f"(knowledge/{topic}/)", f"- [{title}]({ws.rel(root, dest)}) — <one sentence on what it is for>")
    print(f"indexed {ws.rel(root, dest)}")


def next_decision_number(root: Path) -> int:
    nums = [int(m.group(1)) for p in (root / "decisions").glob("*.md") if (m := re.match(r"^(\d{4})-", p.name))]
    return (max(nums) if nums else 0) + 1


def new_decision(root: Path, title: str) -> None:
    n = next_decision_number(root)
    slug = ws.slugify(title)
    dest = root / "decisions" / f"{n:04d}-{slug}.md"
    d = ws.today()
    text = (root / "decisions" / "TEMPLATE.md").read_text(encoding="utf-8")
    text = fill(text, title=title, created=d, updated=d, status="proposed")
    text = text.replace("<The decision, as one sentence>", title)
    dest.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote  {ws.rel(root, dest)}")
    add_index_line(root, "(decisions/)", f"- [{n:04d} — {title}]({ws.rel(root, dest)})")
    print(f"indexed {ws.rel(root, dest)}")


def new_study(root: Path, slug: str) -> None:
    if "__" not in slug or slug != slug.lower():
        raise SystemExit("a study is named <owner>__<repo>, lowercase")
    owner, repo = slug.split("__", 1)
    dest = root / "studies" / slug / "note.md"
    d = ws.today()
    write_from_template(root, root / "templates" / "study.md", dest, created=d, updated=d, title=f"{owner}/{repo}")
    text = dest.read_text(encoding="utf-8").replace("<owner/repo>", f"{owner}/{repo}")
    text = text.replace("https://github.com/<owner>/<repo>", f"https://github.com/{owner}/{repo}")
    dest.write_text(text, encoding="utf-8", newline="\n")
    add_index_line(root, "(studies/)", f"- [{owner}/{repo}]({ws.rel(root, dest)}) — <one sentence>")
    print(f"indexed {ws.rel(root, dest)}")
    print(f"clone it to clones/{slug}/ and record the commit in source_commit")


def new_skill(root: Path, name: str) -> None:
    if not ws.SKILL_NAME_RE.match(name):
        raise SystemExit("a skill name is 1-64 chars of lowercase letters, digits and hyphens")
    dest = root / "agentkit" / "skills" / name
    if dest.exists():
        raise SystemExit(f"{ws.rel(root, dest)} already exists")
    shutil.copytree(root / "agentkit" / "skills" / "_template", dest)
    skill = dest / "SKILL.md"
    text = skill.read_text(encoding="utf-8")
    d = ws.today()
    text = fill(text, name=name)
    text = text.replace("YYYY-MM-DD", d).replace("# Skill name", f"# {name}")
    skill.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote  {ws.rel(root, skill)}")
    print("list it in agentkit/skills/README.md or INDEX.md when it is ready")


def new_private(root: Path) -> None:
    for d in ("people/teams", "projects", "xp/snapshots", "xp/growth", "config", "scratch"):
        (root / "private" / d).mkdir(parents=True, exist_ok=True)
    index = root / "private" / "INDEX.md"
    if not index.exists():
        index.write_text(
            "# Private index\n\nEvery private document, linked. Same rule as the public index.\n\n"
            "## People\n\n## Projects\n\n## XP\n\n## Config\n",
            encoding="utf-8", newline="\n",
        )
    ident = root / "private" / "people" / "identities.json"
    if not ident.exists():
        ident.write_text('{\n  "version": 1,\n  "handles": {}\n}\n', encoding="utf-8", newline="\n")
    print("private/ overlay is in place (git ignores it)")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", help="guide|standard|checklist|runbook|reference|decision|study|skill|private")
    ap.add_argument("args", nargs="*")
    ap.add_argument("--root", type=Path, default=ws.ROOT, help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    root = a.root.resolve()
    k = a.kind
    try:
        if k in KNOWLEDGE_KINDS:
            if len(a.args) != 2:
                raise SystemExit(f'usage: new.py {k} <topic> "<Title>"')
            new_knowledge(root, k, a.args[0], a.args[1])
        elif k == "decision":
            if len(a.args) != 1:
                raise SystemExit('usage: new.py decision "<Title>"')
            new_decision(root, a.args[0])
        elif k == "study":
            if len(a.args) != 1:
                raise SystemExit("usage: new.py study <owner>__<repo>")
            new_study(root, a.args[0])
        elif k == "skill":
            if len(a.args) != 1:
                raise SystemExit("usage: new.py skill <name>")
            new_skill(root, a.args[0])
        elif k == "private":
            new_private(root)
        else:
            raise SystemExit(f"unknown kind `{k}`")
    except SystemExit as e:
        if e.code not in (None, 0):
            print(e.code if isinstance(e.code, str) else "", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
