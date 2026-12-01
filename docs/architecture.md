# Arquitetura

`data/leis` fixa uma revisão de `ctresb/leis` sem modificar os textos upstream. O workflow consulta a branch de origem e propõe atualização do gitlink por PR; a aprovação permanece humana.

A CLI confirma o checkout, obtém o manifest de HEAD e compara bytes ao blob Git antes de indexar. Somente arquivos materializados, versionados e classificados como normativos entram no SQLite. O índice é derivado e substituído somente após construção bem-sucedida. A v0.2.0 usa schema 2; versões antigas precisam de reconstrução.

O índice contém texto normativo e proveniência; uma tabela de artigos guarda segmentos e linhas. Números repetidos não são resolvidos por heurística jurídica. `verify` relê o documento e confere hash, revisão, fonte e, quando presente, segmento do artigo.

Skills descrevem procedimentos especializados e podem consumir a CLI como ferramenta somente leitura. Não há modelo obrigatório, integração automática de mensageria, assinatura, protocolo ou transmissão externa de documentos. Consulte LEGAL.md para os limites de uso.
