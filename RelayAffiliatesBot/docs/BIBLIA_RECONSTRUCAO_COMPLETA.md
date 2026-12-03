# Bíblia de Reconstrução Completa — RelayAffiliatesBot 0.6.0

Este documento descreve como reconstruir o RelayAffiliatesBot do zero, preservar seus contratos e validar cada camada. Foi escrito para que um desenvolvedor que não tenha participado da implementação consiga criar uma instalação equivalente sem depender de informações implícitas em conversas.

---

## 1. Definição do produto

### 1.1 Objetivo

Construir um aplicativo desktop Windows, independente de qualquer projeto Django, que acompanhe vários grupos/canais Telegram, detecte exclusivamente links diretos de produtos em marketplaces permitidos, roteie publicações entre origens/destinos definidos pelo administrador e tente converter links para programas de afiliados pertencentes ao operador.

### 1.2 Regras de produto que não podem ser alteradas sem decisão explícita

1. **Filtro antes de publicar.** Só passam mensagens com um ou mais links HTTPS diretos de produto em host aprovado e caminho reconhecido. Se a mensagem/conjunto de álbum contiver qualquer URL rejeitada, o grupo inteiro não é republicado.
2. **Não expandir encurtadores.** O programa não deve fazer GET/HEAD, seguir redirects, visitar páginas ou resolver links encurtados de grupo/marketplace. Encurtador não é origem elegível.
3. **Publicar antes de converter.** Para uma mensagem aprovada pelo filtro, a tentativa de conversão acontece somente depois que a publicação original for confirmada em cada destino alcançado.
4. **Conversão falhou não remove a publicação.** API inválida, segredo ausente, timeout, referência manual ausente ou conversor indisponível gera registro local na aba Avisos de conversão; nenhuma mensagem de aviso é publicada no destino. O link original fica no post.
5. **Templates alteram o post existente.** O pipeline edita texto/legenda após encaminhar; não cria post duplicado. Se editar falhar, o post original permanece.
6. **Templates não repetem consecutivamente por categoria.** O último `template_id` é persistido no SQLite; rotação exige no mínimo dois templates.
7. **Roteamento é por categoria.** A origem pertence a uma categoria; o destino seleciona categorias que deseja receber.
8. **Muitos-para-muitos.** Cada origem tem um ou mais destinos; cada destino pode receber várias origens. Nenhuma publicação é enviada a um destino fora da regra da origem.
9. **Idempotência.** Evento já entregue não deve ser republicado no mesmo destino. Recibos parciais permitem repetir apenas destinos que falharam.
10. **Autenticação antes do runtime.** No painel, autenticação administrativa e modal de configuração são concluídos antes de instanciar/conectar o runtime Telegram.
11. **Intervalo configurável.** `random` introduz espera aleatória de 5–17s antes de cada publicação por destino; `none` remove apenas a pausa artificial. FloodWait/429/retry_after sempre são respeitados.
12. **Sem bypass de proteção.** Conteúdo marcado como protegido pelo Telegram não pode ser copiado por fallback.
13. **Sem inferir identificadores afiliados.** Tags, IDs, Sub IDs e secrets devem vir do titular/programa. Nunca improvisar identificadores.

## 2. Stack e ambiente

- Python 3.10 mínimo; Python 3.12 recomendado.
- Windows 10/11 como ambiente principal de entrega.
- Tkinter para painel desktop.
- Telethon 1.x para autenticação/leitura da conta de usuário.
- httpx para chamadas HTTP assíncronas.
- python-dotenv para configuração de execução por `.env`.
- SQLite para estado persistente local.
- pytest + pytest-asyncio para testes.

### 2.1 Criar ambiente

```bat
py -3.12 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
```

Dependências de runtime em `requirements.txt` devem conter pelo menos Telethon, httpx e python-dotenv. Dependências de desenvolvimento ficam em `requirements-dev.txt`.

## 3. Arquitetura em camadas

### 3.1 Admin

`app/admin/panel.py` mantém toda a UI Tkinter. `app/admin/conversion_log.py` traduz os estados persistidos para rótulos/cores da aba local. O painel possui abas próprias para monitoramento, log de conversão, origens/destinos por categoria, templates e marketplaces. O método `__init__`:

- cria o root e fila de logs;
- inicializa `runtime=None` e `runtime_thread=None`;
- apresenta login/senha;
- agenda polling da fila;
- não cria loop asyncio nem conecta ao Telegram.

Depois de autenticação, `_open_connection_setup()` abre o modal obrigatório com quatro páginas:

A. **Conta leitora e conversão**
- API ID;
- API Hash;
- telefone E.164;
- conversão habilitada;
- Sub ID geral.

B. **Origens e destinos**
- uma origem por linha;
- um destino por linha;
- regras no formato `@origem -> @destino1, @destino2`.

C. **Publicação**
- `user` ou `bot`;
- token completo de BotFather quando `bot`.

D. **APIs de afiliados**
- Estratégia Shopee (`manual`, `api_then_manual` ou `disabled`), App ID, App Secret e Sub IDs; API só deve ser habilitada se a conta possuir acesso Open API.
- Estratégia Amazon (`manual`, `tag_then_manual` ou `disabled`) e Tracking ID/tag de Associado.

As configurações de afiliados são opcionais para iniciar a captura. Salvar o modal atualiza `data/marketplaces.json` sem substituir as regras dos outros marketplaces.

Todos os campos são validados antes de persistir. Só então a UI instancia `TelegramRuntime`, cria uma thread daemon e apresenta o dashboard. As estratégias/campos Shopee e Amazon são persistidos pelo `MarketplaceConfigStore`; demais abas de marketplace mantêm suas configurações preexistentes.

### 3.2 Credentials store

`app/admin/credentials.py` deve:

- validar API ID inteiro positivo;
- validar API Hash de 32 caracteres hexadecimais;
- validar telefone no padrão internacional E.164 simplificado;
- armazenar apenas parâmetros persistentes; jamais guardar código Telegram nem senha 2FA;
- salvar por arquivo temporário + replace atômico;
- aplicar permissão privada quando suportada pelo sistema.

Arquivo: `data/telegram_credentials.json`.

### 3.3 Routing store

`app/routing.py` possui `RoutingConfig` e `RoutingConfigStore`.

Modelo:

```json
{
  "version": 1,
  "publisher_mode": "user",
  "bot_token": "",
  "sources": ["@origem_a"],
  "destinations": ["@destino_a", "@destino_b"],
  "routes": {"@origem_a": ["@destino_a", "@destino_b"]}
}
```

Validações obrigatórias:

- ao menos uma origem e destino;
- origem única, destino único;
- cada origem tem destino;
- todas as referências de rota apontam para destinos cadastrados;
- nenhum source de rota desconhecido;
- publicador é `user` ou `bot`;
- `bot` exige token no formato `{digits}:{secret}` (token completo).

Arquivo: `data/routing.json`.

### 3.4 Runtime

`app/telegram/runtime.py` pertence a um loop asyncio próprio. Deve:

- carregar configuração de roteamento;
- validar rotas antes de conectar;
- criar Telethon `TelegramClient` com API ID/Hash e sessão local;
- chamar autenticação explícita;
- resolver entidades de origem e destinos;
- criar adapters de publicação para cada destino;
- registrar handlers de evento novo e de álbum;
- fornecer `request_replay_last_links()` para a UI via `run_coroutine_threadsafe`;
- usar lock para serializar eventos/repescagem.

A conta leitora é necessária mesmo quando o publicador é Bot API: ela observa as origens e, quando permitido, baixa conteúdo para fallback.

### 3.5 Telegram auth

Fluxo de login do painel:

1. `client.connect()`;
2. `client.is_user_authorized()`;
3. `client.send_code_request(phone)`;
4. emitir evento UI `AUTH_INPUT_REQUIRED:CODE` e `TELEGRAM_CODE_SENT:<tipo de entrega>`;
5. receber valor por Future criado no loop;
6. `client.sign_in(phone, code, phone_code_hash=...)`;
7. se `SessionPasswordNeededError`, pedir senha de 2FA e chamar `client.sign_in(password=...)`.

A interface não pode depender de `input()` em thread de background. Timeout e código inválido devem ser informados. Reenvio de código deve usar nova solicitação controlada e respeitar limites.

### 3.6 Link catalog

`app/links/catalog.py` é a fonte única para decidir quais URLs de entrada são permitidas.

Separar dois propósitos:

- `MARKETPLACE_DOMAINS`: reconhecimento amplo para validar link afiliado de saída, podendo incluir shorteners conhecidos da própria loja;
- `DIRECT_PRODUCT_HOSTS`: hosts exatos autorizados para links de entrada.

Funções essenciais:

- `normalized_host(url)` — IDNA, lowercase, remove ponto final e apenas prefixo `www.`;
- `identify_marketplace(url)` — reconhecimento de domínio amplo;
- `identify_direct_product_marketplace(url)` — valida HTTPS, host exato, porta, userinfo, caminho do produto;
- `rejected_url_reason(url)` — motivo informativo do bloqueio.

Nunca usar `host.endswith(domain)` para allowlist de entrada, porque isso aceitaria `amazon.com.br.evil.example`. Usar membership exato.

Hosts de entrada desta versão:

| Loja | Hosts | Formato indicativo |
|---|---|---|
| Shopee | `shopee.com.br` | `/product/shop/item` ou `-i.shop.item` |
| AliExpress | `aliexpress.com`, `pt.aliexpress.com` | `/item/id.html` |
| Mercado Livre | `mercadolivre.com.br`, `produto.mercadolivre.com.br` | caminho com `MLB` seguido de ID |
| Amazon | `amazon.com.br`, `amazon.com` | `/dp/ASIN`, `/gp/product/ASIN`, `/gp/aw/d/ASIN` |
| Magalu | `magazineluiza.com.br`, `magazinevoce.com.br` | `/p/slug` ou `/produto/slug` |
| Shein | `br.shein.com` | caminho com `-p-ID.html` |
| Temu | `temu.com` | `/product-g-ID.html` ou `goods.html?goods_id=...` |
| Casas Bahia | `casasbahia.com.br` | caminho `/p/` ou `/produto/` |
| Ponto | `pontofrio.com.br` | caminho `/p/` ou `/produto/` |
| Extra | `extra.com.br` | caminho `/p/` ou `/produto/` |
| Carrefour | `carrefour.com.br` | caminho `/p/`, `/produto/` ou `/a-ID` |
| KaBuM | `kabum.com.br` | `/produto/ID/...` |
| Americanas | `americanas.com.br` | `/produto/ID` ou `/p/slug` |
| Netshoes | `netshoes.com.br` | caminho de produto `/p/` ou slug-ID `/p` |
| Fast Shop | `fastshop.com.br` | caminho `/p/` ou `/produto/` |

Esse catálogo é conservador; padrões reais mudam e alguns marketplaces servem páginas em hosts alternativos. Não ampliar sem confirmar URL atual de produto e acrescentar teste.

### 3.7 Extractor

`app/links/extractor.py` extrai links de:

- `message.message` / caption;
- `message.entities` quando a entidade tem `.url` (texto oculto);
- `message.reply_markup.rows[].buttons[].url`.

Retorna `(candidates, rejected_urls)`. Deduplique URL textual repetida. Uma URL que aparece num entity e no texto deve contar uma vez.

### 3.8 Pipeline

`app/core/pipeline.py` implementa o contrato:

```text
inspect URLs
    ↓
claim event in SQLite
    ↓
if rejected URL OR no direct product candidate -> stop/no repost
    ↓
forward original to every mapped destination
    ↓
persist destination receipts
    ↓
convert links independently
    ↓
persist conversion results
    ↓
persist event offer (template + selected links)
    ↓
edit the already-forwarded post / caption and attach inline product buttons
```

Não permitir que `candidate_override` da repescagem introduza uma URL não reconhecida pela extração atual. Interseccionar os overrides com candidatos detectados.

### 3.9 Pacing

`app/core/pacing.py`:

- `PostingPaceConfig(mode='random', minimum_seconds=5, maximum_seconds=17)`;
- `PostingPaceStore` JSON local;
- `DeliveryPacer.before_post()` espera `random.uniform(5,17)` no modo random;
- modo none retorna sem sleep artificial.

`RoutedTelegramRelay` chama o pacer antes de enviar por destino. Não há avisos de conversão publicados nos destinos. A edição do post para aplicar template é parte do processamento da mesma publicação.

### 3.10 Limites da plataforma

- Telethon: detectar FloodWaitError pelo `.seconds`, esperar o intervalo informado e tentar novamente com limite finito.
- Bot API: tratar HTTP 429 / `error_code==429`, ler `parameters.retry_after`, esperar pelo menos o valor recebido e então retry limitado.
- Se o limite persistir, registrar falha. Nunca ignorar o prazo nem diminuir o número.

### 3.11 Relay e publicação

Contrato usado pelo pipeline:

```python
async def forward(messages: list[Any], source_chat: str | None = None) -> list[Any]: ...
async def apply_offer(message_id: int, text: str, *, link_urls: list[str] | None = None, has_media: bool = False) -> bool: ...
```

`send_notice` pode existir no relay por compatibilidade, mas não é chamado pelo pipeline v0.6.0. O status de cada link é exibido no painel local.

`TelegramRelay` publica por conta pessoal. `BotApiRelay` publica por token Bot API, tenta `copyMessages`, e somente em falha permitida envia texto/mídia obtidos pela conta leitora. Se houver `noforwards`/`has_protected_content`, levantar erro; nunca baixar ou re-enviar para contornar proteção.

`RoutedTelegramRelay` itera destinos sequencialmente, controla pacing, espera FloodWait, grava recibos e permite retomar somente as rotas faltantes.

### 3.12 Affiliate adapters

`app/affiliates/base.py` define o protocolo. `AffiliateService` escolhe adapter pelo marketplace, e cada adapter retorna `ConversionResult`.

- Shopee: API GraphQL se conta tiver acesso e credenciais; referência manual como fallback. Erro/timeout deve produzir falha clara.
- Amazon: adiciona/substitui parâmetro `tag` em URL direta de produto com ASIN usando tag fornecida pelo usuário. Não chamar isso de validação oficial da Amazon.
- Outros: referências criadas pelo titular do programa. Não inferir tags, secrets ou códigos.

Um adapter não deve alterar a elegibilidade de uma mensagem nem impedir o encaminhamento original. Mensagem de relatório não deve expor segredo.

### 3.13 SQLite

`app/storage/database.py` é responsável por persistir:

- evento e status;
- origem e IDs de mensagens;
- IDs encaminhados por destino;
- resultado de conversão por URL;
- referência manual por marketplace/produto/URL;
- último template por categoria (`template_last_used`);
- texto/links renderizados de cada evento (`event_offers`).

O banco é local e pode conter URLs e dados operacionais; não compartilhar sem saneamento.

## 4. Reconstrução da árvore

Criar os pacotes:

```text
app/admin
app/affiliates
app/core
app/links
app/messaging
app/storage
app/telegram
tests
data
docs
```

Criar `__init__.py` em cada pacote Python. Implementar módulos seguindo `ESTRUTURA.md` e esta bíblia. Não misturar a lógica de Telegram com a interface Tkinter; a UI solicita ações por `asyncio.run_coroutine_threadsafe` e recebe logs por queue.

## 5. Configuração e arquivos locais

### 5.1 `.env`

Para painel, as credenciais e as rotas são pedidas no modal e persistidas em `data/`. `.env` permanece para paths/compatibilidade e modo CLI.

Variáveis esperadas:

- `TELEGRAM_API_ID`, `TELEGRAM_API_HASH`, `TELEGRAM_PHONE` (CLI/fallback);
- `TELEGRAM_ROUTING_FILE`;
- `TELEGRAM_PUBLISHER_MODE`, `TELEGRAM_BOT_TOKEN` (compatibilidade/fallback);
- `TELEGRAM_SESSION_PATH`;
- `DATABASE_PATH`;
- `ADMIN_PASSWORD_FILE`;
- `AFFILIATE_CONFIG_FILE`;
- `TELEGRAM_CREDENTIALS_FILE`;
- `POSTING_PREFERENCES_FILE`;
- `OFFER_TEMPLATES_FILE` (padrão `data/templates.json`);
- `AFFILIATE_CONVERSION_ENABLED`, `AFFILIATE_SUB_ID`;
- `SHOPEE_API_ENABLED`, `SHOPEE_APP_ID`, `SHOPEE_SECRET`, `SHOPEE_SUB_IDS` (compatibilidade; preferir aba Marketplace).

Não versionar `.env`, sessão, `data/*.json` com secrets, banco ou logs privados.

### 5.2 Formatos

Credenciais `data/telegram_credentials.json`:

```json
{
  "version": 1,
  "api_id": "12345678",
  "api_hash": "32_hex_characters_here",
  "phone": "+5511999999999",
  "conversion_enabled": "true",
  "affiliate_sub_id": "telegram_relay"
}
```

Pacing `data/posting_preferences.json`:

```json
{"version": 1, "mode": "random", "minimum_seconds": 5, "maximum_seconds": 17}
```

Rotas e publicador: ver o modelo em `routing.json` acima.

## 6. Como reconstruir por etapas e issue order

Cada etapa deve ser um commit separado e testável:

### Commit 1 — Projeto e config

- criar pyproject/requirements/CLI/config/settings;
- criar `.gitignore`, data e docs;
- teste de leitura de env e validação.

### Commit 2 — Domínios e extração

- implementar catalog com hosts exatos e padrões de produto;
- implementar extractor para texto, hidden entities e botões;
- testes positivos/negativos para cada host e shorteners.

### Commit 3 — SQLite e idempotência

- schema eventos, conversões, referências e recibos;
- teste de evento repetido, falhas e transações.

### Commit 4 — Pipeline

- filtro primeiro;
- envio original antes da conversão;
- resultados por URL exibidos na aba administrativa Avisos de conversão;
- testes de elegibilidade, ordem e falha.

### Commit 5 — Conversores

- adapter protocol;
- Shopee (mock HTTP + assinatura e resposta);
- Amazon (tag + ASIN);
- manual adapter;
- testes de erro/timeouts e ausência de segredo.

### Commit 6 — Telegram/auth

- Telethon session;
- send_code_request e 2FA; input adapter painel/terminal;
- testes simulados da máquina de estados.

### Commit 7 — Relay e rotas

- Telethon relay, Bot API relay, copy/fallback;
- routing store many-to-many;
- retry FloodWait/429;
- testes de envio e permissões simuladas.

### Commit 8 — Repescagem

- ler histórico por origem;
- agrupar albums;
- selecionar últimos N links globalmente;
- compartilhar filtro/pipeline com eventos ao vivo;
- testar limite/ordenação/dedup.

### Commit 9 — Pacing

- delay random e none;
- integração no fan-out;
- testes com sleeper/uniform injetados;
- garantir 429/FloodWait continua.

### Commit 10 — Painel

- login;
- modal inicial de todas credenciais/rotas/publicador;
- runtime só inicia após salvar;
- log, replay, pacing, marketplace tabs, editor de rotas;
- smoke test import/interface.

### Commit 11 — Documentação e release

- atualizar README, changelog, arquitetura, projeto, estrutura, testes e esta bíblia;
- executar pytest, compileall, zip -T;
- verificar que `.env`, sessão, dados privados e logs não entram no pacote.

## 7. Instalador e diagnóstico Windows (introduzido em v0.5.1 e mantido em v0.6.0)

`install.bat` deve preferir Python 3.12 via Python Launcher (`py -3.12`) e usar `py -3` como fallback; se o launcher não existir, tenta `python`. Antes de criar o ambiente, validar Python >=3.10 e importar `tkinter`. Criar/reutilizar `.venv`, atualizar pip, instalar `requirements.txt` e validar importações de Telethon, httpx, python-dotenv e Tkinter. Registrar stdout/stderr em `install.log`. Todos os caminhos de sucesso e falha terminam em `pause`, de modo que o terminal não desapareça antes de o operador ler o resultado.

`run.bat` verifica `.venv`, cria `data/`, inicia `python -X utf8 -m app admin` e pausa se houver código de saída diferente de zero. `diagnostico.bat` gera `data/diagnostico.txt` com versão Python, importações, compilação e `check-config`; não deve imprimir intencionalmente tokens ou API Hash. O relatório ainda pode conter caminhos locais e mensagens de erro, então deve ser revisado antes de compartilhamento.

## 8. Comandos de execução

Windows CMD:

```bat
install.bat
run.bat
```

Painel:

```bash
python -m app admin
```

Modo terminal:

```bash
python -m app run
```

Testes:

```bash
python -m pytest -q
python -m compileall -q app tests
```

## 9. Operação recomendada

1. Iniciar no painel.
2. Autenticar senha administrativa.
3. Conferir API ID/Hash/telefone, origens, destinos/rotas e publicador no modal.
4. Concluir autenticação Telegram, se necessária.
5. Testar uma mensagem direta de produto autorizada.
6. Revisar logs e destino.
7. Deixar pacing `random` 5–17 s no uso comum.
8. Usar `none` apenas em teste controlado; limites Telegram continuam ativos.
9. Fazer repescagem depois de verificar filtro e permissões.
10. Configurar os adapters afiliados individualmente; testar atribuição nos portais oficiais antes de divulgação.
11. Conferir a aba Avisos de conversão; conferir os templates ativos e as categorias de roteamento antes de produção.

## 10. Segurança, privacidade e recuperação

- Nunca solicitar/capturar senha da conta Telegram na inicialização normal; somente senha 2FA em diálogo temporário quando o Telegram pedir.
- Não gravar código de login nem 2FA.
- Tratar API Hash, Bot Token, App Secret e tracking IDs como segredos.
- Arquivos locais JSON são plaintext nesta versão. Usar permissões restritas do Windows e conta de usuário confiável; considerar Windows Credential Manager/DPAPI numa versão futura.
- Não commitar `data/`, `.env`, `*.session`, SQLite ou logs.
- Não contornar FloodWait, 429, proteção de conteúdo ou restrição de permissão.
- Fazer backup de `data/` com o programa encerrado; armazenar backup em local privado.
- Antes de apagar uma sessão corrompida, fazer cópia; nunca apagar banco apenas para reiniciar autenticação.

## 11. Critérios de aceite da reconstrução

A reconstrução não deve ser considerada pronta até:

- `pytest` verde;
- `compileall` verde;
- modal bloqueia start com campos/rotas inválidos;
- captura ao vivo e repescagem usam a mesma regra de URL;
- todas mensagens com URLs não permitidas são bloqueadas;
- mensagens elegíveis são publicadas antes da conversão;
- modo random espera 5–17 s;
- modo none remove só espera artificial;
- FloodWait/429 espera tempo reportado;
- roteamento many-to-many e recibos funcionam;
- UI apresenta erro legível e log sem secrets;
- documentação corresponde ao código e ao número de testes executados;
- ZIP é íntegro e não carrega segredos/sessão/banco real.

## 12. Release v0.6.0 — conversão em log, roteamento por categorias e templates

### 12.1 Log de conversão sem mensagens extras

O pipeline grava cada `ConversionResult` em `conversion_attempts`. A interface consulta `Database.list_conversion_attempts(500)` e atualiza a tabela a cada três segundos. Colunas: data/hora, resultado, marketplace, origem, URL original, URL afiliada e motivo. Status `REFERENCE_MATCH` aparece como convertido por referência; `TAG_APPLIED` aparece como tag aplicada — validar, porque não prova atribuição; falhas aparecem como não convertido; `NOT_CONFIGURED`/`CONVERSION_DISABLED` como não tentado. Nenhum relatório é enviado ao chat destino.

### 12.2 Categorias de origem e roteamento

O módulo `app/categories.py` fornece oito categorias nativas: cozinha, banheiro, sala, quarto, garagem, quintal, acessórios e roupas. O painel apresenta checkbox para ativar/pausar cada categoria e botão Configurar para editar as origens. Desmarcar pausa as origens sem excluir seus endereços.

Cada destino é cadastrado com nome de exibição, ID/username/link e conjunto de categorias recebidas. Em `RoutingConfig` category_mode, as origens em categorias habilitadas são ativas; cada origem herda a lista de destinos que selecionaram a categoria correspondente. Um destino pode receber mais de uma categoria; múltiplas origens da categoria são encaminhadas para esse mesmo destino.

Categorias personalizadas criadas no TemplateStore também aparecem nos editores de origem/destino. As categorias adicionais e as origens são persistidas em `data/routing.json` no esquema category_mode. O arquivo legado continua sendo carregado e é migrado assistidamente para Acessórios na interface.

### 12.3 Templates

`app/messaging/templates.py` contém cinco modelos nativos para cada categoria (40 modelos). Os templates são armazenados como dataclasses `OfferTemplate`; modelos nativos não podem ser removidos. Modelos personalizados e categorias extras são gravados em `data/templates.json`.

Variáveis aprovadas: `{product}`, `{link}`, `{price}`, `{price_line}`, `{promotion}`, `{promotion_line}`. `{product}` é obrigatório. Limite de 3.500 caracteres para template personalizado. Quando preço ou promoção não forem identificados, a linha que contém o respectivo placeholder opcional é removida por completo, evitando emojis soltos.

A seleção aleatória exclui o ID do último template usado naquela categoria, persistido em `template_last_used`. A operação serializa captura ao vivo e repescagem pelo lock de processamento do runtime. Para ativar uma categoria, são exigidos pelo menos dois templates. Categoria personalizada começa com templates desativados; sem template habilitado o texto contém só nome e preço (se reconhecido), enquanto o link fica em botão inline.

### 12.4 Aplicação ao post publicado

O pipeline encaminha primeiro o conteúdo original; converte os links; define para cada candidato o link afiliado quando `success=True`, ou o original em caso de falha; salva template/link em `event_offers` e pede ao relay para editar a primeira mensagem do post no destino. Telethon usa `edit_message`; Bot API escolhe `editMessageText` ou `editMessageCaption`. Link(s) também são apresentados como botão inline. Uma edição não permitida ou fora do limite de legenda/texto não desfaz a entrega original. A oferta de evento é cacheada para retry determinístico sem escolher outro template.

### 12.5 Testes v0.6.0

Os testes cobrem 40 modelos nativos, seleção sem repetição, categoria personalizada sem template, habilitação com no mínimo dois modelos, validação de variáveis, extração de preço/promoção/link convertido, fallback de link original, edição via Bot API/Telethon e mapeamento dos status de conversão no log local. A suíte da versão 0.6.0 foi executada nesta revisão: **134 testes aprovados**. A compilação Python também foi aprovada. Esses testes usam mocks para serviços externos e não substituem homologação com Telegram, canais reais ou APIs de afiliados.
