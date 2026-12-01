# Renomeação de marca para Scallora

**Data:** 27/11/2026  
**Nome comercial atual:** Scallora

## Alterações feitas no pacote

- Pasta raiz distribuída: `Scallora/`.
- Marca em templates, documentação, tela do desktop, título do PyInstaller e diretórios gerados: `Scallora`.
- Arquivo de especificação do PyInstaller: `desktop_app/Scallora.spec`; build esperado em `desktop_app/dist/Scallora/`.
- Serviço definido no `render.yaml`: `scallora`.
- Identificador de cookie de dispositivo confiável: `scallora_trusted_device`.
- Salt de assinatura da API desktop: `scallora.desktop.api.v1`.
- Namespace do keyring Windows: `ScalloraDesktop`; QSettings: organização `Scallora`, aplicação `Desktop`; dados locais desktop: `%LOCALAPPDATA%\Scallora`.
- Chaves de preferências locais de tema/sidebar usam o prefixo `scallora`.
- Emissão de URI TOTP e mensagens da aplicação usam `Scallora`.

## Efeitos na atualização de uma instalação existente

1. **Tokens desktop:** o salt de assinatura mudou. Tokens Bearer emitidos pela versão anterior não serão aceitos pela API atual. Faça login novamente na versão nova; o token novo será salvo no namespace atual do Gerenciador de Credenciais.
2. **Windows Credential Manager/QSettings:** o novo serviço e os novos nomes de organização/aplicação não importam automaticamente entradas antigas. Reautentique o desktop e configure novamente preferências locais, se necessário. A limpeza manual dos registros antigos é opcional e deve ser feita pelo usuário no Windows, não pelo instalador sem consentimento.
3. **Perfil local do Selenium/Chrome:** o caminho do perfil Mercado Livre muda para `%LOCALAPPDATA%\Scallora\mercado_livre\ml_session_cache`. O perfil antigo não é apagado nem copiado automaticamente. Se houver necessidade de manter cookies/sessão, feche o desktop e migre manualmente a pasta antiga para o novo caminho, respeitando as políticas do marketplace; o login pode precisar ser refeito.
4. **Dispositivos confiáveis do navegador:** o cookie agora tem o nome `scallora_trusted_device`. Cookies antigos não serão lidos pela versão nova e o navegador pode exigir novo reconhecimento/TOTP. Os registros server-side existentes permanecem sujeitos à expiração/revogação normal; a mudança não apaga os segredos TOTP.
5. **Preferências visuais em localStorage:** as chaves de tema e sidebar passaram a `scallora-theme`, `scallora-sidebar` e `scallora-advanced-nav`. Valores salvos sob as chaves anteriores não são lidos automaticamente; tema/sidebar podem voltar ao padrão. A chave interna de cache da Central Magalu (`aflmain_magalu_config_v1`) não depende da marca e foi preservada.
6. **Render:** `name: scallora` no YAML não renomeia necessariamente o serviço que já existe no provedor. Confirme a identidade/recurso no painel e escolha renomear o serviço existente ou ajustar o YAML ao nome real antes de aplicar deploy. Não crie um segundo serviço por engano.
7. **E-mail e autenticador:** novas mensagens e novos QR Codes TOTP exibem `Scallora`; nomes de contas já salvos em aplicativos autenticadores são externos ao projeto e podem precisar ser renomeados manualmente pelo usuário.

## Identificadores técnicos que permanecem

O pacote Python `aflmain` foi preservado. Ele é importado por `manage.py`, `aflmain.settings`, `aflmain.wsgi`, `aflmain.asgi`, pelo comando Gunicorn e por scripts do projeto. Não é uma referência à marca anterior. Renomeá-lo requer uma mudança específica e coordenada de imports, deployment e entrypoints, fora da renomeação de marca.

Os nomes de apps Django (`core`, `cpa`, `ltv`, `financeiro`, `ads_manager`, `magalu_bot`) e as tabelas/migrations existentes também foram preservados para não quebrar o banco, migrações ou integrações.

## Checklist operacional

- [ ] Backup do banco e dos arquivos de configuração.
- [ ] Conferir variáveis do deploy, especialmente `DATABASE_URL`, `SECRET_KEY`, `TOTP_ENCRYPTION_KEY`, `TOKEN_ENCRYPTION_KEY`, `CREDENTIAL_ENCRYPTION_KEY` e SMTP.
- [ ] Confirmar o nome do serviço no painel Render antes do deploy.
- [ ] Atualizar o aplicativo desktop e autenticar novamente.
- [ ] Validar login web, TOTP e confiança do navegador.
- [ ] Confirmar sessão/perfil de navegador Mercado Livre; migrar manualmente apenas se necessário.
- [ ] Validar rotas, templates, links de documentação e build PyInstaller.
- [ ] Executar verificações Django e suítes descritas em `docs/TESTES.md`.
