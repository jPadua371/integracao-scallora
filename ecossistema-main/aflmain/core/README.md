# Core — catálogo e recomendações de produtos (Issue 11)

## Responsabilidades

- `models.Produto`: registro canônico de produto por proprietário, marketplace, categoria, nome, descrição, URL, preço, imagem, comissão e contador agregado de vendas quando a origem o informa.
- `models.Afiliado`: link afiliado e seu estado de validação. O produto pode permanecer no catálogo mesmo sem link ou com link em revisão.
- `models.ProdutoQuente`: resultado versionado do motor de recomendação, com score, justificativa, assinatura do contexto e data de cálculo.
- `recommendations.py`: normalização de texto/plataforma, comissão potencial por venda, score 0–100 e invalidação de cache.
- `views.produtos_quentes_view`: catálogo do usuário, recomendações e filtros. A URL `/produtos-quentes/` foi mantida para compatibilidade.
- `desktop_api.py`: ingestão opcional de `descricao`/`vendas_count` pela API Desktop; ausência não sobrescreve nem inventa zero.

## Regras de verdade dos dados

`vendas_count=None` significa não informado; `0` é contagem zero explicitamente recebida. A migration `0014_issue11_product_catalog_personalization` converte zeros legados provenientes apenas do default antigo para `NULL`. Esse campo continua sendo agregado, não um evento individual de venda.

A UI pode calcular comissão potencial usando `comissao_valor` informado ou `preco_atual × comissao_porcentagem / 100`, se houver base. O rótulo é **comissão potencial por venda**; não equivale a lucro, comissão paga ou retorno esperado. `lucro_estimado` legado não passa a ser fonte de recomendação.

## Motor `issue11-v4`

O score é uma ordenação heurística sobre os produtos cadastrados pelo usuário. Considera nicho/categoria, plataformas preferidas, metas de investimento e retorno, categoria e marketplace dos produtos afiliados ativos, comissão potencial, desconto observado, histórico de preços e atualização recente. Cada item armazena explicação textual. O cache é invalidado por mudanças do perfil, catálogo, histórico de preços, links e status de afiliação. O cálculo usa subqueries para buscar os dois preços históricos mais recentes sem consulta por produto.

Produtos com link de afiliado continuam elegíveis; o link é exibido para compartilhamento (inclusive na tela Em Alta do frontend React). Produtos de outros usuários nunca participam do cálculo. O portfólio usado como contexto contém apenas afiliados `OK` com URL preenchida.

O algoritmo não consulta popularidade externa, tendências dos marketplaces, vendas dos concorrentes ou conversão por visitante. Os pesos são heurísticos e precisam validação de produto (`DEC-06`). Ver `docs/PRODUTOS_RF017_RF019.md`.

## Afiliação por plataforma

Somente a rota oficial Amazon Creators API já existente gera link automaticamente. O botão só é exibido para URL HTTP(S) da loja brasileira `amazon.com.br` (ou subdomínio) com ASIN identificável em `/dp/` ou `/gp/product/`; ainda exige conexão e retorno oficial com domínio/Partner Tag válidos. URLs de busca, encurtadores e outros domínios exigem ação manual. Para as demais plataformas a tela instrui o usuário a usar o portal oficial. Nenhum link é fabricado. A chamada real Amazon está **NÃO TESTADA, EXIGE API/credenciais**.

## Migration e testes

`migrations/0014_issue11_product_catalog_personalization.py` é aditiva e depende de `0013_data_provenance_and_relationships`. Faça backup; execute `python manage.py makemigrations --check --dry-run`, `python manage.py migrate --plan` e `python manage.py migrate`. Suíte específica: `run_tests.cmd produtos`. Nesta preparação, Django não estava instalado e testes/migration reais estão **NÃO EXECUTADOS**.


## Issue 12 — requisitos transversais de produção

- `core.credential_crypto` cifra payloads como Fernet com chave derivada por HMAC de `CREDENTIAL_ENCRYPTION_KEY`, `user_id` e namespace do registro. A chave mestra fica somente no ambiente do servidor.
- `PerfilUsuario.theme_preference` persiste tema claro/escuro; `POST /perfil/tema/` exige login e CSRF.
- `core.consumers.MetricsConsumer` autoriza somente usuários autenticados e associa cada socket a `scallora_metrics_user_<id>`. Os eventos são invalidações após gravação no banco, não leitura em tempo real da API externa.
- `core.middleware.RequestIdMiddleware` adiciona `X-Request-ID`; `SecretScrubbingJsonFormatter` redige segredos conhecidos. `GET /healthz/` verifica conexão básica com o banco e não deve substituir monitoramento completo.
- Migrations adicionais Issue 12: `0015_issue12_theme_preference`; ver também `integrations.0003`, `integrations.0004` e `ads_manager.0003`.
- Bootstrap local único: executar `INICIAR_SCALLORA.bat` na raiz do ZIP. O script cria `.venv`, instala `requirements.txt`, gera chaves locais ausentes sem sobrescrever segredos já existentes, força SQLite local isolado, executa `check`, `makemigrations --check`, `migrate --plan`, `migrate`, cria superuser interativamente se não existir e inicia `runserver`.

Não homologado nesta preparação: teste Django/migrations reais, navegação nos cinco browsers, carga 1.000 usuários, disponibilidade mensal, TLS/proxy em host real, backup/restore, Redis distribuído e APIs externas. Consulte `docs/PRODUCAO_CREDENCIAIS_MULTI_CONTA_ISSUE12.md`.
