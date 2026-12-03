# Documento do Projeto — RelayAffiliatesBot 0.6.0

## Finalidade

RelayAffiliatesBot monitora grupos e canais do Telegram, identifica links diretos de produtos em marketplaces previamente permitidos, republica posts elegíveis para destinos definidos pelo administrador e tenta converter cada link para o programa de afiliados configurado. A aplicação é separada do Scallora e possui painel local Tkinter.

## Regras funcionais

1. O administrador autentica-se no painel local.
2. Antes de qualquer captura, o modal inicial solicita credenciais Telegram, origens, destinos, relações e publicador.
3. O programa conecta a conta leitora Telethon e começa a processar mensagens novas automaticamente.
4. Mensagens só são elegíveis se houver ao menos um link HTTPS direto de produto e nenhuma URL rejeitada no mesmo conjunto de mensagem/álbum.
5. Mensagens elegíveis são publicadas primeiro; conversão acontece depois.
6. Erro de API/credencial/referência não desfaz a publicação original; o resultado fica somente na aba local Avisos de conversão.
7. Mensagens que falham no filtro não são republicadas. Isso previne a distribuição de shorteners próprios de grupos ou URLs fora da allowlist.
8. Depois da conversão, um template pode editar o post já entregue, usando link afiliado quando houver sucesso e mantendo o original quando não houver.
9. O operador pode repescar os últimos 100 links encontrados no conjunto das origens.

## Hosts de entrada autorizados

A lista atual é mantida em `app/links/catalog.py` e usa hosts exatos:

| Marketplace | Host(s) aprovados para URL de entrada |
|---|---|
| Shopee | `shopee.com.br` |
| AliExpress | `aliexpress.com`, `pt.aliexpress.com` |
| Mercado Livre | `mercadolivre.com.br`, `produto.mercadolivre.com.br` |
| Amazon | `amazon.com.br`, `amazon.com` |
| Magalu | `magazineluiza.com.br`, `magazinevoce.com.br` |
| Shein | `br.shein.com` |
| Temu | `temu.com` |
| Casas Bahia | `casasbahia.com.br` |
| Ponto | `pontofrio.com.br` |
| Extra | `extra.com.br` |
| Carrefour | `carrefour.com.br` |
| KaBuM | `kabum.com.br` |
| Americanas | `americanas.com.br` |
| Netshoes | `netshoes.com.br` |
| Fast Shop | `fastshop.com.br` |

`www.` é normalizado para o host sem prefixo. Não se aceitam subdomínios arbitrários. A lista de padrões de caminhos em `_is_product_path()` exige que o caminho identifique um produto, por exemplo `/dp/ASIN` para Amazon, `/item/ID.html` para AliExpress, `/product/shop_id/item_id` para Shopee e identificador MLB no Mercado Livre.

### Bloqueios explícitos

- shorteners: `amzn.to`, `shope.ee`, `s.shopee.com.br`, `meli.la`, `s.click.aliexpress.com`, `magazineluiza.onelink.me`;
- domínio do grupo/campanha ou domínio externo;
- página inicial, pesquisa, categoria, loja ou vendedor sem padrão de produto;
- HTTP não criptografado, userinfo embutido, porta diferente de 443 e parâmetros de query que embutem um destino externo;
- domínio parecido/falso (`amazon.com.br.evil.example`).

O programa não tenta abrir ou expandir shorteners. Quando uma mensagem tem um produto válido e também um link inválido, o evento inteiro é bloqueado para evitar repostar o link intermediário que veio junto.

## Opções de ritmo

Painel → Monitoramento Telegram → Intervalo entre publicações:

- `random`: espera aleatória de 5 a 17 segundos antes de cada publicação por destino. Padrão recomendado.
- `none`: retira a espera artificial. Não publica em paralelo; a fila continua sequencial.

FloodWait do Telethon e HTTP 429/`retry_after` da Bot API são limites independentes e sempre respeitados. O modo sem delay não significa envio ilimitado nem garante terminar a repescagem sem pausas impostas pelo Telegram.

## Interface administrativa

### Modal inicial obrigatório

O runtime não é criado antes de salvar o modal. As páginas do modal são:

- **Conta leitora e conversão:** Telegram API ID, API Hash, telefone internacional, ativar/desativar conversão e Sub ID geral.
- **Origens e destinos:** lista de grupos/canais de origem, lista de destinos e regras `@origem -> @destino1, @destino2`.
- **Publicação:** conta pessoal Telethon ou Bot API; modo bot requer token completo do BotFather.
- **APIs de afiliados:** estratégia e credenciais opcionais da Shopee (modo, App ID, Secret e Sub IDs) e Amazon (modo e Tracking ID). Só ative os modos automáticos quando a conta tiver acesso e as credenciais forem válidas.

As credenciais da conta leitora ficam em `data/telegram_credentials.json`, rotas/token em `data/routing.json` e parâmetros Shopee/Amazon em `data/marketplaces.json`. O modal inicial também solicita estratégia, App ID, App Secret e Sub IDs Shopee e estratégia/Tracking ID Amazon; essas opções são opcionais para iniciar a captura. Os dados podem ser reabertos por **Configurar credenciais**. `.env` continua suportado para modo de terminal e caminhos locais, mas não é necessário editar para iniciar pelo painel.

### Painel depois da conexão

- **Monitoramento Telegram:** estado da sessão, log operacional, repescagem manual dos últimos 100 links e pacing;
- **Avisos de conversão:** log local por URL, com status, origem, links e motivo. Nada disso é enviado como aviso aos destinos;
- **Origens e destinos:** categorias nativas e personalizadas; checkbox de ativação, botão Configurar por categoria e cadastro de destinos com nome/ID e categorias recebidas;
- **Templates:** cinco modelos nativos por cada uma das oito categorias iniciais, modelos personalizados, categorias próprias e rotação aleatória sem repetir consecutivamente;
- **Marketplaces e afiliados:** uma subaba por marketplace e referências manuais.

## Conversão de afiliados

- Shopee: API de afiliados somente se a conta tiver acesso à Open API e credenciais válidas; pode usar fallback manual.
- Amazon: aplicação da Tracking ID informada pelo usuário em URLs compatíveis com ASIN; não é confirmação oficial de atribuição.
- Mercado Livre, AliExpress, Magalu, Shein, Temu e demais: referências afiliadas geradas pelo próprio titular e cadastradas no sistema, salvo futuros adapters documentados e validados.

Link criado ou montado não garante venda, atribuição, aprovação de comissão ou pagamento. Conferir o painel oficial do marketplace.


## Templates por categoria

`app/messaging/templates.py` fornece os 40 templates nativos e `TemplateStore` persiste categorias/modelos personalizados em `data/templates.json`. As variáveis permitidas são `{product}`, `{link}`, `{price}`, `{price_line}`, `{promotion}` e `{promotion_line}`. Toda mensagem personalizada deve conter `{product}` e respeitar o limite local de 3.500 caracteres.

`OfferTemplateService` usa `random.choice` sobre os modelos da categoria, excluindo o `template_id` armazenado como último uso em `template_last_used`. O processamento Telegram usa um lock compartilhado para serializar captura ao vivo e repescagem, evitando corridas no registro do último modelo. São necessários pelo menos dois templates para habilitar a rotação. Categoria sem templates habilitados recebe fallback de produto + preço; link fica disponível pelo botão inline.

O template é aplicado por edição do post já encaminhado via Telethon `edit_message` ou Bot API `editMessageText`/`editMessageCaption`; não há segundo post de aviso. Se a edição falhar, o post original permanece.

## Log local de conversões

Cada resultado é persistido em `conversion_attempts`. `Database.list_conversion_attempts()` devolve até 5.000 resultados recentes. A aba `Avisos de conversão` atualiza a cada três segundos e também oferece atualização manual. `REFERENCE_MATCH` é mostrado como conversão por referência; `TAG_APPLIED` é mostrado como tag aplicada que ainda exige validação no portal; statuses como `API_ERROR`, `REFERENCE_NOT_FOUND` e `INVALID_RESPONSE` são exibidos como não convertidos. `CONVERSION_DISABLED` e `NOT_CONFIGURED` aparecem como não tentados.

## Categorias e roteamento

`RoutingConfig` no modo `category_mode` persiste `source_categories`, `enabled_categories`, `destination_names` e `destination_categories`. A rota final de uma origem é a união dos destinos que selecionaram a categoria dessa origem. A lista inicial de categorias está em `app/categories.py`; categorias adicionais no TemplateStore aparecem também nos editores de origem/destino.

## Dependências e execução

- Python 3.10 ou superior; Python 3.12 recomendado.
- Telethon, httpx, python-dotenv.
- Tkinter para o painel Windows.
- SQLite integrado ao Python.

Windows: `install.bat` e `run.bat`. Painel: `python -m app admin`. Modo terminal: `python -m app run` com `.env` preenchido.

## Limites conhecidos

- Não existe garantia de imunidade a restrições da plataforma.
- Conta leitora precisa ser membro das origens e ter acesso ao histórico.
- Bot publicador precisa de permissões adequadas nos destinos.
- Mensagens protegidas não são contornadas.
- Botões/formatos especiais podem variar no fallback Bot API.
- A allowlist é conservadora: páginas/produtos cujo formato ainda não foi documentado podem ser rejeitados até atualização e teste.
- Não valida comissão final, preço, estoque ou disponibilidade do produto.
