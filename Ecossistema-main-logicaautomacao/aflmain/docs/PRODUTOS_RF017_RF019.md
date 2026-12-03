# Produtos, afiliação e recomendações — Issue 11

**Commit previsto:** `feat(products): completar catálogo e recomendações personalizadas`  
**Data:** 29/11/2026  
**Fonte:** Issue 11 do roadmap e planilha original preservada em `docs/fontes/Analise_de_Requisitos_AffiliMetrics_original.xlsx`.

## 1. Tela e rotas

A view `core.views.produtos_quentes_view` mantém a rota reversa `produtos_quentes` e a URL `/produtos-quentes/` para compatibilidade. O menu chama a área de **Produtos**. A página separa recomendações e catálogo; filtros de categoria e marketplace são sempre escopados ao usuário autenticado. O catálogo pagina 24 registros por página. O ranking apresenta os primeiros 50 resultados persistidos de até 100 recomendações por usuário.

## 2. Campos e semântica exibida

| Informação | Origem | Apresentação |
|---|---|---|
| Nome, imagem, categoria, marketplace e URL | `core.Produto` | Valor coletado; texto de fallback quando ausente |
| Descrição | `core.Produto.descricao` | Opcional; não é sintetizada pelo sistema |
| Preço atual/anterior | `core.Produto` | Valor informado pela coleta |
| Comissão por venda | `comissao_valor` ou preço atual × `comissao_porcentagem` | **Comissão potencial por venda**, informada ou estimada; nunca rótulo de lucro |
| Vendas | `vendas_count` | `NULL` = Sem dado; `0` = zero explicitamente informado; inteiro positivo = contagem agregada informada |
| Link de afiliado | `core.Afiliado` | Ativo somente com status `OK` e URL; URL em outro estado aparece como revisão |

O requisito RFXXX diz “lucro com venda”, mas a fonte atual só possui campos de comissão potencial e `lucro_estimado` sem pipeline de escrita confiável. A tela não assume que esses campos sejam lucro observado. RFXXX continua pendente de identificação oficial (`DEC-01`).

## 3. Algoritmo `issue11-v1`

O score é determinístico, explicável, limitado a 100 e calculado sobre produtos já registrados pelo próprio usuário. Pesos atuais (proposta técnica, não valores aprovados pela planilha):

| Sinal | Pontuação | Como é avaliado |
|---|---:|---|
| Base | 5 | Valor mínimo apenas para ordenar itens |
| Nicho/categoria | 0–30 | 30 para correspondência normalizada exata; até 18 para interseção de termos |
| Plataforma preferida | 0 ou 20 | Marketplace do produto consta na preferência do perfil |
| Portfólio afiliado ativo | 0–12 | +8 se a categoria aparece em produto com link `OK`; +4 se o marketplace aparece |
| Comissão potencial vs meta de retorno | 0–20 | Proporção da comissão por venda sobre `meta_retorno_mensal`, limitada à meta |
| Comissão potencial vs meta de investimento | 0–10 | Proporção da comissão por venda sobre `meta_investimento_mensal`, limitada à meta |
| Taxa de comissão sem preço | 0–10 | Só se não houver base para estimar valor por venda |
| Desconto | 0–15 | Metade do desconto percentual, limitado a 15 pontos |
| Histórico de preço | +10 | Último preço histórico inferior ao anterior |
| Atualização recente | 0–10 | Decresce cerca de 1/3 ponto por dia desde atualização |

Pontos são somados e o resultado é limitado a 100. A meta mensal é apenas escala para comparar comissão potencial por uma unidade; o cálculo não prevê quantidade de vendas nem afirma que o usuário investirá aquele valor nesse produto. Desconto e histórico apenas descrevem preço observado. A justificativa de cada recomendação é persistida em `ProdutoQuente.motivo`.

### 3.1 Contexto do portfólio afiliado

Produtos do próprio usuário com `Afiliado.status=OK` e link não vazio contribuem com categorias/marketplaces ao contexto. Isso aproxima recomendações da composição do portfólio, mas não considera lucro histórico, conversão ou qualidade porque tais indicadores não têm vínculo confiável ao produto.

### 3.2 Exclusão

Qualquer produto com URL em `Afiliado.link_afiliado` não vazia é excluído das recomendações mesmo que o estado esteja `REVISAR`; o link e o produto continuam visíveis no catálogo. Produtos sem owner ou de outro usuário nunca participam do cálculo daquele perfil.

### 3.3 Cache

A assinatura SHA-256 considera versão do algoritmo, nicho, plataformas, metas, catálogo (quantidade, maior PK e atualização mais recente), histórico de preços (quantidade, maior PK e última data) e lista de links/status de afiliação. TTL: seis horas. Alterações observáveis nesses componentes invalidam o cache. O refresh é serializado por proprietário com `select_for_update` para evitar duas reconstruções concorrentes das linhas OneToOne. As duas últimas observações de preço são carregadas por subqueries correlacionadas, evitando consulta ORM por item no loop de score.

## 4. Afiliação

O botão Amazon só é exibido quando o marketplace está marcado como Amazon e a URL HTTP(S) usa `amazon.com.br` (ou subdomínio) com ASIN nos caminhos `/dp/` ou `/gp/product/`; URLs de busca, encurtadores e domínios diferentes não habilitam a ação. O POST com CSRF chama `integrations:generate_amazon_link`; o fluxo valida usuário proprietário, ASIN, conexão, retorno de `detailPageURL`, domínio/HTTPS e Partner Tag exato antes de salvar o link e sua proveniência. A Creators API real está **NÃO TESTADA, EXIGE API/credenciais e ASIN elegível**.

Mercado Livre, Magalu e Shopee não recebem integração de geração automática nesta Issue. A existência de OAuth seller, pedidos ou scraping de produto não prova endpoint de afiliado. A tela orienta a usar os portais oficiais manualmente; não gera URL por concatenação. DEC-04 continua pendente para revisar capacidades, escopos, elegibilidade e contratos por provedor.

## 5. Ingestão de metadados

A API Desktop `POST /api/desktop/products/ingest/` aceita opcionalmente `descricao`/`description` (até 5.000 caracteres) e `vendas_count` (inteiro não negativo). Se `vendas_count` estiver ausente, não sobrescreve o valor existente. Se o valor for explicitamente `0`, persiste zero. O coletor Magalu escreve descrição/contagem somente se o payload contiver os dados.

Antes desta issue, `vendas_count` era default zero, mas o caminho de produção não o preenchia. Por isso a migration converte o zero legado para NULL. O reverso da migration restaura zero porque o schema antigo não aceitava NULL. Registros com valor positivo são preservados.

## 6. Migration

`core/migrations/0014_issue11_product_catalog_personalization.py` depende de `core.0013_data_provenance_and_relationships` e: adiciona descrição; altera `vendas_count` para `PositiveIntegerField(null=True, blank=True, default=None)`; adiciona `assinatura_contexto` e `versao_algoritmo` em `ProdutoQuente`; executa `RunPython` reversível para normalizar zeros legados. Nenhuma migration anterior foi alterada.

## 7. Requisitos que permanecem abertos

- **RF006:** produto mais rentável pelo lucro líquido total no período e conversão `conversões ÷ visitantes × 100` não são fornecidos por este motor. Requer lucro líquido por produto e visitantes/conversões individuais; `DEC-02` permanece aberta.
- **RF017:** geração automática só existe para Amazon via fluxo oficial existente; outros provedores dependem de `DEC-04`. A planilha registra literalmente `RF03, RF08` como dependência, ainda pendente em `DEC-01`.
- **RFXXX:** ID provisório; lucro por venda e fonte de vendas ainda não comprovados.
- **RF019:** o algoritmo usa o catálogo próprio, não lista produtos públicos “em alta”; pesos e fonte de popularidade carecem de aprovação (`DEC-06`).

## 8. Testes e estado

Há 15 métodos de teste em `core/test_issue11_products.py`; a suíte `run_tests.cmd produtos` inclui esses testes, integrações mockadas e API Desktop. Foram incluídos casos para cache do perfil/link/histórico, isolamento de owner, ausência versus zero, portfólio afiliado e paginação.

Nesta preparação Django não estava instalado: suíte Django, `manage.py check`, `makemigrations --check --dry-run`, `migrate --plan`, `migrate` e renderização ORM/templates **NÃO EXECUTADOS**. A revisão de sintaxe e migration é estática e não substitui homologação. A Amazon Creators API real **NÃO TESTADA, EXIGE API**.
