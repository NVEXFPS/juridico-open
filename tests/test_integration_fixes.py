import json
import tempfile
import unittest
from pathlib import Path

from juridico_open.core import build_index, read_excerpt, search
from juridico_open.mcp_server import (
    MAX_MCP_OUTPUT_BYTES,
    _bounded_json,
    _tool_result,
    handle_rpc_message,
)


class IntegrationFixes(unittest.TestCase):
    def test_malformed_rpc(self):
        for request in ([], None, 1, "bad"):
            result = handle_rpc_message(request, corpus=Path("."), index=Path("none"))
            self.assertEqual(result["error"]["code"], -32600)

    def test_output_bound_with_escaped_text(self):
        payload = {"text": '"\\' * 100000}
        self.assertLessEqual(len(_bounded_json(payload).encode()), MAX_MCP_OUTPUT_BYTES)
        self.assertLessEqual(len(json.dumps(_tool_result(payload)).encode()), MAX_MCP_OUTPUT_BYTES)

    def test_full_read_line_provenance_and_number_equivalence(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "federal").mkdir()
            path = "federal/lei.md"
            text = '---\ntitulo: Lei\ntipo: Lei\nnumero: "10406"\nfonte: https://example.org/\n---\nArt. 1º Lei 10.406 sobre contratos.'
            (root / path).write_text(text)
            result = read_excerpt(root, path, "a" * 40)
            self.assertEqual(result["sections"][0]["text"], "Art. 1º Lei 10.406 sobre contratos.")
            self.assertEqual(result["sections"][0]["line_start"], 7)
            db = root / "index.sqlite"
            build_index(root, db, "a" * 40)
            self.assertEqual(len(search(db, "10406")), 1)
            self.assertEqual(len(search(db, "10.406")), 1)
