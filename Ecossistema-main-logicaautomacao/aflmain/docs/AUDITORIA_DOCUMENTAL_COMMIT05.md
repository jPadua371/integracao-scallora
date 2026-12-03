# Auditoria documental — preparação da Issue 05

**Data:** 27/11/2026  
**Base:** os 28 arquivos Markdown do ZIP `Scallora_Issue04_Modelo_Canonico_Proveniencia.zip`, mais dois documentos suplementares já preparados durante esta conversa (elicitação e impedimentos), a planilha fonte localizada na biblioteca e os documentos novos desta revisão.

## Critério

Cada arquivo Markdown foi incluído no inventário e revisado quanto a: fonte da verdade, dependências, rotas, migrations, responsabilidades por módulo, status de integração, requisitos e testes. Arquivos nomeados `ORIGINAL_REFERENCIA` ou `README_ORIGINAL` foram preservados como memória de origem, mas receberam indicação explícita quando continham afirmações superadas ou orientações que não devem ser seguidas. Não foram renumerados RF/RNF nem regras de negócio sem ID.

## Inventário documental revisado

A tabela lista os 28 arquivos do ZIP de entrada e os dois documentos suplementares carregados para a revisão. Os documentos suplementares não são contados como parte do ZIP original.

| Arquivo | Tratamento nesta revisão |
|---|---|
| `README.md` | Atualizado com Central, limites reais e atalhos para elicitação/impedimentos |
| `aflmain/README.md` | Atualizado com Issue 05, origem da planilha, migrations, commit previsto e limites |
| `aflmain/FRONTEND_INTEGRACAO.md` | Revisado; descrição visual preservada e Central transversal documentada em arquivo técnico específico |
| `aflmain/ads_manager/README.md` | Revisado; TPB permanece Meta Ads somente leitura; escolhas de provider não significam conector |
| `aflmain/cpa/README.md` | Atualizado para distinguir Central de conexões de integração CPA/financeira |
| `aflmain/cpa/docs/BIBLIA_RECONSTRUCAO.md` | Atualizado; CPA continua sem sync automático e separado de ROI/LTV |
| `aflmain/cpa/docs/CONTRATO_INTEGRACAO_V1.md` | Revisado; contrato CPA segue read-only e sem atribuição automática |
| `aflmain/cpa/docs/INTEGRACAO_DJANGO_PRINCIPAL.md` | Revisado; mantém uma única aplicação, autenticação e banco |
| `aflmain/desktop_app/README.md` | Atualizado; parser de centavos consta como implementado, DOM real pendente |
| `aflmain/desktop_app/integrations/mercado_livre/README_ORIGINAL.md` | Preservado como histórico; removida alegação de evasão anti-bot e adicionada regra para não contornar CAPTCHA/controles |
| `aflmain/docs/BIBLIA_RECONSTRUCAO.md` | Atualizada com seção 23 da Central, configuração, models, fluxos e estado de testes |
| `aflmain/docs/CORRECAO_BUILD_E_CADASTRO.md` | Revisado; histórico de correção preservado, sem contradizer as migrations da nova app |
| `aflmain/docs/ELICITACAO_REQUISITOS_FONTE_E_DIVERGENCIAS.md` | Documento suplementar criado após leitura integral das cinco abas da planilha fonte; não fazia parte do ZIP Commit 4 |
| `aflmain/docs/IMPEDIMENTOS_E_SOLUCOES_DE_INTEGRACAO.md` | Documento suplementar anterior à Issue 05, atualizado nesta revisão com estado 9.x para cada impedimento |
| `aflmain/docs/IMPLEMENTACAO_DESKTOP.md` | Atualizado com parser de fração/centavos, Decimal e limite de homologação visual |
| `aflmain/docs/INTEGRACAO_FERRAMENTAS_AVANCADAS.md` | Atualizado com a Central separada dos quatro módulos |
| `aflmain/docs/MODELO_CANONICO_DADOS.md` | Atualizado com os modelos e as capacidades reais dos adaptadores |
| `aflmain/docs/RENOMEACAO_SCALLORA.md` | Revisado; compatibilidade técnica e invalidação de tokens/preferências antigas mantidas |
| `aflmain/docs/ROADMAP_ISSUES_COMMITS.md` | Atualizado com a Issue 05, critérios, limites, testes e status |
| `aflmain/docs/TESTES.md` | Atualizado com matriz Issue 05 e comandos/testes não executados |
| `aflmain/financeiro/BIBLIA_RECONSTRUCAO.md` | Atualizada para distinguir registros ROI e snapshots seller do Hub |
| `aflmain/financeiro/README.md` | Atualizado para distinguir ROI do Hub e explicitar limites financeiros |
| `aflmain/financeiro/docs/BIBLIA_ORIGINAL_REFERENCIA.md` | Revisado como referência original; não usado como contrato ativo de integração |
| `aflmain/financeiro/docs/README_ORIGINAL_REFERENCIA.md` | Revisado como referência original; não usado como README operacional principal |
| `aflmain/ltv/BIBLIA_RECONSTRUCAO.md` | Revisada; seção de limitações segue válida para conectores LTV próprios |
| `aflmain/ltv/README.md` | Atualizado com o Hub e restrição BRL/ID externo |
| `aflmain/ltv/docs/BIBLIA_RECONSTRUCAO.md` | Revisada; descrição do domínio LTV continua distinta de integrações seller |
| `aflmain/ltv/docs/INTEGRACOES_EXTERNAS.md` | Reescrita para separar conector LTV próprio do Hub da Issue 05 |
| `aflmain/ltv/docs/README.md` | Atualizado com os limites da Central e do modelo LTV |
| `aflmain/ltv/integrations/README.md` | Atualizado; contrato abstrato LTV não é confundido com adaptadores conectados |

## Fonte original de requisitos

A planilha `Analise_de_Requisitos_AffiliMetrics (2).xlsx` foi encontrada na biblioteca, copiada sem alteração para `docs/fontes/Analise_de_Requisitos_AffiliMetrics_original.xlsx` e revisada nas abas `Visão Geral & Métricas`, `Requisitos Funcionais`, `Requisitos Não Funcionais`, `Stakeholders` e `Regra de negocio`. SHA-256 da cópia: `bbe6e6ecf0283d81c63d52acf4e889e1bb15c3bd4ad6e04849bd5875254bae54`.

A leitura da planilha identificou `RFXXX`, uma linha RNF sem ID, seis regras de negócio sem ID, referências `RF03/RF08` em RF017 e divergências entre resumo e linhas detalhadas. A fonte foi preservada; o documento de elicitação descreve as linhas e não corrige essas lacunas por conta própria.

## Arquivos novos da Issue 05

- `aflmain/integrations/` — app Django, com `integrations/README.md` descrevendo contratos, variáveis, limites, migrações e validação, além de modelos, serviços, views, templates, migrations e testes.
- `aflmain/integrations/README.md` — guia operacional específico do Hub, adicionado nesta revisão.
- `aflmain/docs/fontes/Analise_de_Requisitos_AffiliMetrics_original.xlsx` — planilha fonte preservada.
- `aflmain/docs/ELICITACAO_REQUISITOS_FONTE_E_DIVERGENCIAS.md` — leitura e análise das lacunas.
- `aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT05.md` — este inventário.

## Resultado da revisão

A documentação foi harmonizada para deixar claro que: (1) o Hub não unifica CPA/ROI/LTV; (2) pedido seller não vira comissão afiliada; (3) Amazon Creators API pode retornar link por ASIN, mas a operação real permanece **NÃO TESTADA, EXIGE API**; (4) Mercado Livre e Shopee mantêm passos manuais oficiais para gerar links, sem automação nesta versão; (5) Magalu tem apenas consulta seller; (6) formatos históricos nativos exigem amostras reais; (7) evento agregado não vira evento individual; (8) nenhum teste Django/API real é declarado aprovado sem execução.

**Commit previsto:** `feat(integrations): centralizar conexões e sincronizações`. O ZIP do projeto não contém `.git`; a criação do commit deverá ocorrer no repositório original após validação runtime e homologação real.
