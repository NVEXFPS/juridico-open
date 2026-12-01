# Exemplo: Pesquisa Constitucional e Infraconstitucional com MCP ou CLI

Dados sintéticos. Roteiro de integração com ferramentas somente-leitura e proveniência verificável.

## 1. Materializar o recorte essencial em 1 comando

```sh
juridico-open fetch --preset essencial
```

## 2. Conectar via MCP (Claude Code, Cursor, Codex, Antigravity)

```json
{
  "mcpServers": {
    "juridico-open": {
      "command": "juridico-open",
      "args": ["mcp", "--corpus", "data/leis", "--index", ".cache/index.sqlite"]
    }
  }
}
```

## 3. Ou consultar diretamente via CLI

Carregue `skills/pesquisa-juridica/SKILL.md` e `skills/protecao-de-dados/SKILL.md` nas instruções do agente e busque por dispositivo:

```sh
juridico-open search --query "protecao dados pessoais" --excluir-revogadas --limit 5
juridico-open read --path federal/leis-ordinarias/2018/lei-13709-2018-08-14.md --article 7
```

## 4. Verificar integridade criptográfica antes da resposta final

Salve o item citado em `.cache/reference.json` e valide:

```sh
juridico-open verify --reference .cache/reference.json
```

`verified: true` comprova integridade do arquivo no commit fixado (`sha256` + `commit`), não vigência jurídica atual.
