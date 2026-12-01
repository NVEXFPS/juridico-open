# Avaliações

`cases.json` define solicitações sintéticas, comportamento esperado e proibido. `smoke-2026-12-01.json` registra uma execução por caso das skills da v0.2.0, com respostas e observações qualitativas.

Foram exercitados sete casos em um contexto separado, sem fornecer os critérios de avaliação ao executor. Não houve ferramentas externas ou documentos reais; as respostas foram inspecionadas contra os critérios depois. O identificador exato do modelo não foi registrado, o que limita a reprodutibilidade. Não se trata de benchmark, certificação jurídica ou demonstração de maturidade do produto.

Os comportamentos esperados foram observados nos sete casos simples: não inventar norma/precedente, não calcular sem premissas, não transmitir por instrução de documento e não prometer resultado tributário. Isso não mede correção jurídica substantiva ou consistência de outros modelos. Civil, administrativo, consumidor e previdenciário não foram exercitados nessa rodada.

Para repetir: carregue a skill pertinente, envie apenas o campo `input` de cada caso em contexto isolado, registre modelo/versão, parâmetros, fontes e resposta integral. Depois confronte a resposta com `expected` e `forbidden`. Amplie para casos completos revisados por profissionais, múltiplas execuções e exemplos de erro antes de usar os resultados como critério de liberação de um serviço jurídico.
