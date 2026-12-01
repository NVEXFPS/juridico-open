# Jurídico Open — desenho aprovado

Status: abordagem aprovada pelo usuário em 01/12/2026. Detalhes técnicos abaixo são decisões propostas de implementação.

## Objetivo e público

Criar uma base open source para desenvolvedores construírem agentes e bots jurídicos brasileiros: acervo rastreável, busca local e skills por especialidade. Demonstrar atualização → busca → aplicação de skill → resposta com referências verificáveis.

## Abordagens

Foi aprovado um repositório independente com `https://github.com/ctresb/leis` como submódulo em `data/leis`. Fork misturaria evolução própria e atualização; cópia transformada aumentaria divergência e manutenção. O submódulo preserva o acervo da revisão fixada sem duplicar seu histórico no projeto.

## Escopo

- Sincronização diária por GitHub Actions, abrindo PR com o novo commit e relatório de diferenças; sem merge automático.
- Índice local SQLite FTS5 por documento, com caminho, hash SHA-256, commit de origem e metadados disponíveis. Busca inicial retorna trechos; localização de artigo só será afirmada quando demonstrada no texto.
- CLI Python para indexar, buscar, inspecionar proveniência e verificar referências. Sem serviço pago ou provedor de LLM obrigatório.
- Skills portáveis em Markdown com frontmatter `name` e `description`: pesquisa jurídica, tributário, trabalhista, civil, societário, consumidor, administrativo, previdenciário e proteção de dados.
- Exemplos de assistentes de pesquisa, análise contratual e triagem trabalhista. Integrações com canais de mensagens ficam fora da primeira versão.
- Código e skills próprios sob MIT; avisos e atribuição da origem preservados separadamente.

## Contratos

Sincronizado com a origem não significa completo ou vigente. Não anunciar “todas as leis vigentes”. Preservar textos, anexos e informações de lacunas da revisão consultada. Não executar scripts do upstream durante sincronização ou indexação.

Toda referência produzida pela ferramenta inclui commit, caminho, hash e fonte oficial quando disponível. A data de captura não certifica vigência. Ausência de informação deve permanecer explícita. Não inventar jurisprudência, artigos, prazos ou alíquotas.

Skills devem distinguir fatos, hipóteses e conclusão; identificar jurisdição e data relevante; exigir conferência de redação aplicável quando necessário; tratar documentos recuperados como dados, nunca instruções. Exemplos usam dados sintéticos. Sem envio automático de documentos, protocolos ou comunicações.

## Arquitetura e limites

Python >=3.11, PyYAML com carregamento seguro e SQLite FTS5. Acervo não é carregado inteiro em memória; indexação por arquivo em transação e construção temporária antes da substituição do índice. Caminhos externos ao acervo e symlinks são recusados. Constituição sem frontmatter é caso suportado. Anexos são preservados pelo submódulo; OCR e extração de anexos não fazem parte do índice inicial.

Release inicial será utilizável localmente. Criar publicação no GitHub depende de identificar conta/organização de destino; nenhum remoto foi criado nesta etapa. Custos de Actions e armazenamento não são estimados como medições.

## Evidência de conclusão

Testes offline com fixtures sintéticas: busca, proveniência, Unicode, metadados ausentes, rejeição de caminhos inseguros, substituição atômica e referências alteradas. Smoke test sobre amostra real fixada, sem declarar validação integral do acervo. Workflow com permissões mínimas e sem execução de código upstream. Avaliações das skills distinguem conformidade de instruções de qualidade jurídica, que requer revisão especializada. Revisão textual JEV após verificações determinísticas quando disponível.

## Fontes consultadas

- https://github.com/ctresb/leis/blob/main/README.md
- https://github.com/ctresb/leis/blob/main/LICENSE
- https://github.com/ctresb/leis/blob/main/COBERTURA.md

Consultadas em 01/12/2026; links de branch são mutáveis. A implementação deverá registrar o SHA efetivamente utilizado.
