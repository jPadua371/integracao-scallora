# Auditoria documental e de implementação — Commit 07

**Pacote de origem:** `Scallora_Issue06_Metricas_Centralizadas.zip`  
**Issue:** 07 — Dashboard panorâmica, filtros globais e termômetro financeiro  
**Commit proposto:** `feat(dashboard): consolidar visão panorâmica e filtros globais`  
**Data da revisão:** 27/11/2026

## 1. Método e fontes

O pacote do Commit 6 foi extraído e sua estrutura reexaminada. Foram inventariados os 33 documentos Markdown presentes na entrada, incluindo README raiz, Bíblia geral e das ferramentas, roadmap, matriz de testes, contrato dos módulos, documentação de desktop e integrações. Foram confrontados os documentos de arquitetura/roadmap/elicitação com os caminhos de código da Home, serviços de agregação CPA/ROI/LTV, templates e testes. A planilha original de elicitação está preservada em `aflmain/docs/fontes/Analise_de_Requisitos_AffiliMetrics_original.xlsx`; não foi alterada nesta entrega.

A revisão respeita o conteúdo literal da fonte. RF004 está mapeado também para a Issue 08; RF007 especifica as telas Visão Panorâmica, Métricas e Produtos; as regras de negócio da planilha não têm IDs; `DEC-02` e `DEC-05` permanecem decisões pendentes. Nenhum identificador ou texto oficial foi inventado.

## 2. Documentos atualizados nesta Issue

- `README.md`
- `aflmain/README.md`
- `aflmain/FRONTEND_INTEGRACAO.md`
- `aflmain/docs/ROADMAP_ISSUES_COMMITS.md`
- `aflmain/docs/BIBLIA_RECONSTRUCAO.md`
- `aflmain/docs/MODELO_CANONICO_DADOS.md`
- `aflmain/docs/TESTES.md`
- `aflmain/docs/ELICITACAO_REQUISITOS_FONTE_E_DIVERGENCIAS.md`
- `aflmain/docs/IMPEDIMENTOS_E_SOLUCOES_DE_INTEGRACAO.md`
- `aflmain/docs/INTEGRACAO_FERRAMENTAS_AVANCADAS.md`
- `aflmain/cpa/README.md`
- `aflmain/cpa/docs/BIBLIA_RECONSTRUCAO.md`
- `aflmain/financeiro/README.md`
- `aflmain/financeiro/BIBLIA_RECONSTRUCAO.md`
- `aflmain/ltv/README.md`
- `aflmain/ltv/BIBLIA_RECONSTRUCAO.md`
- `aflmain/ltv/docs/BIBLIA_RECONSTRUCAO.md`


## 3. Documentos inventariados e preservados sem alteração nesta Issue

Os demais documentos abaixo foram mantidos como documentação de referência dos módulos ou histórico. Não foram reescritos sem necessidade funcional; as limitações da Issue 07 estão acrescentadas nos documentos gerais e de domínio listados na seção 2.

- `aflmain/ads_manager/README.md`
- `aflmain/cpa/docs/CONTRATO_INTEGRACAO_V1.md`
- `aflmain/cpa/docs/INTEGRACAO_DJANGO_PRINCIPAL.md`
- `aflmain/desktop_app/README.md`
- `aflmain/desktop_app/integrations/mercado_livre/README_ORIGINAL.md`
- `aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT05.md`
- `aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT06.md`
- `aflmain/docs/CORRECAO_BUILD_E_CADASTRO.md`
- `aflmain/docs/IMPLEMENTACAO_DESKTOP.md`
- `aflmain/docs/RENOMEACAO_SCALLORA.md`
- `aflmain/financeiro/docs/BIBLIA_ORIGINAL_REFERENCIA.md`
- `aflmain/financeiro/docs/README_ORIGINAL_REFERENCIA.md`
- `aflmain/integrations/README.md`
- `aflmain/ltv/docs/INTEGRACOES_EXTERNAS.md`
- `aflmain/ltv/docs/README.md`
- `aflmain/ltv/integrations/README.md`


## 4. Implementação revisada

- `core/panorama.py`: validação/filtros por usuário, opções de rótulo, contagens de catálogo, série de vendas/cliques, ranking operacional por produto e termômetro mensal.
- `core/views.py` e `core/templates/core/home.html`: Home passa a consumir um contexto panorâmico único, renderiza o formulário global, estados de cobertura e componentes financeiros; mantém cartões operacionais separados.
- `core/analytics.py`: fachada central chamada pela Home, preservando as fontes de CPA, ROI e LTV.
- `cpa/analytics.py`: filtros de data opcionais para permitir histórico ilimitado sem gerar `date__gte=None`/`date__lte=None`; chamadas com default mantêm últimos 30 dias e a série detalhada ilimitada não cria dias artificiais.
- `financeiro/services/indicadores.py` e `ltv/analytics/metrics.py`: verificam linhas sem produto antes de limitar nicho, impedindo que subtotais parciais sejam apresentados como totais completos.
- `core/test_dashboard.py`, `core/test_runner.py`, `run_tests.cmd`: novos cenários e grupo de execução `dashboard`.

Nenhuma migration foi adicionada. Não houve unificação de modelos, vínculo por nome, soma CPA+ROI+LTV ou criação de eventos individuais inexistentes.

## 5. Cobertura funcional e pendências

- Filtros na Home: implementados para período, plataforma e nicho; cada domínio usa suas próprias dimensões e falha fechado para rótulos inválidos. Produtos são contados pela data de cadastro; links pela data própria de criação e status atual OK.
- CPA por nicho: indisponível porque `PerformanceRecord` não possui nicho.
- Gráfico: compara vendas identificadas pelo ROI com cliques agregados pelo CPA; fontes não são atribuídas entre si.
- Ranking: resultado operacional por produto (`comissões aprovadas − despesas` com FK explícita), não lucro líquido global. Exige cobertura de comissão e despesa por produto.
- Conversão por visitante e unidades vendidas: indisponíveis sem eventos/quantidade transversais.
- Termômetro: ROI local, período contido num único mês e dados mínimos; DEC-02 não foi resolvida.
- RF004: central de notificações fica na Issue 08.
- RF007: a Home tem filtro global; propagação compartilhada às telas independentes de Métricas e Produtos ainda é parcial.
- RNF008 (2 segundos): **não testado, exige benchmark/cenário de carga** e DEC-05.
- RNF010 (WebSocket tempo real): não implementado nesta Issue.

## 6. Verificações desta preparação

- **Executado:** análise sintática (`compile`/AST) em 192 arquivos Python; verificação estrutural de blocos Django em 53 templates; `python -m unittest discover -s desktop_app/tests -v` (3 testes aprovados); quatro asserções isoladas das fórmulas puras `core.metrics` aprovadas.
- **Não executado:** `python manage.py test core.test_dashboard`, `run_tests.cmd dashboard`, regressões Django de CPA/ROI/LTV, renderização real dos templates, `manage.py check`, `makemigrations --check --dry-run`, verificação do banco e benchmark RNF008. O ambiente não tem Django instalado (`ModuleNotFoundError: No module named 'django'`).
- **APIs externas:** não são requisito para o dashboard, mas os dados importados permanecem sujeitos à homologação de origem conforme Issue 05; esta Issue não homologa API real.
- **Git:** o pacote de origem não contém `.git`; a mensagem proposta não foi gravada como commit real.

## 7. Inventário Markdown do pacote recebido

- `README.md`
- `aflmain/FRONTEND_INTEGRACAO.md`
- `aflmain/README.md`
- `aflmain/ads_manager/README.md`
- `aflmain/cpa/README.md`
- `aflmain/cpa/docs/BIBLIA_RECONSTRUCAO.md`
- `aflmain/cpa/docs/CONTRATO_INTEGRACAO_V1.md`
- `aflmain/cpa/docs/INTEGRACAO_DJANGO_PRINCIPAL.md`
- `aflmain/desktop_app/README.md`
- `aflmain/desktop_app/integrations/mercado_livre/README_ORIGINAL.md`
- `aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT05.md`
- `aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT06.md`
- `aflmain/docs/BIBLIA_RECONSTRUCAO.md`
- `aflmain/docs/CORRECAO_BUILD_E_CADASTRO.md`
- `aflmain/docs/ELICITACAO_REQUISITOS_FONTE_E_DIVERGENCIAS.md`
- `aflmain/docs/IMPEDIMENTOS_E_SOLUCOES_DE_INTEGRACAO.md`
- `aflmain/docs/IMPLEMENTACAO_DESKTOP.md`
- `aflmain/docs/INTEGRACAO_FERRAMENTAS_AVANCADAS.md`
- `aflmain/docs/MODELO_CANONICO_DADOS.md`
- `aflmain/docs/RENOMEACAO_SCALLORA.md`
- `aflmain/docs/ROADMAP_ISSUES_COMMITS.md`
- `aflmain/docs/TESTES.md`
- `aflmain/financeiro/BIBLIA_RECONSTRUCAO.md`
- `aflmain/financeiro/README.md`
- `aflmain/financeiro/docs/BIBLIA_ORIGINAL_REFERENCIA.md`
- `aflmain/financeiro/docs/README_ORIGINAL_REFERENCIA.md`
- `aflmain/integrations/README.md`
- `aflmain/ltv/BIBLIA_RECONSTRUCAO.md`
- `aflmain/ltv/README.md`
- `aflmain/ltv/docs/BIBLIA_RECONSTRUCAO.md`
- `aflmain/ltv/docs/INTEGRACOES_EXTERNAS.md`
- `aflmain/ltv/docs/README.md`
- `aflmain/ltv/integrations/README.md`
