# ROI Manager — módulo integrado ao Scallora


### Proveniência — Issue 04
Despesas importadas usam identidade baseada no SHA-256 do arquivo e número da linha; comissões usam pedido/transação quando fornecidos, ou identidade do arquivo/linha quando ausente. `financeiro.Commission` permanece distinta de `ltv.Commission`; não inferir vendas ou atribuições. Consulte `../docs/MODELO_CANONICO_DADOS.md`.

O ROI Manager registra despesas, comissões, produtos, campanhas e canais de uma operação de afiliados. Calcula investimento total, comissões aprovadas, lucro/prejuízo e ROI. Este módulo está instalado no Django principal como app `financeiro`, com namespace de rotas `roi`.

**Não execute o ZIP independente nem crie settings, usuário, banco ou servidor separado.** O `manage.py`, `aflmain/settings.py`, `.env`, `requirements.txt`, autenticação, banco e deploy oficiais ficam na raiz `aflmain/`.

## Acesso e escopo

Acesse **Avançado → ROI Manager** na sidebar do Workspace, ou `/roi/`. A tela usa o usuário central já autenticado; login e logout são os endpoints principais do ecossistema. As páginas filtram os modelos por `request.user`.

## Funcionalidades preservadas

- Dashboard financeiro com filtros por data e marketplace.
- Investimentos/despesas categorizados, exclusão com registro de auditoria, importação CSV com prévia/confirmar e exportação.
- Comissões com status pendente, aprovada, cancelada ou reembolsada; apenas aprovadas entram na receita realizada.
- Cadastros de produtos, campanhas, marketplaces e canais com relações limitadas ao usuário.
- Despesas recorrentes e central de automação local, com eventos por usuário.
- Importação automática local de CSV por pasta monitorada e hash do arquivo para evitar repetição.

## Cálculo

`ROI (%) = ((comissões aprovadas - investimento total) / investimento total) × 100`. No estado atual, “resultado operacional do ROI Manager” é `comissões aprovadas - despesas registradas`; pendências, cancelamentos e reembolsos não integram a comissão aprovada. ROI exige investimento positivo. Isso é a regra local histórica do módulo, não uma definição aprovada de lucro líquido global: `DEC-02` continua pendente. O cálculo usa `Decimal`/`ROUND_HALF_UP` por helper compartilhado.

## Relação com CPA e LTV

ROI registra a base financeira agregada para o cálculo de retorno. CPA registra gasto/desempenho de mídia e conversões. LTV mantém atribuição e lifetime value de aquisições/comissões. Os módulos compartilham o usuário e o banco físico, mas não sincronizam dados entre tabelas automaticamente. Não some ou copie uma linha de mídia do CPA para despesas do ROI sem processo de conciliação; não trate conversão de anúncio como comissão aprovada ou aquisição LTV. O dashboard ROI continua usando `financeiro.services.indicadores.dashboard_metrics`; a Home passa pela fachada `core.analytics.build_metrics_snapshot`, que chama esse agregador e preserva o resultado no domínio ROI. O filtro financeiro agora aceita também categoria/nicho do produto cadastrado.

## Banco e automação

A migration `financeiro/migrations/0001_initial.py` cria as tabelas. As dimensões padrão ROI são criadas por `ensure_user_defaults(user)` no primeiro acesso às telas que necessitam delas; a função busca dimensões ausentes e usa criação em lote, sem sobrescrever dados personalizados. O diretório padrão da automação é `ROI_INBOX_DIR`, por padrão `aflmain/data/inbox`; cada usuário utiliza uma subpasta pelo ID.

A rotina não inicia junto dos web workers. Para processar uma vez:

```bash
python manage.py executar_automacoes
```

Para manter um processo local ativo:

```bash
python manage.py executar_automacoes --loop --interval 900
```

`--interval` é em segundos; quando omitido/zero, o worker consulta as preferências por usuário e usa intervalo mínimo de cinco minutos. O computador/processo precisa permanecer ativo para automações locais.

## Instalação / atualização

Na raiz `aflmain/`, após backup do banco:

```bash
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test financeiro core.test_advanced_tools
```

Não execute scripts `.bat` do ZIP original nem use o `requirements.txt` independente. O arquivo principal já contém as dependências usadas pelo app (`Django`, `openpyxl`, banco e WhiteNoise); `python-dotenv` não é necessário porque as configurações vêm do projeto principal.

## Arquivos principais

- `financeiro/models.py`, `forms.py`, `views.py`: dados, formulários e páginas.
- `financeiro/services/roi.py`: regra de cálculo; `services/indicadores.py`: agregação.
- `financeiro/services/automacao.py` e `management/commands/executar_automacoes.py`: importação automatizada e despesas recorrentes.
- `financeiro/migrations/`: schema do módulo.
- `financeiro/templates/roi/` e `financeiro/static/roi/`: interface namespaced e assets sem colisões.
- `financeiro/tests/`: cálculos, telas, assets e importação.
- `core/templates/core/home.html`: resumo financeiro na Home.

## Limites conhecidos

O ROI Manager não possui conector próprio direto com marketplaces nem sincronização automática com CPA/LTV ou atribuição individual de vendas. A Central transversal `/integracoes/` não envia pedidos seller Magalu para o ROI; pedidos seller não são comissões afiliadas. APIs externas estão não testadas e exigem credenciais reais. O importador/worker é local e CSV; não é serviço de nuvem. A operação usa BRL e não faz conversão cambial.

Documentação técnica: `financeiro/BIBLIA_RECONSTRUCAO.md`.


## Métricas centrais — Issue 06

A fachada `core.analytics.build_metrics_snapshot` chama este serviço e devolve `investment`, `net_profit_roi`, `roi`, `gross_revenue`, `average_ticket` e `sales_count` com status. Investimento vem apenas de `financeiro.Expense`; gasto CPA nunca é somado automaticamente. Resultado/ROI só são tratados como completos quando há ao menos comissão aprovada e despesa no recorte; o dashboard ROI também aplica os estados `profit_status`/`roi_status` e não mostra `R$ 0,00` por ausência de registros. Faturamento/ticket/vendas exigem IDs de pedido ou transação homogêneos e `sale_value` em todas as comissões aprovadas do escopo. A métrica é limitada ao ROI Manager; não representa faturamento universal. Taxa de reembolso e lucro líquido global não estão definidos; consulte `docs/ELICITACAO_REQUISITOS_FONTE_E_DIVERGENCIAS.md` e DEC-02.


## Visão Panorâmica — filtro de nicho, produto e termômetro (Issue 07)

A Home aplica período/plataforma/nicho ao serviço ROI. Para nicho, comissões e despesas sem FK de produto não podem ser classificadas e causam estado `insufficient_data`; o total parcial não é exibido como total. O ranking por produto requer comissões aprovadas e despesas diretamente ligadas ao mesmo `financeiro.Product`; o valor mostrado é comissão menos despesa e permanece **resultado operacional local**, não lucro líquido global. O termômetro só calcula dentro de um mesmo mês civil e usa a meta de retorno mensal do perfil. A DEC-02 continua pendente; não chamar os valores de lucro líquido. Consulte `../docs/BIBLIA_RECONSTRUCAO.md` seção 25.

## Notificações financeiras — Issue 08

RF014/RF015 usam `financeiro.services.indicadores.dashboard_metrics`, não fórmulas paralelas nos templates. O motor considera comissões aprovadas e despesas no mês corrente e exige ambas as fontes presentes e cobertura de nicho completa. Resultado operacional = comissões aprovadas − despesas do ROI Manager; não é lucro líquido consolidado (`DEC-02`).

O alerta RF014 exige transição observada de positivo para negativo dentro do mesmo mês; RF015 dispara somente quando o retorno cobre as despesas e atinge `PerfilUsuario.meta_retorno_mensal`, tal como a condição verde do termômetro. Dados ausentes/insuficientes não são convertidos em zero. A avaliação pode ocorrer ao abrir a Home e deve ser agendada pelo comando `python manage.py evaluate_financial_notifications` para independência de visitas.

### Integração da ajuda contextual — Issue 09

Os indicadores técnicos principais do dashboard usam o include compartilhado `core/templates/core/_metric_help.html`, com estilos em `core/static/core/metric-help.css`. A explicação não altera fórmulas ou fontes do módulo; as métricas permanecem limitadas aos registros e definições documentados. Consulte `docs/METRICAS_AVANCADAS_RF013.md` no projeto principal.
