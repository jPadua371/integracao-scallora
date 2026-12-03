# Changelog

## 0.6.0 — Log de conversão, roteamento por categorias e templates

- Criada a aba **Avisos de conversão**, que consulta o SQLite e mostra resultado, marketplace, origem, URL original, link afiliado e motivo. Os avisos de sucesso/falha deixaram de ser enviados como mensagens adicionais aos destinos.
- Ajustada a classificação dos resultados: conversão por referência manual (`REFERENCE_MATCH`) aparece como convertida; `TAG_APPLIED` aparece separadamente como tag aplicada que ainda exige verificação no portal; estados desativados/não configurados aparecem como não tentados.
- Reorganizada a aba **Origens e destinos** por categoria: Cozinha, Banheiro, Sala, Quarto, Garagem, Quintal, Acessórios e Roupas. Cada categoria pode ser pausada/ativada e configurada com várias origens.
- Destinos agora são cadastrados separadamente com nome de exibição, ID/endereço e seleção das categorias que recebem. A relação origem→destino é calculada por categoria e aceita múltiplas origens/destinos.
- Criada a aba **Templates** com cinco modelos nativos para cada uma das oito categorias (40 modelos), adição de templates personalizados e criação de categorias próprias.
- A seleção de modelos é aleatória e evita repetir consecutivamente o último template da mesma categoria, usando SQLite. A rotação exige pelo menos dois templates. Categoria sem template habilitado publica somente nome do produto e preço (se encontrado), mantendo o link em botão inline.
- Os templates são aplicados editando o post original já encaminhado, sem criar mensagem extra. Em caso de falha de edição, a mensagem original permanece. Link afiliado é usado quando a conversão tem sucesso; em falha, permanece o original.
- Adicionada persistência `data/templates.json`, tabelas SQLite `template_last_used` e `event_offers`, e camada `app/admin/conversion_log.py` para rótulos dos estados.
- Atualizados README, arquitetura, estrutura, documento de projeto, matriz de testes e Bíblia de Reconstrução Completa.
- Corrigida a exibição do resultado de referência manual e o tratamento de linhas opcionais de preço/promoção nos templates.

**Validação local:** 134 testes automatizados aprovados após execução integral; compilação Python e smoke imports aprovados. Homologação com Telegram real, permissões de edição, mídia/álbuns e canais de produção permanece necessária.

## 0.5.1 — Instalador resiliente e diagnóstico Windows

- Refeito `install.bat` para preferir Python 3.12, aceitar fallback para o Python 3 disponível, validar Python 3.10+, verificar Tkinter e criar/reutilizar `.venv`.
- Todas as saídas de instalação são registradas em `install.log`; erros exibem o log e mantêm o terminal aberto com `pause`.
- Verificação pós-instalação importa Telethon, httpx, python-dotenv e Tkinter antes de declarar sucesso.
- Refeito `run.bat` para informar pré-condições, manter a janela em caso de erro e apresentar o código de saída.
- Adicionado `diagnostico.bat` para gerar relatório local sem imprimir deliberadamente tokens ou API Hash.
- Atualizados README, documentação de estrutura, projeto, arquitetura, testes e bíblia de reconstrução.
- Validação do código: 114 testes automatizados aprovados e compilação Python; o comportamento do instalador `.bat` ainda precisa ser confirmado em Windows real.


## 0.5.0 — Filtro de produtos, pacing e configuração inicial por modal

- Criada allowlist estrita de hosts de entrada, separada da validação ampla dos domínios afiliados de saída.
- Captura aceita somente URLs HTTPS diretas de produtos em marketplaces autorizados, com padrões de caminho/ID específicos. Shorteners próprios de grupos, shorteners de marketplaces, páginas genéricas, domínios externos, HTTP, lookalikes, userinfo, portas customizadas e query strings com destino externo são rejeitados sem expandir redirects.
- Mensagens/álbuns com pelo menos um link rejeitado são bloqueados integralmente, inclusive na repescagem, para impedir que links intermediários sejam propagados.
- Adicionadas as opções de ritmo `random` (5–17 segundos aleatórios, padrão) e `none` (sem pausa artificial, envio sequencial). FloodWait Telethon e HTTP 429/`retry_after` da Bot API continuam sendo respeitados.
- O painel agora exige um modal antes de iniciar o runtime, com credenciais da conta leitora, ativação de conversão, Sub ID geral, origens, destinos, relações, identidade de publicação e campos opcionais de Shopee/Amazon. Bot API exige token completo; estratégias automáticas de afiliados validam os respectivos identificadores.
- A execução pelo painel não precisa editar `.env`; credenciais ficam em `data/telegram_credentials.json`, rotas/publicador em `data/routing.json`, pacing em `data/posting_preferences.json`. Modo CLI continua aceitando `.env`.
- Criada documentação separada: `docs/PROJETO.md`, `docs/ESTRUTURA.md`, `docs/TESTES.md` e `docs/BIBLIA_RECONSTRUCAO_COMPLETA.md`; arquitetura e README revisados.
- Adicionados testes para bloqueio de mensagem mista (produto + URL não autorizada), allowlist, pacing, modal/credenciais e limites Telegram.

**Validação local:** 114 testes automatizados aprovados após execução completa da suíte. A homologação de Telegram/API reais depende das credenciais e das permissões da conta do operador.

## 0.4.0 — Autenticação Telegram corrigida e conversão por marketplace

- Substituído o fluxo oculto `client.start(phone=...)` por autenticação explícita `connect` -> `send_code_request` -> `sign_in`, eliminando a dependência de `input()` no runtime em thread da interface.
- Adicionado diálogo Tkinter para código de login, solicitação de novo código e senha 2FA; mensagens de código inválido/expirado e limites FloodWait são comunicadas ao operador.
- A interface agora mostra o tipo de entrega informado pelo Telegram (aplicativo, SMS, ligação ou e-mail quando oferecido), em vez de presumir que o código chegará por SMS.
- Mantido o modo de terminal `python -m app run`, que solicita código/senha no console.
- Adicionada a aba administrativa `Marketplaces e afiliados`, com subaba independente para cada marketplace reconhecido.
- Adicionadas configuração de API Shopee (App ID, Secret, até cinco Sub IDs), regra de fallback manual e persistência em `data/marketplaces.json`.
- Adicionado adaptador de tag Amazon para URLs diretas de produto com ASIN, com substituição segura do parâmetro `tag`; links curtos e páginas não-produto usam referência manual.
- Adicionado cadastro/listagem de referências afiliadas diretamente na aba de cada marketplace, com validação de domínio e chave automática por produto/URL.
- A configuração de afiliados é recarregada antes de cada conversão, permitindo ajustes sem reiniciar a sessão Telegram.
- Atualizados README, arquitetura, `.env.example` e instruções de autenticação/configuração.
- Adicionados testes de login por código, reenvio, código inválido, 2FA, estratégias por marketplace, construção de tag Amazon e respostas/rejeições/timeouts simulados da API Shopee.
- Corrigida a recuperação da interface quando `marketplaces.json` está inválido: o arquivo original é preservado com sufixo de backup antes de carregar as regras padrão.
- Suíte final: 67 testes automatizados aprovados.

**Homologação externa pendente:** o fluxo foi testado com clientes e respostas simuladas. A entrega do código e o acesso efetivo às APIs de afiliados dependem da conta Telegram, do ambiente e das credenciais do operador.

## 0.3.0 — Publicador Bot API e roteamento muitos-para-muitos

- Adicionado modo de publicação via Telegram Bot API, autenticado pelo token completo do BotFather.
- Mantida a sessão Telethon como leitora de origens; no modo bot, o bot publica por `copyMessages` quando tem acesso à origem e pode fazer fallback de texto/mídia usando a sessão leitora quando não tem.
- O modo bot respeita conteúdo protegido e não tenta contornar bloqueios do Telegram.
- Adicionada configuração administrativa de múltiplas origens, múltiplos destinos e relações origem -> um ou vários destinos.
- O pipeline faz fan-out para todos os destinos associados e envia relatórios de conversão apenas aos destinos que receberam o post original.
- Adicionados recibos de entrega por destino no SQLite; a repescagem pode retentar destinos que falharam sem duplicar destinos que já receberam a mensagem.
- Atualizados `.env.example`, README e documentação de arquitetura.
- Adicionados testes para rotas muitos-para-muitos, validação do token, Bot API simulada, fallback de texto/mídia, conteúdo protegido e retomada de entregas parciais.

## 0.2.0 — Painel administrativo e repescagem histórica

- Adicionado painel desktop local Tkinter com autenticação administrativa por senha PBKDF2-SHA256.
- O modo do painel inicia o monitoramento de novas mensagens automaticamente em thread/loop dedicado.
- Adicionado botão administrativo “Repescar últimos 100 links”, com seleção global entre todas as origens configuradas.
- A consulta histórica examina até 10.000 mensagens por origem e agrupa álbuns antes de selecionar candidatos.
- A seleção respeita a idempotência do SQLite; eventos com falha explícita de encaminhamento podem ser tentados novamente.
- Repescagem e mensagens ao vivo compartilham a mesma fila lógica serializada de processamento.

## 0.1.0 — Primeira base independente

- Bot Telegram modular com Telethon, SQLite e adaptadores de afiliados.
- Republicação original antes de qualquer tentativa de conversão.
- Detecção de marketplaces, links ocultos e botões URL.
- Conversão opcional por API Shopee e referências manuais para outros marketplaces.
- Testes automatizados iniciais e documentação de arquitetura.
