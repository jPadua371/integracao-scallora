# Issue 12 — configurações externas, criptografia e validação de produção

## Escopo desta entrega

A tela `Configurações > APIs externas` (`/integracoes/configuracoes/`) reúne as configurações de aplicação por usuário. Cada MarketplaceConnection possui ID local e payload cifrado; são permitidas múltiplas conexões do mesmo provedor. Meta Ads possui `MetaApplicationCredential` separado por usuário. Não existe formulário para receber senha pessoal ou cookie de sessão dos marketplaces.

## Campos por seção

| Seção | Campos | Capacidade atual |
|---|---|---|
| Amazon Creators API | Credential ID, Credential Secret, Partner Tag, Marketplace | Tenta validar token LwA; `GetItems` real deve ser homologado com API e conta elegível |
| Mercado Livre | Client ID/App ID, Client Secret, Redirect URI | OAuth por conexão, `/users/me` e renovação; não gera links afiliados automaticamente |
| Magalu | Client ID, Client Secret, Redirect URI, scopes | OAuth por conexão e leitura de pedidos seller; pedido seller não equivale a comissão de afiliado |
| Shopee | App ID, App Secret, Affiliate ID | Armazenamento seguro somente; conector não implementado. **NÃO TESTADO, EXIGE API/contrato oficial e credenciais habilitadas** |
| Meta Ads | Label, App ID, App Secret, Graph API version, Redirect URI, scopes | OAuth seleciona a aplicação; tokens vinculados ao app |

Os campos/nomes da Shopee são apenas slots de configuração para credenciais que o usuário obterá no programa/portal apropriado; não afirmam que a assinatura, endpoint ou payload da Affiliate API esteja implementado. Não inventar campos de assinatura nem testar com senha de login.
A Central de Ajuda oficial da Shopee documenta geração manual de links/Link de Conversão e marcação `Sub_id` pelo portal/app; isso não é especificação suficiente para homologar o cliente Affiliate API do Scallora. Referência oficial: [Como gerar links de Afiliado ou ID de produto](https://help.shopee.com.br/portal/10/article/128461-Passo%20a%20Passo%20para%20Gerar%20Seus%20Links%20de%20Afiliado%20ou%20ID%20de%20produto). Os campos App ID/Secret são preparados para inserir credenciais caso a Shopee libere a API ao usuário, mas assinatura, endpoint, query e conversão permanecem pendentes de documentação oficial acessível e teste real.

## Persistência, isolamento e edição

`core.credential_crypto` usa Fernet. A chave é derivada por HMAC-SHA256 da chave mestra `CREDENTIAL_ENCRYPTION_KEY`, `user_id` e namespace imutável por conexão/aplicação; tokens Marketplace usam namespaces separados de credenciais. Token Meta usa `TOKEN_ENCRYPTION_KEY` e contexto por usuário, identidade externa e application ID. Assim, duas contas com mesmos inputs ainda não compartilham ciphertext.

Os valores secretos não são renderizados de volta nos formulários. Na edição, campo secreto vazio conserva o valor anterior. Para rotacionar um segredo, informe o novo valor. Para adicionar outra conta, escolha “Adicionar outra conta”; não edite a conta existente. A tela filtra sempre pelo usuário autenticado. Remoção local não revoga grants no portal externo.
Os fluxos OAuth iniciados por uma conexão do painel recebem o payload integral daquela conexão. Campos obrigatórios ausentes interrompem a operação; não são completados por variáveis do `.env`. O fallback global do `.env` fica reservado a integrações legadas invocadas sem um payload de conta explícito. Para uma conta Meta salva no painel, versão Graph e escopos usam valores próprios ou defaults fixos, nunca os valores de outra aplicação.

`CREDENTIAL_ENCRYPTION_KEY`, `TOKEN_ENCRYPTION_KEY`, `TOTP_ENCRYPTION_KEY` e `SECRET_KEY` devem ser duráveis, mantidas em secret manager/backup restrito e nunca commitadas. Perder a chave mestra impede descriptografar informações existentes; não gere uma nova em servidor com dados cifrados e continue como se nada tivesse acontecido. O `.env` permanece aceito para chave mestra, configuração global e fallback de integrações legadas.

## Rotação Amazon

`generate_amazon_affiliate_link` seleciona uma conta aleatória de entre as contas do usuário com provider Amazon, `status=connected`, `is_active=True` e payload que abre e contém Credential ID, Credential Secret e Partner Tag. A operação passa exatamente a instância da conexão para o token/GetItems e usa o mesmo Partner Tag na validação/proveniência. `AffiliateLinkAction.connection_id` registra a conta selecionada. A implementação não combina credenciais de outra conta nem faz merge com `.env`. A seleção pode escolher a mesma conta em operações sucessivas (não é round-robin); distribuição estatística não foi medida.

A automação de link existe apenas no Amazon Creators API. ML, Magalu e Shopee não passam a ter geração de link porque foram cadastradas credenciais de seller/app.

## OAuth Meta e limitação de identidade

Pode haver mais de uma MetaApplicationCredential por usuário. Cada ConnectedAccount referencia a aplicação usada para OAuth e a criptografia do token inclui o ID dessa aplicação. Para evitar invalidar tokens, App ID não pode ser alterado em aplicação já associada a contas; crie outro registro/app e reconecte. A constraint atual ConnectedAccount por usuário/provedor/ID externo significa que a mesma identidade Meta em duas aplicações diferentes ainda é atualizada em um só registro, não mantida como duas conexões paralelas.

## Primeiro bootstrap local Windows

Na raiz do projeto, executar `INICIAR_SCALLORA.bat`. Pré-requisitos: Windows, Python 3 disponível (`py -3` ou `python`) e rede para instalar pip packages. O script cria `.venv`, instala `aflmain/requirements.txt`, executa `aflmain/scripts/configurar_local.py`, gera chaves locais ausentes/placeholder, configura para esta execução `DEBUG=True`, `DATABASE_URL=sqlite:///db.sqlite3`, `CHANNEL_REDIS_URL` vazio e e-mail console; roda `manage.py check`, `makemigrations --check --dry-run`, `migrate --plan`, `migrate --noinput`, `showmigrations`; cria superuser se não existe e inicia `runserver 127.0.0.1:8000`.

O BAT sobrescreve `DATABASE_URL` apenas no processo local para impedir que um `.env` com URL remota seja migrado acidentalmente. Ele não apaga nem substitui `.env` existente. O script de configuração gera uma `SECRET_KEY` quando ausente ou placeholder; se já houver chave real, ela é preservada para manter compatibilidade dos registros locais cifrados/assinados. O superuser é solicitado em prompt oculto, sem persistir senha em arquivo.

## Migrations incluídas

1. `integrations.0003_issue12_per_user_multi_accounts`: remove unicidade antiga por usuário/provedor e adiciona ciphertext/configuração ativa/índice.
2. `integrations.0004_issue12_per_account_oauth_tokens`: ciphertext access/refresh por conexão; campos legados ficam para leitura.
3. `ads_manager.0003_meta_app_credentials`: modelo de apps Meta e vínculo em ConnectedAccount.
4. `core.0015_issue12_theme_preference`: preferência de tema do usuário.

A auditoria deste pacote fez parse estático das migrations/dependências e conferiu que não existem dependências locais ausentes ou ciclos, além de comparar os arquivos históricos por hash com o Commit 11. Isso não substitui `makemigrations --check` e `migrate` executados no Django instalado. Nesta preparação o pacote Django não estava instalado e o `pip install` falhou por indisponibilidade de DNS/rede; portanto as operações Django/migrations e toda suíte Django estão **NÃO EXECUTADAS**. Execute o BAT localmente e confirme cada etapa.

## Status por testes externos

- Shopee Affiliate API: **NÃO TESTADA, EXIGE API/contrato oficial, App ID/Secret e permissões da conta**; o conector não está implementado.
- Amazon Creators API `GetItems`: **NÃO TESTADA, EXIGE API, credenciais e elegibilidade**. LwA token check não prova retorno de link/comissão.
- Mercado Livre/Magalu OAuth e pedidos seller: **NÃO TESTADOS, EXIGEM API/credenciais/callback real**.
- Meta: **NÃO TESTADA, EXIGE app e conta/ativos autorizados**.
- Redis em produção, TLS 1.3, navegadores, carga de 1.000 usuários, uptime, backups/restore e benchmarks: **NÃO TESTADOS, EXIGEM AMBIENTE DE HOMOLOGAÇÃO**.
