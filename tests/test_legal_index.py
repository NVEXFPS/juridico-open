import tempfile
import unittest
from pathlib import Path

from juridico_open.core import build_index, read_document, search


class LegalIndexTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "corpus"
        self.root.mkdir()
        self.db = Path(self.tmp.name) / "index.sqlite"

    def test_auxiliary_documents_are_not_norms(self):
        (self.root / "README.md").write_text("Pix palavraexclusiva")
        (self.root / "PROGRESSO.md").write_text("palavraexclusiva")
        folder = self.root / "federal"
        folder.mkdir()
        (folder / "README.md").write_text("palavraexclusiva")
        (folder / "sem-metadados.md").write_text("palavraexclusiva")
        (self.root / "constituicao.md").write_text("# Constituição\n**Art. 1º** Direitos.")
        result = build_index(self.root, self.db, "a" * 40)
        self.assertEqual(result["documents"], 1)
        self.assertEqual(search(self.db, "palavraexclusiva"), [])

    def test_constitution_source_is_read_from_header(self):
        url = "https://www.planalto.gov.br/ccivil_03/constituicao/constituicaocompilado.htm"
        (self.root / "constituicao.md").write_text(
            f"# Constituição\n\n> Fonte: [texto compilado do Planalto]({url}), obtido em data.\n\n**Art. 1º** Direitos."
        )
        doc = read_document(self.root, "constituicao.md", "a" * 40)
        self.assertEqual(doc["source_url"], url)
        self.assertEqual(doc["source_origin"], "text_header")

    def test_old_index_requires_rebuild(self):
        import sqlite3
        from contextlib import closing

        with closing(sqlite3.connect(self.db)) as db:
            db.execute("CREATE VIRTUAL TABLE documents USING fts5(text, reference UNINDEXED)")
        with self.assertRaisesRegex(ValueError, "Rebuild"):
            search(self.db, "lei")


class UnnumberedNormTests(unittest.TestCase):
    def test_official_unnumbered_norm_is_preserved(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "federal").mkdir()
            (root / "federal/decreto-sem-numero.md").write_text(
                '---\ntitulo: Decreto sem número\ntipo: Decreto\nnumero: ""\nfonte: https://example.org/oficial\n---\nArt. 1º Proteção de direitos.'
            )
            db = root / "index.sqlite"
            result = build_index(root, db, "a" * 40)
            self.assertEqual(result["documents"], 1)
            self.assertEqual(search(db, "proteção")[0]["numero"], "")

    def test_index_only_read_preserves_norm_without_article_headings(self):
        from juridico_open.core import read_from_index

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "constituicao.md").write_text("Texto normativo sem cabeçalhos reconhecidos.")
            db = root / "index.sqlite"
            build_index(root, db, "a" * 40)
            result = read_from_index(db, "constituicao.md")
            self.assertEqual(len(result["matches"]), 1)
            self.assertIn("Texto normativo", result["matches"][0]["article_text"])
