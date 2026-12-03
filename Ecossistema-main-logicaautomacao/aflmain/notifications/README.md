# Central de Notificações — Scallora (Issue 08)

**App:** `notifications`  
**URL:** `/notificacoes/`  
**Namespace:** `notifications`  
**Commit sugerido:** `feat(notifications): criar alertas financeiros e de integração`

## Funcionalidade

O app oferece caixa de entrada persistente, contagem de não lidas, marcação individual/em lote, status de resolução e histórico de transições. A Home mostra as cinco notificações mais recentes. Todas as views usam autenticação e escopo por `request.user`.

Não confundir `notifications.Notification` com `core.AlertaSistema`, que continua sendo o mecanismo legado de alertas/banners operacionais do core.

## Modelos

- `Notification`: texto, tipo, severidade, payload, leitura, resolução e chave idempotente por usuário.
- `NotificationTransition`: trilha imutável de transições.
- `NotificationSignalState`: último estado observado por sinal e sequência de episódios.
- `NotificationEmailQuota`: último envio e reserva de cota por usuário.
- `NotificationEmailOutbox`: entrega persistente, tentativas, prazo e estado do e-mail.

## Regras de negócio

### RF014 — prejuízo

Avalia o mês corrente na timezone ativa do Django. `returned` = total de comissões `approved`; `investment` = despesas ROI; `operational_result = returned - investment`. Exige ao menos uma comissão aprovada e uma despesa no mês e ausência de cobertura de nicho incompleta. Só cria aviso ao observar `profitable` (`operational_result > 0`) seguido de `loss` (`operational_result < 0`) no mesmo mês. Primeiro snapshot negativo não cria aviso. Resultado >= 0 resolve o aviso ativo; uma nova transição negativa pode gerar outro evento. Dados insuficientes não viram zero nem alteram o estado anterior.

**Limite:** este é o resultado operacional do ROI Manager, não lucro líquido consolidado. `DEC-02` permanece pendente.

### RF015 — meta mensal

Usa `PerfilUsuario.meta_retorno_mensal`. O alerta é criado apenas quando o retorno aprovado cobre as despesas (`returned >= investment`) e atinge a meta positiva (`returned >= goal`), ou seja, a condição verde exibida pelo termômetro da Home. Cria um evento por mês.

### RF004 — falha externa

`IntegrationSyncRun.finish("failed")` abre ou agrega um episódio por usuário/provedor/operação/conexão; `finish("success")` resolve apenas esse episódio. `history_import` local é excluído. `AdAccount` Meta Ads também é parte da chave do episódio, para uma conta não resolver o alerta de outra. Repetições durante o mesmo episódio atualizam contagem/histórico, sem criar múltiplos avisos. Meta Ads usa a instrumentação `ads_manager.services.campaign_sync`. Isso não faz monitoramento contínuo: a falha só é conhecida quando uma operação é executada. Alertas de conexão não enviam e-mail.

### RF016 — e-mail

Somente `financial_loss` pode gerar e-mail. A outbox é independente do registro da notificação, portanto falha SMTP não apaga o aviso. O limite implementado é **um envio por usuário a cada 7×24 horas**, em janela móvel e somando todos os alertas de prejuízo daquele usuário. Esta é uma interpretação conservadora ainda pendente de decisão em `DEC-06` (escopo global/usuário/tipo e calendário). Não envia e-mail para meta alcançada ou falha de integração.

A reserva usa lease de cinco minutos, transação e `UPDATE` SQL condicional atômico, além de token por usuário; isso evita duas reservas confirmadas para a mesma cota mesmo em SQLite, onde `select_for_update` não bloqueia linhas. Concorrência real ainda deve ser homologada no banco de produção; o worker limita o lote e faz até oito tentativas, com backoff crescente até um dia. Não há garantia universal exactly-once: se SMTP aceitar a mensagem e o processo cair antes de gravar o sucesso no banco, uma retentativa pode duplicá-la.

## Comandos de operação

Execute na pasta `aflmain/`, depois de aplicar migrations:

```bash
python manage.py evaluate_financial_notifications
python manage.py evaluate_financial_notifications --user-id 123
python manage.py process_notification_email_outbox --limit 50
```

Programe `evaluate_financial_notifications` (por exemplo, a cada 15 minutos) e `process_notification_email_outbox` (por exemplo, a cada 5 minutos) no Agendador de Tarefas do Windows, cron ou serviço equivalente. Não iniciar dentro do web worker. A Home também avalia o usuário que está acessando; o comando é necessário para cobrir contas sem visitas.

SMTP usa as configurações existentes em settings: `EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `EMAIL_USE_SSL`, `EMAIL_TIMEOUT` e `DEFAULT_FROM_EMAIL`. Use backend console apenas em desenvolvimento. Não versionar segredos.

## Migrations

`migrations/0001_initial.py` cria cinco tabelas novas, sem editar migrations antigas. Dependências: `core.0013_data_provenance_and_relationships`, `financeiro.0001_initial`, `integrations.0002_integration_tutorials` e `migrations.swappable_dependency(AUTH_USER_MODEL)`. Faça backup e execute `python manage.py migrate`. A validação Django não foi executada no ambiente de empacotamento; confira os comandos no `../docs/AUDITORIA_DOCUMENTAL_COMMIT08.md`.

## Testes e limitações

`notifications/tests.py` contém 15 testes cobrindo transições, meta/termômetro, dados insuficientes, agrupamento de falhas, isolamento de usuário, leitura em lote e fila de e-mail. Execute `run_tests.cmd notificacoes` e depois `run_tests.cmd all`. Nesta preparação Django não estava instalado, então a suíte, `manage.py check`, `makemigrations --check --dry-run`, `migrate --plan` e `migrate` estão **NÃO EXECUTADOS**. SMTP real **NÃO TESTADO, EXIGE SMTP configurado**; integrações externas reais **NÃO TESTADAS, EXIGEM API**.
