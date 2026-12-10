#!/usr/bin/env python3
"""Check and promote proven teardown-lab artifacts into gdh-wrkspace.

Standard library only (Python 3.10+). Validates target placement (ADR 0001),
name collisions, personal path / secret / private `people/` leakage, and
SKILL.md compliance via gdh-wrkspace/tools/validate.py (house=True).
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

TARGET_KINDS = (
    "agentkit-skill",
    "agentkit-agent",
    "study-skill",
    "study-agent",
    "study-note",
)

TEXT_EXTS = {
    ".md", ".py", ".json", ".js", ".ts", ".txt", ".yml", ".yaml",
    ".toml", ".css", ".html", ".sh", "",
}

PEOPLE_REF_RE = re.compile(r"(?:^|[\s(\"'`\[/])people/[A-Za-z0-9._-]+")


def find_workspace(explicit: Optional[Path] = None) -> Path:
    """Locate gdh-wrkspace by explicit path or by walking ancestor directories."""
    if explicit is not None:
        ws_root = explicit.resolve()
        if (ws_root / "tools" / "validate.py").is_file():
            return ws_root
        raise SystemExit(f"error: {ws_root} does not contain tools/validate.py")

    here = Path(__file__).resolve()
    for parent in here.parents:
        candidate = parent / "gdh-wrkspace"
        if (candidate / "tools" / "validate.py").is_file():
            return candidate
    raise SystemExit("error: could not locate sibling gdh-wrkspace; pass --workspace")


def load_ws_tools(ws_root: Path):
    """Import wscommon and validate from gdh-wrkspace/tools."""
    tools_dir = str(ws_root / "tools")
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    import validate as ws_validate  # type: ignore  # noqa: E402
    import wscommon as ws_common  # type: ignore  # noqa: E402
    return ws_common, ws_validate


def resolve_target(
    ws_root: Path,
    source: Path,
    target_kind: str,
    repo: Optional[str],
    name_override: Optional[str],
) -> Tuple[Path, str]:
    """Compute destination path inside gdh-wrkspace and unit name."""
    unit_name = name_override or (source.name if source.is_dir() else source.stem)

    if target_kind.startswith("study-") and not repo:
        raise SystemExit(f"error: --repo <owner>__<repo> is required for {target_kind}")

    if target_kind == "agentkit-skill":
        return ws_root / "agentkit" / "skills" / unit_name, unit_name
    if target_kind == "agentkit-agent":
        return ws_root / "agentkit" / "agents" / f"{unit_name}.md", unit_name
    if target_kind == "study-skill":
        return ws_root / "studies" / str(repo) / "skills" / unit_name, unit_name
    if target_kind == "study-agent":
        return ws_root / "studies" / str(repo) / "agents" / f"{unit_name}.md", unit_name
    if target_kind == "study-note":
        return ws_root / "studies" / str(repo) / "note.md", "note"
    raise SystemExit(f"error: unsupported target kind {target_kind!r}")


def iter_source_files(source: Path) -> List[Path]:
    """Return all files to check/copy, skipping __pycache__ and .pyc files."""
    if source.is_file():
        return [source]
    files: List[Path] = []
    for p in sorted(source.rglob("*")):
        if not p.is_file():
            continue
        if "__pycache__" in p.parts or p.suffix == ".pyc":
            continue
        files.append(p)
    return files


def scan_privacy(files: List[Path], source_root: Path, ws_common: Any) -> List[str]:
    """Scan files for personal paths, secrets, and private people/ references."""
    issues: List[str] = []
    for fpath in files:
        try:
            text = fpath.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        rel = fpath.name if source_root.is_file() else fpath.relative_to(source_root).as_posix()
        for lineno, line in enumerate(text.splitlines(), 1):
            if ws_common.PERSONAL_PATH_RE.search(line):
                issues.append(f"{rel}:{lineno}: personal absolute path detected")
            if ws_common.SECRET_RE.search(line):
                issues.append(f"{rel}:{lineno}: secret-shaped token detected")
            if PEOPLE_REF_RE.search(line):
                issues.append(f"{rel}:{lineno}: private people/ reference detected")
    return issues


def run_checks(
    ws_root: Path,
    source: Path,
    target_kind: str,
    repo: Optional[str],
    name_override: Optional[str],
    force: bool,
) -> Dict[str, Any]:
    """Run collision, privacy, and validate.py checks on the candidate artifact."""
    if not source.exists():
        raise SystemExit(f"error: source does not exist: {source}")

    is_skill = target_kind in ("agentkit-skill", "study-skill")
    if is_skill and not source.is_dir():
        raise SystemExit(f"error: {target_kind} requires a skill directory, got {source}")
    if not is_skill and not source.is_file():
        raise SystemExit(f"error: {target_kind} requires a markdown file, got {source}")

    ws_common, ws_validate = load_ws_tools(ws_root)
    target, unit_name = resolve_target(ws_root, source, target_kind, repo, name_override)

    errors: List[str] = []
    warnings: List[str] = []

    if target.exists() and not force:
        errors.append(f"collision: target already exists at {target} (pass --force to overwrite)")

    if target_kind == "agentkit-skill" and (ws_root / "studies").is_dir():
        for existing in (ws_root / "studies").glob(f"*/skills/{unit_name}"):
            warnings.append(f"note: study-scoped skill with same name exists at {existing}")

    files = iter_source_files(source)
    errors.extend(scan_privacy(files, source, ws_common))

    if is_skill:
        generated = target_kind == "study-skill"
        val_errors, val_warnings = ws_validate.check_skill(
            source, house=True, generated=generated
        )
        errors.extend(f"validate.py: {e}" for e in val_errors)
        warnings.extend(f"validate.py: {w}" for w in val_warnings)

    return {
        "ok": len(errors) == 0,
        "source": str(source),
        "target": str(target),
        "target_kind": target_kind,
        "files_count": len(files),
        "errors": errors,
        "warnings": warnings,
    }


def copy_artifact(source: Path, target: Path) -> List[str]:
    """Copy file or directory to target, normalizing text files to UTF-8 LF."""
    copied: List[str] = []
    if source.is_file():
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.suffix.lower() in TEXT_EXTS:
            text = source.read_text(encoding="utf-8").replace("\r\n", "\n")
            with target.open("w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
        else:
            shutil.copy2(source, target)
        copied.append(str(target))
        return copied

    for src_file in iter_source_files(source):
        rel = src_file.relative_to(source)
        dst_file = target / rel
        dst_file.parent.mkdir(parents=True, exist_ok=True)
        if src_file.suffix.lower() in TEXT_EXTS:
            text = src_file.read_text(encoding="utf-8").replace("\r\n", "\n")
            with dst_file.open("w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
        else:
            shutil.copy2(src_file, dst_file)
        copied.append(str(dst_file))
    return copied


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)

    for cmd_name in ("check", "promote"):
        p = sub.add_parser(cmd_name, help=f"{cmd_name} an artifact for gdh-wrkspace")
        p.add_argument("--source", type=Path, required=True, help="Source skill dir or markdown file")
        p.add_argument("--target-kind", choices=TARGET_KINDS, required=True, help="Destination kind per ADR 0001")
        p.add_argument("--repo", default=None, help="Repo slug <owner>__<repo> (required for study-* targets)")
        p.add_argument("--name", default=None, help="Override target unit name")
        p.add_argument("--workspace", type=Path, default=None, help="Path to gdh-wrkspace root")
        p.add_argument("--force", action="store_true", help="Allow overwriting an existing target")
        p.add_argument("--json", action="store_true", help="Emit JSON output")
        if cmd_name == "promote":
            p.add_argument("--apply", action="store_true", help="Write files to gdh-wrkspace (otherwise dry-run)")
    return ap


def main(argv: Optional[List[str]] = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)

    ws_root = find_workspace(args.workspace)
    report = run_checks(
        ws_root=ws_root,
        source=args.source.resolve(),
        target_kind=args.target_kind,
        repo=args.repo,
        name_override=args.name,
        force=args.force,
    )

    if args.command == "promote":
        if report["ok"] and args.apply:
            copied = copy_artifact(args.source.resolve(), Path(report["target"]))
            report["applied"] = True
            report["copied"] = copied
        else:
            report["applied"] = False

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        status = "PASS" if report["ok"] else "FAIL"
        print(f"[{status}] {report['target_kind']}: {report['source']} -> {report['target']}")
        for w in report["warnings"]:
            print(f"  W  {w}")
        for e in report["errors"]:
            print(f"  E  {e}")
        if args.command == "promote" and report["ok"]:
            if args.apply:
                print(f"Promoted {len(report.get('copied', []))} file(s) to {report['target']}")
            else:
                print("Dry-run only; re-run with --apply to copy files.")

    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
