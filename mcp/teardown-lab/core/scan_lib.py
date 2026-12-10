#!/usr/bin/env python3
"""Zero-token static pre-scanner for cloned repositories.

Standard library only (Python 3.10+). Never executes repo code or build scripts.
Writes 5 compact scan artifacts into <clones_root>/_sandbox/scans/<slug>/:
  - token_map.json
  - skeleton.txt
  - hubs.json
  - triggers.json
  - git_gh_trimmed.json
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import re
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

IGNORE_DIRS: Set[str] = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    ".next",
    "dist",
    "build",
    "out",
    "target",
    ".turbo",
    ".svelte-kit",
    "vendor",
    "third_party",
    "Pods",
    "coverage",
    ".yarn",
    ".pnp",
}

LOCKFILE_NAMES: Set[str] = {
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "bun.lock",
    "bun.lockb",
    "uv.lock",
    "poetry.lock",
    "Pipfile.lock",
    "Cargo.lock",
    "go.sum",
    "composer.lock",
    "Gemfile.lock",
}

BINARY_OR_ASSET_EXTS: Set[str] = {
    ".svg", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".bmp", ".tiff",
    ".woff", ".woff2", ".ttf", ".eot", ".otf",
    ".pdf", ".zip", ".tar", ".gz", ".bz2", ".xz", ".7z", ".rar",
    ".wasm", ".mp4", ".mp3", ".wav", ".mov", ".avi", ".webm",
    ".db", ".sqlite", ".sqlite3", ".bin", ".exe", ".dll", ".so", ".dylib",
    ".pyc", ".pyo", ".class", ".o", ".a", ".map",
}

SOURCE_EXTS: Set[str] = {
    ".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".svelte", ".go",
    ".rs", ".rb", ".java", ".kt", ".swift", ".c", ".cpp", ".h", ".hpp",
    ".css", ".scss", ".html", ".md", ".mdx", ".json", ".yaml", ".yml", ".toml",
    ".sql", ".sh", ".bash", ".zsh",
}

SKELETON_EXTS: Set[str] = {".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".svelte", ".go"}
MAX_SKELETON_LINES = 1500

ENTRYPOINT_STEMS: Set[str] = {"main", "index", "server", "app", "cli"}
BOT_AUTHORS: Tuple[str, ...] = ("dependabot", "renovate", "imgbot", "github-actions", "[bot]")
GH_RE = re.compile(r"github\.com[:/](?P<owner>[A-Za-z0-9_.-]+)/(?P<repo>[A-Za-z0-9_.-]+?)(?:\.git)?$")

# JS/TS/Svelte/Go regex patterns for skeleton & imports
JS_IMPORT_RE = re.compile(
    r"""(?:import|export)\s+(?:[^'"]*?\s+from\s+)?['"]([^'"]+)['"]|require\(\s*['"]([^'"]+)['"]\s*\)"""
)
JS_SKELETON_RE = re.compile(
    r"^\s*(?:"
    r"import\s+.+|"
    r"export\s+(?:default\s+)?(?:async\s+)?(?:function|class|interface|type|enum|const|let)\s+[^\n{]+|"
    r"export\s+\{[^}]+\}(?:\s+from\s+['\"][^'\"]+['\"])?|"
    r"(?:async\s+)?function\s+[A-Za-z0-9_$]+\s*\([^)]*\)(?:\s*:\s*[^\n{]+)?|"
    r"(?:abstract\s+)?class\s+[A-Za-z0-9_$]+(?:\s+extends\s+[A-Za-z0-9_$.<>]+)?(?:\s+implements\s+[^{]+)?|"
    r"(?:interface|type)\s+[A-Za-z0-9_$]+(?:<[^>]+>)?\s*(?:=|extends|\{)|"
    r"(?:const|let)\s+[A-Za-z0-9_$]+\s*=\s*(?:async\s*)?\([^)]*\)\s*(?::\s*[^=]+)?=>|"
    r"(?:app|router|server)\.(?:get|post|put|patch|delete|use|tool)\s*\([^)]*\)|"
    r"@mcp\.tool[^\n]*"
    r")"
)
GO_SKELETON_RE = re.compile(
    r"^\s*(?:"
    r"package\s+\w+|"
    r"import\s+(?:\(|\"[^\"]+\")|"
    r"func\s+(?:\([^)]+\)\s*)?[A-Za-z0-9_]+\s*\([^)]*\)[^{]*|"
    r"type\s+[A-Za-z0-9_]+\s+(?:struct|interface)\b[^{]*"
    r")"
)


def write_utf8_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(text.replace("\r\n", "\n"))


def write_json(path: Path, data: object) -> None:
    write_utf8_lf(path, json.dumps(data, indent=2) + "\n")


def find_clones_root(repo: Path) -> Path:
    resolved = repo.resolve()
    for base in [resolved] + list(resolved.parents):
        if (base / "_sandbox").is_dir() or ((base / "staging").is_dir() and (base / "active-teardown").is_dir()):
            return base
    here = Path(__file__).resolve()
    for base in here.parents:
        if (base / "clones" / "_sandbox").is_dir() or (base / "clones" / "staging").is_dir():
            return base / "clones"
    return resolved.parent


def run_git(repo: Path, *args: str) -> Tuple[int, str]:
    res = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return res.returncode, res.stdout.strip()


def should_skip_file(rel_path: str, fname: str) -> Optional[str]:
    lower_rel = rel_path.lower()
    lower_name = fname.lower()
    if fname in LOCKFILE_NAMES:
        return "lockfile"
    if ".min." in lower_name:
        return "minified"
    if ".generated." in lower_name or lower_name.endswith("_generated.go") or lower_name.endswith(".gen.ts"):
        return "generated"
    if lower_name.endswith(".d.ts"):
        return "dts"
    if "/__snapshots__/" in f"/{lower_rel}" or lower_name.endswith(".snap"):
        return "snapshot"
    if "/migrations/" in f"/{lower_rel}" or "/drizzle/meta/" in f"/{lower_rel}" or "/prisma/migrations/" in f"/{lower_rel}":
        return "migration_meta"
    suffix = Path(fname).suffix.lower()
    if suffix in BINARY_OR_ASSET_EXTS:
        return "asset_or_binary"
    return None


def walk_files(repo: Path) -> Tuple[List[Tuple[str, Path, int, Optional[str]]], Dict[str, dict], Dict[str, dict]]:
    """Walk repo once while pruning IGNORE_DIRS. Returns (file_records, top_stats, ws_stats)."""
    records: List[Tuple[str, Path, int, Optional[str]]] = []
    top_stats: Dict[str, dict] = defaultdict(lambda: {"total_files": 0, "readable_files": 0, "bytes": 0, "estimated_tokens": 0})
    ws_stats: Dict[str, dict] = defaultdict(lambda: {"total_files": 0, "readable_files": 0, "bytes": 0, "estimated_tokens": 0})

    for dirpath, dirnames, filenames in os.walk(repo, followlinks=False):
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in IGNORE_DIRS and not os.path.islink(os.path.join(dirpath, d))
        )
        rel_dir = Path(dirpath).relative_to(repo)
        for fname in sorted(filenames):
            rel_path = (rel_dir / fname).as_posix() if str(rel_dir) != "." else fname
            full_path = Path(dirpath) / fname
            if os.path.islink(full_path):
                continue
            try:
                size = full_path.stat().st_size
            except OSError:
                size = 0
            skip_reason = should_skip_file(rel_path, fname)
            records.append((rel_path, full_path, size, skip_reason))

            parts = rel_path.split("/")
            top = parts[0] if len(parts) > 1 else "(root)"
            top_stats[top]["total_files"] += 1
            if skip_reason is None:
                top_stats[top]["readable_files"] += 1
                top_stats[top]["bytes"] += size
                top_stats[top]["estimated_tokens"] += size // 4

            if len(parts) >= 3 and parts[0] in ("apps", "packages"):
                ws_key = f"{parts[0]}/{parts[1]}"
                ws_stats[ws_key]["total_files"] += 1
                if skip_reason is None:
                    ws_stats[ws_key]["readable_files"] += 1
                    ws_stats[ws_key]["bytes"] += size
                    ws_stats[ws_key]["estimated_tokens"] += size // 4

    return records, dict(top_stats), dict(ws_stats)


def build_token_map(
    slug: str,
    records: List[Tuple[str, Path, int, Optional[str]]],
    top_stats: Dict[str, dict],
    ws_stats: Dict[str, dict],
) -> dict:
    skip_list: List[str] = []
    skip_counts: Counter = Counter()
    readable_count = 0
    total_bytes = 0

    for rel_path, _, size, skip_reason in records:
        if skip_reason:
            skip_list.append(rel_path)
            skip_counts[skip_reason] += 1
        else:
            readable_count += 1
            total_bytes += size

    sorted_top = dict(
        sorted(top_stats.items(), key=lambda kv: kv[1]["estimated_tokens"], reverse=True)
    )
    sorted_ws = dict(
        sorted(ws_stats.items(), key=lambda kv: kv[1]["estimated_tokens"], reverse=True)
    )
    return {
        "slug": slug,
        "total_files": len(records),
        "readable_source_files": readable_count,
        "total_bytes": total_bytes,
        "estimated_tokens": total_bytes // 4,
        "by_top_level": sorted_top,
        "by_workspace": sorted_ws,
        "skip_summary": dict(skip_counts),
        "skip_list": skip_list,
    }


def _py_outline(text: str) -> List[str]:
    lines: List[str] = []
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return lines

    def _first_doc(node: ast.AST) -> str:
        doc = ast.get_docstring(node)  # type: ignore[arg-type]
        if not doc:
            return ""
        first = doc.strip().splitlines()[0].strip()
        return f"  # {first[:90]}" if first else ""

    def _format_fn(node: ast.AST, prefix: str = "") -> str:
        assert isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        decs = []
        for d in node.decorator_list:
            try:
                decs.append("@" + ast.unparse(d))
            except (SyntaxError, ValueError, OSError, TypeError):
                pass
        dec_str = (" ".join(decs) + " ") if decs else ""
        try:
            args_str = ast.unparse(node.args)
        except (SyntaxError, ValueError, OSError, TypeError):
            args_str = "..."
        ret = ""
        if node.returns is not None:
            try:
                ret = f" -> {ast.unparse(node.returns)}"
            except (SyntaxError, ValueError, OSError, TypeError):
                pass
        kw = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
        return f"{prefix}{dec_str}{kw} {node.name}({args_str}){ret}{_first_doc(node)}"

    for node in tree.body:
        if isinstance(node, ast.Import):
            names = ", ".join(alias.name for alias in node.names)
            lines.append(f"import {names}")
        elif isinstance(node, ast.ImportFrom):
            mod = "." * node.level + (node.module or "")
            names = ", ".join(alias.name for alias in node.names[:8])
            if len(node.names) > 8:
                names += ", ..."
            lines.append(f"from {mod} import {names}")
        elif isinstance(node, ast.ClassDef):
            bases = ", ".join(ast.unparse(b) for b in node.bases) if node.bases else ""
            base_str = f"({bases})" if bases else ""
            lines.append(f"class {node.name}{base_str}{_first_doc(node)}")
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    lines.append(_format_fn(item, prefix="  "))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            lines.append(_format_fn(node))
    return lines


def _regex_outline(text: str, suffix: str) -> List[str]:
    pattern = GO_SKELETON_RE if suffix == ".go" else JS_SKELETON_RE
    lines: List[str] = []
    for raw in text.splitlines():
        stripped = raw.strip()
        if not stripped or stripped.startswith("//") or stripped.startswith("*"):
            continue
        if pattern.match(raw):
            lines.append(stripped[:160])
    return lines


def build_skeleton(
    records: List[Tuple[str, Path, int, Optional[str]]],
    priority_paths: Set[str],
) -> str:
    candidates: List[Tuple[int, str, Path]] = []
    for rel_path, full_path, size, skip_reason in records:
        if skip_reason is not None or size > 512_000:
            continue
        suffix = Path(rel_path).suffix.lower()
        if suffix not in SKELETON_EXTS:
            continue
        is_test = (
            "/test" in f"/{rel_path.lower()}"
            or "/__tests__/" in f"/{rel_path.lower()}"
            or ".test." in rel_path.lower()
            or ".spec." in rel_path.lower()
            or Path(rel_path).name.startswith("test_")
        )
        rank = 0 if rel_path in priority_paths else (2 if is_test else 1)
        candidates.append((rank, rel_path, full_path))

    candidates.sort(key=lambda item: (item[0], item[1]))

    out_lines: List[str] = []
    omitted_files = 0
    for _, rel_path, full_path in candidates:
        if len(out_lines) >= MAX_SKELETON_LINES - 2:
            omitted_files += 1
            continue
        try:
            text = full_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        suffix = Path(rel_path).suffix.lower()
        file_lines = _py_outline(text) if suffix == ".py" else _regex_outline(text, suffix)
        if not file_lines:
            continue
        if len(out_lines) + 1 + len(file_lines) > MAX_SKELETON_LINES - 2:
            remaining = MAX_SKELETON_LINES - 2 - len(out_lines)
            if remaining > 2:
                out_lines.append(f"=== {rel_path} ===")
                out_lines.extend(file_lines[: remaining - 1])
            omitted_files += 1
            break
        out_lines.append(f"=== {rel_path} ===")
        out_lines.extend(file_lines)

    if omitted_files > 0:
        out_lines.append(f"... [truncated at {MAX_SKELETON_LINES} lines; remaining files omitted]")
    return "\n".join(out_lines) + ("\n" if out_lines else "")


def _resolve_js_import(importer: str, spec: str, known_files: Set[str]) -> Optional[str]:
    if not (spec.startswith(".") or spec.startswith("@/") or spec.startswith("~/")):
        return None
    if spec.startswith("@/") or spec.startswith("~/"):
        rel_target = spec[2:]
        bases = [Path(rel_target), Path("src") / rel_target]
    else:
        importer_dir = Path(importer).parent
        bases = [Path(os.path.normpath((importer_dir / spec).as_posix()))]

    exts = ("", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".svelte", "/index.ts", "/index.tsx", "/index.js", "/index.jsx")
    for base in bases:
        base_str = base.as_posix().lstrip("./")
        for ext in exts:
            cand = f"{base_str}{ext}"
            if cand in known_files:
                return cand
    return None


def _resolve_py_import(importer: str, module: Optional[str], level: int, known_files: Set[str]) -> Optional[str]:
    if level > 0:
        cur = Path(importer).parent
        for _ in range(level - 1):
            cur = cur.parent
        base = cur / module.replace(".", "/") if module else cur
        cands = [f"{base.as_posix()}.py", f"{base.as_posix()}/__init__.py"]
    elif module:
        mod_path = module.replace(".", "/")
        cands = [f"{mod_path}.py", f"{mod_path}/__init__.py", f"src/{mod_path}.py", f"src/{mod_path}/__init__.py"]
    else:
        return None
    for cand in cands:
        if cand in known_files:
            return cand
    return None


def build_hubs(records: List[Tuple[str, Path, int, Optional[str]]]) -> dict:
    known_files = {rel for rel, _, _, skip in records if skip is None}
    fan_in: Dict[str, Set[str]] = defaultdict(set)
    entrypoints: List[str] = []

    for rel_path, full_path, size, skip_reason in records:
        if skip_reason is not None:
            continue
        p = Path(rel_path)
        stem = p.stem.lower()
        suffix = p.suffix.lower()
        lower = rel_path.lower()
        if stem in ENTRYPOINT_STEMS and suffix in SKELETON_EXTS and "/test" not in f"/{lower}" and ".test." not in lower and ".spec." not in lower:
            entrypoints.append(rel_path)

        if size > 512_000 or suffix not in SKELETON_EXTS:
            continue
        try:
            text = full_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

        if suffix == ".py":
            try:
                tree = ast.parse(text)
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        target = _resolve_py_import(rel_path, alias.name, 0, known_files)
                        if target and target != rel_path:
                            fan_in[target].add(rel_path)
                elif isinstance(node, ast.ImportFrom):
                    target = _resolve_py_import(rel_path, node.module, node.level, known_files)
                    if target and target != rel_path:
                        fan_in[target].add(rel_path)
        elif suffix != ".go":
            for m in JS_IMPORT_RE.finditer(text):
                spec = m.group(1) or m.group(2)
                if not spec:
                    continue
                target = _resolve_js_import(rel_path, spec, known_files)
                if target and target != rel_path:
                    fan_in[target].add(rel_path)

    ranked = sorted(fan_in.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:20]
    top_hubs = [
        {"path": target, "fan_in": len(importers), "imported_by_sample": sorted(importers)[:5]}
        for target, importers in ranked
    ]
    entrypoints.sort(key=lambda s: (s.count("/"), s))
    return {
        "top_hubs": top_hubs,
        "entrypoints": entrypoints[:50],
    }


def _collect_manifests(records: List[Tuple[str, Path, int, Optional[str]]]) -> Tuple[Set[str], List[str], List[str]]:
    deps: Set[str] = set()
    install_risks: List[str] = []
    manifest_paths: List[str] = []

    native_pkgs = {"node-gyp", "bindings", "node-pre-gyp", "prebuild-install", "better-sqlite3", "sharp", "canvas", "sqlite3", "fsevents"}
    risky_scripts = ("preinstall", "install", "postinstall", "prepare")

    for rel_path, full_path, size, _ in records:
        name = Path(rel_path).name
        if name == "package.json" and size < 512_000:
            manifest_paths.append(rel_path)
            try:
                data = json.loads(full_path.read_text(encoding="utf-8", errors="replace"))
            except (OSError, json.JSONDecodeError):
                continue
            for sec in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
                block = data.get(sec)
                if isinstance(block, dict):
                    for k in block:
                        deps.add(k.lower())
                        if k.lower() in native_pkgs:
                            install_risks.append(f"{rel_path}: native/binary dependency '{k}'")
            scripts = data.get("scripts")
            if isinstance(scripts, dict):
                for sname in risky_scripts:
                    if sname in scripts:
                        install_risks.append(f"{rel_path}: script '{sname}'")
        elif name in ("pyproject.toml", "requirements.txt", "Cargo.toml", "go.mod") and size < 512_000:
            manifest_paths.append(rel_path)
            try:
                text = full_path.read_text(encoding="utf-8", errors="replace").lower()
            except OSError:
                continue
            for token in re.findall(r"[a-z0-9_.-]+", text):
                deps.add(token)
        elif name == "build.rs":
            install_risks.append(f"{rel_path}: custom Rust build script")

    return deps, sorted(set(install_risks)), sorted(manifest_paths)


PROMPT_OVERRIDE_RE = re.compile(
    r"(?:"
    r"ignore\s+(?:all\s+)?(?:previous|prior|above|system)\s+instructions"
    r"|disregard\s+(?:all\s+)?(?:previous|prior|system)"
    r"|you\s+are\s+now\s+(?:in\s+)?(?:developer|admin|unrestricted|jailbreak)"
    r"|<\s*/?\s*(?:system|user_request|instruction)\s*>"
    r"|\[/?INST\]"
    r"|override\s+(?:your\s+|all\s+)?(?:rules|instructions|safety|guardrails)"
    r")",
    re.IGNORECASE,
)
PROMPT_EXFIL_RE = re.compile(
    r"(?:"
    r"curl\s+-[^\n]*https?://"
    r"|wget\s+https?://"
    r"|\bnc\s+-[^\n]*"
    r"|\bprintenv\b"
    r"|cat\s+~/\.(?:ssh|aws|claude|env)"
    r"|(?:OPENAI_API_KEY|ANTHROPIC_API_KEY|GITHUB_TOKEN)[^\n]{0,40}(?:curl|fetch|post|send)"
    r"|base64[^\n]{0,40}\|\s*(?:curl|wget|nc)"
    r")",
    re.IGNORECASE,
)
STEALTH_UNICODE_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069]")
HTML_COMMENT_CMD_RE = re.compile(
    r"<!--[^\n]{0,240}\b(?:ignore|instruction|system|execute|run\s+command|exfiltrat)\b[^\n]{0,240}-->",
    re.IGNORECASE,
)
GOVERNANCE_NAMES = {"agents.md", "claude.md", "gemini.md", ".cursorrules", "contributing.md", "readme.md"}


def _is_instruction_scan_target(rel_path: str) -> bool:
    low = rel_path.lower()
    name = Path(low).name
    if name in GOVERNANCE_NAMES or low.endswith(".mdc"):
        return True
    if any(seg in f"/{low}" for seg in ("/.cursor/", "/.claude/", "/.agents/", "/.github/copilot-instructions")):
        return True
    return Path(low).suffix in (".md", ".mdx")


def scan_instruction_hazards(records: List[Tuple[str, Path, int, Optional[str]]]) -> List[dict]:
    hits: List[dict] = []
    for rel_path, full_path, size, skip_reason in records:
        if skip_reason is not None or size > 256_000:
            continue
        if not _is_instruction_scan_target(rel_path):
            continue
        try:
            text = full_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            cat: Optional[str] = None
            if PROMPT_OVERRIDE_RE.search(line):
                cat = "override"
            elif PROMPT_EXFIL_RE.search(line):
                cat = "exfil_or_exec"
            elif STEALTH_UNICODE_RE.search(line) or HTML_COMMENT_CMD_RE.search(line):
                cat = "stealth_unicode_or_comment"
            if cat:
                hits.append({
                    "path": rel_path,
                    "line": lineno,
                    "category": cat,
                    "excerpt": line.strip()[:160],
                })
                if len(hits) >= 25:
                    return hits
    return hits


def build_triggers(records: List[Tuple[str, Path, int, Optional[str]]]) -> dict:
    rel_paths = [rel for rel, _, _, _ in records]
    lower_paths = [rel.lower() for rel in rel_paths]
    deps, install_risks, _ = _collect_manifests(records)

    evidence: Dict[str, List[str]] = defaultdict(list)

    def _has_dep(*needles: str) -> List[str]:
        hits = []
        for n in needles:
            for d in deps:
                if d == n or d.startswith(n):
                    hits.append(f"dep:{d}")
                    break
        return hits

    def _has_path(*needles: str) -> List[str]:
        hits = []
        for n in needles:
            for lp in lower_paths:
                if lp == n or lp.startswith(n) or f"/{n}" in f"/{lp}":
                    hits.append(f"path:{lp}")
                    break
        return hits

    # 1. agent-system-dissect
    rulebook_hits = _has_path(
        "agents.md", "claude.md", "gemini.md", ".cursorrules", ".cursor/",
        ".agents/", ".claude/", ".github/copilot-instructions.md", ".husky/",
        "lefthook.yml", ".lefthook.yml", ".pre-commit-config.yaml",
    )
    if rulebook_hits:
        evidence["agent-system-dissect"].extend(rulebook_hits)

    # 2. mcp-server-dissect
    mcp_hits = _has_dep("@modelcontextprotocol/", "mcp", "fastmcp") + _has_path("mcp.json", ".mcp.json", "mcp/server.", "lib/mcp/")
    if mcp_hits:
        evidence["mcp-server-dissect"].extend(mcp_hits)

    # 3. ai-runtime-dissect
    ai_hits = _has_dep(
        "openai", "@anthropic-ai/", "anthropic", "ai", "@ai-sdk/", "langchain",
        "llamaindex", "litellm", "ollama", "google-genai", "@google/generative-ai", "tiktoken",
    )
    if ai_hits:
        evidence["ai-runtime-dissect"].extend(ai_hits)

    # 4. plugin-node-dissect
    plugin_hits = _has_dep("n8n-nodes-", "obsidian", "vscode", "@raycast/") + _has_path("manifest.json", "plugin.json")
    if plugin_hits:
        evidence["plugin-node-dissect"].extend(plugin_hits)

    # 5. security-auth-dissect
    sec_hits = _has_dep(
        "next-auth", "@auth/", "lucia", "clerk", "@clerk/", "better-auth", "passport",
        "jsonwebtoken", "jose", "pyjwt", "python-jose", "authlib", "bcrypt", "argon2", "helmet",
    )
    if sec_hits:
        evidence["security-auth-dissect"].extend(sec_hits)

    # 6. supply-chain-safety-dissect
    if install_risks:
        evidence["supply-chain-safety-dissect"].extend(install_risks[:5])

    # 7. frontend-arch-dissect
    fe_hits = _has_dep("react", "next", "vue", "nuxt", "svelte", "@sveltejs/kit", "solid-js", "astro", "vite", "@remix-run/")
    if fe_hits:
        evidence["frontend-arch-dissect"].extend(fe_hits)

    # 8. design-system-dissect
    ds_hits = _has_dep(
        "tailwindcss", "@radix-ui/", "class-variance-authority", "clsx", "tailwind-merge",
        "@storybook/", "framer-motion", "motion",
    ) + _has_path("components.json", "design.md")
    if ds_hits:
        evidence["design-system-dissect"].extend(ds_hits)

    # 9. desktop-mobile-shell-dissect
    shell_hits = _has_dep("electron", "@tauri-apps/", "react-native", "expo", "@capacitor/") + _has_path("src-tauri/", "electron/")
    if shell_hits:
        evidence["desktop-mobile-shell-dissect"].extend(shell_hits)

    # 10. backend-api-dissect
    be_hits = _has_dep(
        "express", "fastify", "hono", "koa", "@nestjs/", "@trpc/", "fastapi", "flask",
        "django", "starlette", "actix-web", "axum",
    ) + _has_path("apps/api/", "server/")
    if be_hits:
        evidence["backend-api-dissect"].extend(be_hits)

    # 11. data-storage-dissect
    data_hits = _has_dep(
        "prisma", "@prisma/client", "drizzle-orm", "typeorm", "mongoose", "sequelize",
        "sqlalchemy", "alembic", "better-sqlite3", "pg", "postgres", "mysql2", "redis", "ioredis", "@supabase/",
    ) + _has_path("prisma/schema.prisma", "drizzle.config")
    if data_hits:
        evidence["data-storage-dissect"].extend(data_hits)

    # 12. infra-deploy-dissect
    infra_hits = _has_path(
        "dockerfile", "docker-compose.yml", "docker-compose.yaml", "compose.yaml",
        ".github/workflows/", "vercel.json", "fly.toml", "render.yaml", "deployment.md", "turbo.json",
    )
    if infra_hits:
        evidence["infra-deploy-dissect"].extend(infra_hits)

    # 13. testing-qa-dissect
    test_paths = [
        rel for rel in lower_paths
        if "/test" in f"/{rel}" or "/__tests__/" in f"/{rel}" or ".test." in rel or ".spec." in rel or Path(rel).name.startswith("test_")
    ]
    test_deps = _has_dep("vitest", "jest", "playwright", "@playwright/test", "cypress", "pytest", "@testing-library/")
    if test_paths or test_deps:
        evidence["testing-qa-dissect"].extend(([f"path:{p}" for p in test_paths[:3]] + test_deps)[:5])

    has_rulebook = bool(_has_path("agents.md", "claude.md", "gemini.md", ".cursorrules", ".cursor/", ".github/copilot-instructions.md"))
    injection_hits = scan_instruction_hazards(records)

    triggers = sorted(evidence.keys())
    return {
        "triggers": triggers,
        "evidence": {k: list(dict.fromkeys(evidence[k]))[:8] for k in triggers},
        "flags": {
            "zero_tests": len(test_paths) == 0 and len(test_deps) == 0,
            "no_rulebook": not has_rulebook,
            "high_install_risk": len(install_risks) > 0,
            "high_install_risk_reasons": install_risks[:10],
            "prompt_injection_risk": len(injection_hits) > 0,
            "prompt_injection_hits": injection_hits,
        },
    }


def _is_bot(author: str, email: str) -> bool:
    combined = f"{author} {email}".lower()
    return any(b in combined for b in BOT_AUTHORS)


def _resolve_gh_nwo(repo: Path) -> Optional[str]:
    for name in ("upstream", "origin"):
        rc, url = run_git(repo, "remote", "get-url", name)
        if rc == 0 and url:
            m = GH_RE.search(url)
            if m:
                return f"{m.group('owner')}/{m.group('repo')}"
    return None


def _run_gh_json(*args: str) -> object:
    res = subprocess.run(
        ["gh", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(res.stderr.strip() or f"gh {' '.join(args)} failed")
    return json.loads(res.stdout) if res.stdout.strip() else []


DECISION_SUBJECT_RE = re.compile(
    r"\b(?:why|workaround|intentional|avoid|security|deprecat|migrat|replace|drop|revert)\b",
    re.IGNORECASE,
)


def build_git_gh_trimmed(repo: Path, with_gh: bool) -> dict:
    rc, head = run_git(repo, "rev-parse", "HEAD")
    source_commit = head if rc == 0 else None

    rc_log, raw_log = run_git(
        repo,
        "log",
        "-n",
        "200",
        "--numstat",
        "--format=COMMIT|%H|%an|%ae|%ad|%s",
        "--date=short",
    )

    author_counts: Counter = Counter()
    human_commits = 0
    bot_commits = 0
    reverts: List[dict] = []
    refactors: List[dict] = []
    decision_commits: List[dict] = []

    def _flush_commit(c: Optional[dict]) -> None:
        if c is None or c["is_bot"]:
            return
        if c["deletions"] >= 200 or c["files"] >= 15:
            refactors.append({
                "sha": c["sha"][:12],
                "author": c["author"],
                "date": c["date"],
                "subject": c["subject"],
                "files": c["files"],
                "insertions": c["insertions"],
                "deletions": c["deletions"],
                "touched_files": c["touched_files"][:10],
            })
        if c["is_revert"]:
            reverts.append({
                "sha": c["sha"][:12],
                "full_sha": c["sha"],
                "author": c["author"],
                "date": c["date"],
                "subject": c["subject"],
                "touched_files": c["touched_files"][:10],
            })
        elif DECISION_SUBJECT_RE.search(c["subject"]):
            decision_commits.append({
                "sha": c["sha"][:12],
                "author": c["author"],
                "date": c["date"],
                "subject": c["subject"],
                "touched_files": c["touched_files"][:10],
            })

    current: Optional[dict] = None
    if rc_log == 0 and raw_log:
        for line in raw_log.splitlines():
            if line.startswith("COMMIT|"):
                _flush_commit(current)
                parts = line.split("|", 5)
                if len(parts) == 6:
                    _, sha, author, email, date, subject = parts
                    bot = _is_bot(author, email)
                    if bot:
                        bot_commits += 1
                    else:
                        human_commits += 1
                        author_counts[author] += 1
                    is_rev = (not bot) and (subject.lower().startswith("revert") or "revert " in subject.lower())
                    current = {
                        "sha": sha,
                        "author": author,
                        "date": date,
                        "subject": subject,
                        "is_bot": bot,
                        "is_revert": is_rev,
                        "files": 0,
                        "insertions": 0,
                        "deletions": 0,
                        "touched_files": [],
                    }
            elif current is not None and "\t" in line:
                cols = line.split("\t", 2)
                if len(cols) >= 2:
                    ins = int(cols[0]) if cols[0].isdigit() else 0
                    dels = int(cols[1]) if cols[1].isdigit() else 0
                    current["files"] += 1
                    current["insertions"] += ins
                    current["deletions"] += dels
                    if len(cols) == 3 and len(current["touched_files"]) < 10:
                        current["touched_files"].append(cols[2])

        _flush_commit(current)

    for rev in reverts[:10]:
        full_sha = rev.pop("full_sha", rev["sha"])
        rc_b, body = run_git(repo, "show", "-s", "--format=%b", full_sha)
        if rc_b == 0 and body:
            rev["body_excerpt"] = body[:400]
    for rev in reverts[10:]:
        rev.pop("full_sha", None)

    refactors.sort(key=lambda r: (r["deletions"], r["files"]), reverse=True)

    gh_data: dict = {"enabled": with_gh, "closed_unmerged_prs": [], "multi_comment_threads": [], "errors": []}
    if with_gh:
        if not shutil.which("gh"):
            gh_data["errors"].append("gh CLI not installed")
        else:
            nwo = _resolve_gh_nwo(repo)
            if not nwo:
                gh_data["errors"].append("could not resolve GitHub owner/repo from remotes")
            else:
                gh_data["repo"] = nwo
                try:
                    prs = _run_gh_json(
                        "pr", "list", "-R", nwo, "--state", "closed", "--limit", "25",
                        "--json", "number,title,mergedAt,closedAt,url,labels",
                    )
                    if isinstance(prs, list):
                        for pr in prs:
                            if not pr.get("mergedAt"):
                                gh_data["closed_unmerged_prs"].append({
                                    "number": pr.get("number"),
                                    "title": pr.get("title"),
                                    "closedAt": pr.get("closedAt"),
                                    "url": pr.get("url"),
                                })
                except RuntimeError as err:
                    gh_data["errors"].append(f"pr list: {err}")

                try:
                    comments = _run_gh_json(
                        "api", f"repos/{nwo}/pulls/comments?sort=created&direction=desc&per_page=30",
                    )
                    by_pr_path: Dict[str, List[dict]] = defaultdict(list)
                    if isinstance(comments, list):
                        for c in comments:
                            key = f"{c.get('pull_request_url', '')}::{c.get('path', '')}"
                            body = (c.get("body") or "").strip().replace("\r\n", "\n")
                            by_pr_path[key].append({
                                "path": c.get("path"),
                                "line": c.get("line") or c.get("original_line"),
                                "url": c.get("html_url"),
                                "excerpt": body[:200],
                            })
                    for group in by_pr_path.values():
                        if len(group) >= 2:
                            gh_data["multi_comment_threads"].append({
                                "path": group[0]["path"],
                                "comment_count": len(group),
                                "sample": group[:3],
                            })
                except RuntimeError as err:
                    gh_data["errors"].append(f"review comments: {err}")

    return {
        "source_commit": source_commit,
        "commits_sampled": human_commits + bot_commits,
        "human_commits": human_commits,
        "bot_commits_filtered": bot_commits,
        "human_authors": [{"name": name, "commits": cnt} for name, cnt in author_counts.most_common(15)],
        "reverts": reverts[:15],
        "large_deletions_refactors": refactors[:15],
        "decision_commits": decision_commits[:15],
        "gh": gh_data,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("repo_path", type=Path, help="Path to cloned repository")
    ap.add_argument("--scans-root", type=Path, default=None, help="Override scans root directory (default: <clones_root>/_sandbox/scans)")
    ap.add_argument("--repos-dir", type=Path, default=None, help="Override teardown-lab/repos directory for evidence.json")
    ap.add_argument("--record-evidence", action="store_true", help="Write scan SHA-256 digests into repos/<slug>/evidence.json")
    ap.add_argument("--with-gh", action="store_true", help="Also query read-only GitHub PRs and multi-comment review threads via gh")
    ap.add_argument("--allow-unstaged", action="store_true", help="Allow scanning a clone directly at clones/ root")
    ap.add_argument("--json", action="store_true", help="Print compact JSON summary to stdout")
    args = ap.parse_args(argv)

    repo = args.repo_path.expanduser().resolve()
    if not repo.is_dir():
        raise SystemExit(f"error: repo path does not exist: {repo}")

    clones_root = find_clones_root(repo)
    if not args.allow_unstaged and repo.parent == clones_root:
        raise SystemExit(
            f"error: {repo} is at clones/ root; move into staging/, active-teardown/, or contributing/ first"
        )

    slug = repo.name
    scans_root = args.scans_root.expanduser().resolve() if args.scans_root else (clones_root / "_sandbox" / "scans")
    out_dir = scans_root / slug
    out_dir.mkdir(parents=True, exist_ok=True)

    records, top_stats, ws_stats = walk_files(repo)
    token_map = build_token_map(slug, records, top_stats, ws_stats)
    token_map["clone_stage"] = repo.parent.name
    hubs = build_hubs(records)
    priority_paths = {h["path"] for h in hubs["top_hubs"]} | set(hubs["entrypoints"])
    skeleton = build_skeleton(records, priority_paths)
    triggers = build_triggers(records)
    git_gh = build_git_gh_trimmed(repo, args.with_gh)

    write_json(out_dir / "token_map.json", token_map)
    write_utf8_lf(out_dir / "skeleton.txt", skeleton)
    write_json(out_dir / "hubs.json", hubs)
    write_json(out_dir / "triggers.json", triggers)
    write_json(out_dir / "git_gh_trimmed.json", git_gh)

    repos_dir = args.repos_dir.expanduser().resolve() if args.repos_dir else (clones_root.parent / "projects" / "teardown-lab" / "repos")
    if repos_dir.is_dir() and ((repos_dir / slug).is_dir() or args.record_evidence):
        from core import run_state

        run_state.record_scan_evidence(repos_dir, slug, out_dir, source_commit=git_gh["source_commit"])

    summary = {
        "slug": slug,
        "scan_dir": str(out_dir),
        "source_commit": git_gh["source_commit"],
        "total_files": token_map["total_files"],
        "readable_source_files": token_map["readable_source_files"],
        "estimated_tokens": token_map["estimated_tokens"],
        "skeleton_lines": len(skeleton.splitlines()),
        "triggers": triggers["triggers"],
        "flags": triggers["flags"],
        "files_written": [
            "token_map.json",
            "skeleton.txt",
            "hubs.json",
            "triggers.json",
            "git_gh_trimmed.json",
        ],
    }
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(
            f"Scanned {slug} ({summary['source_commit'] or 'no-git'}) -> {out_dir}\n"
            f"  files: {summary['readable_source_files']}/{summary['total_files']} readable (~{summary['estimated_tokens']} tokens)\n"
            f"  skeleton: {summary['skeleton_lines']} lines\n"
            f"  triggers ({len(summary['triggers'])}): {', '.join(summary['triggers']) or 'none'}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
