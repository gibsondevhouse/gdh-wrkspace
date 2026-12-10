"""Tree-sitter AST extractor for multi-language structural candidates.

Optional enhancement over stdlib regex/AST extraction: gracefully returns []
when ``tree_sitter`` or ``tree_sitter_language_pack`` is not installed (e.g.
system Python 3.9 fallback). Never executes cloned repository code.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from core.schema import make_raw_candidate

try:
    import tree_sitter as _ts  # noqa: F401
    from tree_sitter_language_pack import get_parser as _get_parser
    _TREESITTER_AVAILABLE = True
except (ImportError, OSError, ValueError, RuntimeError):  # pragma: no cover - stdlib fallback path
    _get_parser = None  # type: ignore[assignment]
    _TREESITTER_AVAILABLE = False

MAX_SOURCE_BYTES = 512_000

EXT_TO_LANGUAGE: Dict[str, str] = {
    ".ts": "typescript",
    ".tsx": "tsx",
    ".js": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".svelte": "svelte",
    ".py": "python",
    ".go": "go",
    ".rs": "rust",
}

GUARD_NAME_RE = re.compile(
    r"(?:elicit|approval|authorize|authenticate|require_auth|requireAuth|check_permission|"
    r"verify_token|timingSafeEqual|compare_digest|csrf|rate_limit|rateLimit|sanitize|"
    r"allowlist|whitelist|PreToolUse|guard_)",
    re.IGNORECASE,
)
CONTRACT_NAME_RE = re.compile(
    r"(?:Schema|Contract|Envelope|Error|Payload|Config|Result|Annotation|Props|Request|Response)$"
)
PY_CONTRACT_BASES = {"BaseModel", "TypedDict", "Exception", "NamedTuple", "Protocol", "Enum"}
PY_SURFACE_DECS = ("tool", "resource", "prompt", "get", "post", "put", "delete", "patch", "route", "command")
TS_HTTP_EXPORTS = {"GET", "POST", "PUT", "PATCH", "DELETE", "actions", "load"}
TS_ROUTE_METHODS = {"tool", "get", "post", "put", "patch", "delete"}
GO_ROUTE_METHODS = {"HandleFunc", "Handle", "GET", "POST", "PUT", "DELETE", "PATCH"}
SUPPRESSION_RE = re.compile(
    r"(?:#\s*noqa\b(?::\s*([A-Z0-9,\s]+))?|#\s*type:\s*ignore\b|@ts-expect-error\b|@ts-ignore\b|eslint-disable\b|//\s*nolint\b)"
)


def is_treesitter_available() -> bool:
    """Return True if tree-sitter and tree-sitter-language-pack are importable."""
    return _TREESITTER_AVAILABLE


def supported_languages() -> tuple[str, ...]:
    """Return the tuple of supported tree-sitter language names."""
    return tuple(sorted(set(EXT_TO_LANGUAGE.values())))


def language_for_path(rel_path: str) -> Optional[str]:
    """Map a relative file path to its tree-sitter language name, or None."""
    suffix = Path(rel_path).suffix.lower()
    return EXT_TO_LANGUAGE.get(suffix)


def parse_source(rel_path: str, source: bytes) -> Optional[object]:
    """Parse ``source`` bytes for ``rel_path`` into a tree-sitter Tree, or None."""
    if not _TREESITTER_AVAILABLE or _get_parser is None:
        return None
    if len(source) > MAX_SOURCE_BYTES:
        return None
    lang = language_for_path(rel_path)
    if lang is None:
        return None
    try:
        parser = _get_parser(lang)  # type: ignore[arg-type]
        return parser.parse(source)
    except (ImportError, OSError, ValueError, RuntimeError):
        return None


def _child_by_field(node: Any, field: str) -> Any:
    fn = getattr(node, "child_by_field_name", None)
    return fn(field) if callable(fn) else None


def _parent_node(node: Any) -> Any:
    return getattr(node, "parent", None)


def _node_text(node: object, source: bytes) -> str:
    start = getattr(node, "start_byte", 0)
    end = getattr(node, "end_byte", 0)
    return source[start:end].decode("utf-8", errors="replace")


def _line_span(node: object, line_offset: int = 0) -> Tuple[int, int]:
    sp = getattr(node, "start_point", (0, 0))
    ep = getattr(node, "end_point", (0, 0))
    return (int(sp[0]) + 1 + line_offset, int(ep[0]) + 1 + line_offset)


def _walk(node: object) -> Iterable[object]:
    stack = [node]
    while stack:
        cur = stack.pop()
        yield cur
        children = getattr(cur, "children", None) or []
        for child in reversed(children):
            stack.append(child)


def _first_line(text: str) -> str:
    return (text.splitlines()[0] if text.splitlines() else text).strip()[:160]


def _make_candidate(
    *,
    family: str,
    kind: str,
    file: str,
    line_start: int,
    line_end: int,
    symbol: str,
    signature_key: str,
    why: str,
    usual_unit_type: Optional[str] = None,
    snippet: str = "",
) -> dict:
    return make_raw_candidate(
        family=family,
        kind=kind,
        file=file,
        line_start=line_start,
        line_end=line_end,
        symbol=symbol,
        signature_key=signature_key,
        why=why,
        usual_unit_type=usual_unit_type,
        snippet=snippet,
        tokens=["ast:tree-sitter"],
    )


def _extract_ts_js(
    rel_path: str,
    root: object,
    source: bytes,
    line_offset: int = 0,
) -> List[dict]:
    rows: List[dict] = []
    for node in _walk(root):
        ntype = getattr(node, "type", "")
        ls, le = _line_span(node, line_offset)
        text = _node_text(node, source)

        if ntype in ("interface_declaration", "type_alias_declaration"):
            name_node = _child_by_field(node, "name")
            sym = _node_text(name_node, source) if name_node is not None else ""
            if sym and (CONTRACT_NAME_RE.search(sym) or getattr(getattr(node, "parent", None), "type", "") == "export_statement"):
                rows.append(_make_candidate(
                    family="contracts",
                    kind="ts_schema_or_contract",
                    file=rel_path,
                    line_start=ls,
                    line_end=le,
                    symbol=sym,
                    signature_key=f"ts_contract:{sym}",
                    why=f"TypeScript contract `{sym}`",
                    usual_unit_type="schema",
                    snippet=_first_line(text),
                ))

        elif ntype == "class_declaration":
            name_node = _child_by_field(node, "name")
            sym = _node_text(name_node, source) if name_node is not None else ""
            if sym and ("Error" in sym or re.search(r"\bextends\s+\w*Error\b", _first_line(text))):
                rows.append(_make_candidate(
                    family="contracts",
                    kind="ts_error_class",
                    file=rel_path,
                    line_start=ls,
                    line_end=le,
                    symbol=sym,
                    signature_key=f"ts_error:{sym}",
                    why=f"Error contract class `{sym}`",
                    usual_unit_type="schema",
                    snippet=_first_line(text),
                ))

        elif ntype == "variable_declarator":
            name_node = _child_by_field(node, "name")
            val_node = _child_by_field(node, "value")
            sym = _node_text(name_node, source) if name_node is not None else ""
            val_txt = _node_text(val_node, source) if val_node is not None else ""
            if sym and re.match(r"^(?:z|v|Type)\.(?:object|Object|enum|union)\(", val_txt.strip()):
                rows.append(_make_candidate(
                    family="contracts",
                    kind="ts_schema_or_contract",
                    file=rel_path,
                    line_start=ls,
                    line_end=le,
                    symbol=sym,
                    signature_key=f"ts_contract:{sym}",
                    why=f"Runtime schema `{sym}`",
                    usual_unit_type="schema",
                    snippet=_first_line(text),
                ))
            elif sym and GUARD_NAME_RE.search(sym) and val_node is not None and getattr(val_node, "type", "") in ("arrow_function", "function_expression", "function"):
                rows.append(_make_candidate(
                    family="guards",
                    kind="ts_guard_fn",
                    file=rel_path,
                    line_start=ls,
                    line_end=le,
                    symbol=sym,
                    signature_key=f"guard:{sym}",
                    why=f"Guard helper `{sym}`",
                    usual_unit_type="guard",
                    snippet=_first_line(text),
                ))
            elif sym in TS_HTTP_EXPORTS and getattr(getattr(getattr(node, "parent", None), "parent", None), "type", "") == "export_statement":
                rows.append(_make_candidate(
                    family="surfaces",
                    kind="ts_route_or_tool",
                    file=rel_path,
                    line_start=ls,
                    line_end=le,
                    symbol=sym,
                    signature_key=f"ts_surface:{sym}",
                    why=f"Exported route/action surface `{sym}`",
                    usual_unit_type="skill",
                    snippet=_first_line(text),
                ))

        elif ntype in ("function_declaration", "method_definition"):
            name_node = _child_by_field(node, "name")
            sym = _node_text(name_node, source) if name_node is not None else ""
            if sym in TS_HTTP_EXPORTS and getattr(getattr(node, "parent", None), "type", "") == "export_statement":
                rows.append(_make_candidate(
                    family="surfaces",
                    kind="ts_route_or_tool",
                    file=rel_path,
                    line_start=ls,
                    line_end=le,
                    symbol=sym,
                    signature_key=f"ts_surface:{sym}",
                    why=f"Exported route handler `{sym}`",
                    usual_unit_type="skill",
                    snippet=_first_line(text),
                ))
            if sym and GUARD_NAME_RE.search(sym):
                rows.append(_make_candidate(
                    family="guards",
                    kind="ts_guard_fn",
                    file=rel_path,
                    line_start=ls,
                    line_end=le,
                    symbol=sym,
                    signature_key=f"guard:{sym}",
                    why=f"Guard function `{sym}`",
                    usual_unit_type="guard",
                    snippet=_first_line(text),
                ))

        elif ntype == "call_expression":
            fn_node = _child_by_field(node, "function")
            args_node = _child_by_field(node, "arguments")
            fn_txt = _node_text(fn_node, source) if fn_node is not None else ""
            method = fn_txt.rsplit(".", 1)[-1]
            if method in TS_ROUTE_METHODS and "." in fn_txt:
                receiver = fn_txt.rsplit(".", 1)[0].rsplit(".", 1)[-1].lower()
                if receiver in ("server", "mcp", "app", "router", "fastify", "hono"):
                    args_txt = _node_text(args_node, source) if args_node is not None else ""
                    m_arg = re.search(r"""['"]([^'"]+)['"]""", args_txt)
                    if m_arg:
                        sym = m_arg.group(1)
                        rows.append(_make_candidate(
                            family="surfaces",
                            kind="ts_route_or_tool",
                            file=rel_path,
                            line_start=ls,
                            line_end=le,
                            symbol=sym,
                            signature_key=f"ts_surface:{sym}",
                            why=f"Exposed endpoint/tool `{sym}` via `{fn_txt}`",
                            usual_unit_type="skill",
                            snippet=_first_line(text),
                        ))

        elif ntype == "catch_clause":
            body = _child_by_field(node, "body")
            if body is not None:
                named = [c for c in (getattr(body, "named_children", None) or []) if getattr(c, "type", "") != "comment"]
                if not named:
                    rows.append(_make_candidate(
                        family="absences",
                        kind="empty_catch_block",
                        file=rel_path,
                        line_start=ls,
                        line_end=le,
                        symbol="catch",
                        signature_key=f"empty_catch:{rel_path}:{ls}",
                        why=f"Empty catch block swallows errors at `{rel_path}:{ls}`",
                        usual_unit_type="invariant",
                        snippet=_first_line(text),
                    ))

        elif ntype == "comment":
            m_sup = SUPPRESSION_RE.search(text)
            if m_sup:
                code = (m_sup.group(1) or m_sup.group(0)).strip()
                rows.append(_make_candidate(
                    family="absences",
                    kind="lint_or_type_suppression",
                    file=rel_path,
                    line_start=ls,
                    line_end=le,
                    symbol=code[:40],
                    signature_key=f"suppress:{code}",
                    why=f"Lint/type suppression `{code}`",
                    usual_unit_type="invariant",
                    snippet=_first_line(text),
                ))
    return rows


def _extract_svelte(rel_path: str, root: object, source: bytes) -> List[dict]:
    rows: List[dict] = []
    ts_parser = _get_parser("typescript") if _get_parser is not None else None  # type: ignore[arg-type]
    for node in _walk(root):
        ntype = getattr(node, "type", "")
        if ntype == "script_element" and ts_parser is not None:
            for child in getattr(node, "children", None) or []:
                if getattr(child, "type", "") == "raw_text":
                    raw_bytes = source[getattr(child, "start_byte", 0):getattr(child, "end_byte", 0)]
                    offset = int(getattr(child, "start_point", (0, 0))[0])
                    try:
                        sub_tree = ts_parser.parse(raw_bytes)
                        rows.extend(_extract_ts_js(rel_path, sub_tree.root_node, raw_bytes, line_offset=offset))
                    except (ImportError, OSError, ValueError, RuntimeError):
                        pass
        elif ntype in ("html_expr", "html_tag"):
            txt = _node_text(node, source).strip()
            if not re.match(r"^\{\s*@html\b", txt):
                continue
            ls, le = _line_span(node)
            rows.append(_make_candidate(
                family="absences",
                kind="svelte_raw_html",
                file=rel_path,
                line_start=ls,
                line_end=le,
                symbol="@html",
                signature_key=f"svelte_html:{rel_path}:{ls}",
                why=f"Unescaped `{{@html ...}}` sink in `{rel_path}:{ls}`",
                usual_unit_type="guard",
                snippet=_first_line(txt),
            ))
    return rows


def _extract_python(rel_path: str, root: object, source: bytes) -> List[dict]:
    rows: List[dict] = []
    for node in _walk(root):
        ntype = getattr(node, "type", "")
        ls, le = _line_span(node)
        text = _node_text(node, source)

        if ntype == "class_definition":
            name_node = _child_by_field(node, "name")
            super_node = _child_by_field(node, "superclasses")
            sym = _node_text(name_node, source) if name_node is not None else ""
            super_txt = _node_text(super_node, source) if super_node is not None else ""
            parent_node = _parent_node(node)
            parent_type = getattr(parent_node, "type", "")
            has_dc = False
            if parent_type == "decorated_definition":
                has_dc = "dataclass" in _node_text(parent_node, source)
            bases = [b.strip().split(".")[-1] for b in super_txt.strip("()").split(",") if b.strip()]
            if any(b in PY_CONTRACT_BASES for b in bases) or has_dc:
                rows.append(_make_candidate(
                    family="contracts",
                    kind="py_model_or_error",
                    file=rel_path,
                    line_start=ls,
                    line_end=le,
                    symbol=sym,
                    signature_key=f"py_class:{','.join(bases) or 'dataclass'}:{sym}",
                    why=f"Typed contract `{sym}`",
                    usual_unit_type="schema",
                    snippet=_first_line(text),
                ))

        elif ntype == "function_definition":
            name_node = _child_by_field(node, "name")
            sym = _node_text(name_node, source) if name_node is not None else ""
            if sym and GUARD_NAME_RE.search(sym):
                rows.append(_make_candidate(
                    family="guards",
                    kind="py_guard_fn",
                    file=rel_path,
                    line_start=ls,
                    line_end=le,
                    symbol=sym,
                    signature_key=f"guard:{sym}",
                    why=f"Safety/permission guard `{sym}`",
                    usual_unit_type="guard",
                    snippet=_first_line(text),
                ))
            parent = getattr(node, "parent", None)
            if parent is not None and getattr(parent, "type", "") == "decorated_definition":
                for child in getattr(parent, "children", None) or []:
                    if getattr(child, "type", "") == "decorator":
                        d_txt = _node_text(child, source).lstrip("@").strip()
                        low_d = d_txt.lower()
                        if any(f".{s}(" in low_d or low_d.endswith(f".{s}") for s in PY_SURFACE_DECS):
                            pls, ple = _line_span(parent)
                            rows.append(_make_candidate(
                                family="surfaces",
                                kind="py_decorator_surface",
                                file=rel_path,
                                line_start=pls,
                                line_end=ple,
                                symbol=sym,
                                signature_key=f"surface:{d_txt.split('(')[0]}:{sym}",
                                why=f"Exposed surface `{sym}` via `@{d_txt[:80]}`",
                                usual_unit_type="skill",
                                snippet=f"@{d_txt[:80]} def {sym}",
                            ))
                            break

        elif ntype == "except_clause":
            parent = getattr(node, "parent", None)
            # In tree-sitter-python, except_clause is a child of try_statement; block is inside except_clause
            block = next((c for c in (getattr(node, "children", None) or []) if getattr(c, "type", "") == "block"), None)
            if block is not None:
                stmts = [c for c in (getattr(block, "named_children", None) or []) if getattr(c, "type", "") != "comment"]
                if len(stmts) == 1 and getattr(stmts[0], "type", "") == "pass_statement":
                    rows.append(_make_candidate(
                        family="absences",
                        kind="swallowed_exception",
                        file=rel_path,
                        line_start=ls,
                        line_end=le,
                        symbol="except:pass",
                        signature_key=f"except_pass:{rel_path}:{ls}",
                        why=f"Swallowed exception (`except: pass`) at `{rel_path}:{ls}`",
                        usual_unit_type="invariant",
                        snippet=_first_line(text),
                    ))

        elif ntype == "comment":
            m_sup = SUPPRESSION_RE.search(text)
            if m_sup:
                code = (m_sup.group(1) or m_sup.group(0)).strip()
                rows.append(_make_candidate(
                    family="absences",
                    kind="lint_or_type_suppression",
                    file=rel_path,
                    line_start=ls,
                    line_end=le,
                    symbol=code[:40],
                    signature_key=f"suppress:{code}",
                    why=f"Lint/type suppression `{code}`",
                    usual_unit_type="invariant",
                    snippet=_first_line(text),
                ))
    return rows


def _extract_go(rel_path: str, root: object, source: bytes) -> List[dict]:
    rows: List[dict] = []
    for node in _walk(root):
        ntype = getattr(node, "type", "")
        ls, le = _line_span(node)
        text = _node_text(node, source)

        if ntype == "type_spec":
            name_node = _child_by_field(node, "name")
            type_node = _child_by_field(node, "type")
            sym = _node_text(name_node, source) if name_node is not None else ""
            t_kind = getattr(type_node, "type", "") if type_node is not None else ""
            if sym and t_kind in ("struct_type", "interface_type"):
                rows.append(_make_candidate(
                    family="contracts",
                    kind="go_struct" if t_kind == "struct_type" else "go_interface",
                    file=rel_path,
                    line_start=ls,
                    line_end=le,
                    symbol=sym,
                    signature_key=f"go_{t_kind}:{sym}",
                    why=f"Go {t_kind.replace('_', ' ')} `{sym}`",
                    usual_unit_type="schema",
                    snippet=_first_line(text),
                ))

        elif ntype in ("function_declaration", "method_declaration"):
            name_node = _child_by_field(node, "name")
            sym = _node_text(name_node, source) if name_node is not None else ""
            if sym and GUARD_NAME_RE.search(sym):
                rows.append(_make_candidate(
                    family="guards",
                    kind="go_guard_fn",
                    file=rel_path,
                    line_start=ls,
                    line_end=le,
                    symbol=sym,
                    signature_key=f"guard:{sym}",
                    why=f"Go guard function `{sym}`",
                    usual_unit_type="guard",
                    snippet=_first_line(text),
                ))

        elif ntype == "call_expression":
            fn_node = _child_by_field(node, "function")
            args_node = _child_by_field(node, "arguments")
            fn_txt = _node_text(fn_node, source) if fn_node is not None else ""
            method = fn_txt.rsplit(".", 1)[-1]
            if method in GO_ROUTE_METHODS:
                args_txt = _node_text(args_node, source) if args_node is not None else ""
                m_arg = re.search(r'"([^"]+)"', args_txt)
                if m_arg:
                    sym = m_arg.group(1)
                    rows.append(_make_candidate(
                        family="surfaces",
                        kind="go_http_route",
                        file=rel_path,
                        line_start=ls,
                        line_end=le,
                        symbol=sym,
                        signature_key=f"go_route:{sym}",
                        why=f"Go HTTP handler `{sym}`",
                        usual_unit_type="skill",
                        snippet=_first_line(text),
                    ))

        elif ntype == "comment":
            m_sup = SUPPRESSION_RE.search(text)
            if m_sup:
                code = (m_sup.group(1) or m_sup.group(0)).strip()
                rows.append(_make_candidate(
                    family="absences",
                    kind="lint_or_type_suppression",
                    file=rel_path,
                    line_start=ls,
                    line_end=le,
                    symbol=code[:40],
                    signature_key=f"suppress:{code}",
                    why=f"Lint suppression `{code}`",
                    usual_unit_type="invariant",
                    snippet=_first_line(text),
                ))
    return rows


def _extract_rust(rel_path: str, root: object, source: bytes) -> List[dict]:
    rows: List[dict] = []
    for node in _walk(root):
        ntype = getattr(node, "type", "")
        ls, le = _line_span(node)
        text = _node_text(node, source)

        if ntype in ("struct_item", "enum_item", "trait_item"):
            name_node = _child_by_field(node, "name")
            sym = _node_text(name_node, source) if name_node is not None else ""
            if sym:
                rows.append(_make_candidate(
                    family="contracts",
                    kind=f"rust_{ntype.replace('_item', '')}",
                    file=rel_path,
                    line_start=ls,
                    line_end=le,
                    symbol=sym,
                    signature_key=f"rust_{ntype}:{sym}",
                    why=f"Rust {ntype.replace('_item', '')} contract `{sym}`",
                    usual_unit_type="schema",
                    snippet=_first_line(text),
                ))

        elif ntype == "function_item":
            name_node = _child_by_field(node, "name")
            sym = _node_text(name_node, source) if name_node is not None else ""
            if sym and GUARD_NAME_RE.search(sym):
                rows.append(_make_candidate(
                    family="guards",
                    kind="rust_guard_fn",
                    file=rel_path,
                    line_start=ls,
                    line_end=le,
                    symbol=sym,
                    signature_key=f"guard:{sym}",
                    why=f"Rust guard function `{sym}`",
                    usual_unit_type="guard",
                    snippet=_first_line(text),
                ))

        elif ntype == "attribute_item":
            m_route = re.search(r"#\[(?:get|post|put|delete|patch|tool|tauri::command)\b(?:\(\s*\"([^\"]+)\")?", text)
            if m_route:
                sym = m_route.group(1) or _first_line(text)
                rows.append(_make_candidate(
                    family="surfaces",
                    kind="rust_attribute_surface",
                    file=rel_path,
                    line_start=ls,
                    line_end=le,
                    symbol=sym[:80],
                    signature_key=f"rust_surface:{sym[:80]}",
                    why=f"Rust exposed surface `{sym[:80]}`",
                    usual_unit_type="skill",
                    snippet=_first_line(text),
                ))
            m_allow = re.search(r"#\[allow\(([^)]+)\)\]", text)
            if m_allow:
                code = m_allow.group(1).strip()
                rows.append(_make_candidate(
                    family="absences",
                    kind="lint_or_type_suppression",
                    file=rel_path,
                    line_start=ls,
                    line_end=le,
                    symbol=code[:40],
                    signature_key=f"suppress:{code}",
                    why=f"Rust lint suppression `#[allow({code})]`",
                    usual_unit_type="invariant",
                    snippet=_first_line(text),
                ))

        elif ntype == "unsafe_block":
            rows.append(_make_candidate(
                family="absences",
                kind="rust_unsafe_block",
                file=rel_path,
                line_start=ls,
                line_end=le,
                symbol="unsafe",
                signature_key=f"rust_unsafe:{rel_path}:{ls}",
                why=f"Rust `unsafe` block at `{rel_path}:{ls}`",
                usual_unit_type="invariant",
                snippet=_first_line(text),
            ))
    return rows


def extract_ast_candidates(rel_path: str, text: str) -> List[dict]:
    """Extract structural AST candidates for ``rel_path`` using tree-sitter.

    Returns ``[]`` gracefully when tree-sitter is unavailable, the extension is
    unsupported, the payload exceeds 512,000 bytes, or parsing fails.
    """
    if not _TREESITTER_AVAILABLE or not text:
        return []
    lang = language_for_path(rel_path)
    if lang is None:
        return []
    source = text.encode("utf-8", errors="replace")
    tree = parse_source(rel_path, source)
    if tree is None:
        return []
    root = getattr(tree, "root_node", None)
    if root is None:
        return []

    if lang in ("typescript", "tsx", "javascript"):
        return _extract_ts_js(rel_path, root, source)
    if lang == "svelte":
        return _extract_svelte(rel_path, root, source)
    if lang == "python":
        return _extract_python(rel_path, root, source)
    if lang == "go":
        return _extract_go(rel_path, root, source)
    if lang == "rust":
        return _extract_rust(rel_path, root, source)
    return []
