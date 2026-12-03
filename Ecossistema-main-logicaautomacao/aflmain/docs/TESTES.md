# Plano e execução de testes — Scallora

**Atualizado em:** 29/11/2026  
**Escopo desta revisão:** Issues 01 a 11 — conta, segurança, onboarding, proveniência, integrações, métricas, dashboards, notificações, Avançado, relatórios PDF e catálogo/recomendações de produtos. O status de cada teste é separado entre implementado, executado e homologado.

## 1. Framework adotado

O projeto usa o executor nativo do Django (`django.test.TestCase` e `unittest`). Essa é a opção mais direta para a estrutura atual: a maior parte dos testes já foi escrita com as classes do Django e o executor integrado cria e destrói o banco de testes automaticamente. Não foi introduzido `pytest` nem `pytest-django`, evitando dependências e dois padrões de execução para o mesmo código.

Todos os testes de banco devem ser executados pelo executor do Django. Não rode funções de teste manualmente por importação Python.

## 2. Antes de testar

No CMD ou PowerShell, abra a pasta `aflmain` (a mesma que contém `manage.py`), ative o ambiente virtual e instale as dependências:

```bat
venv\Scripts\activate
python -m pip install -r requirements.txt
```

Configure o `.env` conforme `.env.example`. Para executar os testes localmente, o SQLite padrão é suficiente; o executor nativo do Django cria um banco temporário `test_...` e o descarta ao final.

## 3. Executar cada área isoladamente pelo CMD

Use `run_tests.cmd` na pasta `aflmain`. O script troca temporariamente `DATABASE_URL` por SQLite de teste, executa o comando solicitado e restaura as variáveis ao terminar. Assim, os testes não usam o PostgreSQL ou o SQLite operacional configurado no `.env`.

```bat
run_tests.cmd core.test_authentication.RegistrationTests
run_tests.cmd core.test_authentication.LoginTests
run_tests.cmd core.test_security
run_tests.cmd core.test_profile.ProfileTests
run_tests.cmd core.test_onboarding
run_tests.cmd metricas
run_tests.cmd core.test_profile.AccountDeletionTests
run_tests.cmd core.test_test_runner
run_tests.cmd metricas
run_tests.cmd relatorios
run_tests.cmd all
```

Os mesmos comandos podem ser chamados pelo PowerShell com `.\run_tests.cmd` (por exemplo, `.\run_tests.cmd core.test_profile.ProfileTests`). A alternativa é executar `python manage.py test ...` diretamente; nesse caso, confirme antes que `DATABASE_URL` aponta para um banco local descartável e nunca para produção. `run_tests.cmd` já faz essa proteção por você.

A tabela abaixo informa os rótulos Django correspondentes; pode ser usada diretamente no CMD/PowerShell quando o banco configurado for um banco de teste.

| Área / alteração | Comando isolado | O que a suíte cobre atualmente |
|---|---|---|
| Cadastro e política de senha (Issue 01) | `run_tests.cmd core.test_authentication.RegistrationTests` | Campos cadastrais, e-mail duplicado, confirmação e política de senha; hash BCrypt-SHA256. |
| Login e sessão (Issue 01) | `run_tests.cmd core.test_authentication.LoginTests` | Login por e-mail, contas legadas, duração da sessão, credenciais inválidas e redirecionamento seguro. |
| Segurança e TOTP (Issue 02) | `run_tests.cmd core.test_security` | Vetor RFC 6238, URI/QR de provisionamento, segredo criptografado, ativação mediante código, primeiro acesso, confiança/revogação de dispositivo, cinco falhas, lock compartilhado, token de recuperação único/expirável e isolamento multiusuário. |
| Perfil e preferências (Issue 01) | `run_tests.cmd core.test_profile.ProfileTests` | Edição de perfil, e-mail, metas, preferências, senha e foto. |
| Metas, preferências e onboarding (Issue 03) | `run_tests.cmd core.test_onboarding` | Rota autenticada, gravação central no PerfilUsuario, validação de metas/plataformas, modal de experiência, seleção de tutorial por perfil, configuração ausente/inativa, conclusão única, retorno à Home e compatibilidade de perfis antigos. |
| Exclusão de conta (Issue 01) | `run_tests.cmd core.test_profile.AccountDeletionTests` | Confirmação, relações protegidas, cascata, dados de outras contas e remoção da foto. |
| Core e ofertas | `run_tests.cmd core.tests` | Serviços de ofertas, autenticação existente, acesso protegido, templates e ranking de produtos. |
| Ferramentas integradas na Home | `run_tests.cmd core.test_advanced_tools` | Rotas namespaced, autenticação compartilhada, métricas e isolamento CPA/ROI. |
| Painel local de testes | `run_tests.cmd core.test_testing_portal` | Acesso staff, restrição a DEBUG e execução somente de suítes allowlisted. |
| Executor isolado de testes | `run_tests.cmd core.test_test_runner` | Confirma que o painel sobrescreve `DATABASE_URL` com SQLite temporário, usa apenas suítes permitidas e respeita o bloqueio fora de DEBUG. |
| API Desktop | `run_tests.cmd core.test_desktop_api` | Login da API, desafio TOTP, token vinculado a dispositivo revogável, rejeição de credenciais, ingestão e isolamento por proprietário. |
| Magalu / links de afiliado | `run_tests.cmd magalu_bot.tests.test_afiliados` | Domínios aceitos/rejeitados, extração de link e leitura de comissão. |
| Tráfego Pago (TPB) | `run_tests.cmd ads_manager.tests` | Login compartilhado, isolamento de contas, snapshots de campanhas, falha de sincronização e criptografia de tokens. |
| LTV Manager | `run_tests.cmd ltv.tests.test_importer ltv.tests.test_metrics` | Prévia/importação, idempotência, métricas, coortes, login e isolamento de aquisições. |
| CPA Manager | `run_tests.cmd cpa.tests.test_analytics cpa.tests.test_importer` | Importação CSV/XLSX, normalização, métricas, API com token e isolamento de campanhas. |
| ROI Manager | `run_tests.cmd financeiro.tests.test_frontend financeiro.tests.test_roi` | Cálculos de ROI, telas, importação e dimensões do usuário. |
| Desktop / parser Mercado Livre | `run_tests.cmd desktop_app.tests.test_ml_output` | Leitura de produtos e rejeição de saídas/links inválidos. |
| Relatórios PDF (Issue 10) | `run_tests.cmd relatorios` | Recortes de calendário, renderização PDF, seleção de métricas, geração/filas, download e isolamento por proprietário. |
| Projeto inteiro (todos os módulos catalogados) | `run_tests.cmd all` | Executa explicitamente todas as suítes listadas, inclusive os pacotes Magalu e Desktop que não são apps Django instalados. |
| Descoberta padrão do Django | `python manage.py test` | Executa a descoberta padrão nos apps instalados; não substitui o comando completo acima. |

### Executar um único caso de teste

Para investigar uma funcionalidade sem rodar o módulo inteiro, informe também a classe e o método. Exemplo:

```bat
run_tests.cmd core.test_profile.ProfileTests.test_profile_can_change_password_without_losing_session
```

## 4. Executar pela página dentro do projeto

A interface de testes é uma ferramenta de desenvolvimento e, por segurança, exige `DEBUG=True` e um usuário com `is_staff=True`. Ela não fica disponível em produção.

1. Inicie o projeto: `python manage.py runserver`.
2. Entre com um usuário staff. Para criar um, execute `python manage.py createsuperuser` e conclua o cadastro administrativo.
3. Abra `http://127.0.0.1:8000/desenvolvimento/testes/`.
4. Escolha a funcionalidade (Cadastro, Login, Segurança e 2FA, Perfil ou Exclusão de conta) ou outro módulo e clique em **Executar esta suíte**.
5. Leia o resultado e a saída do executor. **Aprovado** significa código de saída zero; **Falhou** exige analisar o primeiro erro/traceback apresentado.

Cada execução feita pela página inicia um processo separado do Django, com uma variável `DATABASE_URL` apontando para um arquivo SQLite temporário. Esse arquivo é removido ao terminar a execução. A página não recebe nomes de módulos arbitrários: somente as suítes pré-definidas neste documento podem ser chamadas.

A página executa testes automatizados, não substitui verificações de navegador que dependam de serviços externos. OAuth real, permissões Meta e operações remotas exigem credenciais e ambiente de homologação específicos.

## 5. Verificações obrigatórias para cada alteração

Toda alteração de modelo, rota, formulário, regra de negócio ou integração deve acrescentar/atualizar um caso isolado correspondente. O teste deve comprovar o comportamento válido e ao menos um cenário inválido ou limite aplicável. Além do teste de unidade, verifique o sistema Django e as migrations:

```bat
python manage.py check
python manage.py makemigrations --check --dry-run
run_tests.cmd core.test_authentication
run_tests.cmd core.test_security
run_tests.cmd core.test_profile
run_tests.cmd core.test_onboarding
run_tests.cmd core.test_test_runner
run_tests.cmd metricas
run_tests.cmd all
```

Antes de concluir uma entrega, execute também as regressões das áreas afetadas e, quando possível, a suíte completa:

```bat
run_tests.cmd all
```

Depois de confirmar o plano de migração, aplique as alterações de banco:

```bat
python manage.py migrate --plan
python manage.py migrate
```

Não use `flush`, não apague o banco local e não remova migrations para resolver falhas.

## 6. Matriz de testes obrigatórios — Issue 01

| Alteração implementada | Teste isolado obrigatório |
|---|---|
| Cadastro com nome, e-mail, nascimento, telefone e localização | `RegistrationTests.test_registration_creates_user_profile_and_bcrypt_sha256_hash` |
| Unicidade de e-mail, inclusive diferenças entre maiúsculas/minúsculas | `RegistrationTests.test_duplicate_email_is_rejected_case_insensitively` |
| Senha mínima de 8 caracteres, com número e caractere especial (cadastro e alteração no perfil) | `RegistrationTests.test_short_password_is_rejected`, `RegistrationTests.test_password_without_number_is_rejected`, `RegistrationTests.test_password_without_special_character_is_rejected` e `ProfileTests.test_profile_rejects_new_password_without_number_or_special_character` |
| Confirmação da senha | `RegistrationTests.test_mismatched_password_confirmation_is_rejected` |
| Data de nascimento e fuso horário | `RegistrationTests.test_future_birth_date_and_invalid_timezone_are_rejected` |
| Login por e-mail normalizado e compatibilidade com contas antigas em maiúsculas | `LoginTests.test_login_accepts_email_case_insensitively` e `LoginTests.test_login_accepts_legacy_mixed_case_username` |
| Lembrar sessão sem persistir senha | `LoginTests.test_remember_me_extends_session_without_persisting_password` e `LoginTests.test_session_expires_at_browser_close_when_remember_me_is_unchecked` |
| Bloqueio de redirecionamento externo após login | `LoginTests.test_external_next_url_is_not_allowed` |
| Compatibilidade com hashes PBKDF2 existentes | `LoginTests.test_legacy_pbkdf2_hash_is_accepted_and_upgraded_after_login` |
| Alteração de nome, telefone, nascimento, metas e preferências | `ProfileTests.test_profile_updates_personal_data_goals_and_preferences` |
| Atualização de e-mail também atualiza o identificador de login | `ProfileTests.test_profile_email_change_updates_username_and_email` |
| Rejeição de e-mail pertencente a outra conta | `ProfileTests.test_profile_rejects_email_already_used_by_another_account` |
| Validação de metas e data futura | `ProfileTests.test_profile_rejects_negative_goals_and_future_birth_date` |
| Alteração de senha preservando a sessão corrente | `ProfileTests.test_profile_can_change_password_without_losing_session` |
| Confirmação da nova senha | `ProfileTests.test_profile_rejects_mismatched_new_password` |
| Upload, validação e remoção de foto | `ProfileTests.test_profile_accepts_valid_uploaded_photo`, `ProfileTests.test_profile_rejects_non_image_upload` e `ProfileTests.test_profile_can_remove_existing_photo` |
| Validação do fuso no perfil | `ProfileTests.test_profile_rejects_invalid_timezone` |
| Exclusão protegida por senha e confirmação explícita | `AccountDeletionTests.test_wrong_password_does_not_delete_account`, `AccountDeletionTests.test_missing_confirmation_does_not_delete_account` |
| Exclusão em cascata, relações `PROTECT` e preservação de dados de outras contas | `AccountDeletionTests.test_account_deletion_cascades_owned_core_cpa_ltv_roi_data_only` (inclui produto, marketplace, canal e campanha do ROI) |
| Limpeza do arquivo da foto ao excluir a conta | `AccountDeletionTests.test_account_deletion_removes_profile_photo_after_commit` |
| Exclusão somente por POST | `AccountDeletionTests.test_account_deletion_rejects_get` |

## 7. Matriz de testes obrigatórios — Issue 02

| Critério da Issue 02 | Teste automatizado |
|---|---|
| Vetor TOTP SHA-1 da RFC 6238 e formato padrão `otpauth://` | `TOTPPrimitiveTests.test_rfc6238_sha1_vector_at_59_seconds`, `TOTPPrimitiveTests.test_provisioning_uri_is_standard_otpauth_totp` |
| Rejeição de código inválido/expirado e contador reutilizado | `TOTPPrimitiveTests.test_invalid_and_expired_codes_are_rejected`, `TOTPPrimitiveTests.test_replayed_counter_is_rejected` |
| Segredo protegido em repouso | `AccountSecurityTests.test_totp_secret_is_encrypted_at_rest` |
| Primeiro acesso exige segundo fator antes de criar sessão | `AccountSecurityTests.test_first_login_on_new_browser_requires_totp_before_authentication` |
| Dispositivo confiável e revogação | `AccountSecurityTests.test_browser_can_be_trusted_and_skip_the_next_totp_challenge`, `AccountSecurityTests.test_revoking_browser_device_requires_totp_again`, `AccountSecurityTests.test_expired_trusted_device_is_not_accepted`, `AccountSecurityTests.test_user_cannot_revoke_another_accounts_device` |
| Configuração exige senha e confirmação de código TOTP | `AccountSecurityTests.test_setup_requires_password_then_valid_totp_confirmation` |
| Cinco falhas resultam em bloqueio persistente e visível a outro cliente | `AccountSecurityTests.test_fifth_wrong_password_locks_shared_account_and_sends_recovery_email`, `AccountSecurityTests.test_five_invalid_totp_codes_lock_login_and_request_recovery` |
| Token de liberação é armazenado como hash, de uso único e não autentica | `AccountSecurityTests.test_recovery_token_is_hashed_one_time_and_does_not_authenticate`, `AccountSecurityTests.test_expired_recovery_token_is_rejected` |
| Eventos não armazenam segredo/código | `AccountSecurityTests.test_security_events_never_have_secret_or_code_fields` |
| Desktop exige TOTP e token vinculado a dispositivo revogável | `DesktopTwoFactorTests.test_desktop_api_requires_totp_and_binds_token_to_revocable_device` |

**Status de execução desta entrega:** os testes foram adicionados e incluídos nos comandos, mas não foram executados nesta sessão. O ambiente disponível não possui Django e dependências do projeto, e a instalação não pôde ser obtida por indisponibilidade de rede/DNS. Só marque os casos como aprovados após executá-los localmente com `pip install -r requirements.txt` e as verificações obrigatórias.

## 8. Matriz de testes obrigatórios — Issue 03

| Critério da Issue 03 | Teste automatizado |
|---|---|
| Preferências iniciais persistidas no perfil do usuário autenticado e isoladas de outras contas | `OnboardingTests.test_preferences_are_saved_to_the_authenticated_users_profile`, `OnboardingTests.test_another_users_preferences_are_not_modified` |
| Campos opcionais não geram valores presumidos | `OnboardingTests.test_optional_preferences_can_be_saved_without_inventing_values` |
| Valores negativos e plataformas não cadastradas rejeitados | `OnboardingTests.test_negative_amounts_and_unknown_platform_are_rejected` |
| Modal de experiência exibido após salvar preferências | `OnboardingTests.test_preferences_are_saved_to_the_authenticated_users_profile` |
| Iniciante redirecionado ao tutorial correspondente | `OnboardingTests.test_beginner_is_redirected_to_configured_beginner_tutorial` |
| Usuário experiente redirecionado ao tutorial correspondente | `OnboardingTests.test_experienced_user_is_redirected_to_configured_experienced_tutorial` |
| Ausência ou desativação de tutorial não bloqueia conclusão nem afirma abertura de vídeo | `OnboardingTests.test_missing_tutorial_does_not_block_completion_or_claim_a_video_was_sent`, `OnboardingTests.test_inactive_tutorial_is_not_used` |
| Onboarding concluído não reaparece | `OnboardingTests.test_completed_onboarding_does_not_repeat` |
| Home retoma onboarding pendente | `OnboardingTests.test_home_redirects_new_account_until_onboarding_is_completed` |
| Preferências continuam editáveis em Perfil | `OnboardingTests.test_profile_preferences_remain_editable_after_onboarding` |
| Perfis anteriores não são forçados a repetir o onboarding | `OnboardingTests.test_old_profiles_default_to_completed_and_are_not_forced_through_onboarding` |
| URL do tutorial limitada a HTTP/HTTPS | `OnboardingTutorialValidationTests.test_tutorial_rejects_non_http_url` |

## 9. Interpretação e limites de cobertura

A matriz do item 3 inclui **todos os módulos de teste automatizados encontrados nesta versão do ZIP**: Core, API Desktop, Magalu, TPB, LTV, CPA, ROI e parser Desktop. Como Magalu e Desktop possuem pacotes de testes que não estão em `INSTALLED_APPS`, a suíte completa usa rótulos explícitos; o comando padrão `python manage.py test` sozinho não garante a execução desses pacotes. As suítes testam os comportamentos indicados na tabela, não comprovam todos os cenários possíveis de cada módulo nem substituem um teste de aceitação operacional com serviços externos reais.

Ao adicionar uma funcionalidade, inclua o teste novo na suíte apropriada, atualize esta matriz e disponibilize o comando isolado correspondente. Não declare cobertura de um fluxo se ele não tiver um teste executável.

## 10. Regras para dados de teste

- Use usuários, produtos, contas e credenciais fictícios.
- Não use tokens de produção, cookies pessoais ou banco de produção nos testes.
- Mocke chamadas externas nos testes automatizados; não dispare publicações reais nem alterações em plataformas externas.
- O teste deve criar seus próprios dados e não depender de ordem de execução.
- Prefira `TestCase` quando houver interação com banco e `SimpleTestCase` para funções sem banco.
- Garanta que dados de um usuário não sejam visíveis, alteráveis ou excluídos por outro usuário.

## 11. Matriz de testes — Issue 04: modelo canônico e proveniência

| Área / critério | Teste incluído |
|---|---|
| Mesma identidade externa no mesmo objeto é idempotente | `DataProvenanceTests.test_same_external_identity_is_idempotent_for_same_business_record` |
| Não reatribuir ID externo a outro objeto | `DataProvenanceTests.test_external_identity_cannot_be_reassigned_to_another_record` |
| Escopo de fonte/plataforma e conta | `DataProvenanceTests.test_external_identity_is_scoped_by_source_and_platform`, `test_queries_are_scoped_to_user`, `test_user_cannot_register_anothers_record` |
| Não inventar dedupe sem ID/chave estável | `DataProvenanceTests.test_missing_external_identity_does_not_create_an_invented_dedupe_key`, `test_invalid_deduplication_key_is_rejected` |
| Consulta por identidade exata e estado de qualidade | `DataProvenanceTests.test_explicit_deduplication_key_can_be_looked_up_without_value_matching`, `test_duplicate_status_must_point_to_canonical_record_in_same_account`, `test_quality_summary_reports_counts_for_current_user` |
| Proveniência do catálogo Magalu e link afiliado | `DataProvenanceTests.test_collector_persists_product_and_affiliate_link_provenance` |
| Ingestão desktop com proveniência do produto/link e FK | `DesktopApiTests.test_desktop_product_ingest_records_provenance_and_affiliate_relation` em `core.test_desktop_api` |
| Vínculo com FK, evidência, escopo e autorrelacionamento | suíte `DataRelationshipTests` em `core.test_data_provenance` |
| Remoção de metadados quando o objeto de negócio é excluído | `DataRelationshipTests.test_deleting_business_record_removes_generic_metadata` |
| Conta/campanha do TPB vindas da Meta | teste de sincronização com mock em `ads_manager.tests` |
| Importação CPA e vínculo campanha → agregado | `ImportProvenanceTests.test_confirmed_csv_row_creates_aggregate_provenance_and_campaign_relation` em `cpa.tests.test_importer` |
| Comissão LTV, ID externo e aquisição vinculada somente por FK exata | `ltv.tests.test_importer` — casos de proveniência adicionados à suíte de importação |
| Despesa ROI automática/manual com identidade hash de arquivo + linha; pedido/transação da comissão | `ROIImportProvenanceTests` em `financeiro.tests.test_provenance` e `test_manual_expense_import_uses_file_and_row_and_is_idempotent` |
| Linhas iguais de despesas preservadas como eventos importados separados | `ROIImportProvenanceTests.test_identical_expense_rows_remain_distinct_by_file_line_identity` |

**Comandos isolados recomendados:**

Na página de desenvolvimento **`/desenvolvimento/testes/`**, a suíte **Dados** (chave interna `dados`) reúne os testes da camada central e dos adaptadores Magalu, Desktop, TPB/Meta, CPA, LTV e ROI. A suíte fica disponível somente em `DEBUG=True` e executa em SQLite temporário; não deve ser habilitada em produção.

```bat
run_tests.cmd core.test_data_provenance
run_tests.cmd cpa.tests.test_importer
run_tests.cmd ltv.tests.test_importer
run_tests.cmd ads_manager.tests
run_tests.cmd financeiro.tests.test_provenance
run_tests.cmd all
```

**Estado de execução em 27/11/2026:** testes foram adicionados e registrados no executor, mas não foram executados nesta sessão por ausência de Django no ambiente. AST/sintaxe Python não substitui execução Django, criação real do banco, verificação de migration ou comportamento transacional. Não marcar os casos como aprovados até executar os comandos em ambiente com dependências instaladas.

### Escopo que estes testes não provam

- Não testam chamadas reais à API Meta nem credenciais de produção; integração externa é mockada.
- Não criam eventos individuais de clique, visitante, venda ou conversão que não existem nos modelos atuais.
- Não provam conciliação financeira entre os modelos ROI/LTV/CPA. Essa regra depende das decisões de negócio e integrações das Issues 05 e 06.
- Não fazem backfill histórico nem provam que arquivos antigos sem identificador possam ser deduplicados com segurança.



## 12. Matriz de testes — Issue 05: Central de Integrações

| Critério / cenário | Teste adicionado |
|---|---|
| POST de token OAuth não sofre retry; GET seguro repete até o limite configurado | `IntegrationHttpPolicyTests.test_oauth_post_is_not_retried_after_transient_http_error`; `test_safe_get_retries_transient_http_errors_with_limit` |
| Página exige autenticação, carrega tutoriais e restringe por usuário | `IntegrationHubTests.test_dashboard_requires_login_and_is_scoped_to_authenticated_user` |
| Shopee não é exposta como API ativa; a referência exibida é para instruções manuais oficiais | `IntegrationHubTests.test_shopee_and_unavailable_capabilities_are_not_reported_as_active` |
| Link Amazon aceita somente host HTTPS Amazon Brasil e Partner Tag exato | `IntegrationHubTests.test_amazon_link_requires_official_host_and_exact_partner_tag` |
| Chamada GetItems usa ASIN, marketplace, token e Partner Tag configurados; retry de POST de leitura é explícito | `IntegrationHubTests.test_amazon_get_items_uses_asin_marketplace_and_partner_tag` |
| Tela de produtos só persiste link efetivamente retornado pela API e registra proveniência/relação | `IntegrationHubTests.test_amazon_products_screen_persists_only_api_returned_validated_affiliate_link` |
| Importação exige ID externo e BRL | `IntegrationHubTests.test_historical_import_requires_external_id_and_explicit_brl` |
| Mesmo arquivo/provedor/usuário não cria outra prévia nem duplicata | `IntegrationHubTests.test_same_historical_file_creates_only_one_preview_and_one_commit` |
| ID externo repetido dentro do mesmo arquivo é bloqueado na prévia | `IntegrationHubTests.test_duplicate_external_ids_inside_one_file_are_rejected_in_preview` |
| Tokens são cifrados no banco e recuperáveis com chave configurada | `IntegrationHubTests.test_marketplace_tokens_are_encrypted_in_database` |
| Paginação simulada Magalu é idempotente e pedido seller não cria comissão LTV | `MagaluSellerSyncTests.test_sync_is_idempotent_and_keeps_seller_orders_separate_from_commissions` |
| Checkpoint falho antigo não é retomado após sucesso mais recente; última falha é retomada | `MagaluResumeViewTests.test_old_failed_checkpoint_is_not_resumed_after_newer_success`; `test_latest_failed_checkpoint_is_resumed` |
| Estados de link e ownership do produto são explícitos | `MagaluSellerSyncTests.test_link_action_state_is_explicit_and_user_owned` |
| Preço Mercado Livre preserva milhar/centavos com `Decimal` | `desktop_app.tests.test_ml_output`: três casos de parser |

**Comandos:**

```bat
run_tests.cmd integrations.tests
run_tests.cmd desktop_app.tests.test_ml_output
run_tests.cmd all
```

**Resultado desta preparação:** `python -m unittest desktop_app.tests.test_ml_output -v` — **3 testes aprovados**. `python -m compileall` do projeto — **sem erros de sintaxe**. Testes Django `integrations.tests`, regressão, `manage.py check`, `makemigrations --check --dry-run`, `migrate --plan` e aplicação de migrations — **NÃO EXECUTADOS**, porque Django não está instalado no ambiente desta preparação. Não interpretar a ausência de execução como aprovação.

**APIs externas:** OAuth/refresh, `GetItems` Amazon e pedidos seller Magalu não foram testados com contas/credenciais reais nesta entrega: **NÃO TESTADA, EXIGE API**. Mercado Livre só tem código de OAuth/`users/me` e tutorial de link manual; Shopee tem instruções oficiais para geração manual no Portal/App, sem conector técnico. Os testes automatizados usam mocks e não podem confirmar escopos, contrato de resposta, limites ou elegibilidade de afiliado em produção.

### Critérios que permanecem não cobertos pela Issue 05

- API real e consentimento/escopo por conta/tenant.
- Layouts reais de exportação nativos de cada marketplace; somente modelo Scallora está aceito.
- Webhooks, sincronização em tempo real RNF010, worker, retries distribuídos e rate limit global.
- Eventos individuais clique/visitante/conversão/venda e atribuição CPA/ROI/LTV.
- Conversão multi-moeda, regras financeiras e conciliação de comissões.
- Requisições de revogação remota; o botão remove apenas credenciais locais.


## 13. Matriz de testes — Issue 06: métricas e semântica financeira

| Critério / cenário | Teste adicionado | Status nesta preparação |
|---|---|---|
| Percentuais usam duas casas e arredondamento `ROUND_HALF_UP` | `CentralMetricFormulaTests.test_percentage_uses_half_up_and_two_decimal_places` | Implementado; Django não executado |
| Razões tratam numerador/denominador ausente e denominador zero | `CentralMetricFormulaTests.test_ratio_rejects_missing_or_zero_denominator` | Implementado; Django não executado |
| ROI aplica lucro operacional / investimento × 100 e admite resultado negativo | `CentralMetricFormulaTests.test_roi_uses_net_profit_over_investment` | Implementado; Django não executado |
| CPA, ROI e LTV mantêm fontes e somas separadas | `MetricsSnapshotTests.test_snapshot_keeps_cpa_roi_and_ltv_as_separate_sources` | Implementado; Django não executado |
| Checkout/visitantes não são inferidos a partir de cliques | `MetricsSnapshotTests.test_missing_visitors_and_checkouts_are_not_inferred_from_clicks` | Implementado; Django não executado |
| CTR não é calculado quando algum registro não possui impressões | `MetricsSnapshotTests.test_ctr_is_not_calculated_if_any_record_lacks_impressions` | Implementado; Django não executado |
| Receita/ticket/vendas exigem ID estável homogêneo e `sale_value` completo | `MetricsSnapshotTests.test_sales_metrics_require_stable_id_and_sale_value_for_every_approved_row` | Implementado; Django não executado |
| Link ativo exige `status=OK` e URL não vazia | `MetricsSnapshotTests.test_active_links_require_confirmed_status_and_nonempty_url` | Implementado; Django não executado |
| Ausência de fonte (`no_data`) é diferente de denominador zero (`undefined`) | `MetricsSnapshotTests.test_zero_denominator_is_undefined_but_an_empty_source_is_no_data` | Implementado; Django não executado |
| ROI não é divulgado como completo sem lançamentos aprovados e despesas | `MetricsSnapshotTests.test_roi_is_not_reported_as_complete_when_a_financial_input_is_missing` | Implementado; Django não executado |
| LTV sem comissão aprovada atribuída não é apresentado como zero | `MetricsSnapshotTests.test_ltv_requires_at_least_one_attributed_approved_commission` | Implementado; Django não executado |
| Taxa de reembolso não recebe fórmula inventada | `MetricsSnapshotTests.test_refund_rate_is_not_guessed_without_approved_formula` | Implementado; Django não executado |
| Filtro de nicho no ROI limita comissões, despesas e métricas de venda | `MetricsSnapshotTests.test_roi_niche_filter_limits_both_commissions_and_expenses` | Implementado; Django não executado |
| Cards da Home usam gasto CPA, conversões e estados centralizados, preservando zero real e distinguindo ausência | `MetricsSnapshotTests.test_home_kpis_expose_ad_spend_and_conversion_states` | Implementado; Django não executado |
| Dashboard ROI diferencia ausência de qualquer lançamento de zero observado e não divulga resultado/ROI com cobertura incompleta | `FrontendSmokeTests.test_dashboard_does_not_present_empty_financial_inputs_as_zero`, `FrontendSmokeTests.test_dashboard_marks_result_insufficient_when_expense_or_commission_is_missing`, `FrontendSmokeTests.test_zero_investment_is_undefined_not_break_even` | Implementado; Django não executado |
| Dashboard CPA mostra ausência sem registros e preserva zero quando existe PerformanceRecord | `MetricsTests.test_empty_dashboard_distinguishes_missing_data_from_zero`, `MetricsTests.test_dashboard_preserves_observed_zero_values_when_records_exist` | Implementado; Django não executado |
| Dashboard, relatórios e análise LTV não exibem LTV zero sem comissão aprovada atribuída | `LTVViewTests.test_ltv_is_not_displayed_as_zero_without_attributed_approved_commission`, `LTVViewTests.test_ltv_reports_and_analysis_keep_missing_values_unavailable` | Implementado; Django não executado |

**Execução recomendada:**

```bat
run_tests.cmd metricas
run_tests.cmd cpa
run_tests.cmd roi
run_tests.cmd ltv
run_tests.cmd all
```

**Resultado desta preparação:** os arquivos Python alterados passaram por compilação sintática. A suíte `metricas` e as suítes Django relacionadas **NÃO EXECUTADAS neste ambiente**, pois Django não está instalado. `manage.py check`, `makemigrations --check --dry-run`, testes de banco e benchmark de filtros também **NÃO EXECUTADOS**. Não considerar os testes adicionados como aprovados até executá-los localmente.

**Fora do que os testes provam:** checkout/visitantes/reembolso, conciliação entre CPA/ROI/LTV, moeda estrangeira, fuso horário por usuário, API real, performance em carga e definição final de lucro líquido continuam pendentes de dados, decisões ou ambiente próprios.


## 14. Matriz de testes — Issue 07: Visão Panorâmica

| Cenário | Teste adicionado | Status nesta preparação |
|---|---|---|
| Termômetro vermelho/amarelo/verde a partir de retorno, custo e meta | `PanoramaPureLogicTests.test_financial_thermometer_red_yellow_and_green_thresholds` | Adicionado; Django não executado |
| Intervalo que cruza mês não é comparado com meta mensal | `PanoramaPureLogicTests.test_monthly_thermometer_refuses_cross_month_period` | Adicionado; Django não executado |
| Home renderiza filtros, gráfico, termômetro e indicadores | `PanoramaDashboardTests.test_home_renders_global_filters_and_panorama_sections` | Adicionado; render real não executado |
| Opções de filtro são exclusivas do usuário autenticado | `PanoramaDashboardTests.test_filter_options_are_scoped_to_authenticated_user` | Adicionado; Django não executado |
| Histórico ilimitado inclui CPA antigo e não usa default de 30 dias | `PanoramaDashboardTests.test_all_history_disables_cpa_last_30_days_default` | Adicionado; Django não executado |
| Vendas ROI e cliques CPA permanecem séries distintas | `PanoramaDashboardTests.test_chart_keeps_sales_and_clicks_separate` | Adicionado; Django não executado |
| Registro financeiro sem produto impede subtotal por nicho apresentado como completo | `PanoramaDashboardTests.test_niche_filter_does_not_show_unclassified_financial_records_as_complete` | Adicionado; Django não executado |
| Ranking exige FK de produto e enriquecimento usa URL idêntica | `PanoramaDashboardTests.test_best_product_requires_explicit_product_links_and_exact_catalog_url` | Adicionado; Django não executado |
| Data de produto e data de link são aplicadas em seus próprios registros | `PanoramaDashboardTests.test_catalog_products_and_active_links_use_their_own_period_dates` | Adicionado; Django não executado |
| Data inválida e rótulo de outra conta falham fechados | `PanoramaDashboardTests.test_filter_validation_rejects_foreign_platform_and_invalid_date` | Adicionado; Django não executado |

**Comandos:** `run_tests.cmd dashboard` (também `python manage.py test core.test_dashboard`). Para regressões de domínio, executar também `run_tests.cmd metricas`, `run_tests.cmd cpa`, `run_tests.cmd roi` e `run_tests.cmd ltv`; por fim `run_tests.cmd all`.

**Verificações executadas nesta preparação:** 192 arquivos Python passaram em `compile()`/AST; 53 templates passaram pela verificação estrutural de blocos; `python -m unittest discover -s desktop_app/tests -v` — 3 testes aprovados; quatro asserções isoladas das fórmulas puras `core.metrics` passaram.

**Não executados nesta preparação:** Django não está instalado (`ModuleNotFoundError: No module named 'django'`). Logo, testes Django desta Issue, renderização real de templates, `manage.py check`, `makemigrations --check --dry-run`, integração com banco e benchmark RNF008 não foram executados. As verificações estáticas e os testes desktop isolados não substituem essas validações. Não houve migration adicionada nesta Issue.

**Limite dos testes:** nenhuma evidência de performance menor que 2 segundos; nenhum teste WebSocket/tempo real; a tela independente Métricas/Produtos ainda não consome um estado global compartilhado; lucro líquido global e taxa de conversão por visitante continuam indisponíveis por falta de regra/eventos.

## 15. Matriz de testes — Issue 08: Central de Notificações

| Cenário | Teste adicionado | Estado desta preparação |
|---|---|---|
| Prejuízo só ocorre na transição positiva → negativa | `NotificationServiceTests.test_loss_is_created_only_on_profitable_to_negative_transition` | Adicionado; Django não executado |
| Primeiro snapshot negativo não cria falso alerta | `NotificationServiceTests.test_initial_negative_snapshot_does_not_generate_loss_alert` | Adicionado; Django não executado |
| Meta gera no máximo um alerta por mês com dados completos | `NotificationServiceTests.test_monthly_goal_uses_approved_commissions_and_creates_one_event_per_month` | Adicionado; Django não executado |
| Meta só alerta na condição verde do termômetro (retorno cobre custo e meta) | `NotificationServiceTests.test_goal_alert_requires_the_same_green_thermometer_condition` | Adicionado; Django não executado |
| Dados insuficientes não viram zero nem geram aviso | `NotificationServiceTests.test_insufficient_financial_inputs_do_not_become_zero_or_alert` | Adicionado; Django não executado |
| Falhas de integração se agregam até sucesso e nova falha abre outro episódio | `NotificationServiceTests.test_integration_failures_are_grouped_until_success_then_new_episode_is_created` | Adicionado; Django não executado |
| Falhas de contas/AdAccounts diferentes não resolvem umas às outras | `NotificationServiceTests.test_integration_episodes_are_scoped_to_connection_or_external_account` | Adicionado; Django não executado |
| Erro de importação histórica local não é classificado como falha de conexão | `NotificationServiceTests.test_local_historical_file_import_failure_does_not_claim_connection_failure` | Adicionado; Django não executado |
| `IntegrationSyncRun.finish` publica no on_commit | `NotificationServiceTests.test_integration_sync_run_finish_emits_notification_after_commit` | Adicionado; Django não executado |
| Usuário não abre nem altera notificação de outro usuário | `NotificationServiceTests.test_other_users_cannot_read_or_modify_notification` | Adicionado; Django não executado |
| Marcar todas como lidas altera somente os registros do usuário e mantém histórico | `NotificationServiceTests.test_mark_all_read_updates_records_and_history_only_for_owner` | Adicionado; Django não executado |
| Somente aviso de prejuízo pode entrar na fila de e-mail | `NotificationEmailOutboxTests.test_only_loss_notifications_can_be_queued_for_email` | Adicionado; Django não executado |
| Um e-mail por usuário a cada janela de sete dias persiste no banco | `NotificationEmailOutboxTests.test_one_email_per_user_per_seven_days_is_persistent` | Adicionado; Django não executado |
| Falha SMTP mantém aviso e permite retry; não guarda texto bruto da exceção | `NotificationEmailOutboxTests.test_email_failure_does_not_delete_notification_and_is_retryable` | Adicionado; Django não executado |
| Conta sem e-mail não remove alerta e finaliza outbox | `NotificationEmailOutboxTests.test_invalid_email_outbox_is_failed_without_erasing_notification` | Adicionado; Django não executado |

**Comandos adicionados:** `run_tests.cmd notificacoes` executa `notifications.tests`; `run_tests.cmd all` inclui esse módulo. Também estão disponíveis `python manage.py test notifications.tests` e `python manage.py test notifications.tests.NotificationServiceTests.test_loss_is_created_only_on_profitable_to_negative_transition`.

**Migrations/ambiente:** a migration `notifications.0001_initial` é nova e aditiva. A conferência estática identificou dependências locais existentes e ausência de ciclo no grafo dos apps do projeto; os cinco modelos foram comparados aos campos da migration; `core.0013` também depende do app Django `contenttypes`. Como Django não está instalado nesta preparação (`ModuleNotFoundError`), `python manage.py check`, `makemigrations --check --dry-run`, `showmigrations`, `migrate --plan`, `migrate` e todos os testes Django estão **NÃO EXECUTADOS**. Não afirmar que migrate foi executado ou homologado.

**E-mail e integrações:** SMTP real **NÃO TESTADO, EXIGE SMTP configurado**. Execuções OAuth, Magalu, Mercado Livre, Amazon, Shopee e API Meta reais **NÃO TESTADAS, EXIGEM API/credenciais**. Testes com mocks cobrem somente o contrato local. Para deploy, executar a matriz completa descrita em `AUDITORIA_DOCUMENTAL_COMMIT08.md`.

## 16. Matriz de testes — Issue 09: Tela Avançado e ajuda contextual

| Cenário | Teste adicionado | Estado nesta preparação |
|---|---|---|
| Catálogo projeta snapshot sem recalcular nem alterar o valor central | `AdvancedMetricCatalogPureTests.test_catalog_projects_the_central_snapshot_without_recalculating` | Adicionado; Django não executado |
| Todas as 12 métricas possuem nome completo, explicação e regra/fórmula contextual | `AdvancedMetricCatalogPureTests.test_catalog_has_full_names_and_contextual_help_for_every_metric` | Adicionado; Django não executado |
| Página Avançado exige autenticação | `AdvancedMetricsViewTests.test_advanced_page_requires_authentication` | Adicionado; Django não executado |
| Tela renderiza os 12 indicadores, estados e ajuda | `AdvancedMetricsViewTests.test_advanced_page_displays_all_requested_indicators_and_help` | Adicionado; render real não executado |
| Tela reutiliza filtro de período da Visão Panorâmica | `AdvancedMetricsViewTests.test_advanced_page_reuses_global_period_filter` | Adicionado; Django não executado |

**Comandos:**

```bat
run_tests.cmd avancado
run_tests.cmd metricas
run_tests.cmd all
```

**Validação desta preparação:** fontes Python devem passar em AST/compilação sintática; templates são inspecionados estruturalmente. A execução dos testes acima, o carregamento de URLs/templates pelo Django e o acesso ao banco **NÃO EXECUTADOS** nesta preparação porque Django não está instalado (`ModuleNotFoundError: No module named 'django'`).

**Migrations:** a Issue 09 não cria nem altera models; não há migration nova esperada. Ainda assim, executar `python manage.py makemigrations --check --dry-run`, `python manage.py migrate --plan` e `python manage.py migrate` no ambiente atualizado para confirmar o estado completo do projeto após as Issues anteriores. Nesta sessão esses comandos **NÃO EXECUTADOS**.

**Limites:** testes não provam a existência de eventos de checkout/visitante, quantidade de unidades, regra de reembolso, composição de lucro líquido, compatibilidade visual de todos os browsers nem atendimento do tempo RNF008. Não é necessário conectar APIs reais para renderizar a tela; coleta real de dados ausentes **não testada, exige fonte/API compatível**.


## 17. Matriz de testes — Issue 10: Relatórios PDF configuráveis

| Cenário | Teste adicionado | Estado nesta preparação |
|---|---|---|
| Recorte diário representa um único dia | `ReportPeriodTests.test_daily_period_is_single_day` | Adicionado; Django não executado |
| Semana começa segunda e termina domingo, sem consultar o futuro | `ReportPeriodTests.test_week_uses_monday_and_sunday` | Adicionado; Django não executado |
| Mês/ano respeitam calendário e truncam em hoje | `ReportPeriodTests.test_month_and_year_stop_at_today` | Adicionado; Django não executado |
| Período desconhecido ou data futura são rejeitados | `ReportPeriodTests.test_future_or_unknown_period_is_rejected` | Adicionado; Django não executado |
| Valor indisponível não vira zero; moeda/percentual têm formato pt-BR | `PDFRendererTests.test_value_format_preserves_unavailable_as_dash` | Adicionado; lógica verificada em smoke test puro |
| Renderizador produz PDF | `PDFRendererTests.test_pdf_output_has_pdf_signature` | Adicionado; smoke test direto ReportLab aprovou assinatura `%PDF-1.4` |
| Histórico requer autenticação e lista somente relatórios do usuário | `ReportAccessTests.test_history_requires_login` / `test_history_only_lists_current_user_reports` | Adicionados; Django não executado |
| Proprietário baixa o PDF com cache privado | `ReportAccessTests.test_owner_can_download_report` | Adicionado; Django não executado |
| Outro usuário não baixa nem repete relatório | `test_other_user_cannot_download_report` / `test_other_user_cannot_retry_report` | Adicionados; Django não executado |
| Armazenamento não oferece URL pública | `ReportAccessTests.test_report_file_has_no_public_url` | Adicionado; Django não executado |
| Exclusão do relatório remove o arquivo privado | `ReportAccessTests.test_deleting_report_removes_private_pdf_file` | Adicionado; Django não executado |
| Diretório privado dentro ou acima das raízes públicas é rejeitado | `PrivateStorageConfigurationTests.test_rejects_private_root_inside_public_media` / `test_rejects_private_root_that_contains_public_roots` | Adicionados; Django não executado |
| Nenhuma métrica ou chave arbitrária é aceita | `test_generation_rejects_empty_metric_selection` / `test_generation_rejects_unknown_metric_key` | Adicionados; Django não executado |
| Geração grava os indicadores selecionados e o recorte | `test_generation_queues_only_allowed_selected_metrics` | Adicionado; Django não executado |
| Relatório em falha pode ser reenfileirado pelo proprietário | `test_failed_report_can_be_requeued_by_owner` | Adicionado; Django não executado |

**Total de casos adicionados para a Issue 10:** 19 (4 recortes de calendário, 2 renderização/formatação, 2 configuração do armazenamento privado e 11 fluxos de acesso/criação/retry/limpeza). Todos foram adicionados ao módulo `reports.tests`; a execução Django segue pendente.

**Comandos:**

```bat
run_tests.cmd relatorios
python manage.py test reports.tests
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate --plan
python manage.py migrate
```

**Migrations:** a migration `reports.0001_initial` cria `PDFReport` e depende de `AUTH_USER_MODEL`. Não edita migrations históricas. A conferência estática compara todos os 14 campos explícitos do modelo com os 14 campos declarados na migration (além do `id` automático), e confere o índice `reports_user_st_dt_idx`. Nesta preparação não há Django instalado (`ModuleNotFoundError: No module named 'django'`); logo `check`, `makemigrations --check`, `migrate --plan`, `migrate`, carregamento de URL/template e testes Django estão **NÃO EXECUTADOS**. Não afirmar homologação do banco antes de executar esses comandos no ambiente com requirements.

**RNF017:** o limite de 30 segundos permanece **NÃO TESTADO, EXIGE BENCHMARK**. `DEC-05` ainda não define massa, tamanho de relatório, hardware, concorrência nem percentil de latência. O smoke test ReportLab apenas confirmou que um PDF válido pode ser renderizado; não mede consulta ORM nem tempo ponta a ponta.

**Worker:** `REPORTS_PROCESS_INLINE=True` por padrão. Com `False`, agendar `python manage.py process_pdf_reports --limit 25 --requeue-stale-minutes 60`. O comando, o volume privado e o backup precisam ser homologados no ambiente de produção.


## 18. Matriz de testes — Issue 11: catálogo e recomendações personalizadas

| Cenário | Teste adicionado | Estado nesta preparação |
|---|---|---|
| Comissão fixa ou estimada pelo preço × percentual; ausência permanece ausente | `RecommendationServiceTests.test_commission_per_sale_is_estimated_only_with_price_and_rate` | Adicionado; Django não executado |
| Score explica nicho, plataforma e metas | `test_personalized_score_explains_niche_platform_and_goals` | Adicionado; Django não executado |
| Categorias/marketplaces do portfólio afiliado ativo entram no contexto | `test_recommendation_uses_owned_active_affiliate_portfolio_as_context` | Adicionado; Django não executado |
| Produtos com link `OK` ou `REVISAR` e produtos de outro dono não entram no ranking | `test_recommendations_exclude_valid_affiliate_links_and_other_users` | Adicionado; Django não executado |
| Mudança de nicho/plataformas invalida assinatura de cache | `test_profile_change_invalidates_recommendation_cache` | Adicionado; Django não executado |
| Inclusão de link pendente invalida cache e remove recomendação | `test_pending_affiliate_link_invalidates_cache_and_removes_product` | Adicionado; Django não executado |
| Alteração de histórico de preços invalida cache e pontua queda observada | `test_price_history_change_invalidates_cache` | Adicionado; Django não executado |
| Tela autenticada exibe somente catálogo do próprio usuário | `ProductCatalogViewTests.test_products_page_shows_owned_catalog_and_not_other_users_products` / `test_products_page_requires_login` | Adicionado; Django não executado |
| Página distingue vendas sem fonte de zero informado | `test_missing_sales_are_displayed_as_missing_not_zero` | Adicionado; Django não executado |
| Catálogo pagina e mantém total/contagem de itens | `test_catalog_is_paginated_without_losing_total_count` | Adicionado; Django não executado |
| API Desktop salva descrição e zero explícito | `DesktopCatalogMetadataTests.test_desktop_ingest_preserves_description_and_explicit_zero_sales` | Adicionado; Django não executado |
| API Desktop não inventa venda quando campo ausente | `test_desktop_ingest_does_not_turn_missing_sales_into_zero` | Adicionado; Django não executado |

**Total de casos da Issue 11:** 15 métodos no arquivo `core/test_issue11_products.py`. O executor `run_tests.cmd produtos` inclui o módulo novo, `integrations.tests` e `core.test_desktop_api`; o executor global e a página de suítes incluem o módulo Issue 11. Testes Django ainda **NÃO EXECUTADOS** por ausência do pacote Django nesta preparação.

**Migrations:** `core.0014_issue11_product_catalog_personalization` é aditiva e depende de `core.0013_data_provenance_and_relationships`. A operação `RunPython` converte zeros herdados de `vendas_count` em `NULL`, porque o valor antigo era somente o default e não havia fonte de escrita; o reverse restaura o zero. Executar `makemigrations --check --dry-run`, `migrate --plan` e `migrate` no ambiente da aplicação. Nesta preparação, Django não está instalado; `manage.py check`, `makemigrations --check`, `showmigrations`, `migrate --plan`, `migrate` e todos os testes Django estão **NÃO EXECUTADOS**.

**APIs:** o fluxo Amazon Creators API real **NÃO TESTADO, EXIGE API/credenciais**. Os demais marketplaces não têm fluxo automático novo nesta issue; testes de integração mockados não provam disponibilidade/eligibilidade real.

**Limites:** os testes não provam popularidade de mercado, vendas efetivas, visitantes, conversão, lucro líquido nem a aprovação dos pesos do score. Esses dados/decisões seguem `DEC-01`, `DEC-02`, `DEC-04` e `DEC-06`.


## 19. Issue 12 — segurança de produção, credenciais e bootstrap local

### Suíte automatizada adicionada

`run_tests.cmd issue12` executa `core.test_issue12_production`, `integrations.tests` e `ads_manager.tests` (39 métodos de teste identificados: 6 + 25 + 8). A suíte cobre tema autenticado/persistido, health check, `X-Request-ID`, sanitização de logs, credenciais cifradas por usuário/conta, múltiplas contas Amazon, edição com segredo em branco, Shopee sem alegação de conexão, rotação Amazon sem mistura e fallback OAuth sem merge campo-a-campo. Os testes não chamam APIs reais; estão **NÃO EXECUTADOS** neste ambiente por ausência de Django.

### Primeira execução em Windows

Na raiz do projeto, execute `INICIAR_SCALLORA.bat`. O roteiro cria `.venv`, instala `aflmain/requirements.txt`, gera `SECRET_KEY` e chaves mestras locais ausentes, força `DEBUG=True`, `DATABASE_URL=sqlite:///db.sqlite3`, canal InMemory e e-mail no console para esta execução, roda `manage.py check`, `makemigrations --check --dry-run`, `migrate --plan`, `migrate --noinput`, `showmigrations`, cria um superuser interativamente quando nenhum existir e inicia `runserver 127.0.0.1:8000`. O `.env` permanece no projeto; segredos reais existentes são preservados. O ambiente de bootstrap não deve ser usado como configuração de produção.

Após o servidor iniciar, em outro terminal: `cd aflmain`, ative `..\.venv\Scripts\activate`, rode `run_tests.cmd issue12` e `run_tests.cmd all`. `run_tests.cmd` define `DATABASE_URL=sqlite:///tests-local.sqlite3` para os testes, isolando-os do banco operacional.

### Migrations adicionadas

- `integrations.0003_issue12_per_user_multi_accounts`: remove constraint única usuário/provedor; adiciona ciphertext de credenciais, ativo, último uso e índice de seleção.
- `integrations.0004_issue12_per_account_oauth_tokens`: adiciona ciphertext dos tokens por conta; campos legados permanecem para leitura compatível.
- `ads_manager.0003_meta_app_credentials`: cria aplicações Meta por usuário e FK em `ConnectedAccount`.
- `core.0015_issue12_theme_preference`: persiste tema no perfil.

Migrations reais e testes Django estão **NÃO EXECUTADOS** nesta máquina de empacotamento, pois Django não está instalado e a instalação de dependências falhou por indisponibilidade de DNS/rede do repositório. Antes de usar o servidor: faça backup; execute `python manage.py check`, `python manage.py makemigrations --check --dry-run`, `python manage.py showmigrations`, `python manage.py migrate --plan`, `python manage.py migrate` e `python manage.py showmigrations integrations ads_manager core`; corrija qualquer erro antes de liberar acesso.

### Testes externos e operação

- Amazon LwA valida a credencial de aplicação ao salvar; Creators API `GetItems` real: **NÃO TESTADA, EXIGE API/conta elegível**.
- Mercado Livre, Magalu e Meta OAuth/sincronização: **NÃO TESTADOS, EXIGEM API, credenciais e redirect URI registrada**.
- Shopee: **NÃO TESTADA, EXIGE API/contrato oficial e chaves**; formulário é somente armazenamento seguro.
- Redis distribuído, TLS 1.3, navegadores, largura mínima, carga de 1.000 usuários, 98% uptime, benchmark RNF008/RNF017 e restauração de backup: **NÃO TESTADOS, EXIGEM AMBIENTE DE HOMOLOGAÇÃO**.

## 20. Captação de afiliados Telegram — Issue 13

Ver checklist dedicado em `docs/TESTES_CAPTURA_AFILIADOS.md`. Testes automatizados residem em `affiliate_capture/tests.py`. Executar `python manage.py test affiliate_capture --verbosity 2`, além de `check`, `makemigrations --check --dry-run` e `migrate`. Homologar com canal de origem e destino controlados: validação de `link.amazon`, URL válida + URL secundária externa, shortener não permitido, álbum, repescagem, mensagem nova após repescagem, roteamento de múltiplos destinos e reenvio parcial.

**Estado desta preparação:** compileall foi executado; ambiente virtual foi criado. A instalação de requirements falhou porque a sessão de execução não teve resolução DNS. Assim, a suíte Django, `manage.py check`, grafo de migrations e migrate **NÃO EXECUTADOS** nesta sessão. Não alegar homologação total até rodar o checklist em ambiente com as dependências instaladas.

## 21. Regressão Django checks E304/E305 — relacionamento reverso Marketplace

| Cenário | Teste | Objetivo |
|---|---|---|
| Snapshot da Central de Integrações | `MarketplaceReverseRelationTests.test_integration_marketplace_record_uses_its_own_reverse_names` | Confirma accessor e query name `integration_marketplace_records` |
| Marketplace do LTV | `MarketplaceReverseRelationTests.test_ltv_marketplace_keeps_its_existing_reverse_names` | Preserva accessor e query name `marketplace_records` no LTV |
| Ausência de colisão | `MarketplaceReverseRelationTests.test_marketplace_reverse_names_are_distinct` | Garante que os nomes reversos dos dois modelos não coincidam |

**Comandos isolados (CMD):**

```bat
python manage.py test integrations.tests.MarketplaceReverseRelationTests --verbosity 2
run_tests.cmd integrations.tests.MarketplaceReverseRelationTests
run_tests.cmd issue12
run_tests.cmd all
```

**Verificações de migrations e bootstrap:**

```bat
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate --plan
python manage.py migrate
python manage.py showmigrations integrations ltv
```

`integrations.0005_marketplace_record_related_name` registra a troca do `related_name` de `integrations.MarketplaceRecord.user`. A migration não altera as colunas nem os dados existentes. `run_tests.cmd all` e `run_tests.cmd issue12` já incluem `integrations.tests`, portanto incluem esta regressão sem alteração no executor.

**Estado nesta preparação:** os testes foram adicionados, mas testes Django, `manage.py check`, `makemigrations`, `migrate --plan`, `migrate` e o BAT **NÃO EXECUTADOS** por ausência de Django no ambiente de empacotamento (`ModuleNotFoundError`). A compilação Python e a conferência estática são verificações parciais; não substituem a execução real. Antes de aceitar a correção em produção/local, execute o checklist em Windows após instalar `requirements.txt` e confirme que `INICIAR_SCALLORA.bat` inicia o servidor.
