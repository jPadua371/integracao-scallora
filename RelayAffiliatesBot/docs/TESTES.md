# Testes e Homologação — RelayAffiliatesBot 0.6.0

## Objetivo

Documentar os testes automatizados que verificam os contratos internos e separar claramente testes simulados de homologação externa. Os testes unitários não conectam a uma conta Telegram real, não enviam mensagens para chats reais e não validam acesso efetivo a programas de afiliados.

## Preparação

Windows CMD:

```bat
py -3.12 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
```

Linux/macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
```

## Comandos de teste

Rodar a suíte:

```bash
python -m pytest -q
```

Rodar por área:

```bash
python -m pytest tests/test_direct_product_filter.py tests/test_extractor.py -q
python -m pytest tests/test_pipeline.py tests/test_conversion_log.py -q
python -m pytest tests/test_pacing.py tests/test_telegram_rate_limits.py -q
python -m pytest tests/test_telegram_credentials.py tests/test_telegram_auth.py -q
python -m pytest tests/test_routing_config.py tests/test_category_routing.py tests/test_telegram_history_replay.py -q
python -m pytest tests/test_templates.py tests/test_conversion_log.py -q
python -m pytest tests/test_shopee_adapter.py tests/test_amazon_adapter.py tests/test_manual_adapter.py -q
```

Verificação de sintaxe:

```bash
python -m compileall -q app tests
```

Verificação de configuração local (exige `.env` e dados válidos):

```bash
python -m app check-config
```

## Matriz de cobertura

| Área | Casos que devem permanecer cobertos |
|---|---|
| Filtro de links | Hosts diretos aceitos; caminhos de produto aceitos; homepage/search/category rejeitados; host lookalike rejeitado; shorteners de marketplace rejeitados; shortener privado rejeitado; HTTP, userinfo e porta customizada e query de redirecionamento externo rejeitados |
| Extração | URL em texto/caption; entidade de URL oculta; botão de URL; deduplicação de URL; mensagem com candidato válido e URL rejeitada sinaliza bloqueio integral |
| Pipeline | Sem URL de produto não encaminha; URL rejeitada bloqueia integralmente; encaminha antes de converter; falha de conversão não desfaz publicação; log local; sem aviso separado no destino; template aplicado ao post encaminhado; fallback para link original; deduplicação e override de repescagem limitado ao link detectado |
| Pacing | Modo random chama uniform dentro de 5–17 s; modo none não chama sleep artificial; atualização persiste e muda o comportamento |
| Limites Telegram | Telethon FloodWait aguarda o número exato de segundos; Bot API 429 respeita `parameters.retry_after`; tentativas limitadas não ignoram espera |
| Modal/configuração | API ID inválido, API Hash inválido e telefone inválido rejeitados; persistência dos valores; modos de roteamento validados |
| Histórico | Seleção global dos 100 links mais recentes; ordem cronológica; álbuns como unidade; filtro igual ao fluxo ao vivo; deduplicação/retomada por destino |
| Afiliados | Shopee com credencial ausente, erro/timeout/resposta válida simulados; Amazon aplica tag a ASIN compatível; referência manual por URL/ID |
| Telegram relay | envio pessoal e Bot API simulados; edição de texto/legenda do post publicado; botões inline com link; fallback; álbum; falha parcial; conteúdo protegido não contornado |
| Templates | 5 modelos para cada uma das 8 categorias nativas; categoria customizada sem template usa produto/preço; rotação evita o último modelo; mínimo de 2 modelos para habilitar; variáveis obrigatórias e campos opcionais |
| Log de conversão | CONVERTED e REFERENCE_MATCH como convertidos; TAG_APPLIED como tag pendente de validação; API_ERROR como não convertido; CONVERSION_DISABLED/NOT_CONFIGURED como não tentados |

A suíte v0.6.0 contém 134 testes aprovados nesta execução. Entre as regressões incluídas estão: `TELEGRAM_API_ID` inválido no `.env` não impede abrir o painel; parâmetros de query potencialmente usados para redirecionamento externo são rejeitados; parâmetros normais de rastreamento continuam aceitos.

## Critério de sucesso da suíte

A suíte deve terminar com código 0 e mostrar todos os testes aprovados. O número de testes pode mudar ao incluir novas regressões; o resultado exato da execução deve ser registrado no changelog e na entrega da versão. Não atualizar o número manualmente sem executar `pytest`.

## Homologação externa — antes de produção

### A. Conta leitora Telegram

1. Criar API ID/API Hash em `https://my.telegram.org`.
2. No painel, cadastrar API ID, API Hash e telefone internacional.
3. Confirmar código no canal que o Telegram indicar e concluir 2FA, se aplicável.
4. Confirmar que a conta leitora é membro de cada origem e tem acesso ao histórico.
5. Mandar uma mensagem de teste em uma origem com URL direta de produto aceita e conferir a captura ao vivo.

### B. Filtro

Testar pelo menos uma URL por marketplace permitido e as respectivas categorias/encurtadores. Confirmar que:

- link direto de produto válido é aceito;
- homepage, busca, categoria e loja são recusadas;
- shortener oficial e shortener do grupo são recusados como entrada;
- uma mensagem com URL válida e URL recusada não é publicada;
- não há requisição de rede para expandir shorteners.

Se um formato legítimo for rejeitado, documentar URL pública de produto sem dados de conta, confirmar host/caminho, incluir teste e só então alterar a allowlist.

### C. Publicador

Modo pessoal:

1. Configure `Minha conta pessoal`.
2. Confirme a conta tem permissão para publicar no destino.
3. Teste mensagem de texto, link e mídia.

Modo bot:

1. Crie o bot no `@BotFather` e guarde o token em segredo.
2. Selecione `Meu bot (Telegram Bot API)` e informe o token completo.
3. Adicione o bot aos destinos com permissão de publicar.
4. Confirme `getMe` e envie uma mensagem teste.
5. Teste `copyMessages` (se o bot tem acesso à origem) e fallback via conta leitora.

### D. Intervalo

1. Com `random`, verifique nos logs que o delay observado está no intervalo 5–17 segundos por publicação/destino.
2. Com `none`, verifique que não há pausa artificial, mas envio continua sequencial.
3. Se ocorrer FloodWait ou HTTP 429, confirme que o cliente aguarda o tempo indicado pelo Telegram antes de repetir.

### E. Conversão de afiliados

1. Ative somente um marketplace por vez.
2. Teste produto com referência/API habilitada.
3. Confirme que o link resultante abre a página pretendida.
4. Use o verificador oficial ou o painel do programa para confirmar tracking/Store ID, se disponível.
5. Não marque o teste como “comissão validada” apenas porque o link foi gerado. Comissão depende de clique, atribuição, pedido elegível e validação do marketplace.

### F. Repescagem

1. Com pelo menos alguns links antigos elegíveis, clique em **Repescar últimos 100 links**.
2. Verifique que não duplica eventos já processados.
3. Verifique que o total considera todas as origens em conjunto.
4. Teste as duas políticas de intervalo.
5. Confirme que captura ao vivo continua enquanto a repescagem executa.

## Relato de falha

Ao registrar um bug, forneça: versão, versão Python, comando de inicialização, texto do erro, status da interface, arquivo de log saneado e passos para reproduzir. Nunca envie token Bot API, API Hash, senha 2FA, arquivo `.session`, `.env` ou `data/` integral.


## Diagnóstico de instalação Windows

Se `install.bat` parecer fechar rapidamente, execute-o a partir de um CMD aberto na pasta do projeto. A versão 0.5.1 introduziu e a versão 0.6.0 preserva `pause` nos caminhos de sucesso e falha, grava o processo em `install.log` e verifica Python 3.10+, Tkinter e importação das dependências instaladas.

Para coletar diagnóstico local, execute `diagnostico.bat`. O relatório `data/diagnostico.txt` registra versões, importações, compilação e validação básica de configuração; revise-o antes de compartilhar e nunca envie `.env`, sessão, token, API Hash ou a pasta `data/` completa.

## Homologação de templates e categorização v0.6.0

1. Em **Origens e destinos**, habilite uma categoria (por exemplo Cozinha) e cadastre uma origem. Desative outra categoria e confira que suas origens ficam salvas, mas pausadas.
2. Cadastre dois destinos com nomes e IDs diferentes. Marque Cozinha em apenas um deles e outra categoria no segundo; salve, reinicie e confira que cada origem só chega aos destinos associados à sua categoria.
3. Em **Templates**, confirme cinco modelos nativos em cada categoria. Publique ao menos três produtos na mesma categoria e confira que o modelo não se repete consecutivamente.
4. Desative templates numa categoria nativa e confirme que a publicação fica com nome do produto e preço, quando detectado, e botão de link.
5. Crie categoria personalizada. Sem templates, confirme fallback simples. Adicione dois templates e habilite rotação; confira que o último não é repetido consecutivamente.
6. Publique um produto com conversão API e outro sem conversão. Confirme que o post no destino não recebe mensagem extra de aviso; o resultado aparece na aba **Avisos de conversão**.
7. Confirme `TAG_APPLIED` como “TAG APLICADA — VALIDAR”, `REFERENCE_MATCH` como convertido por referência e `API_ERROR` como não convertido.
8. Teste mensagem de texto, foto com legenda, vídeo e álbum, em modo conta pessoal e Bot API, verificando o limite de legenda. Em falha de edição, a mensagem original deve continuar publicada.

Os testes desta seção devem ser executados em canais de teste antes da operação real. A suíte automatizada usa mocks e não substitui essa homologação.
