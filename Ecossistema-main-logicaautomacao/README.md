# Scallora

O projeto Django principal está em [`aflmain/`](aflmain/).

- Instalação, uso, dependências e histórico: [`aflmain/README.md`](aflmain/README.md)
- Arquitetura geral e reconstrução: [`aflmain/docs/BIBLIA_RECONSTRUCAO.md`](aflmain/docs/BIBLIA_RECONSTRUCAO.md)
- Correção dos checks Django E304/E305 nos relacionamentos Marketplace: [`aflmain/docs/CORRECAO_E304_E305_MARKETPLACE.md`](aflmain/docs/CORRECAO_E304_E305_MARKETPLACE.md).
- Mapa de integração e operação dos quatro módulos avançados e da Central de Integrações: [`aflmain/docs/INTEGRACAO_FERRAMENTAS_AVANCADAS.md`](aflmain/docs/INTEGRACAO_FERRAMENTAS_AVANCADAS.md)
- Central de Integrações e capacidades por provedor: [`aflmain/integrations/README.md`](aflmain/integrations/README.md).
- Central de Notificações — Issue 08: [`aflmain/notifications/README.md`](aflmain/notifications/README.md).
- Auditoria documental e técnica do Commit 8: [`aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT08.md`](aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT08.md).
- Catálogo de métricas avançadas RF013 — Issue 09: [`aflmain/docs/METRICAS_AVANCADAS_RF013.md`](aflmain/docs/METRICAS_AVANCADAS_RF013.md).
- Relatórios PDF configuráveis — Issue 10: [`aflmain/reports/README.md`](aflmain/reports/README.md) e [`aflmain/docs/RELATORIOS_PDF_RF018.md`](aflmain/docs/RELATORIOS_PDF_RF018.md).
- Catálogo de produtos e recomendações personalizadas — Issue 11: [`aflmain/core/README.md`](aflmain/core/README.md) e [`aflmain/docs/PRODUTOS_RF017_RF019.md`](aflmain/docs/PRODUTOS_RF017_RF019.md).
- Auditoria documental e técnica do Commit 11: [`aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT11.md`](aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT11.md).
- Auditoria documental e técnica do Commit 10: [`aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT10.md`](aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT10.md).
- Auditoria documental e técnica do Commit 9: [`aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT09.md`](aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT09.md).
- Inventário da revisão documental Commit 6: [`aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT06.md`](aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT06.md).
- Inventário da revisão documental Commit 5: [`aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT05.md`](aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT05.md).
- Implementação do desktop: [`aflmain/docs/IMPLEMENTACAO_DESKTOP.md`](aflmain/docs/IMPLEMENTACAO_DESKTOP.md)
- Modelo canônico e proveniência: [`aflmain/docs/MODELO_CANONICO_DADOS.md`](aflmain/docs/MODELO_CANONICO_DADOS.md)
- Serviço central de métricas e fórmulas — Issue 06: seção 24 da Bíblia e seção 12 do modelo canônico.
- Elicitação de requisitos fonte e divergências: [`aflmain/docs/ELICITACAO_REQUISITOS_FONTE_E_DIVERGENCIAS.md`](aflmain/docs/ELICITACAO_REQUISITOS_FONTE_E_DIVERGENCIAS.md) (planilha original preservada em `aflmain/docs/fontes/`).
- Impedimentos, soluções e estado pós-Issue 05: [`aflmain/docs/IMPEDIMENTOS_E_SOLUCOES_DE_INTEGRACAO.md`](aflmain/docs/IMPEDIMENTOS_E_SOLUCOES_DE_INTEGRACAO.md).
- Renomeação e compatibilidade Scallora: [`aflmain/docs/RENOMEACAO_SCALLORA.md`](aflmain/docs/RENOMEACAO_SCALLORA.md)
- Segurança/TOTP e reconstrução: seção 20 de [`aflmain/docs/BIBLIA_RECONSTRUCAO.md`](aflmain/docs/BIBLIA_RECONSTRUCAO.md) e [`aflmain/docs/TESTES.md`](aflmain/docs/TESTES.md)
- Metas e onboarding: seção 21 de [`aflmain/docs/BIBLIA_RECONSTRUCAO.md`](aflmain/docs/BIBLIA_RECONSTRUCAO.md), com tutorial configurável no Django Admin.

A área **Avançado** da sidebar contém ferramentas acessíveis separadamente, todas integradas à mesma aplicação Django, sessão, banco e dependências:

- **Tráfego Pago / TPB:** `/trafego-pago/` — integração Meta Ads.
- **LTV Manager:** `/ltv/dashboard/` — aquisições, comissões, coortes e análise de LTV.
- **CPA Manager:** `/cpa/` — campanhas, gastos, cliques, conversões e indicadores de CPA/CPC.
- **ROI Manager:** `/roi/` — investimentos, comissões, despesas e retorno sobre investimento.

A auditoria documental do Commit 7 está em [`aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT07.md`](aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT07.md).

A Home apresenta resumos dos quatro módulos avançados por meio dos mesmos serviços de métricas utilizados nas respectivas dashboards. A Central de Integrações (`/integracoes/`) é a área de credenciais, tutoriais, importações e sincronização de marketplaces; ela não substitui os domínios financeiros nem converte pedidos seller em comissões. Os domínios financeiros e de tráfego continuam separados: não há atribuição automática entre conversões, aquisições, despesas e comissões.

Após atualizar, faça backup do banco e do `.env`, instale as dependências com `python -m pip install -r requirements.txt` e execute, na pasta `aflmain/`, `python manage.py migrate`, `python manage.py check` e `python manage.py makemigrations --check --dry-run`. Para executar **todos os módulos de teste catalogados**, inclusive Magalu e Desktop, use `run_tests.cmd all`; para uma suíte isolada, passe o rótulo ao mesmo script. Consulte o comando completo e as opções em [`aflmain/docs/TESTES.md`](aflmain/docs/TESTES.md); `python manage.py test` sem rótulos cobre apenas a descoberta padrão dos apps instalados. O cadastro, perfil e testes isolados estão descritos no mesmo documento.

A Issue 01 acrescenta o gerenciamento de conta em `/perfil/`. A Issue 02 acrescenta TOTP, dispositivos confiáveis e bloqueio persistente em `/perfil/seguranca/`; configure `TOTP_ENCRYPTION_KEY` e SMTP conforme `aflmain/.env.example` antes de habilitar recuperação em produção. A Issue 03 acrescenta o fluxo `/onboarding/` para metas, preferências e experiência no mercado de afiliados; os vídeos são configurados por usuário staff em **Admin → Tutoriais de onboarding**. O commit correspondente é `feat(profile): adicionar metas, preferências e onboarding`. Em desenvolvimento, usuário staff pode abrir `/desenvolvimento/testes/` para executar suítes isoladas em SQLite temporário; a página exige `DEBUG=True` e não é habilitada em produção.

A Issue 04 adiciona identidade e proveniência transversal sem unificar os modelos CPA, ROI, LTV ou inventar eventos ausentes. Consulte [`aflmain/docs/MODELO_CANONICO_DADOS.md`](aflmain/docs/MODELO_CANONICO_DADOS.md), a seção 22 da Bíblia e a matriz da Issue 04 no roadmap. A marca atual do projeto é **Scallora**; ações de compatibilidade da renomeação estão em [`aflmain/docs/RENOMEACAO_SCALLORA.md`](aflmain/docs/RENOMEACAO_SCALLORA.md).


## Issue 05 — Central de Integrações (27/11/2026)

- Nova rota `/integracoes/` e app `integrations`, com conexões por provedor, credenciais cifradas, histórico de execuções, tutoriais por marketplace, prévia de importação histórica e registros externos idempotentes.
- Fluxos implementados: OAuth Magalu (ID Magalu) + leitura de pedidos seller; OAuth Mercado Livre + `/users/me`; Amazon Login with Amazon / Creators API `GetItems` para tentar gerar link de produto por ASIN.
- A sincronização Magalu é manual/polling no botão e armazena snapshots de **pedidos seller**, sem tratá-los como vendas/comissões de afiliado. O Mercado Livre nesta entrega só valida identidade; geração de link segue pelo portal oficial manual. Amazon tenta gerar link via Creators API por ASIN; Shopee tem tutorial oficial de geração manual, sem conector API.
- O importador de comissões aceita CSV/XLSX no modelo Scallora, até 10 MB e 2.000 linhas, exigindo ID externo e moeda BRL, pois `ltv.Commission` ainda não armazena moeda. Não reconhece automaticamente todos os layouts nativos dos marketplaces.
- Nenhuma chamada de API externa foi homologada com credenciais reais nesta execução: **NÃO TESTADA, EXIGE API**. Testes automatizados existentes mockam respostas externas.
- Configure `CREDENTIAL_ENCRYPTION_KEY`, variáveis OAuth Magalu/Mercado Livre e credenciais Amazon conforme `aflmain/.env.example`. Leia a seção 23 da Bíblia e a matriz da Issue 05 antes de ativar.
- A mensagem de commit prevista é `feat(integrations): centralizar conexões e sincronizações`. O ZIP não contém `.git`; portanto, nenhum commit Git foi criado.


## Commit 06 — Serviço central de métricas (27/11/2026)

A Issue 06 adiciona `core.metrics` (fórmulas Decimal e arredondamento) e `core.analytics.build_metrics_snapshot` (fachada de métricas por domínio). A Home passa a consumir a fachada. CPC, CPA, CTR, conversões por clique, investimento, ROI Manager local, LTV atribuído, links ativos e métricas de venda com identidade suficiente são expostos com fórmula/status. Checkout, conversão por visitante e taxa de reembolso permanecem `insufficient_data` por ausência de eventos ou definição formal. ROI não é lucro líquido consolidado; `DEC-02` continua pendente.

Os testes da Issue 06 foram adicionados em `core/test_metrics.py` e à suíte `run_tests.cmd metricas`, porém não foram executados nesta preparação, porque o ambiente não tem Django instalado. Execute `run_tests.cmd metricas`, as suítes CPA/ROI/LTV e `run_tests.cmd all` antes de promover. Commit previsto: `feat(analytics): centralizar métricas e fórmulas financeiras`. O ZIP não contém `.git`; nenhum commit Git real foi criado.


## Commit 7 — Visão Panorâmica (27/11/2026)

A Home do Scallora ganhou filtros por período, plataforma e nicho; comparativo separado de vendas identificadas (ROI) e cliques agregados (CPA); ranking de resultado operacional por produto; e termômetro mensal ROI. As limitações permanecem explícitas: CPA não possui nicho, conversão por visitante/unidades vendidas não estão disponíveis, lucro líquido global depende da DEC-02 e RF007 ainda não propaga filtros a todas as telas independentes de Métricas/Produtos. Validação desta preparação: 192 fontes Python passaram em análise sintática, 53 templates na checagem estrutural, 3 testes desktop e 4 asserções de fórmulas puras passaram; testes Django e benchmark continuam pendentes por ausência de Django no ambiente. Consulte `aflmain/docs/ROADMAP_ISSUES_COMMITS.md` Issue 07, a seção 25 da Bíblia e a seção 14 dos testes.


## Issue 08 — Central de Notificações (28/11/2026)

A aplicação `notifications` adiciona o histórico persistente de alertas financeiros e de integração em `/notificacoes/`, prévia na Home, estados de leitura/resolução e trilha de transições por usuário. RF014 só gera alerta quando o motor observa, no mesmo mês, a passagem de resultado operacional positivo para negativo; RF015 acompanha a condição verde real do termômetro (comissões aprovadas cobrindo despesas e alcançando `meta_retorno_mensal`); RF016 enfileira somente alertas de prejuízo. O envio ocorre por worker de outbox, com janela móvel conservadora de 7×24 horas por usuário, pendente da confirmação de DEC-06.

A migration nova é aditiva (`notifications.0001_initial`), os campos dos cinco modelos conferem com a migration na revisão estática e depende de `core.0013`, `financeiro.0001`, `integrations.0002` e do usuário configurado. Antes de servir a aplicação, aplique `python manage.py migrate`. O ambiente de preparação não possuía Django, portanto `check`, `makemigrations --check`, `migrate --plan` e `migrate` **NÃO EXECUTADOS**; a documentação de validação local está em `aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT08.md`. SMTP real também **NÃO TESTADO, EXIGE SMTP configurado**.

## Issue 09 — Métricas avançadas e ajuda contextual (28/11/2026)

A rota `/avancado/` apresenta os 12 indicadores RF013 com nomes completos, explicação contextual e estados de disponibilidade. A página reutiliza `core.analytics.build_metrics_snapshot` e os filtros da Visão Panorâmica; não cria fórmulas ou agregadores paralelos. Checkout, conversão por visitante, quantidade de unidades, lucro líquido consolidado e taxa de reembolso permanecem indisponíveis pelas lacunas da fonte e das decisões pendentes. Consulte [`aflmain/docs/METRICAS_AVANCADAS_RF013.md`](aflmain/docs/METRICAS_AVANCADAS_RF013.md) e a auditoria documental Commit 09.


## Issue 10 — Relatórios PDF configuráveis (29/11/2026)

A tela Avançado permite selecionar individualmente as métricas RF013 e emitir PDF por dia, semana, mês ou ano. Os valores são obtidos da mesma fachada de métricas da tela; o histórico/download é privado por usuário. O arquivo fica fora de mídia pública e pode ser gerado via requisição ou pela fila `python manage.py process_pdf_reports`. A migration `reports.0001_initial` é nova e aditiva.

Nesta preparação, testes Django e comandos de migration não foram executados porque Django não está instalado. O renderizador ReportLab foi testado isoladamente. RNF017 (30 segundos) continua **NÃO TESTADO, EXIGE BENCHMARK** conforme `DEC-05`; consulte `aflmain/docs/RELATORIOS_PDF_RF018.md` e `aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT10.md`.

## Issue 11 — Produtos e recomendações personalizadas (29/11/2026)

A tela `/produtos-quentes/` mantém compatibilidade, mas passa a ser apresentada como **Produtos**, com catálogo paginado e recomendações de produtos da própria conta. O ranking leva em conta nicho, plataformas preferidas, metas, produtos com afiliação ativa, comissão potencial por venda, desconto, histórico e atualização. Não usa popularidade pública do marketplace nem representa previsão ou lucro. A afiliação automática permanece no fluxo oficial Amazon já existente; demais plataformas não recebem geração automática não comprovada. A migration `core.0014_issue11_product_catalog_personalization` normaliza `vendas_count` desconhecido para `NULL`, preservando zero quando informado explicitamente. Consulte `aflmain/docs/PRODUTOS_RF017_RF019.md`; a auditoria de todos os documentos está em `aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT11.md`.

A validação Django/migration e a suíte `run_tests.cmd produtos` **NÃO EXECUTADAS** nesta preparação por ausência do Django. Amazon Creators API real **NÃO TESTADA, EXIGE API/credenciais**.



## Issue 12 — qualidade de produção e configuração de APIs (29/11/2026)

O pacote Scallora passou a incluir a tela autenticada Configurações > APIs externas em `/integracoes/configuracoes/`, com múltiplas contas por usuário/provedor, edição sem revelar segredos, estado ativo/inativo e armazenamento cifrado por usuário/registro. Amazon escolhe aleatoriamente uma conta ativa/conectada por operação, mantendo token, Partner Tag, ação e proveniência no mesmo registro. Mercado Livre e Magalu usam credenciais individuais por OAuth. Meta aceita múltiplas aplicações. Shopee tem campos preparados para App ID/Secret/ID afiliado, mas o conector de afiliados está **NÃO IMPLEMENTADO / NÃO TESTADO, EXIGE API**. O `.env` permanece para chave mestra, configuração do servidor e fallback legado.

Na raiz, execute `INICIAR_SCALLORA.bat` no Windows: cria `.venv`, instala requirements, gera chaves locais ausentes, força SQLite local de desenvolvimento, executa verificações e migrations, pergunta as credenciais do superuser e inicia o servidor. Leia a Bíblia seção 30, `aflmain/docs/PRODUCAO_CREDENCIAIS_MULTI_CONTA_ISSUE12.md`, `aflmain/docs/DEPLOY_NGINX_WEBSOCKET.md` e a auditoria `aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT12.md`. O `.env` real é local/ignorado e não é distribuído no ZIP; o BAT cria a partir de `.env.example` somente quando necessário e preserva segredos existentes.

Migrations novas: `integrations.0003`, `integrations.0004`, `ads_manager.0003`, `core.0015`. Grafo e histórico foram revisados estaticamente, mas Django não pôde ser instalado na preparação; `check`, `makemigrations --check`, `migrate --plan`, `migrate` e testes Django estão **NÃO EXECUTADOS**. Não tratar essa revisão como homologação de banco. Teste no Windows com o BAT e confira sua saída antes de iniciar integração real. TLS 1.3, Redis, APIs externas, navegadores, carga 1.000 usuários, uptime, backup/restore e benchmarks seguem pendentes.
