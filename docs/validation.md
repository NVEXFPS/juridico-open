# Validação — v0.2.0

## Testes automatizados

Comandos na raiz:

```sh
python -m unittest discover -s tests -v
python scripts/check_skills.py
git diff --check
```

A suíte local passou com 18 testes em Python 3.14.7. A suíte cobre integridade contra blobs Git, caminhos inseguros, arquivos ignorados e alterações escondidas, YAML inválido, preservação do índice em falha, consulta literal, revisão divergente, exclusão de documentos auxiliares, fonte da Constituição, migração de índice e artigos com números repetidos, letras e linhas. Metadados YAML não são tratados como dispositivos. O teste de sincronização usa repositórios temporários; o shell de recuperação de PR usa comandos simulados.

O checker das nove skills verifica estrutura e frontmatter, não correção jurídica. As nove skills também passaram no validador de formato de skills.

## Amostra real

Upstream: `c9f21b4ab11aa0d7ca6fe861d75028e94219c2d6`.

Checkout sparse com Constituição e três Markdown auxiliares: índice v2 contém **uma norma**, com **três documentos excluídos**. A busca não retorna o pedido de Pix do README. O art. 5 retorna duas ocorrências, preservadas separadamente: linhas 67–281 e 5565–5575. A primeira referência foi verificada pela CLI, incluindo texto e linhas.

Fonte extraída: https://www.planalto.gov.br/ccivil_03/constituicao/constituicaocompilado.htm

SHA-256 da Constituição: `32619869bc81b4eb97e0ec344daa7295fe581701a8e7804a5bf5039ec4f71774`.

## Avaliação das skills

[Resultados e método](../evals/README.md): sete solicitações sintéticas executadas uma vez e avaliadas qualitativamente. Não houve revisão jurídica profissional nem medição de acurácia em casos completos. As respostas integrais estão registradas; limitações de cobertura e reprodutibilidade são explícitas.

## Limites

Não foi indexado ou auditado o acervo integral. Classificação conservadora pode excluir documentos sem metadados. A extração de artigos não consolida vigência, redações históricas ou formatos não reconhecidos. Resultados não constituem parecer ou consulta profissional. A API de baixo nível sem manifest serve a fixtures; use a CLI para comparar conteúdo à revisão Git.

O CI testa Python 3.11 e 3.14. Consulte [as execuções](https://github.com/criptogus/juridico-open/actions) para o estado da revisão atual. A primeira sincronização remota passou sem mudança upstream; criação de PR com mudança real não foi demonstrada.
