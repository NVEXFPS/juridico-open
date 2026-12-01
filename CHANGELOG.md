# Changelog

## 0.3.1 — 01/12/2026

- Permite leitura pelo índice de normas sem cabeçalhos de artigo reconhecidos.
- Preserva normas oficialmente sem número, mantendo o campo original vazio.
- Versiona artefatos de índice também pelo gerador e publica estatísticas junto ao arquivo.
- Corrige o cabeçalho HTTP da descoberta de releases do GitHub: a API recebe JSON, enquanto o download dos artefatos continua binário. Evita HTTP 415 no comando `download-index`.

## 0.3.0 — 01/12/2026

- Schema 4: tabela de documentos com metadados tipados (`tipo`, `uf`, `ano`, `versao`, `revogada`) e índice FTS por artigo, com linhas e preâmbulo pesquisável. Índices de schema 1, 2 ou 3 precisam ser reconstruídos.
- Leitura do índice Git em fluxo (`git ls-files -s -t -z`); entradas skip-worktree de checkout sparse são ignoradas. A CLI não monta o manifest completo em memória.
- Busca com `--tipo`, `--uf`, `--ano`, `--versao`, `--excluir-revogadas`, `--offset` e `--jsonl`; consultas de número de artigo (`Art. 5º`) priorizam o dispositivo correspondente.
- Comando `info` mostra commit, contagem, data de construção e schema do índice.
- `verify --references` aceita lista ou JSONL e informa total, itens verificados e falhas; código 1 se qualquer referência falhar.
- Árvores de auditoria (`_*`, `candidatos/`, `snapshots/`, `backup/`, `auditorias/`) excluídas por padrão; `--allow-audit` as inclui.
- Erro acionável para checkout com CRLF, tratamento de BOM e limite de tamanho do frontmatter.
- Empacotamento: skills instaladas em `share/juridico-open/skills`, metadados e licença no wheel, versão única entre pacote e `pyproject.toml`.
- `ruff` no CI, smoke test do wheel e instalação limpa; workflow de sincronização persiste credenciais para o push e tem teste com remoto local.

- `fetch` por presets, leitura de corpus ou índice, modos de busca e prefixo de caminho.
- MCP somente leitura com ferramentas em português e inglês, limites de resposta e revisão do corpus conferida a cada verificação.
- `download-index` valida checksum e compatibilidade antes de substituir o índice local. Workflow publica artefatos `indice-v4-*` para Constituição, federal e jurisprudência.
- Nove skills com normas de partida e caminhos verificados; dezesseis casos para avaliação heurística de respostas.
- 84 testes de integração e CI em Python 3.11–3.14; construção do wheel também a partir do pacote-fonte, com o manifesto das skills incluído.

## 0.2.0 — 01/12/2026

- Aviso jurídico explícito e nota de atribuição com art. 8º, IV, da Lei 9.610/1998.
- Índice de normas separado de README, progresso e outros arquivos auxiliares. Reconstrução de índices anteriores obrigatória.
- Fonte oficial da Constituição extraída do próprio texto.
- Consulta por número de artigo com linhas e verificação de integridade; múltiplas ocorrências são preservadas.
- Procedimentos especializados das skills ampliados com entregas e critérios próprios.
- Diários internos retirados da árvore atual; histórico Git anterior preservado.
- README informa tamanho reportado do upstream e diferencia esse número do espaço necessário para uso.

## 0.1.0 — 01/12/2026

Primeiro lançamento: submódulo, CLI de busca e verificação, nove skills, três exemplos e sincronização por PR.
