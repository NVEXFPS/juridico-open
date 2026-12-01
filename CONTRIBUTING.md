# Contribuir

Use Python >=3.11. Instale com `python -m pip install -e '.[dev]'`. Execute `ruff check .`, `python -m unittest discover -s tests -v`, `python scripts/check_skills.py`, `python scripts/run_evals.py --responses evals/respostas-referencia.jsonl` e `git diff --check`. Se citar caminhos do acervo numa skill, valide com `python scripts/check_skills.py --corpus data/leis` (basta um clone blobless).

Inclua teste reproduzível para mudanças de comportamento. Use exemplos sintéticos. Correções no acervo pertencem ao upstream; aqui atualizamos o submódulo. Novas skills seguem as seções verificadas por `scripts/check_skills.py` (Quando usar, Normas de partida, Método, Armadilhas, Formato da resposta, Regras invariáveis), citam apenas caminhos existentes no acervo e ganham ao menos um caso em `evals/cases.json`. Não inclua textos doutrinários protegidos nem documentos pessoais. Casos em evals/cases.json têm checagens heurísticas; aprovação neles não certifica qualidade jurídica.
