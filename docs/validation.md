# Validação — 01/12/2026

## Executado localmente

- Python 3.14.7, instalação editável em venv com PyYAML.
- `python -m unittest discover -s tests -v`: 12 testes passaram.
- `python scripts/check_skills.py`: nove skills com frontmatter válido.
- Validador oficial de skills executado para tributário: válido.
- Smoke test no upstream `c9f21b4ab11aa0d7ca6fe861d75028e94219c2d6`: quatro Markdown materializados no checkout sparse; indexação, busca e verificação da Constituição passaram.
- Referência: `constituicao.md`, SHA-256 `32619869bc81b4eb97e0ec344daa7295fe581701a8e7804a5bf5039ec4f71774`.

## Revisão independente e correções

A revisão identificou três problemas, corrigidos com testes de regressão observados falhando antes e passando após a correção:

1. Conteúdo local ignorado poderia receber proveniência Git incorreta. A CLI agora usa o manifest de HEAD, filtra arquivos não versionados e compara bytes ao blob Git, inclusive alterações escondidas por assume-unchanged.
2. Branch de atualização existente sem PR não era recuperado. O workflow consulta PR aberto e cria o ausente sem sobrescrever o branch. Teste executa o shell real com Git/GitHub simulados.
3. SQLite inválido/inexistente escapava do tratamento de erros. A CLI trata sqlite3.Error com saída 2; referências JSON também têm validação de estrutura.

JEV foi tentado após os testes, mas retornou `Could not start Jev CLI`; não forneceu avaliação e não influenciou a conclusão. A revisão independente e os testes são as evidências disponíveis.

## Limites

Não foi indexado nem auditado todo o acervo. O índice da amostra inclui documentação e não representa cobertura jurídica integral. A API Python de baixo nível aceita arquivos sintéticos sem manifest para testes; para garantir correspondência ao Git use a CLI, que fornece manifest de HEAD. Verificação de referência não certifica vigência ou interpretação.

As skills foram inspecionadas e verificadas estruturalmente; os casos de evals/cases.json não foram avaliados em LLMs ou por uma banca jurídica. Exemplos são roteiros de integração, não bots hospedados. Recuperação de PR foi testada por mocks; PR real só pode ser demonstrado quando existir uma mudança upstream.

Resultados de Actions e publicação devem ser consultados diretamente no GitHub. Não interpretar testes locais como execução remota.

## Publicação e CI

Repositório público: https://github.com/criptogus/juridico-open

CI remoto passou em Python 3.11 e 3.14: https://github.com/criptogus/juridico-open/actions/runs/46614584212

Clone limpo do repositório publicado com instalação não editável: 12 testes e checker das nove skills passaram. A configuração deste repositório permite criação de PR por Actions; o padrão do token permanece somente leitura e o workflow de sincronização solicita as permissões específicas.

Primeira sincronização remota concluída com sucesso: https://github.com/criptogus/juridico-open/actions/runs/46614606911 . Como a origem já estava na revisão fixada, nenhum PR de atualização era necessário. Criação de PR com mudança real continua não demonstrada; recuperação de branch sem PR foi testada com comandos simulados.

## Versão 0.2.0 — busca por artigo, MCP e skills especializadas

Executado localmente em Python 3.11:

- `python -m unittest discover -s tests`: 36 testes passaram (busca por artigo, numeração reiniciada, filtros, leitura, verificação por artigo, servidor MCP, executor de avaliações).
- `ruff check .`: sem apontamentos.
- `python scripts/check_skills.py --corpus <clone blobless de ctresb/leis>`: todos os caminhos citados nas nove skills existem na revisão fixada `c9f21b4ab11aa0d7ca6fe861d75028e94219c2d6`.
- `python scripts/run_evals.py --responses evals/respostas-referencia.jsonl`: 16/16. As respostas de referência foram escritas à mão para provar que as checagens são satisfazíveis; não são saídas de modelo.
- Smoke test no upstream fixado, checkout sparse com Constituição, CLT, CDC, LGPD e LC 116/2003: 5 arquivos, 1.576 artigos indexados em cerca de 5 s. `read` devolveu o art. 483 da CLT e as duas ocorrências do art. 7º da Constituição (direitos sociais e ADCT); busca "arrependimento" filtrada pelo CDC devolveu o art. 49; servidor MCP respondeu `initialize`, `buscar_legislacao` e `ler_artigo` (LGPD, art. 11) via stdio.

Limites: o acervo completo não foi indexado nesta validação. As skills citam artigos e prazos que devem ser confirmados no texto pelo agente; a revisão de conteúdo jurídico por profissional habilitado continua pendente. O Decreto 3.048/1999, os regulamentos da ANPD e o arquivo da EC 141/2026 não foram localizados no acervo e as skills dizem isso.

### Índice pronto e leitura pelo índice

- Índice com Constituição, normas federais e jurisprudência na revisão `c9f21b4`, montado com o mesmo comando do workflow `Release index`: 203.265 arquivos, 727.024 artigos, cerca de 5,5 min para indexar e 2 min para comprimir. Arquivo final de 2,3 GB, 628 MB comprimido (abaixo do limite de 2 GB por arquivo de release do GitHub).
- Busca no índice completo em menos de 0,1 s. A primeira versão repetia os metadados da norma em cada artigo (2,8 GB) e colocava decretos antigos e medidas provisórias à frente das leis; corrigido com metadados guardados uma vez por norma e peso por tipo de norma no ranking. Exemplos após a correção: "dados pessoais sensíveis" → LGPD, art. 11; "considerar rescindido o contrato" → CLT, art. 483.
- A busca é literal: "rescisão indireta" não aparece no texto do art. 483 da CLT e não o encontra. As skills orientam o agente a buscar pelos termos da lei.
- `read --index` devolveu o art. 49 do CDC idêntico ao lido do checkout; `download-index` testado com arquivos locais (SHA-256 correto, incorreto e malformado). O workflow de release e a publicação no PyPI só rodam depois do merge e da configuração no pypi.org; não foram executados.
