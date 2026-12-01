import gzip
import hashlib
import tempfile
import unittest
from pathlib import Path

from juridico_open.download import download_index


class DownloadTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        from juridico_open.core import build_index

        corpus = self.dir / "corpus"
        corpus.mkdir()
        (corpus / "constituicao.md").write_text("Art. 1º Norma sintética.")
        source = self.dir / "source.sqlite"
        build_index(corpus, source, "a" * 40)
        self.payload = source.read_bytes()
        self.asset = self.dir / "index.sqlite.gz"
        self.asset.write_bytes(gzip.compress(self.payload))
        self.checksum = self.dir / "index.sqlite.gz.sha256"
        self.output = self.dir / "out" / "index.sqlite"

    def test_verified_download(self):
        self.checksum.write_text(
            hashlib.sha256(self.asset.read_bytes()).hexdigest() + "  index.sqlite.gz\n"
        )
        download_index(self.asset.as_uri(), self.checksum.as_uri(), self.output)
        self.assertEqual(self.output.read_bytes(), self.payload)

    def test_bad_checksum_keeps_previous_index(self):
        self.output.parent.mkdir()
        self.output.write_bytes(b"previous")
        self.checksum.write_text("0" * 64)
        with self.assertRaises(ValueError):
            download_index(self.asset.as_uri(), self.checksum.as_uri(), self.output)
        self.assertEqual(self.output.read_bytes(), b"previous")
        self.assertEqual(sorted(p.name for p in self.output.parent.iterdir()), ["index.sqlite"])

    def test_rejects_plain_http_and_bad_checksum_file(self):
        with self.assertRaises(ValueError):
            download_index("http://example.org/x.gz", self.checksum.as_uri(), self.output)
        self.checksum.write_text("not a hash")
        with self.assertRaises(ValueError):
            download_index(self.asset.as_uri(), self.checksum.as_uri(), self.output)


if __name__ == "__main__":
    unittest.main()


class GitHubDiscoveryTests(unittest.TestCase):
    def test_release_lookup_requests_json_not_binary(self):
        import io
        import json
        from unittest.mock import patch

        from juridico_open.download import release_assets

        releases = [{"tag_name": "indice-v4-test", "draft": False, "assets": []}]
        with patch(
            "urllib.request.urlopen", return_value=io.BytesIO(json.dumps(releases).encode())
        ) as request:
            result = release_assets()
        self.assertEqual(result["tag"], "indice-v4-test")
        self.assertEqual(
            request.call_args.args[0].get_header("Accept"), "application/vnd.github+json"
        )
