# Módulo de Captação de Afiliados — Scallora Django

## Objetivo

O `affiliate_capture` incorpora ao Scallora a captura de links de produtos em canais/grupos Telegram, a repescagem histórica, conversão opcional por marketplace, templates por categoria e publicação em destinos. Não é um serviço independente: usa o banco, autenticação, configuração de bot e publicador Telegram do próprio Scallora.

## Segurança e acesso

- URL: `/captura-afiliados/`.
- Namespace: `affiliate_capture`.
- Todas as views HTML, JSON e POST passam por `superuser_required` (`login_required` + `is_superuser` + conta ativa).
- A entrada do worker também exige que o ID de usuário seja de um superuser ativo.
- O item no menu lateral só aparece para `user.is_superuser`.
- A conta Telethon é a leitora das origens; a publicação usa o token Bot API ativo já configurado em `core.ConfiguracaoCanal` pelo `core.publicacao`.
- `telegram_api_hash`, Shopee Secret e entradas de autenticação usam `EncryptedTextField`; é obrigatório manter `CREDENTIAL_ENCRYPTION_KEY` configurada no ambiente Scallora.
- A sessão Telethon fica no diretório privado `AFFILIATE_CAPTURE_SESSION_DIR`, fora de `MEDIA_ROOT` e `STATIC_ROOT`.

## Fluxo operacional

1. Administrador preenche API ID, API Hash, telefone e parâmetros de execução.
2. Administrador associa fontes a categorias e destinos a uma ou mais categorias.
3. Inicia o worker pelo painel; o processo é executado como `manage.py run_affiliate_capture --owner-id <id>`.
4. O worker valida a conta superuser, a configuração de captação, pelo menos uma origem/destino roteável e o bot Telegram do Scallora.
5. O Telethon autentica a conta leitora (código e, quando necessário, senha 2FA submetidos pela tela).
6. Os handlers `events.Album` e `events.NewMessage` são registrados antes da repescagem inicial.
7. A repescagem consulta mensagens com URL usando `InputMessagesFilterUrl` no servidor Telegram e só faz fallback numa janela limitada para mensagens cujo único link esteja em botão.
8. Após a repescagem, `run_until_disconnected()` mantém a captura em tempo real ativa.
9. O pipeline filtra URLs, publica cada oferta original válida em todos os destinos associados, tenta conversão opcional e edita o post já publicado para aplicar template/link afiliado.

## Regra de repescagem / economia de leitura

- O worker não percorre cegamente todo o histórico.
- Utiliza o filtro de URLs do Telegram com teto dinâmico por origem: `min(750, max(100, limite_de_links * 5))` mensagens que já correspondem ao filtro URL do servidor.
- A busca é encerrada quando alcança a meta de links candidatos daquela origem, respeitando o limite global na seleção posterior.
- A verificação adicional de botões percorre no máximo 120 mensagens recentes e só ocorre quando a consulta principal ainda não encontrou a meta.
- As mensagens/álbuns coletados de todas as origens são ordenados e a seleção dos links mais recentes é global.
- Mensagens repetidas são controladas por `AffiliateProcessedMessage` e por recibos individuais de cada destino.

## Filtro de links

O filtro fica em `affiliate_capture/services/link_filter.py`.

Critérios de aceite:
- HTTPS obrigatório; host normalizado em IDNA e sem credenciais/porta fora de 443.
- Domínio precisa estar na allowlist de marketplace.
- Caminho precisa corresponder a um padrão de produto conhecido, ou ser um encurtador de domínio pertencente ao próprio marketplace com token curto simples.
- Parâmetros de redirecionamento externo explícitos (`url`, `redirect`, `target`, `destination`, `goto`, `to` etc.) são rejeitados.
- Encurtadores próprios de grupos/terceiros não são abertos nem seguidos.
- `link.amazon`, `amzn.to` e `a.co` são aceitos como encurtadores da Amazon; não são expandidos. Links `link.amazon` que não exponham ASIN dependem de referência manual para conversão, mas podem ser publicados como origem legítima.
- URLs válidas e inválidas na mesma mensagem são tratadas individualmente: as válidas são publicadas; as inválidas são removidas do texto reconstruído e registradas no log. Uma URL secundária inválida não bloqueia um produto elegível.
- Se nenhuma URL de produto válida for encontrada, a mensagem não é republicada.

O filtro é deliberadamente conservador, mas não deve ser ampliado com domínios de redirecionamento genéricos. Para suportar outro padrão, incluir domínio e regra de produto em testes primeiro.

## Conversão opcional

- Conversão nunca é pré-condição para publicar.
- Shopee: adaptador GraphQL assinado, habilitado somente com App ID/Secret liberados pela Shopee; referência manual exata é fallback.
- Amazon: aplicação de Tracking ID apenas em URL direta com ASIN reconhecido e domínio regional suportado; links curtos são publicados, mas exigem referência manual pronta para conversão quando não expõem ASIN.
- Outros marketplaces: referência manual exata por `product_key`.
- Uma URL afiliada cadastrada deve permanecer no mesmo marketplace da origem.
- Toda tentativa grava `AffiliateConversionLog`; se não houver conversão, template utiliza o link original.

## Publicação

- O módulo não cria token Telegram próprio: chama `core.publicacao.enviar_telegram_para_destino` e `core.publicacao.editar_telegram_publicado`.
- Publica texto, mídia/álbum (quando dentro dos limites configurados) e registra `message_id` por destino.
- Aplicação de template ocorre por edição da mensagem publicada. Se a edição exceder limites da legenda, publica a versão completa como mensagem de texto separada; se a edição falhar, mantém o post original.
- O delay configurado é aplicado entre destinos/publicações pelo worker. Respostas `retry_after`/FloodWait sempre são respeitadas.

## Recuperação e idempotência

- `AffiliateProcessedMessage` controla o evento origem+mensagem/álbum.
- `AffiliateDestinationReceipt` armazena o resultado por destino.
- Destinos com recibo `SENT` não recebem duplicata em uma nova repescagem.
- `PARTIAL_DESTINATION_FAILURE` não é estado terminal; nova repescagem tenta somente destinos com recibo falho.
- Eventos em `PROCESSING` por mais de 15 minutos podem ser reivindicados novamente após queda do processo; eventos recentes em processamento não são duplicados.
- `AffiliateConversionLog` anterior do evento é substituído ao reprocessar, evitando duplicar linhas de auditoria.

## Execução / manutenção

```bat
cd aflmain
py -m pip install -r requirements.txt
py manage.py migrate
py manage.py check
py manage.py run_affiliate_capture --owner-id ID_DO_SUPERUSER
```

A operação normal deve ser iniciada pelo painel, que cria um worker separado para não bloquear o servidor web. Em produção, o worker deve ser executado sob supervisor/process manager (Windows Task Scheduler/NSSM ou systemd) se for necessário recuperar automaticamente após reinício da máquina.

## Limitações explícitas

- Não há como garantir login, permissões de chat, entrega, conversão ou disponibilidade da API sem credenciais e homologação em uma conta real.
- Telethon requer que a conta leitora esteja adicionada às origens e tenha acesso ao histórico.
- Bot do Scallora precisa ter permissão de postagem nos destinos.
- Shopee Open API exige liberação de acesso e credenciais fornecidas à conta.
- Amazon short URLs sem ASIN não são expandidas pelo worker; usar URL direta ou referência afiliada pronta.
- O processamento usa SQLite sem fila externa; para alto volume, recomenda-se PostgreSQL e execução única do worker por superuser.
