#!/usr/bin/env python3
"""Install agent files where coding agents load them, and bring edits back.

    python tools/sync.py status [suite ...]           compare everything, change nothing
    python tools/sync.py push <suite> [--apply]       copy the suite out to its targets
    python tools/sync.py pull <suite> [--apply]       bring back installed copies that are newer
    python tools/sync.py import <suite> <folder> [--apply]   adopt a skill folder from anywhere

A suite is the set of agent files for one scope:

- `general`: agentkit/ in this repo, installed at user level for every agent on
  this computer. Targets are GENERAL_DESTINATIONS below, or `skill_targets` and
  `agent_targets` for this machine in config/settings.local.json when set.
- `<project>`: one of your own projects, whose suite (instructions.md, skills/,
  agents/, hooks/, workflows/, destinations.json) lives in
  <private_root>/projects/<project>/ and installs into the project's folder on
  this machine (`projects.<name>` in config). `private_root` defaults to this
  repo's private/ folder.

push refuses while a skill in the suite has a specification error. pull takes
an installed copy only when it differs and was written after the suite's;
when several targets changed a file, the newest wins. Nothing is ever deleted,
on either side. push, pull and import only print their plan unless --apply is
given. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate  # noqa: E402
import wscommon as ws  # noqa: E402

# Where each kind of file is installed. Push writes to every entry of a list.
# The first entry is the primary location: for a project suite, units found
# there that the suite does not hold yet are offered by pull.
PROJECT_DESTINATIONS = {
    "skills": [".agents/skills", ".claude/skills"],
    "agents": [".claude/agents"],
    "workflows": [".claude/workflows"],
}
OPTIONAL_PROJECT_KINDS = ("hooks", "settings")
ALLOWED_PROJECT_KINDS = tuple(PROJECT_DESTINATIONS) + OPTIONAL_PROJECT_KINDS
GENERAL_DESTINATIONS = {
    "skills": [
        "~/.agents/skills",  # shared folder; Codex loads user skills from here
        "~/.claude/skills",  # Claude Code
        "~/.gemini/config/skills",  # Antigravity
        "~/.gemini/skills",  # Gemini CLI
        "~/.config/opencode/skills",  # OpenCode
        "~/.cursor/skills",  # Cursor
        "~/.copilot/skills",  # GitHub Copilot CLI
        "~/AppData/Local/hermes/skills",  # Hermes Agent (Windows)
    ],
    "agents": ["~/.claude/agents"],
}
DESTINATIONS_FILE = "destinations.json"
INSTRUCTIONS_SOURCE = "instructions.md"
INSTRUCTIONS_TARGET = "AGENTS.md"
CLAUDE_STUB = "CLAUDE.md"
CLAUDE_STUB_TEXT = "@AGENTS.md\n"
SKIP_NAMES = {".gitkeep", ".DS_Store", "Thumbs.db", "README.md", "SOURCES.md"}
SKIP_DIRS = {"__pycache__", ".git"}
REPO_ONLY_DIRS = {"evals"}  # stays in the suite, never installed
MARKS = {"same": "=", "differs": "M", "suite_only": "+", "target_only": "?"}
LEGEND = (
    "=  same   M  differs   +  only in suite (push adds it)   ?  only in target (pull imports it)\n"
    "E  specification error (blocks push)   W  warning"
)


class SuiteError(Exception):
    pass


@dataclass
class Suite:
    name: str
    src: Path
    target: Path
    destinations: dict
    is_project: bool

    def dest_path(self, dest: str) -> Path:
        if dest.startswith("~/"):
            return Path.home() / dest[2:]
        return self.target / dest


@dataclass
class Entry:
    unit: str
    label: str
    src: Path
    dst: Path
    state: str
    primary: bool
    key: str


# ---------------------------------------------------------------- suites


def machine(root: Path) -> dict:
    _, cfg = ws.machine_settings(root)
    return cfg or {}


def private_root(root: Path) -> Path:
    return ws.private_root(root)


def suite_names(root: Path) -> list:
    names = ["general"]
    projects = private_root(root) / "projects"
    if projects.is_dir():
        names += sorted(d.name for d in projects.iterdir() if d.is_dir() and not d.name.startswith("_"))
    return names


def suite_src(root: Path, name: str) -> Path:
    if name == "general":
        return root / "agentkit"
    src = private_root(root) / "projects" / name
    if not src.is_dir():
        raise SuiteError(f"{name}: no such suite. Suites: {', '.join(suite_names(root))}")
    return src


def general_destinations(root: Path) -> dict:
    cfg = machine(root)
    dests = {k: list(v) for k, v in GENERAL_DESTINATIONS.items()}
    if cfg.get("skill_targets"):
        dests["skills"] = list(cfg["skill_targets"])
    if cfg.get("agent_targets"):
        dests["agents"] = list(cfg["agent_targets"])
    return dests


def project_destinations(src: Path) -> dict:
    dests = {k: list(v) for k, v in PROJECT_DESTINATIONS.items()}
    path = src / DESTINATIONS_FILE
    if not path.is_file():
        return dests
    try:
        override = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as err:
        raise SuiteError(f"{path} is not valid JSON: {err}")
    if not isinstance(override, dict):
        raise SuiteError(f'{path} must hold an object such as {{"skills": [".agents/skills"]}}')
    for kind, folders in override.items():
        if kind not in ALLOWED_PROJECT_KINDS:
            raise SuiteError(f"{path}: '{kind}' is not one of {', '.join(ALLOWED_PROJECT_KINDS)}")
        if not isinstance(folders, list) or not folders or not all(isinstance(f, str) and f for f in folders):
            raise SuiteError(f"{path}: '{kind}' must be a non-empty list of folders")
        dests[kind] = folders
    return dests


def get_suite(root: Path, name: str, target_override: str | None = None) -> Suite:
    src = suite_src(root, name)
    if name == "general":
        return Suite("general", src, Path.home(), general_destinations(root), False)
    raw = target_override or (machine(root).get("projects") or {}).get(name)
    if not raw:
        raise SuiteError(
            f"{name}: no local path on this computer. Add it to config/settings.local.json under "
            f"machines.{ws.hostname()}.projects, or pass --target."
        )
    target = Path(raw).expanduser()
    if not target.is_dir():
        raise SuiteError(f"{name}: target folder does not exist: {target}")
    return Suite(name, src, target, project_destinations(src), True)


def list_units(kind: str, folder: Path) -> list:
    if not folder.is_dir():
        return []
    if kind == "skills":
        return sorted(d.name for d in folder.iterdir() if d.is_dir() and not d.name.startswith("_") and (d / "SKILL.md").is_file())
    if kind == "agents":
        return sorted(f.name for f in folder.iterdir() if f.is_file() and f.suffix == ".md" and f.name not in SKIP_NAMES)
    if kind == "hooks":
        return sorted(
            f.name for f in folder.iterdir()
            if f.is_file() and f.suffix != ".md" and not f.name.startswith(".") and f.name not in SKIP_NAMES
        )
    if kind == "settings":
        return sorted(
            f.name for f in folder.iterdir()
            if f.is_file() and f.suffix == ".json" and not f.name.endswith(".local.json") and f.name not in SKIP_NAMES
        )
    return sorted(f.name for f in folder.iterdir() if f.is_file() and f.name not in SKIP_NAMES)


def unit_files(unit_root: Path) -> dict:
    if unit_root.is_file():
        return {"": unit_root}
    if not unit_root.is_dir():
        return {}
    found = {}
    for path in sorted(unit_root.rglob("*")):
        if not path.is_file() or path.name in SKIP_NAMES:
            continue
        rel = path.relative_to(unit_root)
        if any(part in SKIP_DIRS for part in rel.parts) or rel.parts[0] in REPO_ONLY_DIRS:
            continue
        found[rel.as_posix()] = path
    return found


# ---------------------------------------------------------------- comparing


def same_content(a: Path, b: Path) -> bool:
    raw_a, raw_b = a.read_bytes(), b.read_bytes()
    if raw_a == raw_b:
        return True
    try:
        return raw_a.decode("utf-8").replace("\r\n", "\n") == raw_b.decode("utf-8").replace("\r\n", "\n")
    except UnicodeDecodeError:
        return False


def state_of(src: Path, dst: Path) -> str:
    if src.is_file() and dst.is_file():
        return "same" if same_content(src, dst) else "differs"
    return "suite_only" if src.is_file() else "target_only"


def compare(suite: Suite):
    entries, notes = [], []
    if suite.is_project:
        src, dst = suite.src / INSTRUCTIONS_SOURCE, suite.target / INSTRUCTIONS_TARGET
        if src.is_file() or dst.is_file():
            entries.append(Entry(f"{INSTRUCTIONS_SOURCE} -> {INSTRUCTIONS_TARGET}", "", src, dst, state_of(src, dst), True, INSTRUCTIONS_SOURCE))
    for kind, dests in suite.destinations.items():
        seen = {}
        for index, dest in enumerate(dests):
            dst_dir = suite.dest_path(dest)
            real = dst_dir.resolve()
            if real in seen:
                notes.append(f"{dest} is a link to {seen[real]}: skipped")
                continue
            seen[real] = dest
            primary = index == 0
            units = set(list_units(kind, suite.src / kind))
            if suite.is_project:
                units |= set(list_units(kind, dst_dir))
            for name in sorted(units):
                src_files = unit_files(suite.src / kind / name)
                dst_files = unit_files(dst_dir / name)
                unit = f"{kind}/{name} -> {dest}/{name}"
                for rel in sorted(set(src_files) | set(dst_files)):
                    src = src_files.get(rel) or (suite.src / kind / name / rel if rel else suite.src / kind / name)
                    dst = dst_files.get(rel) or (dst_dir / name / rel if rel else dst_dir / name)
                    key = f"{kind}/{name}/{rel}" if rel else f"{kind}/{name}"
                    entries.append(Entry(unit, rel, src, dst, state_of(src, dst), primary, key))
    hooks = suite.src / "hooks"
    if hooks.is_dir() and "hooks" not in suite.destinations:
        for spec in sorted(f.name for f in hooks.iterdir() if f.is_file() and f.name not in SKIP_NAMES):
            notes.append(f"hooks/{spec}: hooks are installed by hand, see the file")
    for kind in ("workflows", "agents", "skills"):
        if kind not in suite.destinations and list_units(kind, suite.src / kind):
            notes.append(f"{kind}/: no install location is configured for the {suite.name} suite")
    return entries, notes


def newer_side(entry: Entry) -> str:
    return "target is newer" if entry.dst.stat().st_mtime > entry.src.stat().st_mtime else "suite is newer"


def suite_problems(src: Path) -> list:
    folder = src / "skills"
    problems = [(f"skills/{name}",) + tuple(validate.check_skill(folder / name)) for name in list_units("skills", folder)]
    settings_dir = src / "settings"
    for name in list_units("settings", settings_dir):
        p = settings_dir / name
        errs: list[str] = []
        try:
            text = p.read_text(encoding="utf-8")
            json.loads(text)
            for i, line in enumerate(text.splitlines(), 1):
                if ws.PERSONAL_PATH_RE.search(line):
                    errs.append(f"line {i}: personal absolute path")
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            errs.append(f"invalid JSON: {exc}")
        if errs:
            problems.append((f"settings/{name}", errs, []))
    return problems


def print_problems(problems: list) -> int:
    count = 0
    for name, errors, warnings in problems:
        for m in errors:
            print(f"  E  {name}: {m}")
        for m in warnings:
            print(f"  W  {name}: {m}")
        count += len(errors)
    return count


def print_report(suite: Suite, entries: list, notes: list) -> None:
    print(f"{suite.name} -> {suite.target}")
    if not entries:
        print("  (nothing to sync)")
    units: dict = {}
    for e in entries:
        units.setdefault(e.unit, []).append(e)
    for unit, group in units.items():
        if all(e.state == "same" for e in group):
            count = f" ({len(group)} files)" if len(group) > 1 else ""
            print(f"  =  {unit}{count}")
            continue
        for e in group:
            if e.state == "same":
                continue
            hint = f"  [{newer_side(e)}]" if e.state == "differs" else ""
            print(f"  {MARKS[e.state]}  {unit}/{e.label}{hint}" if e.label else f"  {MARKS[e.state]}  {unit}{hint}")
    for note in notes:
        print(f"  -  {note}")
    print_problems(suite_problems(suite.src))
    counts = {s: sum(1 for e in entries if e.state == s) for s in MARKS}
    print(f"  {counts['same']} same, {counts['differs']} differ, {counts['suite_only']} only in suite, {counts['target_only']} only in target")


def copy_file(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    if os.access(src, os.X_OK) or src.parent.name == "hooks":
        dst.chmod(dst.stat().st_mode | 0o111)


def pull_plan(entries: list):
    by_key: dict = {}
    for e in entries:
        by_key.setdefault(e.key, []).append(e)
    todo, skipped, conflicts = [], [], {}
    for group in by_key.values():
        changed = [e for e in group if e.state in ("differs", "target_only")]
        newer = [e for e in changed if not e.src.is_file() or e.dst.stat().st_mtime > e.src.stat().st_mtime]
        skipped += [e for e in changed if e not in newer]
        if newer:
            winner = max(newer, key=lambda e: e.dst.stat().st_mtime)
            todo.append(winner)
            if len(newer) > 1:
                conflicts[winner.key] = len(newer)
    return todo, skipped, conflicts


# ---------------------------------------------------------------- commands


def cmd_status(root: Path, a) -> int:
    names = a.suites or suite_names(root)
    failed = False
    for name in names:
        try:
            suite = get_suite(root, name, a.target if len(names) == 1 else None)
        except SuiteError as err:
            print(f"skipped: {err}")
            failed = failed or bool(a.suites)
            continue
        entries, notes = compare(suite)
        print_report(suite, entries, notes)
    print("\n" + LEGEND)
    return 1 if failed else 0


def cmd_push(root: Path, a) -> int:
    suite = get_suite(root, a.suite, a.target)
    print(f"push {suite.name} -> {suite.target}")
    if print_problems(suite_problems(suite.src)):
        print("\nPush refused: fix the specification errors (E) above first.")
        return 1
    entries, notes = compare(suite)
    todo = [e for e in entries if e.state in ("differs", "suite_only")]
    verb = "copied" if a.apply else "would copy"
    for e in todo:
        if a.apply:
            copy_file(e.src, e.dst)
        print(f"  {verb}  {e.src}  ->  {e.dst}")
    stub = suite.target / CLAUDE_STUB
    if suite.is_project and (suite.src / INSTRUCTIONS_SOURCE).is_file() and not stub.exists():
        if a.apply:
            ws.write_text(stub, CLAUDE_STUB_TEXT)
        print(f"  {'created' if a.apply else 'would create'}  {stub}  (imports {INSTRUCTIONS_TARGET})")
    for e in entries:
        if e.state == "target_only":
            print(f"  left alone  {e.dst}  (only in target)")
    for note in notes:
        print(f"  -  {note}")
    if not todo:
        print("  nothing to copy")
    elif not a.apply:
        print("\nNothing was written. Add --apply to do it.")
    return 0


def cmd_pull(root: Path, a) -> int:
    suite = get_suite(root, a.suite, a.target)
    entries, _ = compare(suite)
    todo, skipped, conflicts = pull_plan(entries)
    verb = "copied" if a.apply else "would copy"
    print(f"pull {suite.name} <- {suite.target}")
    for e in todo:
        if a.apply:
            copy_file(e.dst, e.src)
        note = f"  (newest of {conflicts[e.key]} changed copies)" if e.key in conflicts else ""
        print(f"  {verb}  {e.dst}  ->  {e.src}{note}")
    for e in skipped:
        print(f"  left alone  {e.dst}  (the suite's copy is newer: push it)")
    if not todo:
        print("  nothing to copy")
    elif not a.apply:
        print("\nNothing was written. Add --apply to do it.")
    return 0


def cmd_import(root: Path, a) -> int:
    src = suite_src(root, a.suite)
    folder = Path(a.folder).expanduser().resolve()
    if not (folder / "SKILL.md").is_file():
        raise SuiteError(f"{folder}: no SKILL.md here, so it is not a skill folder")
    dest = src / "skills" / folder.name
    verb = "copied" if a.apply else "would copy"
    print(f"import {folder} -> {dest}")
    todo = [(rel, p) for rel, p in unit_files(folder).items() if not ((dest / rel).is_file() and same_content(p, dest / rel))]
    for rel, p in todo:
        if a.apply:
            copy_file(p, dest / rel)
        print(f"  {verb}  {rel}")
    errors, warnings = validate.check_skill(folder)
    print_problems([(f"skills/{folder.name}", errors, warnings)])
    if errors:
        print("  push will refuse this suite until the errors (E) above are fixed.")
    if not todo:
        print("  nothing to copy: the suite already has this skill as it is")
    elif not a.apply:
        print("\nNothing was written. Add --apply to do it.")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=ws.ROOT, help=argparse.SUPPRESS)
    sub = ap.add_subparsers(dest="command", required=True)
    s = sub.add_parser("status", help="compare suites with their installed copies")
    s.add_argument("suites", nargs="*")
    s.add_argument("--target", help="use this folder as the project path (one suite only)")
    s.set_defaults(func=cmd_status)
    for name, func, text in (("push", cmd_push, "copy a suite out to its targets"), ("pull", cmd_pull, "copy a target's files back into the suite")):
        c = sub.add_parser(name, help=text)
        c.add_argument("suite")
        c.add_argument("--apply", action="store_true")
        c.add_argument("--target")
        c.set_defaults(func=func)
    i = sub.add_parser("import", help="copy a skill folder from anywhere into a suite")
    i.add_argument("suite")
    i.add_argument("folder")
    i.add_argument("--apply", action="store_true")
    i.set_defaults(func=cmd_import)
    a = ap.parse_args(argv)
    try:
        return a.func(a.root.resolve(), a)
    except SuiteError as err:
        print(f"error: {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
