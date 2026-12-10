"""Tests for core.ast_treesitter and stdlib fallback in core.extractors."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

LAB_ROOT = Path(__file__).resolve().parents[1]
if str(LAB_ROOT) not in sys.path:
    sys.path.insert(0, str(LAB_ROOT))

from core import ast_treesitter  # noqa: E402
from core import extractors  # noqa: E402


class TestAstTreeSitterApi(unittest.TestCase):
    def test_supported_languages_and_mapping(self) -> None:
        langs = ast_treesitter.supported_languages()
        for expected in ("typescript", "tsx", "javascript", "svelte", "python", "go", "rust"):
            self.assertIn(expected, langs)
        self.assertEqual(ast_treesitter.language_for_path("src/app.ts"), "typescript")
        self.assertEqual(ast_treesitter.language_for_path("src/App.tsx"), "tsx")
        self.assertEqual(ast_treesitter.language_for_path("src/mod.mjs"), "javascript")
        self.assertEqual(ast_treesitter.language_for_path("src/Page.svelte"), "svelte")
        self.assertEqual(ast_treesitter.language_for_path("app/main.py"), "python")
        self.assertEqual(ast_treesitter.language_for_path("cmd/main.go"), "go")
        self.assertEqual(ast_treesitter.language_for_path("src/lib.rs"), "rust")
        self.assertIsNone(ast_treesitter.language_for_path("README.md"))

    def test_oversized_source_returns_none_and_empty(self) -> None:
        huge = "const x = 1;\n" * 60_000
        self.assertGreater(len(huge.encode("utf-8")), 512_000)
        self.assertIsNone(ast_treesitter.parse_source("big.ts", huge.encode("utf-8")))
        self.assertEqual(ast_treesitter.extract_ast_candidates("big.ts", huge), [])

    def test_unavailable_fallback_returns_empty(self) -> None:
        with mock.patch.object(ast_treesitter, "_TREESITTER_AVAILABLE", False):
            self.assertFalse(ast_treesitter.is_treesitter_available())
            self.assertIsNone(ast_treesitter.parse_source("a.ts", b"export interface Foo {}"))
            self.assertEqual(ast_treesitter.extract_ast_candidates("a.ts", "export interface Foo {}"), [])


@unittest.skipUnless(ast_treesitter.is_treesitter_available(), "tree-sitter not installed in this Python")
class TestAstTreeSitterExtraction(unittest.TestCase):
    def test_typescript_extraction(self) -> None:
        src = (
            "import { z } from 'zod';\n"
            "export interface UserPayload { id: string; }\n"
            "const InputSchema = z.object({ name: z.string() });\n"
            "server.tool('fetch_docs', async () => {});\n"
            "export function requireAuth(token: string) { return Boolean(token); }\n"
            "// @ts-ignore legacy shim\n"
            "try { doWork(); } catch (e) {}\n"
        )
        rows = ast_treesitter.extract_ast_candidates("src/server.ts", src)
        families = {(r["family"], r["symbol"]) for r in rows}
        self.assertIn(("contracts", "UserPayload"), families)
        self.assertIn(("contracts", "InputSchema"), families)
        self.assertIn(("surfaces", "fetch_docs"), families)
        self.assertIn(("guards", "requireAuth"), families)
        self.assertIn(("absences", "catch"), families)
        self.assertTrue(any(r["family"] == "absences" and r["kind"] == "lint_or_type_suppression" for r in rows))
        for r in rows:
            self.assertIn("ast:tree-sitter", r["tokens"])
            self.assertGreaterEqual(r["line_start"], 1)
            self.assertGreaterEqual(r["line_end"], r["line_start"])

    def test_tsx_extraction(self) -> None:
        src = (
            "export interface ButtonProps { label: string; }\n"
            "export function verify_token(t: string) { return t.length > 0; }\n"
            "export const View = () => <button>Hi</button>;\n"
        )
        rows = ast_treesitter.extract_ast_candidates("src/Button.tsx", src)
        self.assertTrue(any(r["family"] == "contracts" and r["symbol"] == "ButtonProps" for r in rows))
        self.assertTrue(any(r["family"] == "guards" and r["symbol"] == "verify_token" for r in rows))

    def test_svelte_extraction(self) -> None:
        src = (
            "<script lang=\"ts\">\n"
            "  export interface PanelConfig { title: string; }\n"
            "  function sanitizeHtml(raw: string) { return raw; }\n"
            "</script>\n"
            "<div>{@html content}</div>\n"
        )
        rows = ast_treesitter.extract_ast_candidates("src/Panel.svelte", src)
        contracts = [r for r in rows if r["family"] == "contracts" and r["symbol"] == "PanelConfig"]
        self.assertTrue(contracts)
        self.assertGreaterEqual(contracts[0]["line_start"], 2)
        self.assertTrue(any(r["family"] == "guards" and r["symbol"] == "sanitizeHtml" for r in rows))
        self.assertTrue(any(r["family"] == "absences" and r["kind"] == "svelte_raw_html" for r in rows))

    def test_python_extraction(self) -> None:
        src = (
            "class UserContract(BaseModel):\n"
            "    name: str\n\n"
            "@mcp.tool()\n"
            "def list_items():\n"
            "    try:\n"
            "        return []\n"
            "    except Exception:\n"
            "        pass\n\n"
            "def require_auth(tok):\n"
            "    return bool(tok)\n"
        )
        rows = ast_treesitter.extract_ast_candidates("core/tools.py", src)
        self.assertTrue(any(r["family"] == "contracts" and r["symbol"] == "UserContract" for r in rows))
        self.assertTrue(any(r["family"] == "surfaces" and r["symbol"] == "list_items" for r in rows))
        self.assertTrue(any(r["family"] == "guards" and r["symbol"] == "require_auth" for r in rows))
        self.assertTrue(any(r["family"] == "absences" and r["kind"] == "swallowed_exception" for r in rows))

    def test_go_extraction(self) -> None:
        src = (
            "package main\n"
            "type ServerConfig struct { Port int }\n"
            "func verify_token(tok string) bool { return tok != \"\" }\n"
            "func main() { http.HandleFunc(\"/health\", nil) }\n"
        )
        rows = ast_treesitter.extract_ast_candidates("cmd/server.go", src)
        self.assertTrue(any(r["family"] == "contracts" and r["symbol"] == "ServerConfig" for r in rows))
        self.assertTrue(any(r["family"] == "guards" and r["symbol"] == "verify_token" for r in rows))
        self.assertTrue(any(r["family"] == "surfaces" and r["symbol"] == "/health" for r in rows))

    def test_rust_extraction(self) -> None:
        src = (
            "pub struct RequestPayload { pub id: u64 }\n"
            "#[tauri::command]\n"
            "pub fn check_permission(role: &str) -> bool { true }\n"
            "#[allow(dead_code)]\n"
            "fn helper() { unsafe { } }\n"
        )
        rows = ast_treesitter.extract_ast_candidates("src/lib.rs", src)
        self.assertTrue(any(r["family"] == "contracts" and r["symbol"] == "RequestPayload" for r in rows))
        self.assertTrue(any(r["family"] == "guards" and r["symbol"] == "check_permission" for r in rows))
        self.assertTrue(any(r["family"] == "surfaces" and r["kind"] == "rust_attribute_surface" for r in rows))
        self.assertTrue(any(r["family"] == "absences" and r["kind"] == "lint_or_type_suppression" for r in rows))
        self.assertTrue(any(r["family"] == "absences" and r["kind"] == "rust_unsafe_block" for r in rows))


class TestExtractorsIntegration(unittest.TestCase):
    def test_extract_all_other_families_works_in_both_modes(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "api.ts"
            p.write_text(
                "export interface ApiPayload { ok: boolean; }\n"
                "server.tool('ping', async () => {});\n",
                encoding="utf-8",
            )
            records = [("api.ts", p, p.stat().st_size, None)]
            rows = extractors.extract_all_other_families(records, {}, {})
            self.assertTrue(any(r["family"] == "contracts" and r["symbol"] == "ApiPayload" for r in rows))
            self.assertTrue(any(r["family"] == "surfaces" and r["symbol"] == "ping" for r in rows))


if __name__ == "__main__":
    unittest.main()
