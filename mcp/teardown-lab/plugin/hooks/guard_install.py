#!/usr/bin/env python3
"""Claude Code PreToolUse hook blocking unbaselined or out-of-stage package installs.

Reads PreToolUse JSON from stdin (or --check <cmd> for CLI verification).
Fail-closed on empty/malformed stdin payloads. Exits 2 with a message on
stderr to block, or exits 0 to allow. Standard library only (Python 3.9+).
"""
from __future__ import annotations

import argparse
import json
import re
import shlex
import sys
from pathlib import Path
from typing import Optional

STAGE_FOLDERS = {"staging", "active-teardown", "contributing", "_sandbox"}
SHELL_TOOLS = {"Bash", "run_shell_command", "shell"}

WRAPPERS = {"sudo", "env", "time", "nohup", "command", "nice", "arch"}
UNCONDITIONAL_RUNNERS = {
    "npx", "pnpx", "bunx", "uvx", "pipx",
    "make", "gmake", "cmake", "ninja", "just",
}
NPM_LIKE_VERBS = {
    "i", "install", "ci", "it", "cit", "add", "update", "up", "upgrade",
    "rebuild", "rb", "link", "dlx", "x", "create", "exec", "run",
    "run-script", "test", "start", "build", "pm",
}
YARN_VERBS = {
    "install", "i", "add", "up", "upgrade", "dlx", "rebuild",
    "link", "unlink", "exec", "run", "build", "test",
}
YARN_READONLY_SUBCMDS = {"info", "why", "list", "licenses", "config", "versions", "bin", "help", "--version", "-v"}
UV_VERBS = {"sync", "pip", "add", "remove", "lock", "venv", "run", "tool", "build"}
PIP_VERBS = {"install", "wheel", "download"}
PY_ENV_VERBS = {"install", "add", "update", "lock", "sync", "run", "build"}
CARGO_VERBS = {"build", "b", "install", "check", "c", "test", "t", "run", "r", "fetch", "update", "add", "bench"}
GO_VERBS = {"get", "install", "generate", "build", "run", "test"}
GO_MOD_VERBS = {"tidy", "download", "vendor"}

ALL_TRIGGER_EXES = (
    UNCONDITIONAL_RUNNERS
    | {"npm", "pnpm", "bun", "yarn", "uv", "pip", "pip3", "poetry", "pipenv", "pdm", "cargo", "go"}
)
SEGMENT_SPLIT_RE = re.compile(r"(?:&&|\|\||[;\n|&])")
ENV_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=.*")
DIRECT_SETUP_RE = re.compile(r"^(?:\./|/)?(?:configure|bootstrap|install\.sh|setup\.sh)$")
SHELL_SCRIPT_RE = re.compile(r"(?:^|/)(?:configure|bootstrap|.*(?:install|setup).*\.sh)$")


def _find_clones_root(path: Path) -> Optional[Path]:
    resolved = path.resolve()
    for base in [resolved] + list(resolved.parents):
        if base.name == "clones" and (
            (base / "staging").is_dir() or (base / "active-teardown").is_dir() or (base / "_sandbox").is_dir()
        ):
            return base
        if (base / "staging").is_dir() and (base / "active-teardown").is_dir() and (base / "_sandbox").is_dir():
            return base
    return None


def _split_unquoted_segments(command: str) -> list[list[str]]:
    """Split command into token lists on unquoted shell separators."""
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        return []

    segments: list[list[str]] = []
    cur: list[str] = []
    for tok in tokens:
        if tok in ("&&", "||", ";", "|", "&", "\n"):
            if cur:
                segments.append(cur)
                cur = []
        else:
            cur.append(tok)
    if cur:
        segments.append(cur)
    return segments


def _unwrap_shell_payloads(command: str, depth: int = 0) -> list[str]:
    """Return command along with any nested `sh/bash/zsh -c` script payloads."""
    results = [command]
    if depth >= 5:
        return results

    segments = _split_unquoted_segments(command)
    if not segments:
        for seg in SEGMENT_SPLIT_RE.split(command):
            seg = seg.strip().lstrip("(").rstrip(")")
            if not seg:
                continue
            try:
                segments.append(shlex.split(seg, posix=True))
            except ValueError:
                continue

    for tokens in segments:
        idx = 0
        while idx < len(tokens):
            tok = tokens[idx]
            if ENV_ASSIGN_RE.match(tok):
                idx += 1
                continue
            base = Path(tok).name
            if base in WRAPPERS:
                idx += 1
                while idx < len(tokens) and tokens[idx].startswith("-"):
                    idx += 1
                continue
            break

        if idx >= len(tokens):
            continue

        exe = Path(tokens[idx]).name
        if exe not in ("sh", "bash", "zsh"):
            continue

        rest = tokens[idx + 1 :]
        j = 0
        while j < len(rest):
            arg = rest[j]
            if arg.startswith("-") and not arg.startswith("--") and "c" in arg[1:]:
                if j + 1 < len(rest):
                    results.extend(_unwrap_shell_payloads(rest[j + 1], depth + 1))
                break
            if arg in ("-o", "+o"):
                j += 2
                continue
            if not arg.startswith("-"):
                break
            j += 1

    return results


def _extract_candidate_paths(command: str, cwd: Path) -> list[Path]:
    paths: list[Path] = [cwd]
    for subcmd in _unwrap_shell_payloads(command):
        try:
            tokens = shlex.split(subcmd, posix=True)
        except ValueError:
            tokens = subcmd.split()

        i = 0
        while i < len(tokens):
            tok = tokens[i]
            arg: Optional[str] = None
            if tok in ("cd", "-C", "--prefix", "--manifest-path", "--project", "--directory") and i + 1 < len(tokens):
                arg = tokens[i + 1]
                i += 2
            elif tok.startswith(("--prefix=", "--manifest-path=", "--project=", "--directory=")):
                arg = tok.split("=", 1)[1]
                i += 1
            elif tok.startswith("-C") and len(tok) > 2:
                arg = tok[2:]
                i += 1
            else:
                val = tok.split("=", 1)[1] if (tok.startswith("-") and "=" in tok) else tok
                if (
                    "clones/" in val
                    or val.startswith(("staging/", "active-teardown/", "contributing/"))
                ):
                    arg = val
                i += 1

            if not arg or arg in ("-", "~"):
                continue
            p = Path(arg).expanduser()
            if not p.is_absolute():
                p = cwd / p
            try:
                resolved = p.resolve()
                if tok.startswith("--manifest-path") or resolved.is_file():
                    resolved = resolved.parent
                paths.append(resolved)
            except OSError:
                pass
    return paths


def _first_positional(args: list[str], value_flags: set[str]) -> Optional[str]:
    skip_next = False
    for tok in args:
        if skip_next:
            skip_next = False
            continue
        if tok in value_flags:
            skip_next = True
            continue
        if tok.startswith("-"):
            continue
        return tok
    return None


def _segment_is_mutating(segment: str) -> bool:
    seg = segment.strip().lstrip("(").rstrip(")")
    if not seg:
        return False
    try:
        tokens = shlex.split(seg, posix=True)
    except ValueError:
        # Unclosed quotes with a known package manager/build binary: fail closed.
        return any(re.search(rf"\b{re.escape(exe)}\b", seg) for exe in ALL_TRIGGER_EXES)

    idx = 0
    while idx < len(tokens):
        tok = tokens[idx]
        if ENV_ASSIGN_RE.match(tok):
            idx += 1
            continue
        base = Path(tok).name
        if base in WRAPPERS:
            idx += 1
            while idx < len(tokens) and tokens[idx].startswith("-"):
                idx += 1
            continue
        break

    if idx >= len(tokens):
        return False

    cmd_tok = tokens[idx]
    exe = Path(cmd_tok).name
    rest = tokens[idx + 1 :]

    if DIRECT_SETUP_RE.match(cmd_tok) or DIRECT_SETUP_RE.match(exe):
        return True

    if exe in ("sh", "bash", "zsh"):
        for arg in rest:
            if arg.startswith("-"):
                continue
            return bool(SHELL_SCRIPT_RE.search(arg))
        return False

    if exe in ("python", "python3") or re.match(r"^python3\.\d+$", exe):
        if len(rest) >= 2 and rest[0] == "-m":
            mod = rest[1]
            if mod == "pip":
                sub = _first_positional(rest[2:], {"-c", "-r", "--requirement", "--target", "--prefix"})
                return sub in PIP_VERBS
            if mod in ("uv", "pipx", "poetry", "pdm", "build", "venv"):
                exe = mod
                rest = rest[2:]
            else:
                return False
        else:
            first_pos = _first_positional(rest, {"-c", "-m", "-W", "-X"})
            return bool(first_pos and Path(first_pos).name == "setup.py")

    if exe in UNCONDITIONAL_RUNNERS:
        return True

    if exe in ("npm", "pnpm", "bun"):
        sub = _first_positional(rest, {"--prefix", "-C", "--cwd", "--filter"})
        if sub is None:
            return False
        return sub in NPM_LIKE_VERBS

    if exe == "yarn":
        sub = _first_positional(rest, {"--cwd"})
        if sub is None:
            # Bare `yarn` (with or without flags like `--frozen-lockfile`) runs install,
            # unless it's strictly a version/help flag.
            return not any(f in ("--version", "-v", "--help", "-h") for f in rest)
        if sub in YARN_READONLY_SUBCMDS:
            return False
        return sub in YARN_VERBS

    if exe == "uv":
        sub = _first_positional(rest, {"--directory", "--project", "--python"})
        return sub in UV_VERBS

    if exe in ("pip", "pip3"):
        sub = _first_positional(rest, {"-c", "-r", "--requirement", "--target", "--prefix"})
        return sub in PIP_VERBS

    if exe in ("poetry", "pipenv", "pdm"):
        sub = _first_positional(rest, {"--directory", "-C"})
        return sub in PY_ENV_VERBS

    if exe == "cargo":
        sub = _first_positional(rest, {"--manifest-path", "--target-dir", "-p", "--package"})
        return sub in CARGO_VERBS

    if exe == "go":
        sub = _first_positional(rest, {"-C"})
        if sub in GO_VERBS:
            return True
        if sub == "mod":
            sub2 = _first_positional(rest[rest.index("mod") + 1 :], set())
            return sub2 in GO_MOD_VERBS
        return False

    return False


def _is_install_mutation(command: str) -> bool:
    for subcmd in _unwrap_shell_payloads(command):
        for segment in SEGMENT_SPLIT_RE.split(subcmd):
            if _segment_is_mutating(segment):
                return True
    return False


def check_command(command: str, cwd: Optional[Path] = None) -> Optional[str]:
    if not command or not _is_install_mutation(command):
        return None

    base_cwd = (cwd or Path.cwd()).resolve()
    for candidate in _extract_candidate_paths(command, base_cwd):
        clones_root = _find_clones_root(candidate)
        if clones_root is None:
            continue
        try:
            rel_parts = candidate.relative_to(clones_root).parts
        except ValueError:
            continue
        if not rel_parts:
            continue

        top = rel_parts[0]
        if top == "staging":
            return "Blocked: package installs and builds are forbidden inside clones/staging/; move the clone to active-teardown/ first."

        if top not in STAGE_FOLDERS and not top.startswith("."):
            return f"Blocked: {top} is a root clone in clones/; move it into active-teardown/ and snapshot a baseline before installing."

        if top == "active-teardown" and len(rel_parts) >= 2:
            slug = rel_parts[1]
            baseline = clones_root / "_sandbox" / "baselines" / f"active-teardown--{slug}.json"
            if not baseline.is_file():
                return f"Blocked: capture a baseline first with install_audit.py snapshot active-teardown/{slug}"

    return None


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", help="check a command string directly instead of reading stdin JSON")
    ap.add_argument("--cwd", type=Path, default=None, help="working directory for --check")
    args = ap.parse_args(argv)

    if args.check is not None:
        reason = check_command(args.check, cwd=args.cwd)
        if reason:
            print(reason, file=sys.stderr)
            return 2
        return 0

    raw = sys.stdin.read().strip()
    if not raw:
        print("Blocked: guard_install.py received empty PreToolUse payload (fail-closed).", file=sys.stderr)
        return 2
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        print(f"Blocked: guard_install.py received invalid JSON payload ({exc}) (fail-closed).", file=sys.stderr)
        return 2
    if not isinstance(payload, dict):
        print("Blocked: guard_install.py payload must be a JSON object (fail-closed).", file=sys.stderr)
        return 2

    tool_name = payload.get("tool_name")
    if tool_name and tool_name not in SHELL_TOOLS:
        return 0

    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict) or not isinstance(tool_input.get("command"), str):
        print("Blocked: guard_install.py payload missing string tool_input.command (fail-closed).", file=sys.stderr)
        return 2

    command = tool_input["command"]
    cwd_raw = payload.get("cwd")
    cwd = Path(cwd_raw).expanduser() if isinstance(cwd_raw, str) and cwd_raw else None

    reason = check_command(command, cwd=cwd)
    if reason:
        print(reason, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
