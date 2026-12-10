"""Workspace resolution, clone lookup, locking, atomic I/O, and license detection.

Standard library only (Python 3.9+). Never embeds personal absolute paths.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterator, Optional, Tuple

CLONE_STAGES = ("active-teardown", "staging", "contributing")
LEGACY_SLUGS = frozenset({
    "comfy-org__comfy-mcp",
    "kanakkholwal__baby-ui",
    "kanakkholwal__college-ecosystem",
    "kanakkholwal__orbit",
})


class HarvesterError(RuntimeError):
    """Base exception for teardown-lab library errors."""


class CloneNotFoundError(HarvesterError):
    """Raised when a requested clone slug or path cannot be found."""


class PathBoundaryError(HarvesterError):
    """Raised when a path escapes the allowed workspace or repository boundary."""


class GitCommandError(HarvesterError):
    """Raised when a required git subprocess fails."""


class ValidationFailedError(HarvesterError):
    """Raised when schema, card, or skill validation fails."""


class LicenseGateError(HarvesterError):
    """Raised when a repository license blocks or restricts card export."""


class CitationGateError(HarvesterError):
    """Raised when citations fail independence or git-show verification."""


class TaintedCardError(HarvesterError):
    """Raised when a card flagged for prompt injection is exported without override."""


LICENSE_FILES = ("LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING", "COPYING.md", "COPYING.txt")
LICENSE_PATTERNS = (
    ("MIT", re.compile(r"\bMIT\s+License\b|Permission is hereby granted, free of charge", re.IGNORECASE)),
    ("Apache-2.0", re.compile(r"Apache\s+License[^\n]*Version\s+2\.0", re.IGNORECASE)),
    ("AGPL-3.0", re.compile(r"GNU\s+AFFERO\s+GENERAL\s+PUBLIC\s+LICENSE[^\n]*Version\s+3", re.IGNORECASE)),
    ("LGPL-3.0", re.compile(r"GNU\s+LESSER\s+GENERAL\s+PUBLIC\s+LICENSE[^\n]*Version\s+3", re.IGNORECASE)),
    ("LGPL-2.1", re.compile(r"GNU\s+LESSER\s+GENERAL\s+PUBLIC\s+LICENSE[^\n]*Version\s+2\.1", re.IGNORECASE)),
    ("GPL-3.0", re.compile(r"GNU\s+GENERAL\s+PUBLIC\s+LICENSE[^\n]*Version\s+3", re.IGNORECASE)),
    ("GPL-2.0", re.compile(r"GNU\s+GENERAL\s+PUBLIC\s+LICENSE[^\n]*Version\s+2", re.IGNORECASE)),
    ("BSD-3-Clause", re.compile(r"Redistribution and use in source and binary forms.*neither the name of", re.IGNORECASE | re.DOTALL)),
    ("BSD-2-Clause", re.compile(r"Redistribution and use in source and binary forms.*2\.\s*Redistributions in binary form", re.IGNORECASE | re.DOTALL)),
    ("0BSD", re.compile(r"\bZero-Clause\s+BSD\b|\bBSD\s+Zero\s+Clause\b|\b0BSD\b", re.IGNORECASE)),
    ("ISC", re.compile(r"\bISC\s+License\b", re.IGNORECASE)),
    ("MPL-2.0", re.compile(r"Mozilla\s+Public\s+License[^\n]*2\.0", re.IGNORECASE)),
    ("Unlicense", re.compile(r"This is free and unencumbered software released into the public domain", re.IGNORECASE)),
)
_PROPRIETARY_RE = re.compile(r"\bAll\s+rights\s+reserved\b|\bProprietary\b", re.IGNORECASE)

_PERMISSIVE_SPDX: Dict[str, Tuple[str, bool]] = {
    "mit": ("MIT", True),
    "apache-2.0": ("Apache-2.0", True),
    "bsd-3-clause": ("BSD-3-Clause", True),
    "bsd-2-clause": ("BSD-2-Clause", True),
    "isc": ("ISC", True),
    "unlicense": ("Unlicense", False),
    "0bsd": ("0BSD", False),
}

_COPYLEFT_SPDX: Dict[str, str] = {
    "mpl-2.0": "MPL-2.0",
    "lgpl-3.0": "LGPL-3.0",
    "lgpl-2.1": "LGPL-2.1",
    "gpl-3.0": "GPL-3.0",
    "gpl-2.0": "GPL-2.0",
    "agpl-3.0": "AGPL-3.0",
}


@dataclass(frozen=True)
class Workspace:
    td_root: Path
    repos_dir: Path
    clones_dir: Path
    sandbox_dir: Path
    scans_dir: Path
    mine_dir: Path
    baselines_dir: Path
    upstream_studies_dir: Optional[Path]


def _build_workspace(td_root: Path, clones_dir: Path) -> Workspace:
    sandbox_dir = clones_dir / "_sandbox"
    upstream_cand = td_root.parents[2] / "gdh-wrkspace" / "studies" if len(td_root.parents) >= 3 else None
    upstream = upstream_cand if (upstream_cand and upstream_cand.is_dir()) else None
    return Workspace(
        td_root=td_root,
        repos_dir=td_root / "repos",
        clones_dir=clones_dir,
        sandbox_dir=sandbox_dir,
        scans_dir=sandbox_dir / "scans",
        mine_dir=sandbox_dir / "mine",
        baselines_dir=sandbox_dir / "baselines",
        upstream_studies_dir=upstream,
    )


def _is_packaged_install(path: Path) -> bool:
    posix = path.as_posix()
    if "site-packages" in path.parts:
        return True
    if ".claude/plugins/cache" in posix or "uv/tools" in posix:
        return True
    return False


def resolve_workspace(explicit_home: Optional[Path] = None) -> Workspace:
    """Resolve the teardown-lab workspace without creating directories."""
    if explicit_home is not None:
        base = Path(explicit_home).expanduser().resolve()
        if (base / "projects" / "teardown-lab").is_dir():
            return _build_workspace(base / "projects" / "teardown-lab", base / "clones")
        if (base / "repos").is_dir() and (base / "clones").is_dir():
            return _build_workspace(base, base / "clones")
        if (base / "repos").is_dir() and len(base.parents) >= 2 and (base.parents[1] / "clones").is_dir():
            return _build_workspace(base, base.parents[1] / "clones")
        return _build_workspace(base, base / "clones")

    env_home = os.environ.get("TEARDOWN_LAB_HOME")
    if env_home:
        base = Path(env_home).expanduser().resolve()
        if (base / "projects" / "teardown-lab").is_dir():
            return _build_workspace(base / "projects" / "teardown-lab", base / "clones")
        if (base / "repos").is_dir() and (base / "clones").is_dir():
            return _build_workspace(base, base / "clones")
        if (base / "repos").is_dir() and len(base.parents) >= 2 and (base.parents[1] / "clones").is_dir():
            return _build_workspace(base, base.parents[1] / "clones")
        return _build_workspace(base, base / "clones")

    here = Path(__file__).resolve()
    if not _is_packaged_install(here):
        for cand in [here] + list(here.parents):
            if (
                (cand / "core").is_dir()
                and cand.parent.name == "projects"
                and (cand.parent.parent / "clones").is_dir()
                and os.access(cand, os.W_OK)
            ):
                return _build_workspace(cand, cand.parent.parent / "clones")

    fallback = (Path.home() / ".teardown-lab").resolve()
    return _build_workspace(fallback, fallback / "clones")


def is_safe_repo_file(repo_root: Path, candidate_path: Path) -> bool:
    """Return True iff candidate_path resolves inside repo_root with no symlinks inside repo_root."""
    try:
        root_res = repo_root.resolve()
    except OSError:
        return False

    cand = candidate_path if candidate_path.is_absolute() else (repo_root / candidate_path)
    try:
        cand_res = cand.resolve()
        cand_res.relative_to(root_res)
    except (OSError, ValueError):
        return False

    rel: Optional[Path] = None
    cur: Optional[Path] = None
    for base in (repo_root, root_res):
        try:
            rel = cand.relative_to(base)
            cur = base
            break
        except ValueError:
            continue
    if rel is None or cur is None:
        return False

    for part in rel.parts:
        if part in ("", "."):
            continue
        if part == "..":
            return False
        cur = cur / part
        try:
            if cur.is_symlink():
                return False
        except OSError:
            return False
    return True


def resolve_clone(
    ws: Workspace,
    target: str,
    *,
    allow_external: bool = False,
) -> Tuple[str, Path, str]:
    """Resolve a clone target to (slug, resolved_path, stage).

    Rejects paths outside ``ws.clones_dir`` with ``PathBoundaryError`` unless
    ``allow_external=True``.
    """
    clones_res = ws.clones_dir.resolve()
    cand = Path(target).expanduser()

    if not cand.is_absolute():
        rel_cand = (ws.clones_dir / target).expanduser()
        if rel_cand.is_dir():
            resolved = rel_cand.resolve()
            try:
                resolved.relative_to(clones_res)
            except ValueError as exc:
                if not allow_external:
                    raise PathBoundaryError(f"clone path outside workspace clones_dir: {target}") from exc
            return resolved.name, resolved, resolved.parent.name

        for stage in CLONE_STAGES:
            staged = ws.clones_dir / stage / target
            if staged.is_dir():
                resolved = staged.resolve()
                try:
                    resolved.relative_to(clones_res)
                except ValueError as exc:
                    if not allow_external:
                        raise PathBoundaryError(f"clone path outside workspace clones_dir: {target}") from exc
                return resolved.name, resolved, stage

    if cand.is_dir():
        resolved = cand.resolve()
        try:
            resolved.relative_to(clones_res)
            return resolved.name, resolved, resolved.parent.name
        except ValueError as exc:
            if not allow_external:
                raise PathBoundaryError(f"clone path outside workspace clones_dir: {target}") from exc
            return resolved.name, resolved, resolved.parent.name

    if cand.is_absolute() and not allow_external:
        try:
            cand.resolve().relative_to(clones_res)
        except ValueError as exc:
            raise PathBoundaryError(f"clone path outside workspace clones_dir: {target}") from exc

    raise CloneNotFoundError(f"clone target not found: {target}")


_LOCK_GUARD = threading.Lock()
_ACTIVE_LOCKS: Dict[Tuple[int, Path], int] = {}


@contextmanager
def repo_lock(repo_dir: Path) -> Iterator[None]:
    """Re-entrant advisory file lock (.harvester.lock) for concurrent writes."""
    repo_dir.mkdir(parents=True, exist_ok=True)
    key = (threading.get_ident(), repo_dir.resolve())
    with _LOCK_GUARD:
        depth = _ACTIVE_LOCKS.get(key, 0)
        if depth > 0:
            _ACTIVE_LOCKS[key] = depth + 1
            reentrant = True
        else:
            reentrant = False

    if reentrant:
        try:
            yield
        finally:
            with _LOCK_GUARD:
                cur = _ACTIVE_LOCKS.get(key, 1) - 1
                if cur <= 0:
                    _ACTIVE_LOCKS.pop(key, None)
                else:
                    _ACTIVE_LOCKS[key] = cur
        return

    lock_path = repo_dir / ".harvester.lock"
    with lock_path.open("a+b") as fh:
        if os.name == "nt":
            import msvcrt  # type: ignore

            msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)  # type: ignore[attr-defined]
            with _LOCK_GUARD:
                _ACTIVE_LOCKS[key] = 1
            try:
                yield
            finally:
                with _LOCK_GUARD:
                    _ACTIVE_LOCKS.pop(key, None)
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)  # type: ignore[attr-defined]
        else:
            import fcntl

            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
            with _LOCK_GUARD:
                _ACTIVE_LOCKS[key] = 1
            try:
                yield
            finally:
                with _LOCK_GUARD:
                    _ACTIVE_LOCKS.pop(key, None)
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


def run_git(repo: Path, *args: str, timeout: int = 10) -> Tuple[int, str]:
    try:
        res = subprocess.run(
            ["git", "-C", str(repo), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
        return res.returncode, res.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return 1, ""


def detect_license(repo: Path) -> str:
    for fname in LICENSE_FILES:
        lp = repo / fname
        if lp.is_file():
            try:
                text = lp.read_text(encoding="utf-8", errors="replace")[:8192]
            except OSError:
                continue
            for spdx, rx in LICENSE_PATTERNS:
                if rx.search(text):
                    return spdx
            if _PROPRIETARY_RE.search(text):
                return "Proprietary"
            return "custom"

    pkg = repo / "package.json"
    if pkg.is_file():
        try:
            data = json.loads(pkg.read_text(encoding="utf-8", errors="replace"))
            lic = data.get("license")
            if isinstance(lic, str) and lic.strip():
                val = lic.strip()
                if _PROPRIETARY_RE.search(val) or val.upper() == "UNLICENSED":
                    return "Proprietary"
                return val
        except (OSError, json.JSONDecodeError):
            pass

    pyp = repo / "pyproject.toml"
    if pyp.is_file():
        try:
            text = pyp.read_text(encoding="utf-8", errors="replace")
            m = re.search(r'^\s*license\s*=\s*(?:\{\s*text\s*=\s*)?["\']([^"\']+)["\']', text, re.MULTILINE)
            if m:
                val = m.group(1).strip()
                if _PROPRIETARY_RE.search(val):
                    return "Proprietary"
                return val
        except OSError:
            pass

    return "missing"


def classify_license(spdx_or_label: str) -> dict:
    """Classify an SPDX identifier or license label into permissive, copyleft, or blocked."""
    raw = str(spdx_or_label or "").strip()
    key = raw.lower()

    if key in _PERMISSIVE_SPDX:
        spdx, req_attr = _PERMISSIVE_SPDX[key]
        return {
            "spdx": spdx,
            "tier": "permissive",
            "requires_attribution": req_attr,
            "warning": None,
        }

    if key in _COPYLEFT_SPDX or any(key.startswith(p) for p in ("gpl-", "lgpl-", "agpl-", "mpl-")):
        spdx = _COPYLEFT_SPDX.get(key, raw)
        return {
            "spdx": spdx,
            "tier": "copyleft",
            "requires_attribution": True,
            "warning": f"Copyleft license ({spdx}): requires attribution and blocks upstream graduation.",
        }

    label = raw or "missing"
    return {
        "spdx": label,
        "tier": "blocked",
        "requires_attribution": label.lower() in ("proprietary", "custom"),
        "warning": f"Blocked license ({label}): cannot export or graduate.",
    }


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=str(path.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, path)
    except BaseException:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def write_json(path: Path, payload: object) -> None:
    text = json.dumps(payload, indent=2) + "\n"
    _atomic_write_text(path, text)


def write_jsonl(path: Path, rows: list) -> None:
    text = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    _atomic_write_text(path, text)


def read_json(path: Path) -> dict:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}
