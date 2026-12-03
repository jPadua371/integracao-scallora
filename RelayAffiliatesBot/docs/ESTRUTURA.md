# Estrutura do Projeto — RelayAffiliatesBot 0.6.0

```text
RelayAffiliatesBot/
├── app/
│   ├── admin/
│   │   ├── auth.py                 # hash da senha administrativa
│   │   ├── credentials.py          # validação/persistência do modal inicial
│   │   ├── conversion_log.py       # rótulos e cores dos resultados de conversão
│   │   └── panel.py                # abas de monitoramento, conversões, rotas, templates e marketplaces
│   ├── affiliates/
│   │   ├── base.py                 # contratos dos adapters
│   │   ├── service.py              # despacho de conversores por marketplace
│   │   ├── marketplace_config.py   # estratégia/segredos por marketplace
│   │   ├── shopee.py               # adapter API GraphQL + fallback manual
│   │   ├── amazon.py               # Tracking ID em URL de produto ASIN
│   │   └── manual.py               # referência gerada pelo usuário
│   ├── core/
│   │   ├── models.py               # LinkCandidate, ConversionResult, ProcessingResult
│   │   ├── pipeline.py             # filtro → publicar → converter → editar post com template
│   │   ├── pacing.py               # delay aleatório e modo sem delay artificial
│   │   └── backfill.py             # seleção dos links históricos mais recentes
│   ├── links/
│   │   ├── catalog.py              # allowlist exata de hosts e padrões de produtos
│   │   ├── extractor.py            # texto, caption, entidades e botões URL
│   │   └── product_keys.py         # IDs/chaves de produto para referências
│   ├── messaging/
│   │   └── templates.py            # 40 templates nativos, categorias e rotação sem repetição
│   ├── storage/
│   │   └── database.py             # SQLite, eventos, recibos, conversões, referências e último template
│   ├── telegram/
│   │   ├── auth.py                 # envio de código, confirmação e 2FA
│   │   ├── relay.py                # Telethon, Bot API, fan-out, FloodWait
│   │   └── runtime.py              # conexão, eventos ao vivo, repescagem e rotas
│   ├── categories.py               # oito categorias nativas e rótulos
│   ├── config.py                   # Settings e leitura de .env
│   ├── routing.py                  # modelo e persistência origem→destino por categoria
│   └── __main__.py                 # CLI admin/run/check-config/add-reference
├── data/                           # dados locais/segredos/sessão/banco/logs
├── docs/
│   ├── PROJETO.md                  # visão e regras funcionais
│   ├── ESTRUTURA.md                # este documento
│   ├── ARQUITETURA.md              # arquitetura e contratos internos
│   ├── TESTES.md                   # matriz e instruções dos testes
│   └── BIBLIA_RECONSTRUCAO_COMPLETA.md # reconstrução integral do zero
├── tests/                          # testes unitários/integração simulada
├── .env.example
├── .gitignore
├── install.bat                 # instalação com log e verificações prévias
├── run.bat                     # inicialização com pausa em caso de erro
├── diagnostico.bat             # diagnóstico local sem imprimir segredos
├── requirements.txt
├── requirements-dev.txt
├── pyproject.toml
├── README.md
└── CHANGELOG.md
```

## Dependências entre camadas

```text
Tkinter panel
    ├── admin.credentials ──> Settings
    ├── routing ────────────> data/routing.json
    └── TelegramRuntime (thread + asyncio loop)
            ├── Telethon events/history
            ├── links.extractor -> links.catalog
            ├── core.pipeline
            │       ├── core.pacing -> telegram.RoutedTelegramRelay
            │       ├── affiliates.service -> adapters
            │       ├── messaging.templates -> template por categoria
            │       └── storage.database -> log de conversões/último template
            └── telegram.relay -> Telethon ou Bot API
```

## Sequência de mensagem nova

1. Telethon recebe um evento.
2. `runtime` resolve a origem e cria um `event_key` (mensagem ou álbum).
3. `inspect_message_links` lê texto/caption, entidades e botões.
4. `catalog.identify_direct_product_marketplace` valida host e caminho sem HTTP.
5. `pipeline` registra o evento e bloqueia se não houver candidato ou se existir URL rejeitada.
6. `RoutedTelegramRelay` envia a mensagem sequencialmente a cada destino elegível, aplicando pacing e retry de `FloodWait`.
7. O SQLite grava recibos de cada destino.
8. `AffiliateService` tenta converter cada candidato.
9. `pipeline` registra o resultado da conversão no SQLite, escolhe o template da categoria e edita o post já encaminhado com link afiliado ou link original; não envia aviso separado ao destino.

## Sequência de configuração inicial

1. `app admin` abre `AdminPanel` sem instanciar runtime.
2. Login administrativo.
3. Modal com credenciais, origens/destinos/regras e publicador.
4. Validação integral antes da persistência.
5. `TelegramCredentialsStore` grava os dados da conta; `RoutingConfigStore` grava as relações.
6. Runtime inicia em thread dedicada e solicita autenticação Telegram, se a sessão não estiver autorizada.

## Persistência

- Arquivos JSON: configuração local e segredos (não criptografados nesta versão).
- SQLite: eventos, status, conversões, referências, recibos por destino.
- Sessão Telethon: arquivo gerenciado pela biblioteca.

## Pontos de extensão

- Novo marketplace: adapter em `app/affiliates`, registrar em `AffiliateService`, configurar campos/modos em `marketplace_config.py`/painel e criar testes.
- Novo host/produto: atualizar `DIRECT_PRODUCT_HOSTS` e `_is_product_path()` com confirmação de formato e testes negativos/positivos.
- Novo publicador: seguir o contrato usado por `TelegramRelay` (`forward`, `apply_offer`) e preservar fan-out, pacing, edição de oferta e recibos. `send_notice` é legado e não é chamado pelo pipeline v0.6.0.
- Novo modo de pacing: atualizar `PostingPaceConfig`, UI, persistência e testes; nunca neutralizar FloodWait/429.

## Novos módulos v0.6.0

- `app/categories.py`: catálogo de oito categorias nativas.
- `app/messaging/templates.py`: templates nativos e personalizados, validação de variáveis, extração de produto/preço/promoção e seleção sem repetição consecutiva.
- `app/admin/conversion_log.py`: tradução de status internos para rótulos de interface, distinguindo conversão real, referência manual, tag pendente de validação, não convertido e não tentado.

## Persistência v0.6.0

- `data/templates.json`: categorias personalizadas, templates personalizados e categorias com rotação habilitada.
- SQLite `template_last_used`: ID do último modelo escolhido por categoria.
- SQLite `event_offers`: texto/links escolhidos por evento para reutilizar exatamente o mesmo template em uma retomada, sem sortear outro modelo.
- SQLite `conversion_attempts`: log de resultado por URL, apresentado na aba Avisos de conversão.
