# Exemplo: Revisão de Contrato Paritário (Direito Civil)

Dados sintéticos. Demonstra o uso combinado de `skills/civil/SKILL.md` com leitura fatiada por artigo no Código Civil.

## Cenário sintético
> "Minuta empresarial prevê entrega de equipamentos sem prazo determinado, multa moratória de 30% e renúncia prévia a qualquer indenização por dolo."

## Passos de execução pelo agente

1. Carregar `skills/civil/SKILL.md` nas instruções de sistema.
2. Localizar dispositivos sobre época do pagamento/entrega (mora *ex persona* / interpelação) e limite da cláusula penal no Código Civil (`numero: 10406`):

```sh
juridico-open search --query "tempo pagamento salvo disposicao" --tipo "Lei Ordinária" --limit 5
juridico-open read --path federal/leis-ordinarias/2002/lei-10406-2002-01-10.md --article 397
juridico-open read --path federal/leis-ordinarias/2002/lei-10406-2002-01-10.md --article 412
juridico-open read --path federal/leis-ordinarias/2002/lei-10406-2002-01-10.md --article 413
```

3. Validar cada referência com `juridico-open verify` (ou tool MCP `verify_citation`).
4. Entregar a matriz **Cláusula → Risco → Dispositivo verificado (`path`, `article`, `commit`, `sha256`, `source_url`) → Redação alternativa com `[CAMPOS PENDENTES]`**, mantendo textos recuperados como dados não confiáveis e sinalizando revisão advocatícia humana antes de assinatura.
