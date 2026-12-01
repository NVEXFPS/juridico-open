# Validação — v0.3.1

## Pacote e testes

- 87 testes automatizados passaram; CI em Python 3.11–3.14 aprovado na revisão da release.
- Ruff e construção de wheel e pacote-fonte passaram. O wheel foi reconstruído a partir do pacote-fonte.
- Instalação fora do checkout: CLI e nove skills disponíveis. O wheel obteve a amostra do acervo e realizou busca.
- Os pacotes publicados têm checksums. O pacote-fonte inclui o helper de empacotamento das skills.

[Release do pacote](https://github.com/criptogus/juridico-open/releases/tag/v0.3.1) · [CI da revisão](https://github.com/criptogus/juridico-open/actions/runs/46648515302).

## Índice público

[Artefato validado](https://github.com/criptogus/juridico-open/releases/tag/indice-v4-c9f21b4ab11a-v0.3.1): schema 4, gerador 0.3.1, acervo `c9f21b4ab11aa0d7ca6fe861d75028e94219c2d6`.

| Medida | Resultado |
|---|---:|
| Documentos indexados | 203.265 |
| Trechos totais (`articles`) | 752.126 |
| Segmentos com cabeçalho de artigo reconhecido | 548.861 |
| Preâmbulos ou textos sem segmentação | 203.265 |
| Candidatos normativos ausentes no recorte | 0 |
| Caminhos extras em relação ao recorte | 0 |
| Arquivo comprimido | 442.641.086 bytes |

O conjunto de caminhos foi comparado com os candidatos normativos de Constituição, federal e jurisprudência na revisão fixada. Esse recorte não inclui estados, municípios ou reguladores e não representa todo o ordenamento brasileiro. Há textos históricos e revogados.

O download via CLI pública passou na verificação de SHA-256 e schema. SHA-256 do comprimido: `e83b3a9a6786be03227845fe0a70c62b9c79038eaafc6ff9e2d195f918930882`.

Foram exercitados busca por proteção de dados, leitura de decreto sem número e leitura do art. 11 da LGPD via MCP sem checkout do corpus. A CLI mantém leitura pelo índice e verificação contra Git como operações distintas: integridade do artefato não certifica vigência ou interpretação.

## Skills e limites

As nove skills passaram nas verificações de formato e de caminhos citados no acervo fixado. Os 16 casos com respostas de referência testam o avaliador heurístico; não são 16 execuções independentes de um modelo. O smoke test qualitativo anterior está documentado em [evals/README.md](../evals/README.md).

Não houve auditoria jurídica integral do acervo ou certificação das skills por profissionais. A extração de artigos é conservadora, não consolida vigência nem reconhece todos os formatos. Veja LEGAL.md. Publicação no PyPI depende da configuração de trusted publishing na conta responsável; os pacotes estão disponíveis no GitHub.
