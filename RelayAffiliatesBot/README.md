# RelayAffiliatesBot 0.6.0

Aplicativo desktop independente para monitorar origens Telegram, aceitar somente links diretos de produtos de marketplaces autorizados, republicar mensagens elegíveis em destinos roteados e tentar converter cada produto em link afiliado. Não depende do Scallora/Django.

## Regras fundamentais

1. A captura ao vivo inicia automaticamente **depois** que o administrador autentica no painel e salva o modal de configuração inicial.
2. Antes de publicar, o programa aplica a allowlist de URLs de produto: HTTPS, host direto exato e caminho de produto reconhecido.
3. Não expande shorteners nem segue redirecionamentos. URLs de grupo/campanha, shorteners oficiais como origem, páginas de busca/categoria/home e domínios externos são rejeitados.
4. Se uma mensagem/álbum tiver pelo menos um link rejeitado, o evento inteiro não é republicado. Essa regra impede que um post passe junto com um encurtador intermediário.
5. Para mensagens elegíveis, a publicação original acontece antes da conversão. Falha de API, credencial ou referência não desfaz a publicação; o resultado fica na aba local **Avisos de conversão**, sem publicar mensagens extras de aviso nos destinos.
6. Após a conversão, o programa tenta aplicar o template à mensagem já publicada. O link afiliado substitui o original quando a conversão retorna sucesso; caso contrário, permanece o link original. Se a edição falhar, o post original continua no destino.
7. Origens são agrupadas por categorias e destinos escolhem quais categorias recebem. Um destino pode receber várias categorias; várias origens podem alimentar o mesmo destino.
8. SQLite registra eventos, recibos por destino, resultados de conversão e o último template usado por categoria para evitar repetição consecutiva.

## Instalação no Windows

1. Extraia o ZIP para uma pasta permanente, por exemplo `C:\RelayAffiliatesBot`.
2. Instale Python 3.10 ou superior (3.12 recomendado) e marque **Add Python to PATH**. Use a distribuição oficial para Windows com Tcl/Tk habilitado.
3. Execute `install.bat` e aguarde a mensagem de conclusão. O instalador mantém a janela aberta em caso de erro e registra detalhes em `install.log`.
4. Execute `run.bat`.
5. No primeiro acesso, crie a senha administrativa. Depois, preencha o modal inicial descrito abaixo.

Se o instalador fechar sem mostrar o resultado, abra o CMD na pasta do projeto e execute `install.bat`; também é possível clicar com o botão direito e escolher **Executar no Terminal**. Confira `install.log` para identificar falhas de Python, Tkinter, rede, pip ou dependências. Para gerar um relatório sem credenciais, execute `diagnostico.bat`.

O painel não exige editar `.env` para informar as credenciais e rotas. O arquivo `.env` é mantido para execução no terminal e configuração de caminhos/compatibilidade.

Instalação manual:

```bat
py -3.12 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
python -m app admin
```

## Modal inicial — antes da captura

Após a autenticação administrativa, o painel abre uma janela com quatro páginas. O runtime não é criado nem conecta ao Telegram enquanto esse modal não for validado e salvo.

### Conta leitora e conversão

- **Telegram API ID:** obtenha em [my.telegram.org](https://my.telegram.org), na seção API Development Tools.
- **Telegram API Hash:** o hash de 32 caracteres obtido no mesmo portal.
- **Telefone:** número da conta leitora no formato internacional, por exemplo `+5511999999999`.
- **Ativar conversão:** controla a tentativa de converter links; desativá-la não desativa o encaminhamento de mensagens que passaram pelo filtro.
- **Sub ID geral:** etiqueta de rastreamento opcional.

O código de login e a senha 2FA, quando solicitados pelo Telegram, são pedidos em uma janela separada e não são armazenados.

### Origens e destinos

O modal inicial aceita uma configuração inicial simples. Depois de conectar, use a aba **Origens e destinos** para organizar a operação por categorias:

- Cozinha, Banheiro, Sala, Quarto, Garagem, Quintal, Acessórios e Roupas.
- Cada categoria tem um checkbox para ativar/pausar e o botão **Configurar** para inserir uma origem por linha.
- Na lista de destinos, cadastre nome de exibição, ID numérico ou `@username`/link `t.me` e marque as categorias que o destino receberá.
- Ao salvar, cada origem da categoria ativa é roteada somente para destinos que marcaram aquela categoria.

Categorias desativadas mantêm os endereços cadastrados, mas não geram captura. A conta leitora precisa ser membro das origens e ter acesso às mensagens; o publicador precisa ter permissão nos destinos.

### Publicação

Escolha:

- **Minha conta pessoal:** usa a sessão Telethon como leitor e publicador.
- **Meu bot:** usa Telegram Bot API para publicar; exige o token completo fornecido pelo `@BotFather`. O ID numérico ou o `@username` do bot não substituem o token. Adicione o bot aos destinos e conceda permissão para publicar.

A conta leitora Telethon continua sendo necessária nos dois modos para acompanhar as origens e, se necessário, obter mídia para o fallback do publicador bot.

### APIs de afiliados

A quarta página solicita configurações que antes podiam ser fornecidas no `.env`: estratégia Shopee (`manual`, `api_then_manual` ou `disabled`), App ID, App Secret e Sub IDs; estratégia Amazon (`manual`, `tag_then_manual` ou `disabled`) e Tracking ID/tag. São campos opcionais para iniciar a captura. Só selecione `api_then_manual` quando a Shopee tiver liberado a Open API para sua conta; o programa exige App ID e Secret preenchidos. As credenciais ficam em `data/marketplaces.json` e também podem ser alteradas posteriormente na aba Marketplaces e afiliados.

Os valores são salvos em `data/telegram_credentials.json`, `data/routing.json` e `data/marketplaces.json`. No dashboard, **Configurar credenciais** permite reabrir o modal. O editor **Configurar canais e publicação** pode ser usado depois para alterar rotas/publicador; o runtime precisa reiniciar para aplicar as alterações.

## Filtro de URLs de produtos

O catálogo atual é definido em `app/links/catalog.py`. A allowlist de entrada é separada da lista ampla de domínios usada para reconhecer links afiliados de saída.

| Marketplace | Host direto autorizado |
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

Além do host, o caminho deve indicar um produto (por exemplo, `/dp/ASIN` na Amazon, `/item/ID.html` no AliExpress, `/product/shop/item` na Shopee, ID `MLB` no Mercado Livre ou `/product-g-ID.html` na Temu). A allowlist é conservadora: URLs legítimas com formato ainda não reconhecido serão bloqueadas até serem verificadas e incluídas com testes.

Shorteners como `amzn.to`, `shope.ee`, `s.shopee.com.br`, `meli.la`, `s.click.aliexpress.com` e `magazineluiza.onelink.me` não são permitidos como entrada. O mesmo vale para encurtadores privados de grupos, URLs de busca/categoria/home, HTTP, domínios lookalike, userinfo na URL, portas diferentes de 443 e parâmetros de redirecionamento com URL externa embutida. O bot não visita nem expande esses links.

O filtro lê URLs do texto/caption, entidades de URL oculto e botões URL. Uma mensagem com um produto aprovado e outro link rejeitado é bloqueada por inteiro. Isso é proposital para não distribuir o redirecionador que veio na mensagem de origem.

O filtro verifica host e formato do endereço; não valida estoque, preço, vendedor ou elegibilidade de comissão.

## Avisos de conversão (log local)

A aba **Avisos de conversão** é exclusiva do histórico local. Para cada URL, mostra data/hora, resultado, marketplace, origem, URL original, link afiliado e motivo. A lista atualiza automaticamente e pode ser atualizada manualmente. Os estados mais importantes são:

- `CONVERTIDO`: API ou referência manual retornou link afiliado;
- `TAG APLICADA — VALIDAR`: a Tracking ID Amazon foi aplicada à URL, mas isso não comprova atribuição nem comissão;
- `NÃO CONVERTIDO`: API, credencial, referência ou resposta falhou; o link original permanece no post;
- `NÃO TENTADO`: conversão desativada ou integração não configurada.

Nenhum desses avisos é enviado como mensagem adicional aos canais de destino.

## Origens por categoria e destinos

A aba **Origens e destinos** mantém as categorias nativas `cozinha`, `banheiro`, `sala`, `quarto`, `garagem`, `quintal`, `acessorios` e `roupas`. O checkbox pausa/ativa a categoria inteira; **Configurar** altera os grupos/canais de origem dentro dela. Cada destino tem nome de exibição e identificador, e uma seleção própria de categorias recebidas. A associação é calculada por categoria, não por origem individual em cada destino.

O armazenamento `data/routing.json` suporta o formato de categorias (`category_mode`). Configurações antigas são abertas em modo compatível e mapeadas para Acessórios na primeira migração pela tela. Confira as rotas antes de salvar.

## Templates de publicação

A aba **Templates** apresenta uma página por categoria. Cada uma das oito categorias nativas começa com cinco mensagens prontas (40 no total). O operador pode adicionar templates personalizados usando as variáveis:

- `{product}` — nome extraído do post original;
- `{link}` — links afiliados bem-sucedidos ou links originais quando a conversão não ocorreu;
- `{price}` / `{price_line}` — preço identificado;
- `{promotion}` / `{promotion_line}` — cupom, desconto ou chamada promocional identificada.

A seleção é aleatória, mas o SQLite guarda o último template utilizado por categoria e exclui esse modelo da próxima escolha. A rotação exige pelo menos dois templates habilitados para garantir que o anterior não seja repetido. Uma categoria nova começa sem templates e com a rotação desligada; sem template, o post recebe somente nome do produto e preço (quando encontrado), com o link disponibilizado em botão inline. O mesmo fallback é possível desmarcando a rotação em uma categoria nativa.

Templates são aplicados editando o texto/legenda do post já encaminhado, sem criar uma segunda mensagem. Em mensagens com mídia, há o limite de legenda da plataforma; se o template ultrapassar esse limite ou a edição não for permitida, a mensagem original continua publicada sem ser apagada.

## Ritmo de publicação

No dashboard, em **Intervalo entre publicações**, escolha:

- **Com delay aleatório (recomendado):** espera aleatoriamente de 5 a 17 segundos entre publicações por destino.
- **Sem delay configurado (modo de teste):** remove somente a pausa artificial; a fila permanece sequencial, sem envio paralelo em massa.

Mesmo no modo sem delay, Telethon `FloodWait` e Telegram Bot API HTTP 429/`retry_after` são sempre respeitados. O programa aguarda o período indicado pela plataforma antes da nova tentativa. O delay aleatório não garante ausência de restrições nem contorna políticas do Telegram.

A opção fica salva em `data/posting_preferences.json`.

## Marketplaces e afiliados

Cada marketplace tem uma subaba em **Marketplaces e afiliados**.

| Marketplace | Estratégia existente |
|---|---|
| Shopee | API GraphQL `generateShortLink` quando a Open API está liberada e credenciais disponíveis; referência manual como fallback |
| Amazon | aplica a Tracking ID/`tag` informada pelo operador a URLs de produto com ASIN; referência manual para os demais casos |
| Mercado Livre | referência manual do link gerado no portal de afiliados |
| AliExpress | referência manual; não utiliza a Affiliate API antiga identificada como depreciada |
| Magalu, Shein, Temu e demais | referência manual gerada pela própria conta do operador |

Para referências manuais, cadastre a URL original direta de produto e a URL afiliada gerada no portal oficial. A URL original deve passar pela allowlist direta; a URL afiliada deve pertencer ao mesmo marketplace e pode ser um shortener legítimo de saída reconhecido pelo catálogo.

A aplicação diferencia link gerado/montado de comissão validada. Uma tag Amazon inserida na URL não prova atribuição; uma resposta de API da Shopee não garante venda nem pagamento. Confirme tracking, pedidos e comissões nos relatórios do próprio marketplace.

## Captura ao vivo e repescagem

Depois da conexão Telegram, mensagens novas são processadas automaticamente. A ação administrativa **Repescar últimos 100 links** consulta o histórico das origens em conjunto, seleciona os 100 links mais recentes e processa em ordem cronológica. A unidade de publicação é a mensagem/álbum: se o link nº 100 estiver numa mensagem com outros links, todos os links dessa mensagem podem ser considerados, então o total pode exceder ligeiramente 100.

A repescagem usa o mesmo filtro e pipeline da captura ao vivo. Não republica eventos já concluídos. Eventos com falha/entrega parcial podem ser retomados sem duplicar destinos com recibos.

## Estrutura modular

```text
app/
  admin/       painel, senha, modal e credenciais
  affiliates/  adapters e configuração por marketplace
  core/        pipeline, pacing, modelos e repescagem
  links/       allowlist, padrões de produto e extractor
  storage/     SQLite e recibos
  telegram/    autenticação, runtime, relays e Bot API
  config.py    Settings/.env
  routing.py   relações origem -> destino
  __main__.py  comandos CLI

data/          sessão, banco, configurações locais e logs (privados)
docs/          projeto, arquitetura, estrutura, testes e bíblia
tests/         testes automatizados
```

## Testes

```bat
pip install -r requirements-dev.txt
python -m pytest -q
python -m compileall -q app tests
```

**Versão 0.6.0: 134 testes automatizados aprovados** neste ambiente de construção. Eles cobrem filtro de links, pipeline, pacing, limites simulados, autenticação, roteamento, repescagem e adapters de afiliados. Testes simulados não substituem homologação com uma conta Telegram real, permissões de canal, token de bot ou credenciais de marketplace.

## Documentação

A pasta `docs/` separa os materiais:

- `PROJETO.md` — finalidade, regras funcionais e limites.
- `ESTRUTURA.md` — árvore de arquivos, camadas e fluxo.
- `ARQUITETURA.md` — contratos técnicos, estado, persistência e integrações.
- `TESTES.md` — comandos, matriz de cobertura e homologação real.
- `BIBLIA_RECONSTRUCAO_COMPLETA.md` — reconstrução do zero, instalação, configuração, etapas de desenvolvimento e critérios de aceite.

## Segurança e limitações

- Mantenha a pasta `data/` privada. API Hash, Bot Token, App Secret e sessão Telethon são sensíveis; os JSON locais não são criptografados nesta versão.
- Não compartilhe `.env`, `data/`, `*.session`, banco ou logs sem remover segredos.
- A conta leitora precisa permanecer conectada e ter acesso às origens.
- O bot publicador precisa de permissão de escrita nos destinos.
- Conteúdo protegido não é contornado.
- A allowlist pode rejeitar formatos novos legítimos até que sejam validados e incluídos.
- O programa não garante ausência de limites Telegram e não valida comissões finais.

## Fontes técnicas

- Shopee Brasil — [Como gerar links de Afiliado ou ID de produto](https://help.shopee.com.br/portal/10/article/128461-Como-gerar-links-de-produtos-ou-lojas).
- Shopee — [Portal Open API](https://affiliate.shopee.com.br/open_api).
- Amazon Associates — [Políticas operacionais](https://associados.amazon.com.br/help/operating/policies) e [verificador de links/Store ID](https://associados.amazon.com.br/help/node/topic/G6253GFSARDQENZR).
- AliExpress / Alibaba Open Platform — [documentação Affiliate API](https://developer.alibaba.com/docs/doc.htm?articleId=118193&docType=1&treeId=674).
- Telegram Bot API — [copyMessages](https://core.telegram.org/bots/api#copymessages), [sendMediaGroup](https://core.telegram.org/bots/api#sendmediagroup) e [ResponseParameters/retry_after](https://core.telegram.org/bots/api#responseparameters).
- Telethon — [send_code_request](https://docs.telethon.dev/en/stable/modules/client.html#telethon.client.auth.AuthMethods.send_code_request) e [sign_in](https://docs.telethon.dev/en/stable/modules/client.html#telethon.client.auth.AuthMethods.sign_in).
