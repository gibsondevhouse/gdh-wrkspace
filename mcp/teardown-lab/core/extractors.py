"""Deterministic extractors for candidate families 2-10.

Standard library only (Python 3.9+). Uses stdlib `ast` for Python and regex
scanning for TS/JS/Go/YAML/TOML/Markdown. Never executes cloned repo code.
"""
from __future__ import annotations

import ast
import json
import os
import re
from pathlib import Path
from typing import List, Optional, Set, Tuple

from core.ast_treesitter import extract_ast_candidates, is_treesitter_available
from core.schema import make_raw_candidate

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

_MODIFIER_KEYWORDS: Set[str] = {
    "export", "default", "async", "public", "private", "static",
    "function", "const", "let", "var", "def", "func", "fn",
    "class", "return", "if",
}
_GUARD_DECL_RE = re.compile(
    r"(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:function|def|func|fn|const|let|var|class)\s+([A-Za-z_][A-Za-z0-9_]*)"
)

TEST_PATH_RE = re.compile(r"(?:^|/)(?:tests?|__tests__)/|(?:\.test\.|\.spec\.|^test_)", re.IGNORECASE)
PY_CONTRACT_BASES = {"BaseModel", "TypedDict", "Exception", "NamedTuple"}
PY_SURFACE_DECS = ("tool", "resource", "prompt", "get", "post", "put", "delete", "patch", "route", "command")
GUARD_NAME_RE = re.compile(
    r"(?:elicit|approval|authorize|authenticate|require_auth|requireAuth|check_permission|"
    r"verify_token|timingSafeEqual|compare_digest|csrf|rate_limit|rateLimit|sanitize|"
    r"allowlist|whitelist|PreToolUse|guard_)",
    re.IGNORECASE,
)
TS_CONTRACT_RE = re.compile(
    r"^\s*(?:export\s+)?(?:const\s+([A-Za-z0-9_]+)\s*=\s*(?:z|v|Type)\.object\(|"
    r"(?:interface|type)\s+([A-Za-z0-9_]*(?:Schema|Contract|Envelope|Error|Payload|Config|Result|Annotation)[A-Za-z0-9_]*)\b)"
)
TS_SURFACE_RE = re.compile(
    r"^\s*(?:(?:server|mcp)\.tool\(\s*['\"]([^'\"]+)['\"]|"
    r"(?:app|router)\.(get|post|put|patch|delete)\(\s*['\"]([^'\"]+)['\"]|"
    r"export\s+(?:async\s+)?function\s+(GET|POST|PUT|PATCH|DELETE)\b|"
    r"export\s+const\s+(GET|POST|PUT|PATCH|DELETE|actions)\s*=)"
)
GO_STRUCT_RE = re.compile(r"^\s*type\s+([A-Za-z0-9_]+)\s+struct\b")
GO_SURFACE_RE = re.compile(r"(?:HandleFunc|Handle)\(\s*\"([^\"]+)\"")

PROMPT_VAR_RE = re.compile(r"^\s*(?:export\s+)?(?:const|let)?\s*([A-Z0-9_]*PROMPT[A-Z0-9_]*|SYSTEM_MESSAGE)\s*=")
PROMPT_ROLE_RE = re.compile(r"""role\s*:\s*['"]system['"]""")

WHY_COMMENT_RE = re.compile(
    r"(?:#|//)\s*(?:WHY|INTENTIONAL|WORKAROUND|SECURITY|NOTE\s*\(why\)|TRADEOFF)\b[:\s-]*(.+)",
    re.IGNORECASE,
)
SUPPRESSION_RE = re.compile(
    r"(?:#\s*noqa\b(?::\s*([A-Z0-9,\s]+))?|#\s*type:\s*ignore\b|@ts-expect-error\b|@ts-ignore\b|eslint-disable\b|#\[allow\(([^)]+)\)\])"
)
TODO_RE = re.compile(r"(?:#|//)\s*(TODO|FIXME|HACK)\b[:\s-]*(.+)", re.IGNORECASE)
SKIP_TEST_RE = re.compile(
    r"(?:@pytest\.mark\.(?:skip|xfail)|pytest\.skip\(|(?:it|test|describe)\.skip\(|t\.Skip\()"
)
PARAM_TEST_RE = re.compile(r"(?:@pytest\.mark\.parametrize\(|(?:it|test|describe)\.each\(|tests\s*:=\s*\[\]struct)")
FAKE_NAME_RE = re.compile(r"^(?:Fake|Stub|Mock)[A-Z]|Harness$|patched_")


def _read_text(path: Path, max_bytes: int = 512_000) -> Optional[str]:
    try:
        if os.path.islink(path) or path.is_symlink():
            return None
        if path.stat().st_size > max_bytes:
            return None
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def _extract_checks(rel_path: str, text: str) -> List[dict]:
    rows: List[dict] = []
    low = rel_path.lower()
    name = Path(low).name

    if "/.github/workflows/" in f"/{low}" and low.endswith((".yml", ".yaml")):
        lines = text.splitlines()
        in_block = False
        run_indent = 0
        block_indent: Optional[int] = None
        for lineno, line in enumerate(lines, 1):
            s = line.strip()
            indent = len(line) - len(line.lstrip())
            if in_block:
                if not s:
                    continue
                if block_indent is None:
                    if indent > run_indent:
                        block_indent = indent
                    else:
                        in_block = False
                if in_block and block_indent is not None and indent >= block_indent:
                    if not s.startswith("#"):
                        rows.append(make_raw_candidate(
                            family="checks",
                            kind="ci_step",
                            file=rel_path,
                            line_start=lineno,
                            line_end=lineno,
                            symbol=s.split()[0] if s.split() else "run",
                            signature_key=f"ci:{s}",
                            why=f"CI gate step `{s[:120]}`",
                            usual_unit_type="guard",
                            snippet=s,
                            tokens=[t for t in re.split(r"[\s;|&]+", s) if len(t) >= 3][:8],
                        ))
                    continue
                in_block = False
                block_indent = None

            m_block = re.match(r"^(\s*)(?:-\s*)?run:\s*[|>][+-]?\s*(?:#.*)?$", line)
            if m_block:
                in_block = True
                run_indent = len(m_block.group(1))
                block_indent = None
                continue

            m_run = re.match(r"^(?:-\s*)?run:\s*(.+)$", s)
            if m_run and not m_run.group(1).strip().startswith(("|", ">")):
                cmd = m_run.group(1).strip()
                rows.append(make_raw_candidate(
                    family="checks",
                    kind="ci_step",
                    file=rel_path,
                    line_start=lineno,
                    line_end=lineno,
                    symbol=cmd.split()[0] if cmd.split() else "run",
                    signature_key=f"ci:{cmd}",
                    why=f"CI gate step `{cmd[:120]}`",
                    usual_unit_type="guard",
                    snippet=s,
                    tokens=[t for t in re.split(r"[\s;|&]+", cmd) if len(t) >= 3][:8],
                ))
            elif "continue-on-error:" in s and "true" in s.lower():
                rows.append(make_raw_candidate(
                    family="absences",
                    kind="ci_continue_on_error",
                    file=rel_path,
                    line_start=lineno,
                    line_end=lineno,
                    symbol="continue-on-error",
                    signature_key=f"continue-on-error:{rel_path}",
                    why="CI job sets `continue-on-error: true` (non-blocking gate)",
                    usual_unit_type="invariant",
                    snippet=s,
                ))
    elif "/.husky/" in f"/{low}" or name in ("lefthook.yml", ".lefthook.yml", ".pre-commit-config.yaml"):
        rows.append(make_raw_candidate(
            family="checks",
            kind="git_hook",
            file=rel_path,
            line_start=1,
            line_end=min(30, len(text.splitlines()) or 1),
            symbol=Path(rel_path).name,
            signature_key=f"hook:{Path(rel_path).name}",
            why=f"Local git hook gate `{rel_path}`",
            usual_unit_type="guard",
            snippet=text.splitlines()[0] if text.splitlines() else rel_path,
        ))
    elif name in ("pyproject.toml", "ruff.toml", ".ruff.toml"):
        lines = text.splitlines()
        for lineno, line in enumerate(lines, 1):
            s = line.strip()
            if s.startswith("select") and "=" in s:
                rows.append(make_raw_candidate(
                    family="checks",
                    kind="lint_ruleset",
                    file=rel_path,
                    line_start=lineno,
                    line_end=lineno,
                    symbol="ruff.select",
                    signature_key=f"ruff:{s}",
                    why=f"Explicit lint rule selection: {s[:120]}",
                    usual_unit_type="invariant",
                    snippet=s,
                ))
        # Multi-line rationale comments above config pins / tool blocks
        comment_buf: List[Tuple[int, str]] = []
        for lineno, line in enumerate(lines, 1):
            s = line.strip()
            if s.startswith("#") and len(s) > 3:
                comment_buf.append((lineno, s.lstrip("#").strip()))
            else:
                if len(comment_buf) >= 2 and s and not s.startswith("["):
                    joined = " ".join(c for _, c in comment_buf)
                    if re.search(r"\b(?:because|why|avoid|pin|false[- ]positive|remove|add|requir)\b", joined, re.IGNORECASE):
                        rows.append(make_raw_candidate(
                            family="decisions",
                            kind="config_pin_rationale",
                            file=rel_path,
                            line_start=comment_buf[0][0],
                            line_end=lineno,
                            symbol=s.split("=")[0].strip()[:40],
                            signature_key=f"pin:{joined[:100]}",
                            why=joined[:180],
                            usual_unit_type="memory",
                            snippet=f"{joined[:140]} -> {s[:60]}",
                        ))
                comment_buf = []
    elif name.startswith("tsconfig") and name.endswith(".json"):
        for lineno, line in enumerate(text.splitlines(), 1):
            if any(flag in line for flag in ('"strict": true', '"noUncheckedIndexedAccess": true', '"exactOptionalPropertyTypes": true')):
                rows.append(make_raw_candidate(
                    family="checks",
                    kind="ts_strict_flag",
                    file=rel_path,
                    line_start=lineno,
                    line_end=lineno,
                    symbol="tsconfig",
                    signature_key=f"ts:{line.strip()}",
                    why=f"Strict TypeScript compiler gate `{line.strip()}`",
                    usual_unit_type="invariant",
                    snippet=line.strip(),
                ))
    return rows


def _extract_python_ast(rel_path: str, text: str) -> List[dict]:
    rows: List[dict] = []
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return rows

    is_test = bool(TEST_PATH_RE.search(rel_path))
    is_conftest = Path(rel_path).name == "conftest.py"

    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            end = getattr(node, "end_lineno", node.lineno)
            base_names = []
            for b in node.bases:
                try:
                    base_names.append(ast.unparse(b))
                except Exception:
                    pass
            dec_names = []
            for d in node.decorator_list:
                try:
                    dec_names.append(ast.unparse(d))
                except Exception:
                    pass
            if any(b.split(".")[-1] in PY_CONTRACT_BASES for b in base_names) or any("dataclass" in d for d in dec_names):
                rows.append(make_raw_candidate(
                    family="contracts",
                    kind="py_model_or_error",
                    file=rel_path,
                    line_start=node.lineno,
                    line_end=end,
                    symbol=node.name,
                    signature_key=f"py_class:{','.join(base_names or dec_names)}:{node.name}",
                    why=f"Typed contract `{node.name}` ({', '.join(base_names or dec_names)})",
                    usual_unit_type="schema",
                    snippet=f"class {node.name}({', '.join(base_names)})",
                ))
            elif is_test and FAKE_NAME_RE.match(node.name):
                rows.append(make_raw_candidate(
                    family="evals",
                    kind="test_fake",
                    file=rel_path,
                    line_start=node.lineno,
                    line_end=end,
                    symbol=node.name,
                    signature_key=f"fake:{node.name}",
                    why=f"Reusable test double `{node.name}`",
                    usual_unit_type="eval",
                    snippet=f"class {node.name}",
                ))

        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            end = getattr(node, "end_lineno", node.lineno)
            dec_strs: List[str] = []
            for d in node.decorator_list:
                try:
                    dec_strs.append(ast.unparse(d))
                except Exception:
                    pass

            for d_str in dec_strs:
                low_d = d_str.lower()
                if any(f".{s}(" in low_d or low_d.endswith(f".{s}") for s in PY_SURFACE_DECS):
                    rows.append(make_raw_candidate(
                        family="surfaces",
                        kind="py_decorator_surface",
                        file=rel_path,
                        line_start=node.lineno,
                        line_end=end,
                        symbol=node.name,
                        signature_key=f"surface:{d_str.split('(')[0]}:{node.name}",
                        why=f"Exposed surface `{node.name}` via `@{d_str[:80]}`",
                        usual_unit_type="skill",
                        snippet=f"@{d_str[:80]} def {node.name}",
                    ))
                    break

            if is_conftest and any("fixture" in d for d in dec_strs):
                rows.append(make_raw_candidate(
                    family="evals",
                    kind="pytest_fixture",
                    file=rel_path,
                    line_start=node.lineno,
                    line_end=end,
                    symbol=node.name,
                    signature_key=f"fixture:{node.name}",
                    why=f"Shared pytest fixture `{node.name}`",
                    usual_unit_type="eval",
                    snippet=f"@pytest.fixture def {node.name}",
                ))

            if GUARD_NAME_RE.search(node.name):
                rows.append(make_raw_candidate(
                    family="guards",
                    kind="py_guard_fn",
                    file=rel_path,
                    line_start=node.lineno,
                    line_end=end,
                    symbol=node.name,
                    signature_key=f"guard:{node.name}",
                    why=f"Safety/permission guard `{node.name}`",
                    usual_unit_type="guard",
                    snippet=f"def {node.name}(...)",
                ))

        elif isinstance(node, ast.Call):
            try:
                fn_name = ast.unparse(node.func)
            except Exception:
                fn_name = ""
            if fn_name.endswith("ToolAnnotations") or fn_name == "ToolAnnotations":
                rows.append(make_raw_candidate(
                    family="contracts",
                    kind="mcp_tool_annotations",
                    file=rel_path,
                    line_start=node.lineno,
                    line_end=getattr(node, "end_lineno", node.lineno),
                    symbol="ToolAnnotations",
                    signature_key="ToolAnnotations",
                    why="MCP ToolAnnotations safety contract",
                    usual_unit_type="schema",
                    snippet=fn_name,
                ))
            elif fn_name.endswith("add_parser") and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                sub_name = node.args[0].value
                rows.append(make_raw_candidate(
                    family="surfaces",
                    kind="cli_subcommand",
                    file=rel_path,
                    line_start=node.lineno,
                    line_end=getattr(node, "end_lineno", node.lineno),
                    symbol=sub_name,
                    signature_key=f"cli:{sub_name}",
                    why=f"CLI subcommand `{sub_name}`",
                    usual_unit_type="skill",
                    snippet=f"add_parser({sub_name!r})",
                ))
    return rows


def _extract_code_regex_lines(rel_path: str, text: str, suffix: str) -> List[dict]:
    rows: List[dict] = []
    is_test = bool(TEST_PATH_RE.search(rel_path))
    is_ts_js = suffix in (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".svelte")

    for lineno, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s:
            continue

        if is_ts_js:
            m_c = TS_CONTRACT_RE.match(line)
            if m_c:
                sym = m_c.group(1) or m_c.group(2) or "contract"
                rows.append(make_raw_candidate(
                    family="contracts",
                    kind="ts_schema_or_contract",
                    file=rel_path,
                    line_start=lineno,
                    line_end=lineno,
                    symbol=sym,
                    signature_key=f"ts_contract:{sym}",
                    why=f"Schema/contract `{sym}`",
                    usual_unit_type="schema",
                    snippet=s[:160],
                ))
            m_s = TS_SURFACE_RE.match(line)
            if m_s:
                sym = next((g for g in m_s.groups() if g), "route")
                rows.append(make_raw_candidate(
                    family="surfaces",
                    kind="ts_route_or_tool",
                    file=rel_path,
                    line_start=lineno,
                    line_end=lineno,
                    symbol=sym,
                    signature_key=f"ts_surface:{sym}",
                    why=f"Exposed endpoint/tool `{sym}`",
                    usual_unit_type="skill",
                    snippet=s[:160],
                ))
        elif suffix == ".go":
            m_g = GO_STRUCT_RE.match(line)
            if m_g and ("json:" in text or "Schema" in m_g.group(1) or "Config" in m_g.group(1)):
                sym = m_g.group(1)
                rows.append(make_raw_candidate(
                    family="contracts",
                    kind="go_struct",
                    file=rel_path,
                    line_start=lineno,
                    line_end=lineno,
                    symbol=sym,
                    signature_key=f"go_struct:{sym}",
                    why=f"Go struct contract `{sym}`",
                    usual_unit_type="schema",
                    snippet=s[:160],
                ))
            m_gs = GO_SURFACE_RE.search(line)
            if m_gs:
                rows.append(make_raw_candidate(
                    family="surfaces",
                    kind="go_http_route",
                    file=rel_path,
                    line_start=lineno,
                    line_end=lineno,
                    symbol=m_gs.group(1),
                    signature_key=f"go_route:{m_gs.group(1)}",
                    why=f"Go HTTP handler `{m_gs.group(1)}`",
                    usual_unit_type="skill",
                    snippet=s[:160],
                ))

        if not is_test and suffix != ".py" and GUARD_NAME_RE.search(line) and re.search(r"\b(?:function|const|def|func|export)\b", line):
            m_decl = _GUARD_DECL_RE.search(line)
            if m_decl and m_decl.group(1) not in _MODIFIER_KEYWORDS:
                sym = m_decl.group(1)
            else:
                ident_candidates = [w for w in re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\b", line) if w not in _MODIFIER_KEYWORDS]
                sym = next((w for w in ident_candidates if GUARD_NAME_RE.search(w)), ident_candidates[0] if ident_candidates else "guard")
            rows.append(make_raw_candidate(
                family="guards",
                kind="code_guard",
                file=rel_path,
                line_start=lineno,
                line_end=lineno,
                symbol=sym,
                signature_key=f"guard:{sym}",
                why=f"Guard/verification helper in `{rel_path}:{lineno}`",
                usual_unit_type="guard",
                snippet=s[:160],
            ))

        m_p = PROMPT_VAR_RE.match(line)
        if m_p or PROMPT_ROLE_RE.search(line):
            sym = m_p.group(1) if m_p else "system_prompt"
            rows.append(make_raw_candidate(
                family="prompts",
                kind="system_prompt",
                file=rel_path,
                line_start=lineno,
                line_end=lineno,
                symbol=sym,
                signature_key=f"prompt:{sym}",
                why=f"Prompt template `{sym}`",
                usual_unit_type="template",
                snippet=s[:160],
            ))

        if is_test and PARAM_TEST_RE.search(line):
            rows.append(make_raw_candidate(
                family="evals",
                kind="table_or_param_test",
                file=rel_path,
                line_start=lineno,
                line_end=lineno,
                symbol=Path(rel_path).stem,
                signature_key=f"param_test:{rel_path}",
                why=f"Parametrized/table-driven test in `{rel_path}`",
                usual_unit_type="eval",
                snippet=s[:160],
            ))

        if is_test and SKIP_TEST_RE.search(line):
            rows.append(make_raw_candidate(
                family="absences",
                kind="skipped_test",
                file=rel_path,
                line_start=lineno,
                line_end=lineno,
                symbol=Path(rel_path).stem,
                signature_key=f"skip_test:{s[:80]}",
                why=f"Skipped/xfail test at `{rel_path}:{lineno}`",
                usual_unit_type="memory",
                snippet=s[:160],
            ))

        m_why = WHY_COMMENT_RE.search(line)
        if m_why:
            rows.append(make_raw_candidate(
                family="decisions",
                kind="why_comment",
                file=rel_path,
                line_start=lineno,
                line_end=lineno,
                symbol=Path(rel_path).stem,
                signature_key=f"why:{m_why.group(1)[:120]}",
                why=m_why.group(1).strip()[:180],
                usual_unit_type="memory",
                snippet=s[:160],
            ))

        m_sup = SUPPRESSION_RE.search(line)
        if m_sup:
            code = (m_sup.group(1) or m_sup.group(2) or m_sup.group(0)).strip()
            rows.append(make_raw_candidate(
                family="absences",
                kind="lint_or_type_suppression",
                file=rel_path,
                line_start=lineno,
                line_end=lineno,
                symbol=code[:40],
                signature_key=f"suppress:{code}",
                why=f"Lint/type suppression `{code}`",
                usual_unit_type="invariant",
                snippet=s[:160],
            ))

        m_todo = TODO_RE.search(line)
        if m_todo and ("#" in m_todo.group(2) or "http" in m_todo.group(2) or len(m_todo.group(2).strip()) >= 15):
            rows.append(make_raw_candidate(
                family="absences",
                kind="todo_or_workaround",
                file=rel_path,
                line_start=lineno,
                line_end=lineno,
                symbol=m_todo.group(1).upper(),
                signature_key=f"todo:{m_todo.group(2)[:100]}",
                why=f"{m_todo.group(1).upper()}: {m_todo.group(2).strip()[:140]}",
                usual_unit_type="memory",
                snippet=s[:160],
            ))
    return rows


def _extract_scripts_and_files(rel_path: str, text: Optional[str]) -> List[dict]:
    rows: List[dict] = []
    low = rel_path.lower()
    name = Path(low).name

    if name == "package.json" and text:
        try:
            data = json.loads(text)
            scripts = data.get("scripts") or {}
            if isinstance(scripts, dict):
                for sname, scmd in scripts.items():
                    if isinstance(scmd, str):
                        rows.append(make_raw_candidate(
                            family="scripts",
                            kind="npm_script",
                            file=rel_path,
                            line_start=1,
                            line_end=1,
                            symbol=sname,
                            signature_key=f"npm_script:{sname}:{scmd}",
                            why=f"Package script `{sname}`: `{scmd[:100]}`",
                            usual_unit_type="workflow",
                            snippet=f"{sname}: {scmd[:120]}",
                        ))
        except json.JSONDecodeError:
            pass
    elif name in ("makefile", "justfile") and text:
        for lineno, line in enumerate(text.splitlines(), 1):
            m = re.match(r"^([A-Za-z0-9_.-]+):(?:\s|$)", line)
            if m and not m.group(1).startswith("."):
                rows.append(make_raw_candidate(
                    family="scripts",
                    kind="make_or_just_target",
                    file=rel_path,
                    line_start=lineno,
                    line_end=lineno,
                    symbol=m.group(1),
                    signature_key=f"target:{m.group(1)}",
                    why=f"Task target `{m.group(1)}` in `{rel_path}`",
                    usual_unit_type="workflow",
                    snippet=line.strip()[:120],
                ))
    elif (low.startswith(("scripts/", "bin/", "tools/")) or "/scripts/" in f"/{low}") and Path(low).suffix in (".py", ".sh", ".bash", ".ts", ".js"):
        rows.append(make_raw_candidate(
            family="scripts",
            kind="repo_script",
            file=rel_path,
            line_start=1,
            line_end=1,
            symbol=Path(rel_path).name,
            signature_key=f"script:{rel_path}",
            why=f"Automation script `{rel_path}`",
            usual_unit_type="workflow",
            snippet=rel_path,
        ))

    if any(seg in f"/{low}" for seg in ("/.claude/agents/", "/.claude/commands/", "/.agents/skills/")) and low.endswith(".md"):
        rows.append(make_raw_candidate(
            family="prompts",
            kind="repo_agent_or_skill",
            file=rel_path,
            line_start=1,
            line_end=1,
            symbol=Path(rel_path).stem,
            signature_key=f"prompt_doc:{rel_path}",
            why=f"Repository-shipped agent/skill prompt `{rel_path}`",
            usual_unit_type="prompt",
            snippet=rel_path,
        ))
    elif "prompt" in name and Path(low).suffix in (".md", ".txt", ".py", ".ts"):
        rows.append(make_raw_candidate(
            family="prompts",
            kind="prompt_file",
            file=rel_path,
            line_start=1,
            line_end=1,
            symbol=Path(rel_path).name,
            signature_key=f"prompt_file:{rel_path}",
            why=f"Prompt template file `{rel_path}`",
            usual_unit_type="template",
            snippet=rel_path,
        ))

    if any(seg in f"/{low}" for seg in ("/decisions/", "/adr/", "/adrs/")) or "postmortem" in low:
        if low.endswith(".md") and Path(low).name != "readme.md":
            rows.append(make_raw_candidate(
                family="decisions",
                kind="decision_doc",
                file=rel_path,
                line_start=1,
                line_end=1,
                symbol=Path(rel_path).stem,
                signature_key=f"adr:{rel_path}",
                why=f"Architecture/decision doc `{rel_path}`",
                usual_unit_type="memory",
                snippet=rel_path,
            ))

    if ("/evals/" in f"/{low}" or "/testdata/" in f"/{low}" or "golden" in name) and Path(low).suffix in (".json", ".jsonl", ".yaml", ".yml", ".md", ".txt"):
        rows.append(make_raw_candidate(
            family="evals",
            kind="eval_or_golden_fixture",
            file=rel_path,
            line_start=1,
            line_end=1,
            symbol=Path(rel_path).name,
            signature_key=f"golden:{Path(rel_path).parent.as_posix()}:{Path(rel_path).suffix}",
            why=f"Eval/golden fixture `{rel_path}`",
            usual_unit_type="eval",
            snippet=rel_path,
        ))

    if name.endswith(".schema.json") or name in ("openapi.json", "openapi.yaml", "openapi.yml"):
        rows.append(make_raw_candidate(
            family="contracts",
            kind="json_or_openapi_schema",
            file=rel_path,
            line_start=1,
            line_end=1,
            symbol=Path(rel_path).name,
            signature_key=f"schema_file:{rel_path}",
            why=f"Machine-readable schema `{rel_path}`",
            usual_unit_type="schema",
            snippet=rel_path,
        ))
    return rows


def extract_git_decisions(git_gh: dict) -> List[dict]:
    rows: List[dict] = []
    for rev in git_gh.get("reverts") or []:
        sha = rev.get("sha", "")
        subj = rev.get("subject", "")
        touched = rev.get("touched_files") or []
        f = touched[0] if touched else "(git)"
        rows.append(make_raw_candidate(
            family="decisions",
            kind="revert_commit",
            file=f,
            line_start=1,
            line_end=1,
            symbol=sha[:12],
            signature_key=f"revert:{sha[:12]}:{subj}",
            why=f"Reverted commit `{sha[:10]}`: {subj[:140]}",
            usual_unit_type="memory",
            snippet=rev.get("body_excerpt") or subj,
        ))
    for dec in git_gh.get("decision_commits") or []:
        sha = dec.get("sha", "")
        subj = dec.get("subject", "")
        touched = dec.get("touched_files") or []
        f = touched[0] if touched else "(git)"
        rows.append(make_raw_candidate(
            family="decisions",
            kind="decision_commit",
            file=f,
            line_start=1,
            line_end=1,
            symbol=sha[:12],
            signature_key=f"dec_commit:{sha[:12]}:{subj}",
            why=f"Decision/fix commit `{sha[:10]}`: {subj[:140]}",
            usual_unit_type="memory",
            snippet=subj,
        ))
    for pr in (git_gh.get("gh") or {}).get("closed_unmerged_prs") or []:
        num = pr.get("number")
        title = pr.get("title", "")
        rows.append(make_raw_candidate(
            family="decisions",
            kind="closed_unmerged_pr",
            file="(github)",
            line_start=1,
            line_end=1,
            symbol=f"PR#{num}",
            signature_key=f"pr:{num}:{title}",
            why=f"Closed-unmerged PR #{num}: {title[:140]}",
            usual_unit_type="memory",
            snippet=title,
        ))
    return rows


def extract_all_other_families(
    records: List[Tuple[str, Path, int, Optional[str]]],
    git_gh: dict,
    triggers: dict,
) -> List[dict]:
    rows: List[dict] = []
    code_suffixes = {".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".svelte", ".go", ".rs"}

    for rel_path, full_path, size, skip_reason in records:
        if skip_reason is not None:
            continue
        if any(part in IGNORE_DIRS for part in Path(rel_path).parts[:-1]) or os.path.islink(full_path):
            continue
        suffix = Path(rel_path).suffix.lower()
        text: Optional[str] = None
        if suffix in code_suffixes or suffix in (".yml", ".yaml", ".toml", ".json", ".md", "") or Path(rel_path).name in ("Makefile", "Justfile"):
            text = _read_text(full_path)

        rows.extend(_extract_scripts_and_files(rel_path, text))
        if text is None:
            continue
        rows.extend(_extract_checks(rel_path, text))
        if suffix == ".py":
            rows.extend(_extract_python_ast(rel_path, text))
        if suffix in code_suffixes:
            if is_treesitter_available():
                ast_rows = extract_ast_candidates(rel_path, text)
                seen = {(r["family"], r["kind"], r["file"], r["line_start"], r["symbol"]) for r in ast_rows}
                rows.extend(ast_rows)
                for r in _extract_code_regex_lines(rel_path, text, suffix):
                    key = (r["family"], r["kind"], r["file"], r["line_start"], r["symbol"])
                    if key not in seen:
                        rows.append(r)
            else:
                rows.extend(_extract_code_regex_lines(rel_path, text, suffix))

    rows.extend(extract_git_decisions(git_gh))

    # Repo-level flags (zero_tests, no_rulebook) are recorded in triggers.json;
    # omit (repo) pseudo-file rows from card-eligible candidates.
    return rows
