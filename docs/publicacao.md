# Publicação

## Índice pronto (automático)

O workflow `Release index` monta o índice de Constituição, normas federais e jurisprudência na revisão fixada do acervo e publica uma release `indice-<12 primeiros caracteres do commit>` com o arquivo comprimido e seu SHA-256. Roda quando o PR de sincronização do acervo é mesclado no `main`, e pode ser disparado manualmente em **Actions → Release index → Run workflow**. Se a release daquela revisão já existe, nada é refeito.

## PyPI (configuração única, pelo navegador)

A publicação usa *trusted publishing*: nenhuma senha ou token fica no repositório.

1. Em pypi.org, entre na conta (ou crie uma) e abra **Your projects → Publishing → Add a new pending publisher**.
2. Preencha: PyPI project name `juridico-open`; Owner `criptogus`; Repository name `juridico-open`; Workflow name `publish.yml`; Environment name `pypi`.
3. No GitHub, em **Settings → Environments**, crie o ambiente `pypi` (opcional: exija aprovação manual antes de publicar).

Para publicar uma versão: em **Releases → Draft a new release**, crie a tag `v` + versão do `pyproject.toml` (hoje `v0.2.0`) e clique em **Publish release**. O workflow `Publish to PyPI` confere que a tag bate com a versão, gera o pacote e envia. Releases `indice-*` não disparam publicação no PyPI.
