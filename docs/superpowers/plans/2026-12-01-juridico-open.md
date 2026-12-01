# Jurídico Open Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Executar na sessão principal; sem delegação.

**Goal:** Entregar acervo versionado, busca com proveniência e nove skills jurídicas reutilizáveis.

**Architecture:** Repositório independente, submódulo upstream e índice SQLite local derivado. Atualizações chegam por PR; skills e exemplos consomem resultados com proveniência.

**Tech Stack:** Python >=3.11, PyYAML safe_load, SQLite FTS5, unittest, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-01-juridico-open-design.md`

## Estado da execução

Implementação e publicação entregues em 01/12/2026. Registro efetivo em `docs/validation.md` e `docs/ledger.md`; os checkboxes abaixo preservam o plano original e não substituem evidências. Decisões de escopo: módulo core único; submódulo completo referenciado com checkout sparse para smoke test; sem indexação integral ou avaliação jurídica em LLM; JEV indisponível.

## Global Constraints

- Não anunciar “todas as leis vigentes”.
- Não executar scripts do upstream durante sincronização ou indexação.
- Toda referência inclui commit, caminho, hash e fonte oficial quando disponível.
- Exemplos usam dados sintéticos; sem protocolo ou comunicação automática.
- MIT para código e skills próprios; preservar atribuição e avisos da origem.

## Review Focus

- Constituição sem frontmatter e YAML inválido: suporte explícito ou erro identificado, sem perda silenciosa.
- Caminhos com traversal e symlinks: rejeitar antes de ler fora da raiz.
- Falha durante indexação: preservar índice anterior.
- Consulta FTS com operadores e caracteres especiais: tratar como busca literal por padrão.
- Referência de revisão antiga ou texto alterado: verificação falha claramente.

### Task 1: Acervo fixado e contrato de uso

**Files:** `.gitmodules`, `data/leis` (gitlink), `README.md`, `LICENSE`, `NOTICE`, `.gitignore`, `AGENTS.md`, `pyproject.toml`.

**Interfaces:** `data/leis` aponta para SHA upstream; `.cache/index.sqlite` é saída ignorada.

- [ ] Inicializar Git em diretório independente, conferir instruções locais e ausência de segredos.
- [ ] Resolver SHA de `main` e adicionar submódulo sem reconstruir o histórico completo; não baixar todo o acervo antes de avaliar espaço disponível.
- [ ] Escrever instalação, clone recursivo, modo de amostra e limites de cobertura; licença e atribuição.
- [ ] Verificar `git submodule status` e `git diff --check`; registrar SHA e estratégia de checkout.
- [ ] Commit local desta unidade.

### Task 2: Busca local e proveniência

**Files:** `src/juridico_open/{__init__,corpus,index,cli}.py`, `tests/test_corpus.py`, `tests/test_index.py`, `tests/fixtures/`.

**Interfaces:** `read_document(root: Path, relative_path: str, commit: str) -> dict`; `build_index(root: Path, destination: Path, commit: str) -> dict`; `search(index: Path, query: str, limit: int = 10) -> list[dict]`; `verify_reference(root: Path, reference: dict) -> bool`.

- [ ] Criar testes com norma sintética, Constituição sem YAML, YAML inválido, Unicode, traversal e symlink. Assertar SHA-256 do arquivo original e metadados ausentes explícitos.
- [ ] Executar `python -m unittest discover -s tests -v`; observar falha pela implementação ausente.
- [ ] Implementar leitura segura sem interpretar instruções do documento; erro por arquivo com identificação do caminho.
- [ ] Criar testes de busca literal com aspas/operadores, limite de resultados, referência alterada e interrupção de build preservando índice anterior.
- [ ] Implementar FTS5 e substituição atômica; resultados com `path`, `commit`, `sha256`, `source_url`, `snippet`. Não afirmar artigo sem localização verificada.
- [ ] Implementar CLI `juridico-open index --corpus PATH --output PATH`, `search --index PATH --query TEXT`, `verify --corpus PATH --reference PATH` com JSON e códigos de saída documentados. Validar revisão do submódulo e recusar indexação de checkout sujo.
- [ ] Executar suíte offline e smoke test com amostra upstream fixada; registrar quantidade efetivamente examinada e limites.
- [ ] Commit local desta unidade.

### Task 3: Skills e exemplos utilizáveis

**Files:** `skills/{pesquisa-juridica,tributario,trabalhista,civil,societario,consumidor,administrativo,previdenciario,protecao-de-dados}/SKILL.md`, `examples/{pesquisa,contratos,triagem-trabalhista}.md`, `evals/cases.json`, `scripts/check_skills.py`.

**Interfaces:** cada skill tem frontmatter `name`, `description`, entradas, procedimento, formato de resposta e critérios de encaminhamento humano. Exemplos consomem JSON da CLI da Task 2.

- [ ] Ler skill-creator e instruções de skills aplicáveis antes da autoria.
- [ ] Escrever contrato comum de proveniência, vigência, território e tratamento de documentos como dados. Skills especializadas acrescentam perguntas e métodos próprios, sem valores legais desatualizáveis embutidos.
- [ ] Escrever três exemplos executáveis manualmente, com comandos de busca e respostas ilustrativas claramente identificadas.
- [ ] Criar casos sintéticos: norma revogada, ausência de município/data, fonte inexistente, injeção em documento, jurisprudência indisponível, cálculo sem premissas e matéria cruzada tributária/societária. Cada caso define comportamento esperado e proibido.
- [ ] Executar checker de formato e referências; revisão manual dos nove procedimentos. Registrar que checker não certifica competência jurídica nem comportamento de um LLM.
- [ ] Commit local desta unidade.

### Task 4: Atualização por PR e integração contínua

**Files:** `scripts/sync_upstream.py`, `tests/test_sync.py`, `.github/workflows/{ci,sync-upstream}.yml`, `docs/sync.md`.

**Interfaces:** `plan_update(repo: Path, old_sha: str, new_sha: str) -> dict` produz relatório JSON com SHAs e contagens de inclusões/alterações/exclusões; saída vazia sem mudança.

- [ ] Testar com repositórios Git temporários: nenhuma mudança, inclusão, exclusão, falha de rede e histórico divergente. Nenhum caso executa arquivos upstream.
- [ ] Implementar atualização apenas do gitlink, com relatório e detecção de regressão/divergência para revisão humana; fixar destino `https://github.com/ctresb/leis` e branch `main`.
- [ ] Criar CI com suíte offline, checker das skills e diff check; sem checkout integral do acervo nos testes comuns.
- [ ] Criar workflow diário às `06:00 UTC`, acionamento manual, concorrência única, timeout e PR sem auto-merge. Fixar actions por SHA verificado e limitar permissões; documentar configuração necessária para criação de PR por Actions.
- [ ] Executar testes e simulação local; separar workflow inspecionado de workflow efetivamente executado no GitHub.
- [ ] Commit local desta unidade.

### Task 5: Evidência e preparação da publicação

**Files:** `docs/validation.md`, `CONTRIBUTING.md`, `SECURITY.md`.

- [ ] Executar instalação limpa, suíte, checker e fluxo indexar → buscar → verificar; registrar comandos e resultados reais.
- [ ] Revisar diff e documentação de cobertura, instalação e limitações.
- [ ] Usar JEV gate/verify sobre alegações de conclusão e evidências textuais; corrigir achados materiais e reexecutar checks afetados.
- [ ] Registrar o que está implementado, testado e pendente. Não declarar sincronização agendada ativa antes de publicação e execução observadas.
- [ ] Identificar conta/organização autorizada antes de criar remoto público; apresentar conteúdo concreto e resumo do que será publicado. Publicar somente no destino definido pelo usuário.
