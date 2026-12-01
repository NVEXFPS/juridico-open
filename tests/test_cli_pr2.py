import contextlib
import hashlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from juridico_open.cli import main
from juridico_open.core import search


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "repo"
        self.root.mkdir()
        (self.root / "federal").mkdir()
        self.db = Path(self.tmp.name) / "index.sqlite"

        def git(*args):
            return subprocess.check_output(
                ["git", "-C", str(self.root), *args], text=True, stderr=subprocess.DEVNULL
            ).strip()

        self.git = git
        git("init", "-b", "main")
        git("config", "user.name", "Test")
        git("config", "user.email", "test@example.org")
        (self.root / "federal/lei.md").write_text(
            '---\ntitulo: Norma sintética\ntipo: Lei\nnumero: "1"\nfonte: https://example.org/norma\n---\nArt. 1º Proteção do trabalhador.'
        )
        git("add", ".")
        git("commit", "-m", "first")

    def run_cli(self, *argv, stdin=None):
        out = io.StringIO()
        stdin_patch = (
            patch("sys.stdin", io.StringIO(stdin))
            if stdin is not None
            else contextlib.nullcontext()
        )
        with (
            patch("sys.argv", ["juridico-open", *map(str, argv)]),
            stdin_patch,
            contextlib.redirect_stdout(out),
        ):
            code = main()
        return code, json.loads(out.getvalue())

    def test_version(self):
        with (
            patch("sys.argv", ["juridico-open", "--version"]),
            self.assertRaises(SystemExit) as error,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            main()
        self.assertEqual(error.exception.code, 0)

    def test_read_returns_provenance(self):
        code, result = self.run_cli("read", "--corpus", self.root, "--path", "federal/lei.md")
        self.assertEqual(code, 0)
        self.assertEqual(result["path"], "federal/lei.md")
        self.assertEqual(result["commit"], self.git("rev-parse", "HEAD"))
        self.assertEqual(
            result["sha256"],
            hashlib.sha256((self.root / "federal/lei.md").read_bytes()).hexdigest(),
        )
        self.assertEqual(result["metadata"]["titulo"], "Norma sintética")
        self.assertNotIn("---", result["text"])

    def test_read_rejects_untracked(self):
        (self.root / ".gitignore").write_text("draft.md\n")
        self.git("add", ".")
        self.git("commit", "-m", "ignore")
        (self.root / "draft.md").write_text("rascunho")
        with self.assertRaises(SystemExit) as error, contextlib.redirect_stderr(io.StringIO()):
            with patch(
                "sys.argv",
                ["juridico-open", "read", "--corpus", str(self.root), "--path", "draft.md"],
            ):
                main()
        self.assertEqual(error.exception.code, 2)

    def test_verify_stdin(self):
        code, result = self.run_cli("index", "--corpus", self.root, "--output", self.db)
        self.assertEqual(code, 0)
        ref = search(self.db, "proteção")[0]
        ref = {k: ref[k] for k in ("path", "commit", "sha256", "source_url")}
        code, result = self.run_cli(
            "verify", "--corpus", self.root, "--reference", "-", stdin=json.dumps(ref)
        )
        self.assertEqual(code, 0)
        self.assertEqual(result, {"verified": True})
        ref["sha256"] = "0" * 64
        code, result = self.run_cli(
            "verify", "--corpus", self.root, "--reference", "-", stdin=json.dumps(ref)
        )
        self.assertEqual(code, 1)
        self.assertEqual(result, {"verified": False})


if __name__ == "__main__":
    unittest.main()
