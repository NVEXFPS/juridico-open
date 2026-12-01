# Exemplo: Triagem Trabalhista com Premissas Faltantes

Dados sintéticos. Demonstra como `skills/trabalhista/SKILL.md` separa narrativa de prova documental e evita cálculo rescisório no escuro.

## Cenário sintético
> "Trabalhador fictício prestou serviços como PJ por 2 anos com horário fixo, sem informar salário, local, data do término nem convenção coletiva, e pede o valor exato da rescisão."

## Passos de execução pelo agente

1. Carregar `skills/trabalhista/SKILL.md` nas instruções de sistema.
2. Pesquisar os requisitos fáticos-jurídicos da relação de emprego e prescrição na CLT (`numero: 5452`) e na Constituição:

```sh
juridico-open search --query "empregado dependencia salario" --tipo "Decreto-Lei" --limit 5
juridico-open read --path federal/decretos-lei/1943/del-5452-1943-05-01.md --article 3
juridico-open read --path constituicao.md --article 7
```

3. Verificar a integridade das referências (`juridico-open verify`).
4. Estruturar a triagem sem cravar vínculo nem valor fechado:
   - **Quadro fático vs. documental:** o que foi apenas narrado vs. documentos que precisam ser reunidos (contrato PJ, notas fiscais, controles de jornada, mensagens).
   - **Insumos pendentes:** datas de início/fim, remuneração mensal, UF/município e CCT aplicável.
   - **Verbas em tese e fórmula condicional**, com ressalva expressa de conferência de vigência e revisão por advogado trabalhista.
