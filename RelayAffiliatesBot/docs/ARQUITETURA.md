# Arquitetura e contratos internos — RelayAffiliatesBot 0.6.0

## 1. Objetivo e limites

RelayAffiliatesBot é um aplicativo desktop independente do Scallora/Django. Ele lê grupos/canais por uma sessão de usuário Telethon, filtra mensagens que contenham links diretos de produtos de marketplaces autorizados, encaminha a mensagem original para os destinos configurados e tenta converter cada link elegível em link afiliado. A conversão ocorre depois da publicação e não é requisito para a publicação.

O filtro de links é uma condição anterior à republicação: uma mensagem com URL encurtada, domínio externo, URL não HTTPS, domínio de marketplace não autorizado ou página não reconhecida como produto é rejeitada por inteiro. Essa regra é intencionalmente mais rígida que o processo de conversão, porque o operador não quer propagar URLs intermediárias.

A aplicação não valida comissão paga, estoque ou preço; não garante imunidade a limitações do Telegram; não contorna conteúdo protegido; e não inventa parâmetros/IDs de afiliados.

## 2. Inicialização e configuração administrativa

`app/__main__.py` lê `Settings.from_env()`. O comando `admin` abre o painel mesmo quando API ID/Hash/telefone não foram definidos no `.env`, pois essas credenciais serão solicitadas pelo modal inicial. O modo CLI `run` continua validando o `.env` antes de conectar.

A ordem de inicialização desktop é obrigatória:

1. `AdminPanel.__init__` cria a janela e apresenta a autenticação administrativa; nenhum `TelegramRuntime` existe ainda.
2. Depois da senha correta (ou criação da senha inicial), `_open_connection_setup()` abre o modal com quatro páginas: conta leitora/conversão, origens/destinos, publicador e APIs de afiliados (Shopee/Amazon).
3. O modal exige API ID inteiro positivo, API Hash hex de 32 caracteres, telefone E.164, pelo menos uma origem, um destino, roteamento válido e identidade de publicação válida. O modo Bot API exige token completo do BotFather. Quando uma estratégia automática é selecionada na página de afiliados, as credenciais obrigatórias dessa estratégia também são validadas.
4. Só depois de salvar `TelegramCredentialsStore`, `RoutingConfigStore` e as configurações Shopee/Amazon do `MarketplaceConfigStore` a interface aplica os valores em `Settings`, instancia `TelegramRuntime` e inicia a thread de execução.
5. A captura ao vivo começa quando a sessão Telethon se conecta, autentica e resolve as entidades de origem.

O modal permite reconfigurar os valores pelo botão **Configurar credenciais**. Na página de APIs de afiliados, são solicitados os parâmetros Shopee (modo, App ID, Secret e Sub IDs) e Amazon (modo e Tracking ID), que podem ser alterados depois na aba de marketplaces. As alterações de rotas/publicador feitas no editor de canais requerem reinicialização do runtime.

### Persistência da configuração

| Arquivo | Conteúdo |
|---|---|
| `data/admin_password.json` | Hash PBKDF2-SHA256 + salt da senha de administração |
| `data/telegram_credentials.json` | API ID, API Hash, telefone, conversão habilitada e Sub ID geral |
| `data/routing.json` | Origem/destino/regras, modo de publicação e token Bot API |
| `data/marketplaces.json` | Estratégias e credenciais por marketplace, incluindo Shopee/Amazon configuradas no modal ou na aba específica |
| `data/posting_preferences.json` | Modo random/none e limites aleatórios 5–17 s |
| `data/relay.sqlite3` | Eventos, recibos, conversões e referências manuais |
| `data/relay_user.session` | Sessão Telethon autorizada |
| `data/runtime.log` | Log local da execução |

Arquivos de `data/` são locais e sensíveis. O código tenta limitar permissões em sistemas POSIX; no Windows, a proteção depende das permissões da pasta/usuário. Os arquivos com API Hash, token Bot API e secrets de afiliados não são criptografados nesta versão. Nunca compartilhar `data/`, `.env`, sessão, banco ou logs sem saneamento.

## 3. Camadas e dependências

- `app/admin`: interface Tkinter, hash de senha, modal de credenciais e interação administrativa.
- `app/core`: modelos de domínio, pipeline, repescagem e pacing.
- `app/links`: allowlist de domínios diretos, padrões de produto, extração de URLs e chaves de produto.
- `app/affiliates`: interface de conversores, serviço de roteamento de adapters e configuração por marketplace.
- `app/telegram`: autenticação Telethon, runtime, Bot API, relay e fan-out.
- `app/storage`: SQLite e persistência de estado.
- `app/routing.py`: validação e persistência das relações origem→destino.

As dependências externas centrais são Telethon (sessão leitora), httpx (Bot API e APIs de afiliados) e python-dotenv (modo CLI/configuração de caminhos). Tkinter vem com a instalação normal de Python no Windows.

## 4. Filtro de links de produto

`app/links/catalog.py` mantém duas tabelas separadas:

- `MARKETPLACE_DOMAINS`: domínios conhecidos e alguns shorteners de saída, para validar URLs afiliadas retornadas por adaptadores.
- `DIRECT_PRODUCT_HOSTS`: hosts exatos permitidos para capturar URLs de entrada. Shorteners não são incluídos.

`identify_direct_product_marketplace(url)` aplica, sem rede:

1. parse seguro da URL;
2. esquema `https` obrigatório;
3. rejeição de userinfo e portas fora de `None`/443;
4. normalização IDNA, caixa baixa e remoção apenas de `www.`;
5. correspondência exata de host na allowlist;
6. regex específica do marketplace para o caminho/identificador de produto.

O código não realiza GET/HEAD, não segue redirect, não consulta preview e não expande shorteners. `extractor.inspect_message_links()` analisa texto/caption, `entities[].url` e botões URL; devolve candidatos aceitos e a lista de rejeitados.

O pipeline requer `candidates` não vazio e `rejected_urls` vazio. Se houver qualquer URL rejeitada, bloqueia o evento por completo para impedir que uma mensagem com um produto verdadeiro também distribua um encurtador oculto/externo. O estado persistido é `IGNORED_BY_PRODUCT_URL_FILTER`.

Alterar allowlist requer:

- confirmar primeiro um exemplo atual de URL oficial da página de produto;
- restringir o host a domínio exato, não usar sufixo arbitrário;
- adicionar regex que identifique produto e não categoria/busca/home;
- criar testes positivos e negativos para shortener, subdomínio lookalike, HTTP, userinfo, porta customizada e página genérica;
- atualizar `docs/PROJETO.md` e `docs/TESTES.md`.

## 5. Pipeline de processamento

`MessagePipeline.process()`:

1. inspeciona links e valida elegibilidade;
2. registra claim do evento para idempotência;
3. bloqueia evento inválido antes de enviar conteúdo;
4. associa `event_key` ao relay;
5. encaminha a mensagem/álbum original;
6. persiste os recibos de cada destino;
7. converte os candidatos, isolando exceção global por resultado;
8. persiste cada `ConversionResult` em `conversion_attempts`, para consulta local;
9. escolhe/renderiza um template da categoria e edita a mensagem/legenda já encaminhada; links afiliados bem-sucedidos são usados no texto/botões, e o original permanece quando a conversão falha;
10. finaliza o status do evento. Nenhum aviso de conversão é enviado como nova mensagem aos destinos.

A falha de conversão nunca desfaz uma publicação original elegível. A falha de publicação é distinta e marcada como `FAILED_RELAY` ou falha parcial por destino.

### Idempotência e fan-out

`RoutedTelegramRelay` percorre destinos sequencialmente. Após sucesso, `Database.mark_destination_delivered()` grava os IDs retornados. Em uma repetição, destinos com recibos são ignorados e só os que faltaram são tentados. Uma falha em um destino não bloqueia os demais.

## 6. Pacing e limites do Telegram

`PostingPaceConfig` oferece:

- `random`: intervalo aleatório uniforme entre `minimum_seconds=5` e `maximum_seconds=17`, padrão recomendado;
- `none`: não inserir pausa artificial.

`DeliveryPacer` é chamado antes de cada publicação por destino. O envio continua sequencial; o modo `none` não abre concorrência em massa nem garante que 100 posts serão aceitos de imediato. A edição de template é parte do processamento do post encaminhado, não uma mensagem adicional.

O pacing manual é independente dos limites da plataforma:

- Telethon `FloodWaitError`: `_with_flood_wait()` aguarda o número de segundos informado e então tenta novamente; após o limite de tentativas, retorna falha.
- Bot API: `BotApiClient.call()` lê `parameters.retry_after` para HTTP 429 ou resposta de erro 429, aguarda o valor informado e tenta novamente.

Nunca reduzir ou ignorar o tempo imposto pelo Telegram. O delay aleatório é uma preferência de cadência, não uma garantia contra sanções ou uma técnica de evasão.

## 7. Autenticação Telegram e publicação

A autenticação do leitor é explícita: `connect()` → `is_user_authorized()` → `send_code_request()` → entrada do código no painel → `sign_in()`. Se houver 2FA, solicita a senha e usa `sign_in(password=...)`. A sessão é armazenada no caminho configurado em `telegram_session_path`.

Publicadores:

- `user`: `TelegramRelay` publica pela sessão Telethon.
- `bot`: `BotApiRelay` usa token da Bot API. Tenta `copyMessages`; se não houver acesso à origem, usa Telethon para baixar texto/mídia e envia por métodos de envio da Bot API. Mensagens protegidas não são copiadas nem contornadas.

A conta leitora precisa acessar as origens. O bot publicador precisa ter direito de publicar nos destinos. O Bot API token é segredo; ID numérico do bot não é credencial.

## 8. Conversores de afiliados

`AffiliateService` delega cada candidato ao adapter por marketplace. A configuração é recarregada de `data/marketplaces.json` antes das conversões. A página de afiliados também é apresentada no modal inicial para que as credenciais não precisem ser editadas no `.env`; como são opcionais para captura/publicação, podem ser deixadas vazias e configuradas depois na aba Marketplaces e afiliados.

Nesta versão, o adapter Shopee pode usar o conector GraphQL quando as credenciais e o acesso à Open API estão habilitados; fallback de referência manual pode ser usado. O adapter Amazon pode aplicar uma Tracking ID configurada a links diretos com ASIN; essa montagem não confirma atribuição/comissão. Os outros marketplaces usam referências manuais geradas pelo operador, sem inventar credenciais ou parâmetros.

Adaptadores devem validar domínio/marketplace de retorno, jamais expor secrets em notices/logs, não afirmar comissão final e incluir testes simulados para sucesso, credencial ausente, resposta inválida, timeout e referência manual.

## 9. Repescagem histórica

O botão solicita até 100 links globais dentre as origens. `TelegramRuntime._collect_source_history()` examina até `MAX_HISTORY_MESSAGES_PER_SOURCE` mensagens por origem, agrupa álbuns e só soma grupos sem URLs rejeitadas e com candidatos diretos. `select_latest_links()` seleciona os links mais recentes, retorna grupos em ordem cronológica para postar mais antigos primeiro. Grupo/álbum é unidade indivisível; se o limite for atingido no meio de um evento com vários links, todos os links do evento podem entrar, então o total pode exceder 100 ligeiramente.

A repescagem e a captura ao vivo compartilham o pipeline e o lock de processamento. Deduplicação e recibos por destino impedem reenvio de eventos já concluídos.

## 10. Testes e qualidade

Executar `python -m pytest -q` e `python -m compileall -q app tests`. Testes usam dados/canais/fakes; não fazem login Telegram nem usam credenciais reais. Homologação externa deve verificar permissões, envio de mensagens, mídia, bot, 429/FloodWait e APIs de afiliados no ambiente do titular.

## 11. Templates de publicação

`app/categories.py` define as categorias nativas. `app/messaging/templates.py` contém cinco templates nativos por categoria (40 modelos), validação de corpos e persistência de categorias/templates personalizados. Variáveis: `{product}`, `{link}`, `{price}`, `{price_line}`, `{promotion}`, `{promotion_line}`. `{product}` é obrigatório.

O serviço escolhe aleatoriamente dentro da categoria e exclui o último `template_id` persistido. A captura em tempo real e repescagem compartilham `_processing_lock`, portanto o registro do último template não sofre concorrência entre as duas rotinas. Para ativar rotação, exige-se pelo menos dois modelos. Categoria nova começa sem templates/rotação; nesse caso o texto é apenas nome do produto e preço, se detectado. O link original ou afiliado é colocado em botão inline.

O corpo renderizado edita o post já encaminhado: Telethon usa `edit_message`; Bot API usa `editMessageText` ou `editMessageCaption`. Limites do Telegram são respeitados. Se a edição falhar ou o texto exceder o limite da legenda, o conteúdo original não é removido nem enviado novamente. `event_offers` memoriza o resultado para que retries do mesmo evento não escolham outro template.

## 12. Log administrativo de conversões

Cada candidato gera uma linha em `conversion_attempts`. `list_conversion_attempts()` junta a tentativa com `processed_events` para mostrar data, marketplace, origem, URL original, URL afiliada e detalhe. A aba administrativa atualiza a cada três segundos; não gera mensagem no Telegram. A camada de apresentação diferencia `CONVERTED`/`REFERENCE_MATCH`, `TAG_APPLIED` (tag aplicada, atribuição não confirmada), falhas e `NOT_CONFIGURED`/`CONVERSION_DISABLED` (não tentados).

## 13. Roteamento por categoria

Quando `category_mode=True`, `RoutingConfig.__post_init__` calcula as fontes ativas somente das categorias habilitadas. Para cada origem, a lista de destinos é calculada pela interseção da sua categoria com `destination_categories`. Os endereços de origem continuam armazenados em `source_categories` mesmo quando uma categoria está desativada; `enabled_categories` pausa a captura sem apagar a configuração. Cada destino mantém `destination_names` e `destination_categories`.
