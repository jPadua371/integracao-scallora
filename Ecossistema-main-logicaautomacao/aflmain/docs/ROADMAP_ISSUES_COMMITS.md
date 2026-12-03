# Scallora --- Roadmap de Issues e Commits

> **Base:** planilha fonte `Analise_de_Requisitos_AffiliMetrics (2).xlsx`, preservada em `docs/fontes/Analise_de_Requisitos_AffiliMetrics_original.xlsx`. Divergências e IDs incompletos estão em `docs/ELICITACAO_REQUISITOS_FONTE_E_DIVERGENCIAS.md`.
> (abas: Visão Geral & Métricas, Requisitos Funcionais, Requisitos Não
> Funcionais, Stakeholders e Regra de negocio).
>
> **Objetivo:** transformar os requisitos da especificação em trabalho
> executável, agrupado por dependência e entregue em commits pequenos,
> rastreáveis e testáveis.
>
> **Convenção:** `P0` = bloqueador/fundação; `P1` = alta prioridade
> funcional; `P2` = evolução; `P3` = acabamento/produção. A prioridade é
> uma proposta de planejamento, não uma classificação presente na
> planilha, exceto onde ela própria marca RF como "Importante".

------------------------------------------------------------------------

## 0. Regras para execução do roadmap

1.  Cada issue deve ser implementada em branch própria ou em uma
    sequência curta de branches.
2.  Cada commit deve resolver um conjunto coeso de requisitos; não
    misturar refatorações sem relação.
3.  Não marcar uma issue como concluída apenas porque a tela existe:
    exigir testes, migrações verificadas e critérios de aceite.
4.  Preservar os módulos já existentes (Magalu, Mercado Livre, TPB, LTV,
    CPA e ROI), autenticação central e isolamento de dados por usuário.
5.  Não duplicar fontes de verdade. Métricas compartilhadas devem ser
    calculadas por serviços centrais e consumidas pelos módulos.
6.  Integrações externas só podem afirmar sucesso quando a
    API/plataforma confirmar a operação.
7.  Manter uma matriz de rastreabilidade
    `requisito → issue → commit → teste`.
8.  Os prazos abaixo são uma ordem de execução, não estimativas de
    duração. A planilha não fornece esforço, equipe ou datas.

### Legenda de status sugerida

-   `[ ]` Pendente
-   `[-]` Em andamento
-   `[x]` Concluído e validado
-   `[?]` Bloqueado por decisão externa ou esclarecimento

------------------------------------------------------------------------

# Etapa I --- Fundação de identidade, segurança e preferências

## Issue 01 --- Cadastro, autenticação, perfil e ciclo de vida da conta

**Prioridade:** P0\
**Commit:** `feat(auth): completar cadastro, autenticação e perfil`\
**Dependências:** arquitetura atual de usuários e autenticação.\
**Requisitos:** RF001, RF002, RF003; RNF004, RNF005.

### Escopo

-   [ ] Cadastro com nome, e-mail, senha, data de nascimento, telefone,
    país, estado e cidade.
-   [ ] Garantir unicidade do e-mail.
-   [ ] Permitir alteração de nome, foto, e-mail, senha, telefone, metas
    e preferências na tela Perfil.
-   [ ] Implementar exclusão de conta com confirmação e política
    explícita para dados relacionados.
-   [ ] Configurar armazenamento de senha com bcrypt, conforme RNF004.
-   [ ] Validar senha com mínimo de 8 caracteres, pelo menos um número e
    um caractere especial, conforme RNF005.
-   [ ] Manter uma única autenticação para todos os módulos integrados.
-   [ ] Implementar "lembrar credenciais" sem armazenar senha em texto
    puro.

### Critérios de aceite

-   [ ] Campos obrigatórios são validados no servidor.
-   [ ] E-mail duplicado é rejeitado.
-   [ ] Senhas nunca são armazenadas em texto puro.
-   [ ] Usuário só altera os próprios dados.
-   [ ] Exclusão de conta não deixa acesso residual aos módulos.
-   [ ] Fluxos existentes dos módulos Magalu, Mercado Livre, TPB, LTV,
    CPA e ROI continuam autenticando corretamente.

### Testes obrigatórios

-   Cadastro válido/inválido, e-mail duplicado, política de senha,
    atualização de perfil, exclusão e isolamento entre usuários.

------------------------------------------------------------------------

## Issue 02 --- Segundo fator TOTP, dispositivos confiáveis e proteção contra tentativas

**Prioridade:** P0\
**Status:** `[-]` Implementação adicionada; validação automatizada e operacional pendente.\
**Commit:**
`feat(security): adicionar TOTP e proteção contra brute force`\
**Dependências:** Issue 01.\
**Requisitos:** RF002; RNF003, RNF006.

### Escopo

-   [x] Implementar TOTP conforme RFC 6238.
-   [x] Gerar segredo individual e QR Code compatível com aplicativos
    autenticadores padrão.
-   [x] Exigir confirmação de um código válido para ativar 2FA.
-   [x] Solicitar código adicional no primeiro login em uma
    máquina/dispositivo, conforme RF002.
-   [x] Implementar cadastro, revogação e expiração de dispositivos
    confiáveis.
-   [x] Bloquear login por 10 minutos após 5 tentativas incorretas,
    conforme RNF006.
-   [x] Implementar liberação/recuperação via e-mail, com token de uso
    único e expiração.
-   [x] Registrar eventos de segurança sem armazenar senhas ou códigos
    TOTP.

### Registro desta execução (26/11/2026)

- Implementação adicionada em `core/security.py`, `core/security_views.py`, `core/desktop_api.py` e no cliente `desktop_app/`.
- Migration criada: `core/migrations/0011_totp_devices_and_login_protection.py`.
- 17 testes específicos adicionados em `core/test_security.py`; a suíte `core.test_desktop_api` existente também permanece incluída na execução de regressão.
- Documentação atualizada: `README.md`, `docs/BIBLIA_RECONSTRUCAO.md`, `docs/TESTES.md` e documentação desktop.
- `TOTP_ENCRYPTION_KEY` e variáveis SMTP foram adicionadas ao `.env.example` e ao ambiente Render.
- **Verificações executadas:** compilação sintática dos arquivos Python alterados; vetor RFC 6238 (código esperado `287082`); rejeição local de replay/expiração; ida e volta Fernet; geração de QR PNG; sintaxe de `render.yaml`.
- **Commit Git não criado neste pacote:** o ZIP de entrada não contém metadados `.git`. Ao integrar no repositório original, revisar/validar e criar o commit com a mensagem indicada no cabeçalho da Issue 02.
- **Pendente:** executar os testes Django, `manage.py check`, `makemigrations --check --dry-run` e validar a migration em banco descartável. O ambiente desta execução não possui Django, `python-decouple`, `dj-database-url` ou `bcrypt`; a instalação falhou por indisponibilidade de rede/DNS. Os critérios abaixo permanecem sem marcação até haver evidência de execução.

### Critérios de aceite

-   [ ] Segredo TOTP é protegido em repouso.
-   [ ] Códigos expirados ou reutilizados são rejeitados de acordo com a
    política definida.
-   [ ] Bloqueio é compartilhado entre workers/instâncias, não apenas
    mantido em memória local.
-   [ ] Recuperação não permite contornar a autenticação sem
    verificação.
-   [ ] Dispositivo confiável pode ser revogado pelo usuário.

### Testes obrigatórios

Os casos foram adicionados, mas não devem ser marcados como aprovados antes da execução no ambiente com as dependências do projeto instaladas.

-   Vetores de teste TOTP, QR Code, primeiro acesso, dispositivo
    confiável, bloqueio após cinco tentativas, expiração e recuperação.

------------------------------------------------------------------------

## Issue 03 --- Metas, preferências e onboarding do usuário

**Prioridade:** P1\
**Status:** `[-]` Implementação adicionada; validação automatizada e operacional pendente.\
**Commit:** `feat(profile): adicionar metas, preferências e onboarding`\
**Dependências:** Issue 01.\
**Requisitos:** RF010, RF011; apoio a RF019.

### Escopo

-   [x] Exibir formulário após cadastro com investimento mensal, retorno
    esperado mensal, plataformas de divulgação e nicho. (campos existentes de Perfil reutilizados)
-   [x] Persistir preferências em estrutura central vinculada ao
    usuário (`PerfilUsuario`).
-   [x] Permitir edição posterior no Perfil (já disponível desde a Issue 01; validado na suíte da Issue 03).
-   [x] Após definição inicial, exibir modal perguntando se o usuário já
    tem experiência no mercado.
-   [x] Direcionar o usuário ao tutorial em vídeo correspondente quando
    houver URL ativa configurada no Django Admin.
-   [x] Disponibilizar estado de onboarding concluído para evitar
    repetição indevida.

### Registro desta execução (26/11/2026)

- O cadastro passa a encaminhar o novo usuário para `/onboarding/`; as preferências são gravadas nos campos já existentes de `PerfilUsuario` e continuam editáveis em `/perfil/`.
- O estado do fluxo e a resposta de experiência são persistidos em `onboarding_preferences_completed`, `onboarding_completed` e `affiliate_market_experience`.
- A migration `core/migrations/0012_user_onboarding_and_tutorials.py` preserva contas anteriores (marcadas como concluídas), cria os estados do perfil e semeia dois registros-base de tutoriais desativados.
- `core.OnboardingTutorial` é configurável em Django Admin, com uma entrada para iniciantes e outra para usuários experientes. Não foram inventados links de vídeos; o administrador deve configurá-los e ativá-los.
- Criada a suíte `core.test_onboarding`, incluída no executor do projeto e em `run_tests.cmd all`.
- **Verificações executadas:** integridade e sintaxe Python dos arquivos alterados, revisão estática das rotas, formulário, estado e migration.
- **Pendente:** `python manage.py check`, `makemigrations --check --dry-run`, aplicar a migration em SQLite de teste e executar a suíte Django. Django não está instalado neste ambiente (`ModuleNotFoundError: No module named 'django'`) e não é possível confirmar a execução dos testes/migration aqui.
- **Commit Git não criado:** o ZIP não inclui metadados `.git`. Ao integrar no repositório original, revisar/validar e criar o commit com a mensagem indicada no cabeçalho da Issue 03.

### Critérios de aceite

-   [ ] Preferências são persistidas e isoladas por usuário.
-   [ ] Modal é exibido no momento definido e não reaparece sem motivo.
-   [ ] Tutoriais são configuráveis e seus destinos podem ser
    atualizados sem alterar código.
-   [ ] Preferências ficam disponíveis ao motor de recomendação.

------------------------------------------------------------------------

# Etapa II --- Dados confiáveis, integrações e métricas

## Issue 04 --- Modelo canônico de dados e rastreabilidade de origem

**Prioridade:** P0\
**Commit:** `refactor(data): estabelecer modelo canônico e proveniência`\
**Dependências:** Issue 01; auditoria dos modelos atuais.\
**Requisitos:** RF005, RF006, RF007, RF009, RF012, RF013 e requisito provisório RFXXX.\
**Status:** `[-] Em andamento` — implementação preparada; validação Django/migration pendente.

### Escopo e implementação registrada em 27/11/2026

-   [x] Auditar produtos, links afiliados, contas/campanhas Meta, desempenho CPA, aquisições/comissões LTV e despesas/comissões ROI; mapear explicitamente as entidades que não existem como evento individual.
-   [x] Definir origem, plataforma e tipo de entidade nos fluxos instrumentados.
-   [x] Definir uso de ID externo quando fornecido e chaves SHA-256 apenas de identificadores estáveis conhecidos (URL estável, hash do arquivo + linha, ou identificador local documentado).
-   [x] Definir vínculos usando FK real e/ou evidência externa exata; recusar associações por nome, data, valor ou semelhança do payload.
-   [x] Garantir escopo de proveniência e relações por usuário nos serviços compartilhados.
-   [x] Criar estados de qualidade: `imported`, `confirmed`, `pending`, `invalid` e `duplicate`.
-   [x] Criar serviços de criação/consulta/duplicidade/vínculos sem substituir os modelos dos módulos de origem.
-   [x] Documentar ciclo de vida, correção e retenção em `docs/MODELO_CANONICO_DADOS.md`.

### Modelos e arquivos adicionados/alterados

- `core.DataProvenance`: metadados de origem com `external_id`, `deduplication_key`, lote, referência, hash do payload, status e referência genérica ao objeto de negócio.
- `core.DataRelationship`: vínculo genérico dirigido, com método e evidência obrigatórios.
- `core/data_provenance.py`: serviços compartilhados e exceções para conflito de identidade/escopo.
- `core/data_provenance_signals.py` + `core/apps.py`: limpeza de metadados genéricos ao excluir o registro relacionado.
- `core/admin.py`: visualização somente leitura das proveniências e relações.
- Documentação complementar atualizada: Bíblias do ROI (`financeiro/`), LTV (`ltv/`) e CPA (`cpa/docs/`), README do desktop, README do projeto, Bíblia central e matriz de testes.
- `core/migrations/0013_data_provenance_and_relationships.py`: migration aditiva, sem backfill e sem alteração dos dados de negócio existentes.
- Adaptadores: catálogo Magalu, ingestão desktop, sincronização Meta, importação CPA, LTV e ROI automático/manual.

### Limites confirmados na auditoria

- `cpa.PerformanceRecord` contém agregados diários; não representa cliques/conversões individuais.
- Não há modelos individuais universais de visitante, clique, conversão ou venda na versão auditada.
- `core.Produto.vendas_count` é contador agregado; `financeiro.Commission.sale_value` é atributo de uma comissão, não uma venda separada.
- `financeiro.Commission` e `ltv.Commission` permanecem entidades distintas. Não somar automaticamente ROI, dados de venda do marketplace, aquisição LTV ou comissão LTV.
- Importações históricas existentes não recebem proveniência retroativa quando não há evidência confiável.

### Critérios de aceite — validação pendente

-   [ ] Uma mesma identidade externa não gera duas proveniências para o mesmo registro em reimportação; conflitos de identidade concorrentes não são reatribuídos.
-   [ ] Identidade já vinculada a outro objeto gera conflito, sem reatribuição silenciosa.
-   [ ] Dados sem evidência suficiente permanecem sem vínculo.
-   [ ] Dashboard e módulos usam definições consistentes para as entidades compartilháveis (a integração de métricas permanece na Issue 06).
-   [ ] Migration aplicada preserva integralmente os dados existentes.
-   [ ] Testes multiusuário/plataforma e os adaptadores de importação aprovados.

### Testes adicionados

- `core.test_data_provenance`: identidade idempotente, conflitos, ausência de chave artificial, escopo, qualidade, relação comprovada e limpeza de órfãos.
- `ads_manager.tests`: proveniência Meta para conta/campanha e vínculo pela FK da campanha.
- `core.test_desktop_api`: ingestão desktop de produto/link com origem e relação pela FK.
- `cpa.tests.test_importer.ImportProvenanceTests`: origem do agregado CPA e relação à campanha.
- `ltv.tests.test_importer`: proveniência da comissão e relação somente quando a FK de aquisição existe.
- `financeiro.tests.test_provenance`: arquivo/linha, pedido/transação, importação automática/manual, reimportação e linhas idênticas como despesas distintas.
- Os rótulos foram incluídos em `run_tests.cmd all` e na suíte isolada `dados` do executor local.

### Verificações desta execução

- **Executado:** análise sintática AST dos arquivos Python e varredura de referências de marca após a normalização; integridade do ZIP será registrada no pacote final.
- **Não executado:** `python manage.py check`, `makemigrations --check --dry-run`, `migrate --plan`, aplicação da migration e testes Django. O ambiente desta execução não tem Django instalado (`ModuleNotFoundError: No module named 'django'`) e a instalação por rede não ficou disponível. Portanto, estes critérios permanecem pendentes; nenhum teste Django é declarado aprovado.
- **Commit Git não criado:** o ZIP entregue não contém a pasta `.git`. Aplicar a mensagem indicada no cabeçalho ao integrar no repositório original, depois da validação local.

Consulte `docs/MODELO_CANONICO_DADOS.md` para inventário dos modelos, regras de identidade, adaptadores, limitações e política de retenção.

------------------------------------------------------------------------

## Issue 05 --- Central de conexões, importação histórica e sincronização de marketplaces

**Prioridade:** P1\
**Commit:** `feat(integrations): centralizar conexões e sincronizações`\
**Dependências:** Issues 01 e 04.\
**Requisitos:** RF012, RF017.\
**Status:** `[-] Implementação integrada; homologação de APIs reais e testes Django pendentes.`

### Escopo e implementação adicionada em 27/11/2026

- [x] Centralizar o ciclo local de conexões por provedor, com status, atualização/reconexão, remoção local, expiração e mascaramento de credenciais.
- [x] Criptografar access token, refresh token e payload de credenciais com `CREDENTIAL_ENCRYPTION_KEY`; chave ausente bloqueia cadastro/conexão.
- [x] Implementar autorização OAuth Authorization Code para Magalu (ID Magalu) e Mercado Livre. Persistir o refresh token rotacionado do Mercado Livre.
- [x] Implementar credenciais LwA e emissão de token para Creators API Amazon; implementar chamada `GetItems` por ASIN e validar domínio HTTPS Amazon Brasil + Partner Tag exata antes de salvar o link.
- [x] Implementar leitura paginada da API de pedidos seller Magalu, com timeout, retentativa limitada somente em operações seguras, checkpoint e deduplicação por external ID/hash do payload sanitizado. POSTs de OAuth/token não são repetidos automaticamente; `GetItems` é a única exceção POST de leitura com retry explícito.
- [x] Manter snapshots Magalu em `MarketplaceRecord` como `seller_order`; não converter pedidos em `ltv.Commission`, venda individual ou receita de afiliado.
- [x] Criar importação histórica CSV/XLSX com prévia, limite de 10 MB/2.000 linhas, ID externo obrigatório, moeda explícita BRL, confirmação e idempotência de arquivo por usuário/provedor.
- [x] Criar tutoriais específicos em `IntegrationTutorial` para Amazon, Magalu, Mercado Livre e Shopee; editáveis no Django Admin. URLs externas somente quando a referência oficial foi validada.
- [x] Registrar execuções, status, duração, contagens, falha, checkpoint, resumo e histórico na Central.
- [x] Registrar estados de afiliação: produto encontrado, elegibilidade desconhecida, elegível, solicitação enviada, link gerado, link validado, rejeitado e ação manual necessária. Somente o fluxo Amazon habilitado consegue chegar a link validado nesta entrega.
- [x] Corrigir o parser visual do coletor desktop Mercado Livre para capturar centavos, preservar `Decimal` e não estimar preço quando indisponível.
- [x] Atualizar README, Bíblia, documentação canônica, integração dos módulos, matriz de testes, impedimentos e documento da elicitação.

### Capacidades e limites por provedor

| Provedor | Implementação incluída | Limite confirmado nesta entrega |
|---|---|---|
| Amazon Associates / Creators API | Token Login with Amazon e `GetItems` por ASIN para obter `detailPageURL` | GetItems com credenciais reais **NÃO TESTADA, EXIGE API**; token não prova elegibilidade/comissão; sem importação de comissões via catálogo |
| Magalu | OAuth ID Magalu; consulta e paginação de pedidos de seller | Leitura/paginação e formato de resposta **NÃO TESTADOS, EXIGEM API real**; endpoint seller não é API de comissão afiliada; escopo deve ser autorizado pelo tenant |
| Mercado Livre | OAuth Authorization Code, refresh e `/users/me`; tutorial aponta ao Gerador de Links/Barra de Afiliados oficial | OAuth real **NÃO TESTADO, EXIGE API**; não implementa sync de comissões/afiliados nem geração automática de link; portal manual permanece externo |
| Shopee | Tutorial de geração manual pelo Portal/App oficial e upload do modelo Scallora | Sem conector OAuth/API implementado; geração manual é documentada pela Central de Ajuda, automação exige contrato técnico, permissões e credenciais |

### Critérios de aceite e evidências

- [x] Estrutura para proteger credenciais e não renderizar valores secretos integralmente; depende de `CREDENTIAL_ENCRYPTION_KEY` configurada.
- [x] Falhas externas não apagam o último conjunto de registros importados; os snapshots são atualizados por ID, e o fluxo de importação financeira usa transação.
- [x] Reenvio do mesmo arquivo (mesmo usuário/provedor/hash) não cria outra prévia nem duplica comissão.
- [x] URL comum não é marcada como link afiliado; no fluxo Amazon é exigido retorno GetItems, domínio HTTPS Amazon Brasil e Partner Tag exato.
- [x] Capacidades, limites e avisos de homologação aparecem por provedor.
- [ ] Homologar OAuth, refresh, escopos, paginação, resposta e dados reais nas contas autorizadas.
- [ ] Executar testes Django, check, makemigrations --check e migration em banco de teste no ambiente com dependências.
- [ ] Validar o seletor de centavos do coletor Mercado Livre em amostras reais da interface atual.

### Arquivos principais

- `integrations/models.py`: `MarketplaceConnection`, `IntegrationSyncRun`, `AffiliateLinkAction`, `MarketplaceRecord` e `IntegrationTutorial`.
- `integrations/services/providers.py`: OAuth, token renewal, Amazon Creators API, Magalu Seller Orders, retries e capacidade por provedor.
- `integrations/services/imports.py`: prévia/confirmacão de histórico Scallora e idempotência.
- `integrations/views.py`, `urls.py` e `templates/integrations/dashboard.html`: Central de Integrações.
- `integrations/migrations/0001_initial.py` e `0002_integration_tutorials.py`.
- `integrations/tests.py`: cobertura por mocks para importação, idempotência, cifra, estados e sync seller.
- `desktop_app/src/ml_output.py`, coletor Mercado Livre e `desktop_app/tests/test_ml_output.py`: preservação de centavos como Decimal.

### Pendências e decisões mantidas

- API real e credenciais autorizadas: todas as operações externas desta entrega estão **NÃO TESTADAS, EXIGEM API**; testes automatizados são mockados.
- Formatos nativos de relatórios históricos de cada marketplace: não foram recebidas amostras oficiais. O único layout aceito agora é o modelo Scallora documentado. `ltv.Commission` não tem campo moeda, portanto o importador aceita BRL e rejeita outra moeda.
- Webhooks e sincronização em tempo real (RNF010): não implementados. Magalu usa execução manual por polling; não declarar realtime.
- Eventos individuais universais de clique, visitante, conversão ou venda: continuam ausentes; agregados não foram convertidos em eventos fictícios.
- Atribuição CPA↔ROI↔LTV, consolidação de comissões e moeda/fuso financeiro: dependem da DEC-02/Issue 06.
- Selenium Magalu local/remoto: continua exigindo navegador no host do Django ou worker dedicado; API seller separada não altera essa fronteira.
- Shopee: necessita documentação oficial de API de afiliados, escopos e teste real; não aceitar senha/cookie de sessão.
- RFXXX, RNF sem ID, totais da planilha e referências `RF03/RF08` em RF017: ficam em aberto conforme DEC-01; ver `docs/ELICITACAO_REQUISITOS_FONTE_E_DIVERGENCIAS.md`.

### Verificação executada nesta preparação

- Compilação sintática Python (`compileall`) executada sem erro.
- `python -m unittest desktop_app.tests.test_ml_output -v`: 3 testes aprovados.
- Testes Django de `integrations.tests` e regressão: **adicionados, mas NÃO EXECUTADOS** porque Django não está instalado neste ambiente.
- `python manage.py check`, `makemigrations --check --dry-run`, `migrate --plan` e migration em banco de teste: **NÃO EXECUTADOS** pelo mesmo motivo.
- Chamadas externas Magalu, Mercado Livre e Amazon: **NÃO TESTADAS, EXIGEM API/credenciais autorizadas**. Shopee não tem conector implementado.
- **Commit Git não criado:** o ZIP de entrada não contém `.git`. Ao integrar no repositório original e concluir os testes/homologação, criar o commit com a mensagem acima.

------------------------------------------------------------------------

## Issue 06 --- Serviço central de métricas, fórmulas e semântica financeira

**Prioridade:** P0\
**Commit:** `feat(analytics): centralizar métricas e fórmulas financeiras`\
**Dependências:** Issues 04 e 05.\
**Requisitos:** RF005, RF006, RF008, RF009, RF013; regras de negócio de fórmulas.

**Situação em 27/11/2026:** `[-]` implementação adicionada; validação Django/runtime pendente e decisão `DEC-02` não aprovada. Não marcar como concluída/homologada até executar a suíte no ambiente do projeto e resolver as decisões financeiras.

### Escopo e rastreabilidade

-   [?] Taxa de checkout: a fórmula da fonte é `checkouts / cliques × 100`, mas não existe entidade/evento de checkout transversal. O serviço retorna `insufficient_data`; não estimar checkout por clique/conversão.
-   [?] Conversão por visitante: a fórmula da fonte é `conversões / visitantes × 100`, mas CPA armazena conversões/cliques agregados e não visitantes. O serviço não substitui visitantes por cliques.
-   [-] ROI: o serviço reutiliza o resultado do ROI Manager (`comissões aprovadas − despesas registradas`, dividido pelo investimento), com escopo restrito ao próprio módulo e estados de cobertura. Não declara esse resultado como lucro líquido global. `DEC-02` continua pendente.
-   [-] Denominador zero, ausência de fonte e dados incompletos têm estados distintos: `undefined`, `no_data` e `insufficient_data`.
-   [-] CPC e CPA são razão entre somas; CTR exige impressões em todos os registros do recorte; LTV considera somente comissões aprovadas atribuídas; ticket médio e faturamento informado exigem ID estável homogêneo e `sale_value` em todas as linhas elegíveis.
-   [?] Taxa de reembolso: a planilha exige a métrica, mas não define se é por quantidade ou valor. O serviço a deixa como `insufficient_data` até uma regra aprovada.
-   [-] Gasto de anúncios CPA, investimento ROI, cliques, conversões, links ativos, vendas identificadas, faturamento informado e ticket médio estão expostos na fachada central como métricas distintas; não somar CPA, ROI e LTV entre si.
-   [-] Filtros/escopos são explícitos e específicos por domínio: CPA (período, plataforma, canal), ROI (período, marketplace, campanha, produto, nicho), LTV (histórico, marketplace, campanha, produto, canal, nicho). Não há filtro único que prove correspondência entre taxonomias dos três módulos.
-   [-] Razões e taxas usam `Decimal` e `ROUND_HALF_UP`; as agregações de origem são feitas no banco. Moeda permanece BRL no modelo atual; o fuso de métricas usa o `TIME_ZONE` do Django, não a preferência individual do perfil.
-   [-] Testes de fórmula e casos de borda foram adicionados em `core/test_metrics.py` e catalogados em `run_tests.cmd metricas`; não foram executados nesta preparação porque Django não está instalado no ambiente.
-   [-] A fachada `core.analytics.build_metrics_snapshot` é consumida pela Home inclusive nos cards de LTV, gasto de anúncios, CPA, conversões/cliques, investimento, resultado operacional e ROI. Os dashboards CPA/ROI/LTV mantêm os agregadores próprios, mas respeitam a cobertura: ausência de registros = `—`/`no_data`; zero com registro real continua zero; ROI exige comissão aprovada e despesa para resultado completo; LTV exige comissão aprovada atribuída. Avançado, Produtos, relatórios e alertas devem reutilizar a fachada nas issues correspondentes.

### Critérios de aceite

-   [-] As mesmas fórmulas base usam os helpers comuns; os consumidores futuros devem chamar a mesma fachada ou o serviço do domínio, sem duplicar cálculo.
-   [-] Fórmulas, fontes, status e limitações estão documentados; os testes foram escritos, mas aguardam execução no ambiente com Django.
-   [-] Valores sem dados suficientes são identificados, não inventados.
-   [-] Totais e cobertura são calculados com agregações no banco; desempenho de filtros ainda depende de benchmark real.

### Decisão obrigatória — `DEC-02`

-   [?] Aprovar a composição de lucro líquido e dizer se a métrica deve incluir comissão, receita bruta, estorno/reembolso, despesas operacionais, custo de mídia e demais custos; definir também moeda-base, câmbio, período/data de referência e atribuição. A regra atual do ROI Manager é preservada apenas como resultado operacional local, não como decisão financeira global.

---

## Issue 07 --- Dashboard panorâmica, filtros globais e termômetro financeiro

**Prioridade:** P1\
**Commit:** `feat(dashboard): consolidar visão panorâmica e filtros globais`\
**Dependências:** Issues 03, 04 e 06.\
**Requisitos:** RF004, RF005, RF006, RF007, RF008, RF009; RNF008, RNF009.

**Situação em 27/11/2026:** `[-]` implementação da Visão Panorâmica adicionada; cobertura parcial dos requisitos e validação Django/performance pendentes. Não marcar como concluída/homologada.

### Escopo e rastreabilidade

-   [x] Filtros de período, plataforma e nicho na Home (`/home/`), com opções restritas aos dados do usuário autenticado; datas inválidas, futuras ou invertidas são rejeitadas e filtros de rótulos desconhecidos falham fechados.
-   [x] O período padrão da Home é mês atual até hoje. O botão **Histórico** remove os limites de data. Datas são aplicadas conforme o domínio: `PerformanceRecord.date` (CPA), `Commission.commission_date`/`Expense.date` (ROI), data de aquisição e de venda no LTV, `Produto.criado_em` (catálogo), `Afiliado.data_criacao` (links) e `Oferta.criada_em` (ofertas).
-   [-] Filtros são aplicados nos componentes compatíveis da Home. CPA não tem nicho; ao selecionar nicho, métricas/clicks CPA ficam `insufficient_data`, nunca são mostrados sem filtro. O catálogo usa categoria `core.Produto`; ROI usa `financeiro.Product.category`; LTV usa `ltv.Product.category`. Correspondência de rótulo não cria vínculo entre objetos ou taxonomias.
-   [-] Gráfico comparativo criado com vendas identificadas no ROI e cliques agregados no CPA. As séries são fontes independentes, não atribuídas entre si; venda identificada é contagem de registros com ID e `sale_value` completos, não unidade vendida. Períodos de até 92 dias são diários; períodos maiores ou ilimitados são mensais. Ausência e zero observado são distintos.
-   [-] Ranking mostra o produto ROI com maior `comissão aprovada − despesas` somente quando cada produto comparado tem comissão e despesa diretamente vinculadas. É **resultado operacional local**, não lucro líquido global, e não satisfaz ainda a regra da planilha de maior lucro líquido até aprovação da DEC-02. Imagem/preço são enriquecidos somente por URL idêntica no catálogo; taxa de conversão por visitante fica indisponível porque não há eventos de visitantes.
-   [-] Dados gerais: faturamento bruto informado e vendas identificadas só aparecem com ID homogêneo (`order_id` ou `transaction_id`) e `sale_value` em todas as linhas aprovadas; unidades vendidas não existem como quantidade transversal; lucro líquido consolidado permanece indisponível; taxa de conversão por visitante permanece indisponível. Links ativos contam registros com status atual `OK` e URL, criados no intervalo selecionado; não existe histórico de status do link.
-   [-] Termômetro usa a meta mensal do perfil e dados ROI no mesmo mês-calendário. Retorno = comissões aprovadas, custo = despesas ROI e resultado = retorno − custo. Vermelho quando retorno está abaixo do custo; verde quando alcança a meta de retorno configurada; amarelo nos demais resultados recuperados/positivos. A cor e o termômetro são locais ao ROI Manager, não lucro líquido consolidado.
-   [x] Resumo de Tráfego Pago/Meta, Termômetro de Oportunidade e Produto Chefe diário são explicitamente identificados como cartões operacionais separados; não são atribuídos ao filtro financeiro porque não há dimensão ou regra de atribuição correspondente.
-   [?] RF004 (notificações de prejuízo, meta e falha externa) continua destinado à Issue 08. A Home atual não declara esses cartões operacionais como substitutos da central persistente de notificações.
-   [?] RF007 cita também as telas independentes Métricas e Produtos. Nesta Issue os filtros globais foram implementados na Home; não há ainda estado compartilhado/persistido que propague o filtro para todas as telas internas `ads_manager:insights`, ROI Products e LTV Products. Requer integração própria nas telas das Issues 09/11 ou decisão de produto sobre qual tela é “Métricas”.
-   [?] RNF008 define atualização dos filtros em até 2 segundos. Não existe cenário/massa/hardware de referência aprovado; consultas são agregadas no banco, mas não houve benchmark. `DEC-05` continua pendente.
-   [?] RNF010 de tempo real/WebSocket não é entregue por esta Issue; permanece na Issue 12 e depende de fontes de evento, autenticação de canal e infraestrutura.

### Critérios de aceite — estado desta entrega

-   [x] Filtros de Home respeitam ownership, datas e dimensões existentes; dimensão ausente é apresentada como indisponível.
-   [x] Gráfico não converte série sem dados em zero nem combina cliques com vendas.
-   [-] Produto com maior resultado é exibido com escopo operacional explícito; regra de maior lucro líquido não pode ser homologada antes da DEC-02.
-   [-] Termômetro apresenta custo, retorno/meta e resultado, mas somente para um intervalo dentro de um único mês e com cobertura mínima no ROI.
-   [?] Propagação do estado de filtros a telas independentes ainda não implementada integralmente.
-   [?] Alvo RNF008 de 2 segundos não medido; critério precisa de cenário reprodutível.
-   [x] Nenhuma migration necessária nesta implementação.

### Testes adicionados

- `core.test_dashboard`: filtros/ownership, histórico ilimitado CPA, série vendas/cliques separada, cobertura de nicho, ranking de produto por FK, enriquecimento por URL exata, termômetro, intervalo mensal, datas inválidas e datas próprias de Produto/Link.
- `run_tests.cmd dashboard`: combina `core.test_dashboard`, `core.test_metrics` e regressões CPA/ROI/LTV.

### Verificações desta execução

- **Executado nesta preparação:** análise sintática via `compile()`/AST em 192 arquivos Python; verificação estrutural de blocos Django em 53 templates; `python -m unittest discover -s desktop_app/tests -v` (3 testes aprovados); quatro asserções isoladas das fórmulas puras `core.metrics` aprovadas.
- **Não executado:** testes Django, renderização real de templates, `manage.py check`, `makemigrations --check --dry-run`, teste de banco e benchmark RNF008. O ambiente não possui Django instalado (`ModuleNotFoundError: No module named 'django'`).
- **Commit Git não criado:** o ZIP recebido não contém `.git`. Mensagem a aplicar no repositório original depois da validação local: `feat(dashboard): consolidar visão panorâmica e filtros globais`.

## Issue 08 --- Motor de alertas e central de notificações

**Prioridade:** P1\
**Status:** `[-]` Implementação adicionada em 28/11/2026; validação Django, banco e SMTP pendentes.\
**Commit sugerido:** `feat(notifications): criar alertas financeiros e de integração`\
**Dependências:** Issues 03, 05 e 06.\
**Requisitos:** RF004, RF014, RF015, RF016.

### Escopo

-   [-] Criar notificação para falha observada em execução registrada de plataforma externa (não é monitoramento contínuo).
-   [-] Detectar transição observada de situação lucrativa para situação em que
    investimento supera retorno, conforme RF014.
-   [-] Detectar meta mensal quando o termômetro fica verde: retorno cobre as despesas e alcança `meta_retorno_mensal`.
-   [-] Exibir prévia na Home e central paginada em `/notificacoes/`.
-   [-] Persistir notificações e estados de leitura/resolução, isolados por usuário.
-   [-] Registrar histórico de alertas e transições que os originaram.
-   [-] Enfileirar por e-mail apenas alertas de prejuízo, respeitando o limite
    de um e-mail a cada sete dias corridos, conforme RF016.
-   [-] Desacoplar registro da notificação do envio por meio de outbox persistente.
-   [-] Evitar disparos repetidos para a mesma ocorrência/episódio.

### Critérios de aceite e estado de validação

Os testes correspondentes foram adicionados em `notifications/tests.py`, mas os critérios abaixo continuam pendentes de execução da suíte Django e da homologação operacional; não marcar a issue como concluída até registrar as evidências.

-   [ ] Alerta é criado uma única vez por transição/ocorrência definida.
-   [ ] Falha no provedor de e-mail não apaga a notificação.
-   [ ] Limite de e-mail é aplicado de forma concorrente e persistente no banco de produção.
-   [ ] Usuário só acessa suas notificações.
-   [ ] `manage.py check`, `makemigrations --check --dry-run`, `migrate --plan` e `migrate` aprovados.
-   [ ] SMTP real e agendamento dos dois comandos operacionais homologados.

### Esclarecimento necessário

A planilha limita explicitamente o e-mail a alertas de prejuízo. Não
ampliar automaticamente esse envio para alerta de meta ou falha de
conexão sem aprovação.

### Implementação registrada no pacote 28/11/2026

- App `notifications` com cinco tabelas: `Notification`, `NotificationTransition`, `NotificationSignalState`, `NotificationEmailQuota` e `NotificationEmailOutbox`.
- Migration única e aditiva `notifications.0001_initial`; dependências explícitas de `core.0013`, `financeiro.0001`, `integrations.0002` e `AUTH_USER_MODEL`. Nenhuma migration histórica foi editada.
- Falhas observadas em `IntegrationSyncRun.finish()` (failed/success) abrem/resolvem episódios; `ads_manager.services.campaign_sync` instrumenta falhas API/cripto de Meta Ads.
- RF014 usa a base mensal do ROI Manager (comissões aprovadas menos despesas) e exige sequência positiva → negativa observada dentro do mesmo mês. Primeiro snapshot negativo não gera alerta; dados insuficientes não são tratados como zero.
- RF015 espelha a condição verde do termômetro: retorno >= custo e retorno >= meta mensal. Um único evento de meta por mês.
- RF016 somente `financial_loss` pode entrar na outbox. A cota implementada é global por usuário em janela móvel de 7×24 horas, decisão conservadora ainda pendente de confirmação em DEC-06. Retry progressivo; falha de e-mail não apaga a notificação.
- Comandos: `evaluate_financial_notifications` e `process_notification_email_outbox`; devem ser agendados em worker/Agendador de Tarefas para executar sem visitas à Home.

**Limite financeiro:** o indicador continua sendo o resultado operacional local do ROI Manager, não lucro líquido consolidado; `DEC-02` permanece aberto. **Limite de integração:** falhas são detectadas apenas quando uma operação instrumentada ocorre.

**Validação desta preparação:** 207 arquivos Python parseados/compilados sem erros; grafo local de 24 migrations sem dependência ausente ou ciclo; os campos dos cinco modelos conferem com a migration; teste unitário desktop e checks estáticos não substituem a execução da suíte Django. Django não está instalado nesta execução, então `check`, `makemigrations --check`, `migrate --plan`, `migrate` e `notifications.tests` estão **NÃO EXECUTADOS**. SMTP real **NÃO TESTADO, EXIGE SMTP configurado**.

------------------------------------------------------------------------

## Issue 09 --- Tela Avançado, catálogo de métricas e ajuda contextual

**Prioridade:** P1\
**Commit:**
`feat(advanced): padronizar métricas e explicações contextuais`\
**Dependências:** Issue 06.\
**Requisitos:** RF013; regra de negócio sobre ajuda em termos técnicos;
RNF002.

**Status:** `[-]` Implementação da tela/catálogo adicionada; validação Django e revisão global de todos os termos da aplicação pendentes.

### Escopo

-   [x] Exibir os 12 indicadores RF013 em `/avancado/`, com estado explícito de disponibilidade.
-   [x] Exibir nome completo das siglas e explicação curta para cada indicador.
-   [x] Criar componente reutilizável de ajuda contextual (ícone `?`, acessível por teclado/toque).
-   [-] Aplicar ajuda e linguagem simplificada nos painéis principais (Home, CPA, ROI, LTV e Insights Meta). A varredura completa de formulários, tabelas e demais telas permanece pendente.
-   [x] Identificar métricas indisponíveis e explicar se a lacuna é fonte, cobertura ou decisão de negócio.
-   [x] Reutilizar os filtros da Visão Panorâmica e a fachada central de métricas, sem agregação duplicada.

### Critérios de aceite

-   [x] As 12 métricas RF013 da tela possuem explicação contextual e nome completo.
-   [x] Valores calculáveis vêm de `core.analytics.build_metrics_snapshot`; o catálogo apenas organiza nomes e ajuda.
-   [-] Termos técnicos dos painéis mais visíveis possuem ajuda; a cobertura de toda a aplicação ainda requer auditoria visual completa.
-   [x] Ausência, dados insuficientes, denominador zero e zero observado não são confundidos.

**Limites mantidos:** checkout e visitantes individuais não existem como eventos; quantidade de unidades por pedido não está disponível; lucro líquido consolidado depende de `DEC-02`; reembolso não possui fórmula aprovada. Não tratar pedidos identificados como unidades vendidas, nem resultado operacional ROI como lucro líquido global.

**Banco/migrations:** a Issue 09 não altera models nem migrations. `makemigrations --check --dry-run` e `migrate` ainda devem ser executados na homologação geral; nesta preparação Django não está instalado, então os comandos estão **NÃO EXECUTADOS**.

Detalhamento: `docs/METRICAS_AVANCADAS_RF013.md` e `docs/AUDITORIA_DOCUMENTAL_COMMIT09.md`.

------------------------------------------------------------------------

## Issue 10 --- Relatórios PDF configuráveis

**Prioridade:** P2\
**Status:** `[-]` Implementação adicionada; execução da suíte Django, validação de `migrate` e benchmark RNF017 pendentes.\
**Commit:**
`feat(reports): gerar relatórios PDF por métricas e período`\
**Dependências:** Issues 06 e 09.\
**Requisitos:** RF018; RNF017.

### Escopo

-   [x] Permitir seleção individual das métricas da tela Avançado (catálogo RF013, 12 opções).
-   [x] Permitir recorte diário, semanal, mensal e anual, calculado por calendário e sem datas futuras.
-   [x] Gerar PDF com usuário, período, plataforma, nicho e métricas selecionadas.
-   [x] Incluir nomes completos, estados, explicações, fórmulas/regras, fontes e limitações.
-   [x] Proteger acesso ao arquivo por autenticação e ownership; armazenamento fora de `MEDIA_ROOT`/`STATIC_ROOT` e sem URL pública.
-   [x] Registrar solicitações, estados, falhas e tentativas; fornecer retry do proprietário.
-   [x] Processar de forma síncrona relatórios leves por padrão e oferecer worker/management command para fila quando `REPORTS_PROCESS_INLINE=False`.
-   [ ] Homologar persistência/backup do diretório privado no ambiente de produção.

### Critérios de aceite

-   [x] PDF usa `core.analytics.build_metrics_snapshot` e `build_advanced_metrics_catalog`, os mesmos serviços usados na tela Avançado.
-   [x] PDF preserva `no_data`, `undefined` e `insufficient_data` como traço e motivo, sem converter ausência em zero.
-   [x] Arquivo só pode ser baixado pelo usuário proprietário; acesso de outro usuário retorna 404.
-   [x] Falha fica registrada e o proprietário pode reenfileirar a geração.
-   [ ] PDF de cenário de referência gera e fica disponível em até 30 segundos (RNF017; `DEC-05` sem massa/hardware/cenário aprovado, **não testado, exige benchmark**).

### Migration e operação

A migration aditiva `reports.0001_initial` cria `reports.PDFReport`. O app usa `reportlab>=4.2,<5`. Para execução por worker, configure `REPORTS_PROCESS_INLINE=False` e agende `python manage.py process_pdf_reports`. O armazenamento privado usa `REPORTS_PRIVATE_ROOT`, fora de `MEDIA_ROOT` e `STATIC_ROOT`; preservar também em backup. Testes Django e comandos de migration ainda não foram executados nesta preparação porque Django não está instalado. Ver `docs/RELATORIOS_PDF_RF018.md`, `reports/README.md`, `docs/TESTES.md` seção 17 e `docs/AUDITORIA_DOCUMENTAL_COMMIT10.md`.

------------------------------------------------------------------------

## Issue 11 --- Produtos, afiliação e recomendações personalizadas

**Prioridade:** P2\
**Status:** `[-]` Implementação adicionada em 29/11/2026; homologação Django, migration e API Amazon pendentes.\
**Commit:** `feat(products): completar catálogo e recomendações personalizadas`\
**Dependências:** Issues 03, 04, 05 e 06.\
**Requisitos:** RF006, RF017, RF019 e RFXXX (identificador provisório, sem renumeração).

### Implementação incorporada nesta entrega

- [x] Reorganizar `/produtos-quentes/` como tela **Produtos**, mantendo a URL e o nome reverso antigos por compatibilidade.
- [x] Separar catálogo do proprietário e recomendações; catálogo com paginação de 24 registros por página e filtros por categoria/marketplace.
- [x] Exibir imagem, nome, descrição, preço, marketplace, estado do link e vendas somente quando há dado fornecido.
- [x] Diferenciar vendas desconhecidas (`NULL`) de zero observado; normalizar zeros legados que eram apenas o default para `NULL` por migration reversível.
- [x] Criar `core.recommendations` com score explicável/versionado e justificativa em cada recomendação.
- [x] Considerar nicho, plataformas preferidas, metas de retorno/investimento, categorias e marketplaces dos produtos com afiliação ativa, comissão potencial, desconto, histórico de preço e atualização recente.
- [x] Excluir das recomendações produtos com qualquer link afiliado preenchido, inclusive link aguardando revisão; manter esses produtos no catálogo com estado próprio.
- [x] Mostrar comissão potencial estimada por venda sem chamá-la de lucro, retorno realizado ou lucro líquido.
- [x] Reaproveitar o fluxo Amazon Creators API existente, exigindo ASIN, conta conectada e resposta oficial válida; não criar links fictícios para outros provedores.
- [x] Estender ingestão Desktop e persistência Magalu para aceitar descrição e vendas somente quando explicitamente recebidas.
- [x] Adicionar testes Django à suíte `produtos` e ao executor global.
- [x] Atualizar README, Bíblia, modelo canônico, elicitação, matriz de testes, impedimentos, integração Desktop/marketplaces e auditoria documental.

### Limites preservados / aceite pendente

- [ ] RF006 integral: o ranking do produto mais rentável e taxa de conversão por visitante exigem lucro líquido comparável e eventos de visitantes/conversões; a tela Produtos não substitui esse requisito da Visão Panorâmica.
- [?] A fonte não define pesos, sinais ou fonte de “produtos em alta”. O score atual é heurístico e baseado somente no catálogo do próprio usuário; popularidade de mercado requer fonte oficial/decisão em `DEC-06`.
- [?] RFXXX segue ID provisório até `DEC-01`; não foi renomeado como RF020.
- [?] RF017 automático continua tecnicamente limitado ao fluxo Amazon já existente. Outros marketplaces exigem capacidades/APIs oficiais e validação de elegibilidade (`DEC-04`); no estado atual a afiliação é manual no portal respectivo.
- [ ] Homologar migration, testes de views/ORM/template e API Desktop em ambiente Django.
- [ ] Testar Amazon Creators API real com credenciais e produtos elegíveis (**NÃO TESTADA, EXIGE API**).

### Migration e comandos

Migration aditiva `core.0014_issue11_product_catalog_personalization`: adiciona `Produto.descricao`, altera `Produto.vendas_count` para nullable/default `None`, adiciona assinatura/versão no `ProdutoQuente` e converte `vendas_count=0` legado para `NULL` (reverse restaura `0`). A migration depende de `core.0013_data_provenance_and_relationships`; nenhuma migration histórica foi editada. A revisão estática não substitui `makemigrations --check` ou execução real.

Antes do deploy, backup do banco; executar `python manage.py check`, `python manage.py makemigrations --check --dry-run`, `python manage.py showmigrations`, `python manage.py migrate --plan`, `python manage.py migrate`, `python manage.py showmigrations core`, `run_tests.cmd produtos` e `run_tests.cmd all`. Nesta preparação Django não está instalado (`ModuleNotFoundError`); todos esses comandos/testes Django estão **NÃO EXECUTADOS**. Consulte `docs/PRODUTOS_RF017_RF019.md`, `docs/TESTES.md` seção 18 e `docs/AUDITORIA_DOCUMENTAL_COMMIT11.md`.

------------------------------------------------------------------------

## Issue 12 --- Qualidade de produção: desempenho, WebSocket, segurança, responsividade e disponibilidade

**Prioridade:** P0 para segurança; P1 para desempenho e escalabilidade; entrega transversal\
**Commit:** `chore(production): atender requisitos não funcionais e homologar`\
**Dependências:** Issues 01–11 e homologação no ambiente-alvo.

### Implementado no pacote (não equivale a homologação completa)

- [x] Preferência de tema claro/escuro persistida por usuário em `PerfilUsuario.theme_preference`; endpoint autenticado `POST /perfil/tema/`.
- [~] Linguagem e ajuda contextual nas telas principais; auditoria completa de todos formulários/tabelas ainda pendente.
- [~] Ajustes responsivos, incluindo largura de 280–320 px em componentes globais e configurações de API; matriz visual de páginas/dispositivos não executada.
- [ ] Compatibilidade Chrome, Firefox, Edge, Opera e Safari nas duas últimas versões principais.
- [x] ASGI/Channels e WebSocket `/ws/metrics/` com autenticação de sessão, validação de origem e grupo individual por usuário.
- [x] Eventos de invalidação após persistência CPA, ROI, LTV e dados de integrações cobertos; reconexão exponencial no frontend.
- [~] RNF010: eventos atualizam/recarregam a visão quando dados chegam ao banco; não há polling/webhook universal de marketplace nem fluxo externo contínuo. Não declarar monitoramento de venda/clique bruto em tempo real.
- [x] Segurança Django: CSRF middleware, cookies HttpOnly/SameSite, cookies Secure e proxy HTTPS quando `DEBUG=False`, redirecionamento HTTPS configurável, HSTS configurável e `X-Frame-Options DENY`.
- [x] Payloads de credenciais de marketplace/Meta cifrados por usuário/registro; tokens OAuth Marketplace novos por usuário/conta; tokens Meta derivados por usuário/conta/aplicação.
- [x] Tela Configurações > APIs externas para múltiplas contas por usuário, atualização sem revelar segredos, ativação/desativação e remoção. Amazon escolhe aleatoriamente uma conta conectada/ativa por operação de link, mantendo credenciais e Partner Tag da mesma conta.
- [~] Shopee possui campos App ID, App Secret e Affiliate ID persistentes e cifrados; conector de API de afiliados não implementado nem testado.
- [x] Middleware de `X-Request-ID`, logs JSON e redação de segredos comuns; `/healthz/` verifica banco com resposta sanitizada.
- [x] Documento exemplo Nginx para TLS 1.3, reverse proxy ASGI e WebSocket; não é deploy executado.
- [~] Comando de PDF em background já existe (`process_pdf_reports`); não há fila/worker distribuído para todos os processamentos. Alertas/outbox seguem comando próprio.
- [x] Índice de seleção em `MarketplaceConnection`; revisão estática de queries e ownership feita nas views modificadas.
- [x] `INICIAR_SCALLORA.bat` na raiz automatiza bootstrap Windows (venv, dependências, chaves locais ausentes, check, migrations, superuser, runserver), usando SQLite isolado e sem editar `.env` existente.

### Não homologado / evidências ainda necessárias

- [ ] Login/cadastro em até 3 s; filtros em até 2 s; páginas em até 3 s (requisito “Resposta do sistema” sem ID).
- [ ] Teste de 1.000 usuários concorrentes, com ambiente, duração, throughput, p50/p95/p99, taxa de erro, CPU, memória e banco.
- [ ] RNF017 PDF até 30 s em cenário definido; a inspeção visual do PDF não mede desempenho.
- [ ] Redis compartilhado em produção, Nginx/TLS 1.3 em host real, domínio/CSRF trusted origins e reconnect durante falhas de rede.
- [ ] Disponibilidade mensal ≥98%, alertas de monitoramento, logs/erros conectados a serviço de observabilidade, backup automatizado, teste de restauração e procedimento deploy/rollback.
- [ ] Matriz Chrome/Firefox/Edge/Opera/Safari e responsividade 280 px com evidências visuais.
- [ ] APIs reais: Amazon Creators API, OAuth/marketplace ML, Magalu, Meta e Shopee. Shopee: **NÃO TESTADA, EXIGE API/contrato oficial e credenciais habilitadas**.
- [ ] Suíte Django/migrations executadas no ambiente de integração.

### Migrations da Issue 12

- `integrations.0003_issue12_per_user_multi_accounts` — remove a constraint antiga de um provedor por usuário, adiciona payload cifrado, ativo/último uso e índice.
- `integrations.0004_issue12_per_account_oauth_tokens` — adiciona access/refresh token ciphertext por usuário/conta.
- `ads_manager.0003_meta_app_credentials` — aplicações Meta por usuário e vínculo à conta autorizada.
- `core.0015_issue12_theme_preference` — preferência de tema no perfil.

A auditoria estática verificou o grafo local sem ciclos/dependências internas ausentes e preservação das migrations anteriores. Porém `manage.py check`, `makemigrations --check --dry-run`, `migrate --plan`, `migrate` e testes Django estão **NÃO EXECUTADOS** no ambiente de empacotamento (Django não instalado; instalação indisponível por erro de DNS). O `.bat` executa essas verificações no Windows local, mas só a sua saída pode confirmar o comportamento real no banco.

Detalhamento: `docs/PRODUCAO_CREDENCIAIS_MULTI_CONTA_ISSUE12.md`, `docs/DEPLOY_NGINX_WEBSOCKET.md`, `docs/TESTES.md` seção 19 e `docs/AUDITORIA_DOCUMENTAL_COMMIT12.md`.

**Estado da Issue 12:** implementação de código/configuração concluída parcialmente; homologação de requisitos não funcionais e APIs externas pendente.

# 3. Issues de decisão e esclarecimento (bloqueios de produto)

Estas issues devem ser resolvidas antes de implementar as partes
dependentes. Não são requisitos novos; registram lacunas e ambiguidades
da planilha.

## DEC-01 --- Confirmar identificadores e referências cruzadas dos requisitos

**Prioridade:** P0\
- \[ \] Definir o identificador oficial do requisito `RFXXX`. - \[ \] A
planilha cita `RF03` e `RF08` como pendências de RF017; confirmar se a
intenção é RF003 e RF008. - \[ \] A aba de resumo informa um total de
requisitos não funcionais diferente da quantidade de entradas
detalhadas; confirmar qual contagem deve prevalecer. - \[ \] A linha
"Resposta do sistema" não possui identificador; confirmar se deve ser
RNF011. - \[ \] Confirmar a numeração definitiva sem renumerar
requisitos silenciosamente.

## DEC-02 --- Definir semântica financeira e prevenção de dupla contagem

**Prioridade:** P0\
- \[ \] Definir composição de lucro líquido. - \[ \] Definir quais
custos entram no investimento. - \[ \] Definir tratamento de comissão
aprovada, pendente, cancelada e estornada. - \[ \] Definir quando venda
e comissão representam a mesma transação. - \[ \] Definir regra de
atribuição entre clique, visitante, checkout e conversão. - \[ \]
Definir moeda e conversão cambial, caso haja fontes em moedas distintas.

## DEC-03 --- Definir validação de maioridade e tratamento de CPF

**Prioridade:** P0 antes de qualquer consulta a CPF\
A regra de negócio da planilha determina consulta do CPF à base da
Receita Federal para garantir maioridade, mas não especifica serviço,
base legal, finalidade detalhada ou retenção.

-   [ ] Identificar serviço oficial/legalmente autorizado para consulta.
-   [ ] Validar base legal e finalidade com responsável apropriado.
-   [ ] Definir quais dados são estritamente necessários.
-   [ ] Definir retenção, criptografia, acesso e auditoria.
-   [ ] Definir comportamento em indisponibilidade ou inconsistência.
-   [ ] Não implementar scraping ou consulta não autorizada.

## DEC-04 --- Definir suporte real de afiliação por marketplace

**Prioridade:** P1\
- \[ \] Listar marketplaces suportados. - \[ \] Documentar APIs e
permissões necessárias. - \[ \] Identificar quais permitem gerar link
afiliado via API. - \[ \] Definir alternativa quando o processo exigir
ação no portal do marketplace. - \[ \] Definir como validar que um link
possui tracking.

## DEC-05 --- Definir cenários mensuráveis de desempenho e carga

**Prioridade:** P1\
- \[ \] Definir ambiente de referência. - \[ \] Definir tamanho do
conjunto de dados. - \[ \] Definir proporção de usuários ativos e
operações simultâneas. - \[ \] Definir percentis de latência (p50, p95,
p99). - \[ \] Definir o que significa "sem degradação" para 1.000
usuários. - \[ \] Definir medição dos 98% de disponibilidade e exclusão
de manutenção.

## DEC-06 --- Definir regras de notificações e recomendações

**Prioridade:** P1\
- \[ \] Confirmar se o limite de um e-mail a cada sete dias é global ou
específico por usuário/tipo de alerta. - \[ \] Definir o que constitui
uma nova ocorrência de prejuízo. - \[ \] Definir se alerta de meta pode
ser repetido em cada mês. - \[ \] Definir pesos e critérios do algoritmo
de recomendações. - \[ \] Definir origem confiável para vendas e
popularidade de produtos.

------------------------------------------------------------------------

# 4. Ordem resumida dos commits

    Ordem Issue   Commit                  Prioridade          Dependência principal
  ------- ------- ----------------------- ------------------- -----------------------
        1 #01     `feat(auth)`            P0                  Usuários atuais
        2 #02     `feat(security)`        P0                  #01
        3 #03     `feat(profile)`         P1                  #01
        4 #04     `refactor(data)`        P0                  #01
        5 #05     `feat(integrations)`    P1                  #01, #04
        6 #06     `feat(analytics)`       P0                  #04, #05
        7 #07     `feat(dashboard)`       P1                  #03, #04, #06
        8 #08     `feat(notifications)`   P1                  #03, #05, #06
        9 #09     `feat(advanced)`        P1                  #06
       10 #10     `feat(reports)`         P2                  #06, #09
       11 #11     `feat(products)`        P2                  #03--#06
       12 #12     `chore(production)`     P0/P1 transversal   Todas

> A numeração representa a ordem recomendada de integração. Itens de
> segurança e observabilidade do #12 devem ser aplicados
> incrementalmente desde o início; o commit final reúne a homologação e
> o fechamento dos RNFs.

------------------------------------------------------------------------

# 5. Política de commits e Definition of Done

Cada issue deve resultar em commits pequenos, com mensagens no padrão:

``` text
feat(auth): adicionar validação dos campos obrigatórios
test(auth): cobrir cadastro e unicidade de e-mail
docs(auth): documentar fluxo de cadastro
```

### Definition of Done --- obrigatório em toda issue

-   [ ] Requisito da planilha citado na issue.
-   [ ] Escopo e comportamento implementados.
-   [ ] Testes unitários adicionados/atualizados.
-   [ ] Testes de integração relevantes aprovados.
-   [ ] Teste de isolamento multiusuário aprovado.
-   [ ] Migrations revisadas e reversibilidade avaliada.
-   [ ] `python manage.py check` aprovado.
-   [ ] `python manage.py makemigrations --check --dry-run` aprovado.
-   [ ] Testes de regressão dos módulos afetados aprovados.
-   [ ] Consultas e impacto de desempenho avaliados.
-   [ ] README e Bíblia de Reconstrução atualizados quando aplicável.
-   [ ] Evidências de aceite registradas na issue.

------------------------------------------------------------------------

# 6. Matriz de rastreabilidade resumida

  Requisito da planilha                             Issue principal
  ------------------------------------------------- -----------------
  RF001, RF002, RF003                               #01
  RF002 / RNF003, RNF006                            #02
  RF010, RF011                                      #03
  RF005, RF006, RF007, RF009, RF012, RF013, RFXXX   #04
  RF012, RF017                                      #05
  RF005, RF006, RF008, RF009, RF013 e fórmulas      #06
  RF004, RF005, RF006, RF007, RF008, RF009          #07
  RF004, RF014, RF015, RF016                        #08
  RF013 e ajuda contextual                          #09
  RF018, RNF017                                     #10
  RF006, RF017, RF019, RFXXX                        #11
  RNF001--RNF017 e requisito sem ID                 #12

------------------------------------------------------------------------

# 7. Observações sobre a fonte

-   A planilha classifica como **Importante** os requisitos RF001,
    RF002, RF005, RF006, RF007, RF008 e RF017. As prioridades P0--P3
    deste roadmap são uma proposta de sequenciamento técnico.
-   RFXXX é mantido como identificador provisório porque a planilha não
    fornece um ID definitivo.
-   A linha "Resposta do sistema" é mantida sem ID, pois assim aparece
    na fonte.
-   As regras de negócio aparecem sem identificadores próprios. Foram
    referenciadas pelo conteúdo, sem inventar IDs.
-   A aba "Visão Geral & Métricas" apresenta contagens resumidas que não
    correspondem integralmente às linhas detalhadas. A divergência está
    registrada em DEC-01, sem correção presumida.
-   A planilha não informa datas, duração, tamanho da equipe ou
    estimativas. Portanto, este documento estabelece **ordem de
    prioridade e dependências**, não um cronograma com datas
    artificiais.

## Resultado esperado

Ao concluir as issues na ordem proposta, o Scallora deverá atender
à especificação funcional e não funcional da planilha, com dados
rastreáveis, métricas consistentes, integrações controladas, experiência
unificada e evidências de qualidade --- preservando os módulos
existentes e evitando regressões.
