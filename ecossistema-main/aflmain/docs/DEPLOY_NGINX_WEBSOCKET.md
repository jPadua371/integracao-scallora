# Nginx + ASGI + WebSocket — exemplo de implantação

Este arquivo é um exemplo para ser adaptado; não foi aplicado ou testado em um servidor real. Troque o domínio, certificados, caminhos, upstream e política de firewall. TLS mínimo 1.3 é aplicado no terminador Nginx, não no Django.

## Subir ASGI

No ambiente de produção, rode Daphne como serviço supervisionado (systemd/Windows service equivalente) e não use `runserver`:

```bash
cd aflmain
daphne -b 127.0.0.1 -p 8001 aflmain.asgi:application
```

Configure `DEBUG=False`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS=https://scallora.example.com`, `SECURE_SSL_REDIRECT=True`, `SECURE_HSTS_SECONDS=31536000`, `CHANNEL_REDIS_URL=redis://127.0.0.1:6379/0` e chaves mestras em secret manager. Redis deve ser protegido e não exposto à internet.

## Configuração Nginx de referência

O arquivo `deploy/nginx/scallora.conf` apresenta proxy HTTP e WebSocket para ASGI, headers de forwarded scheme/host, política TLS 1.3 e limite básico de corpo. Ajuste timeout e limites de acordo com tamanho dos relatórios e volume real. Faça teste de configuração (`nginx -t`) e TLS antes de publicar.

## Isolamento do WebSocket

O consumidor exige usuário autenticado e usa grupo `scallora_metrics_user_<id>`. Nginx apenas encaminha o socket; não insira ID de usuário confiado pelo cliente no nome do grupo. A aplicação resolve o grupo a partir da sessão Django. A camada Redis distribui eventos entre processos; InMemory é somente modo local de processo único.

## Antes de produção

- Ative HTTPS/TLS 1.3 e verifique o certificado/cadeia/renovação.
- Defina `CSRF_TRUSTED_ORIGINS`, `ALLOWED_HOSTS` e `SECURE_PROXY_SSL_HEADER` somente para proxy confiável.
- Use Redis privado e configure autenticação/TLS se atravessar hosts.
- Configure backups do banco e do `REPORTS_PRIVATE_ROOT`; execute e registre um restore de teste.
- Execute teste de carga e matriz de navegadores antes de declarar RNF homologado.
