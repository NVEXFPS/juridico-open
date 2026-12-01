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

SCHEMA_VERSION = '3'
ARTICLE_HEADER = re.compile(
    r'^(?:\*\*)?Art\.\s*(?P<number>\d{1,4}(?:\.\d{3})*)\s*(?:º|°|o)?\s*'
    r'(?:-\s*(?P<suffix>[A-Z]{1,3}))?\s*\.?\s*(?:\*\*)?(?=\s|$)'
)
SECTION_HEADER = re.compile(r'^#{2,6}\s+(?P<title>.+?)\s*$')
SEARCH_MODES = ('all', 'any', 'phrase')
# Ranking prior by kind of norm: core legislation first, provisional measures and revoked texts last.
# Applied as a multiplier on bm25 (which is negative: larger magnitude ranks higher).
KIND_WEIGHTS = (
    ('constituicao.md', 1.6),
    ('federal/leis-complementares/', 1.4),
    ('federal/leis-ordinarias/', 1.3),
    ('federal/decretos-lei/', 1.3),
    ('federal/emendas-constitucionais/', 1.3),
    ('jurisprudencia/stf/sumulas-vinculantes/', 1.3),
    ('jurisprudencia/', 1.1),
    ('federal/medidas-provisorias/', 0.8),
)


def ranking_weight(relative_path: str, metadata: dict) -> float:
    weight = next((w for prefix, w in KIND_WEIGHTS if relative_path.startswith(prefix)), 1.0)
    return weight * (0.6 if metadata.get('revogada') is True else 1.0)


def normalize_article(label: str) -> str:
    """Normalize user input such as 'art. 1.052', '510-a' or '7º' to '1052', '510-A', '7'."""
    text = label.strip().lower().removeprefix('art').strip(' .')
    match = re.fullmatch(r'(\d{1,4}(?:\.\d{3})*)\s*(?:º|°|o)?\s*(?:-\s*([a-z]{1,3}))?\.?', text)
    if not match:
        raise ValueError(f'Invalid article label: {label}')
    number = match.group(1).replace('.', '')
    return number + (f'-{match.group(2).upper()}' if match.group(2) else '')


def is_staging_path(relative_path: str) -> bool:
    """Upstream keeps audits, candidates and backups in folders starting with '_' or '.'."""
    return any(part.startswith(('_', '.')) for part in Path(relative_path).parts)


def split_articles(text: str) -> list[dict]:
    """Split a Markdown norm into a preamble chunk and one chunk per article.

    Numbering may restart inside one file (a decree followed by the code it approves,
    or the ADCT after the Constitution), so each chunk carries an occurrence counter.
    """
    lines = text.split('\n')
    body_start = 0
    if text.startswith('---\n'):
        for index, line in enumerate(lines[1:], start=1):
            if line.strip() == '---':
                body_start = index + 1
                break
    chunks: list[dict] = []
    seen: dict[str, int] = {}
    section = None
    current = dict(article=None, occurrence=None, section=None, line=body_start + 1, lines=[])
    for index in range(body_start, len(lines)):
        line = lines[index]
        heading = SECTION_HEADER.match(line)
        header = ARTICLE_HEADER.match(line)
        if header:
            chunks.append(current)
            label = header.group('number').replace('.', '')
            if header.group('suffix'):
                label += '-' + header.group('suffix')
            seen[label] = seen.get(label, 0) + 1
            current = dict(article=label, occurrence=seen[label], section=section, line=index + 1, lines=[])
        elif heading:
            section = heading.group('title')
        current['lines'].append(line)
    chunks.append(current)
    result = []
    for chunk in chunks:
        body = '\n'.join(chunk.pop('lines')).strip()
        if body:
            chunk['text'] = body
            chunk['article_sha256'] = hashlib.sha256(body.encode('utf-8')).hexdigest()
            result.append(chunk)
    return result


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
    return dict(path=rel.as_posix(), commit=commit, sha256=hashlib.sha256(raw).hexdigest(),
                source_url=metadata.get('fonte'), metadata=metadata, text=text)


def _selected(relative: str, include: list[str] | None, include_staging: bool) -> bool:
    if not include_staging and is_staging_path(relative):
        return False
    return not include or any(relative == prefix or relative.startswith(prefix.rstrip('/') + '/') for prefix in include)


def build_index(root: Path, destination: Path, commit: str, manifest: dict | None = None,
                include: list[str] | None = None, include_staging: bool = False) -> dict:
    """Index every article as its own row. The previous index survives any failure."""
    if not re.fullmatch(r'[0-9a-f]{40}', commit):
        raise ValueError('Expected full Git SHA')
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=destination.parent, suffix='.sqlite')
    os.close(fd)
    documents = articles = 0
    try:
        with closing(sqlite3.connect(temporary)) as db:
            db.execute("CREATE VIRTUAL TABLE documents USING fts5("
                       "text, title, path UNINDEXED, weight UNINDEXED, reference UNINDEXED, "
                       "tokenize='unicode61 remove_diacritics 2')")
            db.execute('CREATE TABLE info (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
            db.execute('CREATE TABLE articles (path TEXT NOT NULL, article TEXT, occurrence INTEGER, '
                       'docid INTEGER NOT NULL)')
            db.execute('CREATE TABLE docmeta (path TEXT PRIMARY KEY, metadata TEXT NOT NULL)')
            for path in sorted(root.rglob('*.md')):
                relative = path.relative_to(root).as_posix()
                if '.git' in Path(relative).parts or not _selected(relative, include, include_staging):
                    continue
                if manifest is not None and relative not in manifest:
                    continue
                doc = read_document(root, relative, commit, manifest[relative] if manifest is not None else None)
                body = doc.pop('text')
                metadata = doc['metadata']
                title = ' '.join(str(metadata.get(key) or '') for key in ('titulo', 'ementa')).strip()
                db.execute('INSERT INTO docmeta VALUES (?, ?)',
                           (relative, json.dumps(doc.pop('metadata'), default=str, ensure_ascii=False)))
                weight = ranking_weight(relative, metadata)
                for chunk in split_articles(body):
                    reference = dict(doc, article=chunk['article'], occurrence=chunk['occurrence'],
                                     section=chunk['section'], line=chunk['line'],
                                     article_sha256=chunk['article_sha256'])
                    cursor = db.execute('INSERT INTO documents VALUES (?, ?, ?, ?, ?)',
                                        (chunk['text'], title, relative, weight,
                                         json.dumps(reference, default=str, ensure_ascii=False)))
                    db.execute('INSERT INTO articles VALUES (?, ?, ?, ?)',
                               (relative, chunk['article'], chunk['occurrence'], cursor.lastrowid))
                    articles += 1
                documents += 1
            db.execute('CREATE INDEX articles_lookup ON articles (path, article, occurrence)')
            db.executemany('INSERT INTO info VALUES (?, ?)', [
                ('schema_version', SCHEMA_VERSION), ('commit', commit),
                ('documents', str(documents)), ('articles', str(articles))])
            db.commit()
        os.replace(temporary, destination)
    finally:
        Path(temporary).unlink(missing_ok=True)
    return dict(documents=documents, articles=articles, commit=commit)


def _fts_query(query: str, mode: str) -> str | None:
    if mode not in SEARCH_MODES:
        raise ValueError(f'mode must be one of {", ".join(SEARCH_MODES)}')
    tokens = re.findall(r'\w+', query, re.UNICODE)
    if not tokens:
        return None
    quoted = ['"' + token + '"' for token in tokens]
    if mode == 'phrase':
        return '"' + ' '.join(tokens) + '"'
    return (' OR ' if mode == 'any' else ' AND ').join(quoted)


def index_info(index: Path) -> dict:
    with closing(sqlite3.connect(index.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        try:
            return dict(db.execute('SELECT key, value FROM info'))
        except sqlite3.OperationalError:
            return {'schema_version': '1'}


def search(index: Path, query: str, limit: int = 10, mode: str = 'all', path_prefix: str | None = None) -> list[dict]:
    """Literal search; user text never reaches FTS syntax. Title matches weigh more."""
    if not 1 <= limit <= 100:
        raise ValueError('limit must be between 1 and 100')
    literal = _fts_query(query, mode)
    if literal is None:
        return []
    sql = ("SELECT reference, snippet(documents,0,'[',']',' … ',40), "
           "bm25(documents, 1.0, 4.0) * CAST(weight AS REAL) AS score FROM documents "
           "WHERE documents MATCH ?")
    params: list = [literal]
    if path_prefix:
        escaped = path_prefix.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
        sql += " AND path LIKE ? ESCAPE '\\'"
        params.append(escaped + '%')
    sql += ' ORDER BY score LIMIT ?'
    params.append(limit)
    with closing(_open_index(index)) as db:
        rows = db.execute(sql, params).fetchall()
        results = []
        for ref, snippet, _score in rows:
            item = json.loads(ref)
            item['metadata'] = _metadata(db, item['path'])
            item['snippet'] = snippet
            results.append(item)
        return results


def _metadata(db: sqlite3.Connection, relative_path: str) -> dict:
    row = db.execute('SELECT metadata FROM docmeta WHERE path = ?', (relative_path,)).fetchone()
    return json.loads(row[0]) if row else {}


def _open_index(index: Path) -> sqlite3.Connection:
    if not index.exists():
        raise ValueError(f'Index not found: {index}')
    db = sqlite3.connect(index.resolve().as_uri() + '?mode=ro', uri=True)
    try:
        version = dict(db.execute('SELECT key, value FROM info')).get('schema_version')
    except sqlite3.OperationalError:
        version = '1'
    if version != SCHEMA_VERSION:
        db.close()
        raise ValueError('Index built by an older version; run "juridico-open index" again')
    return db


def read_from_index(index: Path, relative_path: str, article: str | None = None,
                    occurrence: int | None = None) -> dict:
    """Read an article from the index alone (no corpus checkout needed).

    The text is the one captured at indexing time; provenance fields say which commit and
    file hash it came from. Use read_article with a corpus checkout to re-check the file.
    """
    with closing(_open_index(index)) as db:
        rows = db.execute('SELECT a.article, a.occurrence, d.text, d.reference FROM articles a '
                          'JOIN documents d ON d.rowid = a.docid WHERE a.path = ? ORDER BY a.docid',
                          (relative_path,)).fetchall()
        metadata = _metadata(db, relative_path)
    if not rows:
        raise ValueError(f'Path not in index: {relative_path}')
    reference = json.loads(rows[0][3])
    doc = {key: reference[key] for key in ('path', 'commit', 'sha256', 'source_url')}
    doc['metadata'] = metadata
    doc['origem_do_texto'] = 'indice'
    if article is None:
        doc['articles'] = [dict(article=a, occurrence=o, line=json.loads(ref)['line'])
                           for a, o, _text, ref in rows if a]
        return doc
    label = normalize_article(article)
    doc['matches'] = []
    for a, o, text, ref in rows:
        if a == label and (occurrence is None or o == occurrence):
            item = json.loads(ref)
            doc['matches'].append(dict(article=a, occurrence=o, section=item['section'], line=item['line'],
                                       text=text, article_sha256=item['article_sha256']))
    return doc


def read_article(root: Path, relative_path: str, commit: str, article: str | None = None,
                 blob: str | None = None, occurrence: int | None = None) -> dict:
    """Return document provenance plus the full text of the matching article(s).

    Without an article, returns the list of articles found (labels only) for navigation.
    """
    doc = read_document(root, relative_path, commit, blob)
    chunks = split_articles(doc.pop('text'))
    if article is None:
        doc['articles'] = [dict(article=c['article'], occurrence=c['occurrence'], line=c['line'])
                           for c in chunks if c['article']]
        return doc
    label = normalize_article(article)
    matches = [c for c in chunks if c['article'] == label and (occurrence is None or c['occurrence'] == occurrence)]
    doc['matches'] = matches
    return doc


def verify_reference(root: Path, reference: dict, current_commit: str | None = None,
                     manifest: dict | None = None) -> bool:
    if current_commit is not None and reference['commit'] != current_commit:
        return False
    try:
        if manifest is not None and reference['path'] not in manifest:
            return False
        doc = read_document(root, reference['path'], reference['commit'],
                            manifest[reference['path']] if manifest is not None else None)
        if doc['sha256'] != reference['sha256'] or doc['source_url'] != reference.get('source_url'):
            return False
        if reference.get('article') is None:
            return True
        label = normalize_article(str(reference['article']))
        found = [c for c in split_articles(doc['text']) if c['article'] == label
                 and reference.get('occurrence') in (None, c['occurrence'])]
        if not found:
            return False
        expected = reference.get('article_sha256')
        return expected is None or any(c['article_sha256'] == expected for c in found)
    except (OSError, ValueError, KeyError):
        return False
