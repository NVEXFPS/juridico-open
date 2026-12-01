# Registro de execução

- 01/12/2026: usuário autorizou execução até o fim, incluindo criação de repo open source. Conta GitHub autenticada identificada: criptogus.
- Decisão: checkout sparse inicial para smoke test e clone sem blobs; o gitlink referencia todo o acervo. Não afirmar indexação integral até executá-la e medi-la.
- Decisão: módulo core.py reúne parsing e índice nesta versão pequena; separação futura somente se necessária.
- Decisão: bot é um roteiro de integração com CLI e skill; serviço de mensagens hospedado não integra o marco aprovado.
- Testes core: observado RED por módulo ausente, depois sete testes GREEN. Corrigido fechamento de conexões SQLite após ResourceWarning.
