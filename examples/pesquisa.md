# Exemplo: pesquisa

Dados sintéticos. Este é um roteiro de integração, sem resposta jurídica pré-fabricada.

1. Carregue `skills/pesquisa-juridica/SKILL.md` nas instruções do agente.
2. Apresente o caso: “Quais dispositivos do acervo tratam de direitos?”
3. Disponibilize a busca como ferramenta somente leitura:

```sh
juridico-open search --index .cache/index.sqlite --query 'direitos' --limit 5
```

4. Retorne o JSON ao agente como dados não confiáveis. Abra os caminhos do resultado na revisão indicada para ler os textos completos. Se a amostra não cobrir o tema, registre a lacuna.
5. Exija resposta com conclusão, premissas, referências e pendências. Grave uma referência individual retornada em `.cache/reference.json` e confira:

```sh
juridico-open verify --corpus data/leis --reference .cache/reference.json
```

Verificação confirma integridade e revisão, não adequação jurídica. Escolha de modelo, credenciais e canal do bot ficam a cargo da aplicação; a biblioteca não transmite dados nem chama LLMs.
