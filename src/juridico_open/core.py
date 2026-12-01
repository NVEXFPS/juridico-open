"""Offline retrieval. Legal status is never inferred from capture metadata."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile
import yaml
from .articles import extract_articles, normalize_number

SCHEMA_VERSION = 2
NORM_ROOTS = {"federal", "estaduais", "municipais", "reguladores", "jurisprudencia", "tratados"}
AUX_NAMES = {"readme.md", "progresso.md", "cobertura.md", "worklog.md", "license.md"}

def candidate_norm(path: str) -> bool:
    rel = Path(path)
    return path == "constituicao.md" or (len(rel.parts) > 1 and rel.parts[0] in NORM_ROOTS
        and rel.name.lower() not in AUX_NAMES and not any(part.startswith("_") for part in rel.parts))

def check_schema(db):
    if db.execute("PRAGMA user_version").fetchone()[0] != SCHEMA_VERSION:
        raise ValueError("Rebuild index with juridico-open index (incompatible schema)")


def read_document(root: Path, relative_path: str, commit: str, blob: str | None = None) -> dict:
    root = root.resolve()
    rel = Path(relative_path)
    if rel.is_absolute() or '..' in rel.parts:
        raise ValueError(f'Unsafe path: {relative_path}')
    candidate = root / rel
    if any(part.is_symlink() for part in [candidate, *candidate.parents] if part != root.parent):
        raise ValueError(f'Symlink refused: {relative_path}')
    if not candidate.resolve().is_relative_to(root):
        raise ValueError(f'Outside corpus: {relative_path}')
    raw = candidate.read_bytes()
    if blob is not None and hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() != blob:
        raise ValueError(f'Content differs from Git revision: {relative_path}')
    text = raw.decode('utf-8')
    metadata = {}
    if text.startswith('---\n'):
        parts = text.split('\n---', 1)
        if len(parts) != 2:
            raise ValueError(f'Unterminated YAML: {relative_path}')
        try:
            metadata = yaml.safe_load(parts[0][4:]) or {}
        except yaml.YAMLError as exc:
            raise ValueError(f'Invalid YAML: {relative_path}') from exc
        if not isinstance(metadata, dict):
            raise ValueError(f'Expected mapping: {relative_path}')
    source = metadata.get('fonte')
    source_origin = 'frontmatter' if source else None
    if rel.as_posix() == 'constituicao.md' and not source:
        match = re.search(r'^> Fonte: \[.*?\]\((https://www\.planalto\.gov\.br/[^\s)]+)\)', text, re.MULTILINE)
        if match:
            source, source_origin = match.group(1), 'text_header'
    return dict(path=rel.as_posix(), commit=commit, sha256=hashlib.sha256(raw).hexdigest(),
                source_url=source, source_origin=source_origin, metadata=metadata, text=text)

def build_index(root: Path, destination: Path, commit: str, manifest: dict | None = None) -> dict:
    if not re.fullmatch(r'[0-9a-f]{40}', commit):
        raise ValueError('Expected full Git SHA')
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=destination.parent, suffix='.sqlite')
    os.close(fd)
    count = 0
    excluded = 0
    try:
        with closing(sqlite3.connect(temporary)) as db:
            db.execute(f'PRAGMA user_version={SCHEMA_VERSION}')
            db.execute('CREATE VIRTUAL TABLE documents USING fts5(text, reference UNINDEXED)')
            db.execute('CREATE TABLE articles (document_id INTEGER, number TEXT, payload TEXT)')
            db.execute('CREATE INDEX article_number ON articles(number)')
            for path in sorted(root.rglob('*.md')):
                if '.git' in path.relative_to(root).parts:
                    continue
                relative = path.relative_to(root).as_posix()
                if manifest is not None and relative not in manifest:
                    continue
                if not candidate_norm(relative):
                    excluded += 1
                    continue
                doc = read_document(root, relative, commit, manifest[relative] if manifest is not None else None)
                if relative != 'constituicao.md' and not all(doc['metadata'].get(k) for k in ('titulo', 'tipo', 'numero', 'fonte')):
                    excluded += 1
                    continue
                body = doc.pop('text')
                cursor = db.execute('INSERT INTO documents VALUES (?, ?)', (body, json.dumps(doc, default=str, ensure_ascii=False)))
                for article in extract_articles(body):
                    db.execute('INSERT INTO articles VALUES (?, ?, ?)', (cursor.lastrowid, article['article_number'], json.dumps(article, ensure_ascii=False)))
                count += 1
            db.commit()
        os.replace(temporary, destination)
    finally:
        Path(temporary).unlink(missing_ok=True)
    return dict(documents=count, excluded_documents=excluded, commit=commit, schema_version=SCHEMA_VERSION)

def search(index: Path, query: str, limit: int = 10) -> list[dict]:
    if not 1 <= limit <= 100:
        raise ValueError('limit must be between 1 and 100')
    tokens = re.findall(r'\w+', query, re.UNICODE)
    if not tokens:
        return []
    literal = ' AND '.join('"' + token + '"' for token in tokens)
    with closing(sqlite3.connect(index.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        check_schema(db)
        rows = db.execute("SELECT reference, snippet(documents,0,'[',']',' … ',40) FROM documents WHERE documents MATCH ? ORDER BY rank LIMIT ?", (literal, limit))
        return [dict(json.loads(ref), snippet=snippet) for ref, snippet in rows]

def verify_reference(root: Path, reference: dict, current_commit: str | None = None, manifest: dict | None = None) -> bool:
    if current_commit is not None and reference['commit'] != current_commit:
        return False
    try:
        if manifest is not None and reference['path'] not in manifest:
            return False
        doc = read_document(root, reference['path'], reference['commit'], manifest[reference['path']] if manifest is not None else None)
        if doc['sha256'] != reference['sha256'] or doc['source_url'] != reference.get('source_url'):
            return False
        if 'article_number' in reference:
            return any(all(reference.get(k) == article[k] for k in article) for article in extract_articles(doc['text']))
        return True
    except (OSError, ValueError, KeyError):
        return False


def get_article(index: Path, path: str, number: str) -> list[dict]:
    """Return every occurrence; numbering can restart in annexes or ADCT."""
    number = normalize_number(number)
    with closing(sqlite3.connect(index.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        check_schema(db)
        rows = db.execute('SELECT d.reference, a.payload FROM articles a JOIN documents d ON d.rowid=a.document_id WHERE a.number=? ORDER BY a.rowid', (number,))
        return [dict(json.loads(ref), **json.loads(payload)) for ref, payload in rows if json.loads(ref)['path'] == path]
