"""Shared helpers for the workspace tools. Standard library only.

Every script resolves the repo root from its own location, never from the
current directory, so it works the same from any folder and any machine.
"""
from __future__ import annotations

import json
import os
import re
import socket
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Folders whose Markdown documents must carry frontmatter and an index line.
DOC_DIRS = ("knowledge", "decisions", "studies", "docs")
# Everything shipped that may hold Markdown (checked for paths, endings, names).
SHIPPED_DIRS = ("knowledge", "decisions", "studies", "docs", "agentkit", "templates", "tools", "config", "mcp")
# Ignored folders: only their README may be tracked.
PRIVATE_DIRS = ("private", "clones")
# Private workspace folders (checked by `check.py --private`).
PRIVATE_DOC_DIRS = ("people", "projects", "xp", "config", "drafts")
PRIVATE_LAYOUT_DIRS = ("people", "projects", "xp", "config", "drafts", "clones")
# Every shipped top-level folder must exist and have a README.
LAYOUT_DIRS = (
    "docs", "knowledge", "decisions", "agentkit", "studies", "templates", "tools", "config",
    "clones", "private", "mcp", "mcp/teardown-lab",
    "knowledge/ai-agents", "knowledge/architecture", "knowledge/backend", "knowledge/data",
    "knowledge/frontend", "knowledge/generative-media", "knowledge/infrastructure",
    "knowledge/process", "knowledge/security", "knowledge/testing",
    "agentkit/skills", "agentkit/agents", "agentkit/hooks", "agentkit/workflows", "agentkit/instructions",
)
TOPICS = tuple(d.split("/", 1)[1] for d in LAYOUT_DIRS if d.startswith("knowledge/"))

KINDS = {"guide", "standard", "checklist", "runbook", "reference", "study", "decision"}
PRIVATE_KINDS = KINDS | {"audit"}
DOC_STATUSES = {"draft", "current", "superseded"}
DECISION_STATUSES = {"proposed", "accepted", "rejected", "superseded"}
REQUIRED_KEYS = ("title", "kind", "status", "created", "updated")
RESERVED_NAMES = {"AGENTS.md", "CLAUDE.md", "GEMINI.md"}
EXEMPT_NAMES = {"README.md", "TEMPLATE.md"}

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SKILL_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
# Personal absolute paths: a home folder or a mounted volume with a name in it.
PERSONAL_PATH_RE = re.compile(
    r"(?:/Users/[A-Za-z0-9._-]+/|/home/[A-Za-z0-9._-]+/|/Volumes/[A-Za-z0-9._-]+/|[A-Za-z]:[\\/]Users[\\/][A-Za-z0-9._-]+[\\/])"
)
# Strings shaped like secrets. Deliberately broad; a false positive is cheap to rename.
SECRET_RE = re.compile(
    r"(?:sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}"
    r"|xox[abprs]-[A-Za-z0-9-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|AIza[0-9A-Za-z_-]{30,})"
)

FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n", re.DOTALL)


def parse_frontmatter(text: str) -> dict | None:
    """Return the frontmatter as a flat dict, or None when there is none.

    Handles `key: value`, `key:` (empty), inline lists `[a, b]`, and simple
    nested blocks (nested keys are flattened as `parent.child`). Enough for
    this workspace; not a YAML parser.
    """
    m = FRONTMATTER_RE.match(text)
    if not m:
        return None
    out: dict = {}
    parent = None
    for raw in m.group(1).splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip())
        line = raw.strip()
        if line.startswith("- "):
            key = parent if indent else "_list"
            out.setdefault(key, [])
            if isinstance(out[key], list):
                out[key].append(line[2:].strip())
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


IGNORED_DIR_NAMES = frozenset({
    "__pycache__",
    ".venv",
    "venv",
    "node_modules",
    ".pytest_cache",
    ".ruff_cache",
})


def is_ignored_path(path: Path) -> bool:
    """Return True if any path component is a venv, cache, or .egg-info directory."""
    return any(part in IGNORED_DIR_NAMES or part.endswith(".egg-info") for part in path.parts)


def iter_markdown(root: Path, dirs) -> list[Path]:
    files: list[Path] = []
    for d in dirs:
        base = root / d
        if not base.exists():
            continue
        for p in sorted(base.rglob("*.md")):
            if is_ignored_path(p):
                continue
            files.append(p)
    return files


def is_agent_file(root: Path, p: Path) -> bool:
    """True for a skill, agent, hook or workflow file: it carries its own frontmatter
    (the Agent Skills specification's), not a document's."""
    parts = p.relative_to(root).parts
    if p.name == "SKILL.md":
        return True
    if parts[0] == "studies" and len(parts) > 2 and parts[2] in ("skills", "agents", "hooks", "workflows"):
        return True
    if parts[0] == "projects" and len(parts) > 2:
        if parts[2] in ("skills", "agents", "hooks", "workflows", "settings", "commands", "templates", "archive"):
            return True
        if len(parts) > 4 and parts[2] == "repos" and parts[4] in ("skills", "agents", "hooks", "workflows"):
            return True
        if len(parts) == 3 and parts[2] == "instructions.md":
            return True
    return False


def write_text(path: Path, text: str) -> None:
    """Write UTF-8 text with LF line endings on every OS and Python 3.9+."""
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def rel(root: Path, p: Path) -> str:
    return p.relative_to(root).as_posix()


def slugify(title: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return re.sub(r"-{2,}", "-", s)


def today() -> str:
    import datetime as _dt
    return _dt.date.today().isoformat()


def hostname() -> str:
    return os.environ.get("WORKSPACE_HOSTNAME") or socket.gethostname()


def load_settings(root: Path) -> dict | None:
    p = root / "config" / "settings.local.json"
    if not p.exists():
        return None
    with p.open(encoding="utf-8") as f:
        return json.load(f)


def machine_settings(root: Path) -> tuple[str, dict | None]:
    s = load_settings(root)
    host = hostname()
    if not s:
        return host, None
    return host, (s.get("machines") or {}).get(host)


def private_root(root: Path) -> Path:
    _, cfg = machine_settings(root)
    raw = (cfg or {}).get("private_root")
    return Path(raw).expanduser() if raw else root / "private"
