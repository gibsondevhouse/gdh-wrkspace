#!/usr/bin/env python3
"""Check skills against the Agent Skills specification and this workspace's house rules.

    python tools/validate.py                 every skill in agentkit/ and studies/
    python tools/validate.py <folder> ...    these skill folders only

Specification checks (always errors): a frontmatter block; `name` present,
lowercase letters, digits and hyphens, at most 64 characters, no leading,
trailing or double hyphen, identical to the folder name; `description`
present and at most 1024 characters; `compatibility` at most 500 characters.

House rules (errors for skills this workspace owns, warnings otherwise):
`description` has a `USE FOR:` part and then a `DO NOT USE FOR:` part; only
the specification's fields in the frontmatter; under 500 lines; the last two
sections are `## Gotchas` then `## Verify`. A generated skill (one written
from a study) also needs `metadata.source_repo`, `source_commit`, `generated`.

Frontmatter is read with a small built-in reader, so nothing has to be
installed. It handles `key: value`, quoted values, one level of indented keys
(as under `metadata:`), and block text after `>` or `|`. Standard library only.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wscommon as ws  # noqa: E402

SPEC_FIELDS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
GENERATED_METADATA = ("source_repo", "source_commit", "generated")
MAX_NAME = 64
MAX_DESCRIPTION = 1024
MAX_COMPATIBILITY = 500
MAX_LINES = 500

READONLY_ROLE_RE = re.compile(r"\b(?:reviewer|auditor|miner|cartographer)\b", re.IGNORECASE)
FORBIDDEN_READONLY_TOOLS = {"edit", "write", "bash", "multiedit", "notebookedit", "run_command", "shell"}
AGENT_REQUIRED_SECTIONS = (
    "## What you are given",
    "## What to do",
    "## Limits",
    "## What to return",
)


class Plain(str):
    """A frontmatter value that was written without quotes."""


def _scalar(raw: str) -> str:
    raw = raw.strip()
    if raw.startswith('"'):
        try:
            value = json.loads(raw)
        except json.JSONDecodeError:
            raise ValueError(f"cannot read the double-quoted value starting {raw[:30]!r}")
        if not isinstance(value, str):
            raise ValueError(f"cannot read the value starting {raw[:30]!r}")
        return value
    if raw.startswith("'"):
        if len(raw) < 2 or not raw.endswith("'"):
            raise ValueError(f"cannot read the single-quoted value starting {raw[:30]!r}")
        return raw[1:-1].replace("''", "'")
    comment = raw.find(" #")
    if comment != -1:
        raw = raw[:comment].rstrip()
    return Plain(raw)


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip())


def _block(indicator: str, lines: list) -> str:
    """A YAML block scalar: `|` keeps line breaks, `>` folds them into spaces."""
    filled = [line for line in lines if line.strip()]
    cut = min((_indent(line) for line in filled), default=0)
    body = [line[cut:].rstrip() if line.strip() else "" for line in lines]
    if indicator.startswith("|"):
        return "\n".join(body).strip()
    paragraphs, current = [], []
    for line in body:
        if line:
            current.append(line.strip())
        elif current:
            paragraphs.append(" ".join(current))
            current = []
    if current:
        paragraphs.append(" ".join(current))
    return "\n".join(paragraphs)


def _mapping(lines: list):
    """One level of nested `key: value` lines. Anything deeper is ignored; a list becomes None."""
    entries = [line for line in lines if line.strip() and not line.lstrip().startswith("#")]
    if not entries:
        return None
    base = min(_indent(line) for line in entries)
    result = {}
    for line in entries:
        text = line.strip()
        if _indent(line) > base:
            continue
        if text.startswith("- "):
            return None
        key, sep, rest = text.partition(":")
        if not sep:
            raise ValueError(f"cannot read the frontmatter line {text[:40]!r}")
        result[key.strip()] = _scalar(rest) if rest.strip() else None
    return result


def read_frontmatter(text: str):
    """Parse the YAML subset SKILL.md frontmatter uses. Returns (fields, body line count)."""
    lines = text.lstrip("﻿").splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("SKILL.md must start with a '---' frontmatter block")
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        raise ValueError("the frontmatter block is never closed with '---'")
    block = lines[1:end]
    fields = {}
    i = 0
    while i < len(block):
        line = block[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        if line[0] in " \t":
            raise ValueError(f"unexpected indentation in the frontmatter: {line.strip()[:40]!r}")
        key, sep, rest = line.partition(":")
        if not sep:
            raise ValueError(f"cannot read the frontmatter line {line.strip()[:40]!r}")
        children = []
        i += 1
        while i < len(block) and (not block[i].strip() or block[i][0] in " \t"):
            children.append(block[i])
            i += 1
        key, rest = key.strip(), rest.strip()
        if rest[:1] in (">", "|"):
            fields[key] = _block(rest, children)
        elif not rest:
            fields[key] = _mapping(children)
        else:
            fields[key] = _scalar(" ".join([rest] + [c.strip() for c in children if c.strip()]))
    return fields, len(lines) - end - 1


def check_skill(skill_dir: Path, house: bool = False, generated: bool = False):
    """Check one skill folder. Returns (errors, warnings)."""
    skill_dir = Path(skill_dir)
    errors, warnings = [], []
    rules = errors if house else warnings
    try:
        text = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
        fields, body_lines = read_frontmatter(text)
    except (OSError, UnicodeDecodeError, ValueError) as err:
        return [str(err)], []

    for field in sorted(set(fields) - SPEC_FIELDS):
        rules.append(f"'{field}' is not a field in the specification; other clients may ignore it")

    name = fields.get("name")
    if not isinstance(name, str) or not name.strip():
        errors.append("'name' is missing or empty")
    else:
        if len(name) > MAX_NAME:
            errors.append(f"'name' is {len(name)} characters; the limit is {MAX_NAME}")
        if name != name.lower():
            errors.append("'name' must be lowercase")
        if not all(c.isalnum() or c == "-" for c in name):
            errors.append("'name' may only contain letters, digits and hyphens")
        if name.startswith("-") or name.endswith("-"):
            errors.append("'name' must not start or end with a hyphen")
        if "--" in name:
            errors.append("'name' must not contain two hyphens in a row")
        if name != skill_dir.name:
            errors.append(f"'name' is '{name}' but the folder is '{skill_dir.name}'; they must match")

    description = fields.get("description")
    if not isinstance(description, str) or not description.strip():
        errors.append("'description' is missing or empty")
    else:
        if len(description) > MAX_DESCRIPTION:
            errors.append(f"'description' is {len(description)} characters; the limit is {MAX_DESCRIPTION}")
        if isinstance(description, Plain) and ": " in description:
            warnings.append("'description' is unquoted and contains ': '; strict YAML parsers reject that, so quote it")
        use_for = description.find("USE FOR:")
        do_not = description.find("DO NOT USE FOR:")
        if do_not == -1:
            rules.append("'description' needs a 'DO NOT USE FOR:' part")
        if use_for == -1 or (do_not != -1 and use_for >= do_not):
            rules.append("'description' needs a 'USE FOR:' part before 'DO NOT USE FOR:'")

    if "compatibility" in fields:
        compatibility = fields["compatibility"]
        if not isinstance(compatibility, str) or not compatibility.strip():
            errors.append("'compatibility' must be non-empty text when present")
        elif len(compatibility) > MAX_COMPATIBILITY:
            errors.append(f"'compatibility' is {len(compatibility)} characters; the limit is {MAX_COMPATIBILITY}")

    metadata = fields.get("metadata")
    if "metadata" in fields and (not isinstance(metadata, dict) or not all(isinstance(v, str) or v is None for v in metadata.values())):
        warnings.append("'metadata' should be a map of text keys to text values")
    if generated:
        for field in GENERATED_METADATA:
            if not isinstance(metadata, dict) or not metadata.get(field):
                rules.append(f"generated skill is missing metadata.{field}")

    if body_lines > MAX_LINES:
        rules.append(f"SKILL.md has {body_lines} lines after the frontmatter; keep it under {MAX_LINES}, with detail in references/")

    sections = [line[3:].strip() for line in text.splitlines() if line.startswith("## ")]
    if sections[-2:] != ["Gotchas", "Verify"]:
        rules.append("the last two sections must be '## Gotchas', then '## Verify'")
    return errors, warnings


def normalize_agent_tools(raw) -> list[str]:
    if isinstance(raw, list):
        return [str(t).strip() for t in raw if str(t).strip()]
    if isinstance(raw, str):
        return [t.strip() for t in raw.split(",") if t.strip()]
    return []


def check_agent(
    path: Path,
    *,
    require_tools_model_sections: bool = False,
    require_source_meta: bool = False,
    label: str | None = None,
) -> list[str]:
    """Validate an agent markdown definition for structure and least-privilege tools."""
    path = Path(path)
    r = label or str(path)
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [f"{r}: cannot read file ({exc})"]

    fm = ws.parse_frontmatter(text)
    if fm is None:
        return [f"{r}: missing YAML frontmatter"]

    problems: list[str] = []
    name = fm.get("name")
    if not isinstance(name, str) or not name.strip():
        problems.append(f"{r}: frontmatter missing `name`")
    else:
        if not ws.SKILL_NAME_RE.match(name) or "--" in name or name.endswith("-"):
            problems.append(f"{r}: invalid agent name {name!r} (must be lowercase-hyphenated)")
        if name != path.stem:
            problems.append(f"{r}: frontmatter `name` ({name!r}) must match filename stem ({path.stem!r})")

    desc = fm.get("description")
    if not isinstance(desc, str) or not desc.strip():
        problems.append(f"{r}: frontmatter missing non-empty `description`")

    tools = normalize_agent_tools(fm.get("tools"))
    role_text = f"{name or ''} {desc or ''}"
    if tools and READONLY_ROLE_RE.search(role_text):
        bad = [t for t in tools if t.lower() in FORBIDDEN_READONLY_TOOLS]
        if bad:
            problems.append(f"{r}: read-only role cannot include tools {bad}")

    if require_tools_model_sections:
        if not tools:
            problems.append(f"{r}: frontmatter missing non-empty `tools`")
        model = fm.get("model")
        if not isinstance(model, str) or not model.strip():
            problems.append(f"{r}: frontmatter missing non-empty `model`")
        lines = text.splitlines()
        headings = {line.strip() for line in lines}
        for sec in AGENT_REQUIRED_SECTIONS:
            if sec not in headings:
                problems.append(f"{r}: missing required section `{sec}`")
        for i, line in enumerate(lines, 1):
            if ws.PERSONAL_PATH_RE.search(line):
                problems.append(f"{r}:{i}: personal absolute path")

    if require_source_meta:
        src_repo = fm.get("metadata.source_repo") or fm.get("source_repo")
        src_commit = fm.get("metadata.source_commit") or fm.get("source_commit")
        if not isinstance(src_repo, str) or not src_repo.strip():
            problems.append(f"{r}: missing `metadata.source_repo`")
        if not isinstance(src_commit, str) or not src_commit.strip():
            problems.append(f"{r}: missing `source_commit`")
    return problems


def find_skills(root: Path):
    """Yield (folder, house, generated) for every skill the workspace holds."""
    root = Path(root)
    base = root / "agentkit" / "skills"
    if base.is_dir():
        for d in sorted(base.iterdir()):
            if d.is_dir() and not d.name.startswith("_") and (d / "SKILL.md").is_file():
                yield d, True, False
    studies = root / "studies"
    if studies.is_dir():
        for skill in sorted(studies.glob("*/skills/*/SKILL.md")):
            yield skill.parent, True, True


def validate(root: Path, folders=None):
    """Return [(relative path, errors, warnings)] for every skill checked."""
    root = Path(root)
    results = []
    if folders:
        targets = [(Path(f).resolve(), True, False) for f in folders]
    else:
        targets = list(find_skills(root))
    for folder, house, generated in targets:
        errors, warnings = check_skill(folder, house=house, generated=generated)
        try:
            label = folder.relative_to(root).as_posix()
        except ValueError:
            label = str(folder)
        results.append((label, errors, warnings))
    return results


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    results = validate(ws.ROOT, argv or None)
    failed = 0
    for label, errors, warnings in results:
        for e in errors:
            print(f"  E  {label}: {e}")
        for w in warnings:
            print(f"  W  {label}: {w}")
        failed += bool(errors)
    print(f"{len(results)} skills checked, {failed} with errors.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
