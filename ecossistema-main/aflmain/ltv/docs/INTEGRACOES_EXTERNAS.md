# Conectores externos do LTV Manager

O LTV Manager continua sem um conector próprio que busque comissões diretamente nas APIs de Magalu, Mercado Livre, Amazon ou Shopee. Seu `MarketplaceConnector` é um contrato abstrato para futuras implementações de `authenticate`, `fetch_commissions` e `normalize_commission`.

A Issue 05 adiciona a aplicação transversal `integrations/` e a Central em `/integracoes/`, mas as capacidades atuais não devem ser confundidas com sincronização de comissões LTV:

- Magalu: OAuth e leitura de **pedidos seller**, armazenados em `integrations.MarketplaceRecord`; não são comissões de afiliado e não são lançados no LTV.
- Mercado Livre: OAuth e leitura de identidade `/users/me`; não sincroniza comissões.
- Amazon: Creators API `GetItems` para link de afiliado por ASIN, não relatórios históricos de comissão.
- Shopee: sem conector API implementado; a Central inclui tutorial para gerar links manualmente no Portal/App de Afiliados.
- Todas as APIs externas desta entrega: **NÃO TESTADAS, EXIGEM API/credenciais autorizadas**.

O caminho de histórico de comissões atualmente disponível é o CSV/XLSX padronizado da Central de Integrações, com prévia, ID externo obrigatório, moeda BRL e confirmação. Não aceita automaticamente todo formato nativo. A implementação reaproveita o importador LTV, mas mantém a origem por `source=import:<plataforma>` e a deduplicação pelo ID externo; não muda a arquitetura da comissão. `ltv.Commission` ainda não possui campo de moeda, então outras moedas são recusadas.

Para implementar sincronização de comissões por API, verificar contrato oficial específico de afiliados, escopos e permissões, exemplos sanitizados e credenciais autorizadas; adicionar adaptador separado, paginação, limites, atualização de status, retries, idempotência e testes reais. Nunca converter pedidos seller em comissões por inferência. Consulte `../../docs/MODELO_CANONICO_DADOS.md` seção 11, `../../docs/ELICITACAO_REQUISITOS_FONTE_E_DIVERGENCIAS.md` e `../../docs/TESTES.md`.
