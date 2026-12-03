# Testes — Captação de Afiliados no Scallora

## Ambiente reproduzível

Crie um ambiente virtual dentro de `aflmain`:

```bat
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Configure `.env` a partir de `.env.example`, incluindo `SECRET_KEY`, `CREDENTIAL_ENCRYPTION_KEY`, `DEBUG`, `ALLOWED_HOSTS` e as variáveis de banco. Não use credenciais reais nos testes.

## Comandos obrigatórios

```bat
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate --noinput
python manage.py test affiliate_capture --verbosity 2
python -m compileall affiliate_capture core/publicacao.py aflmain
```

## Cobertura automatizada deste módulo

- Allowlist: URLs diretas e paths de produto de marketplace.
- Amazon `link.amazon`, `amzn.to` e `a.co` aceitos sem expansão.
- Rejeição de encurtador arbitrário, HTTP, busca/categoria e redirecionamento externo.
- Salvamento de links válidos mesmo quando a mesma mensagem também possui URL secundária inválida.
- Deduplicação de links em texto e entidades.
- Parse de origem por ID e link Telegram público.
- Seleção global dos links recentes na repescagem.
- Estados terminais e recuperação de `PARTIAL_DESTINATION_FAILURE`.
- Acesso anônimo redirecionado, usuário staff sem superuser recebe 403, superuser acessa.
- API de status e ação de iniciar negadas para usuário não-superuser.
- Oito categorias e 40 templates nativos.
- Fallback de produto/preço/link quando menos de dois templates estão ativos.
- Formatação de variáveis de template.

## Homologação manual em Telegram de teste

1. Criar canal de origem privado/de teste e adicionar a conta leitora.
2. Criar canal destino e adicionar o bot Telegram do Scallora como administrador com permissão de publicar.
3. Cadastrar origem na categoria desejada e associar o destino à mesma categoria.
4. Cadastrar API ID/Hash e telefone da conta leitora no painel.
5. Iniciar captura e concluir autenticação pelo código/2FA.
6. Publicar um link direto de produto, um `link.amazon`, um link genérico de grupo e uma mensagem com um link válido + um link inválido.
7. Conferir: válidos são publicados, encurtador arbitrário é omitido, URL secundária inválida não bloqueia o produto válido.
8. Solicitar repescagem e conferir recibos por destino.
9. Publicar uma oferta nova depois da repescagem; confirmar que o handler `NewMessage` segue ativo e que o novo post aparece no destino.
10. Testar dois destinos, simular falha em um deles e executar repescagem novamente: destino já confirmado não deve receber duplicata e destino falho deve ser tentado novamente.
11. Confirmar no log de conversão que falhas mantêm link original e não impedem a publicação.

## Limitações dos testes

Testes unitários/Django não substituem a homologação real de Telegram ou Shopee. Não simular sucesso de credenciais, autenticação, permissões, `FloodWait` real ou acesso à API externa como se fossem testes reais. Registre os resultados da homologação no issue/PR de implantação.
