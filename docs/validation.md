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
