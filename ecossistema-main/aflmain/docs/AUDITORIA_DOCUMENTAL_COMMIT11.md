# Auditoria documental — Commit 11 / Issue 11

**Base auditada:** `Scallora_Issue10_Relatorios_PDF.zip` (374 entradas no pacote de entrada).
**Fonte de requisitos:** `docs/fontes/Analise_de_Requisitos_AffiliMetrics_original.xlsx`, cinco abas relidas nesta entrega.
**Data:** 29/11/2026.

## 1. Resultado do inventário

- Foram identificados e revisados 41 documentos Markdown preexistentes no ZIP de entrada (1 README do diretório superior + 40 documentos dentro de `aflmain/`).
- A revisão cruzou escopo, requisitos citados, rotas, nomes de apps, migrations, comandos de teste e estado de homologação com a base de código da Issue 10 e as alterações da Issue 11.
- 11 documentos preexistentes foram atualizados. Os demais foram preservados porque descrevem módulos históricos ou fluxos sem alteração funcional nesta issue; não foram reescritos apenas para alterar datas ou aparentar atualização.
- Foram adicionados 3 documentos Markdown: `core/README.md`, `docs/PRODUTOS_RF017_RF019.md` e este relatório.
- Resultado esperado do pacote: 44 documentos Markdown após a inclusão dos três novos documentos.

## 2. Documentos preexistentes atualizados

| Documento | Atualização |
|---|---|
| `Scallora/README.md` | índice de documentação e referência da Issue 11 |
| `Scallora/aflmain/FRONTEND_INTEGRACAO.md` | tela, catálogo, recomendações, estados e ações de afiliação |
| `Scallora/aflmain/README.md` | resumo de release, migration, limites de dados e comandos da Issue 11 |
| `Scallora/aflmain/desktop_app/README.md` | contrato opcional de descrição e vendas na API Desktop |
| `Scallora/aflmain/docs/BIBLIA_RECONSTRUCAO.md` | seção 29: modelos, algoritmo, cache, fluxos e homologação |
| `Scallora/aflmain/docs/ELICITACAO_REQUISITOS_FONTE_E_DIVERGENCIAS.md` | rastreabilidade RF006/RF017/RF019/RFXXX e limites literais |
| `Scallora/aflmain/docs/IMPEDIMENTOS_E_SOLUCOES_DE_INTEGRACAO.md` | seção 15: dados ausentes, fontes, popularidade, RF006 e decisões |
| `Scallora/aflmain/docs/MODELO_CANONICO_DADOS.md` | semântica de vendas e seção 17 sobre campos, ownership, score e migration |
| `Scallora/aflmain/docs/ROADMAP_ISSUES_COMMITS.md` | status de implementação/aceite e comandos da Issue 11 |
| `Scallora/aflmain/docs/TESTES.md` | escopo atualizado e seção 18 com 15 testes, comandos e limites |
| `Scallora/aflmain/integrations/README.md` | fronteira de geração Amazon, condição de ASIN na UI e afiliação manual dos demais provedores |

## 3. Documentos preexistentes revisados e preservados

Os documentos abaixo foram inventariados e conferidos com o escopo da Issue 11; como não descrevem diretamente as mudanças desta issue, seu conteúdo foi preservado. Auditorias de commits anteriores permanecem históricas, sem alteração retroativa.

| Documento | Motivo da preservação |
|---|---|
| `Scallora/aflmain/ads_manager/README.md` | Módulo ou contrato não alterado funcionalmente pela Issue 11. |
| `Scallora/aflmain/cpa/README.md` | Módulo ou contrato não alterado funcionalmente pela Issue 11. |
| `Scallora/aflmain/cpa/docs/BIBLIA_RECONSTRUCAO.md` | Módulo ou contrato não alterado funcionalmente pela Issue 11. |
| `Scallora/aflmain/cpa/docs/CONTRATO_INTEGRACAO_V1.md` | Módulo ou contrato não alterado funcionalmente pela Issue 11. |
| `Scallora/aflmain/cpa/docs/INTEGRACAO_DJANGO_PRINCIPAL.md` | Módulo ou contrato não alterado funcionalmente pela Issue 11. |
| `Scallora/aflmain/desktop_app/integrations/mercado_livre/README_ORIGINAL.md` | README original do coletor; o contrato novo está documentado no README Desktop geral. |
| `Scallora/aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT05.md` | Registro histórico da entrega anterior; preservar o estado daquele commit. |
| `Scallora/aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT06.md` | Registro histórico da entrega anterior; preservar o estado daquele commit. |
| `Scallora/aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT07.md` | Registro histórico da entrega anterior; preservar o estado daquele commit. |
| `Scallora/aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT08.md` | Registro histórico da entrega anterior; preservar o estado daquele commit. |
| `Scallora/aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT09.md` | Registro histórico da entrega anterior; preservar o estado daquele commit. |
| `Scallora/aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT10.md` | Registro histórico da entrega anterior; preservar o estado daquele commit. |
| `Scallora/aflmain/docs/CORRECAO_BUILD_E_CADASTRO.md` | Módulo ou contrato não alterado funcionalmente pela Issue 11. |
| `Scallora/aflmain/docs/IMPLEMENTACAO_DESKTOP.md` | Módulo ou contrato não alterado funcionalmente pela Issue 11. |
| `Scallora/aflmain/docs/INTEGRACAO_FERRAMENTAS_AVANCADAS.md` | Módulo ou contrato não alterado funcionalmente pela Issue 11. |
| `Scallora/aflmain/docs/METRICAS_AVANCADAS_RF013.md` | Módulo ou contrato não alterado funcionalmente pela Issue 11. |
| `Scallora/aflmain/docs/RELATORIOS_PDF_RF018.md` | Módulo ou contrato não alterado funcionalmente pela Issue 11. |
| `Scallora/aflmain/docs/RENOMEACAO_SCALLORA.md` | Módulo ou contrato não alterado funcionalmente pela Issue 11. |
| `Scallora/aflmain/financeiro/BIBLIA_RECONSTRUCAO.md` | Módulo ou contrato não alterado funcionalmente pela Issue 11. |
| `Scallora/aflmain/financeiro/README.md` | Módulo ou contrato não alterado funcionalmente pela Issue 11. |
| `Scallora/aflmain/financeiro/docs/BIBLIA_ORIGINAL_REFERENCIA.md` | Documento original/de referência; mantido sem reescrita. |
| `Scallora/aflmain/financeiro/docs/README_ORIGINAL_REFERENCIA.md` | Documento original/de referência; mantido sem reescrita. |
| `Scallora/aflmain/ltv/BIBLIA_RECONSTRUCAO.md` | Módulo ou contrato não alterado funcionalmente pela Issue 11. |
| `Scallora/aflmain/ltv/README.md` | Módulo ou contrato não alterado funcionalmente pela Issue 11. |
| `Scallora/aflmain/ltv/docs/BIBLIA_RECONSTRUCAO.md` | Módulo ou contrato não alterado funcionalmente pela Issue 11. |
| `Scallora/aflmain/ltv/docs/INTEGRACOES_EXTERNAS.md` | Módulo ou contrato não alterado funcionalmente pela Issue 11. |
| `Scallora/aflmain/ltv/docs/README.md` | Módulo ou contrato não alterado funcionalmente pela Issue 11. |
| `Scallora/aflmain/ltv/integrations/README.md` | Módulo ou contrato não alterado funcionalmente pela Issue 11. |
| `Scallora/aflmain/notifications/README.md` | Módulo ou contrato não alterado funcionalmente pela Issue 11. |
| `Scallora/aflmain/reports/README.md` | Módulo ou contrato não alterado funcionalmente pela Issue 11. |

## 4. Novos documentos

- `core/README.md` — fronteira do módulo Core, semântica de dados, score, cache, afiliação e migration.
- `docs/PRODUTOS_RF017_RF019.md` — especificação funcional da tela, algoritmo e pesos, ingestão, regras por provedor, limitações e testes.
- `docs/AUDITORIA_DOCUMENTAL_COMMIT11.md` — inventário desta revisão.

## 5. Planilha fonte e rastreabilidade

- A planilha foi lida nas cinco abas: `Visão Geral & Métricas`, `Requisitos Funcionais`, `Requisitos Não Funcionais`, `Stakeholders` e `Regra de negocio`.
- SHA-256 preservado: `bbe6e6ecf0283d81c63d52acf4e889e1bb15c3bd4ad6e04849bd5875254bae54`.
- RF006 continua exigindo produto mais rentável e conversão por visitante; não foi marcado como integralmente atendido.
- RF017 conserva literalmente `RF03, RF08`; geração automática só está implementada no fluxo Amazon existente.
- RF019 foi implementado como score heurístico sobre catálogo do usuário; a planilha não especifica pesos nem fonte de tendências/popularidade.
- RFXXX continua placeholder; não foi renumerado como RF020.
- A comissão está rotulada como potencial por venda, não lucro. `vendas_count=NULL` indica ausência de fonte; zero explícito permanece 0.

## 6. Decisões em aberto

| Decisão | Relação com Issue 11 |
|---|---|
| DEC-01 | Identificador oficial de RFXXX e referências `RF03/RF08` de RF017. |
| DEC-02 | Definição de lucro líquido, despesas, estornos, atribuição e dupla contagem; impede tratar comissão potencial como lucro. |
| DEC-04 | Capacidade oficial de geração de link por provedor, escopos, elegibilidade e contratos de API. |
| DEC-06 | Aprovação dos pesos e definição de “produtos em alta”/fonte de popularidade externa. |

## 7. Estado de testes e migrations

`core.0014_issue11_product_catalog_personalization` é nova e aditiva. A revisão estática confere a dependência `core.0013`, os campos de descrição, vendas nullable, assinatura/versão e a operação `RunPython` reversível. Nenhuma migration anterior foi editada.

Django não está instalado nesta preparação (`ModuleNotFoundError: No module named 'django'`). Portanto `manage.py check`, `makemigrations --check --dry-run`, `showmigrations`, `migrate --plan`, `migrate` e os 15 testes da Issue 11 estão **NÃO EXECUTADOS**. A API Amazon real está **NÃO TESTADA, EXIGE API/credenciais**. A inspeção estática não equivale à homologação do banco, views, templates e permissões.

Antes do deploy: fazer backup; instalar `requirements.txt`; executar os comandos de `docs/TESTES.md` seção 18; conferir a migration em cópia do banco antes de produção.
