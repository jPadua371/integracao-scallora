## Hotfix pós-v0.7.0 — correção dos relacionamentos reversos Marketplace (02/12/2026)

- Corrigida a colisão Django E304/E305 entre `ltv.Marketplace.user` e `integrations.MarketplaceRecord.user`.
- Preservado `user.marketplace_records` no LTV; a Central de Integrações usa `user.integration_marketplace_records`.
- Criada migration `integrations.0005_marketplace_record_related_name` sem alteração de dados ou colunas.
- Adicionados três testes de regressão em `integrations.tests.MarketplaceReverseRelationTests`.
- Documentação atualizada em `docs/CORRECAO_E304_E305_MARKETPLACE.md`, seção 32 da Bíblia, seção 21 de `docs/TESTES.md` e README.
- Validação Django permanece pendente: o ambiente de empacotamento não possui Django instalado. Executar `INICIAR_SCALLORA.bat` no Windows antes de considerar o hotfix homologado.


## v0.7.0 — Captação de afiliados integrada ao Django (01/12/2026)

- Criado o app Django `affiliate_capture`; o módulo não é mais uma aplicação desktop/serviço externo.
- Painel `/captura-afiliados/` e item de menu restritos a superuser; views, JSON, POST, comando de worker e ModelAdmin verificam superuser ativo.
- Worker Telegram separado do processo web, iniciado por management command, com lock exclusivo por superuser, autenticação interativa no painel, heartbeat, stop e pedido de repescagem.
- Handlers NewMessage/Album são instalados antes da repescagem inicial; após repescagem, `run_until_disconnected()` mantém a leitura em tempo real.
- Repescagem reduzida para filtro server-side `InputMessagesFilterUrl`, teto dinâmico por origem e fallback de botão em 120 posts recentes. Álbum histórico é expandido por IDs vizinhos para recuperar mídias sem legenda.
- Filtro aceita Amazon `link.amazon`; links válidos sobrevivem quando a mesma mensagem contém URL secundária inválida. URL original continua publicada se conversão falhar.
- Recibo por destino, deduplicação e recuperação de falha parcial; eventos em PROCESSING podem ser retomados após 15 minutos.
- Reutilizado o publicador do Scallora em `core.publicacao`; adicionado envio para destino por usuário, edição de post e respeito a retry_after.
- Migrados categorias, origens/destinos, referências, templates, conversões, logs e estado do runtime para ORM Django.
- Documentos: `docs/CAPTURA_AFILIADOS_DJANGO.md`, `docs/TESTES_CAPTURA_AFILIADOS.md`, seção 31 da Bíblia de Reconstrução e README.
- Validação local: compileall e análise AST passaram. Instalação pip de Django/Telethon não pôde ser completada por falha DNS nesta sessão; comandos Django e homologação Telegram ficam explicitamente pendentes.
