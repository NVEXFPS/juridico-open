"""Runnable offline demonstration of the Jurídico Open Python API with synthetic norms."""

import json
import tempfile
from pathlib import Path

from juridico_open import build_index, read_excerpt, search, verify_reference


def run_demo() -> dict:
    root_repo = Path(__file__).resolve().parents[1]
    skill_prompt = (root_repo / "skills" / "tributario" / "SKILL.md").read_text(encoding="utf-8")

    with tempfile.TemporaryDirectory() as tmp:
        corpus = Path(tmp) / "corpus"
        fed = corpus / "federal"
        fed.mkdir(parents=True)
        db = Path(tmp) / "index.sqlite"
        commit = "0" * 40

        (fed / "lei-sintetica.md").write_text(
            "---\n"
            "titulo: Lei Complementar Sintética nº 214\n"
            "tipo: Lei Complementar\n"
            "numero: '214'\n"
            "revogada: false\n"
            "urn: urn:lex:br:federal:lei.complementar:2025-01-16;214\n"
            "fonte: https://example.org/lcp-214\n"
            "---\n"
            "# Lei Complementar Sintética\n\n"
            "**Art. 1º** Fica instituído tributo sintético de teste.\n\n"
            "**Art. 10.** A base de cálculo é o valor da operação.\n",
            encoding="utf-8",
        )

        stats = build_index(corpus, db, commit)
        hits = search(
            db,
            "art 10 base calculo",
            filters={"tipo": "Lei Complementar", "excluir_revogadas": True},
        )
        excerpt = read_excerpt(corpus, hits[0]["path"], commit, article=hits[0]["article_number"])
        verified = verify_reference(corpus, hits[0], commit)

        return {
            "loaded_skill_chars": len(skill_prompt),
            "index_stats": stats,
            "top_hit": hits[0],
            "article_text": excerpt["sections"][0]["text"],
            "verified": verified,
        }


if __name__ == "__main__":
    print(json.dumps(run_demo(), ensure_ascii=False, indent=2))
