# Auditoria documental e técnica — Commit 09 / Issue 09

**Entrega:** Tela Avançado, catálogo de métricas e ajuda contextual
**Commit recomendado:** `feat(advanced): padronizar métricas e explicações contextuais`
**Base revisada:** `Scallora_Issue08_Central_de_Notificacoes.zip` (346 entradas)
**Data da preparação:** 28/11/2026

## 1. Resultado executivo

A Issue 09 adiciona a rota autenticada `/avancado/` e exibe os 12 indicadores enumerados em RF013, cada um com nome completo, explicação contextual, regra/fórmula de referência, estado de disponibilidade, fonte e limitação. A página consome `core.analytics.build_metrics_snapshot` e reutiliza `core.panorama.parse_dashboard_filters`; o catálogo de apresentação não cria uma segunda implementação de fórmulas.

A ajuda contextual reutilizável (`core/_metric_help.html`) foi inserida nos 12 cards da tela Avançado e nos indicadores principais da Home, CPA, ROI, LTV e Insights do Meta Ads. A cobertura integral de termos técnicos em todos os formulários, tabelas e telas da aplicação permanece parcial e está identificada como pendência de RNF002 no roadmap.

Nenhum model, campo, constraint ou arquivo de migration foi criado ou modificado nesta Issue. Não há migration nova prevista para a Issue 09.

## 2. Inventário e revisão documental

O ZIP de entrada continha **36 documentos Markdown**. Todos foram inventariados e conferidos quanto à pertinência para a Issue 09. 14 documentos operacionais foram atualizados; os demais foram preservados por serem registros históricos, contratos específicos ou documentação fora do escopo funcional desta issue. Foi criado este relatório e o documento funcional `docs/METRICAS_AVANCADAS_RF013.md`.

### 2.1 Documentos atualizados

- `README.md` — acrescenta rastreabilidade, arquitetura, limites, instruções ou referência da Issue 09.
- `aflmain/FRONTEND_INTEGRACAO.md` — acrescenta rastreabilidade, arquitetura, limites, instruções ou referência da Issue 09.
- `aflmain/README.md` — acrescenta rastreabilidade, arquitetura, limites, instruções ou referência da Issue 09.
- `aflmain/ads_manager/README.md` — acrescenta rastreabilidade, arquitetura, limites, instruções ou referência da Issue 09.
- `aflmain/cpa/README.md` — acrescenta rastreabilidade, arquitetura, limites, instruções ou referência da Issue 09.
- `aflmain/docs/BIBLIA_RECONSTRUCAO.md` — acrescenta rastreabilidade, arquitetura, limites, instruções ou referência da Issue 09.
- `aflmain/docs/ELICITACAO_REQUISITOS_FONTE_E_DIVERGENCIAS.md` — acrescenta rastreabilidade, arquitetura, limites, instruções ou referência da Issue 09.
- `aflmain/docs/IMPEDIMENTOS_E_SOLUCOES_DE_INTEGRACAO.md` — acrescenta rastreabilidade, arquitetura, limites, instruções ou referência da Issue 09.
- `aflmain/docs/INTEGRACAO_FERRAMENTAS_AVANCADAS.md` — acrescenta rastreabilidade, arquitetura, limites, instruções ou referência da Issue 09.
- `aflmain/docs/MODELO_CANONICO_DADOS.md` — acrescenta rastreabilidade, arquitetura, limites, instruções ou referência da Issue 09.
- `aflmain/docs/ROADMAP_ISSUES_COMMITS.md` — acrescenta rastreabilidade, arquitetura, limites, instruções ou referência da Issue 09.
- `aflmain/docs/TESTES.md` — acrescenta rastreabilidade, arquitetura, limites, instruções ou referência da Issue 09.
- `aflmain/financeiro/README.md` — acrescenta rastreabilidade, arquitetura, limites, instruções ou referência da Issue 09.
- `aflmain/ltv/README.md` — acrescenta rastreabilidade, arquitetura, limites, instruções ou referência da Issue 09.

### 2.2 Documentos revisados e preservados

Foram lidos/inventariados e mantidos sem alteração para não reescrever documentação histórica, contrato original ou guias que não mudam com a Issue 09:
- `aflmain/cpa/docs/BIBLIA_RECONSTRUCAO.md`
- `aflmain/cpa/docs/CONTRATO_INTEGRACAO_V1.md`
- `aflmain/cpa/docs/INTEGRACAO_DJANGO_PRINCIPAL.md`
- `aflmain/desktop_app/README.md`
- `aflmain/desktop_app/integrations/mercado_livre/README_ORIGINAL.md`
- `aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT05.md`
- `aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT06.md`
- `aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT07.md`
- `aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT08.md`
- `aflmain/docs/CORRECAO_BUILD_E_CADASTRO.md`
- `aflmain/docs/IMPLEMENTACAO_DESKTOP.md`
- `aflmain/docs/RENOMEACAO_SCALLORA.md`
- `aflmain/financeiro/BIBLIA_RECONSTRUCAO.md`
- `aflmain/financeiro/docs/BIBLIA_ORIGINAL_REFERENCIA.md`
- `aflmain/financeiro/docs/README_ORIGINAL_REFERENCIA.md`
- `aflmain/integrations/README.md`
- `aflmain/ltv/BIBLIA_RECONSTRUCAO.md`
- `aflmain/ltv/docs/BIBLIA_RECONSTRUCAO.md`
- `aflmain/ltv/docs/INTEGRACOES_EXTERNAS.md`
- `aflmain/ltv/docs/README.md`
- `aflmain/ltv/integrations/README.md`
- `aflmain/notifications/README.md`

### 2.3 Novos documentos

- `aflmain/docs/METRICAS_AVANCADAS_RF013.md` — especificação de exibição, matriz dos 12 indicadores, fontes, fórmulas, status, filtros e testes.
- `aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT09.md` — este inventário e auditoria.

Total esperado no pacote de saída: **38 documentos Markdown** (36 herdados + 2 novos).

## 3. Fonte original de requisitos

A planilha original `aflmain/docs/fontes/Analise_de_Requisitos_AffiliMetrics_original.xlsx` foi aberta e conferida nas cinco abas: `Visão Geral & Métricas`, `Requisitos Funcionais`, `Requisitos Não Funcionais`, `Stakeholders` e `Regra de negocio`. O arquivo de origem foi preservado sem edição.

**SHA-256 preservado:** `bbe6e6ecf0283d81c63d52acf4e889e1bb15c3bd4ad6e04849bd5875254bae54`.

RF013 foi transcrito na ordem de origem: ROI, taxa de checkout, taxa de conversão, valor investido, quantidade de produtos vendidos, lucro líquido, faturamento bruto, quantidade de links ativos, CPC, CPA, cliques totais e taxa de reembolso. A regra sem identificador que exige ajuda contextual também foi mantida como regra sem ID; não foi criado RF/RNF fictício.

As lacunas da fonte foram mantidas: checkout e visitantes individuais sem evento transversal; falta de quantidade de itens por pedido; fórmula de reembolso sem definição por quantidade/valor; composição de lucro líquido global pendente de `DEC-02`. Não foram convertidos cliques em visitantes, pedidos em unidades ou resultado operacional do ROI Manager em lucro líquido consolidado.

## 4. Alterações de software

| Área | Alteração |
|---|---|
| Catálogo | `core.metrics.ADVANCED_METRIC_CATALOG`, com exatamente 12 chaves RF013, nomes por extenso, explicações e fórmulas/regras. |
| Fachada de métricas | `core.analytics.build_advanced_metrics_catalog` projeta os valores/estados existentes sem recalcular. `products_sold` e `net_profit` são explicitamente indisponíveis. |
| View/URL | `core.views.advanced_metrics`, protegida por autenticação e onboarding; rota `/avancado/` com nome `advanced_metrics`. |
| Filtros | Reusa datas, plataforma, nicho e `all_time=1` por `parse_dashboard_filters`, respeitando dimensões existentes em cada domínio. |
| Template | `core/templates/core/advanced_metrics.html`, responsivo, com status, fonte e limitação por indicador. |
| Ajuda | `core/templates/core/_metric_help.html` + `core/static/core/metric-help.css`; componente nativo `details/summary` sem JavaScript obrigatório. |
| Painéis | Ajuda incorporada aos indicadores principais da Home, CPA, ROI, LTV e Insights Meta Ads. |
| Testes | Cinco testes Django adicionados em `core/test_advanced_metrics.py`; alias `run_tests.cmd avancado` e suite completa atualizados. |

## 5. Migrations e banco de dados

O arquivo de entrada tinha **31 arquivos Python de migration**. Todos foram comparados por SHA-256 com a árvore de trabalho: **0 diferenças**. Nenhuma migration foi criada, alterada ou removida; nenhum `models.py` é alterado pela Issue 09.

A ausência de mudança de schema significa que esta issue não exige `makemigrations` nem uma migration nova. Não significa que o banco de cada instalação já esteja migrado quanto às issues anteriores (em especial `notifications.0001_initial`), nem que o comando `migrate` tenha sido executado nesta preparação.

**Validação Django / migrate: NÃO EXECUTADA.** O ambiente de preparação não tem Django instalado (`ModuleNotFoundError: No module named 'django'`). Assim, não é honesto afirmar que `manage.py check`, `makemigrations --check --dry-run`, `migrate --plan` ou `migrate` foram executados ou homologados. O grafo de migrations desta Issue não mudou em relação ao pacote de origem.

### 5.1 Comandos obrigatórios no ambiente do projeto

Execute dentro de `aflmain/`, depois de instalar as dependências e fazer backup do banco:

```powershell
python -m pip install -r requirements.txt
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py showmigrations
python manage.py migrate --plan
python manage.py migrate
python manage.py showmigrations notifications core cpa financeiro ltv integrations ads_manager
run_tests.cmd avancado
run_tests.cmd all
```

Como a Issue 09 não altera modelos, `makemigrations --check --dry-run` deve confirmar que não há mudanças de modelo não geradas. Se o comando apontar alterações pendentes de issues anteriores, não gerar migration automaticamente sem comparar modelos e histórico da base; registrar e corrigir a origem primeiro.

## 6. Verificações executadas nesta preparação

| Verificação | Resultado |
|---|---|
| Integridade do ZIP de entrada | 346 entradas lidas do pacote Commit 8. |
| Documentação | 36 arquivos Markdown de entrada inventariados; 14 atualizados; 22 preservados; 2 novos documentos. |
| Planilha original | 5 abas identificadas; SHA-256 de origem preservado. |
| Python AST/compile | 208 arquivos `.py` analisados; 0 erros de sintaxe. |
| Catálogo RF013 | 12 chaves únicas; nome completo, ajuda e explicação de fórmula/regra preenchidos. |
| Templates | 57 templates HTML; balanceamento estrutural de tags Django explícitas sem erro. |
| Rota / view / template / CSS / teste | Todos os caminhos e referências principais presentes na árvore de trabalho. |
| Migrations | 31 arquivos `.py`; nenhum hash alterado em relação ao Commit 8. |
| Django check, testes Django e migrate | **NÃO EXECUTADOS** — Django não instalado no ambiente. |
| APIs reais | Nenhuma API é chamada pela tela Avançado; dados não disponíveis seguem marcados como tais. |

As verificações estáticas não substituem execução de views, ORM, template engine, migrações ou testes de integração em ambiente Django.

## 7. Pendências / impedimentos mantidos

- **RNF002:** ajuda já existe nos painéis principais, mas a varredura de todos os termos técnicos em formulários, tabelas e telas secundárias permanece pendente.
- **Checkout / visitantes:** não testado, exige fonte/API com eventos individuais, timestamps e definição de identidade/consentimento.
- **Quantidade de unidades vendidas:** exige campo de quantidade confiável por pedido/transação.
- **Lucro líquido consolidado:** bloqueado pela `DEC-02` (componentes, atribuição, reembolsos, taxas e dupla contagem).
- **Taxa de reembolso:** exige decisão de regra sobre quantidade versus valor, reembolso parcial, status e janela.
- **RNF008 / desempenho:** não homologado; exige benchmark com massa representativa e ambiente definido.
- **Migrations / testes Django:** não executados nesta preparação; executar os comandos da seção 5.1.

## 8. Próxima etapa do roadmap

A próxima issue é **Issue 10 — Relatórios PDF configuráveis** (`feat(reports): gerar relatórios PDF por métricas e período`). Depende das métricas centrais e do catálogo RF013 desta Issue 09. O cenário de desempenho de RNF017 continua pendente de `DEC-05`.

## 9. Observação sobre Git

O ZIP de origem não contém diretório `.git`. O pacote fornece a implementação e a mensagem recomendada, mas não contém um commit Git real.
