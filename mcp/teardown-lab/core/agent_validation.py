"""Validate teardown-lab agent definitions (*.md) for structure and least-privilege tools.

Standard library only (Python 3.10+).
"""
from __future__ import annotations

import argparse
import importlib
import re
import sys
from pathlib import Path
from typing import Any, Callable, Optional

FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n", re.DOTALL)
AGENT_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
READONLY_ROLE_RE = re.compile(r"\b(?:reviewer|auditor|miner|cartographer)\b", re.IGNORECASE)
PERSONAL_PATH_RE = re.compile(
    r"(?:/Users/[A-Za-z0-9._-]+/|/home/[A-Za-z0-9._-]+/|/Volumes/[A-Za-z0-9._-]+/|[A-Za-z]:[\\/]Users[\\/][A-Za-z0-9._-]+[\\/])"
)
REQUIRED_SECTIONS = (
    "## What you are given",
    "## What to do",
    "## Limits",
    "## What to return",
)
FORBIDDEN_READONLY_TOOLS = {"edit", "write", "bash", "multiedit", "notebookedit", "run_command", "shell"}


def _load_shared_check_agent() -> Optional[Callable[..., list[str]]]:
    here = Path(__file__).resolve()
    for base in here.parents:
        cand = base.parent / "gdh-wrkspace" / "tools" / "validate.py"
        if cand.is_file():
            tools_dir = str(cand.parent)
            if tools_dir not in sys.path:
                sys.path.insert(0, tools_dir)
            try:
                shared_validate = importlib.import_module("validate")
                check_fn = getattr(shared_validate, "check_agent", None)
                if callable(check_fn):
                    return check_fn
            except (ImportError, OSError, SyntaxError):
                return None
    return None


def parse_frontmatter(text: str) -> Optional[dict[str, Any]]:
    """Parse minimal YAML frontmatter from a markdown document."""
    m = FRONTMATTER_RE.match(text)
    if not m:
        return None
    out: dict[str, Any] = {}
    parent: Optional[str] = None
    for raw in m.group(1).splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip())
        line = raw.strip()
        if line.startswith("- "):
            key = parent if indent else "_list"
            if key:
                out.setdefault(key, [])
                if isinstance(out[key], list):
                    out[key].append(line[2:].strip().strip("'\""))
            continue
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        key, value = key.strip(), value.strip()
        if indent and parent:
            key = f"{parent}.{key}"
        else:
            parent = key
        if value.startswith("[") and value.endswith("]"):
            out[key] = [v.strip().strip("'\"") for v in value[1:-1].split(",") if v.strip()]
        elif value == "":
            out[key] = [] if key not in out else out[key]
        else:
            out[key] = value.strip("'\"")
    return out


def _normalize_tools(raw: Any) -> list[str]:
    if isinstance(raw, list):
        return [str(t).strip() for t in raw if str(t).strip()]
    if isinstance(raw, str):
        return [t.strip() for t in raw.split(",") if t.strip()]
    return []


def validate_agent_file(path: Path, generated: bool = False) -> list[str]:
    """Validate a single agent markdown file, delegating to gdh-wrkspace when available."""
    shared_check = _load_shared_check_agent()
    if shared_check is not None:
        return shared_check(path, require_tools_model_sections=True, require_source_meta=generated)
    errors: list[str] = []
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [f"{path}: cannot read file ({exc})"]

    fm = parse_frontmatter(text)
    if fm is None:
        return [f"{path}: missing or unclosed YAML frontmatter"]

    name = fm.get("name")
    if not isinstance(name, str) or not name:
        errors.append(f"{path}: frontmatter missing `name`")
    else:
        if not AGENT_NAME_RE.match(name) or "--" in name or name.endswith("-"):
            errors.append(f"{path}: invalid agent name {name!r} (must be lowercase-hyphenated)")
        if name != path.stem:
            errors.append(f"{path}: frontmatter name {name!r} does not match filename stem {path.stem!r}")

    description = fm.get("description")
    if not isinstance(description, str) or not description.strip():
        errors.append(f"{path}: frontmatter missing non-empty `description`")

    tools = _normalize_tools(fm.get("tools"))
    if not tools:
        errors.append(f"{path}: frontmatter missing non-empty `tools`")

    model = fm.get("model")
    if not isinstance(model, str) or not model.strip():
        errors.append(f"{path}: frontmatter missing non-empty `model`")

    if generated:
        src_repo = fm.get("metadata.source_repo")
        src_commit = fm.get("metadata.source_commit") or fm.get("source_commit")
        if not isinstance(src_repo, str) or not src_repo.strip():
            errors.append(f"{path}: generated agent missing `metadata.source_repo`")
        if not isinstance(src_commit, str) or not src_commit.strip():
            errors.append(f"{path}: generated agent missing `source_commit`")

    role_text = f"{name or ''} {description or ''}"
    if READONLY_ROLE_RE.search(role_text):
        bad_tools = [t for t in tools if t.lower() in FORBIDDEN_READONLY_TOOLS]
        if bad_tools:
            errors.append(f"{path}: read-only role cannot include tools {bad_tools}")

    lines = text.splitlines()
    headings = {line.strip() for line in lines}
    for section in REQUIRED_SECTIONS:
        if section not in headings:
            errors.append(f"{path}: missing required section `{section}`")

    for lineno, line in enumerate(lines, 1):
        if PERSONAL_PATH_RE.search(line):
            errors.append(f"{path}:{lineno}: personal absolute path found")

    return errors


def _collect_targets(paths: list[Path]) -> list[Path]:
    targets: list[Path] = []
    for p in paths:
        if p.is_dir():
            for md in sorted(p.glob("*.md")):
                if md.name in ("README.md", "TEMPLATE.md", "INDEX.md") or md.name.startswith("_"):
                    continue
                targets.append(md)
        elif p.is_file():
            targets.append(p)
        else:
            targets.append(p)
    return targets


def main(argv: Optional[list[str]] = None) -> int:
    """CLI entrypoint for validating agent markdown definitions."""
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("paths", nargs="+", type=Path, help="agent .md file(s) or directory(ies)")
    ap.add_argument("--generated", action="store_true", help="require metadata.source_repo and source_commit")
    args = ap.parse_args(argv)

    targets = _collect_targets(args.paths)
    if not targets:
        print("error: no agent files found", file=sys.stderr)
        return 1

    all_errors: list[str] = []
    for target in targets:
        errs = validate_agent_file(target, generated=args.generated)
        if errs:
            all_errors.extend(errs)
        else:
            print(f"[ok]   {target}")

    for err in all_errors:
        print(f"[FAIL] {err}")
    return 1 if all_errors else 0


if __name__ == "__main__":
    sys.exit(main())
