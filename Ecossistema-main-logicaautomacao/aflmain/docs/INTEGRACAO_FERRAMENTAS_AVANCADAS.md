# Integração das ferramentas avançadas — Scallora

## 1. Arquitetura única

O Workspace e as quatro ferramentas avançadas executam como **uma única aplicação Django** (`aflmain`), com o mesmo `manage.py`, settings, autenticação, sessão, banco de dados, requirements e processo web. Nenhum ZIP de módulo deve ser instalado como projeto autônomo. Não copiar outro `config/`, `manage.py`, settings, banco SQLite, login/cadastro ou configuração de deploy.

## 2. Registro e endereços

| Ferramenta | App Django | Namespace | URL inicial | Autenticação |
|---|---|---|---|---|
| Tráfego Pago / TPB | `ads_manager` | `ads_manager:` | `/trafego-pago/` | login central |
| LTV Manager | `ltv` | `ltv:` | `/ltv/dashboard/` | login central |
| CPA Manager | `cpa` | `cpa:` | `/cpa/` | login central |
| ROI Manager | `financeiro` | `roi:` | `/roi/` | login central |

Os quatro destinos aparecem na seção recolhível **Avançado** de `core/templates/core/_sidebar.html`. CPA, LTV e ROI também incluem navegação entre os outros módulos e retorno ao Workspace. Referencie rotas com seus namespaces; `home`, `login` e `logout` continuam sendo nomes globais.

## 3. Home e fonte de verdade

A Home não cria tabelas de resumo nem mantém cópias independentes dos indicadores. `core.views.home` chama `core.analytics.build_metrics_snapshot(request.user)` e obtém os recortes/domínios pela chave `domains`:

- **TPB:** usa as entidades e a sincronização/cache compartilhados pelo módulo de tráfego pago para a conta selecionada; não é incorporado ao cálculo financeiro CPA/ROI/LTV nesta Issue 06.
- **LTV:** a fachada chama `ltv.analytics.metrics.dashboard_metrics`; a função continua responsável por atribuição, coortes e agregações do domínio LTV.
- **CPA:** a fachada chama `cpa.analytics.build_dashboard_data` com o período padrão de 30 dias e `include_details=False`; totais são agregados no banco.
- **ROI:** a fachada chama `financeiro.services.indicadores.dashboard_metrics`; o padrão é histórico completo, com filtros opcionais por data, marketplace, campanha, produto e nicho.

A fachada expõe fórmulas, status, unidade, moeda e limitações em `metrics`, além dos recortes em `scopes`. Os dashboards dos módulos continuam usando seus agregadores de origem; os helpers de Decimal/razão/percentual estão centralizados em `core.metrics`. A tela Avançado, relatórios e alertas devem consumir a mesma fachada nas respectivas issues, sem copiar fórmulas em templates.

Cada app continua dono dos seus próprios modelos e regras. Não converter clique/conversão CPA em comissão, não criar aquisição LTV a partir de evento agregado, nem duplicar despesas/comissões ROI. Integrações futuras exigem IDs externos estáveis, mapeamento explícito, regra contábil/atribuição e logs auditáveis.

## 4. Dados, autenticação e isolamento

Todos os modelos de negócio dos módulos estão associados ao usuário do Django. Views protegem páginas com `login_required`; listagens e operações por ID filtram por `request.user`; formulários limitam relações ao mesmo proprietário. O CPA também suporta API de leitura com Bearer token por usuário, armazenado em hash e revogável. Não expor tokens brutos em logs. Não criar users/tenants paralelos.

## 5. Migrations, defaults e banco

- TPB e LTV mantêm suas migrations existentes; não recriar migrations nem apagar o banco.
- CPA: `cpa/migrations/0001_initial.py` cria o esquema e `0002_seed_existing_users.py` provisiona dimensões para usuários existentes em blocos de até 300 linhas, com `ignore_conflicts` idempotente. O signal de novos usuários também usa `bulk_create` em vez de uma sequência de `get_or_create`.
- ROI: `financeiro/migrations/0001_initial.py` cria o esquema. `ensure_user_defaults` cria dimensões padrão ausentes em duas consultas e, se necessário, operações em lote, sem sobrescrever opções personalizadas.
- Aplicar somente `python manage.py migrate` sobre o banco existente, depois de backup.

## 6. Eficiência dos processos

**CPA dashboard:** os totais, a série diária e o agrupamento por campanha são calculados com `SUM`/`GROUP BY` no banco. CPC e CPA são razão entre somas, não média de rácios linha a linha. Na confirmação de importação, dimensões são cacheadas por nome, campanhas existentes são pré-carregadas por blocos de até 50 nomes; combinações novas são criadas uma vez e reutilizadas no cache do lote. IDs externos são pré-carregados em blocos de até 500. A resolução de dimensões, os pré-carregamentos, a gravação dos registros e a confirmação do lote ficam dentro da mesma `transaction.atomic`; a escrita passa pelos `save()` de validação.

**ROI dashboard:** comissões aprovadas, pendentes e despesas são somadas no banco; não carregar toda a base financeira para fazer agregação em Python. Dimensões default são consultadas/criadas em lote para limitar as consultas por requisição.

**Automações:** o processo ROI (`python manage.py executar_automacoes`) e o processo LTV (`python manage.py run_automations`) são comandos separados e opcionais. Não são iniciados pelo web worker, `runserver` nem pela requisição Home. Para `--loop`, usar processo/worker dedicado, monitorado, com filesystem persistente e controle de reinício. Ativar apenas depois de configurar pastas e opções por usuário.

## 7. Arquivos estáticos e dependências

- CPA: `cpa/templates/cpa/`, `cpa/static/cpa/` (prefixo `cpa/`).
- ROI: `financeiro/templates/roi/`, `financeiro/static/roi/` (prefixo `roi/`).
- LTV: `ltv/templates/ltv/`, `ltv/static/ltv/` (prefixo `ltv/`).
- TPB: `ads_manager/` e seus caminhos namespaced.

O `requirements.txt` de `aflmain/` continua sendo o único arquivo de dependências do backend. As libs necessárias de CPA/ROI (Django, `openpyxl`, banco, WhiteNoise) já estavam incluídas. `python-dotenv` dos protótipos standalone não é necessário porque a configuração principal usa `python-decouple`. Fontes e Chart.js podem vir de CDN conforme os templates; isso exige rede no navegador, não pacote Python.

`ROI_INBOX_DIR` é opcional e aponta a pasta raiz de CSV monitorada pelo comando de automação. O padrão no settings é `BASE_DIR/data/inbox`; o `.env.example` contém `data/inbox`. Não apontar a pasta para diretório público estático.

## 8. Rotina recomendada de atualização e validação

Na pasta `aflmain/`, antes da atualização faça backup do banco e do `.env`, substitua o código pelos arquivos versionados e execute:

```bash
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test core ads_manager ltv cpa financeiro
```

A execução da suíte de testes, `check` e `makemigrations --check` precisa ocorrer no ambiente com as dependências do `requirements.txt`. Após validação, iniciar somente o serviço web principal e, quando necessário, os workers de automação específicos. Não executar comandos de setup dos ZIPs originais.

## 9. Limites e recuperação

- Integração de interface e banco compartilhado não implica integração automática de eventos entre CPA, ROI e LTV.
- TPB continua limitado às capacidades descritas na Bíblia TPB (escopo Meta/leitura da API); não afirmar capacidade de escrita ou publicação se não existir endpoint.
- As importações ROI/CPA devem permanecer transacionais e manter prévia/validação; não gravar a prévia antes de confirmação.
- Não apagar migrations, banco ou arquivos do usuário para resolver erro de deploy. Restaurar backup e investigar a migration/constraint responsável.
- Para diagnóstico, consulte também `cpa/docs/BIBLIA_RECONSTRUCAO.md`, `financeiro/BIBLIA_RECONSTRUCAO.md`, `ltv/BIBLIA_RECONSTRUCAO.md` e `docs/BIBLIA_RECONSTRUCAO.md`.

## 10. Relatório de validação base (25/11/2026)

Validações estáticas concluídas no pacote final:

- 149 arquivos Python analisados com `ast.parse`, sem erro de sintaxe.
- 9 arquivos JavaScript verificados com `node --check`.
- Referências namespaced/global nos templates CPA, ROI e LTV e caminhos estáticos namespaced conferidos.
- Padrões de URL namespaced conferidos: CPA (13), ROI (16), LTV (33) e TPB (8); além de 37 rotas globais do `core`.
- `render.yaml` parseado com sucesso; `requirements.txt` com 13 dependências e sem entradas duplicadas.
- Os ZIPs de origem CPA, ROI e a base integrada anterior passaram em `ZipFile.testzip()`.

**Validação Django pendente no ambiente de implantação:** `python manage.py check`, `makemigrations --check` e a suíte de testes não foram executados porque o ambiente usado para preparar o pacote não possui Django instalado (`ModuleNotFoundError: No module named 'django'`) e não foi possível instalar dependências pela rede. Isso não deve ser interpretado como aprovação runtime. Execute a rotina da seção 8 em ambiente com `requirements.txt` instalado antes de promover para produção.

Nenhuma dependência Python adicional foi necessária: Django, `openpyxl` e demais bibliotecas usadas pelos dois módulos já constam no único `requirements.txt` do projeto host.


## 11. Central de Integrações — Issue 05 (27/11/2026)

A Central de Integrações é uma área transversal, separada das quatro ferramentas avançadas (TPB, LTV, CPA e ROI), acessível em `/integracoes/`. Ela concentra conexões/credenciais por provedor, tutoriais, importações históricas e histórico de execução. Não introduz um novo servidor, banco ou login.

- `integrations.MarketplaceConnection`: conexão e tokens cifrados por usuário/provedor (`CREDENTIAL_ENCRYPTION_KEY`).
- `IntegrationSyncRun`: duração, contagens, erro, checkpoint e idempotência.
- `MarketplaceRecord`: snapshots externos sanitizados; pedidos seller Magalu não são comissões afiliadas.
- `AffiliateLinkAction`: estados de produto/elegibilidade/solicitação/link. Link automático está implementado apenas para Amazon Creators API por ASIN e Partner Tag confirmado.
- `IntegrationTutorial`: passos/referências por plataforma editáveis no Admin.

**Mapa efetivo nesta versão:** Amazon Creators API/GetItems para link; Magalu OAuth + leitura de pedidos seller; Mercado Livre OAuth + identidade `/users/me`; Shopee sem API conectada. Todas as APIs da entrega estão **NÃO TESTADAS, EXIGEM API/credenciais reais**. O importador histórico aceita o formato Scallora (CSV/XLSX), ID externo e BRL; não interpreta automaticamente relatórios nativos.

A Central não sincroniza comissões para CPA/ROI/LTV, não cria evento individual, não gera WebSocket nem revoga consentimento no portal. Veja `MODELO_CANONICO_DADOS.md` seção 11, `ELICITACAO_REQUISITOS_FONTE_E_DIVERGENCIAS.md` e `IMPEDIMENTOS_E_SOLUCOES_DE_INTEGRACAO.md`.


## 12. Métricas centralizadas — Issue 06 (27/11/2026)

`core.metrics` é a única biblioteca de fórmulas decimais reutilizável; `core.analytics.build_metrics_snapshot` é a fachada de leitura. Os status são `available`, `no_data`, `undefined` e `insufficient_data`. Ver `docs/BIBLIA_RECONSTRUCAO.md` seção 24 e `docs/MODELO_CANONICO_DADOS.md` seção 12 para a matriz fórmula → campo → limitação.

**Escopos não equivalentes:** CPA (últimos 30 dias por padrão, data/plataforma/canal); ROI (histórico completo, data/marketplace/campanha/produto/nicho); LTV (histórico completo e dimensões do próprio LTV). Não existe taxonomia de categoria/nicho compartilhada entre todos os módulos.

**Semântica que permanece local ou indisponível:** ROI da fachada é o cálculo atual do ROI Manager, não lucro líquido consolidado; investimento usa apenas `financeiro.Expense`; o gasto CPA não é somado automaticamente. Checkout e conversão por visitante não podem ser calculados sem eventos; reembolso não tem fórmula aprovada; venda/ticket exige ID homogêneo e `sale_value` completo. `DEC-02`, moeda multi-currency e timezone individual continuam pendentes.

Os testes foram adicionados, mas a suíte Django não foi executada nesta preparação porque o ambiente não tem Django instalado. Não há homologação de performance de 2 segundos; exige massa e ambiente de carga. A Issue 06 ainda está em andamento, apesar da implementação no código.


## 13. Filtros da Visão Panorâmica — Issue 07 (27/11/2026)

A Home apresenta o snapshot dos domínios segundo o período, plataforma e nicho selecionados. CPA mantém o default de 30 dias em seu dashboard próprio, mas a Home desabilita esse fallback e passa o seu recorte (inclusive histórico sem limites) explicitamente. Meta Ads continua sendo um resumo operacional de Insights da conta selecionada e não é convertido em CPA, comissão ou ROI. As páginas independentes de Insights/Produtos ainda não consomem um estado global persistido.

O ROI Manager fornece o resultado operacional local para o termômetro e ranking por produto; despesas/comissões sem produto tornam o recorte por nicho insuficiente. O LTV seleciona aquisições pela data de aquisição e considera comissões atribuídas no intervalo. O filtro de nicho atua pela categoria do próprio produto do módulo; não há taxonomia compartilhada. Não divulgar esse resultado como lucro líquido global antes da DEC-02.

## 12. Central de Notificações — integração transversal (Issue 08)

A Central `notifications` é transversal ao Workspace e aos módulos avançados, mas não unifica as bases CPA, ROI e LTV. Ela consome diretamente `financeiro.services.indicadores.dashboard_metrics` para RF014/RF015 e recebe resultados de falhas da Central de Integrações/TPB. A sidebar expõe `/notificacoes/` e a Home exibe uma prévia dos cinco eventos mais recentes.

- ROI: o resultado operacional usado é `comissões aprovadas - despesas`. A meta é `PerfilUsuario.meta_retorno_mensal`; o alerta só ocorre se o retorno cobre o custo e alcança a meta, condição verde do termômetro. `DEC-02` mantém a definição de lucro líquido consolidado em aberto.
- Integrações: `IntegrationSyncRun.finish` publica falha/sucesso em `on_commit`; sincronização Meta Ads registra falhas externas de API/token. Não são health checks independentes.
- E-mail: somente o alerta financeiro de prejuízo gera item em `NotificationEmailOutbox`. O processo `process_notification_email_outbox` precisa ser agendado fora do web worker.
- Avaliação: `evaluate_financial_notifications` varre perfis e calcula sinais; deve ser agendado quando não houver visitas à Home.
- Migração: aplicar `python manage.py migrate` para criar as tabelas `notifications`; detalhes em `notifications/README.md`.

A migration é aditiva e depende de `core.0013`, `financeiro.0001`, `integrations.0002` e `AUTH_USER_MODEL`. A preparação verificou o grafo estático sem ciclos; Django não estava instalado, então `check`, `makemigrations --check`, `migrate --plan`, `migrate` e testes Django não foram executados.

## 13. Catálogo Avançado e componente de ajuda — Issue 09

A rota `/avancado/` usa `core.analytics.build_metrics_snapshot` para exibir os 12 indicadores RF013. A view reutiliza `core.panorama.parse_dashboard_filters`; não replica agregadores CPA/ROI/LTV nem adiciona chamadas de API.

O catálogo estático de apresentação encontra-se em `core.metrics.ADVANCED_METRIC_CATALOG`, e o componente comum em `core/templates/core/_metric_help.html`. O include foi aplicado aos indicadores RF013 e aos principais KPIs de Home, CPA, ROI, LTV e Insights Meta Ads. A revisão de termos técnicos em todos os formulários/tabelas da aplicação continua pendente.

Os indicadores sem cobertura ficam indisponíveis: checkout e visitantes individuais sem eventos; produtos vendidos sem quantidade de unidades; lucro líquido global pendente de `DEC-02`; reembolso sem fórmula aprovada. Não unir domínios financeiros ou inferir conversão por visitante a partir de cliques. Não há migration nova. A execução Django aguarda dependências instaladas; ver `docs/AUDITORIA_DOCUMENTAL_COMMIT09.md`.


## 8. Relatórios PDF da tela Avançado — Issue 10

O app `reports` é registrado no Django principal e integrado à tela `/avancado/`. O formulário seleciona chaves do catálogo RF013 e filtros validados por `core.panorama.parse_dashboard_filters`; o serviço de geração consome a mesma fachada `core.analytics.build_metrics_snapshot`. A listagem fica em `/relatorios/`. Os endpoints de baixar e retry sempre filtram por `request.user`. A aplicação não expõe o FileField por URL: o storage privado aponta para `REPORTS_PRIVATE_ROOT`, fora de mídia/estáticos. Consulte `reports/README.md` e `docs/RELATORIOS_PDF_RF018.md`.
