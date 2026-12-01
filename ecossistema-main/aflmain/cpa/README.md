# CPA Manager — módulo integrado ao Scallora


### Proveniência — Issue 04
A importação registra `PerformanceRecord` como agregado diário. Quando há ID externo, ele é usado como identidade; a campanha se relaciona ao registro pela FK persistida. Isso não cria eventos individuais de clique/visitante/conversão nem vincula automaticamente comissões LTV/ROI. Consulte `../docs/MODELO_CANONICO_DADOS.md`.

O CPA Manager é um aplicativo Django instalado no projeto principal. Ele registra e analisa investimento em mídia, cliques, conversões e impressões, com foco em CPC e CPA. Seu dashboard e o resumo da Home usam a mesma função de agregação e as mesmas tabelas.

> **Não é uma segunda aplicação Django.** Use o `manage.py`, `settings.py`, autenticação, banco de dados, `.env`, `requirements.txt` e deploy do `aflmain`. Não copie `config/`, `manage.py` ou settings do ZIP independente, e não crie outro banco.

## Acesso

Abra **Avançado → CPA Manager** na sidebar do Workspace. A rota principal é `/cpa/`; o dashboard completo oferece campanhas, desempenho diário, importações CSV/XLSX, exportação e chaves de API de leitura. O módulo usa a sessão central (`/login/` e `/logout/`) e não possui cadastro ou login próprios. A interface mantém atalhos para Tráfego Pago, LTV Manager e ROI Manager.

## Funcionalidades

- Cadastro e arquivamento de campanhas, com plataforma, canal, objetivo e identificadores externos.
- Registro manual de desempenho diário: gasto, cliques, conversões e impressões opcionais.
- CPC, CPA, conversões por clique e CTR, com razões calculadas a partir das somas do período e helpers comuns em `core.metrics`.
- Dashboard com filtro de datas, gráficos por dia, comparação por campanha e registros recentes.
- Importação de CSV/XLSX com análise, prévia, validação por linha e confirmação transacional. O limite de origem é 10 MB e 2.000 linhas.
- Exportação CSV e API somente leitura `GET /cpa/api/v1/metrics/`, com sessão ou Bearer token individual revogável.

## Definições financeiras

- `CPC = gasto total / cliques totais`.
- `CPA = gasto total / conversões totais`.
- `Conversões por clique = conversões totais / cliques totais × 100`. A tela evita chamar isso de conversão por visitante, pois o CPA não armazena visitantes. O contrato API mantém `conversion_rate_percent` como alias legado e inclui `click_to_conversion_rate_percent`.
- `CTR = cliques totais / impressões totais × 100`, se as impressões estiverem disponíveis.

Não se calcula média simples dos rácios diários. Denominador zero resulta em `—` na interface e `null` na API. Uma conversão pode ser lead, cadastro, compra ou outro objetivo. O CPA consolidado não deve ser interpretado como comissão aprovada nem como aquisição individual do LTV.

## Integração com a Home e demais módulos

A Home chama `core.analytics.build_metrics_snapshot`, que chama `cpa.analytics.build_dashboard_data(request.user, include_details=False)` para o recorte padrão de 30 dias. Os cards de gasto de anúncios, CPA, conversões e cliques usam os valores e estados da fachada. A tela `/cpa/` segue usando o agregador do domínio com detalhamento; nenhum valor é persistido em tabela-resumo paralela.

CPA, ROI Manager e LTV Manager compartilham identidade de usuário e banco principal, mas mantêm domínios de dados distintos. Não existe sincronização automática de desempenho do CPA com despesas do ROI ou comissões/aquisições do LTV. Não use nomes de campanha ou datas coincidentes como regra de atribuição.

## Segurança e isolamento

Todas as páginas operacionais exigem usuário autenticado. Modelos, formulários, importações, exportações e API filtram ou resolvem dados pelo proprietário. `Campaign.integration_key` é estável por usuário quando preenchida; `external_id` guarda ID externo. Tokens de API são exibidos uma única vez, armazenados como hash, limitados à conta que os emitiu e revogáveis na área **Integrações**. Em produção, a API deve ser consumida por HTTPS.

## Instalação / atualização no ecossistema

Na raiz `aflmain/`, execute as instruções do README principal. Depois de fazer backup do banco e atualizar o código: 

```bash
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py check
python manage.py test cpa
```

As migrations `cpa/0001_initial.py` e `cpa/0002_seed_existing_users.py` criam o esquema e provisionam dimensões padrão de usuários existentes em lotes idempotentes (até 300 linhas por INSERT). O signal cria plataformas/canais para novos usuários com duas inserções em lote. Nenhum comando de instalação independente deve ser executado.

## Arquivos principais

- `cpa/models.py`: campanhas, desempenho, dimensões, lotes e tokens.
- `cpa/analytics.py`: agregações SQL de dashboard.
- `cpa/views.py` e `cpa/urls.py`: telas e API namespaced.
- `cpa/services/importer.py`: parser e validação CSV/XLSX.
- `cpa/migrations/`: esquema e seed idempotente de usuários existentes.
- `cpa/templates/cpa/` e `cpa/static/cpa/`: interface isolada.
- `cpa/tests/`: métricas, isolamento, importação e API.
- `cpa/docs/CONTRATO_INTEGRACAO_V1.md`: contrato de API e limites de atribuição.

## Limites conhecidos

O CPA Manager não possui conector OAuth próprio para Meta Ads, Google Ads, TikTok Ads ou marketplaces e não sincroniza automaticamente com TPB, ROI ou LTV. A Central transversal `/integracoes/` não altera essa limitação: os pedidos seller Magalu não são dados CPA/comissões, e as APIs não foram testadas com credenciais reais. Não há atribuição individual de conversões, ROAS, lucro líquido, múltiplas moedas ou rate limiting avançado. A interface assume BRL. Chart.js e Inter são obtidos por CDN.

Documentação técnica: `cpa/docs/BIBLIA_RECONSTRUCAO.md`.


## Compatibilidade com o módulo financeiro

`Channel.user` utiliza `related_name="cpa_channels"`. Não remova esse nome: `financeiro.Channel` também pertence ao usuário e usa seu próprio relacionamento reverso. A migration `0003_channel_user_related_name` registra a alteração de metadados do relacionamento sem perda de dados.


## Métricas centrais — Issue 06

O CPA continua dono dos agregados de mídia; Home usa a fachada `core.analytics.build_metrics_snapshot` e `cpa.analytics.build_dashboard_data` continua responsável pelo dashboard/API do módulo. CTR só é calculado quando as impressões estão presentes em todos os registros do recorte. Denominador zero retorna `None` (status `undefined` na fachada). No dashboard, gasto, cliques e conversões só são mostrados como números quando há registros no período; zero em um registro real continua sendo zero. Não converter cliques em visitantes ou comissão.


## Visão Panorâmica e filtros da Home — Issue 07

A Home principal passa `start_date/end_date` e `platform_label` ao agregador CPA. Seu período padrão é mês atual até hoje; o botão Histórico chama o agregador sem limites de data. Isso não altera o default de 30 dias do dashboard CPA quando aberto separadamente. CPA não possui dimensão de nicho: se o usuário seleciona nicho na Home, gasto, cliques, conversões e série de cliques ficam indisponíveis (`insufficient_data`) em vez de mostrar totais sem filtro. A tela independente Métricas do TPB/Meta permanece com seu próprio período de consulta; não recebe ainda o estado global da Home. Veja `docs/BIBLIA_RECONSTRUCAO.md` e `../docs/ROADMAP_ISSUES_COMMITS.md` Issue 07.

### Integração da ajuda contextual — Issue 09

Os indicadores técnicos principais do dashboard usam o include compartilhado `core/templates/core/_metric_help.html`, com estilos em `core/static/core/metric-help.css`. A explicação não altera fórmulas ou fontes do módulo; as métricas permanecem limitadas aos registros e definições documentados. Consulte `docs/METRICAS_AVANCADAS_RF013.md` no projeto principal.
