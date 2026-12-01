"""Structural checks for skills. Not a legal or behavioral certification.

Usage: python scripts/check_skills.py [--corpus data/leis]
With --corpus (a clone of ctresb/leis, blobless is enough), every corpus path cited
in a skill is checked against the revision pinned in this repository.
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = {
    "administrativo",
    "civil",
    "consumidor",
    "pesquisa-juridica",
    "previdenciario",
    "protecao-de-dados",
    "societario",
    "trabalhista",
    "tributario",
}
REQUIRED_SECTIONS = [
    "## Quando usar",
    "## Normas de partida",
    "## Método",
    "## Armadilhas",
    "## Formato da resposta",
    "## Regras invariáveis",
]
CORPUS_PATH = re.compile(
    r"`((?:constituicao\.md)|(?:(?:federal|jurisprudencia|reguladores)/[^`<>\s]+))`"
)
MAX_SHARED_LINES = 0.25


def parse(path: Path) -> tuple[dict, str]:
    parts = path.read_text(encoding="utf-8").split("---", 2)
    assert len(parts) == 3, f"{path}: missing frontmatter"
    return yaml.safe_load(parts[1]), parts[2]


def specific_lines(body: str) -> set[str]:
    specific = body.split("## Regras invariáveis")[0]
    return {line.strip() for line in specific.splitlines() if len(line.strip()) > 30}


def check_paths(skills: dict, corpus: Path) -> list[str]:
    revision = subprocess.check_output(
        ["git", "-C", str(ROOT), "rev-parse", "HEAD:data/leis"], text=True
    ).strip()
    errors = []
    for name, body in skills.items():
        for cited in sorted(set(CORPUS_PATH.findall(body))):
            if not cited.endswith(".md") and not cited.endswith("/"):
                continue  # prefix example used in search filters
            target = cited.rstrip("/")
            listing = subprocess.run(
                ["git", "-C", str(corpus), "ls-tree", revision, "--", target],
                capture_output=True,
                text=True,
            )
            if listing.returncode != 0 or not listing.stdout.strip():
                errors.append(f"{name}: `{cited}` not found at corpus revision {revision[:12]}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus", type=Path, help="Clone of ctresb/leis to validate cited paths")
    args = parser.parse_args()
    files = sorted((ROOT / "skills").glob("*/SKILL.md"))
    names = {path.parent.name for path in files}
    assert names >= EXPECTED, f"Unexpected skills: {sorted(names ^ EXPECTED)}"
    skills, rules = {}, set()
    for path in files:
        meta, body = parse(path)
        assert meta["name"] == path.parent.name, path
        description = meta.get("description")
        assert isinstance(description, str) and 80 <= len(description) <= 1024, (
            f"{path}: description length"
        )
        positions = [body.find(section) for section in REQUIRED_SECTIONS]
        missing = [s for s, p in zip(REQUIRED_SECTIONS, positions, strict=True) if p < 0]
        assert not missing, f"{path}: missing {missing}"
        assert positions == sorted(positions), f"{path}: sections out of order"
        assert CORPUS_PATH.search(body.split("## Método")[0]), (
            f"{path}: no corpus path in Normas de partida"
        )
        skills[path.parent.name] = body
        rules.add(body.split("## Regras invariáveis")[1].strip())
    assert len(rules) == 1, "Regras invariáveis differ between skills; keep one shared text"
    lines = {name: specific_lines(body) for name, body in skills.items()}
    for name, own in lines.items():
        for other, theirs in lines.items():
            if name < other and own:
                shared = len(own & theirs) / min(len(own), len(theirs))
                assert shared <= MAX_SHARED_LINES, (
                    f"{name} and {other} share {shared:.0%} of specific lines"
                )
    if args.corpus:
        errors = check_paths(skills, args.corpus)
        if errors:
            print("\n".join(errors), file=sys.stderr)
            return 1
        print("corpus paths: all found at pinned revision")
    print(f"{len(files)} skills: structure valid (not a legal or behavioral certification)")
    return 0


def load_skill(path: Path) -> dict:
    meta, body = parse(path)
    return dict(meta, body=body)


if __name__ == "__main__":
    sys.exit(main())
