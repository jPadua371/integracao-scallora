# Modelo canônico de dados e proveniência — Scallora

**Issue:** 04 — Modelo canônico de dados e rastreabilidade de origem  
**Commit previsto:** `refactor(data): estabelecer modelo canônico e proveniência`  
**Migration adicionada:** `core/migrations/0013_data_provenance_and_relationships.py`  
**Situação desta entrega:** implementação e testes adicionados; validação Django/migration pendente neste ambiente.

## 1. Objetivo e limite do modelo canônico

O modelo canônico desta etapa é uma **camada transversal de identidade, proveniência e vínculos verificáveis**. Ele não substitui os modelos de negócio dos aplicativos `core`, `ads_manager`, `cpa`, `ltv` e `financeiro`, não muda o dono funcional dos registros e não consolida domínios financeiros diferentes em uma tabela genérica.

Cada aplicativo continua responsável por suas entidades e regras. A camada central permite responder, de forma consistente: de qual fonte veio o registro, qual identificador foi recebido, a qual conta pertence, quando foi visto/importado, que evidência sustenta uma relação e qual o estado de qualidade conhecido.

A migration é aditiva. Não cria vendas, visitantes, cliques ou conversões individuais inexistentes, não altera os valores históricos e não faz backfill por semelhança de nome, valor, data ou URL.

## 2. Inventário verificado dos modelos atuais

| Domínio | Modelo existente | O que representa hoje | Limite observado |
|---|---|---|---|
| Catálogo | `core.Produto` | Produto coletado, marketplace, URL, categoria, descrição opcional, preços e campos de comissão | `vendas_count` é agregado (`NULL` sem fonte; 0 observado); não identifica vendas individuais |
| Afiliação | `core.Afiliado` | Link afiliado/status associado ao produto por `OneToOneField` | É o estado atual do link por produto; não é um histórico de cliques |
| Tráfego pago | `ads_manager.ConnectedAccount`, `AdAccount`, `Campaign` | Conexão com provedor, conta de anúncio e campanhas sincronizadas | A integração operacional atual é Meta Ads; as opções de provedor em `choices` não significam conectores ativos |
| CPA | `cpa.Campaign`, `cpa.PerformanceRecord` | Campanha e desempenho por data: gasto, cliques, conversões e impressões opcionais | `PerformanceRecord` é agregado diário, não evento de clique, visitante ou conversão individual |
| LTV | `ltv.Acquisition`, `ltv.Commission` | Aquisições e comissões do domínio LTV; a comissão pode ter FK opcional para aquisição | `Acquisition` não é um visitante anônimo ou evento universal de conversão |
| ROI | `financeiro.Expense`, `financeiro.Commission`, `financeiro.ImportedFile` | Despesas/investimentos, comissões e controle de arquivo importado por SHA-256 | `Commission.sale_value` é um campo da comissão; não é um modelo autônomo de venda |

### 2.1 Entidades que não existem como eventos individuais

Na versão auditada não foram encontrados modelos canônicos próprios para `Click`, `Visitor`, `Conversion` ou `Sale` que representem cada evento individual em todos os módulos. Portanto:

- Cliques e conversões do CPA permanecem contagens agregadas no `PerformanceRecord`, por campanha e data.
- `Produto.vendas_count` permanece contador agregado, sem `sale_id` ou detalhe transacional por venda; após Issue 11, `NULL` significa ausência de fonte e `0` é uma observação explícita.
- `ltv.Acquisition` e `ltv.Commission` são objetos do domínio LTV; não devem ser renomeados para visitante/venda sem evidência semântica.
- `financeiro.Commission.sale_value` não autoriza criar uma venda separada nem somar o valor de venda à comissão.
- A camada `DataRelationship` já reserva tipos para relações futuras (clique, visitante, conversão e venda), mas nenhum evento será criado enquanto a origem não fornecer registros e chaves suficientes.

## 3. Domínios que continuam separados

Existem modelos de comissão em domínios diferentes:

- `financeiro.Commission`: comissão utilizada pelo ROI Manager, com marketplace, pedido/transação, valor e possível `sale_value`.
- `ltv.Commission`: comissão utilizada pelo LTV Manager, com status, origem, valor e FK opcional para `ltv.Acquisition`.

Eles não são a mesma entidade física e não são unidos nesta issue. Da mesma forma, desempenho CPA, vendas/contadores do catálogo, aquisições LTV, comissões ROI e comissões LTV não podem ser somados como eventos independentes sem uma regra de atribuição aprovada.

Uma relação entre domínios só deve ser criada quando houver identificador externo idêntico, tracking code comprovado, chave estrangeira persistida ou atribuição manual documentada com evidência. Nome de campanha, valor, produto textual e proximidade de datas não constituem prova.

## 4. Estrutura transversal adicionada

### 4.1 `core.DataProvenance`

Um registro associa um objeto de negócio a uma fonte específica. Os campos principais são:

| Campo | Finalidade |
|---|---|
| `user` | Dono da proveniência; consultas e unicidade são delimitadas por usuário |
| `source_system` | Código estável do importador/conector (ex.: `meta_ads_api`, `cpa_file_import`) |
| `platform` | Plataforma identificável (ex.: `meta`, `magalu`), quando conhecida |
| `entity_type` | Tipo do objeto recebido na origem |
| `content_type` + `object_id` | Referência genérica ao registro pertencente ao app de negócio |
| `external_id` | ID exato entregue pela fonte, quando houver |
| `deduplication_key` | SHA-256 calculado de componentes estáveis explicitamente fornecidos pelo importador |
| `import_batch_reference` | Identificador do lote/arquivo/sessão, quando conhecido |
| `source_reference` | Referência auditável, por exemplo lote/linha ou URL de origem |
| `payload_sha256` | Hash do conteúdo serializado recebido; não armazena o payload bruto nem é identidade de negócio |
| `quality_status` | `imported`, `confirmed`, `pending`, `invalid` ou `duplicate` |
| `quality_note`, `duplicate_of` | Justificativa e referência ao registro canônico quando marcado como duplicado |
| `first_seen_at`, `last_seen_at` | Primeira e última observação desta identidade |

Restrições únicas são aplicadas por usuário, fonte, plataforma, tipo de entidade e `external_id` não vazio; outra restrição equivalente vale para `deduplication_key` não vazia. Isso permite que o mesmo ID exista em plataformas/fontes diferentes sem colisão global indevida.

**Não há chave inventada quando não existe identidade estável.** Nesses casos o campo fica vazio e a camada não afirma deduplicação. `payload_sha256` serve para integridade/comparação do payload recebido, não para encontrar ou unir registros.

### 4.2 `core.DataRelationship`

Registra um vínculo dirigido entre dois objetos existentes e do mesmo usuário. Os endpoints são referências genéricas (`ContentType` + `object_id`) para que os aplicativos mantenham seus modelos de negócio.

Tipos previstos incluem `product_link`, `product_click`, `click_visitor`, `click_conversion`, `visitor_conversion`, `conversion_sale`, `sale_commission`, `product_sale`, `product_commission`, `acquisition_commission`, `campaign_performance`, `account_campaign`, `campaign_conversion`, `campaign_commission` e `other`.

Cada vínculo exige `relationship_type`, `match_method` e `evidence_reference`. Os métodos permitidos são identificador externo exato, tracking code exato, ID de campanha comprovado, FK interna persistida e atribuição manual documentada. Há restrição contra autorrelacionamento, endpoint inexistente, relação entre contas diferentes e duplicação do mesmo vínculo.

## 5. Serviços compartilhados

O serviço `core/data_provenance.py` disponibiliza:

- `resolve_record_owner_id(record)`: resolve o usuário por campos diretos ou relações internas explícitas já existentes; não procura proprietário por valores de negócio.
- `build_deduplication_key(**identity_parts)`: gera SHA-256 determinístico somente dos identificadores estáveis informados pelo adaptador.
- `payload_sha256(payload)`: calcula hash do payload serializado sem persistir o conteúdo bruto.
- `record_provenance(...)`: cria/atualiza a proveniência de um registro do mesmo usuário; impede que uma identidade previamente atribuída seja movida para outro objeto.
- `find_provenance_target(...)`: localiza um objeto somente por external ID ou chave de deduplicação exata.
- `mark_provenance_duplicate(...)`: marca uma proveniência como duplicada e aponta para o registro canônico da mesma conta.
- `create_data_relationship(...)`: cria relação idempotente e exige evidência; não substitui evidência diferente silenciosamente.
- `provenance_queryset(...)` e `relationship_queryset(...)`: consultas obrigatoriamente escopadas ao usuário.
- `data_quality_summary(user)`: agrega estados e origens apenas da conta solicitante.

Conflitos de identidade levantam `DataIdentityConflict`; tentativas de cruzar usuários levantam `DataOwnershipError`. O adaptador deve tratar esses conflitos como erros de integridade, não contorná-los criando associação alternativa.

## 6. Integrações de proveniência desta entrega

| Fluxo | Fonte gravada | Identidade/critério | Relação registrada |
|---|---|---|---|
| Coleta geral Magalu (`magalu_bot/persistencia/django_db.py`) | Produto e link afiliado capturado | URL de produto; ID interno do produto para o registro Afiliado | `Produto → Afiliado` por `Afiliado.produto_id` |
| Ingestão desktop (`core/desktop_api.py`) | Produto e link afiliado informado pelo desktop | URL do produto; ID interno do produto para o Afiliado | `Produto → Afiliado` por FK |
| Sincronização Meta (`ads_manager/services/campaign_sync.py`) | AdAccount e Campaign | IDs externos de conta e campanha fornecidos pela API Meta | `AdAccount → Campaign` por FK |
| Importação CPA (`cpa/views.py`) | `PerformanceRecord` agregado | ID externo da linha quando fornecido; lote e número da linha como referência | `Campaign → PerformanceRecord` por FK |
| Importação LTV (`ltv/services/importer.py`) | `ltv.Commission` | `external_id` somente quando recebido pela planilha/importação | `Acquisition → Commission` apenas quando a FK foi resolvida pela referência externa exata de aquisição |
| Importação automática ROI (`financeiro/services/automacao.py`) | `Expense` e `financeiro.Commission` | Arquivo SHA-256 + linha; ou ID de pedido/transação quando existe | Sem ligação cruzada inferida |
| Importação manual de investimentos ROI (`financeiro/views.py`) | `Expense` | Arquivo SHA-256 + linha confirmada | Sem ligação cruzada inferida |

A integração CPA não converte o agregado diário em eventos individuais. Quando a linha CPA não fornece ID externo, esta camada não cria uma chave artificial; a deduplicação da própria linha importada não pode ser garantida por proveniência. A importação LTV também só deduplica com o `external_id` recebido; quando ele está ausente, não é inventada identidade. A integração LTV não associa aquisição por nome, data ou valor: somente usa a referência externa exata que resultou na FK `Commission.acquisition_id`. A importação de despesas preserva duas linhas iguais do mesmo arquivo como registros distintos, porque a identidade é arquivo + número da linha e não a combinação de descrição/valor/data.

## 7. Escopo por usuário e integridade

- `DataProvenance.user` e `DataRelationship.user` são obrigatórios.
- Os serviços verificam que os objetos relacionados pertencem ao mesmo usuário informado.
- Queries compartilhadas recebem o usuário como argumento e não devolvem registros de outra conta.
- IDs externos e chaves são únicos somente dentro do escopo da fonte/plataforma/entidade/usuário.
- O registro relacionado continua armazenado na tabela do módulo proprietário; proveniência não concede permissão de acesso ao objeto.
- O Admin apresenta as duas estruturas em modo somente leitura para auditoria, sem edição manual arbitrária de vínculos.

## 8. Política de correção e retenção

1. Reimportações com identidade estável atualizam `last_seen_at`, referências do lote e hash do payload no mesmo registro de proveniência; não criam uma segunda identidade.
2. Uma identidade existente não pode ser movida para outro registro. Divergência gera `DataIdentityConflict` e exige análise/correção explícita.
3. Estados `confirmed`, `invalid` e `duplicate` não são revertidos automaticamente por sincronização posterior.
4. Para marcar duplicidade, a proveniência duplicada deve apontar para uma proveniência canônica da mesma conta; o registro canônico não pode ser marcado como duplicado.
5. A camada não guarda payload bruto. O registro de negócio continua sendo a fonte para os dados operacionais; payload hash/reference são metadados de rastreabilidade.
6. Não há backfill automático dos registros históricos anteriores à migration `0013`: apenas novos registros e registros tocados por fluxos integrados recebem proveniência quando há contexto suficiente.
7. Metadados acompanham o ciclo de vida do objeto de negócio. O sinal `post_delete` remove proveniência/vínculos genéricos do objeto apagado para evitar referências órfãs; isso não executa exclusão adicional do negócio.
8. A remoção de uma conexão/conta que cause cascata sobre snapshots de campanha também remove os metadados desses snapshots. Se o produto exigir arquivo imutável de auditoria no futuro, será necessária política própria de retenção e arquivamento, fora do escopo desta issue.
9. Não corrija registros importados alterando sua identidade silenciosamente. Corrija o negócio pela rotina autorizada do módulo de origem e revise explicitamente a proveniência/evidência correspondente.

## 9. Migration e implantação

A migration `core/0013_data_provenance_and_relationships.py` cria somente `DataProvenance`, `DataRelationship`, índices e restrições. Não altera tabelas financeiras existentes, não reescreve IDs, não apaga linhas e não cria vínculos históricos. A instalação registra `CoreConfig` em `INSTALLED_APPS` para importar o signal de limpeza.

Antes de aplicar em um ambiente real:

```bash
# Backup do banco e do .env antes de atualizar
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate --plan
python manage.py migrate
run_tests.cmd core.test_data_provenance
run_tests.cmd cpa.tests.test_importer
run_tests.cmd ltv.tests.test_importer
run_tests.cmd ads_manager.tests
run_tests.cmd financeiro.tests.test_provenance
run_tests.cmd all
```

Na validação do Commit 4, o usuário informou que `showmigrations` marcou `core.0011`, `core.0012` e `core.0013` como aplicadas e `python manage.py check` retornou `System check identified no issues (0 silenced)` no ambiente local. Isso confirma esses dois resultados naquele ambiente, mas não comprova a suíte completa. Nesta preparação do Commit 5, Django não está instalado; as novas migrations `integrations/0001` e `0002`, `manage.py check` e os testes Django não foram executados aqui. Aplicar e validar a Issue 05 com dependências instaladas antes de produção.

## 10. Relação com as próximas issues

- **Issue 05:** implementa a Central em `integrations/`; consulte a seção 11 abaixo. O domínio LTV continua sem sincronizador de comissões por API, e pedidos Magalu de seller não são comissões afiliadas.
- **Issue 06:** adicionou helpers de fórmula e a fachada `core.analytics.build_metrics_snapshot`; consulte a seção 12. A consolidação de lucro líquido entre domínios continua bloqueada por DEC-02.
- **Issue 07 em diante:** dashboards, relatórios e recomendações não devem presumir eventos ou vínculos que as fontes atuais não fornecem.

---

## Apêndice — Nomes internos preservados

O pacote do projeto passa a se chamar `Scallora/` e a marca visível passa a ser **Scallora**. O pacote Python/Django `aflmain` foi preservado como identificador técnico de importação utilizado por `manage.py`, WSGI, ASGI, gunicorn e configurações. Ele não é uma referência à marca antiga; renomeá-lo nesta entrega exigiria alterar em conjunto esses entrypoints, deploy e referências históricas, sem ser necessário para a renomeação de marca.


## 11. Central de Integrações — Issue 05

A aplicação `integrations` centraliza o ciclo das conexões e as execuções de importação/sincronização, sem unificar os modelos de negócio dos módulos. A migration base é `integrations/0001_initial.py`, seguida por `0002_integration_tutorials.py` e depende da `core.0013_data_provenance_and_relationships`.

| Modelo | Responsabilidade | Garantia / limite |
|---|---|---|
| `integrations.MarketplaceConnection` | Conexão do usuário por provedor: status, conta externa, escopos, expiração e metadados | Access token, refresh token e payload de credenciais usam `EncryptedTextField` e `CREDENTIAL_ENCRYPTION_KEY`; segredo de app Magalu/ML permanece no ambiente. Remover credenciais no Scallora não garante revogação remota. |
| `integrations.IntegrationSyncRun` | Operação OAuth, validação, busca/link, importação ou sync: início/fim/duração, contagens, erro, checkpoint e idempotency key | Única por usuário e idempotency key não vazia. Não registra segredo nem payload bruto de API. |
| `integrations.AffiliateLinkAction` | Estado explícito do processo de afiliação | Estados incluem produto encontrado, elegibilidade desconhecida, elegível, solicitação enviada, link gerado/validado, rejeitado e ação manual. Apenas o fluxo Amazon está implementado. |
| `integrations.MarketplaceRecord` | Snapshot externo mínimo com conexão, entidade, ID externo, status, data, valor/moeda e resumo sanitizado | Unicidade por conexão/tipo/ID externo. Atualmente recebe pedidos seller Magalu, não comissão de afiliado. |
| `integrations.IntegrationTutorial` | Tutorial por marketplace, etapas, referências verificadas e aviso de limitação | Quatro tutoriais são semeados por migration e podem ser editados no Admin. O tutorial Shopee não afirma API ativa. |

### 11.1 Adaptadores implementados e grau de evidência

- **Magalu:** OAuth ID Magalu e `GET /seller/v1/orders`, paginação `_limit`/`_offset`/`_sort`, retries/timeouts e checkpoint. O modelo de resposta é normalizado para `MarketplaceRecord(entity_type='seller_order')`; o objeto inclui apenas campos permitidos e não persiste comprador/documento/endereço. A API de pedidos é seller, não de afiliados. **NÃO TESTADA COM CREDENCIAIS REAIS, EXIGE API**.
- **Mercado Livre:** OAuth Authorization Code, troca/renovação de tokens (substitui refresh rotativo) e consulta `/users/me`. Não há sync de comissões nem geração automática de link; o tutorial orienta usar o portal oficial manual. **NÃO TESTADA COM CREDENCIAIS REAIS, EXIGE API**.
- **Amazon Associates / Creators API:** Login with Amazon `client_credentials`, scope `creatorsapi::default`, `GetItems` por ASIN e validação da URL HTTPS em `amazon.com.br` com Partner Tag exato antes de gravar `core.Afiliado`. O token LwA não comprova por si só acesso a `GetItems`, elegibilidade ou comissão. **NÃO TESTADA COM CREDENCIAIS REAIS, EXIGE API**.
- **Shopee:** tutorial e importação manual Scallora; não há conector API oficial verificado/implementado nesta entrega.

### 11.2 Importação histórica

`integrations/services/imports.py` recebe CSV/XLSX no layout `integrations/static/integrations/modelo_importacao_historica.csv`, até 10 MB e 2.000 linhas. Exige `external_id` por linha e `currency=BRL`; a moeda é validada porque `ltv.Commission` ainda não tem campo de moeda. A prévia usa o importador LTV, apresenta erros, exige confirmação, grava por transação e usa SHA-256 do arquivo + provedor + usuário para impedir uma segunda importação da mesma carga. Layouts nativos específicos não são reconhecidos automaticamente sem amostras oficiais/versionamento.

### 11.3 Limites não alterados

- Não há webhooks, worker assíncrono, sincronização em tempo real nem promessa de atualização automática; Magalu usa polling iniciado pelo usuário.
- Não há modelos universais de eventos individuais de clique, visitante, conversão ou venda.
- Não há conciliação automática entre CPA, ROI e LTV nem somatório de `financeiro.Commission` e `ltv.Commission`.
- Não há conversão multi-moeda.
- A remoção de tokens no Scallora é local; revogação remota precisa do painel/endpoint de cada provedor.
- Testes de integração são mocks; não representam aprovação operacional das APIs.

Consulte `docs/ELICITACAO_REQUISITOS_FONTE_E_DIVERGENCIAS.md`, `docs/IMPEDIMENTOS_E_SOLUCOES_DE_INTEGRACAO.md`, `docs/ROADMAP_ISSUES_COMMITS.md` e `docs/TESTES.md` para rastreabilidade/pendências.


## 12. Serviço central de métricas — Issue 06

A camada de métricas não cria um novo modelo de vendas/eventos. Ela lê os modelos existentes, preserva a separação das fontes e declara quando o dado é ausente ou incompleto.

| Métrica | Origem e cálculo | Condição/limite |
|---|---|---|
| CPC / CPA | `cpa.PerformanceRecord`: soma gasto ÷ soma de cliques/conversões | CPA agrega campanha e data; conversão segue o objetivo configurado, não é necessariamente venda |
| CTR | cliques ÷ impressões × 100 | indisponível se pelo menos um registro no recorte não informar impressões; denominador zero é `undefined` |
| Conversões por clique | conversões agregadas ÷ cliques × 100 | indicador auxiliar do CPA, não é conversão por visitante |
| Gasto de anúncios | soma de `cpa.PerformanceRecord.spend` | separado do investimento ROI; não somar sem conciliação |
| Cliques totais | soma de `PerformanceRecord.clicks` | últimos 30 dias por padrão na Home; não são visitantes únicos; sem registro fica `no_data`, zero observado é preservado |
| Conversões registradas | soma de `PerformanceRecord.conversions` | depende do objetivo da campanha; não prova venda ou comissão; sem registro no período fica `no_data`, zero com registro é preservado |
| Investimento | soma de `financeiro.Expense.amount` | nunca soma `cpa.PerformanceRecord.spend` automaticamente |
| ROI local | `financeiro.Commission` aprovada menos `financeiro.Expense`, sobre investimento | regra histórica do ROI Manager; não representa lucro líquido global e exige cobertura de comissão aprovada + despesa |
| LTV | `ltv.Commission.amount` aprovada e atribuída ÷ `ltv.Acquisition` | não converte agregados CPA, nem comissão sem atribuição em valor atribuído |
| Faturamento/ticket | `financeiro.Commission.sale_value` e ID de pedido/transação | só é disponível se todas as linhas aprovadas do recorte tiverem a mesma família de chave externa e valor de venda; fica restrito ao domínio ROI |
| Vendas identificadas | linhas de comissão com chave de identidade estável homogênea | não usa `core.Produto.vendas_count` como venda individual |
| Links ativos | `core.Afiliado.status='OK'` e URL não vazia | não prova conversões ou comissão |
| Checkout / conversão por visitante | não há modelo transversal de evento | `insufficient_data`; não inferir visitante a partir de clique |
| Reembolso | status `refunded` existe em alguns domínios | fórmula por quantidade ou valor não foi definida na planilha; `insufficient_data` |

### 12.1 Estados e cálculo

`core.metrics` expõe `safe_ratio`, `percentage`, `roi_percentage` e `quantize_decimal`, todos baseados em `Decimal` e arredondamento `ROUND_HALF_UP`. A fachada central retorna status:

- `available`: origem e fórmula suficientes;
- `no_data`: nenhuma linha de origem no recorte;
- `undefined`: origem existe, mas denominador é zero;
- `insufficient_data`: campos, identidade, cobertura ou regra de negócio não bastam.

`core.analytics.build_metrics_snapshot` recebe filtros por domínio, retorna a definição/fórmula e os três snapshots de origem. A Home passa a consumir essa fachada. Os dashboards CPA/ROI/LTV usam os mesmos helpers de cálculo nos seus serviços de domínio.

### 12.2 Filtros e limitações de escopo

- CPA: datas, plataforma e canal; não há dimensão de produto/nicho no modelo PerformanceRecord.
- ROI: datas, marketplace, campanha, produto e `Product.category` (nicho).
- LTV: histórico completo e dimensões marketplace, campanha, produto, canal e categoria de produto.
- Os campos de nicho/categoria não possuem chave canônica entre `core.Produto`, `financeiro.Product` e `ltv.Product`. Não unir rótulos por texto.
- CPA e ROI usam `DateField`; LTV usa `DateTimeField`. `TIME_ZONE` do Django rege a timezone ativa; o fuso individual do perfil não é aplicado pelas métricas.
- Os modelos financeiros atuais não são universalmente multi-moeda. A camada assume BRL apenas nos fluxos já limitados a BRL e não converte outras moedas.

### 12.3 Validação

Não foram criadas migrations na Issue 06. Testes de fórmula/cobertura foram escritos em `core/test_metrics.py`; sua execução Django, o `manage.py check`, `makemigrations --check --dry-run` e benchmark de carga estão pendentes na máquina com as dependências. Ver `docs/TESTES.md` seção 13. `DEC-02` permanece aberta para aprovar o lucro líquido global e a semântica de venda, comissão, reembolso, câmbio e período.


## 13. Visão Panorâmica — consultas e escopo da Issue 07

A Home monta um contexto de leitura, sem tabela/snapshot persistido, por `core.panorama.build_panorama_context`. Ownership é aplicado antes dos filtros dimensionais.

| Componente | Fonte e recorte | Limitação explícita |
|---|---|---|
| Opções de filtro | União dos rótulos de `core.Produto.marketplace/categoria`, `cpa.Platform.name`, `financeiro.Marketplace.name/Product.category`, `ltv.Marketplace.name/Product.category` e `PerfilUsuario.nicho`, sempre por usuário | Mesmo texto não cria FK nem taxonomia comum |
| Produtos do catálogo | `core.Produto.criado_em`, `marketplace`, `categoria` | O intervalo é data de cadastro do produto |
| Links ativos | `core.Afiliado.data_criacao`, status atual `OK`, URL não vazia; marketplace/nicho pelo `produto` | Não há histórico de status na data selecionada |
| Ofertas | `core.Oferta.criada_em`, status e dimensões do produto | Não representa comissão/venda |
| Vendas no gráfico | `financeiro.Commission` aprovada, `commission_date`, marketplace e produto; contagem de registros identificados | Não soma unidades; não é uma tabela universal de vendas |
| Cliques no gráfico | `cpa.PerformanceRecord.date` e campanha/plataforma | Agregados CPA, não atribuídos às comissões; não têm nicho |
| Ranking de produto | `financeiro.Commission` aprovada − `financeiro.Expense`, ambas com FK direta para `financeiro.Product` | Resultado operacional do ROI, não lucro líquido; requer despesas e comissões por produto |
| Termômetro | Agregados ROI no mesmo mês civil e `PerfilUsuario.meta_retorno_mensal` | Não é consolidado; depende de cobertura e mês único |

Para filtro de nicho, linhas sem produto e portanto não classificáveis tornam o indicador `insufficient_data`; o serviço não omite esses registros para apresentar subtotal como total. O LTV seleciona aquisições por `acquired_at` e considera comissões vinculadas dentro do intervalo de `sale_date`. CPA continua sem dimensão de nicho.

A fachada não combina `PerformanceRecord`, `financeiro.Commission` e `ltv.Commission` como uma venda comum. RF007 ainda não está propagado em estado compartilhado às telas independentes de Métricas/Produtos; RF004 foi implementado na Issue 08 (ver seção 14), com homologação pendente. RNF008 (2s) não foi aferido; RNF010 (WebSocket) não foi implementado. Não houve migration nesta Issue.

## 14. Central de Notificações — Issue 08

A Central de Notificações é uma camada de comunicação por usuário. Ela não substitui nem consolida `AlertaSistema` (alertas/banners legados do core), nem cria eventos de venda/clique inexistentes.

| Modelo | Papel no modelo canônico | Chaves/limites |
|---|---|---|
| `notifications.Notification` | Conteúdo e estado de um alerta | `user` + `event_key` único; `kind`, `severity`, `payload`, leitura e resolução |
| `notifications.NotificationTransition` | Trilha histórica | FK para notificação; ações `created`, `repeated_failure`, `resolved`, `marked_read`, `email_queued`, `email_sent`, `email_failed` |
| `notifications.NotificationSignalState` | Memória da última condição observada | `user` + `signal_key` único; sequência, valor e notificação ativa |
| `notifications.NotificationEmailQuota` | Controle persistente do limite RF016 | OneToOne por usuário; último envio e token/lease de reserva |
| `notifications.NotificationEmailOutbox` | Fila de entrega durável | OneToOne por notificação; tentativas, prazo, status e erro sanitizado |

O dono do aviso é sempre `Notification.user`; lista, detalhe e mutações filtram pelo usuário autenticado. A migration `notifications.0001_initial` tem dependências explícitas em `core.0013`, `financeiro.0001`, `integrations.0002` e `AUTH_USER_MODEL`. Ela é aditiva e cria tabelas próprias. Não fundir as tabelas CPA/ROI/LTV nem guardar credenciais de marketplace no `payload` do aviso.

### 14.1 Fontes e limites semânticos

- RF014/RF015 consomem `financeiro.services.indicadores.dashboard_metrics`, `financeiro.Commission(status=approved)`, `financeiro.Expense` e `core.PerfilUsuario.meta_retorno_mensal`. O resultado é operacional do ROI Manager (`approved - expense`), não lucro líquido consolidado (DEC-02). Exige linha de comissão aprovada e despesa no mês, sem escopo de nicho incompleto.
- Perda: estado `profitable` seguido por `loss` dentro do mesmo mês. `unknown -> loss` não gera alerta. Retorno ao resultado >=0 resolve o aviso. Dados insuficientes não viram zero.
- Meta: o termômetro fica verde somente quando `returned >= investment` e `returned >= meta_retorno_mensal > 0`; uma ocorrência mensal.
- Falha de conexão: origem é uma execução observada (`IntegrationSyncRun` ou sincronização Meta instrumentada); repetição fica agregada no episódio até sucesso. Não representa heartbeat/monitoramento de disponibilidade.
- E-mail: apenas `financial_loss`; cota atual global por usuário e janela móvel de 7×24h, conservadora e pendente de DEC-06. A outbox não remove a notificação quando o SMTP falha.

## 15. Catálogo RF013 e consumo de métricas — Issue 09

A página Avançado não introduz entidade, FK, tabela agregada ou nova fonte transacional. É uma projeção de apresentação sobre `core.analytics.build_metrics_snapshot`. A fachada continua sendo a dona dos valores e dos estados; `build_advanced_metrics_catalog` somente associa `metric_key` com rótulos, nomes completos, textos de ajuda e regra/fórmula transcrita.

Novas chaves centrais não persistidas:

| Chave | Estado e motivo |
|---|---|
| `products_sold` | `insufficient_data`: modelos atuais não fornecem quantidade homogênea de unidades por pedido/transação |
| `net_profit` | `insufficient_data`: composição global pendente de `DEC-02`; `net_profit_roi` permanece resultado operacional local |

A tela usa o mesmo parser de filtros da Home. A existência de um catálogo de apresentação não unifica as entidades CPA, ROI e LTV, nem converte cliques em visitantes, pedidos em produtos, comissão em faturamento integral ou status de comissão em reembolso.

A Issue 09 não altera migrations nem modelos. Testes e validação Django ficam documentados em `docs/TESTES.md` seção 16; nesta preparação não foram executados porque Django não está instalado.


## 16. Relatórios PDF privados — Issue 10

`reports.PDFReport` é uma solicitação de geração e não uma nova fonte de métricas. Campos principais: `user` (proprietário), `period_type`, `start_date`, `end_date`, `platform`, `niche`, `metric_keys`, `status`, `file`, `attempt_count`, `error_message`, `requested_at`, `generated_at` e `updated_at`.

O relatório consome `core.analytics.build_metrics_snapshot` e `build_advanced_metrics_catalog`; portanto, não duplica somas de CPA/ROI/LTV. Os filtros de plataforma/nicho são os mesmos rótulos validados por `core.panorama.parse_dashboard_filters`. Os valores não disponíveis permanecem como traço e têm status/limitação no PDF.

O arquivo é salvo por `reports.storage.PrivateReportStorage` em `REPORTS_PRIVATE_ROOT`, que deve ficar sem sobreposição com `MEDIA_ROOT` e `STATIC_ROOT`. O storage nega geração de URL e aplica permissões locais restritas quando suportadas pelo sistema operacional. O download passa por view autenticada que filtra `PDFReport(user=request.user)`; não usar `file.url` nem servir o diretório por Nginx/WhiteNoise. O sinal `pre_delete` remove o arquivo quando o registro é excluído, inclusive na cascata de exclusão da conta.

A migration `reports.0001_initial` é aditiva e depende de `AUTH_USER_MODEL`; não altera tabelas de métricas ou as migrations históricas. Para execução síncrona, `REPORTS_PROCESS_INLINE=True`. Para processamento fora da requisição, definir `False` e agendar `process_pdf_reports`; o estado `queued/processing/ready/failed` e o contador de tentativas ficam persistidos. Jobs `processing` parados por mais de 60 minutos podem ser reenfileirados pelo comando.

Não há entidade de valor financeiro persistido no relatório: o PDF registra um retrato no momento da geração. Uma nova tentativa recalcula pelo snapshot corrente com os mesmos recortes; se os dados de origem mudarem entre tentativas, o conteúdo pode mudar. RNF017 ainda não foi aferido sem cenário aprovado em `DEC-05`.


## 17. Catálogo de produtos e recomendação — Issue 11

### 17.1 Campos e semântica

| Campo | Modelo | Semântica após Issue 11 | Origem / limitação |
|---|---|---|---|
| `descricao` | `core.Produto` | Texto opcional do item | Coletor Desktop/Magalu ou outra fonte que o informe; campo vazio não significa descrição confirmada vazia na origem |
| `vendas_count` | `core.Produto` | `NULL` = não informado; `0` = zero explícito; positivo = contagem agregada informada | Não é evento `Sale`, não tem ID/valor individual e não é somado a commissions ou pedidos |
| `comissao_valor` | `core.Produto` | Valor potencial de comissão por venda, quando informado | Não é comissão paga, lucro realizado nem valor total de vendas |
| `comissao_porcentagem` | `core.Produto` | Percentual informado pela coleta | Estimativa por venda requer preço atual conhecido; arredondamento em centavos |
| `ProdutoQuente.score` | `core.ProdutoQuente` | Pontuação heurística 0–100 usada para ordenar recomendação | Não é classificação pública, probabilidade, previsão ou métrica financeira |
| `ProdutoQuente.motivo` | `core.ProdutoQuente` | Explicação textual dos sinais que contribuíram no score | Persistida para transparência; não é justificativa de performance comprovada |
| `assinatura_contexto` / `versao_algoritmo` | `core.ProdutoQuente` | Identificam os parâmetros/contexto e a versão do cálculo | Permitem invalidar o ranking quando perfil, catálogo, histórico de preço ou portfólio afiliado muda |

### 17.2 Escopo de dados e ownership

O catálogo e o ranking consideram exclusivamente `Produto.owner == request.user`. `ProdutoQuente.owner` também é filtrado pelo proprietário. A afiliação é representada pelo `OneToOne` `core.Afiliado`. Qualquer URL de afiliado não vazia exclui o produto da recomendação, mesmo com status `REVISAR`; o catálogo continua exibindo o registro e o estado. O contexto de portfólio usa produtos com link e status `OK`.

O catálogo pagina em 24 itens e os filtros por categoria e marketplace atuam somente nos registros do usuário. A rota histórica `/produtos-quentes/` e o nome de URL `produtos_quentes` são preservados; apenas a apresentação de navegação é renomeada para Produtos.

### 17.3 Algoritmo e interpretação

`core.recommendations` usa a versão `issue11-v1`. Componentes: base 5; nicho/categoria exata até 30 ou sobreposição textual até 18; plataforma preferida 20; correspondência de categoria/marketplace com portfólio afiliado ativo até 12 (8 + 4); comissão potencial comparada proporcionalmente à meta de retorno até 20 e à meta de investimento até 10; se preço não existir, percentual informado pode pontuar até 10; desconto observado até 15; queda observada em histórico de preço +10; atualização recente até 10. Resultado limitado a 100. A assinatura de cache considera perfil, catálogo, histórico e vínculos de afiliado.

Pesos ainda são heurísticos e a planilha não os define. A ordenação usa o catálogo do próprio usuário, não consulta “em alta” nos marketplaces nem mede popularidade externa. `DEC-06` permanece aberta para aprovar pesos e fonte/popularidade; não apresentar score como previsão, lucro, ROI ou garantia de conversão.

### 17.4 Afiliação e proveniência

A geração automática de link permanece limitada ao fluxo Amazon Creators API já existente: exige ASIN extraível, conexão da conta, resposta válida com `detailPageURL` e Partner Tag exato. A ação não é homologada sem API real. Mercado Livre, Magalu e Shopee não ganham endpoints automáticos por esta Issue; seus links são gerados manualmente no canal oficial disponível. Nenhuma URL é inventada.

A ingestão Desktop `/api/desktop/products/ingest/` aceita `descricao` (até 5.000 caracteres) e `vendas_count` inteiro não negativo de forma opcional. Quando ausente, não sobrescreve o valor já persistido; zero explícito é preservado. O serializador responde com ambos os campos e comissão informada. A persistência Magalu escreve descrição e contagem somente quando o payload realmente as contém.

### 17.5 Migration e validação

`core.0014_issue11_product_catalog_personalization` adiciona `Produto.descricao`, altera `vendas_count` para `PositiveIntegerField(null=True, blank=True, default=None)`, adiciona assinatura/versão em `ProdutoQuente` e converte zeros legados para `NULL`. O reverse converte `NULL` em zero, reproduzindo a semântica antiga. Nenhuma migration anterior foi modificada. A conferência estática da migration não substitui execução `makemigrations --check`, `migrate --plan` e `migrate`; nesta preparação Django não está instalado e esses comandos estão **NÃO EXECUTADOS**.

RF006 integral (produto mais rentável e conversão por visitante) não é satisfeito por esta tela: exige lucro líquido e visitantes/conversões identificados. RFXXX continua provisório (`DEC-01`). Comissão por venda é potencial/estimada, não lucro observado.


## 16. Credenciais externas, aplicações e tokens isolados — Issue 12

- `integrations.MarketplaceConnection`: agora permite múltiplas conexões do mesmo usuário e provedor. `credentials_ciphertext` guarda o payload da aplicação/conta; `access_token_ciphertext` e `refresh_token_ciphertext` guardam tokens novos. Os três são cifrados com chave derivada a partir de `CREDENTIAL_ENCRYPTION_KEY`, usuário e namespace único do registro. Os campos antigos `credential_payload`, `access_token` e `refresh_token` são mantidos para compatibilidade de leitura histórica.
- `ads_manager.MetaApplicationCredential`: aplicação Meta de propriedade do usuário; `credentials_ciphertext` armazena App ID/Secret, versão Graph, callback e escopos. `ConnectedAccount.application_credential` liga a conta à aplicação que autorizou seu token. `encrypted_access_token` usa `TOKEN_ENCRYPTION_KEY` com derivação por usuário/conta/aplicação.
- Isolamento: a view deve sempre filtrar `user=request.user`; callbacks OAuth levam `connection_id`/`application_id` assinado na sessão/estado. Nenhuma credencial de conta B pode ser aplicada a token, Partner Tag, proveniência ou API da conta A.
- Amazon seleciona aleatoriamente uma conta ativa, conectada e com payload completo por operação de link. O registro `AffiliateLinkAction.connection_id` e a proveniência preservam a origem. Outras plataformas ainda não têm rotação automática de links.
- `core.PerfilUsuario.theme_preference` guarda a preferência claro/escuro.

Migrations: `integrations.0003_issue12_per_user_multi_accounts`, `integrations.0004_issue12_per_account_oauth_tokens`, `ads_manager.0003_meta_app_credentials` e `core.0015_issue12_theme_preference`. Essas migrations são aditivas, exceto a remoção da antiga constraint única usuário/provedor, necessária para liberar múltiplas contas.
