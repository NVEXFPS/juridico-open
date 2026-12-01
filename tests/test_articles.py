import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from juridico_open.core import (build_index, normalize_article, read_article, read_from_index, search,
                                split_articles, verify_reference)

NORMA = """---
titulo: "Decreto-Lei sintético nº 1"
ementa: "Aprova a Consolidação Sintética do Trabalho."
fonte: https://example.org/norma
---
# Decreto-Lei sintético

**Art. 1º** Fica aprovada a consolidação anexa.

## TÍTULO I — Disposições gerais

**Art. 1º** Esta consolidação regula a jornada sintética.

**Art. 7º** A rescisão indireta ocorre quando o empregador descumpre o contrato.

§ 1º O prazo de aviso é de trinta dias.

**Art. 510-A.** Nas empresas com mais de duzentos empregados há comissão.

**Art. 1.052.** Na sociedade limitada a responsabilidade é restrita.
"""


class ArticleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / 'corpus'
        (self.root / 'federal').mkdir(parents=True)
        (self.root / 'federal' / 'norma.md').write_text(NORMA)
        (self.root / '_fonte' / 'auditoria').mkdir(parents=True)
        (self.root / '_fonte' / 'auditoria' / 'copia.md').write_text('**Art. 7º** rescisão indireta duplicada')
        (self.root / 'outra.md').write_text('**Art. 3º** Regra sobre férias coletivas.')
        self.db = Path(self.tmp.name) / 'index.sqlite'

    def test_split_and_restarting_numbering(self):
        chunks = split_articles(NORMA)
        labels = [(c['article'], c['occurrence']) for c in chunks]
        self.assertEqual(labels, [(None, None), ('1', 1), ('1', 2), ('7', 1), ('510-A', 1), ('1052', 1)])
        art7 = chunks[3]
        self.assertIn('§ 1º O prazo de aviso', art7['text'])
        self.assertNotIn('510-A', art7['text'])
        self.assertEqual(art7['section'], 'TÍTULO I — Disposições gerais')
        self.assertNotIn('titulo:', chunks[0]['text'])

    def test_normalize_article(self):
        for raw, expected in [('7', '7'), ('Art. 7º', '7'), ('510-a', '510-A'), ('1.052', '1052'), ('art 5o', '5')]:
            self.assertEqual(normalize_article(raw), expected)
        with self.assertRaises(ValueError):
            normalize_article('sétimo')

    def test_index_returns_articles_and_skips_staging(self):
        stats = build_index(self.root, self.db, 'a' * 40)
        self.assertEqual(stats['documents'], 2)
        results = search(self.db, 'rescisão indireta')
        self.assertEqual(len(results), 1)
        self.assertEqual((results[0]['path'], results[0]['article']), ('federal/norma.md', '7'))
        self.assertEqual(search(self.db, 'rescisao indireta')[0]['article'], '7')  # sem acento
        self.assertTrue(results[0]['article_sha256'])

    def test_modes_and_path_filter(self):
        build_index(self.root, self.db, 'a' * 40)
        self.assertEqual(search(self.db, 'férias rescisão'), [])
        self.assertEqual(len(search(self.db, 'férias rescisão', mode='any')), 2)
        self.assertEqual(search(self.db, 'indireta rescisão', mode='phrase'), [])
        self.assertEqual(len(search(self.db, 'rescisão indireta', mode='phrase')), 1)
        self.assertEqual(search(self.db, 'férias', path_prefix='federal/'), [])
        self.assertEqual(search(self.db, 'férias', path_prefix='federal_'), [])  # '_' is literal
        with self.assertRaises(ValueError):
            search(self.db, 'férias', mode='regex')

    def test_ranking_prefers_core_legislation(self):
        for folder in ('federal/medidas-provisorias/2015', 'federal/leis-ordinarias/2015'):
            (self.root / folder).mkdir(parents=True)
            (self.root / folder / 'norma.md').write_text('**Art. 1º** Regra sobre teletrabalho remoto.')
        (self.root / 'federal/leis-ordinarias/2015/revogada.md').write_text(
            '---\nrevogada: true\n---\n**Art. 1º** Regra sobre teletrabalho remoto.')
        build_index(self.root, self.db, 'a' * 40)
        paths = [r['path'] for r in search(self.db, 'teletrabalho remoto')]
        self.assertEqual(paths, ['federal/leis-ordinarias/2015/norma.md',
                                 'federal/medidas-provisorias/2015/norma.md',
                                 'federal/leis-ordinarias/2015/revogada.md'])
        self.assertTrue(search(self.db, 'teletrabalho')[0]['metadata'] == {})
        self.assertEqual(search(self.db, 'rescisão indireta')[0]['metadata']['fonte'], 'https://example.org/norma')

    def test_title_match(self):
        build_index(self.root, self.db, 'a' * 40)
        self.assertEqual(search(self.db, 'Consolidação Sintética')[0]['path'], 'federal/norma.md')

    def test_include_prefix_and_staging_flag(self):
        self.assertEqual(build_index(self.root, self.db, 'a' * 40, include=['federal'])['documents'], 1)
        self.assertEqual(build_index(self.root, self.db, 'a' * 40, include_staging=True)['documents'], 3)

    def test_read_article(self):
        doc = read_article(self.root, 'federal/norma.md', 'a' * 40, 'art. 510-a')
        self.assertEqual(len(doc['matches']), 1)
        self.assertIn('duzentos empregados', doc['matches'][0]['text'])
        self.assertEqual(len(read_article(self.root, 'federal/norma.md', 'a' * 40, '1')['matches']), 2)
        self.assertEqual(len(read_article(self.root, 'federal/norma.md', 'a' * 40, '1', occurrence=2)['matches']), 1)
        self.assertEqual(read_article(self.root, 'federal/norma.md', 'a' * 40, '9999')['matches'], [])
        listing = read_article(self.root, 'federal/norma.md', 'a' * 40)
        self.assertEqual([a['article'] for a in listing['articles']], ['1', '1', '7', '510-A', '1052'])

    def test_verify_article_reference(self):
        build_index(self.root, self.db, 'a' * 40)
        ref = search(self.db, 'rescisão indireta')[0]
        ref.pop('snippet')
        self.assertTrue(verify_reference(self.root, ref, 'a' * 40))
        self.assertFalse(verify_reference(self.root, dict(ref, article='9999'), 'a' * 40))
        self.assertFalse(verify_reference(self.root, dict(ref, article_sha256='0' * 64), 'a' * 40))
        json.dumps(ref)  # referências permanecem serializáveis

    def test_read_from_index_matches_corpus(self):
        build_index(self.root, self.db, 'a' * 40)
        from_index = read_from_index(self.db, 'federal/norma.md', '510-A')
        from_corpus = read_article(self.root, 'federal/norma.md', 'a' * 40, '510-A')
        self.assertEqual(from_index['matches'], from_corpus['matches'])
        self.assertEqual(from_index['sha256'], from_corpus['sha256'])
        self.assertEqual(from_index['origem_do_texto'], 'indice')
        listing = read_from_index(self.db, 'federal/norma.md')
        self.assertEqual([a['article'] for a in listing['articles']], ['1', '1', '7', '510-A', '1052'])
        self.assertEqual(len(read_from_index(self.db, 'federal/norma.md', '1', occurrence=2)['matches']), 1)
        with self.assertRaises(ValueError):
            read_from_index(self.db, '_fonte/auditoria/copia.md')

    def test_old_index_is_rejected(self):
        with sqlite3.connect(self.db) as db:
            db.execute('CREATE VIRTUAL TABLE documents USING fts5(text, reference UNINDEXED)')
        with self.assertRaises(ValueError):
            search(self.db, 'qualquer')


if __name__ == '__main__':
    unittest.main()
