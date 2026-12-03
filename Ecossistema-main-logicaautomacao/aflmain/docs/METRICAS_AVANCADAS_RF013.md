# Catálogo de métricas avançadas — RF013 / Issue 09

**Commit previsto:** `feat(advanced): padronizar métricas e explicações contextuais`  
**Tela:** `/avancado/`  
**Fonte de valores:** `core.analytics.build_metrics_snapshot`  
**Catálogo de nomes e ajuda:** `core.metrics.ADVANCED_METRIC_CATALOG`

## 1. Regra de arquitetura

A tela Avançado não consulta tabelas nem calcula indicadores por conta própria. A view usa `core.panorama.parse_dashboard_filters` para validar os mesmos filtros de período, plataforma e nicho da Visão Panorâmica e chama uma única vez `core.analytics.build_metrics_snapshot`. `build_advanced_metrics_catalog` apenas combina os resultados com nome completo e explicação; não recalcula, soma fontes ou converte indisponibilidade em zero.

A página exige usuário autenticado e respeita o estado de onboarding. As consultas da fachada continuam aplicando o ownership de cada domínio. Nenhuma tabela ou campo de modelo foi criado para esta issue; portanto, não há migration nova prevista.

## 2. Matriz RF013

| Indicador da planilha | Chave central | Fonte / fórmula efetivamente suportada | Estado/limite |
|---|---|---|---|
| ROI (Retorno sobre investimentos) | `roi` | ROI Manager: resultado operacional local dividido pelo investimento registrado × 100 | Pode ser exibido quando a cobertura exige comissão aprovada e despesa. Não é lucro líquido global; `DEC-02` aberta. |
| Taxa de checkout | `checkout_rate` | Regra original: checkouts ÷ cliques × 100 | `insufficient_data`: não existe evento transversal de checkout. |
| Taxa de conversão | `visitor_conversion_rate` | Regra original: conversões ÷ visitantes × 100 | `insufficient_data`: existem conversões/cliques agregados CPA, mas não visitantes individuais; clique não é substituto. |
| Valor investido | `investment` | Soma de `financeiro.Expense` no recorte ROI | Fonte disponível somente com lançamentos; gasto agregado de anúncios CPA não é somado. |
| Quantidade de produtos vendidos | `products_sold` | Campo de quantidade de itens por pedido/transação | `insufficient_data`: não há quantidade homogênea; pedidos identificados não são unidades. |
| Lucro líquido | `net_profit` | Composição global de receita, custos, despesas, comissão, reembolso e atribuição | `insufficient_data`: definição depende da `DEC-02`. Resultado operacional local é outro indicador. |
| Faturamento bruto | `gross_revenue` | Soma de `sale_value` em comissões aprovadas com ID homogêneo e cobertura completa | Disponível somente no subconjunto identificável do ROI; não é faturamento universal do marketplace. |
| Quantidade de links ativos | `active_affiliate_links` | Contagem de `core.Afiliado` com status `OK` e URL não vazia | Fonte do catálogo local; não prova clique ou venda. |
| CPC (Custo por clique) | `cpc` | Gasto de anúncios CPA ÷ cliques | Depende de registros CPA e escopo compatível. |
| CPA (Custo por aquisição) | `cpa` | Gasto de anúncios CPA ÷ conversões registradas | A conversão depende do objetivo da campanha; não equivale necessariamente a venda aprovada. |
| Cliques totais | `total_clicks` | Soma de cliques de `cpa.PerformanceRecord` | Agregado CPA, não visitantes únicos e não atribuído a comissão. |
| Taxa de reembolso | `refund_rate` | Não há fórmula aprovada na planilha | `insufficient_data`: não escolher taxa por quantidade ou por valor sem decisão. |

## 3. Estados apresentados

- `available`: valor com fonte e cobertura consideradas suficientes no escopo atual.
- `no_data`: nenhuma linha de origem no recorte; valor exibido como `—`, não zero presumido.
- `undefined`: existe origem, mas o denominador é zero; exibir `—` e explicar.
- `insufficient_data`: falta campo, cobertura, dimensão, identidade ou regra aprovada; exibir `—` com a razão.

Valor zero só deve ser apresentado quando a fonte realmente contém registros que somam zero e o indicador possui cobertura completa.

## 4. Ajuda contextual e linguagem

O include `core/templates/core/_metric_help.html` é um componente reutilizável acessível por teclado e toque (`details/summary`). Recebe `help_title`, `help_text` e, opcionalmente, `help_formula`. Os estilos ficam em `core/static/core/metric-help.css`.

Uso incluído nesta issue:

- todas as 12 métricas na tela Avançado;
- indicadores técnicos principais na Home;
- CPC/CPA/conversões por clique no CPA Manager;
- ROI/resultado operacional no ROI Manager;
- LTV e indicadores principais do LTV Manager;
- CPC/CTR no painel de Insights do Tráfego Pago.

A auditoria de todos os termos técnicos em toda a aplicação permanece transversal: formulários, tabelas e telas adicionais devem adotar o mesmo include quando exibirem novos termos técnicos. Isso não é homologação visual em todos os navegadores nem encerramento integral de RNF002.

## 5. Filtros e escopos

A tela reutiliza `start_date`, `end_date`, `platform`, `niche` e `all_time=1`. Sem parâmetros, vale o mês atual até hoje. O botão **Todo o histórico** envia `all_time=1`, como na Home. Cada domínio aplica apenas dimensões que existem no modelo: CPA não tem nicho; a taxonomia de nicho dos modelos core/ROI/LTV não é uma chave canônica comum.

## 6. Testes e validação

Testes adicionados: `core.test_advanced_metrics.AdvancedMetricCatalogPureTests` e `AdvancedMetricsViewTests`. Executar `run_tests.cmd avancado` e `run_tests.cmd all` dentro de `aflmain/`.

Nesta preparação, Django não está instalado (`ModuleNotFoundError: No module named 'django'`). Os testes Django, renderização real, `manage.py check`, `makemigrations --check --dry-run`, `migrate --plan` e `migrate` estão **NÃO EXECUTADOS**. A alteração não inclui modelos ou migrations; a verificação de estado de migrations precisa ser feita no ambiente com requirements instaladas.

**Não testado, exige API:** nenhuma API real é necessária para testar o layout/catálogo; dados reais de conversão, visitante, checkout, quantidade vendida e reembolso continuam dependentes de fontes/definições que não estão presentes. APIs externas existentes continuam sem homologação nesta issue.


## 7. Consumo pelo relatório PDF — Issue 10 / RF018

A seleção do relatório usa as mesmas 12 chaves do `ADVANCED_METRIC_CATALOG`. O renderizador não consulta tabelas e não calcula indicadores: ele recebe a projeção de `build_advanced_metrics_catalog(build_metrics_snapshot(...))`, exatamente como a view `/avancado/`. Status `no_data`, `undefined` e `insufficient_data` são exibidos como traço, com descrição/limitação quando fornecida. O recorte dia/semana/mês/ano é convertido em datas e essas datas são enviadas à mesma fachada; os filtros de plataforma/nicho também passam pelo parser `parse_dashboard_filters`. A especificação de operação e limitações está em `docs/RELATORIOS_PDF_RF018.md`.
