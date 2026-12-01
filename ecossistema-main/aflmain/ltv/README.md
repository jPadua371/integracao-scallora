# LTV Manager — módulo integrado ao Scallora


### Proveniência — Issue 04
A importação registra proveniência da comissão e relaciona `Acquisition → Commission` apenas quando a referência externa exata resolve a FK `Commission.acquisition_id`. Não atribui por nome, data ou valor. A comissão do LTV é distinta da comissão do ROI. Consulte `../docs/MODELO_CANONICO_DADOS.md`.

O LTV Manager foi incorporado ao projeto Django principal. Ele **não deve ser instalado como uma segunda aplicação** nem iniciado com outro `manage.py`: compartilha a autenticação, o banco configurado e o ciclo de deploy do Scallora.

A documentação geral de instalação e operação do ecossistema está em [`../README.md`](../README.md). A especificação técnica e de reconstrução do módulo está em [`BIBLIA_RECONSTRUCAO.md`](BIBLIA_RECONSTRUCAO.md).

## Acesso e navegação

- Home operacional do ecossistema: `/home/`.
- Entrada do LTV Manager: **Avançado → LTV Manager**, rota `/ltv/dashboard/`.
- Tráfego Pago (TPB): **Avançado → Tráfego Pago**, rota `/trafego-pago/`.
- Login e logout: os mesmos endpoints do ecossistema (`/login/` e `/logout/`).

O LTV mantém sua navegação interna para dashboard, análise, coortes, aquisições, comissões, marketplaces, produtos, campanhas, canais, importações, automações e relatórios. O link “Voltar ao Workspace Scallora” retorna à Home principal.

## O que o módulo faz

- Registra aquisições, comissões, produtos, campanhas, canais e marketplaces.
- Separa comissões aprovadas, pendentes, canceladas, reembolsadas e revertidas.
- Calcula LTV observado usando apenas comissões aprovadas e atribuídas a aquisições.
- Compara resultados por produto, campanha, canal e marketplace.
- Calcula coortes nos horizontes D7, D30, D60, D90, D180 e D365.
- Apresenta projeção experimental apenas quando a amostra é suficiente; a projeção não é promessa de receita.
- Importa CSV/XLSX com prévia, validação por linha e confirmação antes da gravação.
- Deduplica registros importados quando existe identificador externo e origem, preservando o histórico de atribuição.
- Exporta comissões em CSV e gera snapshots de manutenção.

**Limite do domínio LTV:** o módulo mantém comissões e aquisições, mas não possui sincronizador próprio de comissões por API. A Issue 05 adicionou a Central `/integracoes/`: Magalu importa snapshots de pedidos seller (não comissões), Mercado Livre valida OAuth/identidade, Amazon Creators API pode gerar link por ASIN, e Shopee tem tutorial de geração manual de links, sem conector API. Todas essas operações de API estão **NÃO TESTADAS, EXIGEM API/credenciais reais**. Comissões históricas podem ser importadas pelo modelo CSV/XLSX Scallora, com ID externo obrigatório e BRL-only. Consulte `../docs/MODELO_CANONICO_DADOS.md` seção 11.

## Dados compartilhados com a Home

A Home principal exibe LTV médio, comissões aprovadas, aquisições e comissões pendentes. O LTV médio usa `metrics.ltv` de `core.analytics.build_metrics_snapshot(request.user)` e só aparece quando seu status é `available`; as contagens e totais de domínio vêm de `domains.ltv`, calculado por `ltv.analytics.metrics.dashboard_metrics`. A dashboard LTV continua chamando o agregador do domínio. Ambos usam os helpers `core.metrics` para razões e percentuais.

Os dados pertencem ao usuário autenticado. Todos os registros operacionais são filtrados por `user`; formulários limitam as relações ao proprietário e views de edição/exclusão verificam o mesmo vínculo. A instalação inicial também cria dimensões padrão para usuários já existentes por meio da migration `0002_seed_existing_users`.

## Instalação e atualização

Na pasta `aflmain/`, use o único ambiente Python e o único arquivo `requirements.txt` do ecossistema:

```powershell
python -m pip install -r requirements.txt
python manage.py check
python manage.py migrate
python manage.py collectstatic --noinput
```

Não execute `ltv_manager/manage.py`, não crie outro `.env`, banco, usuário, serviço web ou autenticação. A aplicação independente de origem foi usada apenas como fonte do código do módulo; `config/`, `manage.py`, login/cadastro próprios e configurações independentes não foram incorporados.

## Operação e automação

A rotina analítica pode ser executada uma vez:

```powershell
python manage.py run_automations --once
```

Ou permanecer ativa em um processo separado (somente quando desejado). O valor padrão também pode ser configurado por `AUTOMATION_INTERVAL_SECONDS` no `.env` principal:

```powershell
python manage.py run_automations --loop --interval 900
```

O processo considera apenas usuários que habilitaram a automação na própria área LTV e respeita o intervalo individual. A execução contínua exige processo dedicado e monitorado; não é iniciada automaticamente pelo servidor web. A Central `/integracoes/` não substitui essa automação nem sincroniza comissões de marketplace diretamente nesta versão.

## Testes

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test core ads_manager ltv cpa financeiro
```

Os testes do LTV cobrem fórmulas de métricas, maturidade de coortes, isolamento por usuário e importação idempotente. Os testes de integração em `core/tests.py` verificam que a Home e o dashboard LTV exibem a mesma métrica e usam a sessão principal.

## Arquivos e referência

- `ltv/models.py`: modelos e relações com usuário.
- `ltv/views.py`: páginas protegidas e operações.
- `ltv/analytics/metrics.py`: métricas, coortes, projeção e alertas.
- `ltv/services/importer.py`: prévia e gravação de CSV/XLSX.
- `ltv/automation/tasks.py`: snapshots e manutenção analítica.
- `ltv/management/commands/run_automations.py`: comando de execução.
- `ltv/migrations/`: esquema e provisionamento de defaults.
- `ltv/templates/ltv/`: telas do módulo.
- `ltv/static/ltv/`: CSS e JavaScript isolados no namespace estático `ltv/`.
- `docs/modelo_importacao_comissoes.csv`: modelo de cabeçalho de importação.
- `docs/INTEGRACOES_EXTERNAS.md`: contrato de extensão para conectores futuros.


## Métricas centrais — Issue 06

O LTV observado permanece `comissões aprovadas atribuídas / aquisições cadastradas`; pendentes e aprovações sem vínculo não entram no numerador. `ltv.analytics.metrics.dashboard_metrics` expõe `attributed_count` para a fachada distinguir aquisições sem qualquer comissão atribuída de um LTV efetivo. No snapshot central, aquisições sem comissão aprovada atribuída ficam `insufficient_data`, não LTV zero. Razões, médias de coorte e snapshots utilizam `core.metrics.safe_ratio` e `quantize_decimal`. O período padrão do LTV continua histórico completo; os timestamps são agregados com a timezone ativa do Django e ainda não com o fuso por usuário.

**Regra de exibição:** o dashboard, relatórios e análises mostram LTV médio somente quando há pelo menos uma aquisição e uma comissão aprovada atribuída. Sem comissão atribuída, o valor é `—` (não R$ 0,00 presumido); com uma comissão atribuída cujo valor efetivo seja zero, o zero observado é mantido. Totais de comissões aprovadas/pendentes também mostram `—` quando não existe registro naquele status.


## Visão Panorâmica — filtros da Home (Issue 07)

A Home transmite período, plataforma e nicho ao agregador LTV. O intervalo temporal seleciona a coorte por `Acquisition.acquired_at` e limita também a data da comissão por `Commission.sale_date`; o nicho utiliza a categoria do `ltv.Product`. Aquisição ou comissão sem produto classificável torna o recorte de nicho `insufficient_data`, em vez de retornar subtotal parcial. As taxonomias LTV, ROI e Catálogo permanecem separadas. A tela independente LTV e lista de Produtos ainda não recebem estado global persistido da Home.

### Integração da ajuda contextual — Issue 09

Os indicadores técnicos principais do dashboard usam o include compartilhado `core/templates/core/_metric_help.html`, com estilos em `core/static/core/metric-help.css`. A explicação não altera fórmulas ou fontes do módulo; as métricas permanecem limitadas aos registros e definições documentados. Consulte `docs/METRICAS_AVANCADAS_RF013.md` no projeto principal.
