# Bíblia de Reconstrução — Scallora

**Revisão:** 26/11/2026  
**Escopo:** projeto Django principal, Central Magalu, aplicativo desktop e ferramentas avançadas TPB, LTV, CPA e ROI.

Este documento é o mapa de reconstrução do projeto. Ele descreve os limites entre módulos, as fontes oficiais de dados, as configurações necessárias e os passos de validação. Em caso de dúvida, o código e as migrations versionadas são a fonte efetiva; não recrie modelos ou rotas apenas a partir de capturas de tela.

## 1. Arquitetura que deve ser preservada

O sistema é uma única aplicação Django (`aflmain`) com uma base de dados compartilhada e autenticação nativa. O desktop conversa com a API Django; TPB, LTV, CPA e ROI são apps internos do mesmo host, sem bancos ou autenticações independentes.

```text
Usuário / navegador
  └── Django auth (/login/)
      ├── Home (/home/)
      │   ├── métricas core / oportunidades
      │   └── resumos TPB, LTV, CPA e ROI (serviços de cada domínio)
      ├── Sidebar → Avançado (seção recolhível)
      │   ├── /trafego-pago/ (ads_manager / TPB)
      │   ├── /ltv/ (ltv / LTV Manager)
      │   ├── /cpa/ (cpa / CPA Manager)
      │   └── /roi/ (financeiro / ROI Manager)
      ├── Core (/core)
      │   ├── produtos, afiliados, ofertas, canais, alertas
      │   └── Central Magalu (Selenium)
      └── API Desktop (/api/desktop/)
          └── Cliente Windows PySide6
```

**Não fazer:** criar outro projeto Django, copiar `config/settings.py` do ZIP TPB, adicionar um banco separado para anúncios, adicionar cadastro local do TPB ou trocar as rotas do app principal. O módulo TPB é um app instalado no projeto host.

## 2. Regras de integração

1. Um único `AUTH_USER_MODEL` do Django. Toda consulta de TPB deve ser filtrada por `request.user` ou por uma conexão que pertença a esse usuário.
2. Uma única configuração de banco em `aflmain/settings.py`; a origem é `DATABASE_URL` quando definida e SQLite local quando não.
3. Uma única sidebar (`core/templates/core/_sidebar.html`). O botão **Avançado** revela Tráfego Pago, LTV Manager, CPA Manager e ROI Manager; o estado de expansão é salvo no `localStorage` pelo `core/static/core/dashboard-ui.js`.
4. As rotas TPB ficam no namespace `ads_manager:` e no prefixo `/trafego-pago/`. Isso evita colisões com `core:dashboard`/`dashboard` e mantém a rota antiga `/dashboard/` redirecionando para `/home/`.
5. A conexão Meta e as entidades de campanha pertencem exclusivamente ao `ads_manager`; dados de ofertas/afiliados pertencem a `core`. Não misture o campo de campanha sazonal de marketing de afiliados com campanhas de mídia paga.
6. A Home e as telas TPB devem usar `ads_manager.services.campaign_sync.synchronize_campaigns()` e os mesmos modelos. Não duplique sincronização ou faça contagens com fontes distintas.
7. O módulo continua somente leitura até que uma fase específica de escrita na Marketing API seja desenhada, protegida por permissões próprias e aprovada.

## 3. Módulos e responsabilidades

### `core/`

Responsável por usuários do Scallora, perfil, produtos, links afiliados, execução dos coletores, ofertas, templates, publicação, alertas e API desktop. A página principal é `views.home` (`/home/`). O coletor Magalu permanece sob `magalu_bot/` e não deve ser acoplado à API de anúncios.

### `ads_manager/`

Origem: ZIP `TPB---Ferramenta-isolada-by-Scallora-main` recebido para esta integração. Responsabilidades:

- `models.py`: `ConnectedAccount`, `AdAccount` e `Campaign`;
- `views.py`: OAuth, seleção de conta, ativos, campanhas, Insights e desconexão;
- `services/meta.py`: cliente HTTP Graph/Marketing API e troca OAuth;
- `services/encryption.py`: criptografia/descriptografia de token Meta;
- `services/campaign_sync.py`: sincronização compartilhada, com janela de 10 minutos;
- `providers/`: contrato `AdsProvider` e provider Meta;
- `templates/ads_manager/`: páginas do módulo;
- `static/ads_manager/css/app.css`: CSS importado da ferramenta.

O `config/`, `manage.py`, settings, urls, autenticação e templates de signup independentes do ZIP TPB não fazem parte da integração final.

### `cpa/`

CPA Manager: campanhas, dimensões, métricas de mídia, importações e API somente leitura. Autenticação central; namespace `cpa`; Home pela fachada `core.analytics.build_metrics_snapshot`, que usa `cpa.analytics.build_dashboard_data` como fonte CPA.

### `financeiro/`

ROI Manager: investimentos, comissões, produtos, campanhas, auditoria e automações locais. Namespace `roi`; Home pela fachada `core.analytics.build_metrics_snapshot`, que chama `financeiro.services.indicadores.dashboard_metrics` e aplica estados de disponibilidade.

### Desktop

`desktop_app/` continua sendo cliente PySide6 da API Django. A integração TPB não altera o ciclo de build do executável, nem o contrato atual das rotas `/api/desktop/`.

## 4. Fonte única de campanhas e sincronização

O vínculo dos dados é:

```text
User Django
  └── ConnectedAccount (provider=META)
      └── AdAccount
          └── Campaign
```

A conta selecionada fica em `request.session["selected_ad_account_id"]`. Sempre filtre a conta pelo `ConnectedAccount` do usuário da sessão; nunca aceite apenas um ID POST sem validar o proprietário.

`AdAccount.last_campaign_sync_at` controla a janela de sincronização. Home e visão geral do TPB reutilizam dados sincronizados nos 10 minutos anteriores. A tela `/trafego-pago/campanhas/` força uma nova consulta e persiste o resultado antes de renderizar. O serviço só grava os resultados quando a consulta remota termina com sucesso; falhas mantêm o último snapshot disponível.

A sincronização atualiza/cria campanhas pelo par `(ad_account, external_id)` e reconcilia as campanhas retornadas para remover itens que não aparecem mais na consulta concluída. A paginação da consulta de campanhas admite até 100 páginas; se ainda houver uma próxima página, o cliente interrompe a operação com erro antes de gravar qualquer alteração. Assim, uma resposta truncada não é confundida com uma lista completa e não apaga campanhas que ficaram em páginas não consultadas. Em falhas HTTP, token inválido ou paginação incompleta, o último snapshot persistido permanece intacto. `Campaign` é a mesma fonte para:

- resumo da Home;
- resumo da visão geral TPB;
- listagem completa de campanhas.

Campanha ativa: `effective_status` igual a `ACTIVE`. `status` é fallback somente quando `effective_status` vem vazio. Não classifique `PAUSED`, `ARCHIVED`, `DELETED` ou `DISAPPROVED` como ativa por ter `status=ACTIVE` se a Meta enviou um `effective_status` diferente.

## 5. Mapa de URLs

| Nome reversível | Método(s) | URL |
|---|---|---|
| `ads_manager:dashboard` | GET | `/trafego-pago/` |
| `ads_manager:connect_meta` | GET | `/trafego-pago/auth/meta/connect/` |
| `ads_manager:meta_callback` | GET | `/trafego-pago/auth/meta/callback/` |
| `ads_manager:assets` | GET | `/trafego-pago/ativos/` |
| `ads_manager:select_account` | POST | `/trafego-pago/contas/selecionar/` |
| `ads_manager:campaigns` | GET | `/trafego-pago/campanhas/` |
| `ads_manager:insights` | GET | `/trafego-pago/metricas/` |
| `ads_manager:disconnect_meta` | POST | `/trafego-pago/auth/meta/desconectar/` |
| `login` | GET/POST | `/login/` |
| `login_two_factor` | GET/POST | `/login/segundo-fator/` |
| `security_recovery_request` | GET/POST | `/login/recuperar/` |
| `security_recovery_confirm` | GET/POST | `/login/recuperar/<uidb64>/<token>/` |
| `security_settings` | GET | `/perfil/seguranca/` |
| `security_totp_start` | POST | `/perfil/seguranca/totp/iniciar/` |
| `security_totp_confirm` | POST | `/perfil/seguranca/totp/confirmar/` |
| `security_totp_disable` | POST | `/perfil/seguranca/totp/desativar/` |
| `security_device_revoke` | POST | `/perfil/seguranca/dispositivos/<device_id>/revogar/` |

Autenticação: todas as páginas protegidas usam o login central (`LOGIN_URL = '/login/'`). As rotas de recuperação são públicas e não criam sessão autenticada; não adicionar um login TPB separado.

## 6. Variáveis de ambiente e gestão de chaves

### Django / armazenamento

- `SECRET_KEY`: assinatura de sessão e `django.core.signing`;
- `DATABASE_URL`: PostgreSQL no deploy; SQLite local se omitida;
- `CREDENTIAL_ENCRYPTION_KEY`: segredo existente do `core` para credenciais de Telegram/WhatsApp;
- `TOKEN_ENCRYPTION_KEY`: chave Fernet exclusiva para tokens Meta;
- `TOTP_ENCRYPTION_KEY`: chave Fernet exclusiva para segredos TOTP; obrigatória para ativar o segundo fator e deve permanecer estável;
- `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `DEBUG`, `TIME_ZONE`: ambiente principal.

### E-mail de recuperação de acesso

- `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`;
- `EMAIL_USE_TLS` ou `EMAIL_USE_SSL` (não habilitar ambos);
- `EMAIL_TIMEOUT` e `DEFAULT_FROM_EMAIL`;
- `EMAIL_BACKEND` é console em desenvolvimento por padrão e SMTP fora de `DEBUG`, podendo ser sobrescrito por configuração explícita.

A recuperação por e-mail libera exclusivamente o bloqueio de tentativas. Ela não autentica o usuário nem substitui senha ou TOTP. O token enviado é de uso único, expira em 20 minutos e somente seu hash é persistido.

### Meta Ads

- `META_APP_ID`;
- `META_APP_SECRET`;
- `META_REDIRECT_URI`;
- `META_API_VERSION` (padrão entregue: `v25.0`);
- `META_SCOPES` (padrão: `ads_read,business_management,pages_show_list,pages_read_engagement,instagram_basic`);
- `META_APPSECRET_PROOF`.

A URI callback local é `http://127.0.0.1:8000/trafego-pago/auth/meta/callback/`. A URI de produção deve ser HTTPS e exatamente igual à cadastrada em Meta for Developers. OAuth e permissões são determinados pela Meta; um escopo solicitado não garante que o ativo esteja visível.

Gere a chave de tokens com:

```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Não derive `TOKEN_ENCRYPTION_KEY` da chave Django e não use a chave `CREDENTIAL_ENCRYPTION_KEY` por conveniência. Guarde a chave Fernet de maneira durável. Perder a chave impede descriptografar tokens já persistidos. Não registre tokens, secrets, `appsecret_proof` ou query strings OAuth em logs.

O `.env.example` contém placeholders. O `.env` nunca deve ser versionado. No Render, as variáveis de segredo são `sync: false` e devem ser configuradas no painel do serviço.

## 7. Dependências

O único arquivo de instalação do servidor é `requirements.txt` na pasta `aflmain/`. Ele agrega as dependências originais do projeto e as necessárias aos módulos integrados. A Issue 02 acrescenta `qrcode[pil] >=7.4,<9` para gerar QR Codes TOTP; são mantidos Requests `>=2.32,<3`, Cryptography `>=44,<47`, `dj-database-url >=2.3,<3` e Psycopg 3 para PostgreSQL. Não substitua pelo requirements do ZIP TPB (ele também declara Django e configurações de projeto próprias).

Desktop mantém o `desktop_app/requirements.txt` separado porque é um executável PySide6.

## 8. Banco e migrations

Migrations devem ser versionadas, nunca recriadas em produção manualmente.

- `core/`: migrations `0001` a `0013`; cadastro/perfil (`0010`), segurança/TOTP (`0011`), onboarding/tutoriais (`0012`) e proveniência/vínculos (`0013`);
- `ads_manager/0001_initial.py`: tabelas da conexão, contas e campanhas;
- `ads_manager/0002_adaccount_last_campaign_sync_at.py`: controle de sincronização por conta.
- `ltv/`: migrations `0001_initial.py` e `0002_seed_existing_users.py`.
- `cpa/`: migrations `0001_initial.py` e `0002_seed_existing_users.py`.
- `financeiro/`: migration `0001_initial.py`.

Em banco existente:

1. fazer backup;
2. atualizar código e dependências;
3. executar `python manage.py migrate`;
4. validar `python manage.py showmigrations`.

Não apagar o banco, não executar `flush` e não usar `--run-syncdb` como solução de falha de migration.

## 9. Reconstrução local (Windows PowerShell)

Na pasta `aflmain/`:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edite `.env`: defina `SECRET_KEY`, `CREDENTIAL_ENCRYPTION_KEY` e `TOKEN_ENCRYPTION_KEY`. Para ativar o 2FA, gere e defina `TOTP_ENCRYPTION_KEY` com uma chave Fernet exclusiva. Para envio real de recuperação, configure as variáveis SMTP (`EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, TLS/SSL e `DEFAULT_FROM_EMAIL`). Para conectar a Meta, prefira Configurações > APIs externas e cadastre a aplicação por usuário; `META_APP_ID`, `META_APP_SECRET` e `META_REDIRECT_URI` permanecem como fallback legado de servidor. Em seguida:

```powershell
python manage.py check
python manage.py migrate
python manage.py test core ads_manager ltv cpa financeiro
python manage.py runserver
```

Acesse `http://127.0.0.1:8000/`, entre/cadastre uma conta Scallora e abra **Avançado → Tráfego Pago**. Sem as credenciais Meta configuradas, o app principal deve continuar iniciando normalmente; apenas a ação OAuth mostrará a configuração ausente.

## 10. Deploy Render

O `render.yaml` preserva o serviço web e inclui as variáveis do Meta. O `build.sh` continua responsável por instalar dependências, coletar estáticos e aplicar migrations. No painel Render, defina `META_APP_ID`, `META_APP_SECRET`, `META_REDIRECT_URI`, `TOKEN_ENCRYPTION_KEY`, `TOTP_ENCRYPTION_KEY`, `DATABASE_URL`, `CSRF_TRUSTED_ORIGINS` e as variáveis SMTP (`EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS` ou `EMAIL_USE_SSL`, `EMAIL_TIMEOUT`, `DEFAULT_FROM_EMAIL`). Não habilite TLS e SSL simultaneamente. Cadastre a mesma URI HTTPS em Meta for Developers.

A atualização de campanhas é síncrona no request e usa timeout HTTP do cliente Meta. Não há worker Celery, scheduler ou sincronização em background nesta versão.

## 11. Testes de integridade

O executor oficial é o Django nativo (`TestCase`/`unittest`), já utilizado pelo repositório. Após qualquer alteração em modelo, rota, formulário ou integração, execute:

```bat
python manage.py check
python manage.py makemigrations --check --dry-run
run_tests.cmd all
```

As suítes existentes para Core, API Desktop, Magalu, TPB, LTV, CPA, ROI e parser Desktop estão catalogadas em `docs/TESTES.md`. O documento contém comandos isolados por módulo, o comando completo com rótulos explícitos (incluindo pacotes fora de `INSTALLED_APPS`), exemplos para executar um único caso e a matriz de rastreabilidade alteração → teste. `python manage.py test` sem rótulos realiza somente a descoberta padrão dos apps instalados. Para executar todas as suítes catalogadas em Windows sem usar o banco operacional, execute `run_tests.cmd all`; para um teste isolado, passe a classe, como `run_tests.cmd core.test_profile.ProfileTests`. Toda nova funcionalidade deve acrescentar um teste executável e atualizar essa matriz.

Em desenvolvimento (`DEBUG=True`), um usuário `is_staff=True` pode abrir `/desenvolvimento/testes/` e disparar as suítes pela interface. Cada execução é um processo Django separado que usa um arquivo SQLite temporário descartado ao final; a página não aceita nomes arbitrários de testes e não é exposta em produção. O CMD/PowerShell continua sendo o meio recomendado para automação contínua e integração contínua.

Os testes do TPB cobrem autenticação compartilhada, bloqueio de acesso a conta de outro usuário, criptografia e a presença da mesma campanha na Home, na visão geral TPB e na listagem de campanhas. Os outros módulos têm as coberturas específicas descritas em `docs/TESTES.md`; isso não significa cobertura exaustiva de todos os seus fluxos.

Um teste real de OAuth exige aplicativo Meta configurado, callback autorizado, conta de anúncios de teste e permissões concedidas. Testes locais não comprovam aprovação ou disponibilidade de permissões no ambiente externo da Meta.

## 12. Limites conhecidos que não devem ser ocultados

- Meta Ads é somente leitura. Não existem endpoints de escrita, alteração de orçamento ou publicação.
- Tokens expiram; a renovação automática não está implementada.
- Não existem webhooks nem sincronização agendada; o sincronismo ocorre ao acessar as telas.
- A visibilidade dos ativos e campanhas depende das permissões efetivas da Meta.
- A desconexão apaga conexão e dados locais associados; não revoga automaticamente a autorização no painel Meta.
- As métricas são Insights agregados dos últimos 30 dias e dependem do que a API retorna.

## 13. Checklist para futuras reconstruções

- [ ] Preservar `core`, `magalu_bot`, `desktop_app` e migrations existentes.
- [ ] Manter `ads_manager.apps.AdsManagerConfig` em `INSTALLED_APPS`.
- [ ] Manter `/trafego-pago/` antes/ao lado das rotas `core`, com namespace `ads_manager`.
- [ ] Manter `TOKEN_ENCRYPTION_KEY` independente e estável.
- [ ] Aplicar migrations `core` e `ads_manager` sem apagar dados.
- [ ] Não introduzir login ou banco separado para TPB.
- [ ] Manter a navegação Avançado → Tráfego Pago na sidebar global.
- [ ] Manter Home e TPB lendo a mesma tabela `Campaign` via `campaign_sync.py`.
- [ ] Executar `check`, `makemigrations --check` e testes.
- [ ] Validar OAuth com callback registrado, sem supor que permissões solicitadas estejam aprovadas.


## 14. LTV Manager — integração e reconstrução

### 14.1 Princípio arquitetural

`ltv/` é um aplicativo Django do próprio projeto principal. Não copiar novamente `config/`, `manage.py`, settings, WSGI/ASGI, autenticação, cadastro ou banco do ZIP independente. `aflmain/settings.py` registra `ltv.apps.LtvConfig`; `aflmain/urls.py` monta `ltv.urls` sob `/ltv/` com namespace `ltv`. O login é o login principal (`/login/`), e o logout é o endpoint principal (`/logout/`).

O módulo conserva sua navegação interna e sua identidade visual, mas usa uma sessão autenticada única. A tela do LTV oferece retorno explícito ao Workspace Scallora e atalhos ao TPB, CPA e ROI. A sidebar global expõe o LTV dentro do disclosure **Avançado**.

### 14.2 Integração da Home e fonte de dados

`core.views.home` chama `core.analytics.build_metrics_snapshot(request.user)` e passa o snapshot central ao template. O card de LTV usa `metrics_snapshot.metrics.ltv`, exibindo valor somente quando o estado é `available`; os totais e contagens de comissões/aquisições vêm de `domains.ltv`. `ltv.views.dashboard` continua usando `ltv.analytics.metrics.dashboard_metrics` para gráficos e análises do domínio. Não duplicar fórmulas ou manter cache divergente.

A função está em `ltv/analytics/metrics.py`. As métricas derivam de `Acquisition` e `Commission` filtradas pelo usuário autenticado. LTV médio é comissão aprovada e atribuída dividida pelo total de aquisições cadastradas, conforme a regra do módulo; o total aprovado inclui comissões aprovadas mesmo sem atribuição, enquanto `attributed_total` exclui as não atribuídas. Pendentes permanecem em indicador separado.

### 14.3 Namespace e URL map

Todas as rotas operacionais são prefixadas por `/ltv/` e namespaced. Usar `{% url 'ltv:...' %}`, `reverse('ltv:...')` ou `redirect('ltv:...')` para nomes do módulo. `logout`, `login` e `home` são rotas globais do ecossistema, não do namespace LTV.

| Nome | URL |
|---|---|
| `ltv:dashboard` | `/ltv/dashboard/` |
| `cpa:dashboard` | `/cpa/` |
| `cpa:api_metrics` | `/cpa/api/v1/metrics/` |
| `roi:dashboard` | `/roi/` |
| `ltv:analysis` | `/ltv/analises/` |
| `ltv:cohorts` | `/ltv/coortes/` |
| `ltv:acquisition_list` | `/ltv/aquisicoes/` |
| `ltv:commission_list` | `/ltv/comissoes/` |
| `ltv:marketplaces` | `/ltv/marketplaces/` |
| `ltv:products` | `/ltv/produtos/` |
| `ltv:campaigns` | `/ltv/campanhas/` |
| `ltv:channels` | `/ltv/canais/` |
| `ltv:import` | `/ltv/importacoes/` |
| `ltv:automation` | `/ltv/automacoes/` |
| `ltv:reports` | `/ltv/relatorios/` |
| `ltv:export_commissions` | `/ltv/relatorios/exportar-comissoes/` |
| `ltv:chart_data` | `/ltv/api/graficos/` |

### 14.4 Identidade de usuário e defaults

Não registrar urls independentes de login/cadastro do LTV. O usuário já autenticado no Scallora é a identidade para o módulo. `login_required` usa `LOGIN_URL` principal. `OwnedModel` vincula registros a `AUTH_USER_MODEL`; formulários filtram relações por `user`; views de edição e exclusão fazem lookup simultâneo por ID e `request.user`.

Novos usuários recebem settings de automação e dimensões padrão pelo `ltv/signals.py`. Usuários que já existiam antes da integração recebem defaults pela migration `0002_seed_existing_users.py`. Essa migration precisa permanecer versionada e idempotente (`get_or_create`). Ela não deve excluir ou sobrescrever dimensões personalizadas.

### 14.5 Migrations, estáticos e build

- `ltv/migrations/0001_initial.py`: modelos e índices/constraints.
- `ltv/migrations/0002_seed_existing_users.py`: configuração e dimensões padrão para usuários existentes.
- `ltv/templates/ltv/`: templates de tela; base em `ltv/templates/ltv/base.html`.
- `ltv/static/ltv/css/` e `ltv/static/ltv/js/`: ativos exclusivos do app, referenciados com prefixo `ltv/`.
- `requirements.txt`, `.env`, `manage.py`, `build.sh`, `render.yaml` e configurações Django são exclusivamente os do projeto principal.

O build atual já executa `collectstatic` e `migrate`; não criar um segundo serviço para o módulo. As dependências requeridas já existem no `requirements.txt` principal (`openpyxl`, `dj-database-url`, `psycopg`, `whitenoise` etc.). A variável opcional `AUTOMATION_INTERVAL_SECONDS` define a frequência padrão de verificação do comando de automação (padrão `900` segundos) e consta em `.env.example`.

### 14.6 Automação

Comando compartilhado do projeto:

```powershell
python manage.py run_automations --once
python manage.py run_automations --loop --interval 900
```

O `--loop` deve ser executado em processo dedicado/monitorado; o web worker não o inicia automaticamente. O comando seleciona apenas usuários com `ltv_automation_settings.enabled=True`, respeita o intervalo individual, cria/atualiza snapshot diário e registra `AutomationRun`. A rotina não faz sincronização externa de marketplace.

### 14.7 Validação obrigatória

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test core ads_manager ltv cpa financeiro
```

Os testes de integração precisam confirmar que (a) visitante não autenticado é encaminhado para o login principal; (b) a navegação Avançado mantém LTV e TPB distintos; (c) um usuário não lê aquisições/comissões de outro; (d) métricas da Home e de `/ltv/dashboard/` são idênticas para o mesmo usuário; (e) assets estão sob `/static/ltv/`; (f) a importação continua transacional/idempotente.

### 14.8 Limites não negociáveis

Não anunciar conectores de marketplaces como ativos: a entrega contém apenas o contrato-base e importação CSV/XLSX. Não afirmar que a manutenção analítica coleta pedidos automaticamente. A projeção é experimental e depende de tamanho/maturidade de amostra. Não remover registros financeiros fisicamente quando a regra do módulo define marcação como `reversed` e preservação do histórico.


## 15. CPA Manager — reconstrução integrada

`cpa/` é app Django no projeto principal; `cpa.apps.CpaConfig` em `INSTALLED_APPS`, URL prefix `/cpa/`, namespace `cpa`. Não copiar settings, banco, login ou cadastro do ZIP independente. O app usa autenticação principal, modelos por usuário, templates `cpa/templates/cpa/`, assets `cpa/static/cpa/`. `0002_seed_existing_users` cria defaults de platform/channel para usuários existentes em lotes idempotentes; o signal usa `bulk_create` para novos usuários. API: `/cpa/api/v1/metrics/` com sessão/Bearer token. A Home chama `core.analytics.build_metrics_snapshot`, que consulta `build_dashboard_data(include_details=False)` e usa seus valores/estados para os cards; a tela CPA agrega por dia/campanha no banco. Testes: `python manage.py test cpa core.test_advanced_tools core.test_metrics`. Documentação completa: `cpa/README.md` e `cpa/docs/BIBLIA_RECONSTRUCAO.md`.

## 16. ROI Manager — reconstrução integrada

`financeiro/` é o app ROI, com namespace `/roi/` e `roi:`. Usa sessão, usuário e banco do ecossistema. O schema está em `financeiro/migrations/0001_initial.py`; dimensões são criadas idempotentemente por `ensure_user_defaults`. Templates `financeiro/templates/roi/`, assets `financeiro/static/roi/`. O dashboard usa `financeiro.services.indicadores.dashboard_metrics`; a Home chama a fachada `core.analytics.build_metrics_snapshot`, que expõe os indicadores ROI com estados de cobertura. `ROI_INBOX_DIR` configura pasta base de importações locais; comando `python manage.py executar_automacoes [--loop --interval 900]` roda fora do web worker. Testes: `python manage.py test financeiro core.test_advanced_tools core.test_metrics`. Documentação: `financeiro/README.md` e `financeiro/BIBLIA_RECONSTRUCAO.md`.

## 17. Rotas avançadas integradas

Guia consolidado: `docs/INTEGRACAO_FERRAMENTAS_AVANCADAS.md`.


| Ferramenta | Namespace | URL inicial |
|---|---|---|
| Tráfego Pago (TPB) | `ads_manager:` | `/trafego-pago/` |
| LTV Manager | `ltv:` | `/ltv/dashboard/` |
| CPA Manager | `cpa:` | `/cpa/` |
| ROI Manager | `roi:` | `/roi/` |

Os quatro módulos aparecem no disclosure global **Avançado**. As interfaces internas de CPA, LTV e ROI oferecem atalhos entre as ferramentas e retorno ao Workspace. Não adicionar login, cadastro, banco, `manage.py`, servidor ou deploy por módulo.

## 18. Fronteiras entre CPA, ROI e LTV

CPA, ROI e LTV partilham usuário, sessão, banco e processo Django, mas não compartilham automaticamente eventos financeiros. CPA registra campanhas/gastos/cliques/conversões; ROI registra despesas e comissões agregadas para resultado operacional; LTV registra aquisições e comissões com regras de atribuição/lifetime value. Não tratar conversão como comissão ou receita; não copiar linha entre apps sem conciliação e identificadores estáveis. A Home consulta `core.analytics.build_metrics_snapshot`, que chama os agregadores de cada domínio, expõe status/fórmulas/escopos e não persiste snapshots paralelos.


## 19. Conta, autenticação e perfil — Issue 01 do roadmap

### 19.1 Identidade e autenticação compartilhadas

- O usuário continua sendo o modelo nativo `auth.User`; todos os módulos do ecossistema usam a mesma sessão e o mesmo banco. Não criar autenticação separada para TPB, LTV, CPA, ROI, Magalu ou Desktop.
- O fluxo de cadastro normaliza o e-mail para minúsculas e o utiliza como `username` de login. O identificador `username` possui unicidade no banco do Django; o fluxo de formulário também verifica e-mail duplicado sem diferenciar maiúsculas/minúsculas.
- Novas senhas são gravadas pelo `BCryptSHA256PasswordHasher`, com a dependência `bcrypt`. `PBKDF2PasswordHasher` e `PBKDF2SHA1PasswordHasher` permanecem disponíveis para validar hashes anteriores; não se deve apagar usuários nem resetar senhas na migração. O Django pode atualizar o hash após autenticação bem-sucedida.
- A política configurada exige pelo menos 8 caracteres, um número e um caractere especial. A validação ocorre no servidor; atributos HTML no formulário não são a segurança principal.
- “Lembrar de mim” controla a duração da sessão por 14 dias. A senha não é persistida em cookie, localStorage ou texto puro. Sem a opção, a sessão expira ao fechar o navegador.
- O `next` de login é validado para impedir redirecionamento para domínio externo.

### 19.2 Perfil e dados mantidos

`PerfilUsuario` permanece ligado por `OneToOneField` ao usuário. A migration `core/0010_perfil_usuario_dados_conta.py` acrescenta data de nascimento, telefone, foto, metas mensais de investimento/retorno, lista de plataformas de interesse e nicho. País, estado, cidade e fuso horário existentes foram preservados. O nome e e-mail continuam nos campos do modelo `auth.User`; quando o e-mail muda, `username` é atualizado junto para manter o login por e-mail consistente.

A página `/perfil/` permite editar os dados pessoais e preferências. Uploads são guardados em `MEDIA_ROOT/perfis/`, servidos em desenvolvimento por `/media/`, e a pasta local `media/` não deve ser versionada. A exclusão da conta agenda a remoção do arquivo da foto somente depois do commit da transação. A foto passa pela validação de imagem do Django/Pillow e possui limite de 5 MB. **O `render.yaml` atual não configura disco persistente nem armazenamento de mídia externo**; antes de depender de fotos em produção, configure armazenamento persistente/externo e sua URL pública. Plataformas selecionadas indicam preferência do usuário; não significam que a integração esteja conectada ou disponível.

### 19.3 Exclusão e cascata

A exclusão ocorre somente por POST em `/perfil/excluir/`, exige senha atual e a confirmação literal `EXCLUIR`. O serviço `core/account_deletion.py` remove primeiro registros transacionais de CPA e ROI que referenciam campanhas, produtos ou dimensões protegidas por `on_delete=PROTECT`, depois os produtos ROI que protegem o marketplace; em seguida, a exclusão do usuário aplica os `CASCADE` declarados nos módulos Core, TPB, LTV, CPA e ROI. Relações `SET_NULL`, como `ltv.AttributionHistory.changed_by`, podem preservar o evento histórico sem manter referência ao usuário. A operação não apaga contas externas nem chama endpoints externos para revogar autorizações junto a marketplaces ou plataformas de anúncios.

### 19.4 Testes obrigatórios da conta

As funcionalidades acima possuem classes de teste separadas: `core.test_authentication.RegistrationTests`, `core.test_authentication.LoginTests`, `core.test_profile.ProfileTests` e `core.test_profile.AccountDeletionTests`. Execute cada classe isoladamente pelo CMD/PowerShell, conforme `docs/TESTES.md`, ou escolha a funcionalidade correspondente na página `/desenvolvimento/testes/` (somente staff e `DEBUG=True`). O painel também possui testes de permissão e de isolamento do executor em `core.test_testing_portal` e `core.test_test_runner`.

## 20. Segurança, TOTP e bloqueio de tentativas — Issue 02

A Issue 02 estende a autenticação existente; não cria usuário, sessão, backend ou banco paralelo. O modelo continua `auth.User`, e as rotas web/desktop usam a mesma política de bloqueio persistida.

### 20.1 TOTP e segredo criptografado

- `core/security.py` implementa TOTP SHA-1, seis dígitos, período de 30 segundos e janela de tolerância de um passo, compatível com RFC 6238 e aplicativos autenticadores padrão. O QR Code expõe URI `otpauth://totp/` e é renderizado no perfil de segurança.
- A ativação só ocorre depois de senha atual, geração de segredo individual e confirmação de um código válido. A configuração pendente expira em 10 minutos.
- O segredo é armazenado apenas cifrado com Fernet em `AccountSecuritySettings.totp_secret_encrypted`. Use `TOTP_ENCRYPTION_KEY`, distinta de `SECRET_KEY`, `CREDENTIAL_ENCRYPTION_KEY` e `TOKEN_ENCRYPTION_KEY`. Não perca nem troque esta chave sem plano de rotação: sem ela, os segredos TOTP existentes não podem ser descriptografados e a verificação falha fechada.
- O último contador TOTP aceito é persistido com transação e `select_for_update`; o mesmo passo temporal não pode ser reutilizado para autenticar novamente. Códigos são verificados no servidor, nunca registrados em log/evento.

Gere uma chave Fernet com `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` e configure-a no `.env`/ambiente do deploy antes de habilitar TOTP.

### 20.2 Dispositivos confiáveis

`TrustedDevice` registra usuário, tipo (navegador/desktop), nome, datas de uso/expiração e revogação. No navegador, o cookie `scallora_trusted_device` contém token aleatório `HttpOnly`, `SameSite=Lax` e `Secure` em HTTPS; o banco recebe somente o SHA-256 do token. O prazo padrão é 30 dias. O usuário pode revogar qualquer dispositivo próprio na rota `/perfil/seguranca/`.

O aplicativo desktop solicita TOTP quando a conta está protegida e a instalação ainda não possui token. O token Bearer assinado é guardado pelo `keyring` e vinculado a um `TrustedDevice` `DESKTOP`; o banco guarda o hash do token e a API verifica estado, proprietário, expiração, revogação e versão de segurança a cada requisição. Revogar no perfil invalida o token imediatamente no servidor.

### 20.3 Proteção contra brute force e recuperação

- `LoginThrottle` armazena o digest HMAC do identificador/usuário, número de falhas e horário do bloqueio no banco compartilhado. Não depende de memória local do worker; cinco falhas consecutivas bloqueiam por dez minutos. A expiração reinicia o contador. Login web, desafio TOTP e API desktop usam o mesmo registro.
- `AccountRecoveryToken` guarda somente SHA-256 do token aleatório, expira em 20 minutos e é de uso único. Reenvio é limitado a um por 60 segundos. `SecurityEvent` guarda apenas tipo e data, sem senha, TOTP, token bruto ou identificador submetido no formulário.
- Recuperação por e-mail remove apenas o bloqueio; não autentica, não troca senha e não ignora TOTP. O próximo login continua exigindo senha e segundo fator aplicável. Respostas do formulário não revelam se uma conta existe.
- Em desenvolvimento, o backend de e-mail padrão é o console. Em produção, configure SMTP por `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`/`EMAIL_USE_SSL` e `DEFAULT_FROM_EMAIL`. Nunca coloque credenciais SMTP no repositório.

### 20.4 Rotas e testes

- `/login/segundo-fator/`: desafio TOTP da sessão pendente.
- `/login/recuperar/` e `/login/recuperar/<uidb64>/<token>/`: solicitar e confirmar liberação do bloqueio.
- `/perfil/seguranca/`: ativar/desativar TOTP, listar e revogar dispositivos, consultar histórico.
- `/api/desktop/login/`: exige `totp_code` quando TOTP está ativo; a API sinaliza o desafio com `codigo=two_factor_required`.
- Testes: `core.test_security` e `core.test_desktop_api`; execução completa via `run_tests.cmd all`. Ver `docs/TESTES.md`.

**Commit obrigatório após revisão e testes:** `feat(security): adicionar TOTP e proteção contra brute force`. Não considerar a Issue 02 concluída até `python manage.py check`, `python manage.py makemigrations --check --dry-run`, migrations em banco de teste e a matriz de testes desta issue passarem.


## 21. Metas, preferências e onboarding — Issue 03

### 21.1 Fonte de dados

As metas e preferências continuam centralizadas em `core.PerfilUsuario`, relacionado por `OneToOneField` ao `auth.User`. Os campos `meta_investimento_mensal`, `meta_retorno_mensal`, `plataformas_divulgacao` e `nicho` já existiam desde a Issue 01; a Issue 03 reutiliza esses campos e não cria uma segunda tabela de preferências. `/perfil/` permanece como tela de edição posterior.

A Issue 03 acrescenta os estados:

- `onboarding_preferences_completed`: indica que o formulário inicial foi salvo;
- `onboarding_completed`: indica que a pergunta de experiência foi respondida e o onboarding terminou;
- `affiliate_market_experience`: `True` para usuário experiente, `False` para iniciante e `NULL` enquanto não há resposta (ou para perfis legados).

Na migration `core/0012_user_onboarding_and_tutorials.py`, os valores padrão de conclusão são `True` para perfis existentes e para novos registros criados fora do fluxo de cadastro. O cadastro da aplicação define ambos como `False` explicitamente. Isso evita interromper usuários existentes e não altera suas metas ou preferências já gravadas.

### 21.2 Fluxo

- Cadastro cria usuário e `PerfilUsuario` em uma transação, autentica o usuário e redireciona para `/onboarding/`.
- A primeira etapa permite salvar investimento mensal, retorno esperado, plataformas selecionadas e nicho. Os campos podem ficar vazios; valores negativos e plataformas fora das opções cadastradas são rejeitados no servidor.
- Depois de salvar, a página apresenta o modal perguntando se o usuário já tem experiência no mercado de afiliados.
- A resposta é persistida e marca `onboarding_completed=True`. A Home redireciona para `/onboarding/` enquanto esse estado estiver pendente, inclusive no retorno ao painel depois de novo login. As preferências ficam disponíveis centralmente por `request.user.perfil_local` para consumo futuro; a aplicação de pesos/filtros ao sistema de recomendações pertence à Issue 11, que define a personalização do catálogo.
- Depois da resposta, o sistema redireciona para o vídeo configurado da categoria correspondente. Se o tutorial estiver ausente, inativo ou sem URL, o onboarding é concluído e o usuário recebe um aviso para continuar ao painel; não é inventado um destino.

### 21.3 Configuração de tutoriais

`core.OnboardingTutorial` mantém no banco uma configuração por nível (`BEGINNER` ou `EXPERIENCED`), com título, URL e estado ativo. A migration cria os dois registros-base, desativados e sem URL. Um usuário staff deve abrir **Django Admin → Tutoriais de onboarding**, configurar URLs HTTP/HTTPS válidas, testar os destinos e ativar cada registro. A alteração dos vídeos futuros não exige mudança de código ou nova migration.

A especificação/ZIP de origem não forneceu URLs de vídeos; por isso, nenhum endereço de YouTube ou outro provedor foi presumido nesta entrega. Sem configuração ativa, a aplicação informa que o vídeo ainda não está disponível, sem afirmar que abriu ou enviou um tutorial.

### 21.4 Testes e rastreabilidade

A suíte `core.test_onboarding` cobre autenticação da rota, persistência das quatro preferências, validação de valores/plataformas, modal após a etapa inicial, redirecionamentos para tutoriais configurados, ausência de tutorial, conclusão única, acesso Home enquanto pendente, edição posterior em Perfil, isolamento entre usuários e compatibilidade de perfis legados. Ela está incluída em `run_tests.cmd all` e no painel local de testes (`onboarding`). Ver `docs/TESTES.md`.

**Commit previsto após revisão e validação:** `feat(profile): adicionar metas, preferências e onboarding`. A implementação dos campos de meta continua atribuída à Issue 01; a Issue 03 implementa a jornada inicial e o roteamento de tutoriais sobre esses campos. Não marcar a issue como concluída enquanto `manage.py check`, `makemigrations --check --dry-run`, migration em banco de teste e testes Django não passarem.

## 22. Modelo canônico de dados e proveniência — Issue 04

### 22.1 Princípio arquitetural

A camada canônica acrescentada nesta issue é transversal: registra proveniência, identidade de origem, qualidade e vínculos comprovados, sem substituir os modelos dos apps de negócio. `core.DataProvenance` e `core.DataRelationship` usam referências genéricas (`ContentType` + `object_id`) para apontar ao registro original. Cada módulo permanece responsável por sua entidade e regras.

A auditoria confirmou que CPA, ROI e LTV mantêm domínios distintos. `cpa.PerformanceRecord` armazena desempenho agregado por campanha/data (gasto, cliques e conversões); não há eventos individuais universais de clique/visitante/conversão/venda. `core.Produto.vendas_count` também é um contador agregado e `financeiro.Commission.sale_value` é um campo da comissão, não uma tabela de vendas. Não criar eventos ou vínculos por nome, data, valor ou semelhança de payload.

### 22.2 Serviços e garantias

- `core/data_provenance.py`: resolução explícita de proprietário, geração SHA-256 de chave estável, hash do payload, registro idempotente de proveniência, consulta por ID/chave exata, marcação de duplicidade, criação de relações com evidência e consultas/contagens escopadas ao usuário.
- `core.DataProvenance`: fonte, plataforma, tipo da entidade, referência genérica, ID externo, chave de deduplicação, lote, referência de origem, hash do payload e qualidade (`imported`, `confirmed`, `pending`, `invalid`, `duplicate`). Unicidade é por usuário/fonte/plataforma/entidade/identidade.
- `core.DataRelationship`: origem/destino genéricos, tipo, método de correspondência e evidência obrigatória. Ambos os registros precisam existir e pertencer ao mesmo usuário; autorrelacionamento e aresta duplicada são bloqueados.
- `core/data_provenance_signals.py`: remove a proveniência e relações genéricas quando o próprio registro é apagado, evitando referências órfãs. O registro de negócio continua sob responsabilidade do módulo original.
- `core/apps.py` (`CoreConfig.ready`) registra os signals; `INSTALLED_APPS` aponta para `core.apps.CoreConfig`.
- O Admin exibe as estruturas de proveniência e vínculos em modo somente leitura.

### 22.3 Fluxos instrumentados

| Fluxo | Registro rastreado | Evidência de identidade ou relação |
|---|---|---|
| Catálogo Magalu | `core.Produto` e `core.Afiliado` | URL do produto; FK `Afiliado.produto_id` |
| Desktop | Produto e link afiliado persistidos pela API desktop | URL do produto; FK do Afiliado |
| Meta Ads | `ads_manager.AdAccount` e `Campaign` | IDs externos retornados pela API; FK `Campaign.ad_account_id` |
| CPA CSV/XLSX | `cpa.PerformanceRecord` agregado | ID externo se informado; FK `PerformanceRecord.campaign_id` |
| LTV CSV/XLSX | `ltv.Commission` e, se já resolvida, sua `Acquisition` | referência externa exata que preenche `acquisition_id` |
| ROI automático/manual | `financeiro.Expense` e `financeiro.Commission` | hash de arquivo + linha, ou pedido/transação quando informado |

A lista de lacunas, campos e política de retenção está em `docs/MODELO_CANONICO_DADOS.md`.

### 22.4 Migration, compatibilidade e validação

A migration `core/0013_data_provenance_and_relationships.py` é aditiva e não faz backfill presumido. Registros antigos continuam com os valores e IDs originais; apenas novos registros/fluxos instrumentados ganham proveniência quando a origem oferece identificação suficiente. A consulta de proveniência não substitui a consulta dos modelos originais nem altera métricas dos dashboards.

**Atenção de marca/implantação:** o nome do pacote do projeto no ZIP é `Scallora/`, o nome visível é Scallora e o serviço do `render.yaml` passa a se chamar `scallora`. A renomeação do serviço existente no painel do provedor precisa ser confirmada manualmente; alterar o YAML não renomeia automaticamente um recurso externo já provisionado. A mudança do salt de assinatura desktop invalida tokens desktop antigos; a nova instalação usa novo namespace do Gerenciador de Credenciais/QSettings e novo diretório `%LOCALAPPDATA%\Scallora`, sem migração automática de credenciais/perfil local. Consulte `docs/RENOMEACAO_SCALLORA.md`.

**Validação local informada após o Commit 4:** `showmigrations` mostrou `core.0011`, `core.0012` e `core.0013` aplicadas (`[X]`), e `python manage.py check` retornou `System check identified no issues (0 silenced)`. Isso não substitui a suíte completa de testes. Nesta preparação do Commit 5, Django não está instalado no ambiente; os testes e migrations novos da Central ainda não foram executados.



## 23. Central de Integrações — Issue 05

### 23.1 Aplicação e rotas

- App Django: `integrations` (`integrations.apps.IntegrationsConfig`) em `INSTALLED_APPS`.
- Rota base: `/integracoes/` (`integrations:dashboard`), incluída em `aflmain/urls.py`. Todas as operações exigem login; alterações são POST + CSRF. Os objetos são escopados a `request.user`.
- Admin: `MarketplaceConnection`, `IntegrationSyncRun`, `AffiliateLinkAction`, `MarketplaceRecord` em modo de auditoria; `IntegrationTutorial` editável por equipe staff. Campos secretos de conexão são excluídos da edição/renderização do Admin.

### 23.2 Modelos e migrations

`integrations/migrations/0001_initial.py` cria conexão, execuções, estados de link e snapshots externos; depende de `core.0013_data_provenance_and_relationships`. `0002_integration_tutorials.py` cria o catálogo e semeia os tutoriais por marketplace. Rodar `python manage.py migrate` após backup. Não alterar migrations já aplicadas; mudanças posteriores exigem nova migration.

- `MarketplaceConnection`: múltiplas contas por usuário/provedor, status (`not_connected`, `pending`, `connected`, `reauth_required`, `error`, `revoked`), conta/escopos/expiração e metadados. `credentials_ciphertext`, `access_token_ciphertext` e `refresh_token_ciphertext` usam Fernet com chave derivada por HMAC de `CREDENTIAL_ENCRYPTION_KEY`, `user_id` e namespace do registro. Os antigos `EncryptedTextField` ficam para leitura de compatibilidade. A tela é `/integracoes/configuracoes/`.
- `IntegrationSyncRun`: início, fim, duração, origem/ação/estado, contagens, idempotency key, checkpoint, resumo e mensagem de erro sanitizada.
- `AffiliateLinkAction`: estados separados para produto, elegibilidade, solicitação e link. `core.Afiliado.status='OK'` só é gravado pelo fluxo Amazon após resposta GetItems e validação de host/tag.
- `MarketplaceRecord`: dados externos sanitizados com ID estável, status, valor/moeda e data. Pedido Magalu seller não é comissão, venda de afiliado ou evento individual.
- `IntegrationTutorial`: tutorial e aviso por provedor; pode ser atualizado no Admin sem alterar código.

### 23.3 Fluxos externos

- **Magalu:** credenciais por conta em Configurações > APIs externas (`Client ID`, `Client Secret`, `Redirect URI`, escopos); variáveis `MAGALU_*` no `.env` continuam fallback legado. OAuth ID Magalu Authorization Code; `choose_tenants=true`; refresh token renovável. A sincronização manual consulta `GET /seller/v1/orders`, pagina por `_limit`, `_offset` e `_sort`, tem timeout/retries, sanitiza resposta, usa `code` como ID externo e checkpoint por offset. O parser aceita o formato documentado `amounts.total`, `amounts.normalizer` e `amounts.currency` no mesmo objeto (e uma forma aninhada tolerada). Isso sincroniza pedidos **de seller**, nunca comissões de afiliado. Homologação real: **NÃO TESTADA, EXIGE API**.
- **Mercado Livre:** credenciais por conta em Configurações > APIs externas (`Client ID`, `Client Secret`, `Redirect URI`); variáveis `MERCADOLIVRE_*` no `.env` continuam fallback legado. OAuth Authorization Code e `/users/me`; cada renovação persiste o novo refresh token rotativo. Não importar comissões nem gerar link neste adaptador. O tutorial direciona ao Gerador de Links/Barra de Afiliados oficial para criação manual; não há registro automático do link gerado. Homologação OAuth real: **NÃO TESTADA, EXIGE API**.
- **Amazon:** formulário de Credential ID/Secret + Partner Tag; LwA token com `creatorsapi::default`; consulta Creators API `GetItems` por ASIN identificável na URL. A validação requer HTTPS, domínio Amazon Brasil e `tag` exatamente igual ao Partner Tag. O link volta do provedor; a aplicação não monta URL por concatenação. Token LwA não comprova acesso `GetItems` nem a elegibilidade da conta. Homologação real: **NÃO TESTADA, EXIGE API**.
- **Shopee:** sem fluxo de API/OAuth implementado. O tutorial inclui a geração manual de links pelo Portal/App de Afiliados e Link de Conversão, conforme Central de Ajuda oficial; histórico continua por modelo Scallora. Não inserir senha, cookies ou tokens de sessão.

As referências oficiais e os avisos por plataforma constam em `IntegrationTutorial` e na página. Não concluir que um escopo existe em uma conta até validar a autorização real.

### 23.4 Importação histórica

Modelo baixável: `integrations/static/integrations/modelo_importacao_historica.csv`. Tipos: CSV e XLSX, arquivo até 10 MB, até 2.000 linhas. É obrigatório `external_id` estável em cada comissão e `currency=BRL`. A prévia mostra linhas e erros antes da confirmação. A execução é idempotente por usuário/provedor/hash do arquivo, e o importador LTV atualiza por fonte/ID externo; a transação financeira só é confirmada após usuário confirmar uma prévia sem erros. `ltv.Commission` não armazena moeda, portanto USD/EUR/outra moeda são rejeitados, não convertidos. Arquivos nativos por provedor não foram validados: normalize para o modelo Scallora até que exista adaptador versionado.

### 23.5 Segurança/retentativa/continuidade

- Nunca registrar valor de segredo, token, resposta bruta de API ou payload com dados pessoais. Erros são normalizados antes de persistir na execução.
- Timeout de conexão/leitura limitado, com até três tentativas em erros transitórios de rede/429/5xx; `Retry-After` respeitado até oito segundos. Isto não substitui rate-limit distribuído nem worker/fila.
- A sync Magalu é iniciada pelo usuário e registra checkpoint por offset. Falha interrompe a execução sem apagar registros existentes; reexecução é idempotente por conexão/tipo/ID externo e hash sanitizado.
- Remoção na tela apaga as credenciais locais e define `revoked`; não revoga automaticamente o consentimento/token no portal externo. O usuário deve revogar no painel do marketplace quando disponível.
- Não há webhooks nem RNF010 realtime nesta issue. Não há processo assíncrono/worker automático.

### 23.6 Regras de vínculo e verdade financeira

- Não converter os pedidos Magalu de seller em `ltv.Commission`, `financeiro.Commission` ou `core.Produto.vendas_count`. Não há evidência de comissão afiliada.
- Não unir CPA/ROI/LTV por nome, data, valor ou semelhança. A relação Amazon usa o ASIN exato retornado pela Creators API e a FK do produto/link; conflitos de identidade são preservados, nunca reatribuídos.
- Não criar eventos de visitante, clique, conversão ou venda a partir de agregados CPA ou contadores.
- Não somar comissão e valor de venda. Moeda, estados de estorno e composição do lucro líquido pertencem à Issue 06/DEC-02.

### 23.7 Configuração e atualização

1. Faça backup do banco e do `.env`.
2. Instale dependências: `python -m pip install -r requirements.txt`.
3. Gere e guarde `CREDENTIAL_ENCRYPTION_KEY` de forma segura (não reutilizar `SECRET_KEY`, `TOTP_ENCRYPTION_KEY` ou `TOKEN_ENCRYPTION_KEY` sem decisão de segurança). Não trocar depois de armazenar tokens sem um plano de recriptografia.
4. Configure os IDs/segredos/redirects conforme `.env.example`; a Redirect URI no provedor deve coincidir exatamente com o valor configurado.
5. Execute `python manage.py check`, `python manage.py makemigrations --check --dry-run`, `python manage.py migrate --plan`, `python manage.py migrate` e `run_tests.cmd all`.
6. Só então conecte uma conta de teste autorizada; confirme escopos, endpoint, paginação, formato de retorno, limite, falhas e refresh. Registre evidência sanitizada; não coloque tokens na documentação.

### 23.8 Testes e estado de homologação

`integrations.tests` contém casos com mocks: login/escopo do dashboard, catálogo de capabilities, validação de URL Amazon, importação BRL/ID externo e reimportação idempotente, armazenamento cifrado, sync Magalu com payload simulado e separação entre pedido seller e comissão. `desktop_app.tests.test_ml_output` tem três testes de parser decimal/centavos. Nesta preparação, `compileall` passou e os três testes `unittest` do Desktop passaram. Os testes Django e migrations **não foram executados** por ausência de Django neste ambiente. APIs externas **NÃO TESTADAS, EXIGEM API/credenciais autorizadas**.

**Commit previsto:** `feat(integrations): centralizar conexões e sincronizações`. O ZIP não contém `.git`; não foi criado commit real.


## 24. Serviço central de métricas e fórmulas — Issue 06

### 24.1 Arquivos e fronteiras

- `core/metrics.py`: helpers independentes de ORM (`as_decimal`, `quantize_decimal`, `safe_ratio`, `percentage`, `roi_percentage`) e catálogo `METRIC_DEFINITIONS`. Usa `Decimal` e `ROUND_HALF_UP`; razões têm duas casas por padrão.
- `core/analytics.py`: fachada `build_metrics_snapshot(user, ...)`, que chama agregadores oficiais e retorna `domains`, `metrics`, `definitions` e `scopes`. A Home a consome em `core.views.home`; não criar cálculos paralelos em view/template.
- `cpa/analytics.py`: agregação SQL dos totais CPA, CPC, CPA, cliques, conversões, impressões, CTR e taxa auxiliar conversões/cliques. A série é agrupada no banco.
- `financeiro/services/indicadores.py` e `financeiro/services/roi.py`: totais financeiros ROI e fórmula já usada no módulo; os indicadores informam contagens, filtro de nicho e os estados `profit_status`/`roi_status`, sem expor resultado/ROI como disponível quando falta comissão aprovada ou despesa.
- `ltv/analytics/metrics.py`: LTV observado, dimensões e coortes; filtros de marketplace/produto/campanha/canal/nicho; expõe `attributed_count` para distinguir aquisição sem comissão atribuída.

### 24.2 Status das métricas

| Status | Significado | Regra |
|---|---|---|
| `available` | há fonte suficiente e cálculo definido | valor pode ser mostrado |
| `no_data` | não há linha de origem no recorte | valor é `None`, não zero presumido |
| `undefined` | há origem, mas o denominador é zero | valor é `None`; não dividir |
| `insufficient_data` | há alguma origem, mas falta cobertura, identidade, campo ou regra | valor é `None`; explicar o motivo |

### 24.3 Métricas disponíveis e restrições

- CPA: CPC = gasto / cliques; CPA = gasto / conversões; CTR = cliques / impressões × 100; conversões por clique = conversões / cliques × 100. CPC/CPA usam razão entre somas. CTR só é disponível quando todos os registros do recorte têm impressões.
- Cliques totais: soma dos `PerformanceRecord.clicks` no escopo do CPA. Não equivale a visitantes únicos.
- Investimento: soma de `financeiro.Expense` no escopo do ROI. Não soma o gasto agregado do CPA automaticamente.
- ROI local: usa o resultado já adotado no ROI Manager — comissão aprovada menos despesas, dividido pelo investimento. A fachada exige ao menos uma comissão aprovada e uma despesa no recorte para considerar os dados completos. Não declarar o resultado como lucro líquido global antes da `DEC-02`.
- LTV médio: comissões aprovadas atribuídas divididas pelo número de aquisições do escopo LTV. Comissão pendente ou aprovada sem aquisição não entra no numerador. Sem comissões aprovadas atribuídas, a fachada informa `insufficient_data`, não LTV zero.
- Faturamento bruto informado e ticket médio: usam `financeiro.Commission.sale_value` apenas se todas as comissões aprovadas no recorte tiverem `order_id` homogêneo ou `transaction_id` homogêneo e `sale_value`. É um subconjunto do ROI Manager, não faturamento universal da plataforma.
- Vendas identificadas: contagem de linhas de comissão que satisfazem a regra de identidade homogênea. Não contar `core.Produto.vendas_count` como evento individual ou somá-lo com pedidos externos.
- Links ativos: contagem de `core.Afiliado` com `status='OK'` e URL não vazia; não prova venda, clique ou comissão.
- Checkout, conversão por visitante e taxa de reembolso ficam `insufficient_data`: não existe evento universal de checkout/visitante e a planilha não escolhe se reembolso é taxa por quantidade ou por valor.

### 24.4 Escopos, moeda e tempo

- CPA: últimos 30 dias por padrão; filtros disponíveis por datas, plataforma e canal. O modelo não possui chave de marketplace/produto/nicho própria.
- ROI: histórico completo por padrão; permite período, marketplace, campanha, produto e nicho do cadastro de produto financeiro.
- LTV: histórico completo por padrão; filtros de marketplace, campanha, produto, canal e categoria/nicho do produto LTV.
- Essas dimensões pertencem a taxonomias diferentes. Não aplicar um filtro de nicho CPA por aproximação nem presumir que `core.Produto.categoria`, `financeiro.Product.category` e `ltv.Product.category` são iguais.
- A camada atual opera em BRL. Nem todos os modelos persistem `currency`; não somar valores estrangeiros, converter moeda ou inferir câmbio.
- `TIME_ZONE` do Django está configurado no projeto, mas o `PerfilUsuario.timezone` ainda não é ativado nos agregadores. CPA/ROI usam datas (`DateField`); LTV usa timestamps (`DateTimeField`) e a timezone ativa do Django. Relatórios multi-fuso/per-user precisam de decisão e teste próprios.

### 24.5 Consumo nos dashboards de domínio

A fachada central é consumida pela Home. Os dashboards próprios continuam usando os agregadores oficiais de cada domínio, mas devem respeitar a cobertura da fonte: CPA mostra `—` para gasto/cliques/conversões quando não há `PerformanceRecord` no período e preserva zero real quando há registro; ROI usa `profit_status` e `roi_status` retornados por `financeiro.services.indicadores.dashboard_metrics`; LTV só mostra LTV médio se existir aquisição e ao menos uma comissão aprovada atribuída. Comissões aprovadas/pendentes também aparecem como `—` quando não há registros. Não mover regras de domínio para os templates nem criar um agregado universal paralelo.

### 24.6 Estado e validação

A Issue 06 não adicionou migration. A validação sintática dos arquivos Python alterados passou. Os testes Django da Issue 06, incluindo regressão visual CPA/ROI/LTV, `manage.py check`, detecção de migration e benchmark de desempenho **NÃO EXECUTADOS** nesta preparação porque Django não está instalado no ambiente. Execute `run_tests.cmd metricas`, `run_tests.cmd cpa`, `run_tests.cmd roi`, `run_tests.cmd ltv` e `run_tests.cmd all` no ambiente local com dependências.

**Decisão ainda aberta:** `DEC-02` precisa aprovar a composição formal de lucro líquido, comissão versus valor bruto de venda, reembolso/estorno, custos abrangidos, atribuição, moeda-base e data/fuso de referência. O código mantém o cálculo histórico do ROI Manager apenas dentro do próprio domínio e não o promove a uma verdade financeira global.

**Commit previsto:** `feat(analytics): centralizar métricas e fórmulas financeiras`. O pacote recebido não contém `.git`; não foi criado commit Git real.


## 25. Visão Panorâmica, filtros globais e termômetro financeiro — Issue 07

### 25.1 Arquitetura

A rota `/home/` continua em `core.views.home`, mas agora constrói os dados da seção panorâmica por `core.panorama.build_panorama_context(user, request.GET, perfil)`. O módulo usa `core.analytics.build_metrics_snapshot` como fachada; não cria tabela agregada nem substitui as fontes CPA, ROI, LTV e catálogo. O arquivo `core/panorama.py` concentra validação dos filtros, opções por usuário, contagens de catálogo, série de vendas/cliques, ranking operacional por produto e termômetro mensal.

### 25.2 Filtros e datas

- Sem parâmetros, a Home usa mês corrente até hoje. `all_time=1` (botão **Histórico**) deixa datas ilimitadas. Data inicial/final isolada também é aceita; datas futuras, inválidas ou intervalo invertido são rejeitados.
- `platform` e `niche` só aceitam rótulos presentes nos dados do próprio usuário. Rótulo desconhecido não é ignorado para abrir todos os dados: é preservado como filtro sem correspondência, com mensagem de validação.
- CPA filtra `PerformanceRecord.date` e `campaign.platform.name`; não tem coluna de nicho. Ao selecionar nicho, os indicadores CPA são `insufficient_data` e os cliques da série são omitidos.
- ROI filtra comissões/despesas por data e marketplace; nicho usa `financeiro.Product.category`. Registro financeiro sem produto torna a cobertura do nicho insuficiente.
- LTV seleciona a coorte por `Acquisition.acquired_at`, restringe comissões a essas aquisições e ao intervalo da `Commission.sale_date`; nicho usa a categoria do produto LTV. Aquisições/comissões não classificáveis tornam a cobertura do nicho insuficiente.
- Catálogo: total de produtos usa `Produto.criado_em`; links contam `Afiliado.data_criacao` no intervalo, com `status='OK'` e URL não vazia; ofertas usam `Oferta.criada_em`. A plataforma/nicho é aplicada pelo produto relacionado. Status de link é o estado atual, não histórico do status na época.
- Os rótulos de categoria/nicho e plataforma dos módulos não são chaves canônicas. Filtrar pelo mesmo texto limita cada domínio localmente; não cria correspondência entre entidades.

### 25.3 Componentes e semântica

- O gráfico compara vendas identificadas (ROI) e cliques agregados (CPA) em séries distintas. Não existe atribuição entre os pontos. Vendas identificadas são registros de comissão com ID estável homogêneo e `sale_value`, não unidade/quantidade vendida. Até 92 dias a granularidade é diária; fora disso e no histórico ilimitado é mensal.
- O ranking de produto usa somente `financeiro.Product` com comissão aprovada e despesa associada diretamente pela FK. Cada candidato precisa ter ambos os tipos de lançamento. O valor é `comissões aprovadas − despesas vinculadas`; trata-se do resultado operacional do ROI por produto, não do lucro líquido global nem do custo de mercadoria. `DEC-02` impede chamar esse ranking de maior lucro líquido. Foto/preço só são buscados no catálogo `core.Produto` quando a URL é idêntica; a taxa de conversão por visitante não existe sem eventos/visitantes.
- Faturamento/ticket/vendas do ROI exigem ID e `sale_value` completos em todas as comissões aprovadas do escopo. A Home não afirma quantidade de unidades nem lucro líquido consolidado. Conversão por visitante aparece indisponível.
- Termômetro só é comparável quando o filtro de datas está dentro de um único mês e há comissão aprovada + despesa no ROI. Retorno é comissão aprovada, custo são despesas ROI e resultado é retorno menos custo. A meta vem de `PerfilUsuario.meta_retorno_mensal`. As cores seguem o estado local do ROI: vermelho retorno abaixo do custo; verde retorno alcança meta; amarelo caso restante com capital recuperado/resultado positivo.
- Os cards Meta Ads, Produto Chefe e Termômetro de Oportunidade permanecem widgets operacionais independentes e são rotulados para não sugerir que obedecem aos filtros financeiros globais.

### 25.4 Lacunas e próximos passos

RF004 (notificações persistentes) foi entregue no código da Issue 08, documentado na seção 26; homologação Django/SMTP permanece pendente. RF007 menciona telas independentes Métricas e Produtos: a Home possui os filtros nesta Issue, mas ainda não há estado compartilhado para `ads_manager:insights`, ROI Products e LTV Products. RNF008 (até 2 segundos) depende de cenário de benchmark e `DEC-05`; não foi medido. RNF010 recebeu WebSocket autenticado por usuário e eventos de invalidação após persistência; ainda não há fonte universal de eventos externos nem garantia de atualização ao vivo de marketplaces, portanto está parcial.

A Issue 07 não adiciona migration. Testes em `core/test_dashboard.py` foram adicionados, mas a execução Django, renderização de template, `manage.py check` e benchmark não foram possíveis nesta preparação porque Django não está instalado. Consulte `docs/TESTES.md` seção 14 e o estado da Issue 07 no roadmap.

**Commit previsto:** `feat(dashboard): consolidar visão panorâmica e filtros globais`. O ZIP recebido não contém `.git`; não foi criado commit Git real.

## 26. Central de Notificações — Issue 08 (28/11/2026)

### 26.1 Aplicação, rotas e integração visual

- App: `notifications.apps.NotificationsConfig`, registrado em `INSTALLED_APPS`. URL: `/notificacoes/`, namespace `notifications`.
- A sidebar mostra o número não lido via `notifications.context_processors.notification_summary`; a Home apresenta os cinco avisos mais recentes. A lista é paginada e o detalhe exibe o histórico da ocorrência.
- Todas as views exigem autenticação e escopam `Notification` por `request.user`. Marcação de leitura é POST com CSRF; `mark_all_read` atualiza apenas avisos do usuário e grava transições.
- `core.models.AlertaSistema` continua sendo um mecanismo legado de alertas de canais/banners. Não é a Central de Notificações e não deve ser substituído silenciosamente.

### 26.2 Modelos e papel de cada tabela

| Modelo | Responsabilidade | Garantia principal |
|---|---|---|
| `Notification` | Mensagem persistente e estados lida/resolvida | unicidade `(user, event_key)` |
| `NotificationTransition` | Histórico cronológico de criação, repetição, resolução e envio | FK para o aviso; não sobrescrever histórico |
| `NotificationSignalState` | Estado anterior de cada sinal/episódio | unicidade `(user, signal_key)` e sequência |
| `NotificationEmailQuota` | Cota de envio por usuário | OneToOne, reserva/lease e último envio persistente |
| `NotificationEmailOutbox` | Entrega desacoplada e retentativa | OneToOne por aviso de prejuízo |

### 26.3 Semântica RF014/RF015/RF016

- RF014: avalia o mês corrente na timezone ativa do Django, com a mesma base do termômetro. `returned = comissões aprovadas`; `investment = despesas ROI`; `operational_result = returned - investment`. A primeira observação negativa não alerta. Exige observar estado positivo e depois negativo no mesmo mês. Recuperação resolve o aviso; nova transição negativa pode abrir outro episódio. Sem dados suficientes ou escopo incompleto, não altera o estado e não presume zero.
- RF015: usa `PerfilUsuario.meta_retorno_mensal` e a condição verde real do termômetro: retorno >= custo **e** retorno >= meta positiva. Gera apenas um evento de meta por mês.
- RF016: somente `financial_loss` pode ser enfileirado. A cota implementada é um e-mail por usuário em janela móvel de 7×24 horas, independentemente do subtipo/ocorrência; é uma interpretação conservadora pendente de DEC-06 (global vs usuário/tipo e calendário). Meta e falha de conexão não enviam e-mail.
- O “prejuízo” é operacional do ROI Manager, não lucro líquido consolidado. `DEC-02` continua pendente e a mensagem do e-mail explicita esse limite.

### 26.4 Origem das falhas e entrega do e-mail

- `IntegrationSyncRun.finish()` abre alerta quando execução termina `failed` e resolve o episódio em `success`. Falhas repetidas para provedor/operação/conexão são agregadas até sucesso. O identificador da conexão ou conta externa separa episódios; importações locais `history_import` não geram alerta de conexão. `warning`, `preview` e `cancelled` não são tratados como falha terminal.
- `ads_manager.services.campaign_sync.synchronize_campaigns` registra `MetaAPIError` e `TokenEncryptionError`; uma sincronização posterior concluída resolve o aviso. Não é heartbeat e não detecta indisponibilidade sem execução.
- Os comandos `evaluate_financial_notifications` e `process_notification_email_outbox --limit 50` devem ser agendados fora do web worker. A Home também avalia o mês corrente quando aberta. Recomenda-se avaliar periodicamente (por exemplo, a cada 15 minutos) e processar a outbox em intervalo menor (por exemplo, a cada 5 minutos).
- O worker usa reserva com lease de cinco minutos, limite por usuário e até oito tentativas com backoff. Como SMTP não oferece idempotência universal, existe uma janela rara de duplicidade se o provedor aceitar a mensagem e o processo cair antes de persistir o sucesso; não prometer exactly-once.

### 26.5 Migration, configuração e validação

`notifications.0001_initial` cria apenas as cinco tabelas novas; não altera migrations anteriores nem adiciona chaves estrangeiras a módulos financeiros externos. Dependências: `core.0013_data_provenance_and_relationships`, `financeiro.0001_initial`, `integrations.0002_integration_tutorials` e `swappable_dependency(AUTH_USER_MODEL)`. O grafo local de migrations não tem ciclo; `contenttypes.0002` continua dependência da migration histórica `core.0013`.

Antes de servir o código, fazer backup e executar `python manage.py migrate`. Configuração SMTP já é lida pelo settings (`EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`/`EMAIL_USE_SSL`, `DEFAULT_FROM_EMAIL`). SMTP real não foi testado. Nesta preparação Django não estava instalado; `check`, `makemigrations --check`, `migrate --plan`, `migrate` e testes Django estão **NÃO EXECUTADOS**. Consultar `AUDITORIA_DOCUMENTAL_COMMIT08.md` e `TESTES.md`.

## 27. Tela Avançado e ajuda contextual — Issue 09

### 27.1 Componentes e rota

- `/avancado/` é `core.views.advanced_metrics`, protegido por `login_required` e condicionado ao onboarding concluído.
- A view valida GET usando `core.panorama.parse_dashboard_filters` e chama `core.analytics.build_metrics_snapshot` com o mesmo escopo geral da Home (`start_date`, `end_date`, `platform`, `niche`, histórico completo). Não chama API externa nem monta totais à parte.
- `core.analytics.build_advanced_metrics_catalog(snapshot)` apenas projeta o `snapshot["metrics"]` sobre o catálogo estático `core.metrics.ADVANCED_METRIC_CATALOG`; valores, estado e fontes permanecem na fachada.
- `core/templates/core/_metric_help.html` é um include de ajuda por `<details>/<summary>`, acessível por teclado e toque. Recebe `help_title`, `help_text` e `help_formula` opcional. Estilos em `core/static/core/metric-help.css`.
- A sidebar global aponta para **Métricas avançadas**. O include foi aplicado às métricas RF013 e a rótulos principais da Home, CPA, ROI, LTV e Insights Meta Ads.

### 27.2 Métricas e limites

A tela apresenta 12 itens: ROI, checkout, conversão por visitante, investimento, unidades vendidas, lucro líquido consolidado, faturamento bruto informado, links ativos, CPC, CPA, cliques e taxa de reembolso.

- Métricas disponíveis vêm de `build_metrics_snapshot`: ROI operacional do ROI Manager, investimento ROI, faturamento informado sob IDs/cobertura, links ativos, CPC/CPA e cliques CPA.
- Checkout e conversão por visitante ficam `insufficient_data`, pois não há eventos de checkout/visitantes individuais.
- Quantidade de produtos vendidos fica `insufficient_data`: não há quantidade homogênea de unidades por pedido. Vendas identificadas não são unidades.
- Lucro líquido consolidado fica `insufficient_data` até a decisão `DEC-02`. O `net_profit_roi`/resultado operacional fica separado e restrito ao ROI Manager.
- Taxa de reembolso fica `insufficient_data`: a fonte original não define taxa por quantidade ou valor.

Cada indicador tem nome completo, explicação e fórmula/regra no componente `?`. A tela diferencia `available`, `no_data`, `undefined` e `insufficient_data`; apenas valor zero observado em fonte completa deve aparecer como zero.

### 27.3 Documentação, banco e validação

A matriz RF013 completa está em `docs/METRICAS_AVANCADAS_RF013.md`. Não foram alterados models, campos, constraints ou migrations nesta Issue; não se espera migration nova. Executar no ambiente de integração `python manage.py check`, `python manage.py makemigrations --check --dry-run`, `python manage.py migrate --plan`, `python manage.py migrate`, `run_tests.cmd avancado` e `run_tests.cmd all`.

A preparação não tinha Django instalado. Portanto, testes Django, renderização real da página, `check`, `makemigrations --check`, `migrate --plan` e `migrate` estão **NÃO EXECUTADOS**. A auditoria global de ajuda contextual em toda a aplicação segue parcial: novos termos técnicos em formulários/tabelas devem usar o mesmo include; RNF002 não deve ser marcado como homologado apenas por esta tela.

## 28. Relatórios PDF configuráveis — Issue 10 (29/11/2026)

### 28.1 Rotas e fluxo

- `reports:history` (`/relatorios/`): lista solicitações exclusivamente do usuário autenticado.
- `reports:create` (`POST /relatorios/gerar/`): recebe seleção de chaves RF013, período e filtros; valida as métricas contra `ADVANCED_METRIC_CATALOG` e plataforma/nicho contra `parse_dashboard_filters`.
- `reports:download` (`/relatorios/<id>/baixar/`): retorna `FileResponse` somente se `PDFReport.user == request.user` e o estado for `ready`; não usa `FileField.url`.
- `reports:retry` (`POST /relatorios/<id>/tentar-novamente/`): somente o proprietário de relatório `failed` pode reenfileirar.

O formulário está incluído em `core/templates/core/advanced_metrics.html`. A página Avançado e o gerador chamam a mesma fachada `core.analytics.build_metrics_snapshot` e a mesma função `build_advanced_metrics_catalog`; o serviço PDF apenas seleciona as chaves marcadas e renderiza seus metadados/valores, sem somar tabelas ou recalcular indicadores.

### 28.2 Modelos, estados e processamento

`reports.PDFReport` armazena proprietário, recorte de calendário, datas inicial/final, plataforma, nicho, chaves RF013, estado, arquivo, número de tentativas, erro sanitizado e timestamps. Os estados são `queued`, `processing`, `ready` e `failed`.

`reports.services.process_report` reivindica o job usando transação e `select_for_update`, monta o snapshot central, gera PDF por ReportLab e persiste o estado. A nova tentativa recalcula o snapshot no momento da tentativa; se os dados de origem tiverem mudado desde a primeira falha, o PDF refeito pode refletir os dados mais recentes do mesmo período.

O modo padrão `REPORTS_PROCESS_INLINE=True` processa relatórios leves dentro da requisição. Para separar a geração do web worker, definir `REPORTS_PROCESS_INLINE=False` e agendar `python manage.py process_pdf_reports`. O comando processa a fila e recupera jobs `processing` sem atualização por mais de 60 minutos. A arquitetura não adiciona Celery ou Redis.

### 28.3 Períodos e filtros

`reports.periods.calculate_period` calcula dia, semana ISO (segunda a domingo), mês civil ou ano civil. O final do período é truncado em hoje; datas de referência futuras são rejeitadas. O filtro de plataforma/nicho usa as opções existentes do usuário e o mesmo parser da Visão Panorâmica. Ao terminar a geração, a tela Avançado é reaberta com o intervalo exato do PDF para permitir conferência.

### 28.4 PDF e privacidade

`reports.pdf_builder` formata somente os estados/valores recebidos do catálogo. Valores `no_data`, `undefined` e `insufficient_data` são traço, nunca zero artificial. O documento registra usuário, período, filtros, métrica, valor, estado, explicação, fórmula/regra, fonte e limitação. O texto final preserva a ressalva: resultado operacional do ROI Manager não é lucro líquido consolidado.

`PrivateReportStorage` guarda arquivos em `REPORTS_PRIVATE_ROOT`, sem sobreposição com `MEDIA_ROOT` e `STATIC_ROOT`; nega a geração de URL pública e usa permissões de arquivo/diretório restritas quando suportadas pelo sistema operacional. O `pre_delete` remove o arquivo na exclusão do registro, inclusive em cascata quando o usuário é excluído. O volume precisa ser persistente e incluído em backup. Não compartilhar o diretório via `/media/`, WhiteNoise, Nginx ou servidor estático.

### 28.5 Migration, dependência e homologação

A migration nova é `reports/migrations/0001_initial.py`, dependente de `AUTH_USER_MODEL`, e cria apenas `reports.PDFReport`. As migrations históricas não foram editadas. A biblioteca `reportlab>=4.2,<5` foi incluída em `requirements.txt`.

Executar após instalar requirements: `python manage.py check`, `python manage.py makemigrations --check --dry-run`, `python manage.py showmigrations`, `python manage.py migrate --plan`, `python manage.py migrate`, `python manage.py showmigrations reports` e `run_tests.cmd relatorios`. Nesta preparação Django não está instalado; esses comandos e os testes Django estão **NÃO EXECUTADOS**. O smoke test do renderizador ReportLab gerou um PDF com assinatura `%PDF-1.4`, mas isso não verifica view, ORM ou migration.

RNF017 — disponibilizar em até 30 segundos — permanece **NÃO TESTADO, EXIGE BENCHMARK** com massa, hardware, tamanho de relatório, concorrência e métrica definidos em `DEC-05`. Não declarar homologado até medir ponta a ponta.


## 29. Produtos, afiliação e recomendações personalizadas — Issue 11 (29/11/2026)

### 29.1 Módulo e rotas

- `core/recommendations.py` contém o algoritmo `issue11-v1`; `core/README.md` documenta fronteiras e semântica.
- `core.views.produtos_quentes_view` mantém `/produtos-quentes/` e `produtos_quentes`; menu/tela passam a usar Produtos.
- A view é autenticada e limita catálogo, recomendação e afiliação ao `request.user`. O catálogo filtra por categoria/marketplace e pagina 24 por página.
- `core/templates/core/produtos_quentes.html` separa recomendações do catálogo. Link em revisão continua visível, mas item com URL afiliada existente não entra nas recomendações.

### 29.2 Modelo e migration

`Produto` tem `descricao` opcional e `vendas_count` nullable. `NULL` é ausência de fonte; `0` é dado explícito. `ProdutoQuente` registra `assinatura_contexto` e `versao_algoritmo`. Migration `core.0014_issue11_product_catalog_personalization` adiciona esses campos e normaliza zeros legados para NULL em `RunPython`; reverse restaura zero, compatível com o schema antigo. Dependência: `core.0013_data_provenance_and_relationships`. Não editar migrations históricas.

### 29.3 Score e cache

O motor considera perfil (nicho, plataformas, metas), contexto do portfólio afiliado ativo, comissão potencial por venda, desconto, histórico e atualização. Pontos atuais: base 5; nicho até 30 (ou interseção textual até 18); plataforma preferida 20; semelhança com portfólio afiliado até 12; comissão potencial vs retorno até 20 e investimento até 10; percentual se preço ausente até 10; desconto até 15; queda de preço no histórico +10; frescor até 10. Total limitado a 100. Cada registro salva motivo e versão. A assinatura inclui perfil, catálogo, histórico e vínculos afiliados, TTL 6h. Os últimos dois preços são buscados por `Subquery` correlacionada para evitar N+1.

Os pesos são proposta heurística. O catálogo próprio não revela popularidade externa; não usar a frase “em alta” como afirmação de tendência do mercado. `DEC-06` continua aberta para validar os pesos e definir fonte/critério de popularidade.

### 29.4 Link e ingestão

Amazon reaproveita `integrations:generate_amazon_link`, com validação de ASIN, conta, resposta oficial e Partner Tag. API real **NÃO TESTADA, EXIGE API/credenciais**. Magalu, Mercado Livre e Shopee não recebem gerador automático novo; uso manual no portal oficial.

A API Desktop aceita opcionalmente `descricao`/`description` e `vendas_count`. Ausência preserva o dado; zero explícito é persistido. O coletor Magalu também escreve esses valores apenas quando a coleta os fornece. `vendas_count` é agregado, não venda transacional. Comissão calculada é potencial, não lucro.

### 29.5 Rastreabilidade e validação

`docs/PRODUTOS_RF017_RF019.md` guarda os pesos e as limitações; `docs/ELICITACAO_REQUISITOS_FONTE_E_DIVERGENCIAS.md` seção 10 liga RF006/RF017/RF019/RFXXX à implementação; `docs/TESTES.md` seção 18 lista 12 testes; `docs/IMPEDIMENTOS_E_SOLUCOES_DE_INTEGRACAO.md` seção 15 registra pendências. RF006 segue sem conversão por visitante/lucro líquido; RFXXX não foi renomeado.

Django não está instalado na preparação: `manage.py check`, `makemigrations --check`, `migrate --plan`, `migrate`, suíte Django e view/template real **NÃO EXECUTADOS**. Antes do deploy: backup, instalar requirements, conferir migrations e rodar `run_tests.cmd produtos`/`all`.


## 30. Qualidade de produção, credenciais multi-conta e bootstrap — Issue 12 (29/11/2026)

### 30.1 Tela de configuração de APIs

A rota `/integracoes/configuracoes/` é vinculada à seção Configurações e só lista registros do usuário autenticado. Permite cadastrar múltiplas contas por provedor, editar, ativar/desativar e remover. Campos de segredo nunca são preenchidos de volta pelo backend; em edição, vazio significa manter valor anterior. A remoção local não revoga grants remotos.

| Provedor | Campos na tela | Estado de integração |
|---|---|---|
| Amazon Creators | Credential ID, Credential Secret, Partner Tag, Marketplace | Valida token LwA ao salvar; `GetItems` real permanece **NÃO TESTADO, EXIGE API/conta elegível** |
| Mercado Livre | Client ID/App ID, Client Secret, Redirect URI | OAuth Authorization Code e `/users/me` implementados; **NÃO TESTADOS, EXIGEM API/credenciais e callback registrado** |
| Magalu | Client ID, Client Secret, Redirect URI, Scopes | OAuth e pedidos seller implementados; **NÃO TESTADOS, EXIGEM API/credenciais e escopos** |
| Shopee | App ID, App Secret, ID de afiliado | Apenas armazenamento seguro de campos; conector de Affiliate API **NÃO IMPLEMENTADO/NÃO TESTADO, EXIGE contrato e credenciais oficiais** |
| Meta Ads | Nome da aplicação, App ID, App Secret, Graph API version, Redirect URI e scopes | Aplicações múltiplas por usuário; OAuth e sincronização real **NÃO TESTADOS, EXIGEM app/conta autorizados** |

### 30.2 Isolamento criptográfico por usuário/conta

`core.credential_crypto` serializa payloads e aplica Fernet com chave derivada por HMAC SHA-256 usando chave mestra `CREDENTIAL_ENCRYPTION_KEY`, `user_id` e namespace imutável do registro. Para `MarketplaceConnection`, o namespace contém provedor e PK da conta; credenciais, access token e refresh token usam namespaces distintos. Para `MetaApplicationCredential`, o namespace contém a PK do app. Tokens Meta usam `TOKEN_ENCRYPTION_KEY` e namespace por usuário, conta externa e aplicação. O segredo mestre nunca sai do ambiente do servidor.

Os campos antigos `EncryptedTextField` e `credential_payload` permanecem para leitura de registros anteriores. Ao reautenticar/atualizar, novos tokens passam aos campos ciphertext individuais e os campos legados daquele valor são limpos. Perder ou substituir a chave mestra sem recriptografia impede abrir dados salvos. Não versionar `.env` nem exportar secrets para logs.

### 30.3 Rotação Amazon sem mistura de valores

Na geração de link, a view filtra somente contas Amazon do usuário atual, ativas, conectadas e com `client_id`, `client_secret` e `partner_tag` disponíveis. Escolhe uma por operação via `secrets.choice`. A conta escolhida é passada à Creators API, usada para validar Partner Tag, persistida em `AffiliateLinkAction.connection` e citada na proveniência. Não há merge com outra conta, `.env` ou outro usuário. A escolha aleatória pode repetir a mesma conta em chamadas sucessivas; não é round-robin. A comissão depende da elegibilidade e das regras do programa.

### 30.4 WebSocket, segurança e observabilidade

`aflmain.asgi.application` roteia HTTP Django e WebSocket. `/ws/metrics/` usa `AllowedHostsOriginValidator` e `AuthMiddlewareStack`, rejeita usuário anônimo e registra no grupo individual `scallora_metrics_user_<id>`. Signals de persistência CPA, ROI e LTV, e conclusão de importação/sync, publicam evento pequeno de invalidação por usuário. O JS reconecta com atraso exponencial. O payload não contém dados financeiros; a tela busca snapshot HTTP novamente. Isso não é um stream externo nem satisfaz, sozinho, a garantia RNF010 de venda/clique em tempo real.

`RequestIdMiddleware` retorna `X-Request-ID`; `SecretScrubbingJsonFormatter` gera log JSON e redige authorization/access/refresh/app/client secrets; `/healthz/` executa `SELECT 1` e retorna estado mínimo sem detalhe interno. Monitoramento externo, alertas operacionais e SLO precisam ser configurados no ambiente real.

### 30.5 HTTPS/Redis/produção

Com `DEBUG=False`, cookies de sessão/CSRF tornam-se Secure, redirect/HSTS usam settings, `SECURE_PROXY_SSL_HEADER` reconhece `X-Forwarded-Proto` apenas atrás de proxy confiável. Configure `CSRF_TRUSTED_ORIGINS`, `ALLOWED_HOSTS`, `DATABASE_URL`, `CREDENTIAL_ENCRYPTION_KEY`, `TOKEN_ENCRYPTION_KEY`, `TOTP_ENCRYPTION_KEY`, Redis e SMTP no secret manager. O exemplo Nginx está em `docs/DEPLOY_NGINX_WEBSOCKET.md` e `deploy/nginx/scallora.conf`; não o aplicar sem trocar domínio/certificados e validar firewall/proxy. `channels_redis` é usado com `CHANNEL_REDIS_URL` em produção; InMemory é somente para desenvolvimento de processo único.

### 30.6 Inicialização Windows — `INICIAR_SCALLORA.bat`

Executar o BAT na raiz da distribuição. Ele: (1) localiza Python 3 (`py -3` ou `python`); (2) cria `.venv` no diretório raiz; (3) ativa ambiente e tenta atualizar pip (falha no upgrade é aviso; instalação das dependências continua obrigatória); (4) instala `aflmain/requirements.txt`; (5) entra em `aflmain` e roda `scripts/configurar_local.py`, que cria `.env` a partir de `.env.example` quando necessário e gera `SECRET_KEY`, `DESKTOP_API_SIGNING_KEY`, `CREDENTIAL_ENCRYPTION_KEY`, `TOKEN_ENCRYPTION_KEY` e `TOTP_ENCRYPTION_KEY` ausentes/placeholder sem substituir valores válidos existentes; (6) força somente no processo do BAT `DEBUG=True`, `ALLOWED_HOSTS=127.0.0.1,localhost`, `DATABASE_URL=sqlite:///db.sqlite3`, Redis vazio (InMemory) e e-mail no console, prevenindo que o primeiro `migrate` atinja banco externo do `.env`; (7) executa `manage.py check`, `makemigrations --check --dry-run`, `migrate --plan`, `migrate --noinput`, `showmigrations`; (8) abre prompt seguro para usuário/e-mail/senha de superuser se nenhum existir; (9) inicia `runserver 127.0.0.1:8000`. O `.env` é mantido no projeto. Se já houver chaves válidas, são preservadas para que registros cifrados continuem legíveis.

O superuser é criado por `scripts/create_superuser_if_missing.py`; senha é lida com `getpass`, confirmada e validada pela política Django, sem salvar em arquivo. Se já existir superuser, a rotina não cria outro nem reseta senha. O bootstrap é para desenvolvimento/teste Windows, não para produção.

### 30.7 Migrations e validação

Migrations novas: `integrations.0003_issue12_per_user_multi_accounts`, `integrations.0004_issue12_per_account_oauth_tokens`, `ads_manager.0003_meta_app_credentials` e `core.0015_issue12_theme_preference`. A primeira remove a constraint única antiga por usuário/provedor; as demais são aditivas. No pacote foi conferido estaticamente o grafo local, a ausência de dependências locais ausentes/ciclos e a preservação byte a byte das migrations históricas. Django não está instalado nesta preparação; `manage.py check`, `makemigrations --check --dry-run`, `migrate --plan`, `migrate` e testes Django estão **NÃO EXECUTADOS**. A instalação das dependências falhou por indisponibilidade DNS/rede. A validação decisiva deve ser executada pelo `INICIAR_SCALLORA.bat` no Windows local; se qualquer etapa falhar, o BAT interrompe antes do `runserver`.

### 30.8 Limitações homologatórias

- Shopee Affiliate API: **NÃO TESTADA, EXIGE API/contrato e chaves oficiais**; a tela só guarda os campos.
- Creators API Amazon GetItems, OAuth e pedidos/contas reais de ML/Magalu/Meta: **NÃO TESTADOS, EXIGEM APIs e credenciais reais**.
- TLS 1.3, Redis compartilhado, browsers, largura 280 px em todas as telas, latências RNF008 e “Resposta do sistema”, RNF017 PDF 30 s, carga de 1.000 usuários RNF014, disponibilidade ≥98%, backups/restore e deploy/rollback: **NÃO TESTADOS, EXIGEM AMBIENTE DE HOMOLOGAÇÃO** (`DEC-05`).

Ver `docs/PRODUCAO_CREDENCIAIS_MULTI_CONTA_ISSUE12.md`, `docs/DEPLOY_NGINX_WEBSOCKET.md`, `docs/TESTES.md` seção 19 e `docs/AUDITORIA_DOCUMENTAL_COMMIT12.md`.


## 31. Captação de afiliados Telegram integrada ao Django — Issue 13 (01/12/2026)

### 31.1 Decisão de arquitetura

A captura foi convertida em app Django `affiliate_capture`; o RelayAffiliatesBot independente não deve ser iniciado nem mantido como serviço paralelo. O app é instalado em `INSTALLED_APPS`, roteado em `/captura-afiliados/` e aparece no menu somente para superuser. Todas as views usam login + verificação `is_active` e `is_superuser`; o comando `run_affiliate_capture --owner-id` também rejeita usuário que não seja superuser ativo.

### 31.2 Persistência

`affiliate_capture/models.py` cria configurações, categorias, origens, destinos e relação M2M destino/categoria, referências manuais, templates/rotação, eventos processados, recibos por destino, log de conversão, log operacional e estado do worker. `0001_initial.py` cria o schema inicial sem alterar migrations históricas de outros apps. O isolamento é por `owner`; referências cruzadas entre usuários não devem ser consultadas.

### 31.3 Credenciais e segurança

`telegram_api_hash`, `shopee_secret` e o input transitório da autenticação são `core.fields.EncryptedTextField`. O `.env` deve conter `CREDENTIAL_ENCRYPTION_KEY` estável antes de gravar segredos. A sessão Telethon é criada em `AFFILIATE_CAPTURE_SESSION_DIR`, diretório privado fora de `MEDIA_ROOT`. O módulo não armazena nem solicita token Bot API próprio: consulta `core.ConfiguracaoCanal` ativo do usuário e chama o publicador existente `core.publicacao.enviar_telegram_para_destino`/`editar_telegram_publicado`. Nunca retornar segredo ao template nem registrar segredos/códigos em logs.

### 31.4 Worker e continuidade após a repescagem

O painel dispara um processo gerenciado via `manage.py run_affiliate_capture --owner-id <superuser>`, mantendo o servidor web responsivo. O comando usa lock por owner para impedir workers duplicados. O worker autentica por `connect`, `send_code_request` e `sign_in`; código e 2FA são submetidos no painel e consumidos uma vez. `events.Album` e `events.NewMessage` são registrados antes da repescagem inicial. Depois de terminar a repescagem, o worker permanece em `run_until_disconnected()`; portanto, continua capturando mensagens novas até pedido de parada/desconexão.

O heartbeat e comandos de stop/repescagem são lidos pelo loop de controle. Estado `PROCESSING` mais antigo que 15 minutos pode ser retomado após queda; estado recente não é reclamado para não processar evento concorrente.

### 31.5 Correção de eficiência da repescagem e filtro

A falha original registrava 10.000 mensagens examinadas para 13 links candidatos e rejeitava `https://link.amazon/...`. O código atual:

- usa `InputMessagesFilterUrl` para delegar a busca de mensagens contendo URL ao servidor Telegram;
- limita o filtro em cada origem por `min(750, max(100, limite_de_links * 5))` mensagens correspondentes ao filtro;
- encerra quando a meta de links válidos da origem é encontrada;
- executa fallback de botões apenas se faltarem links e por até 120 mensagens recentes;
- aceita host exato `link.amazon` como formato curto da Amazon, além de outros domínios curtos conhecidos e específicos; não segue/expande o encurtador;
- processa individualmente as URLs: aceita candidatas de marketplace reconhecidas e remove URLs secundárias externas/encurtadores genéricos, em vez de bloquear o post inteiro;
- exige HTTPS, domínio permitido, caminho de produto conhecido ou token simples em shortener oficial e bloqueia parâmetros explícitos de redirecionamento externo.

O limite busca equilibrar precisão e custo. Se uma origem tiver muitos posts contendo URLs inválidas, o teto pode não alcançar links válidos mais antigos; aumente o limite apenas após observar os contadores de log, não reative varredura completa do histórico. A busca de links em botões só cobre a janela recente de 120 mensagens porque esses botões podem não ser retornados no filtro URL do servidor.

### 31.6 Publicação, conversão e recuperação parcial

A URL original elegível é publicada antes da conversão. Conversor nunca controla a decisão de publicação: falha retorna o link original para o template. Cada evento possui `AffiliateDestinationReceipt` por destino; destinos já enviados não são duplicados durante repescagem. `PARTIAL_DESTINATION_FAILURE` não é terminal, permitindo nova tentativa nos destinos falhos. Logs anteriores de conversão do mesmo evento são removidos antes de nova auditoria para não duplicar linhas. `core.publicacao` mantém o tratamento `retry_after` do Telegram.

Templates aleatórios por categoria são aplicados por edição do post já publicado; quando o limite de legenda impedir editar mídia, o post base continua e a versão completa em texto é enviada separadamente. Não se promete atomicidade entre Bot API, edição e banco: queda de rede após o Telegram aceitar publicação mas antes de gravar recibo pode exigir conferência manual para evitar duplicata.

### 31.7 Operação e implantação

Na pasta `aflmain`:

```bat
py -m pip install -r requirements.txt
py manage.py check
py manage.py makemigrations --check --dry-run
py manage.py migrate
py manage.py test affiliate_capture --verbosity 2
```

A configuração e execução padrão são feitas pelo menu do Scallora, após configurar o bot Telegram em Configurações. O comando direto existe para diagnóstico. Não iniciar mais de um worker para o mesmo superuser. Para produção, usar PostgreSQL/worker supervisionado e pasta persistente/privada para sessão.

### 31.8 Testes e limites de homologação

`affiliate_capture/tests.py` cobre permissões, hosts e paths do filtro, URLs mistas, Amazon `link.amazon`, deduplicação, seleção global, retry parcial, categorias/templates e fallback de template. `docs/TESTES_CAPTURA_AFILIADOS.md` contém comandos e checklist real. Neste ambiente a instalação do Django/Telethon via pip falhou por indisponibilidade DNS, então `manage.py check`, migrations reais, suíte Django e autenticação/API Telegram **NÃO FORAM EXECUTADOS**. A compilação Python/AST pode ser verificada localmente, mas não substitui esses comandos. Não considerar o módulo homologado até executá-los em ambiente Windows/venv do Scallora e testar conta leitora, Bot API e permissões reais.

## 32. Hotfix de relacionamento reverso Marketplace — E304/E305 (02/12/2026)

### 32.1 Causa confirmada

`ltv.Marketplace` herda o campo `user` de `ltv.models.OwnedModel`, cujo `related_name="%(class)s_records"` é interpolado para `marketplace_records`. Ao mesmo tempo, `integrations.MarketplaceRecord.user` declarava `related_name="marketplace_records"`. Como os dois campos apontam para `AUTH_USER_MODEL`, o Django emitia E304 (reverse accessor) e E305 (reverse query name) e o bootstrap parava antes das migrations.

### 32.2 Regra canônica após o hotfix

| Modelo | Campo | Accessor no usuário | Query name reverso |
|---|---|---|---|
| `ltv.Marketplace` | `user` herdado de `OwnedModel` | `user.marketplace_records` | `marketplace_records` |
| `integrations.MarketplaceRecord` | `user` explícito | `user.integration_marketplace_records` | `integration_marketplace_records` |

Preservar a API reversa histórica do LTV. Para novos modelos relacionados ao usuário em apps diferentes, usar nomes reversos únicos e semanticamente prefixados pelo domínio/app. Não reaproveitar `marketplace_records` em outro app.

### 32.3 Migration e impacto

`integrations.0005_marketplace_record_related_name` altera somente o estado de relacionamento de `MarketplaceRecord.user` para `related_name="integration_marketplace_records"`. A migration é posterior a `integrations.0004_issue12_per_account_oauth_tokens`; migrations históricas `integrations.0001` a `0004` e `ltv.0001`/`0002` permanecem intactas. Não há renomeação física de coluna, tabela ou alteração de linhas. O FK `user_id` continua com o mesmo destino.

Qualquer código novo deve acessar registros de integração pelo reverse accessor `user.integration_marketplace_records`; o LTV continua pelo `user.marketplace_records`. Uma busca global nesta versão não encontrou chamadas de código para o accessor antigo de `MarketplaceRecord`.

### 32.4 Testes e comandos de atualização

`integrations.tests.MarketplaceReverseRelationTests` verifica o accessor e query name exclusivos de integrações, preserva os nomes reversos do LTV e impede que os dois namespaces voltem a coincidir. A suíte global `run_tests.cmd all` e a suíte `run_tests.cmd issue12` incluem `integrations.tests`.

Na pasta `aflmain/`, com `.venv` ativo:

```bat
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate --plan
python manage.py migrate
python manage.py showmigrations integrations ltv
python manage.py test integrations.tests.MarketplaceReverseRelationTests --verbosity 2
run_tests.cmd issue12
run_tests.cmd all
```

Na raiz da distribuição Windows, execute também `INICIAR_SCALLORA.bat`; o BAT é o caminho de bootstrap de referência e chama `check`, `makemigrations --check --dry-run`, `migrate --plan` e `migrate --noinput` antes de iniciar o servidor.

### 32.5 Estado da validação desta entrega

A alteração de modelo, migration e teste foram revisados estaticamente. `compileall` e a checagem estática de consistência estão registrados na nota `docs/CORRECAO_E304_E305_MARKETPLACE.md`. O ambiente de empacotamento possui Python 3.13.5, mas não possui Django; portanto `manage.py check`, criação/aplicação de migrations e testes Django estão **NÃO EXECUTADOS** nesta sessão. O aceite final exige executar os comandos acima no Windows, com requirements instalados, e confirmar que o BAT chega ao `runserver`. Não marcar a inicialização como homologada antes disso.

Documentação focada: `docs/CORRECAO_E304_E305_MARKETPLACE.md`.
