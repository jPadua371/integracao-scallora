# Elicitação de requisitos — leitura da fonte original e divergências

**Fonte primária preservada em:** `docs/fontes/Analise_de_Requisitos_AffiliMetrics_original.xlsx`  
**Nome original na biblioteca:** `Analise_de_Requisitos_AffiliMetrics (2).xlsx`  
**SHA-256 da cópia analisada:** `bbe6e6ecf0283d81c63d52acf4e889e1bb15c3bd4ad6e04849bd5875254bae54`  
**Revisão realizada:** 27/11/2026  
**Uso:** rastreabilidade entre requisito original, roadmap, implementação e testes. Este documento não substitui a planilha fonte.

## 1. Limites e regra de preservação

A planilha foi localizada na biblioteca de arquivos, embora não estivesse dentro do ZIP do Commit 4. Ela foi copiada sem alteração para `docs/fontes/` para que as próximas revisões tenham acesso à mesma fonte. Foram lidas as cinco abas: **Visão Geral & Métricas**, **Requisitos Funcionais**, **Requisitos Não Funcionais**, **Stakeholders** e **Regra de negocio**.

O texto/objetivo abaixo resume cada linha da planilha, sem transformar lacunas em requisitos novos. IDs ausentes, referências cruzadas suspeitas e contagens divergentes são registrados como pendências. Não renumerar RF/RNF nem atribuir IDs a regras de negócio por inferência.

## 2. Requisitos funcionais existentes na fonte

| ID na planilha | Nome/objetivo registrado | Observação de rastreabilidade |
|---|---|---|
| RF001 | Cadastro com nome, e-mail, senha, nascimento, telefone, país, estado e cidade | Classificação `Importante` |
| RF002 | Login por e-mail/senha; TOTP no primeiro login naquela máquina; opção de lembrar credenciais | Classificação `Importante`; relaciona-se à Issue 01/02 |
| RF003 | Edição de nome, foto, e-mail, senha, telefone, metas, preferências e exclusão da conta | Sem classificação preenchida |
| RF004 | Notificações na Visão panorâmica para prejuízo, meta alcançada e falha de conexão externa | Sem classificação preenchida; falha externa deve vir de execução registrada |
| RF005 | Gráfico comparativo de volume de vendas e total de cliques, filtrável por nicho/plataforma | Classificação `Importante`; exige distinguir vendas e cliques agregados de eventos individuais |
| RF006 | Melhor produto por rentabilidade, com nome, foto, preço, plataforma e conversão = conversões / visitantes × 100 | Classificação `Importante`; definição de visitantes/eventos depende da fonte |
| RF007 | Filtros globais por data, plataforma e nicho nas telas Visão panorâmica, Métricas e Produtos | Classificação `Importante` |
| RF008 | Termômetro financeiro com custo, meta e lucro | Classificação `Importante`; semântica de lucro e investimento está pendente na Issue 06 |
| RF009 | Dados gerais: faturamento bruto, quantidade vendida, lucro líquido, links ativos e taxa de conversão | Sem classificação preenchida |
| RF010 | Formulário pós-cadastro com investimento e retorno mensal esperados, plataforma e nicho | Sem classificação preenchida; Issue 03 |
| RF011 | Modal pós-metas pergunta experiência e direciona a tutorial em vídeo correspondente | Sem classificação preenchida; URLs precisam ser configuradas por administrador |
| RF012 | Usuário informa API do marketplace para transferir dados antigos; tutorial específico para cada loja | Sem classificação preenchida; Issue 05. Exige autenticação/escopo por provedor e formatos históricos |
| RF013 | Tela Avançado com ROI, checkout, conversão, investimento, produtos vendidos, lucro líquido, faturamento bruto, links ativos, CPC, CPA, cliques e reembolso; explicar termos/siglas | Sem classificação preenchida; parte depende de definições e dados disponíveis |
| RF014 | Alerta de prejuízo quando, após período lucrativo, o investimento supera o retorno | Sem classificação preenchida; regra temporal/financeira requer definição |
| RF015 | Alerta de meta alcançada quando termômetro atinge a meta mensal | Sem classificação preenchida; depende da semântica do termômetro |
| RF016 | Enviar alerta de prejuízo por e-mail, no máximo um a cada sete dias corridos | Sem classificação preenchida |
| RF017 | Afiliação imediata a partir da tela Produtos, com geração automática do link de afiliado | Classificação `Importante`; célula de pendências contém literalmente `RF03, RF08` (sem zeros à esquerda). Confirmar a intenção dessas referências; não corrigir silenciosamente |
| RFXXX | Exibir produtos com imagem/descrição, preço, lucro com venda, marketplace e vendas | Identificador provisório, sem ID oficial. Continua pendente de `DEC-01`; não assumir que seja RF020 |
| RF018 | Gerar PDF da tela Avançado com seleção individual de métricas e período dia/semana/mês/ano | Sem classificação preenchida |
| RF019 | Recomendar produtos em alta segundo metas/preferências e excluir produtos aos quais o usuário já é afiliado | Sem classificação preenchida |

### 2.1 Relação da Issue 05 com a fonte

- **RF012:** a Central de Integrações, tutoriais por plataforma, conexões específicas e importação histórica padronizada são o escopo direto desta Issue. A importação genérica Scallora não equivale a reconhecer todos os layouts nativos de exportação; estes exigem amostras oficiais por provedor.
- **RF017:** a ação automática implementada nesta entrega é limitada a Amazon Associates / Creators API para produtos cujo ASIN possa ser identificado e cuja API retorne `detailPageURL` com o Partner Tag exato. Não representa suporte universal nem confirmação de elegibilidade para comissão. Mercado Livre e Shopee possuem instruções para geração manual nos portais oficiais; Magalu não possui fluxo automático validado nesta entrega. A gravação automática de links externos de Mercado Livre/Shopee não foi implementada.
- RF005/RF006/RF007/RF008/RF009/RF013 não são concluídos por esta Issue: os registros importados/sincronizados ainda não significam que a plataforma forneça eventos individuais ou que as fórmulas financeiras estejam aprovadas. Permanecem no escopo das Issues 06/07 e decisões associadas.



### 2.2 Relação da Issue 06 com a fonte original

A Issue 06 implementa a camada de fórmulas a partir dos campos realmente existentes, sem alterar a planilha fonte:

| Requisito / regra fonte | Implementação atual | Lacuna que permanece |
|---|---|---|
| RF005 — comparação de vendas e cliques | Serviço central expõe cliques agregados CPA e vendas identificadas no ROI quando há ID e `sale_value` suficientes | Não há evento individual ou fonte comum para comparar/atribuir cliques e vendas entre domínios; gráfico comparativo pertence à Issue 07 |
| RF006 — produto mais rentável/conversão `conversões ÷ visitantes × 100` | Fórmula registrada; conversões por clique é nomeada como auxiliar e separada | Não há visitantes individuais; cálculo por visitante e classificação do produto mais rentável não são fabricados nesta Issue |
| RF008 — custo/meta/lucro no termômetro | Investimento e resultado operacional do ROI Manager são expostos em escopo local | Termômetro e cor são Issue 07; lucro líquido global aguarda DEC-02 |
| RF009 — faturamento bruto, quantidade vendida, lucro, links, conversão | Links ativos, vendas identificadas, valor de venda informado e resultado ROI local são expostos quando há cobertura | Sem pedido/ID/valor completo o faturamento e quantidade ficam insuficientes; conversão por visitante indisponível |
| RF013 — ROI, checkout, conversão, investimento, vendidos, lucro, faturamento, links, CPC/CPA, cliques e reembolso | Fachada central lista fontes/fórmulas/status; CPC, CPA, cliques, investimento, links e subconjunto de vendas são calculados | Checkout e visitantes não existem como eventos; reembolso não tem fórmula aprovada; lucro líquido global aguarda DEC-02; tela Avançado é Issue 09 |
| Regra de negócio sem ID — checkout = checkouts/cliques × 100 | Fórmula preservada no catálogo | Sem entidade/evento de checkout; `insufficient_data` |
| Regra de negócio sem ID — conversão = conversões/visitantes × 100 | Fórmula preservada no catálogo | Sem visitante individual; não usar clique como substituto; `insufficient_data` |
| Regra de negócio sem ID — ROI = lucro líquido/investimento × 100 | ROI Manager mantém cálculo operacional local com Decimal | A definição do lucro líquido global e sua composição não foi aprovada; `DEC-02` |

A fachada `core.analytics.build_metrics_snapshot` conserva três escopos: CPA (últimos 30 dias por padrão, filtros de data/plataforma/canal), ROI (histórico completo por padrão, filtros de data/marketplace/campanha/produto/nicho) e LTV (histórico completo por padrão, filtros dimensionais). Isso não é um filtro universal, porque as chaves/taxonomias dos módulos não são equivalentes.

Todos os resultados têm estado explícito: `available`, `no_data`, `undefined` ou `insufficient_data`. Os valores sem cobertura não viram zero. O cálculo em BRL não significa que o modelo seja multi-moeda; o fuso de métricas usa a timezone ativa do Django e ainda não aplica `PerfilUsuario.timezone`.

## 3. Requisitos não funcionais na fonte

| ID na planilha | Nome/objetivo registrado | Situação/observação |
|---|---|---|
| RNF001 | Cores predominantemente azul/verde; usuário escolhe fundo claro/escuro em todas as telas | Requisito visual global |
| RNF002 | Linguagem simples e explicação de termos técnicos | Abrange tooltips/ajuda em todas as telas |
| RNF003 | 2FA TOTP conforme RFC 6238, QR Code interoperável | Implementação nas Issues 02; runtime deve ser testado |
| RNF004 | Armazenar senha usando bcrypt | A confirmação depende da configuração efetiva do hasher |
| RNF005 | Senha mínima 8 caracteres, um número e um especial | Regra de validação |
| RNF006 | Bloqueio de 10 minutos após cinco credenciais erradas; liberação por e-mail | Implementação nas Issues 02; exige teste SMTP/ambiente |
| RNF007 | Cadastro e/ou autenticação em até 3 segundos | Meta de desempenho; não há benchmark anexado |
| RNF008 | Aplicar filtros em até 2 segundos | Meta de desempenho; requer cenário e massa de teste |
| RNF009 | Somente o termômetro usa vermelho/amarelo/verde para capital investido, lucro e meta superada | Texto reproduzido sem redefinir as faixas |
| RNF010 | Quantidade de vendas, cliques e retorno bruto em tempo real por WebSocket | Não é atendido pela sincronização manual/polling da Issue 05; requer eventos/fontes e infraestrutura realtime |
| RNF011 | **Não consta na planilha.** Há uma linha sem ID com o título `Resposta do sistema`, exigindo carregamento de toda e qualquer página em até 3 segundos | Não atribuir `RNF011` sem confirmação formal |
| RNF012 | HTTPS para todas as comunicações, TLS 1.3 mínimo e redirecionamento HTTP→HTTPS | Requer configuração e verificação do proxy/deploy |
| RNF013 | Disponibilidade mensal mínima de 98%, excluída manutenção programada | Exige monitoramento/SLA operacional |
| RNF014 | Suportar pelo menos 1.000 usuários simultâneos sem degradação/indisponibilidade | Exige teste de carga com cenário aprovado |
| RNF015 | Compatibilidade com as duas últimas versões principais de Chrome, Firefox, Edge, Opera e Safari | Exige matriz de navegador/QA |
| RNF016 | Layout responsivo desde 280 px | Exige testes de viewport real |
| RNF017 | PDF da tela Avançado em até 30 segundos | Exige benchmark com relatório e volume definidos |

## 4. Stakeholders identificados

| Nome na planilha | Papel | Interesse/descrição registrada |
|---|---|---|
| Afiliadores | Usuários principais | Gerir links, acompanhar comissões, vendas e analisar métricas de conversão e ROI |
| Administrador do Sistema | Gestão/operação | Gestão global, suporte técnico, controle de acesso e monitoramento de métricas |
| Plataformas de Afiliados | Integração futura | Fornecer dados de vendas, produtos e comissões via APIs ou Webhooks |

## 5. Regras de negócio sem ID

A aba `Regra de negocio` contém seis linhas descritivas, todas com a coluna `ID` vazia:

1. Produto mais rentável é o que possui maior lucro líquido total no período selecionado.
2. Consultar CPF na base da Receita Federal para garantir que o usuário tenha pelo menos 18 anos.
3. Cada elemento de interface/métrica/indicador com terminologia técnica (ROI, LTV, Checkout, Conversion Rate, Ticket Médio etc.) deve exibir ícone de ajuda.
4. Taxa de checkout = checkouts ÷ cliques × 100.
5. Taxa de conversão = conversões ÷ visitantes × 100.
6. ROI = lucro líquido ÷ investimento × 100.

Essas regras não foram numeradas nesta revisão. A consulta de CPF não é implementada nesta Issue: requer fundamento jurídico, finalidade/necessidade, serviço autorizado, proteção dos dados e revisão de privacidade antes de qualquer integração com terceiro. As fórmulas serão tratadas pela Issue 06, que também precisa definir dados ausentes, denominador zero, moeda, arredondamento e composição do lucro líquido.

## 6. Divergências internas da planilha

| Ponto | O que a planilha apresenta | Tratamento adotado |
|---|---|---|
| Total de RF | Resumo declara 19; a aba detalhada contém 19 IDs numerados (RF001–RF019) **mais** uma linha provisória RFXXX | Manter RFXXX em aberto; não renumerar nem declarar total corrigido sem aprovação |
| Classificação dos RF | 7 `Importante`, 0 `Moderado`, 0 `Desejável`; percentual é exibido como `1` para importante e `1` no total | Registrar os números de linhas classificadas; não interpretar `1` como 1% nem reformatar a fonte |
| Total de RNF | Resumo declara 5; a aba detalhada contém 16 IDs RNF001–RNF010 e RNF012–RNF017, além de uma linha sem ID | Não alterar total e não inventar RNF011 |
| RNF sem ID | Linha `Resposta do sistema` exige todas as páginas em até 3 segundos | Manter como requisito não identificado, aguardando decisão |
| Regras de negócio | Seis regras/fórmulas sem identificador preenchido | Citar por nome/descrição; não criar RNF/RN/DEC automaticamente |
| Dependências RF017 | Campo `PENDÊNCIAS` registra `RF03, RF08` | Preservar texto e solicitar confirmação da referência exata |
| RFXXX | Descrição da tela Produtos sem código formal | Manter placeholder até decisão de produto/documento fonte |

## 7. Decisões e próximos passos de rastreabilidade

| Decisão | Pendência | Dono recomendado |
|---|---|---|
| DEC-01 | Confirmar identidade de RFXXX, linha RNF sem ID, totais do resumo e referências RF03/RF08 de RF017 | Responsável pelo documento de requisitos / produto |
| DEC-02 | Aprovar composição de lucro líquido, moeda-base, comissão vs. venda, estorno/reembolso, investimento e atribuição | Produto + financeiro |
| DEC-04 | Confirmar capacidades efetivas de afiliação e APIs por marketplace/conta/região | Responsável pelas contas de afiliado e integrações |
| DEC-05 | Definir massa, hardware, topologia, concorrência e métrica para RNF de desempenho/carga | Engenharia/infra |
| RNF010 | Definir fontes/eventos, latência, WebSocket, autenticação e retenção | Engenharia + plataformas |
| Regra CPF | Definir base legal, minimização, provedor autorizado e retenção | Jurídico/privacidade + produto |

A rastreabilidade requisito → issue → código → teste foi atualizada no `docs/ROADMAP_ISSUES_COMMITS.md` e `docs/TESTES.md`. Para as funcionalidades desta entrega, consulte a seção 23 da Bíblia e `docs/MODELO_CANONICO_DADOS.md`. A presença de um teste automatizado com mock não é prova de homologação com API real.


## 8. Rastreabilidade da Issue 07 — Visão Panorâmica

A fonte original mapeia os itens abaixo (descrições preservadas nas tabelas anteriores):

| ID / regra da fonte | Tratamento na Issue 07 | Estado |
|---|---|---|
| RF004 | Notificações de prejuízo, meta e falha de conexão; motor persistente permaneceu fora da Issue 07 e foi entregue na Issue 08 | Não implementado durante a Issue 07; implementação adicionada em 28/11/2026, homologação pendente (ver seção 2.3) |
| RF005 | Gráfico de vendas identificadas (ROI) versus cliques agregados (CPA), sem atribuição | Parcial: duas fontes separadas |
| RF006 | Ranking de produto com resultado operacional ROI, nome, marketplace, foto/preço apenas com URL exata; conversão por visitante não existe | Parcial; não é o ranking global de lucro líquido da regra de negócio |
| RF007 | Filtros por data/plataforma/nicho na Home, aplicados por dimensão real e ownership | Parcial: não há estado global propagado ainda às telas independentes Métricas/Produtos |
| RF008 | Termômetro mensal com custo, retorno/meta e resultado do ROI Manager | Parcial: resultado operacional local; DEC-02 pendente |
| RF009 | Faturamento e vendas identificadas apenas quando ID e valor cobrem todos os registros; links ativos por data do link; sem unidades vendidas, lucro global ou conversão visitante | Parcial |
| Regra de negócio sem ID — produto mais rentável pelo maior lucro líquido total | Não é declarada atendida: ranking atual usa comissão aprovada menos despesas vinculadas no ROI; requer DEC-02 | Pendente |
| RNF008 | Alvo de filtros até 2 segundos | Não aferido; requer cenário e benchmark (`DEC-05`) |
| RNF009 | Vermelho/amarelo/verde no termômetro | Implementado para a semântica local descrita na Issue 07; ainda não homologado visualmente em todos navegadores |
| RNF010 | Vendas, cliques e retorno bruto em tempo real via WebSocket | Não faz parte da Issue 07; Issue 12 |

O texto da planilha permanece imutável. O dashboard não converte registros CPA em vendas, nem assume que contagem de comissões equivale a unidades de produto vendidas.

### 2.3 Relação da Issue 08 com RF004/RF014/RF015/RF016 (28/11/2026)

| Requisito literal da fonte | Implementação adicionada | Limite/validação pendente |
|---|---|---|
| RF004 — notificações na Visão panorâmica para prejuízo, meta e falha de conexão externa | Prévia na Home e Central `/notificacoes/`; alertas persistentes e histórico. Falhas API de `IntegrationSyncRun` e sincronização Meta Ads instrumentada | Não é monitoramento contínuo; somente operações observadas. Testes Django pendentes |
| RF014 — após período lucrativo, investimento supera retorno | Estado mensal detecta `profitable` → `loss`, com `comissões aprovadas - despesas ROI`; só alerta se ambos estados forem observados no mesmo mês | Primeiro snapshot negativo não alerta; cobertura incompleta não muda estado. Resultado operacional, não lucro líquido consolidado (DEC-02) |
| RF015 — termômetro atinge meta mensal definida pelo usuário | `PerfilUsuario.meta_retorno_mensal`; alerta só quando retorno >= despesas **e** retorno >= meta, reproduzindo a condição verde do termômetro | Um alerta por mês; interpretação da recorrência permanece documentada em DEC-06 |
| RF016 — alerta de prejuízo por e-mail, no máximo um a cada sete dias corridos | Outbox persistente; somente `financial_loss`; reserva/lease e retry; falha SMTP mantém notificação | Implementado como limite global por usuário numa janela móvel de 7×24h, interpretação conservadora ainda pendente de confirmação em DEC-06; SMTP real não testado |

O e-mail não é enviado para meta alcançada nem falha de conexão. A decisão sobre o limite (global, por usuário ou por tipo) permanece aberta em DEC-06; o pacote adotou temporariamente a interpretação mais restritiva: máximo um por usuário, somando ocorrências de prejuízo.

### 2.4 Implementação da Issue 09 — RF013 e ajuda contextual

A RF013 da planilha foi preservada na ordem original e mapeada para a página `/avancado/`. O catálogo exibe ROI, taxa de checkout, taxa de conversão, valor investido, quantidade de produtos vendidos, lucro líquido, faturamento bruto, links ativos, CPC, CPA, cliques e taxa de reembolso. A fonte contém nomes completos para ROI/CPC/CPA e a regra de negócio sem ID exige ajuda `?`/`i` para termos técnicos, incluindo LTV, Checkout, Conversion Rate e Ticket Médio.

A implementação não preenche lacunas com aproximações: quantidade de pedidos identificados não é quantidade de unidades; conversões CPA agregadas não são visitantes; conversão por clique não substitui conversão por visitante; resultado operacional ROI não é lucro líquido global; e status de comissão sem regra aprovada não define taxa de reembolso. As fórmulas originais de checkout e conversão por visitante são mantidas no catálogo de ajuda, apesar de os valores estarem indisponíveis.

O componente contextual comum foi adicionado à tela Avançado e aos painéis de métricas principais de Home, CPA, ROI, LTV e Insights Meta. A cobertura de todo texto técnico de formulários/tabelas e telas restantes permanece parcial, portanto RNF002 não está globalmente homologado.

A tela usa `core.analytics.build_metrics_snapshot` e `core.panorama.parse_dashboard_filters`; não adiciona fonte de dados nem modelo. Consulte `docs/METRICAS_AVANCADAS_RF013.md`. Nenhuma alteração foi feita na planilha original.


## 9. Rastreabilidade da Issue 10 — RF018 e RNF017

| ID da fonte | Texto preservado / interpretação | Implementação | Estado / limite |
|---|---|---|---|
| RF018 | “Gerar relátorio”: PDF das métricas da tela Avançado, seleção individual, recorte dia/semana/mês/ano | Formulário na tela `/avancado/`, modelo `reports.PDFReport`, histórico em `/relatorios/` e renderizador ReportLab | Implementação adicionada; testes Django e homologação de storage/download pendentes |
| RNF017 | PDF da tela Avançado deve ser gerado e disponibilizado em até 30 segundos | Geração síncrona padrão para relatórios leves; modo de fila via management command | **Não testado, exige benchmark**. `DEC-05` ainda precisa definir massa, hardware, tamanho do relatório, concorrência e métrica de latência |

A planilha fonte não define limite de quantidade de métricas, volume de dados, tamanho do PDF, hardware, percentil de latência, concorrência ou política de retenção. A implementação não inventa esses parâmetros nem declara a RNF017 concluída. A fonte original foi preservada byte a byte.


## 10. Rastreabilidade da Issue 11 — Produtos, afiliação e recomendações

A planilha original foi relida nesta entrega; as cinco abas permanecem preservadas byte a byte. Para produtos, os textos-fonte relevantes são:

| Requisito/regra fonte | Implementação da Issue 11 | Lacuna / status correto |
|---|---|---|
| RF006 — identificar na Visão Panorâmica o produto mais rentável; exibir nome, foto, preço, plataforma e conversão `conversões ÷ visitantes × 100` | A tela Produtos melhora catálogo e recomendação, mas não redefine o ranking de rentabilidade na Home | **Não concluído por esta Issue**: requer lucro líquido comparável por produto e eventos/visitantes identificados; `DEC-02` e fonte de eventos seguem pendentes |
| RF017 — afiliação imediata pela tela Produtos com geração automática do link | Ação Amazon usa a rota oficial existente `integrations:generate_amazon_link`; requer ASIN, conta conectada e retorno oficial válido | **Parcial por provedor**: para Magalu, Mercado Livre e Shopee não há API de geração automática validada; usar portal oficial manual. Dependências `RF03, RF08` foram preservadas literalmente; confirmar em `DEC-01` |
| RFXXX — imagem/descrição, preço, lucro com venda, marketplace e vendas | Tela exibe imagem, descrição opcional, preço, marketplace, comissão potencial e vendas quando informadas | ID segue provisório. Comissão potencial não substitui “lucro com venda”; vendas `NULL` não são zero. Não existe fórmula/fonte de lucro por venda aprovada |
| RF019 — recomendações personalizadas conforme metas/preferências e produtos já afiliados; excluir itens já afiliados | Motor usa perfil, metas, plataformas, catálogo afiliado ativo como contexto, descontos e histórico de preços; exclui qualquer produto com link já preenchido | A planilha não fixa pesos nem fonte dos “produtos em alta”. Implementação é recomendação heurística sobre catálogo próprio; popularidade de mercado depende de `DEC-06` e fonte confiável |

### 10.1 Interpretação de dados e decisões

- A expressão original “lucro com venda” não é igual a `comissao_valor` nem a preço × `comissao_porcentagem`. A interface rotula esses valores como **comissão potencial por venda**; não declara lucro líquido.
- Antes da Issue 11, `vendas_count` era `PositiveIntegerField(default=0)` e não havia escritor de produção no catálogo. Para os registros legados, o zero vinha do default, não de coleta comprovada. `core.0014` converte somente esses zeros antigos para `NULL`; contagem zero explícita recebida de agora em diante continua `0`.
- Recomendações são calculadas no escopo `owner`, não por comparação com outros usuários. Produtos com link afiliado preenchido não entram no ranking, ainda que status esteja em revisão.
- A categoria/plataforma dos produtos afiliados ativos compõe contexto para sugerir semelhanças; não se interpreta essa composição como preferência explícita do usuário nem como prova de resultado histórico.
- O algoritmo `issue11-v1` define pesos para obter uma ordenação inicial. A planilha não aprova os pesos; `DEC-06` continua aberta. A tela não busca trending score/popularidade externa.

### 10.2 Testes e homologação

Doze testes específicos foram adicionados em `core/test_issue11_products.py`; `run_tests.cmd produtos` executa a nova suíte e regressão local de integração/API Desktop. Django não está instalado nesta preparação; a suíte, renderização da view, `check`, `makemigrations --check`, `migrate --plan` e `migrate` estão **NÃO EXECUTADOS**. A Amazon Creators API real está **NÃO TESTADA, EXIGE API/credenciais**.


## Issue 12 — rastreabilidade dos requisitos não funcionais e configurações de API

| Grupo da fonte | Implementação nesta base | Estado de homologação / limite |
|---|---|---|
| RNF001–RNF009 (segurança, usabilidade, layout e desempenho) | Cookies/CSRF, tema persistido, logs sanitizados, IDs de requisição, layouts responsivos e alguns índices/revisões | Parcial; matriz dos navegadores, tempos e auditoria visual completa exigem ambiente e benchmark |
| RNF010 (WebSocket) | ASGI/Channels, socket autenticado, grupo por usuário, eventos de invalidação após persistência e reconexão no frontend | Parcial: evento local de mudança/invalidação; não é webhook/stream de marketplace, nem garante vendas/cliques em tempo real sem fonte externa |
| RNF014 (1.000 usuários concorrentes) | Infraestrutura e documentação de produção preparadas | NÃO TESTADO, EXIGE TESTE DE CARGA e cenário `DEC-05` |
| RNF017 (PDF até 30 s) | Issue 10 gerou o documento de teste visual | NÃO TESTADO, EXIGE BENCHMARK conforme `DEC-05` |
| Linha “Resposta do sistema” sem ID (até 3 s) | Sem ID inventado; medição fica pendente | NÃO TESTADO, EXIGE BENCHMARK; `DEC-01` permanece |
| Credenciais externas e contas múltiplas | Tela Configurações > APIs externas, payloads e tokens cifrados por usuário/conta, atualização sem repor segredo, múltiplos registros | Amazon rotação aleatória; OAuth ML/Magalu por registro; Meta por aplicação; Shopee somente campos preparados, conector ausente |

A tela de credenciais da Issue 12 é uma implementação operacional que reduz edição manual do `.env`; ela não altera a fonte original nem cria requisitos funcionais ou IDs novos. `.env` continua sendo fonte da chave mestra, `SECRET_KEY` e configuração global do servidor. Shopee: **NÃO TESTADA, EXIGE API/contrato e credenciais oficiais**.
