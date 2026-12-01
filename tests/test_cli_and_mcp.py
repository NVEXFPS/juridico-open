import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from juridico_open import cli
from juridico_open.mcp_server import handle_rpc_message


def _git(repo: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(repo), *args],
        text=True,
        stderr=subprocess.DEVNULL,
    ).strip()


class CliAndMcpTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)

        self.upstream = self.base / "upstream"
        self.upstream.mkdir()
        _git(self.upstream, "init", "-b", "main")
        _git(self.upstream, "config", "user.name", "Test")
        _git(self.upstream, "config", "user.email", "test@example.org")
        (self.upstream / "constituicao.md").write_text(
            "# Constituição Federal\n\n"
            "**Art. 1º** A República Federativa do Brasil.\n\n"
            "**Art. 5º** Todos são iguais perante a lei, garantindo-se a igualdade.\n",
            encoding="utf-8",
        )
        sp_dir = self.upstream / "estaduais" / "SP"
        sp_dir.mkdir(parents=True)
        (sp_dir / "lei-sp.md").write_text(
            "---\n"
            "titulo: Lei Estadual SP 100\n"
            "uf: SP\n"
            "tipo: Lei Ordinária\n"
            "numero: '100'\n"
            "revogada: false\n"
            "fonte: https://example.org/sp100\n"
            "---\n"
            "**Art. 1º** Proteção ao contribuinte paulista.\n",
            encoding="utf-8",
        )
        (self.upstream / "LICENSE").write_text("MIT\n", encoding="utf-8")
        (self.upstream / "COBERTURA.md").write_text("Cobertura sintética\n", encoding="utf-8")
        _git(self.upstream, "add", ".")
        _git(self.upstream, "commit", "-m", "initial corpus")
        self.upstream_sha = _git(self.upstream, "rev-parse", "HEAD")

    def test_diacritics_ordinals_and_targeted_verify(self):
        db = self.base / "index.sqlite"
        with patch(
            "sys.argv",
            ["juridico-open", "index", "--corpus", str(self.upstream), "--output", str(db)],
        ):
            self.assertEqual(cli.main(), 0)

        # Diacritic-insensitive ("protecao") + UF filter + ordinal ("art 5 igualdade")
        out_sp = io.StringIO()
        with (
            patch("sys.stdout", out_sp),
            patch(
                "sys.argv",
                [
                    "juridico-open",
                    "search",
                    "--index",
                    str(db),
                    "--query",
                    "protecao",
                    "--uf",
                    "SP",
                ],
            ),
        ):
            self.assertEqual(cli.main(), 0)
        self.assertEqual(len(json.loads(out_sp.getvalue())), 1)

        out = io.StringIO()
        with (
            patch("sys.stdout", out),
            patch(
                "sys.argv",
                ["juridico-open", "search", "--index", str(db), "--query", "art 5 igualdade"],
            ),
        ):
            self.assertEqual(cli.main(), 0)
        results = json.loads(out.getvalue())
        self.assertEqual(results[0]["article_number"], "5")

        ref_file = self.base / "ref.json"
        ref_file.write_text(json.dumps(results[0]), encoding="utf-8")
        out_verify = io.StringIO()
        with (
            patch("sys.stdout", out_verify),
            patch(
                "sys.argv",
                [
                    "juridico-open",
                    "verify",
                    "--corpus",
                    str(self.upstream),
                    "--reference",
                    str(ref_file),
                ],
            ),
        ):
            self.assertEqual(cli.main(), 0)
        self.assertTrue(json.loads(out_verify.getvalue())["verified"])

    def test_cli_read_article_and_missing_article_exit_code(self):
        out = io.StringIO()
        with (
            patch("sys.stdout", out),
            patch(
                "sys.argv",
                [
                    "juridico-open",
                    "read",
                    "--corpus",
                    str(self.upstream),
                    "--path",
                    "constituicao.md",
                    "--article",
                    "5",
                ],
            ),
        ):
            self.assertEqual(cli.main(), 0)
        payload = json.loads(out.getvalue())
        self.assertEqual(payload["commit"], self.upstream_sha)
        self.assertEqual(len(payload["sections"]), 1)
        self.assertIn("Todos são iguais", payload["sections"][0]["text"])

        out_missing = io.StringIO()
        with (
            patch("sys.stdout", out_missing),
            patch(
                "sys.argv",
                [
                    "juridico-open",
                    "read",
                    "--corpus",
                    str(self.upstream),
                    "--path",
                    "constituicao.md",
                    "--article",
                    "9999",
                ],
            ),
        ):
            self.assertEqual(cli.main(), 1)
        self.assertEqual(json.loads(out_missing.getvalue())["sections"], [])

    def test_cli_fetch_preset_and_uf_sparse_checkout(self):
        target_corpus = self.base / "checkout"
        target_index = self.base / "fetched.sqlite"
        out = io.StringIO()
        with (
            patch("sys.stdout", out),
            patch(
                "sys.argv",
                [
                    "juridico-open",
                    "fetch",
                    "--preset",
                    "amostra",
                    "--uf",
                    "SP",
                    "--corpus",
                    str(target_corpus),
                    "--index",
                    str(target_index),
                    "--commit",
                    self.upstream_sha,
                    "--upstream-url",
                    self.upstream.as_uri(),
                ],
            ),
        ):
            self.assertEqual(cli.main(), 0)
        info = json.loads(out.getvalue())
        self.assertEqual(info["commit"], self.upstream_sha)
        self.assertTrue((target_corpus / "constituicao.md").exists())
        self.assertTrue((target_corpus / "estaduais" / "SP" / "lei-sp.md").exists())
        self.assertTrue(target_index.exists())

    def test_mcp_server_tools_roundtrip_and_bounds(self):
        db = self.base / "index.sqlite"
        with patch(
            "sys.argv",
            ["juridico-open", "index", "--corpus", str(self.upstream), "--output", str(db)],
        ):
            cli.main()

        init_resp = handle_rpc_message(
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            corpus=self.upstream,
            index=db,
        )
        self.assertIn("protocolVersion", init_resp["result"])

        tools_resp = handle_rpc_message(
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            corpus=self.upstream,
            index=db,
        )
        tool_names = {t["name"] for t in tools_resp["result"]["tools"]}
        self.assertEqual(
            tool_names,
            {
                "search_laws",
                "read_law",
                "verify_citation",
                "corpus_status",
                "buscar_legislacao",
                "ler_artigo",
                "verificar_referencia",
            },
        )

        search_resp = handle_rpc_message(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "search_laws",
                    "arguments": {"query": "protecao", "uf": "SP", "limit": 5},
                },
            },
            corpus=self.upstream,
            index=db,
        )
        self.assertFalse(search_resp["result"].get("isError", False))
        hits = json.loads(search_resp["result"]["content"][0]["text"])["results"]
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["path"], "estaduais/SP/lei-sp.md")

        verify_resp = handle_rpc_message(
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {"name": "verify_citation", "arguments": {"reference": hits[0]}},
            },
            corpus=self.upstream,
            index=db,
        )
        self.assertTrue(json.loads(verify_resp["result"]["content"][0]["text"])["verified"])

        bad_read = handle_rpc_message(
            {
                "jsonrpc": "2.0",
                "id": 5,
                "method": "tools/call",
                "params": {
                    "name": "read_law",
                    "arguments": {"path": "constituicao.md", "start_line": 1, "end_line": 500},
                },
            },
            corpus=self.upstream,
            index=db,
        )
        self.assertTrue(bad_read["result"]["isError"])


if __name__ == "__main__":
    unittest.main()
