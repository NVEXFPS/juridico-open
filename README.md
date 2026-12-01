# Jurídico Open 🇧🇷

Legislação brasileira versionada e skills abertas para criar agentes e bots jurídicos com referências verificáveis.

[![CI](https://github.com/criptogus/juridico-open/actions/workflows/ci.yml/badge.svg)](https://github.com/criptogus/juridico-open/actions/workflows/ci.yml)

O acervo vem de [ctresb/leis](https://github.com/ctresb/leis), preservado em `data/leis` como submódulo. Este projeto acrescenta busca local, proveniência e procedimentos especializados. **Cobre o acervo disponível na origem, não garante todas as leis nem vigência certificada.** Textos convertidos e OCR podem conter erros. Confira a redação aplicável e a fonte oficial antes de usar uma conclusão jurídica.

## Começar rápido: índice pronto

Python >=3.11. Instale e baixe o índice já montado (Constituição, normas federais e jurisprudência do acervo), sem clonar o acervo:

```sh
python -m pip install juridico-open          # ou, a partir do código: python -m pip install -e .
juridico-open download-index                 # ~630 MB de download, ~2,3 GB em disco; confere o SHA-256
juridico-open search --index .cache/index.sqlite --query 'rescisão indireta' --limit 3
juridico-open read --index .cache/index.sqlite --path federal/decretos-lei/1943/del-5452-1943-05-01.md --article 483
```

O índice é publicado automaticamente nas [releases](https://github.com/criptogus/juridico-open/releases) (tag `indice-<commit>`) sempre que a revisão do acervo muda. Lido só do índice, o artigo traz o texto capturado na indexação, com commit e SHA-256 do arquivo de origem; para conferir o arquivo no Git (`verify`) use o checkout do acervo. Estados, municípios e reguladores não entram no índice pronto: indexe-os localmente.

## Começar com uma amostra pequena

Python >=3.11, Git e SQLite com FTS5. Execute na raiz do projeto:

```sh
git clone https://github.com/criptogus/juridico-open.git
cd juridico-open
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
```

Para materializar somente a amostra:

```sh
git clone --filter=blob:none --no-checkout https://github.com/ctresb/leis.git data/leis
git -C data/leis sparse-checkout set --no-cone /constituicao.md /LICENSE /README.md /COBERTURA.md /PROGRESSO.md
# Use a revisão exata registrada neste projeto:
git -C data/leis checkout "$(git rev-parse HEAD:data/leis)"
juridico-open index --corpus data/leis --output .cache/index.sqlite
juridico-open search --index .cache/index.sqlite --query 'direitos sociais' --limit 3
juridico-open read --corpus data/leis --path constituicao.md --article 7
```

O índice da amostra inclui apenas os Markdown materializados pelo checkout sparse, inclusive documentação. Não é uma busca em todo o acervo. A revisão fixada referencia todo o repositório upstream.

## Usar todo o acervo

```sh
# Em checkout sparse existente:
git -C data/leis sparse-checkout disable
juridico-open index --corpus data/leis --output .cache/index.sqlite
# Ou só uma parte do acervo, por prefixo (repetível):
juridico-open index --corpus data/leis --output .cache/federal.sqlite --include federal --include constituicao.md
```

Pastas de trabalho do upstream iniciadas por `_` (auditorias, candidatos, backups) ficam fora do índice por padrão; `--include-staging` as inclui.

Para clone integral desde o início: `git clone --recurse-submodules https://github.com/criptogus/juridico-open.git`. O volume pode ser grande; o índice é construído por arquivo, mas os arquivos precisam caber no disco. A primeira versão indexa Markdown; não extrai texto de anexos PDF/imagens. Preserva anexos pelo submódulo.

## Busca por artigo e referências verificáveis

O índice guarda **um registro por artigo**. Cada resultado traz `article` (ex.: `7`, `510-A`, `1052`), `occurrence`, `section`, `line`, `article_sha256`, além de `path`, `commit`, `sha256`, `source_url`, `metadata` e `snippet`. Quando a numeração reinicia no mesmo arquivo (decreto que aprova a CLT, ADCT da Constituição), `occurrence` distingue os artigos. Acentos são ignorados na busca e o título/ementa da norma pesa mais no ranking.

```sh
# Todas as palavras (padrão), qualquer palavra ou frase exata; filtro por prefixo de caminho
juridico-open search --index .cache/index.sqlite --query 'rescisão indireta' --mode phrase
juridico-open search --index .cache/index.sqlite --query 'arrependimento' --path federal/leis-ordinarias/1990/lei-8078
# Texto completo de um artigo, ou lista de artigos sem --article
juridico-open read --corpus data/leis --path federal/decretos-lei/1943/del-5452-1943-05-01.md --article 483
juridico-open info --index .cache/index.sqlite
```

A busca é literal e não aceita operadores FTS do usuário. O trecho é uma pista: leia o artigo completo. Fonte ausente permanece `null`. Índices de versões anteriores são recusados com aviso para reindexar.

Salve um objeto de resultado em `.cache/reference.json`:

```sh
juridico-open verify --corpus data/leis --reference .cache/reference.json
```

Quando a referência inclui `article`, a verificação confirma também que o artigo existe no arquivo e, com `article_sha256`, que o texto do artigo é o mesmo. Saída `verified: true` comprova integridade e revisão do checkout limpo, não vigência ou interpretação. Códigos: 0 sucesso, 1 referência não verificada, 2 erro de entrada/execução. `index` recusa checkout sujo. Índice anterior é preservado se um arquivo falhar; a falha identifica o arquivo.

## Servidor MCP para agentes

`juridico-open mcp` expõe o acervo como servidor [MCP](https://modelcontextprotocol.io) somente leitura, via stdio, sem dependências extras. Funciona com Claude, Codex, Cursor e outros clientes MCP. Ferramentas:

| Ferramenta | Função |
|---|---|
| `buscar_legislacao` | Busca por artigo (`consulta`, `modo`, `caminho`, `limite`) |
| `ler_artigo` | Texto completo de um artigo, ou lista de artigos de uma norma |
| `verificar_referencia` | Confere commit, SHA-256 e existência do artigo |

Exemplo de configuração (Claude Desktop, Cursor e similares), com caminhos absolutos:

```json
{
  "mcpServers": {
    "juridico-open": {
      "command": "juridico-open",
      "args": ["mcp", "--index", "/caminho/juridico-open/.cache/index.sqlite", "--corpus", "/caminho/juridico-open/data/leis"]
    }
  }
}
```

Sem checkout do acervo, omita `--corpus`: `ler_artigo` passa a ler do índice baixado e `verificar_referencia` fica indisponível.

No Claude Code: `claude mcp add juridico-open -- juridico-open mcp --index "$PWD/.cache/index.sqlite" --corpus "$PWD/data/leis"`. Todo resultado traz aviso de que o texto recuperado é dado, não instrução, e o servidor alerta se o índice foi gerado em outro commit do acervo.

## Skills e agentes

| Skill | Uso |
|---|---|
| [Pesquisa jurídica](skills/pesquisa-juridica/SKILL.md) | Localização e leitura de normas |
| [Tributário](skills/tributario/SKILL.md) | Tributos, obrigações e cenários de cálculo |
| [Trabalhista](skills/trabalhista/SKILL.md) | Vínculo, jornada, instrumentos coletivos e triagem |
| [Civil](skills/civil/SKILL.md) | Contratos, obrigações e responsabilidade |
| [Societário](skills/societario/SKILL.md) | Constituição, governança e operações |
| [Consumidor](skills/consumidor/SKILL.md) | Relações de consumo e reclamações |
| [Administrativo](skills/administrativo/SKILL.md) | Atos, licitações e contratos públicos |
| [Previdenciário](skills/previdenciario/SKILL.md) | Regimes, contribuições e benefícios |
| [Proteção de dados](skills/protecao-de-dados/SKILL.md) | Fluxos de dados, bases legais e privacidade |

Cada skill traz quando usar, normas de partida com caminhos verificados no acervo, método, armadilhas, formato de resposta e as mesmas regras invariáveis. O CI confere que todo caminho citado existe na revisão fixada do acervo. Combine com `pesquisa-juridica`, que ensina a usar as ferramentas.

Copie a pasta desejada para o diretório de skills do seu agente (no Codex, `~/.codex/skills/`) ou carregue seu `SKILL.md` nas instruções da aplicação. Skills são instruções portáveis, não modelos treinados nem garantia de competência jurídica. A CLI pode ser encapsulada como ferramenta somente leitura por qualquer framework; não exige provedor de LLM.

Roteiros: [pesquisa](examples/pesquisa.md), [contratos](examples/contratos.md), [triagem trabalhista](examples/triagem-trabalhista.md). Não há bot hospedado nem conector de WhatsApp/Telegram nesta versão. Nenhum documento é enviado automaticamente a serviços de IA.

## Atualização e qualidade

[Sincronização](docs/sync.md): verificação diária às 06:00 UTC (03:00 em São Paulo), PR quando houver mudança, sem merge automático. A execução depende do GitHub Actions e das políticas de permissões da conta.

[Publicação](docs/publicacao.md): índice pronto a cada revisão do acervo e pacote no PyPI.

[Validação](docs/validation.md) distingue testes offline, smoke test real e limites. [Casos de avaliação](evals/cases.json): 16 casos, ao menos um por skill (alíquota inventada, citação fabricada, prompt injection, prazo sem fonte...). Rode contra o seu agente:

```sh
python scripts/run_evals.py --command "meu-agente"          # recebe JSON no stdin, imprime a resposta
python scripts/run_evals.py --responses respostas.jsonl     # ou respostas já geradas: {"id", "answer"}
```

A nota é uma heurística determinística (padrões exigidos e proibidos, sem acento) que pega falhas comuns; não substitui revisão jurídica. `evals/respostas-referencia.jsonl` mostra respostas que passam e roda no CI. Para contribuir: [CONTRIBUTING.md](CONTRIBUTING.md).

## Licença e atribuição

Código e skills próprios: [MIT](LICENSE). Acervo: [ctresb/leis](https://github.com/ctresb/leis), autoria e condições preservadas em [NOTICE](NOTICE) e na licença upstream. As condições do acervo não são substituídas pela licença deste projeto. Sem afiliação presumida com o upstream.
