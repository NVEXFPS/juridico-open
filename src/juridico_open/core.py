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

FRONT_MATTER = re.compile(r'\A---[ \t]*\r?\n(.*?)\r?\n(?:---|\.\.\.)[ \t]*\r?\n', re.DOTALL)
# Metadata keys that carry provenance/URLs rather than searchable legal content.
_UNSEARCHABLE_KEYS = {'fonte', 'source', 'url', 'source_url'}

def _front_matter(text: str, relative_path: str) -> tuple[dict, str]:
    match = FRONT_MATTER.match(text)
    if not match:
        return {}, text
    try:
        metadata = yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError as exc:
        raise ValueError(f'Invalid YAML: {relative_path}') from exc
    if not isinstance(metadata, dict):
        raise ValueError(f'Expected mapping: {relative_path}')
    return metadata, text[match.end():]

def _searchable_metadata(metadata: dict) -> str:
    parts = []
    for key, value in metadata.items():
        if key.lower() in _UNSEARCHABLE_KEYS:
            continue
        if isinstance(value, str):
            parts.append(value)
        elif isinstance(value, (int, float)):
            parts.append(str(value))
        elif isinstance(value, (list, tuple)):
            parts.extend(str(item) for item in value if isinstance(item, (str, int, float)))
    return '\n'.join(parts)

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
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError as exc:
        raise ValueError(f'Not UTF-8: {relative_path}') from exc
    metadata, body = _front_matter(text, relative_path)
    return dict(path=rel.as_posix(), commit=commit, sha256=hashlib.sha256(raw).hexdigest(),
                source_url=metadata.get('fonte'), metadata=metadata, text=body)

def build_index(root: Path, destination: Path, commit: str, manifest: dict | None = None) -> dict:
    if not re.fullmatch(r'[0-9a-f]{40}', commit):
        raise ValueError('Expected full Git SHA')
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=destination.parent, suffix='.sqlite')
    os.close(fd)
    count = 0
    try:
        with closing(sqlite3.connect(temporary)) as db:
            db.execute('CREATE VIRTUAL TABLE documents USING fts5(text, meta, reference UNINDEXED)')
            for path in sorted(root.rglob('*.md')):
                if '.git' in path.relative_to(root).parts:
                    continue
                relative = path.relative_to(root).as_posix()
                if manifest is not None and relative not in manifest:
                    continue
                doc = read_document(root, relative, commit, manifest[relative] if manifest is not None else None)
                body = doc.pop('text')
                meta = _searchable_metadata(doc['metadata'])
                db.execute('INSERT INTO documents VALUES (?, ?, ?)', (body, meta, json.dumps(doc, default=str, ensure_ascii=False)))
                count += 1
            db.commit()
        os.replace(temporary, destination)
    finally:
        Path(temporary).unlink(missing_ok=True)
    return dict(documents=count, commit=commit)

def search(index: Path, query: str, limit: int = 10) -> list[dict]:
    if not 1 <= limit <= 100:
        raise ValueError('limit must be between 1 and 100')
    tokens = re.findall(r'\w+', query, re.UNICODE)
    if not tokens:
        return []
    literal = ' AND '.join('"' + token + '"' for token in tokens)
    with closing(sqlite3.connect(index.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        rows = db.execute("SELECT reference, snippet(documents,0,'[',']',' … ',40) FROM documents WHERE documents MATCH ? ORDER BY rank LIMIT ?", (literal, limit))
        return [dict(json.loads(ref), snippet=snippet) for ref, snippet in rows]

def verify_reference(root: Path, reference: dict, current_commit: str | None = None, manifest: dict | None = None) -> bool:
    if current_commit is not None and reference['commit'] != current_commit:
        return False
    try:
        if manifest is not None and reference['path'] not in manifest:
            return False
        doc = read_document(root, reference['path'], reference['commit'], manifest[reference['path']] if manifest is not None else None)
        return doc['sha256'] == reference['sha256'] and doc['source_url'] == reference.get('source_url')
    except (OSError, ValueError, KeyError):
        return False
