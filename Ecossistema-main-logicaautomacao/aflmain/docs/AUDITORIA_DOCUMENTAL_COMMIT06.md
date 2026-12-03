# Auditoria documental — Commit 06

**Data:** 27/11/2026  
**Pacote de origem:** `Scallora_Issue05_Central_de_Integracoes.zip`  
**Issue alvo:** 06 — Serviço central de métricas, fórmulas e semântica financeira.  
**Commit previsto:** `feat(analytics): centralizar métricas e fórmulas financeiras`.

## 1. Resultado da revisão

Foram inventariados **31 arquivos Markdown** na árvore do projeto. A leitura detalhada concentrou-se nos documentos de arquitetura, requisitos, modelo canônico, testes e nas Bíblias/READMEs dos módulos afetados (CPA, ROI e LTV). Os demais documentos históricos foram conferidos por inventário e busca de referências para identificar instruções desatualizadas que conflitassem com a Issue 06.

A planilha `docs/fontes/Analise_de_Requisitos_AffiliMetrics_original.xlsx` foi mantida sem alteração; a rastreabilidade atualiza os IDs e as regras de negócio sem redefinir seu texto. A auditoria considerou as abas de RF, RNF, Stakeholders e Regras de negócio.

## 2. Documentos Markdown encontrados

- `FRONTEND_INTEGRACAO.md`
- `README.md`
- `ads_manager/README.md`
- `cpa/README.md`
- `cpa/docs/BIBLIA_RECONSTRUCAO.md`
- `cpa/docs/CONTRATO_INTEGRACAO_V1.md`
- `cpa/docs/INTEGRACAO_DJANGO_PRINCIPAL.md`
- `desktop_app/README.md`
- `desktop_app/integrations/mercado_livre/README_ORIGINAL.md`
- `docs/AUDITORIA_DOCUMENTAL_COMMIT05.md`
- `docs/BIBLIA_RECONSTRUCAO.md`
- `docs/CORRECAO_BUILD_E_CADASTRO.md`
- `docs/ELICITACAO_REQUISITOS_FONTE_E_DIVERGENCIAS.md`
- `docs/IMPEDIMENTOS_E_SOLUCOES_DE_INTEGRACAO.md`
- `docs/IMPLEMENTACAO_DESKTOP.md`
- `docs/INTEGRACAO_FERRAMENTAS_AVANCADAS.md`
- `docs/MODELO_CANONICO_DADOS.md`
- `docs/RENOMEACAO_SCALLORA.md`
- `docs/ROADMAP_ISSUES_COMMITS.md`
- `docs/TESTES.md`
- `financeiro/BIBLIA_RECONSTRUCAO.md`
- `financeiro/README.md`
- `financeiro/docs/BIBLIA_ORIGINAL_REFERENCIA.md`
- `financeiro/docs/README_ORIGINAL_REFERENCIA.md`
- `integrations/README.md`
- `ltv/BIBLIA_RECONSTRUCAO.md`
- `ltv/README.md`
- `ltv/docs/BIBLIA_RECONSTRUCAO.md`
- `ltv/docs/INTEGRACOES_EXTERNAS.md`
- `ltv/docs/README.md`
- `ltv/integrations/README.md`

## 3. Documentos atualizados nesta Issue

- `README.md`
- `FRONTEND_INTEGRACAO.md`
- `cpa/README.md`
- `cpa/docs/BIBLIA_RECONSTRUCAO.md`
- `cpa/docs/CONTRATO_INTEGRACAO_V1.md`
- `cpa/docs/INTEGRACAO_DJANGO_PRINCIPAL.md`
- `financeiro/README.md`
- `financeiro/BIBLIA_RECONSTRUCAO.md`
- `ltv/README.md`
- `ltv/BIBLIA_RECONSTRUCAO.md`
- `ltv/docs/BIBLIA_RECONSTRUCAO.md`
- `ltv/docs/README.md`
- `docs/BIBLIA_RECONSTRUCAO.md`
- `docs/ELICITACAO_REQUISITOS_FONTE_E_DIVERGENCIAS.md`
- `docs/IMPEDIMENTOS_E_SOLUCOES_DE_INTEGRACAO.md`
- `docs/INTEGRACAO_FERRAMENTAS_AVANCADAS.md`
- `docs/MODELO_CANONICO_DADOS.md`
- `docs/ROADMAP_ISSUES_COMMITS.md`
- `docs/TESTES.md`

## 4. Artefatos técnicos revisados/alterados

- `core/metrics.py`, `core/analytics.py`, `core/views.py`, `core/test_metrics.py`, `core/test_runner.py`, `core/templates/core/home.html`.
- `cpa/analytics.py`, `cpa/views.py`, `cpa/templates/cpa/dashboard.html`, `cpa/tests/test_analytics.py`.
- `financeiro/services/roi.py`, `financeiro/services/indicadores.py`, `financeiro/templates/roi/dashboard/index.html`, `financeiro/tests/test_frontend.py`.
- `ltv/analytics/metrics.py`, `ltv/automation/tasks.py`, `ltv/templates/ltv/dashboard.html`, `ltv/templates/ltv/reports.html`, `ltv/templates/ltv/analysis.html`, `ltv/tests/test_metrics.py`.
- `run_tests.cmd`.

Não foram adicionados modelos nem migrations; as alterações são serviços de cálculo/consulta e documentação.

## 5. Divergências e decisões preservadas

- `DEC-02` permanece aberta: composição de lucro líquido global, comissão versus receita bruta, custos, reembolsos, moeda e atribuição precisam de aprovação.
- Checkout e conversão por visitante permanecem sem valor por falta de eventos; taxa de reembolso não é calculada sem fórmula definida.
- As dimensões CPA/ROI/LTV e seus períodos padrão não são equivalentes; não houve junção por nome ou texto de nicho.
- O modelo atual não é universalmente multi-moeda; relatórios fora de BRL e timezone individual continuam pendentes.
- A Home consome os estados da fachada também nos cards visíveis: LTV, gasto de anúncios, CPA, conversões/cliques, investimento, resultado operacional e ROI. Os dashboards de domínio CPA/ROI/LTV também foram ajustados: ausência de registros não aparece como R$ 0,00, mas zeros observados em registros reais são preservados; ROI fica insuficiente sem comissão aprovada + despesa; LTV fica indisponível sem comissão aprovada atribuída. Relatórios e análise LTV seguem a mesma regra. Avançado, Produtos e alertas consumirão a fachada nas issues correspondentes.

## 6. Validação

- Compilação sintática dos arquivos Python do projeto: executada sem erro.
- Testes unitários puros da camada `core.metrics`: executados diretamente e aprovados.
- `core.test_metrics`, testes de view/template CPA/ROI/LTV, `manage.py check`, `makemigrations --check --dry-run` e benchmark: **NÃO EXECUTADOS nesta preparação**, porque Django não está instalado no ambiente.
- Nenhuma API externa é necessária para os helpers matemáticos; a confirmação da integração de dados reais e a validação Django dependem do ambiente e credenciais próprios.

A Issue 06 não deve ser marcada como concluída até a suíte ser executada, a semântica de escopo ser homologada e DEC-02 ser resolvida. Os testes visuais de ausência/zero nos dashboards CPA, ROI e LTV também precisam ser executados no ambiente Django.
