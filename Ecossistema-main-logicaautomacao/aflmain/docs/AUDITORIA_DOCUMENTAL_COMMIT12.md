# Auditoria documental e técnica — Commit 12 / Issue 12

**Base examinada:** `Scallora_Issue11_Produtos_Recomendacoes.zip`  
**Entrega:** qualidade de produção, credenciais multi-conta, isolamento criptográfico e inicialização local Windows  
**Data da revisão:** 29/11/2026

## Escopo e resultado documental

A base do Commit 11 continha **44 arquivos Markdown**. Todos foram inventariados e revisados quanto à relação com o escopo da Issue 12, à existência de referências obsoletas e à necessidade de preservar documentação histórica. **12 documentos operacionais foram atualizados**; **32 documentos históricos, originais ou fora do escopo direto foram preservados**, evitando reescrever fontes de referência. Foram criados dois guias da Issue 12 e esta auditoria. O pacote final contém **47 arquivos Markdown**.

### Documentos atualizados

- `README.md`
- `aflmain/FRONTEND_INTEGRACAO.md`
- `aflmain/README.md`
- `aflmain/ads_manager/README.md`
- `aflmain/core/README.md`
- `aflmain/docs/BIBLIA_RECONSTRUCAO.md`
- `aflmain/docs/ELICITACAO_REQUISITOS_FONTE_E_DIVERGENCIAS.md`
- `aflmain/docs/IMPEDIMENTOS_E_SOLUCOES_DE_INTEGRACAO.md`
- `aflmain/docs/MODELO_CANONICO_DADOS.md`
- `aflmain/docs/ROADMAP_ISSUES_COMMITS.md`
- `aflmain/docs/TESTES.md`
- `aflmain/integrations/README.md`

### Documentos revisados e preservados

- `aflmain/cpa/README.md`
- `aflmain/cpa/docs/BIBLIA_RECONSTRUCAO.md`
- `aflmain/cpa/docs/CONTRATO_INTEGRACAO_V1.md`
- `aflmain/cpa/docs/INTEGRACAO_DJANGO_PRINCIPAL.md`
- `aflmain/desktop_app/README.md`
- `aflmain/desktop_app/integrations/mercado_livre/README_ORIGINAL.md`
- `aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT05.md`
- `aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT06.md`
- `aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT07.md`
- `aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT08.md`
- `aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT09.md`
- `aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT10.md`
- `aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT11.md`
- `aflmain/docs/CORRECAO_BUILD_E_CADASTRO.md`
- `aflmain/docs/IMPLEMENTACAO_DESKTOP.md`
- `aflmain/docs/INTEGRACAO_FERRAMENTAS_AVANCADAS.md`
- `aflmain/docs/METRICAS_AVANCADAS_RF013.md`
- `aflmain/docs/PRODUTOS_RF017_RF019.md`
- `aflmain/docs/RELATORIOS_PDF_RF018.md`
- `aflmain/docs/RENOMEACAO_SCALLORA.md`
- `aflmain/financeiro/BIBLIA_RECONSTRUCAO.md`
- `aflmain/financeiro/README.md`
- `aflmain/financeiro/docs/BIBLIA_ORIGINAL_REFERENCIA.md`
- `aflmain/financeiro/docs/README_ORIGINAL_REFERENCIA.md`
- `aflmain/ltv/BIBLIA_RECONSTRUCAO.md`
- `aflmain/ltv/README.md`
- `aflmain/ltv/docs/BIBLIA_RECONSTRUCAO.md`
- `aflmain/ltv/docs/INTEGRACOES_EXTERNAS.md`
- `aflmain/ltv/docs/README.md`
- `aflmain/ltv/integrations/README.md`
- `aflmain/notifications/README.md`
- `aflmain/reports/README.md`

### Documentos novos

- `aflmain/docs/PRODUCAO_CREDENCIAIS_MULTI_CONTA_ISSUE12.md` — credenciais por usuário/conta, rotação Amazon, OAuth Meta, limitações e bootstrap.
- `aflmain/docs/DEPLOY_NGINX_WEBSOCKET.md` — referência de deploy ASGI/Nginx, TLS e Redis, não aplicada em servidor real.
- `aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT12.md` — inventário e estado de homologação desta entrega.

A planilha original `aflmain/docs/fontes/Analise_de_Requisitos_AffiliMetrics_original.xlsx` foi preservada sem alteração. SHA-256: `bbe6e6ecf0283d81c63d52acf4e889e1bb15c3bd4ad6e04849bd5875254bae54`.

## Implementações e rastreabilidade

| Área | Resultado | Limite explícito |
|---|---|---|
| Configurações > APIs externas | Formulários de Amazon, Mercado Livre, Magalu, Shopee e Meta; múltiplas contas/Apps; salvar, editar, ativar/desativar e remover | Credenciais externas reais permanecem não testadas sem chaves e autorização do provedor |
| Cifragem | Segredos persistidos cifrados com Fernet e chave derivada por HMAC de chave mestra + usuário + namespace de registro; tokens OAuth Marketplace usam campos ciphertext separados | Perda/rotação da chave mestra sem migração impede abrir os dados cifrados |
| Segredos em formulário | Não repopulados no HTML; campo secreto vazio preserva valor atual | Administrador precisa gerir backup seguro das chaves mestras |
| Amazon multi-conta | Escolhe aleatoriamente uma conta ativa/conectada com credenciais completas; a operação mantém o mesmo connection, token, Partner Tag, ação e proveniência | Aleatório pode escolher a mesma conta em chamadas sucessivas; não é round-robin; Creators API `GetItems` real não testada |
| Mercado Livre / Magalu | OAuth por registro e tokens access/refresh cifrados por usuário/conta | **NÃO TESTADOS, EXIGEM API, credenciais e callback real** |
| Shopee | Campos App ID, App Secret e Affiliate ID ficam disponíveis e são salvos cifrados | Conector Affiliate API **NÃO IMPLEMENTADO / NÃO TESTADO, EXIGE contrato, API e chaves oficiais** |
| Meta Ads | Aplicações separadas por usuário, App Secret cifrado e token derivado por usuário/identidade/app | A mesma identidade externa do mesmo usuário não pode manter duas conexões paralelas em apps distintos; documentado |
| WebSocket | ASGI/Channels, autenticação, grupo por usuário, evento de invalidação após persistência e reconexão | Parcial: não constitui stream/webhook de vendas/cliques nem comprova realtime externo |
| Segurança/observabilidade | Cookies/CSRF, HSTS/redirect configuráveis, ID de requisição, log JSON sanitizado, health check | TLS/proxy, revisão de permissões, alertas e SLO dependem do ambiente de implantação |
| Inicialização Windows | `INICIAR_SCALLORA.bat` cria venv, instala dependências, gera chaves ausentes, força SQLite local, executa check/migrations, cria superuser interativamente e inicia runserver | **NÃO EXECUTADO NESTE AMBIENTE**; exige Windows/Python/rede e deve ser validado na máquina de destino |

## Migration review

O Commit 11 continha **26 arquivos de migration**. Todos foram comparados por SHA-256 com a entrega atual e permanecem byte a byte idênticos. Foram adicionadas quatro migrations:

1. `integrations.0003_issue12_per_user_multi_accounts` — remove a constraint de unicidade por usuário/provedor e adiciona ciphertext de credenciais, ativação/uso e índice.
2. `integrations.0004_issue12_per_account_oauth_tokens` — acrescenta campos de access/refresh token cifrados por conexão, preservando campos legados para compatibilidade de leitura.
3. `ads_manager.0003_meta_app_credentials` — cria modelo de aplicativos Meta por usuário e FK da aplicação usada pela conexão.
4. `core.0015_issue12_theme_preference` — persiste preferência de tema no perfil.

**Resultado estático:** 30 nós de migration; zero dependências internas ausentes; zero ciclos; 26 migrations históricas inalteradas. A análise identificou uma dependência externa esperada em `core.0013_data_provenance_and_relationships` para `contenttypes.0002_remove_content_type_name`, fornecida por `django.contrib.contenttypes` (não é uma migration faltante do Scallora). Campos, relações, índices e constraints adicionados foram conferidos entre modelos e migration. A migration `integrations.0003` remove uma constraint antiga de unicidade, alteração intencional e necessária para permitir múltiplas contas.

**Não equivale a execução Django:** o pacote Django não está instalado neste ambiente e `pip install` falhou por indisponibilidade DNS/rede. Portanto `manage.py check`, `makemigrations --check --dry-run`, `migrate --plan`, `migrate` e os testes Django estão **NÃO EXECUTADOS**. O BAT foi escrito para executar essas verificações antes de iniciar `runserver` e interromper se houver erro. A migração real só pode ser declarada aprovada após o usuário executá-la e revisar a saída.

## Validações realizadas nesta preparação

- 242 arquivos Python: compilação/sintaxe via `compile()` sem erro.
- 10 arquivos JavaScript: `node --check` aprovado.
- Cinco templates Django alterados: estrutura de blocos balanceada em checagem estática; renderização Django não executada.
- Links relativos dos sete documentos operacionais principais: zero destinos ausentes.
- Grafo estático: 30 migrations; sem ciclos e sem dependências internas ausentes (uma dependência de `django.contrib.contenttypes` é externa e esperada).
- Migrations herdadas: 26/26 hashes preservados.
- Planilha original: hash preservado (bbe6e6ecf0283d81c63d52acf4e889e1bb15c3bd4ad6e04849bd5875254bae54).
- Templates HTML: checagem estrutural estática; renderização Django não executada.
- JavaScript: validação de sintaxe quando `node` está disponível (registrar resultado no relatório de execução local).
- Suíte `run_tests.cmd issue12`: 39 métodos de teste selecionados (6 em `core.test_issue12_production`, 25 em `integrations.tests` e 8 em `ads_manager.tests`); **não executada** por ausência de Django. `run_tests.cmd all` também está configurada e **não executada**.
- APIs Amazon, Mercado Livre, Magalu, Shopee e Meta: **NÃO TESTADAS, EXIGEM API/credenciais reais**; campos Shopee não significam que o conector esteja implementado.
- RNF014 (1.000 usuários), RNF017 (PDF ≤30s), latências RNF008/linha sem ID, browsers, 280px, TLS1.3, Redis distribuído, disponibilidade ≥98%, backup/restore e deploy/rollback: **NÃO TESTADOS, EXIGEM AMBIENTE/DEC-05**.

## Comandos de homologação no Windows

Execute `INICIAR_SCALLORA.bat` na raiz. Após a inicialização, valide as suítes específicas e a suíte geral:

```bat
cd aflmain
run_tests.cmd issue12
run_tests.cmd all
```

O BAT usa SQLite local para a primeira inicialização, mesmo que exista `DATABASE_URL` remoto no `.env`, e não sobrescreve valores/chaves existentes. Faça backup de `.env` e banco antes da atualização. Nunca substitua chaves mestras em uso sem plano de recriptografia.

## Commit sugerido

```text
chore(production): atender requisitos não funcionais e homologar
```

O ZIP de origem não contém `.git`; nenhum commit Git real foi criado.
