# Scallora — Impedimentos de integração, requisitos afetados e soluções propostas

**Documento iniciado após Issue 05 e atualizado até Issue 11 — 29/11/2026**  
**Base técnica:** pacote do Commit 4, implementação da Issue 05, documentos internos revisados e planilha original preservada em `docs/fontes/Analise_de_Requisitos_AffiliMetrics_original.xlsx`.  
**Objetivo:** registrar o que não pode ser integrado com segurança no estado atual, por que não pode, quais requisitos do roadmap são afetados e qual caminho viável pode remover cada impedimento.

---

## 1. Como interpretar este documento

“Não pode ser integrado” não significa necessariamente que a integração seja impossível para sempre. Significa que **não há, no estado auditado, dados, identificadores, API, permissão ou regra de negócio suficientes para implementá-la corretamente**. Implementar por aproximação poderia gerar duplicidade, atribuição incorreta, exposição de credenciais ou indicadores financeiros falsos.

Este documento distingue:

- **Impedimento técnico:** falta modelo, evento, identificador, contrato ou infraestrutura.
- **Impedimento externo:** falta API oficial, permissão, credencial, aprovação ou capacidade oferecida pelo marketplace.
- **Impedimento de produto/regra:** falta decisão formal sobre semântica, atribuição, moeda, estados ou comportamento esperado.

### Rastreabilidade da fonte de requisitos

A planilha original foi encontrada na biblioteca e agora está incluída no pacote em `docs/fontes/Analise_de_Requisitos_AffiliMetrics_original.xlsx`. A leitura das cinco abas está resumida em `docs/ELICITACAO_REQUISITOS_FONTE_E_DIVERGENCIAS.md`. A partir desta edição, o documento não depende apenas do roadmap para conhecer o texto de RF/RNF.

`RFXXX` continua provisório mesmo após localizar a fonte: a linha existe, mas não possui identificador oficial resolvido. A planilha também contém uma linha RNF sem ID, totais/resumos divergentes e referências cruzadas incompletas. Não renumerar nem corrigir a fonte silenciosamente.

### Escopo temporal deste relatório

As seções 2 a 6 registram o diagnóstico que motivou a Issue 05. A seção 9 atualiza cada impedimento após a implementação; quando houver diferença, prevalece o status mais recente descrito na seção 9.

---

## 2. Impedimentos encontrados

### 2.1 Eventos individuais de clique, visitante, conversão e venda não existem de forma transversal

**Requisitos relacionados:** `RF005`, `RF006`, `RF007`, `RF009`, `RF013` (Issue 04); dependência indireta para `RF012`/`RF017` (Issue 05) e para métricas da Issue 06.

**O que existe hoje:**
- `cpa.PerformanceRecord` guarda desempenho agregado por campanha e data (gasto, cliques, conversões e impressões opcionais).
- `core.Produto.vendas_count` é um contador agregado.
- `ltv.Acquisition` representa uma aquisição no domínio LTV, não um visitante anônimo universal.
- Não há modelos transversais de eventos individuais `Click`, `Visitor`, `Conversion` ou `Sale` com identificadores de origem.

**Por que a integração não pode ser feita agora:** não é possível reconstruir quem clicou, qual visitante converteu ou qual venda originou determinada comissão a partir de totais agregados. Criar eventos sintéticos a partir de contagens produziria dados fictícios e relações não comprováveis.

**Solução possível:**
1. Criar uma camada de eventos apenas quando a fonte fornecer eventos individuais ou exportações com IDs estáveis.
2. Definir contrato por fonte com `source_system`, `source_account_id`, `external_id`, timestamp com fuso, tipo de evento, moeda e payload mínimo permitido.
3. Persistir eventos brutos de forma idempotente e manter agregações separadas.
4. Enquanto a fonte só oferecer totais, manter os dados como agregados e rotulá-los como tais; não os converter em eventos individuais.

**Condição para liberar:** documentação/API oficial ou arquivo de exportação que contenha os eventos e chaves necessários, mais definição de retenção e privacidade.

---

### 2.2 Correspondência automática entre campanha de anúncio, produto, venda e comissão

**Requisitos relacionados:** `RF005`, `RF006`, `RF007`, `RF009`, `RF012`, `RF013`, `RF017`; regras de negócio de atribuição; `DEC-02`.

**O que existe hoje:** o CPA possui campanhas e agregados; ROI e LTV mantêm seus próprios registros financeiros; a API do CPA é de leitura. A documentação de integração afirma que não há sincronização automática entre gasto/conversões CPA, despesas/comissões ROI e aquisições/comissões LTV.

**Por que a integração não pode ser feita agora:** nome de campanha, data próxima, valor semelhante, título de produto ou URL não provam que dois registros representam a mesma operação. Uma conversão agregada não equivale a uma comissão aprovada nem a uma aquisição individual.

**Solução possível:**
1. Criar uma tabela de mapeamento explícito entre sistemas/contas/objetos, contendo origem, conta, tipo e ID do objeto de origem, destino, estado do mapeamento e auditoria.
2. Aceitar vínculo automático somente por identificador externo estável ou chave composta formalmente definida pela fonte.
3. Oferecer revisão manual quando não houver chave técnica, registrando quem confirmou, quando e com qual evidência.
4. Definir regra de atribuição, janela temporal e tratamento de múltiplos toques antes de calcular conversão/ROI unificados.

**Condição para liberar:** IDs estáveis fornecidos pelas plataformas ou mapeamento manual confirmado, além de aprovação das regras de atribuição em `DEC-02`.

---

### 2.3 Unificação das comissões de ROI e LTV

**Requisitos relacionados:** `RF005`, `RF006`, `RF008`, `RF009`, `RF013` (Issue 06); apoio à rastreabilidade de `RF012`/`RF017`; `DEC-02`.

**O que existe hoje:**
- `financeiro.Commission` pertence ao ROI Manager e possui semântica/campos próprios, incluindo marketplace, pedido/transação, valor e possível `sale_value`.
- `ltv.Commission` pertence ao LTV Manager, possui status/origem próprios e pode ter FK opcional para `ltv.Acquisition`.

**Por que a integração não pode ser feita agora:** os modelos representam conceitos e ciclos de vida distintos. A mesma transação pode aparecer em fontes diferentes; somar os registros sem uma chave comum e uma regra de consolidação pode duplicar receita. `sale_value` dentro de uma comissão também não autoriza criar uma venda adicional.

**Solução possível:**
1. Manter os modelos de origem separados.
2. Criar uma visão/serviço consolidado que consuma ambos, mas deduplique apenas quando houver identificador comprovado de pedido/transação e origem.
3. Definir estados financeiros equivalentes (pendente, aprovada, cancelada, estornada) e regra de reconhecimento por estado.
4. Documentar se o indicador usa comissão, valor de venda ou ambos em medidas distintas — nunca somá-los automaticamente.

**Condição para liberar:** decisão formal da semântica financeira em `DEC-02`, IDs transacionais consistentes e testes contra dupla contagem.

---

### 2.4 Conectores reais de marketplaces (Magalu, Mercado Livre, Amazon, Shopee e outros)

**Requisitos relacionados:** `RF012` e `RF017` (Issue 05); `RF006` e `RF019` aparecem como dependências de catálogo/recomendação em issues posteriores; decisão `DEC-04`.

**O que a documentação auditada confirma:** o documento `ltv/docs/INTEGRACOES_EXTERNAS.md` declara que existe apenas o contrato abstrato `MarketplaceConnector`; não há integração real ativa com Magalu, Mercado Livre, Amazon ou Shopee nesse componente. Também determina que conectores futuros implementem autenticação oficial, paginação, limites, atualização de status, sincronização incremental e testes com credenciais autorizadas.

O desktop possui fluxos locais específicos, mas isso não equivale a um conector oficial completo de marketplace. A documentação desktop registra que o coletor Mercado Livre não produz link oficial de afiliado e que o preço extraído não é persistido como valor numérico por limitação do script original. A Central Magalu depende do controlador/Chrome no processo que hospeda o Django.

**Por que a integração completa não pode ser afirmada agora:** cada plataforma tem APIs, permissões, programas de afiliados e políticas diferentes. O fato de um provedor aparecer em `choices`, catálogo ou interface não prova que existe API autorizada, credencial disponível ou permissão para gerar link afiliado. Scraping não é substituto automático de API oficial e pode ser bloqueado ou violar termos.

**Solução possível:**
1. Fazer inventário por marketplace: API oficial, endpoints necessários, escopos, processo de aprovação, limites, regiões e operações permitidas.
2. Implementar cada conector isoladamente atrás de `MarketplaceConnector`, com autenticação oficial e testes de contrato.
3. Começar por leitura/sincronização onde a API permitir; implementar criação de link somente quando o programa oficial autorizar essa operação.
4. Exibir capacidade por plataforma: `não suportado`, `requer autorização`, `conectado`, `sincronizando`, `falhou`, `somente leitura`, `geração de link disponível`.
5. Quando não houver API, oferecer importação manual de arquivo oficial ou instrução para concluir a ação no portal do marketplace — sem declarar sincronização automática.

**Condição para liberar:** documentação oficial atualizada de cada plataforma, credenciais de teste autorizadas e confirmação de escopos/permissões. Não presumir suporte uniforme entre marketplaces.

---

### 2.5 Geração e validação universal de links afiliados

**Requisitos relacionados:** `RF017` (Issue 05); `RF006`/`RF019` (Issue 11); decisão `DEC-04`.

**O que existe hoje:** há fluxos de produto/link no sistema, mas a documentação desktop registra explicitamente que o coletor Mercado Livre não produz link oficial de afiliado; os produtos coletados entram em estado `REVISAR`. A documentação também exige que um link comum nunca seja apresentado como afiliado.

**Por que a integração universal não pode ser feita agora:** geração de link depende de adesão ao programa, conta afiliada, autorização, produto elegível e endpoint ou fluxo oficial. Uma URL comum, parâmetro acrescentado localmente ou redirecionamento não prova tracking afiliado válido.

**Solução possível:**
1. Separar estados persistidos: `produto_encontrado`, `elegibilidade_desconhecida`, `elegivel`, `solicitacao_enviada`, `link_gerado`, `link_validado`, `rejeitado` e `acao_manual_necessaria`.
2. Só avançar de estado após resposta verificável do marketplace ou validação oficial do tracking.
3. Armazenar plataforma, conta afiliada, ID da solicitação, URL retornada, timestamp e evidência/resultado da validação.
4. Se a plataforma exigir ação no portal, abrir o fluxo manual e manter o estado pendente até confirmação.

**Condição para liberar:** suporte oficial confirmado por plataforma e critérios de validação do tracking. Não há uma solução única que sirva para todos os marketplaces.

---

### 2.6 Importação histórica universal

**Requisitos relacionados:** `RF012` (Issue 05); `RF005`, `RF006`, `RF007`, `RF009`, `RF013` quando os dados importados alimentarem indicadores.

**O que existe hoje:** há importadores específicos em módulos e controle de arquivo importado por SHA-256 no ROI. O roadmap da Issue 05 ainda registra como decisão pendente definir os formatos de importação histórica aceitos.

**Por que não é possível oferecer um importador universal agora:** cada plataforma exporta formatos, colunas, granularidade, fuso, moeda e identificadores diferentes. Um CSV sem identificador de pedido, por exemplo, pode permitir agregar vendas, mas não associar uma venda a um clique, produto ou comissão com segurança.

**Solução possível:**
1. Definir um formato canônico documentado para cada tipo de importação (produtos, pedidos/vendas, comissões, tráfego e despesas).
2. Criar adaptadores por plataforma e versão de layout, com validação de cabeçalho, tipos, moeda, timezone e campos obrigatórios.
3. Fazer pré-visualização, relatório de linhas inválidas, confirmação antes da gravação e possibilidade de reprocessar.
4. Usar chave idempotente por registro de origem quando houver ID; hash do arquivo/linha apenas quando a semântica da importação justificar e sem fundir lançamentos distintos.
5. Preservar o último conjunto válido se a nova importação falhar.

**Condição para liberar:** exemplos reais de arquivos oficiais por marketplace, definição de formatos aceitos e política de correção/reimportação.

---

### 2.7 Sincronização em tempo real ou automática por webhook

**Requisitos relacionados:** `RF012` e `RF017` (Issue 05); requisitos de tempo real do roadmap transversal `RNF010` (Issue 12); dependência para alertas `RF014`/`RF015`/`RF016` quando baseados em dados externos.

**O que existe hoje:** a documentação do CPA descreve API de métricas em leitura e lista webhooks e sincronização automática como não implementados. O contrato externo não declara conectores OAuth ou webhooks ativos.

**Por que não pode ser prometida agora:** webhook depende de suporte do provedor, configuração, assinatura/autenticidade, política de retries e endpoint público seguro. Polling depende de limites e permissões. Sem essas capacidades, uma atualização “em tempo real” seria apenas uma consulta periódica não garantida.

**Solução possível:**
1. Priorizar webhooks oficiais quando disponíveis, validando assinatura e prevenindo replay.
2. Implementar polling incremental como alternativa, respeitando rate limits, paginação, `updated_since` e backoff.
3. Registrar cursor/checkpoint, tentativas, duração, itens processados e erros por execução.
4. Executar em worker/fila persistente, não em memória do processo web.
5. Informar na interface o horário da última sincronização e a modalidade (webhook, polling ou manual).

**Condição para liberar:** capacidade oficial do provedor e infraestrutura de execução assíncrona/endpoint público configurada.

---

### 2.8 Operação do coletor Magalu em hospedagem remota

**Requisitos relacionados:** `RF012`/`RF017` quando o fluxo depender da coleta ou integração Magalu; requisitos de disponibilidade/execução operacional da Issue 12.

**O que a documentação desktop confirma:** a Central Magalu aciona o controlador existente por meio da API Django; o Selenium/Chrome precisa estar na máquina/processo que hospeda o Django. Em hospedagem como Render, essa configuração não torna o Chrome do computador do usuário acessível.

**Por que não funciona no arranjo atual:** um servidor remoto não consegue controlar automaticamente o Chrome instalado no computador do usuário por apenas receber uma chamada HTTP. A máquina local e o processo remoto são ambientes distintos.

**Solução possível:**
1. Executar Django e Chrome no mesmo host dedicado, se o modelo operacional permitir; ou
2. Criar um worker/agent local autenticado que receba tarefas assinadas da API, execute o Selenium localmente e devolva resultados; ou
3. Usar API oficial do marketplace, caso exista e cubra a operação.

O worker deve ter identidade própria, autorização por usuário, heartbeat, fila, timeout, cancelamento, logs sem segredos e atualização segura.

**Condição para liberar:** decisão arquitetural sobre execução local/remota e prova de comunicação segura entre backend e worker.

---

### 2.9 Dados de preço do coletor Mercado Livre não confiáveis para cálculo financeiro

**Requisitos relacionados:** `RF005`, `RF006`, `RF008`, `RF009`, `RF013` (métricas e indicadores); `RF017` se preço for usado na elegibilidade/afiliação ou apresentação de produto.

**O que a documentação desktop confirma:** o script original extrai a fração exibida do preço sem os centavos; por segurança, a integração salva título e URL, mas não persiste esse preço como valor numérico.

**Por que não pode ser integrado a métricas:** persistir ou calcular com um valor truncado pode alterar ticket médio, margem, lucro, recomendação e ROI. O log visual não é uma fonte numérica confiável.

**Solução possível:**
1. Obter preço de API oficial ou fonte estruturada confiável.
2. Se a extração visual for mantida, reescrever o parser com testes para separadores, centavos, preço promocional, parcelamento e moeda; validar em amostras reais e rejeitar formatos ambíguos.
3. Armazenar valor original, moeda, fonte, horário e estado de validação.
4. Não alimentar métricas enquanto o preço não passar pela validação.

**Condição para liberar:** fonte estruturada ou parser testado com evidências reais; até lá, preço deve permanecer ausente, não estimado.

---

### 2.10 Atribuição de comissão e venda em moedas ou fusos diferentes

**Requisitos relacionados:** `RF005`, `RF006`, `RF008`, `RF009`, `RF013` (Issue 06); `RF012`/`RF017` quando importações externas trazem moedas e datas; `DEC-02`.

**O que falta:** o roadmap registra como decisão pendente a definição de moeda/conversão cambial quando houver fontes em moedas distintas. Os documentos auditados não estabelecem política canônica de câmbio, instante da cotação ou timezone por marketplace.

**Por que não pode ser consolidado com segurança:** somar BRL, USD ou outras moedas sem conversão definida produz total sem significado. Agrupar datas sem timezone pode deslocar transações entre dias e períodos.

**Solução possível:**
1. Preservar valor e moeda originais em todo registro importado.
2. Definir moeda-base por relatório/usuário e fonte de câmbio, timestamp da taxa, política para ausência de cotação e arredondamento.
3. Armazenar timestamps em UTC e conservar timezone de origem quando fornecido; agregar em timezone explicitamente escolhido.
4. Exibir separadamente valores não convertidos quando não houver cotação válida.

**Condição para liberar:** aprovação formal de `DEC-02` e testes de conversão/arredondamento/timezone.

---

### 2.11 Credenciais centralizadas sem inventário de escopos e capacidades por plataforma

**Requisitos relacionados:** `RF012` e `RF017` (Issue 05); `RNF003` e `RNF006` se aplicáveis aos controles de segurança definidos no roadmap; decisão `DEC-04`.

**O que falta:** o roadmap exige centralizar cadastro, validação, atualização e revogação de credenciais, mas também exige inventariar APIs e permissões por marketplace. Não existe base para assumir que todas as plataformas usam OAuth, oferecem refresh token ou permitem as mesmas operações.

**Por que não pode ser generalizado sem análise:** cada provedor pode usar OAuth, chave de API, token manual, assinatura, conta afiliada separada ou nenhum acesso programático. Um formulário genérico que aceite qualquer segredo não comprova validade nem permissão.

**Solução possível:**
1. Criar contrato de credencial por conector, com tipo, escopos necessários, expiração, refresh/revogação e status de validação.
2. Criptografar segredos em repouso com chave externa ao banco, nunca devolvê-los integralmente e mascarar logs.
3. Implementar teste de conexão específico por provedor e persistir apenas resultado, escopos confirmados e metadados não secretos.
4. Não marcar conexão como válida antes de resposta confirmatória da plataforma.

**Condição para liberar:** especificação oficial de autenticação de cada provedor e configuração segura de chaves/segredos no ambiente.

---

## 3. Matriz resumida requisito → impedimento → solução

| Requisito/decisão | Impedimento observado | Solução resumida |
|---|---|---|
| `RF005`, `RF006`, `RF007`, `RF009`, `RF013` | Eventos individuais ausentes; dados agregados não permitem atribuição individual | Ingestão de eventos com IDs oficiais; manter agregados separados até lá |
| `RF005`, `RF006`, `RF007`, `RF009`, `RF012`, `RF013`, `RF017`, `DEC-02` | Não há chave comprovada entre campanha, produto, venda e comissão | Mapeamento explícito por IDs e regra de atribuição aprovada |
| `RF005`, `RF006`, `RF008`, `RF009`, `RF013`, `DEC-02` | Comissões ROI/LTV têm semânticas distintas | Serviço de leitura consolidada com deduplicação por transação e estados definidos |
| `RF012`, `RF017`, `DEC-04` | Conectores oficiais e permissões não inventariados/ativos | Auditoria por marketplace e adaptador oficial independente |
| `RF017`, `RF006`, `RF019`, `DEC-04` | Geração/validação universal de link afiliado não comprovada | Estados explícitos e confirmação da plataforma; fluxo manual quando necessário |
| `RF012`, `RF005`, `RF006`, `RF007`, `RF009`, `RF013` | Formatos históricos ainda não padronizados | Contratos e adaptadores por arquivo/plataforma, pré-validação e idempotência |
| `RF012`, `RF017`, `RNF010` | Webhooks/sync automática não implementados | Webhook oficial ou polling incremental em worker persistente |
| `RF012`, `RF017`, Issue 12 | Selenium Magalu não alcança Chrome do usuário a partir de hospedagem remota | Worker local autenticado ou host com navegador dedicado |
| `RF005`, `RF006`, `RF008`, `RF009`, `RF013`, `RF017` | Preço Mercado Livre extraído sem centavos | API/fonte estruturada ou parser validado; não usar preço incompleto |
| `RF005`, `RF006`, `RF008`, `RF009`, `RF013`, `DEC-02` | Política cambial/timezone não definida | Preservar original e aprovar política de conversão e agregação |
| `RF012`, `RF017`, `DEC-04` | Tipos de credencial e escopos variam por provedor | Contrato por conector, validação real, criptografia e revogação |
| `RFXXX`, `DEC-01` | Identificador e conteúdo oficial não confirmados | Consultar planilha fonte e resolver sem renumerar silenciosamente |

---

## 4. O que pode avançar na Issue 05 sem contornar os impedimentos

A Issue 05 pode começar pela infraestrutura comum, sem fingir que todos os marketplaces já são integráveis:

1. **Central de conexões:** criar o registro de conexão e o ciclo de vida de credenciais por provedor, com adaptadores específicos e estado `não configurado` até haver validação real.
2. **Histórico de sincronizações:** persistir início/fim, duração, modalidade, cursor, contagens, erros e estado; não declarar sucesso quando o provedor não confirmou.
3. **Importação histórica:** começar pelos formatos efetivamente existentes e documentados no projeto; cada formato deve ter versão, prévia, validação e idempotência.
4. **Retomada segura:** persistir checkpoints e lotes concluídos; reexecutar sem duplicar, sem apagar o último conjunto válido.
5. **Tutoriais:** cadastrar tutorial por plataforma com URL configurável e estado de disponibilidade; não inventar URLs.
6. **Estados de afiliação:** implementar estados de negócio distintos e só confirmar `link_gerado`/`link_validado` com evidência da plataforma.
7. **Capacidades por plataforma:** expor na interface o que é leitura, importação manual, sincronização, geração oficial de link ou não suportado.

A implementação deve ser incremental: um conector só passa a “ativo” depois de teste com credenciais autorizadas e evidência da operação real.

---

## 5. Decisões que precisam de resposta externa ou de produto

| Decisão | Informação necessária | Não fazer enquanto pendente |
|---|---|---|
| `DEC-01` — Identificadores dos requisitos | Planilha oficial e confirmação de `RFXXX`/referências cruzadas | Não inventar IDs nem reescrever requisitos |
| `DEC-02` — Semântica financeira/atribuição | Lucro líquido, investimento, estados de comissão, venda vs. comissão, atribuição, moeda e câmbio | Não consolidar métricas financeiras entre domínios |
| `DEC-04` — Suporte por marketplace | APIs, permissões, geração de link, validação de tracking e alternativas manuais | Não anunciar integração/afiliação como funcional sem confirmação |
| Formatos históricos | Arquivos oficiais reais e layouts aceitos por plataforma | Não aceitar CSV genérico sem contrato e validação |
| Operação Magalu remota | Escolha entre host com Chrome, worker local ou API oficial | Não prometer que Render controla o Chrome do usuário |

---

## 6. Evidências que devem acompanhar cada conector

Antes de marcar uma plataforma como integrada, registrar:

- Nome e versão da API/documentação oficial consultada.
- Data da verificação e região/conta a que a permissão se aplica.
- Escopos concedidos e operações realmente testadas.
- Tipo de autenticação, expiração e procedimento de revogação.
- IDs externos utilizados para deduplicação e mapeamento.
- Paginação, limites, retries, timeouts e comportamento em indisponibilidade.
- Exemplo sanitizado de resposta/arquivo e resultado esperado.
- Testes de repetição, retomada, falha parcial e isolamento por usuário.
- Prova de que falha externa não apaga o último conjunto válido.
- Prova de que a interface não afirma sucesso sem confirmação externa.

---

## 7. Situação da Issue 04 com base no retorno do usuário

O usuário informou que, no ambiente local, `showmigrations` apresentou as migrations `core.0011`, `core.0012` e `core.0013` marcadas com `[X]`, e `manage.py check` retornou `System check identified no issues (0 silenced)`.

Isso confirma, no banco/ambiente consultado, que as migrations listadas estão registradas como aplicadas e que o system check do Django passou naquele momento. **Não comprova por si só** que todos os testes de integração, deduplicação, isolamento multiusuário e regressão passaram. Esses testes devem ser executados e seus resultados registrados separadamente antes de marcar a Issue 04 como integralmente concluída.

---

## 8. Critério para encerrar cada impedimento

Um impedimento só deve ser removido quando houver evidência verificável — documentação oficial, credencial autorizada, arquivo real, decisão aprovada, teste automatizado ou validação operacional. Até lá, a interface e a documentação devem declarar a limitação explicitamente.

**Princípio de segurança de dados da Scallora:** dado ausente continua ausente; dado agregado não vira evento individual; link comum não vira link afiliado; registro parecido não vira a mesma transação; falha externa não vira sucesso.


---

## 9. Atualização pós-Commit 05 — o que foi resolvido, parcialmente resolvido e continua pendente

Esta seção substitui as conclusões de “ainda não implementado” das seções históricas para o estado atual do pacote. **Implementado no código** não significa automaticamente **homologado com provedor real**. Quando uma chamada não foi executada com conta autorizada, o status explícito é **NÃO TESTADA, EXIGE API**.

### 9.1 Eventos individuais de clique, visitante, conversão e venda

**Status:** parcialmente preparado; ingestão real de eventos permanece bloqueada por fonte de dados.

- `integrations.MarketplaceRecord` fornece estrutura para armazenar snapshots/eventos identificados por `connection`, `entity_type`, `external_id`, data/hora, status, valor/moeda e resumo sanitizado. A chave única por conexão/tipo/ID evita duplicidade.
- `core.DataProvenance` registra fonte e identidade estável; `core.DataRelationship` aceita vínculos explícitos com evidência.
- A sincronização implementada da Magalu só retorna pedidos seller, não eventos individuais de cliques/visitantes/conversões de afiliados. As APIs testadas por mock não produzem evidência para criar esses eventos.

**Continua pendente:** conectores/arquivos que efetivamente forneçam cada evento, IDs, timestamp e política de dados pessoais. Nenhuma contagem agregada foi transformada em evento individual. As APIs de evento/afiliado estão **NÃO TESTADAS, EXIGEM API e permissão que forneça esses dados**.

### 9.2 Correspondência entre campanha, produto, venda e comissão

**Status:** infraestrutura de proveniência/vínculo está implementada; atribuição cross-module continua pendente.

- O modelo canônico `DataRelationship` mantém origem/destino, método de correspondência, evidência e confiança, com validação de titularidade.
- `DataProvenance` registra IDs externos, fonte e chave SHA-256.
- O fluxo Amazon usa ASIN retornado/identificado como evidência para o vínculo do produto e link. A importação LTV só associa aquisição quando `acquisition_external_id` corresponde exatamente à referência externa existente.

**Continua pendente:** mapear campanhas CPA a conversões e comissões por IDs que as fontes forneçam e aprovar janela/regra de atribuição (`DEC-02`). Não é feito match por nome, preço, título ou proximidade de data.

### 9.3 Comissões ROI e LTV

**Status:** mantidas separadas intencionalmente.

Nenhum cálculo de soma/consolidação foi criado entre `financeiro.Commission` e `ltv.Commission`. A estrutura de proveniência permite futura visão consolidada, mas ainda faltam identidade transacional comum, estados financeiros equivalentes, moeda e regra de reconhecimento. Depende de `DEC-02`/Issue 06; não há integração financeira automática homologada.

### 9.4 Conectores por marketplace

| Provedor | O que foi implementado | Limite atual / teste real |
|---|---|---|
| Magalu | OAuth ID Magalu; leitura/paginação de `GET /seller/v1/orders`; checkpoint, retry e snapshot `seller_order` | Pedidos de seller, não comissão de afiliado. OAuth e endpoint com conta real: **NÃO TESTADA, EXIGE API**. Homologar tenant, escopo e payload no app autorizado. |
| Mercado Livre | OAuth Authorization Code, renovação de refresh token e `/users/me` | É identidade OAuth da conta autorizada, não API de afiliados. Chamadas reais: **NÃO TESTADA, EXIGE API**. Geração de link permanece pelo portal oficial manual. |
| Amazon | Token Login with Amazon para Creators API e código de `GetItems` por ASIN; validação de URL HTTPS, domínio Amazon Brasil e Partner Tag | GetItems e elegibilidade real: **NÃO TESTADA, EXIGE API**. Token LwA sozinho não prova permissão de catálogo nem que uma compra gere comissão. Histórico de comissões não é fornecido por este endpoint. |
| Shopee | Tutorial para fluxo manual do Portal/Aplicativo e importação por arquivo Scallora | Não foi localizado/validado contrato técnico oficial de API de afiliados com escopos e schema nesta entrega. Conector automatizado: **NÃO IMPLEMENTADO / NÃO TESTADO, EXIGE API/documentação e credencial autorizada**. |

A existência de API seller não prova acesso a programa de afiliados. Não utilizar senha, cookie ou scraping como substituto de OAuth/API oficial.

### 9.5 Geração e validação de links de afiliado

**Status:** fluxo automático parcial para Amazon; demais plataformas permanecem manuais ou sem contrato técnico.

- Amazon: o sistema consulta `GetItems` pelo ASIN presente na URL. Só persiste o link retornado pela API após conferir HTTPS, domínio Amazon Brasil e Partner Tag exata. A API real está **NÃO TESTADA, EXIGE API**. Elegibilidade/comissão ainda segue as regras da conta e do programa; não existe consulta de aprovação de comissão nesse fluxo.
- Mercado Livre: há tutorial para uso do Gerador de Links/Barra de Afiliados oficial. O OAuth seller do Scallora não gera links afiliados. Inserção automatizada do link gerado no produto ainda não está disponível.
- Shopee: há tutorial de geração/compartilhamento no Portal/App e Link de Conversão oficial. O Scallora não opera o portal nem gera link automaticamente.
- Magalu: não foi verificado endpoint oficial de geração de link afiliado disponível para a conta desta implementação.

Os estados `eligible` e `request_sent` estão modelados, mas só devem ser usados após confirmação real da plataforma. URL comum não é convertida em link de afiliado.

### 9.6 Importação histórica

**Status:** modelo Scallora implementado; parsers nativos de marketplace pendentes.

- Upload CSV/XLSX com prévia e confirmação; limite 10 MB e 2.000 linhas.
- Cada comissão requer `external_id` e moeda `BRL` explicitamente. IDs repetidos dentro do mesmo arquivo são marcados como erro; o mesmo arquivo (usuário/provedor/hash) não cria outra prévia.
- `ltv.Commission` não tem campo moeda; por isso USD/outras moedas são rejeitadas, não convertidas.
- Os layouts nativos de cada marketplace ainda não foram testados com exports reais. O usuário deve normalizar para o modelo Scallora baixável; parser nativo específico está **NÃO TESTADO, EXIGE ARQUIVO REAL**.

### 9.7 Webhooks e atualização automática/tempo real

**Status histórico da Issue 05:** naquela entrega não havia worker agendado nem WebSocket. A Issue 12 adicionou WebSocket autenticado e eventos de invalidação após persistência local; isso atende uma parte de infraestrutura, mas não substitui webhook/stream externo nem comprova atualização de vendas/cliques em tempo real. O requisito `RNF010` continua parcial e exige fonte de eventos e homologação. Para liberar, é necessário contrato de webhook/polling incremental da fonte, worker persistente, autenticação, retry, ordenação e deduplicação.

### 9.8 Fronteira Selenium Magalu e execução remota

**Status:** permanece. Um processo Django hospedado remotamente não controla o Chrome aberto no computador do usuário. O conector seller API não altera essa arquitetura. Solução futura: worker desktop autenticado/filas de tarefas ou host de execução com navegador dedicado. Teste real exige ambiente com Chrome e sessão autorizada.

### 9.9 Preço do coletor Mercado Livre Desktop

**Status:** corrigido no parser local, não homologado visualmente em ambiente real. O coletor lê fração e centavos separados, gera decimal `Decimal` e o adaptador preserva a precisão ao enviar ao Django. Há três testes unitários locais para a transformação de texto/decimal, aprovados nesta preparação. O seletor HTML depende da interface atual do marketplace: **NÃO TESTADO COM AMOSTRAS REAIS, EXIGE SITE/SESSÃO E VERIFICAÇÃO VISUAL**.

### 9.10 Moeda, timezone e política financeira

**Status:** restrição conservadora BRL implementada para importação LTV; política global permanece pendente. O modelo LTV ainda não armazena moeda, por isso a importação bloqueia moeda ausente ou diferente de BRL. Datas sem offset recebem o timezone configurado pelo Django; nenhuma regra canônica de timezone por plataforma ou conversão cambial foi aprovada. Não consolidar valores de moedas diferentes.

### 9.11 Credenciais, atualização e revogação

**Status:** centralização local e criptografia implementadas para campos de token e payload. OAuth específico para Magalu/Mercado Livre e LwA para Amazon foram codificados; credenciais são mascaradas e remoção local limpa tokens. A remoção local **não revoga** o consentimento remotamente. Cada provedor mantém seu próprio mecanismo; revogação remota não foi implementada/testada. Chaves `CREDENTIAL_ENCRYPTION_KEY` precisam ser configuradas fora do repositório. Testes OAuth/refresh reais: **NÃO TESTADOS, EXIGEM API**.

### 9.12 Regra de negócio de validação de idade por CPF

A planilha original contém uma regra para consultar CPF em base da Receita Federal e garantir idade mínima de 18 anos. Essa consulta não foi implementada nesta Issue 05: exige definir base legal, finalidade, minimização/consentimento, fornecedor autorizado, segurança, retenção e tratamento de falhas. Não simular consulta pública ou validar idade por heurística. Registrar como decisão jurídica/produto antes de implementar.

### 9.13 Divergências de elicitação resolvidas documentalmente, mas não corrigidas na fonte

A planilha fonte permanece imutável. O documento `docs/ELICITACAO_REQUISITOS_FONTE_E_DIVERGENCIAS.md` registra: linha funcional `RFXXX` sem ID resolvido; linha “Resposta do sistema” sem ID RNF; uma regra de negócio sem identificador; referências `RF03` e `RF08` no campo de dependência de RF017; totais e percentuais das abas de resumo que não batem claramente com as linhas detalhadas. A decisão sobre IDs e referências cabe a quem controla a especificação (`DEC-01`).

### 9.14 Testes e validação da entrega

- Três testes unitários Python do parser Desktop passaram.
- Testes Django da Central foram adicionados, incluindo criptografia, importação, idempotência, deduplicação de IDs repetidos, OAuth por mock, estados e retomada de checkpoint; **NÃO EXECUTADOS neste ambiente por ausência de Django instalado**.
- `manage.py check`, plano/aplicação de migrations e regressão Django: **NÃO EXECUTADOS** nesta máquina.
- Todas as chamadas externas de OAuth, Amazon GetItems e Magalu Seller Orders: **NÃO TESTADAS, EXIGEM API/credenciais autorizadas**. Shopee API não foi implementada.

### 9.15 Próximas condições para remover os impedimentos

| Impedimento | O que precisa chegar | Como encerrar sem suposição |
|---|---|---|
| Eventos individuais | API/exportação oficial com IDs por evento e timestamps | Contrato por evento + ingestão idempotente + testes reais |
| Atribuição CPA/ROI/LTV | IDs transacionais e regra de atribuição aprovada | Mapeamento explícito em `DataRelationship` + testes anti-duplicidade |
| Comissão/receita consolidada | regra financeira, estados, moeda e chave comum | serviço de leitura e reconciliação com casos comprovados |
| Magalu | app/tenant/escopo seller autorizado e conta de teste | homologar OAuth, resposta/paginação e dados reais |
| Mercado Livre | app e conta autorizada; confirmar escopos disponíveis | homologar OAuth/refresh e manter afiliados manuais se não houver API |
| Amazon | credenciais Creators API ativas, conta/região elegível e ASIN de teste | homologar GetItems/detailPageURL e Partner Tag real |
| Shopee | documentação de API afiliados, escopos e conta de teste | criar conector só após contrato e homologação; até lá, tutorial manual |
| Histórico nativo | exportações oficiais reais por marketplace | parsers versionados com prévia e amostras de regressão |
| Tempo real | contrato webhook/eventos ou polling incremental autorizado | worker persistente, segurança, retry e teste de carga |
| Selenium/Chrome local | decisão sobre worker e máquina de execução | protocolo autenticado entre desktop e servidor |
| Moeda/timezone | regra de negócio aprovada e campos de moeda/tz | migrations, conversão auditável e testes financeiros |
| CPF/idade | parecer de privacidade/base legal e fornecedor autorizado | fluxo seguro e auditado, sem persistir CPF sem necessidade |

**Princípio de encerramento:** impedimento só muda para resolvido depois de evidência real, teste automatizado/operacional e documentação. “API codificada”, “token recebido” ou “mock aprovado” não equivalem a conector homologado.


## 10. Atualização pós-Commit 06 — métricas, fórmulas e semântica financeira

### 10.1 O que foi implementado no código

- `core.metrics` centraliza razões/percentuais/ROI e arredondamento Decimal `ROUND_HALF_UP`.
- `core.analytics.build_metrics_snapshot` consolida leituras da CPA, ROI, LTV e catálogo, mantendo cada origem separada. A Home consome essa fachada.
- CPC, CPA, CTR (com cobertura total de impressões), conversões por clique, cliques totais, gasto de anúncios CPA, investimento do ROI, resultado/ROI do ROI Manager, LTV atribuído, links ativos e métricas de venda/ticket condicionalmente identificadas são expostos com status e fórmula.
- Home e dashboards de domínio distinguem ausência de linhas de origem de zero observado. CPA usa `record_count`; ROI expõe `profit_status`/`roi_status` e não apresenta resultado operacional como completo sem comissão aprovada e despesa; LTV não exibe média sem aquisição e comissão aprovada atribuída. Relatórios e análise LTV seguem a mesma regra.
- Filtros são específicos por domínio. CPA: data/plataforma/canal; ROI: data/marketplace/campanha/produto/nicho; LTV: marketplace/campanha/produto/canal/nicho.
- Fórmulas repetidas em CPA, ROI e LTV passaram a usar helpers comuns para percentuais/razões. A API CPA mantém a chave legada `conversion_rate_percent` por compatibilidade e inclui a chave descritiva `click_to_conversion_rate_percent`; ambas são conversões por clique, não por visitante.

### 10.2 Impedimentos que permanecem

| Ponto | Estado após Issue 06 | Condição de encerramento |
|---|---|---|
| Checkout / visitantes | **Não implementado; exige fonte de evento**. Os modelos só têm cliques/conversões agregados CPA e aquisições LTV; não existe evento universal de checkout/visitante | API/exportação com IDs estáveis e timestamps, definição de identidade e retenção; então implementar ingestão e testes |
| Taxa de reembolso | **Não implementada; exige decisão de regra**. A planilha não define taxa por quantidade ou por valor | Aprovar numerador/denominador, statuses, janela e tratamento de reembolso parcial em DEC-02 |
| Lucro líquido consolidado | **Não implementado; exige decisão de produto/financeiro**. O ROI Manager mantém comissão aprovada − despesas; isso não abrange necessariamente mídia, custos operacionais, estorno ou receita bruta | Aprovar composição, período, origem e regra de atribuição em DEC-02 |
| Moedas | **BRL-only nos fluxos atuais; multi-moeda não implementada** | Adicionar `currency` aos registros necessários, definir moeda-base, fonte/instante de câmbio e testes |
| Timezone por usuário | **Não aplicado aos agregadores**. CPA/ROI usam datas e LTV timestamps sob timezone ativa do Django; perfil possui preferência separada | Definir conversão de datas e usar timezone de perfil com testes de borda DST/período |
| Atribuição CPA/ROI/LTV | **Não implementada por inferência**. Fachada mantém domínios separados | ID transacional comum + regra formal + vínculo auditável; sem correspondência por valor/data/nome |
| Produto/nicho unificado | **Parcial por domínio**. Filtros existem, mas as categorias pertencem a tabelas distintas | Chave de taxonomia/mapeamento aprovada; não unir strings por semelhança |
| Benchmark de filtros | **Não testado, exige ambiente de carga**. As somas são agregadas no banco, mas não há prova do alvo de 2 segundos | Massa representativa, hardware/carga e métricas de latência/erro |

### 10.3 Validação desta entrega

Os testes de fórmula e integração de snapshot foram adicionados, inclusive denominador zero, fontes vazias, cobertura de impressões, IDs homogêneos, filtros de nicho e ausência de entradas financeiras. Testes de regressão de tela também cobrem ausência versus zero observado em CPA/ROI/LTV e LTV sem comissão atribuída. Os arquivos Python alterados passaram pela compilação sintática. A suíte Django, `manage.py check`, `makemigrations --check --dry-run` e benchmarks **NÃO EXECUTADOS neste ambiente porque Django não está instalado**. Não são testes de API; não há endpoint externo necessário para validar o helper matemático, mas os dados reais e as regras financeiras ainda precisam da validação do projeto.

`DEC-02` permanece aberta. A Issue 06 está implementada parcialmente e não deve ser marcada como concluída/homologada até validar a suíte e obter a decisão financeira. Consulte `docs/TESTES.md` seção 13 e `docs/BIBLIA_RECONSTRUCAO.md` seção 24.


## 11. Atualização pós-Issue 07 — Visão Panorâmica e filtros

| Impedimento | Tratamento nesta entrega | Estado / condição de encerramento |
|---|---|---|
| CPA não tem nicho | Ao selecionar nicho, métricas e cliques CPA são `insufficient_data`; não exibe valor irrestrito | Resolvido no escopo da Home; requer dimensão comprovada para oferecer CPA por nicho |
| Taxonomia de nicho separada entre catálogo, ROI e LTV | O mesmo texto de rótulo filtra cada domínio localmente; nenhum vínculo é criado | Parcial; taxonomia canônica exigiria mapeamento formal e chaves |
| Comissão/despesa sem produto no filtro de nicho | O serviço detecta registros não classificáveis e bloqueia o subtotal como `insufficient_data` | Tratado para ROI/LTV; ainda precisa de teste Django executado |
| Data do produto versus data do link | Produtos usam `Produto.criado_em`; links usam `Afiliado.data_criacao`; ofertas usam `Oferta.criada_em` | Corrigido no contexto Home; status do link é o estado atual, sem histórico de estados |
| Comparação vendas/cliques | Gráfico mantém séries ROI/CPA separadas e identifica ausência/insuficiência | Parcial: sem atribuição, nem unidades vendidas |
| Produto mais rentável | Ranking só é mostrado com FK direta para comissão e despesa por produto | Parcial; é resultado operacional ROI, não lucro líquido global; depende de `DEC-02` |
| Taxa de conversão por visitante | Card informa indisponibilidade | Não implementável sem eventos/visitantes identificados e regra de identidade |
| Filtro global entre todas as telas RF007 | Home tem filtro GET compartilhado entre seus componentes compatíveis | Parcial; estado não persiste/propaga a `ads_manager:insights`, ROI Products e LTV Products |
| RF004 notificações | Na Issue 07 não foi criado alerta temporário para simular a Central; central persistente foi implementada na Issue 08 | Implementação adicionada; homologação Django/SMTP permanece pendente (ver seção 12) |
| RNF008 2 segundos | Consultas agrupadas no banco; sem benchmark | Não testado, exige cenário de carga e `DEC-05` |
| RNF010 em tempo real | Sem WebSocket nesta Issue | Não implementado; Issue 12 requer eventos, infraestrutura e autorização |

**Validação:** `core.test_dashboard` foi adicionado, mas não executado porque Django não está instalado no ambiente. Sintaxe estática não prova o comportamento de views/templates/ORM. Não houve migration.

## 12. Atualização pós-Issue 08 — Alertas, notificações e entrega de e-mail

| Ponto | Solução incorporada | Estado / condição de encerramento |
|---|---|---|
| RF004 — falha de conexão externa | Usa `IntegrationSyncRun.finish()` para failed/success, exceto `history_import` local, e instrumentação Meta Ads; agrupa por conexão/conta até recuperação | Implementação local adicionada; não monitora sem execução; homologar com APIs reais e testes Django |
| RF014 — regra de prejuízo | Estado mensal com transição positiva → negativa sobre `comissões aprovadas - despesas do ROI Manager` | Regra operacional explícita; `DEC-02` continua pendente para lucro líquido global; worker precisa observar os estados em cadência programada |
| RF015 — alcance de meta | Alinha aviso à condição verde: retorno cobre despesas e alcança `meta_retorno_mensal` | Implementado no serviço; teste de não falso positivo adicionado, ainda não executado em Django |
| RF016 — limite de e-mail | Outbox persistente, cota por usuário, janela móvel de 7×24h, reserva transacional e retry progressivo | Escolha conservadora pendente de confirmação em DEC-06; SMTP real **NÃO TESTADO, EXIGE SMTP configurado** |
| Entrega de e-mail sem usuário ativo | Comando `process_notification_email_outbox` executável por Agendador de Tarefas/cron | Exige configurar SMTP e agendar o worker; comando não inicia sozinho no web worker |
| Avaliação financeira sem visitas à Home | Comando `evaluate_financial_notifications` processa usuários existentes | Exige agendamento; frequência operacional ainda não é requisito normativo |
| Migration da Central | Migration nova e aditiva, dependências declaradas, sem editar histórico | Grafo estático sem ciclo; comandos Django **NÃO EXECUTADOS** porque Django não está instalado. Executar `makemigrations --check`, `migrate --plan` e `migrate` em ambiente com requirements |
| Concorrência da cota | `UPDATE` condicional atômico, token de reserva, transação e lease persistente; `select_for_update` é adicional onde o banco oferece lock de linha | Validar no banco de produção; SQLite serializa gravações, mas teste local não substitui homologação concorrente no banco de produção |
| Exactly-once SMTP | Lease/retry evita corrida normal e duplicidade concorrente; não existe idempotência universal do SMTP | Resta janela rara de duplicidade se processo cair após aceite SMTP e antes de persistir estado; não prometer exactly-once |

**Estado de homologação da Issue 08:** 15 testes Django adicionados, não executados; ver `docs/TESTES.md`. `manage.py check`, `makemigrations --check --dry-run`, `migrate --plan`, `migrate`, SMTP real e APIs reais permanecem não testados.

## 13. Atualização pós-Issue 09 — catálogo avançado e ajuda contextual

| Impedimento | Tratamento nesta Issue | Estado / condição para encerramento |
|---|---|---|
| RF013 sem tela única | `/avancado/` reúne os 12 itens requeridos e utiliza a fachada central de métricas | Implementado; renderização Django ainda não executada |
| Checkout e visitantes individuais | Fórmulas originais permanecem explicadas, mas valores ficam `insufficient_data` | **Não testado, exige fonte/API** com eventos individuais e identidade/consentimento definidos |
| Quantidade de produtos vendidos | Não converte pedidos identificados em unidades | **Não implementado, exige quantidade de itens por pedido** na fonte externa/importador |
| Lucro líquido global | Campo separado `net_profit` fica indisponível; resultado operacional ROI não é renomeado | **Bloqueado por DEC-02** |
| Taxa de reembolso | Não calcula taxa por quantidade nem por valor | **Bloqueado por decisão de regra de negócio**; definir parcial, cancelado, estorno, janela e denominador |
| Ajuda contextual | Include `core/_metric_help.html` aplicado aos 12 cards e painéis principais | Parcial; revisar formulários, tabelas e demais telas antes de fechar RNF002 |
| Filtros globais | Usa `parse_dashboard_filters`, com dimensões compatíveis por domínio | Implementado nesta página; não significa que todas as telas independentes guardem filtros globais compartilhados |
| Migrations | Sem alteração de modelos/migrations | Nenhuma migration nova esperada; comandos Django continuam **NÃO EXECUTADOS** nesta preparação |

`DEC-02` não é resolvida pela apresentação de um card indisponível. A fonte original XLSX permanece preservada sem alteração.


## 14. Atualização pós-Issue 10 — Relatórios PDF (RF018/RNF017)

| Ponto | Solução incorporada | Estado / condição de encerramento |
|---|---|---|
| Seleção individual de métricas | Formulário Avançado deriva as opções de `ADVANCED_METRIC_CATALOG`; chaves arbitrárias e seleção vazia são rejeitadas | Implementação adicionada; suíte Django pendente |
| Consistência de valores | PDF chama a mesma fachada `build_metrics_snapshot` e o catálogo usado pela tela | Contrato implementado; teste Django ainda não executado; conferir regressão com fontes atualizadas |
| Acesso ao PDF | Armazenamento sem sobreposição com `MEDIA_ROOT`/`STATIC_ROOT`, storage sem URL e download filtrado pelo proprietário | Implementação local; homologar permissões do volume, proxy, backup e teste multiusuário em produção |
| Processamento pesado | Estado persistente e comando `process_pdf_reports`; geração inline é padrão, fila pode ser drenada por agendador | Worker/scheduler e volume persistente precisam ser configurados; sem Celery/Redis na arquitetura atual |
| RNF017 — até 30 segundos | Renderizador ReportLab e relatório de smoke test adicionados | **Não testado, exige benchmark**. Definir `DEC-05`: massa, usuário, relatório, ambiente, concorrência, warm/cold cache e limite de latência |
| Retenção/expurgo dos PDFs | Nenhuma política foi definida na planilha | Decisão de produto/privacidade pendente; não apagar arquivos automaticamente nem prometer prazo de retenção |

**Migration:** `reports.0001_initial` é aditiva e cria apenas `reports.PDFReport`. `makemigrations --check`, `migrate --plan` e `migrate` **NÃO EXECUTADOS**, pois Django não está instalado nesta preparação.


## 15. Atualização pós-Issue 11 — catálogo, afiliação e recomendações

| Impedimento | Solução incluída | Estado / condição para encerramento |
|---|---|---|
| Descrição de produto não era persistida por todos os coletores | Campo opcional `Produto.descricao`; Desktop e Magalu persistem quando recebido | Implementação local; validar payloads reais e não supor que todas as origens fornecem descrição |
| `vendas_count` usava default `0`, sem prova de vendas zero | Campo passa a nullable; migration converte zeros legados para `NULL`; ingestão preserva 0 explicitamente recebido | Implementação adicionada; homologar data migration em cópia do banco e confirmar origens que realmente informam vendas |
| “Lucro com venda” não tem semântica/fonte aprovada no catálogo | Exibir comissão potencial por venda, rotulada como estimada/informada; não renomear para lucro | **Pendente**: requer custo, comissão efetiva, estorno/reembolso e regra de lucro por venda; não substituir `DEC-02` |
| Produtos “em alta” não têm API/popularidade comprovada | Recomendações sobre catálogo próprio, com justificativa e pesos versionados | **Parcial**: fonte não define algoritmo ou pesos; `DEC-06` requer aprovação dos pesos e fonte externa caso “em alta” signifique tendência geral de mercado |
| Perfil e produtos afiliados precisam influenciar o ranking | Nicho, plataformas, metas e categorias/marketplaces com afiliação ativa entram no score | Heurística local implementada; ponderação não aprovada pelo documento de requisitos; avaliar com usuários em homologação |
| Excluir usuário já afiliado sem retirar produto do catálogo | Qualquer `link_afiliado` não vazio impede recomendação; catálogo apresenta estados ativo/revisão | Implementação; links antigos/inválidos precisam revisão de estado, não apagar sem decisão |
| Link automático universal entre marketplaces | Amazon usa fluxo oficial previamente implementado; demais plataformas permanecem manuais | `DEC-04` continua aberto; Amazon real **NÃO TESTADA, EXIGE API**; não criar link por concatenação de URL |
| Produto mais rentável e conversão por visitante (RF006) | Issue 11 não tenta simular esse ranking; mantém lacuna separada | **Pendente**: exige eventos de visitantes/conversões e lucro líquido por produto; `DEC-02` e `RF006` permanecem |
| Catálogo pode exceder limite de exibição | Paginação de 24 itens e contagem filtrada | Implementação local; testar a view/ORM com Django |
| Cache poderia conservar recomendação obsoleta após novo link/histórico | Assinatura inclui perfil, catálogo, histórico e vínculos afiliados; versão do algoritmo | Implementação estática; suíte Django pendente |

**Migration:** `core.0014_issue11_product_catalog_personalization` adiciona descrição e campos do ranking, altera `vendas_count` para nullable e faz backfill reversível de zero legado para `NULL`. A revisão do grafo/modelo foi estática. Django não está instalado nesta preparação: `check`, `makemigrations --check`, `migrate --plan`, `migrate` e testes estão **NÃO EXECUTADOS**. Antes do deploy, fazer backup e homologar em cópia do banco.

**Decisões que seguem abertas:** `DEC-01` (ID RFXXX e referência RF017), `DEC-02` (lucro líquido), `DEC-04` (capacidade oficial de afiliado por provedor) e `DEC-06` (pesos e significado/fonte de produto “em alta”). A planilha fonte não foi alterada.


## Atualização Issue 12 — situação dos impedimentos após configuração multi-conta

| Tema | Situação atual | Próxima evidência necessária |
|---|---|---|
| Credenciais marketplace antes só no `.env` | RESOLVIDO no fluxo web para Amazon, ML, Magalu e Shopee: campos por usuário/conta, cifragem e persistência. `.env` continua como fallback/chave mestra | Testes Django e validação com contas reais |
| Múltiplas contas e mistura de segredos | RESOLVIDO para conexão Amazon por operação: seleção aleatória entre contas conectadas/ativas; mesma conta para token, Partner Tag, chamada, ação e proveniência. OAuth ML/Magalu usa `connection_id` exato | Duas contas Amazon reais e chamadas de API; distribuição/eligibilidade dependem do programa |
| Shopee Affiliate API | NÃO RESOLVIDO: formulário guarda os dados fornecidos, sem conector técnico | Contrato oficial da API/escopos e credenciais/app habilitados do usuário; implementação e testes de assinatura/payload após obter documentação |
| Meta múltiplos aplicativos | Parcial: múltiplos registros por usuário e token vinculado à aplicação; mesma identidade Meta do mesmo usuário continua atualizada sob constraint existente | Se precisar manter a mesma identidade simultaneamente em apps diferentes, decidir chave de unicidade e fluxo UI |
| OAuth/marketplace real | NÃO TESTADO, EXIGE API/credenciais e redirect URIs aprovadas | OAuth com contas de homologação de ML/Magalu/Meta e Creators API Amazon |
| Inicialização limpa Windows | `.bat` de bootstrap criado; força SQLite local para não migrar banco remoto por acidente | Executar em Windows limpo com Python e acesso a pacotes |
| Migrations | Grafo estático sem dependências ausentes/ciclos; migrations antigas preservadas | `manage.py check`, `makemigrations --check`, `migrate --plan` e `migrate` em ambiente Django real |
| Carga, browser, TLS, uptime e restore | Não homologados | `DEC-05`, ambiente de referência, Nginx/Redis, matriz de browsers, teste de carga e restore de backup |

O inicializador `INICIAR_SCALLORA.bat` não substitui validação externa ou homologação de produção. As chaves geradas no `.env` precisam ser mantidas e incluídas em backup seguro; não as regenerar depois de cadastrar credenciais.
