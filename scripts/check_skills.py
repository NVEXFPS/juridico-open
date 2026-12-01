from pathlib import Path
import yaml
root=Path(__file__).resolve().parents[1]
files=list((root/'skills').glob('*/SKILL.md'))
assert len(files)==9, f'Expected 9 skills, got {len(files)}'
for path in files:
    parts=path.read_text().split('---',2)
    assert len(parts)==3, path
    meta=yaml.safe_load(parts[1])
    assert meta['name']==path.parent.name, path
    assert isinstance(meta['description'],str) and meta['description'], path
    assert len(parts[2].strip())>100, path
print(f'{len(files)} skills: frontmatter valid (not a legal or behavioral certification)')
