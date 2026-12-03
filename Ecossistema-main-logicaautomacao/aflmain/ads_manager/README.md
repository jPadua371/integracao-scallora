# ads_manager — Tráfego Pago (TPB)


### Proveniência — Issue 04
A sincronização Meta registra a origem de contas e campanhas usando IDs devolvidos pela API e a FK `Campaign.ad_account_id`. Consulte `../docs/MODELO_CANONICO_DADOS.md`; os `choices` para outros provedores não significam que seus conectores estejam implementados.

Este é o app Django integrado a Scallora a partir do ZIP TPB atual.

- Prefixo: `/trafego-pago/`
- Namespace: `ads_manager`
- Autenticação: usuário/sessão Django do Scallora (`/login/`)
- Banco: o mesmo `DATABASE_URL`/SQLite do projeto principal
- Provedor operacional nesta versão: Meta Ads, em modo somente leitura
- Criptografia de tokens: variável Fernet `TOKEN_ENCRYPTION_KEY`

Não copie um `config/`, `manage.py`, settings, urls, banco, login ou requirements autônomos para este app. As telas e os dados de campanha são integrados ao app principal. Home e área TPB compartilham as tabelas `ConnectedAccount`, `AdAccount` e `Campaign`, com sincronização centralizada em `services/campaign_sync.py`.

Para configuração da Meta, callback OAuth, migrations, dependências, segurança e procedimentos de reconstrução, consulte [`../docs/BIBLIA_RECONSTRUCAO.md`](../docs/BIBLIA_RECONSTRUCAO.md) e a seção 25 do [`../README.md`](../README.md).

## Alertas de sincronização Meta Ads — Issue 08

`ads_manager.services.campaign_sync.synchronize_campaigns` registra uma falha de integração para o usuário quando a consulta remota falha por `MetaAPIError` ou erro de descriptografia (`TokenEncryptionError`); uma sincronização posterior bem-sucedida resolve o episódio. O aviso aparece em `/notificacoes/`. Isso só cobre tentativas executadas; não é monitoramento/heartbeat de disponibilidade. A API Meta real continua **NÃO TESTADA, EXIGE API e credenciais**.

### Integração da ajuda contextual — Issue 09

Os indicadores técnicos principais do dashboard usam o include compartilhado `core/templates/core/_metric_help.html`, com estilos em `core/static/core/metric-help.css`. A explicação não altera fórmulas ou fontes do módulo; as métricas permanecem limitadas aos registros e definições documentados. Consulte `docs/METRICAS_AVANCADAS_RF013.md` no projeto principal.


## Issue 12 — aplicações Meta por usuário

`MetaApplicationCredential` armazena aplicações Meta individualizadas por usuário (nome, App ID/Secret, Graph API version, Redirect URI e escopos) na tela `/integracoes/configuracoes/`. O App Secret fica em `credentials_ciphertext`, cifrado por chave derivada de usuário/registro; nunca é renderizado de volta. Campo secreto vazio mantém o valor. É possível cadastrar mais de uma aplicação. Se uma aplicação já possui contas conectadas, seu App ID não pode ser trocado: cadastre outra aplicação e reconecte para não associar tokens antigos a um App Secret diferente.

`ConnectedAccount` registra a aplicação usada e o token é cifrado com `TOKEN_ENCRYPTION_KEY` em namespace derivado de usuário/conta/aplicação. A dashboard escolhe a conexão Meta mais recente da pessoa; por enquanto, a mesma identidade externa do mesmo usuário é atualizada no registro único existente, portanto não há duas conexões simultâneas para a mesma identidade externa sob Apps diferentes.

O `.env` mantém `META_APP_ID`/`META_APP_SECRET` como fallback legado e suporte a deploy, mas recomenda-se a tela para credenciais próprias do usuário. Não substituir nem perder `TOKEN_ENCRYPTION_KEY` sem plano de recriptografia. OAuth, escopos e leitura de dados reais **NÃO TESTADOS, EXIGEM APP/conta Meta autorizados**.
