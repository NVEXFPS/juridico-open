import tempfile
import unittest
from pathlib import Path

from juridico_open.core import read_document


class ParserTests(unittest.TestCase):
    def test_indented_yaml_delimiter_and_dots(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "sample.md"
            path.write_text("---\ntitulo: Teste\ndescricao: |\n  ---\n  linha\n...\nArt. 1º Corpo")
            doc = read_document(Path(td), "sample.md", "a" * 40)
            self.assertEqual(doc["metadata"]["descricao"], "---\nlinha")

    def test_encoding_error_names_path(self):
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "sample.md").write_bytes(b"Legisla\xe7\xe3o")
            with self.assertRaisesRegex(ValueError, "sample.md"):
                read_document(Path(td), "sample.md", "a" * 40)
