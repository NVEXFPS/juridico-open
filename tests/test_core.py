import tempfile, unittest, hashlib
from pathlib import Path
from juridico_open.core import read_document, build_index, search, verify_reference

class CoreTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.root=Path(self.tmp.name)/'corpus';self.root.mkdir();self.db=Path(self.tmp.name)/'index.sqlite'
  (self.root/'lei.md').write_text('---\ntitulo: Norma sintética\nfonte: https://example.org/norma\n---\nArt. 1º Proteção do trabalhador e sociedade.')
 def test_provenance(self):
  d=read_document(self.root,'lei.md','a'*40)
  self.assertEqual(d['sha256'],hashlib.sha256((self.root/'lei.md').read_bytes()).hexdigest())
  self.assertTrue(verify_reference(self.root,d));(self.root/'lei.md').write_text('alterado');self.assertFalse(verify_reference(self.root,d))
 def test_missing_metadata(self):
  (self.root/'constituicao.md').write_text('# Constituição\nDireitos')
  self.assertIsNone(read_document(self.root,'constituicao.md','a'*40)['source_url'])
 def test_invalid_yaml(self):
  (self.root/'bad.md').write_text('---\nx: [\n---\ntext')
  with self.assertRaises(ValueError): read_document(self.root,'bad.md','a'*40)
 def test_unsafe_paths(self):
  (self.root/'link.md').symlink_to(self.root/'lei.md')
  for n in ('../lei.md','link.md','/etc/passwd'):
   with self.assertRaises(ValueError): read_document(self.root,n,'a'*40)
 def test_search(self):
  build_index(self.root,self.db,'a'*40)
  self.assertEqual(len(search(self.db,'proteção')),1)
  self.assertEqual(search(self.db,'" OR *'),[])
  self.assertEqual(search(self.db,'inexistente'),[])
  with self.assertRaises(ValueError): search(self.db,'lei',0)
 def test_atomic_failure(self):
  build_index(self.root,self.db,'a'*40);before=self.db.read_bytes()
  (self.root/'bad.md').write_text('---\nx: [\n---\ntext')
  with self.assertRaises(ValueError): build_index(self.root,self.db,'a'*40)
  self.assertEqual(self.db.read_bytes(),before)
 def test_wrong_revision(self):
  d=read_document(self.root,'lei.md','a'*40)
  self.assertFalse(verify_reference(self.root,d,'b'*40))
 def test_non_utf8_names_file(self):
  (self.root/'latin.md').write_bytes(b'Legisla\xe7\xe3o')
  with self.assertRaises(ValueError) as error: read_document(self.root,'latin.md','a'*40)
  self.assertIn('latin.md',str(error.exception))
 def test_front_matter_variants(self):
  (self.root/'crlf.md').write_bytes(b'---\r\ntitulo: CRLF\r\n---\r\nCorpo')
  d=read_document(self.root,'crlf.md','a'*40)
  self.assertEqual(d['metadata']['titulo'],'CRLF');self.assertEqual(d['text'],'Corpo')
  (self.root/'dots.md').write_text('---\ntitulo: Fim\ndescricao: |\n  ---\n  linha\n...\nDepois')
  d=read_document(self.root,'dots.md','a'*40)
  self.assertEqual(d['metadata']['descricao'],'---\nlinha');self.assertEqual(d['text'],'Depois')
  (self.root/'open.md').write_text('---\nsem fechamento\ncorpo')
  d=read_document(self.root,'open.md','a'*40)
  self.assertEqual(d['metadata'],{});self.assertIn('sem fechamento',d['text'])
 def test_metadata_searchable(self):
  (self.root/'meta.md').write_text('---\ntitulo: Lei da improbidade administrativa\nfonte: https://example.org/x\n---\nCorpo sem termos.')
  build_index(self.root,self.db,'a'*40)
  hits=search(self.db,'improbidade')
  self.assertTrue(any(h['path']=='meta.md' for h in hits))
  self.assertEqual(search(self.db,'example.org'),[])
if __name__=='__main__': unittest.main()
