# Auditoria documental e técnica — Commit 08 / Issue 08

**Data:** 28/11/2026  
**Base autoritativa:** `Scallora_Issue07_Visao_Panoramica(1).zip` anexado nesta conversa.  
**Escopo:** revisar o ZIP recebido, o código que sustenta RF004/RF014/RF015/RF016, o roadmap e a planilha original de elicitação; implementar a próxima issue prevista (08); atualizar documentação; verificar migrations estaticamente e separar as validações não executadas.

## 1. Inventário da base recebida

- ZIP recebido: 327 entradas; integridade ZIP aprovada (`testzip() = None`).
- Conteúdo extraído: 192 arquivos Python, 53 templates HTML, 34 documentos Markdown e 1 planilha original XLSX.
- O inventário abaixo lista os 34 Markdown presentes na base de entrada e informa a decisão documental desta entrega. O app novo `notifications/README.md` é documento adicional do Commit 08, não parte da contagem da base recebida.
- Planilha preservada em `aflmain/docs/fontes/Analise_de_Requisitos_AffiliMetrics_original.xlsx`; as cinco abas foram relidas. SHA-256 esperado e conferido: `bbe6e6ecf0283d81c63d52acf4e889e1bb15c3bd4ad6e04849bd5875254bae54`.

## 2. Origem de requisitos e decisões de semântica

- `RF004`: alertas de prejuízo, meta alcançada e falha de conexão externa na Visão Panorâmica.
- `RF014`: prejuízo após um período lucrativo quando investimento supera retorno. Implementado como transição observada positiva → negativa dentro do mesmo mês, usando resultado operacional do ROI Manager. Primeiro snapshot negativo não alerta.
- `RF015`: meta mensal definida pelo usuário. O motor respeita a condição verde do termômetro, exigindo retorno >= despesas e retorno >= `PerfilUsuario.meta_retorno_mensal`.
- `RF016`: somente alerta de prejuízo por e-mail, no máximo um a cada sete dias corridos. A implementação usa janela móvel de 7×24h global por usuário, escolha conservadora pendente de DEC-06; nenhum e-mail para meta/falha externa.
- `DEC-02` continua aberto: o resultado calculado é `comissões aprovadas - despesas registradas no ROI Manager`, não lucro líquido consolidado.
- `DEC-06` continua aberto quanto a limite global/por usuário/tipo, definição de nova ocorrência e recorrência mensal. Não foi encerrada por inferência.
- Falha de marketplace é emitida por `IntegrationSyncRun.finish(failed/success)`; Meta Ads é instrumentada no caminho de sincronização de campanhas. Isso não equivale a monitoramento contínuo/heartbeat.

## 3. Mudanças de código e dados

- Novo app `notifications` registrado em `INSTALLED_APPS` e na árvore de URLs (`/notificacoes/`), com processador de contexto para o contador de não lidas.
- Cinco modelos: `Notification`, `NotificationTransition`, `NotificationSignalState`, `NotificationEmailQuota`, `NotificationEmailOutbox`.
- Home: execução idempotente do avaliador mensal e prévia das cinco notificações mais recentes; sidebar com atalho/contador.
- Falhas de integração: episódios agrupados por usuário/provedor/operação até sucesso; falha no subsistema de alertas não desfaz estado já persistido de uma execução.
- E-mail: outbox persistente, lease de cinco minutos, cota por usuário, `UPDATE` condicional atômico para reservar a cota, até oito tentativas com backoff; mensagem de falha não guarda texto bruto da exceção. Falha SMTP mantém notificação. Existe janela técnica rara de duplicidade se SMTP aceitar e o processo cair antes do commit local; não prometer exactly-once. A concorrência ainda exige homologação no banco de produção.
- `run_tests.cmd notificacoes` foi adicionado; `run_tests.cmd all` passou a incluir `notifications.tests`.

## 4. Revisão da migration e do comando `migrate`

Arquivo novo: `aflmain/notifications/migrations/0001_initial.py`. Não foram editadas migrations anteriores. A migration cria apenas tabelas do novo app e declara dependências: `core.0013_data_provenance_and_relationships`, `financeiro.0001_initial`, `integrations.0002_integration_tutorials` e `migrations.swappable_dependency(settings.AUTH_USER_MODEL)`. A migration `core.0013` já depende do app Django `contenttypes` em `0002_remove_content_type_name`; `django.contrib.contenttypes` está em `INSTALLED_APPS`.

A conferência estática do grafo de migrations dos apps locais encontrou 24 nós, nenhuma dependência local ausente (desconsiderando a dependência nativa `contenttypes` após identificar o framework) e nenhum ciclo. As migrations anteriores de `core`/`integrations`/`financeiro` foram lidas para confirmar dependências e não foram alteradas. Os nomes de índices/constraints novos ficam dentro do limite comum de 30 caracteres.

**Limite importante:** Django não está instalado neste ambiente (`ModuleNotFoundError: No module named 'django'`) e não há wheel disponível no cache; por isso não é tecnicamente possível afirmar que o carregador real de migrations, o `makemigrations` ou o `migrate` foram executados. O desenho é aditivo e o grafo estático é consistente, mas a execução runtime segue pendente.

### Comandos de homologação obrigatórios (na pasta `aflmain/`)

```bash
python -m pip install -r requirements.txt
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py showmigrations
python manage.py migrate --plan
python manage.py migrate
python manage.py showmigrations notifications
run_tests.cmd notificacoes
run_tests.cmd all
```

Faça backup do banco e do `.env` antes de substituir o pacote. Se `makemigrations --check --dry-run` mostrar alterações pendentes, interrompa o deploy e confira a migration gerada, em vez de editar migrations históricas ou apagar o banco. Depois de `migrate`, confirme que `notifications.0001_initial` aparece `[X]`.

## 5. SMTP e agendamento

- SMTP usa settings existentes: `EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `EMAIL_USE_SSL`, `EMAIL_TIMEOUT`, `DEFAULT_FROM_EMAIL`.
- Comandos a agendar fora do web worker: `python manage.py evaluate_financial_notifications` e `python manage.py process_notification_email_outbox --limit 50`. Exemplos de cadência (15 min e 5 min) são recomendações operacionais, não novos requisitos da planilha.
- SMTP real **NÃO TESTADO, EXIGE SMTP configurado**. APIs externas reais **NÃO TESTADAS, EXIGEM API/credenciais**.

## 6. Testes adicionados nesta issue

Foram adicionados 15 testes em `notifications/tests.py`: `test_loss_is_created_only_on_profitable_to_negative_transition`, `test_initial_negative_snapshot_does_not_generate_loss_alert`, `test_monthly_goal_uses_approved_commissions_and_creates_one_event_per_month`, `test_goal_alert_requires_the_same_green_thermometer_condition`, `test_insufficient_financial_inputs_do_not_become_zero_or_alert`, `test_integration_failures_are_grouped_until_success_then_new_episode_is_created`, `test_integration_episodes_are_scoped_to_connection_or_external_account`, `test_local_historical_file_import_failure_does_not_claim_connection_failure`, `test_integration_sync_run_finish_emits_notification_after_commit`, `test_other_users_cannot_read_or_modify_notification`, `test_mark_all_read_updates_records_and_history_only_for_owner`, `test_only_loss_notifications_can_be_queued_for_email`, `test_one_email_per_user_per_seven_days_is_persistent`, `test_email_failure_does_not_delete_notification_and_is_retryable` e `test_invalid_email_outbox_is_failed_without_erasing_notification`. Nenhum deles foi executado, por ausência de Django.

## 7. Validações executadas nesta preparação

- ZIP de entrada íntegro e inventariado.
- 207 arquivos Python passaram em `ast.parse` e `compileall` sem erros de sintaxe.
- 15 testes novos estão presentes e referenciados no runner; isso não os torna aprovados.
- O mapa de dependências local de migrations foi verificado estaticamente, sem ciclo local. Os campos dos cinco modelos foram comparados aos campos declarados na migration; migrations históricas permaneceram byte a byte inalteradas.
- A planilha original foi preservada e hash conferido.

**Não executado:** `manage.py check`, `makemigrations --check --dry-run`, `showmigrations`, `migrate --plan`, `migrate`, suíte Django, renderização real de templates, concorrência transacional no banco de produção, SMTP real e APIs reais. Não interpretar validação estática como homologação.

## 8. Inventário integral dos documentos Markdown da entrada

| Documento | Decisão após revisão |
|---|---|
| `README.md` | Atualizado nesta entrega ou recebeu seção específica da Issue 08. |
| `aflmain/FRONTEND_INTEGRACAO.md` | Atualizado nesta entrega ou recebeu seção específica da Issue 08. |
| `aflmain/README.md` | Atualizado nesta entrega ou recebeu seção específica da Issue 08. |
| `aflmain/ads_manager/README.md` | Atualizado nesta entrega ou recebeu seção específica da Issue 08. |
| `aflmain/cpa/README.md` | Revisado quanto a fronteiras de domínio; mantido sem alteração funcional porque a Issue 08 não muda seus contratos nem tabelas. |
| `aflmain/cpa/docs/BIBLIA_RECONSTRUCAO.md` | Revisado quanto a fronteiras de domínio; mantido sem alteração funcional porque a Issue 08 não muda seus contratos nem tabelas. |
| `aflmain/cpa/docs/CONTRATO_INTEGRACAO_V1.md` | Revisado quanto a fronteiras de domínio; mantido sem alteração funcional porque a Issue 08 não muda seus contratos nem tabelas. |
| `aflmain/cpa/docs/INTEGRACAO_DJANGO_PRINCIPAL.md` | Revisado quanto a fronteiras de domínio; mantido sem alteração funcional porque a Issue 08 não muda seus contratos nem tabelas. |
| `aflmain/desktop_app/README.md` | Revisado quanto a fronteiras de domínio; mantido sem alteração funcional porque a Issue 08 não muda seus contratos nem tabelas. |
| `aflmain/desktop_app/integrations/mercado_livre/README_ORIGINAL.md` | Preservado como documento/artefato de referência; não reescrever conteúdo histórico. Rastreabilidade atualizada no índice documental. |
| `aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT05.md` | Revisado; mantido porque não descreve o fluxo alterado pela Issue 08 ou registra histórico de issues anteriores. |
| `aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT06.md` | Revisado; mantido porque não descreve o fluxo alterado pela Issue 08 ou registra histórico de issues anteriores. |
| `aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT07.md` | Revisado; mantido porque não descreve o fluxo alterado pela Issue 08 ou registra histórico de issues anteriores. |
| `aflmain/docs/BIBLIA_RECONSTRUCAO.md` | Atualizado nesta entrega ou recebeu seção específica da Issue 08. |
| `aflmain/docs/CORRECAO_BUILD_E_CADASTRO.md` | Revisado; mantido porque não descreve o fluxo alterado pela Issue 08 ou registra histórico de issues anteriores. |
| `aflmain/docs/ELICITACAO_REQUISITOS_FONTE_E_DIVERGENCIAS.md` | Atualizado nesta entrega ou recebeu seção específica da Issue 08. |
| `aflmain/docs/IMPEDIMENTOS_E_SOLUCOES_DE_INTEGRACAO.md` | Atualizado nesta entrega ou recebeu seção específica da Issue 08. |
| `aflmain/docs/IMPLEMENTACAO_DESKTOP.md` | Revisado; mantido porque não descreve o fluxo alterado pela Issue 08 ou registra histórico de issues anteriores. |
| `aflmain/docs/INTEGRACAO_FERRAMENTAS_AVANCADAS.md` | Atualizado nesta entrega ou recebeu seção específica da Issue 08. |
| `aflmain/docs/MODELO_CANONICO_DADOS.md` | Atualizado nesta entrega ou recebeu seção específica da Issue 08. |
| `aflmain/docs/RENOMEACAO_SCALLORA.md` | Revisado; mantido porque não descreve o fluxo alterado pela Issue 08 ou registra histórico de issues anteriores. |
| `aflmain/docs/ROADMAP_ISSUES_COMMITS.md` | Atualizado nesta entrega ou recebeu seção específica da Issue 08. |
| `aflmain/docs/TESTES.md` | Atualizado nesta entrega ou recebeu seção específica da Issue 08. |
| `aflmain/financeiro/BIBLIA_RECONSTRUCAO.md` | Atualizado nesta entrega ou recebeu seção específica da Issue 08. |
| `aflmain/financeiro/README.md` | Atualizado nesta entrega ou recebeu seção específica da Issue 08. |
| `aflmain/financeiro/docs/BIBLIA_ORIGINAL_REFERENCIA.md` | Preservado como documento/artefato de referência; não reescrever conteúdo histórico. Rastreabilidade atualizada no índice documental. |
| `aflmain/financeiro/docs/README_ORIGINAL_REFERENCIA.md` | Preservado como documento/artefato de referência; não reescrever conteúdo histórico. Rastreabilidade atualizada no índice documental. |
| `aflmain/integrations/README.md` | Atualizado nesta entrega ou recebeu seção específica da Issue 08. |
| `aflmain/ltv/BIBLIA_RECONSTRUCAO.md` | Revisado quanto a fronteiras de domínio; mantido sem alteração funcional porque a Issue 08 não muda seus contratos nem tabelas. |
| `aflmain/ltv/README.md` | Revisado quanto a fronteiras de domínio; mantido sem alteração funcional porque a Issue 08 não muda seus contratos nem tabelas. |
| `aflmain/ltv/docs/BIBLIA_RECONSTRUCAO.md` | Revisado quanto a fronteiras de domínio; mantido sem alteração funcional porque a Issue 08 não muda seus contratos nem tabelas. |
| `aflmain/ltv/docs/INTEGRACOES_EXTERNAS.md` | Revisado quanto a fronteiras de domínio; mantido sem alteração funcional porque a Issue 08 não muda seus contratos nem tabelas. |
| `aflmain/ltv/docs/README.md` | Revisado quanto a fronteiras de domínio; mantido sem alteração funcional porque a Issue 08 não muda seus contratos nem tabelas. |
| `aflmain/ltv/integrations/README.md` | Revisado quanto a fronteiras de domínio; mantido sem alteração funcional porque a Issue 08 não muda seus contratos nem tabelas. |

## 9. Próxima issue e artefato Git

A próxima issue prevista no roadmap é **Issue 09 — Tela Avançado, catálogo de métricas e ajuda contextual**, commit sugerido `feat(advanced): padronizar métricas e explicações contextuais`. O pacote recebido não tem diretório `.git`; esta entrega fornece o código/ZIP e a mensagem de commit, mas não cria um commit Git real.
