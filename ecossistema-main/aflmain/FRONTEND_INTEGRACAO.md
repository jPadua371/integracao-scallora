# Integração visual do frontend Scallora

Esta versão aplica a linguagem visual do frontend React às telas Django existentes. O ecossistema atual conta com a aplicação React/Vite (`ecossistema-feat-dashboard-screen-2/`, que consome `/api/desktop/*`) e mantém o Django Templates para os painéis avançados, OAuth e compatibilidade operacional (veja também `docs/API_FRONT_REACT.md`).

## Telas adaptadas

- **Página inicial pública:** apresentação dos recursos que já existem no projeto, com links para cadastro, login e páginas operacionais.
- **Login e cadastro:** nova composição responsiva inspirada nos formulários do anexo; nomes dos campos, CSRF, validação e envio continuam conectados às views atuais.
- **Visão geral:** cards, hierarquia visual, estados de hover, gráficos e Produto Chefe utilizam os dados já enviados pela view `home`.
- **Coleta Geral:** a apresentação usa a nova linguagem visual, mantendo os controles, a seleção de categorias, loops, categoria personalizada, polling e comandos já existentes.
- **Produtos Quentes:** cartões e filtros usam os objetos reais do ranking Django; não são usados os produtos, preços, datas ou links fictícios da demonstração React.
- **Demais telas autenticadas:** compartilham a sidebar redesenhada e os estilos globais.

## Interações visuais incluídas

- Sidebar recolhível, com preferência salva no navegador.
- Alternância entre tema claro e escuro, com preferência persistida no perfil Django por `POST /perfil/tema/`; `localStorage` é fallback para páginas sem sessão autenticada.
- Estados de hover, foco, seleção, cards e botões.
- Layout responsivo para telas menores.
- Transições suaves respeitando a preferência do sistema por movimento reduzido.
- Alternância de visibilidade de senha nas telas de login e cadastro.

## Componentes demonstrativos deixados de fora

O anexo continha indicadores e interações locais sem integração com o Django, incluindo receita demonstrativa, listas de produtos fixas, notificações inventadas e atalhos para áreas sem funcionalidade correspondente. Esses itens não foram ligados a dados falsos. A tela adaptada prioriza os recursos operacionais existentes.

## Compatibilidade e inicialização

As observações acima descrevem a integração visual original. Na revisão de 18/11/2026, o módulo TPB também passou a integrar o mesmo frontend Django: ele reutiliza autenticação, sidebar, tema, layout de navegação e sessão do projeto principal. O TPB adiciona seus próprios modelos, views, URLs, migrations, dependências e folhas de estilo; não cria uma aplicação React ou um segundo servidor.

A navegação **Avançado** é recolhível e revela **Tráfego Pago**. As telas internas do TPB usam uma navegação secundária para Visão geral, Ativos, Campanhas e Métricas. A Home exibe campanhas ativas a partir da mesma fonte persistida que o módulo TPB.

O script `iniciar.bat` foi preservado; continua sendo o ponto de inicialização local. Os arquivos de sidebar e tema continuam em `core/static/core/`; o CSS específico TPB está em `ads_manager/static/ads_manager/css/app.css`.

Para detalhes de rotas, dados, migrations e configuração da Meta, consulte `docs/BIBLIA_RECONSTRUCAO.md`.


## Ferramentas avançadas incorporadas (25/11/2026)

A sidebar global apresenta **Avançado** como seção recolhível com quatro destinos: Tráfego Pago (`ads_manager`), LTV Manager (`ltv`), CPA Manager (`cpa`) e ROI Manager (`roi`). A seção abre automaticamente quando a rota atual pertence a um desses namespaces. As interfaces CPA e ROI preservam seu sistema visual interno e incluem retorno ao Workspace.

A Home contém cards-resumo de TPB, LTV, CPA e ROI. Desde a Issue 06, `core.views.home` chama `core.analytics.build_metrics_snapshot`; a fachada chama os agregadores de CPA (últimos 30 dias por padrão), ROI e LTV (histórico padrão) e devolve status/limitações para cada métrica. Os domínios não são copiados para tabelas-resumo nem somados entre si. Os helpers decimais estão em `core.metrics`. A tela Avançado, Produtos, relatórios e alertas devem reutilizar o mesmo serviço nas issues próprias.


## Visão Panorâmica e filtros globais — Issue 07 (27/11/2026)

A Home principal usa `core.panorama.build_panorama_context` e a fachada `core.analytics.build_metrics_snapshot`. O formulário global filtra por período, plataforma e nicho nos cards compatíveis, com ownership por usuário. Período padrão é mês atual até hoje; **Histórico** remove os limites de data. CPA não tem dimensão de nicho e fica indisponível quando esse filtro é usado. O mesmo rótulo de categoria em Core/ROI/LTV não cria ligação entre registros.

O gráfico compara comissões ROI identificadas e cliques agregados CPA em séries distintas sem atribuição. O ranking mostra resultado operacional por produto quando comissão e despesa têm a mesma FK de produto; não representa lucro líquido global. A conversão por visitante permanece indisponível. O termômetro usa dados do ROI Manager em intervalo contido em um mesmo mês. Meta Ads, Produto Chefe e Termômetro de Oportunidade permanecem widgets operacionais separados. Consulte `docs/BIBLIA_RECONSTRUCAO.md` seção 25 e `docs/ROADMAP_ISSUES_COMMITS.md` Issue 07.

RF007 também menciona as telas independentes Métricas e Produtos; não há ainda propagação persistente dos filtros da Home para todas essas telas. RNF008 (2 segundos) não foi benchmarkado. Os testes Django e renderização real não foram executados nesta preparação por ausência de Django no ambiente.

## Central de Notificações — Issue 08

A navegação inclui `/notificacoes/` (namespace `notifications`), protegida por autenticação. A sidebar exibe `notification_unread_count`, fornecido por `notifications.context_processors.notification_summary`; a Home renderiza `notifications_preview`. A lista é paginada, o detalhe apresenta dados da ocorrência/histórico e as ações de leitura são POST com CSRF. As consultas usam `user=request.user`; não adicionar links de detalhe com IDs de outros usuários nem remover o filtro de propriedade.

## Issue 09 — componente compartilhado de ajuda contextual

A tela `/avancado/` inclui um catálogo RF013 responsivo. O componente `core/_metric_help.html` usa disclosure nativo `<details>/<summary>`, adequado para mouse, toque e teclado sem depender de JavaScript adicional. O CSS central fica em `core/static/core/metric-help.css`. Os principais painéis de Home/CPA/ROI/LTV/Insights usam o mesmo include; revisar todos os formulários, tabelas e novas telas técnicas como parte da manutenção contínua de RNF002.


## Issue 11 — catálogo e recomendações de produtos

A rota `/produtos-quentes/` mantém compatibilidade, mas o menu e a tela usam o nome **Produtos**. A interface possui contexto do perfil, filtros de categoria/marketplace, recomendações com score e justificativa, e catálogo paginado. As cards exibem valores reais do objeto `Produto`; descrição, preço, imagem, comissão e vendas são condicionais à fonte. `vendas_count=NULL` aparece como “Sem dado de vendas”; zero explícito aparece como 0. Comissão potencial não é lucro.

A lista de recomendações (`issue11-v4`) trabalha exclusivamente com produtos do próprio usuário (com ou sem link de afiliado, exibindo o link para compartilhamento). A ação Amazon usa POST com CSRF para a view oficial existente; para outros marketplaces, a mensagem direciona para o portal/manual. A página não cria links nem vendas simuladas.


### Preferência de tema — Issue 12

Para usuários autenticados, `PerfilUsuario.theme_preference` é a fonte persistente do tema. O frontend aplica o valor inicial vindo do servidor sem enviar um POST na carga; uma ação explícita de alternância atualiza o perfil via `POST /perfil/tema/`, com CSRF. Páginas sem contexto autenticado podem usar `localStorage` como fallback.
