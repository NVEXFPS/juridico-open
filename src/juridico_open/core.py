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

def read_document(root: Path, relative_path: str, commit: str) -> dict:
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

def build_index(root: Path, destination: Path, commit: str) -> dict:
    if not re.fullmatch(r'[0-9a-f]{40}', commit):
        raise ValueError('Expected full Git SHA')
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=destination.parent, suffix='.sqlite')
    os.close(fd)
    count = 0
    try:
        with closing(sqlite3.connect(temporary)) as db:
            db.execute('CREATE VIRTUAL TABLE documents USING fts5(text, reference UNINDEXED)')
            for path in sorted(root.rglob('*.md')):
                if '.git' in path.relative_to(root).parts:
                    continue
                doc = read_document(root, path.relative_to(root).as_posix(), commit)
                body = doc.pop('text')
                db.execute('INSERT INTO documents VALUES (?, ?)', (body, json.dumps(doc, default=str, ensure_ascii=False)))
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

def verify_reference(root: Path, reference: dict, current_commit: str | None = None) -> bool:
    if current_commit is not None and reference['commit'] != current_commit:
        return False
    try:
        doc = read_document(root, reference['path'], reference['commit'])
        return doc['sha256'] == reference['sha256'] and doc['source_url'] == reference.get('source_url')
    except (OSError, ValueError, KeyError):
        return False
