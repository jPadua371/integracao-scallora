# Bíblia de Reconstrução — ROI Manager integrado

## 1. Regra arquitetural

ROI Manager é um app Django interno chamado `financeiro`, com namespace público `roi`. A única aplicação de hospedagem e execução é `aflmain`. Não copiar o projeto standalone: nada de segundo `manage.py`, `config/`, settings, WSGI/ASGI, login, database, venv ou deploy. O app usa `AUTH_USER_MODEL`, `login_required` e o banco já configurado no ecossistema.

## 2. Registro e URL map

`aflmain/settings.py` registra `financeiro.apps.FinanceiroConfig`. `aflmain/urls.py` monta `path("roi/", include("financeiro.urls", namespace="roi"))`. Toda referência interna usa `roi:<nome>`. Login/logout são globais (`login`, `logout`); não adicionar cadastro local.

| Nome | URL |
|---|---|
| `roi:dashboard` | `/roi/` |
| `roi:automation` | `/roi/automacao/` |
| `roi:expenses` | `/roi/investimentos/` |
| `roi:expense_create` | `/roi/investimentos/novo/` |
| `roi:import_expenses` | `/roi/investimentos/importar/` |
| `roi:export_expenses` | `/roi/investimentos/exportar/` |
| `roi:commissions` | `/roi/comissoes/` |
| `roi:commission_create` | `/roi/comissoes/nova/` |
| `roi:export_commissions` | `/roi/comissoes/exportar/` |
| `roi:products` | `/roi/produtos/` |
| `roi:product_create` | `/roi/produtos/novo/` |
| `roi:campaigns` | `/roi/campanhas/` |
| `roi:campaign_create` | `/roi/campanhas/nova/` |

## 3. Modelos e regras de propriedade

- `Marketplace`, `Channel`, `Product`, `Campaign`, `Expense`, `Commission`, `FinancialAudit`, `AutomationSettings`, `RecurringExpense`, `AutomationEvent` e `ImportedFile` são modelos do app `financeiro`.
- Todos os registros de negócio pertencem ao usuário pelo campo `user`; formulários filtram campos relacionados pelo proprietário. Views filtram QuerySets e usam `get_object_or_404(..., user=request.user)` em ações por ID.
- `ensure_user_defaults` consulta as dimensões padrão existentes e cria apenas as ausentes em lote (`bulk_create(ignore_conflicts=True)`); não sobrescreve personalizações. A rotina usa duas consultas de leitura, em vez de um `get_or_create` por dimensão, e é chamada nas páginas que precisam das dimensões.
- Formulários atribuem `obj.user=request.user` antes de persistir; relações devem permanecer limitadas ao mesmo usuário. Não remover esse filtro.

## 4. Cálculos

`financeiro/services/roi.py:calculate_result` implementa: `profit = approved_commissions - investment`; `roi = profit / investment × 100`, apenas quando investimento > 0. `pending` permanece indicador independente e não integra lucro ou receita realizada. O status é `insufficient`, `negative`, `break_even` ou `positive` conforme investimento e banda de equilíbrio de 5 pontos percentuais. Use `Decimal` para valores monetários.

`financeiro/services/indicadores.py:dashboard_metrics(user, start, end, marketplace, campaign, product, niche)` agrega somas no banco e retorna contagens de cobertura. O dashboard ROI continua consumindo o serviço do domínio; a Home chama `core.analytics.build_metrics_snapshot`, que por sua vez chama este agregador e aplica o escopo histórico padrão. A fachada identifica ausência de dados, cobertura insuficiente e denominador zero; no dashboard ROI os cards também usam os estados explícitos: comissões/despesas sem linhas aparecem como `—`, resultado requer comissão aprovada e despesa, e investimento zero deixa ROI indefinido, não ponto de equilíbrio. Não criar cálculo paralelo em view/template.

## 5. Importação e auditoria

A tela de investimentos CSV tem duas fases: upload/análise para sessão e confirmação transacional. Verifique limite de tamanho, cabeçalhos, data, valor e categoria antes de gravar. Não gravar na fase de prévia. `FinancialAudit` registra antes da exclusão. Exportações devem manter escopo `user=request.user`.

O processo automático (`financeiro/management/commands/executar_automacoes.py`) pode ler CSV por usuário e criar despesas recorrentes vencidas. `ImportedFile` usa hash SHA-256 por usuário/arquivo para evitar reprocessamento. Os diretórios padrões são `ROI_INBOX_DIR/<user_id>/investimentos` e `.../comissoes`; cada tipo organiza `processados` e `com_erros`. O worker não deve ser iniciado dentro do web worker.

## 6. Configuração, dependências e assets

- `ROI_INBOX_DIR` é opcional e aponta ao diretório raiz de entrada; default `aflmain/data/inbox`. Está no `.env.example` principal.
- Não há variáveis para outro banco, segredo ou app auth.
- O `requirements.txt` oficial continua único. Django, `openpyxl`, `dj-database-url`, `psycopg` e `whitenoise` já são dependências do projeto principal. Não instalar o arquivo de dependências da versão independente por cima do principal.
- Templates: `financeiro/templates/roi/`. O base é `roi/base.html`; todas as rotas internas usam `{% url 'roi:...' %}`.
- Estáticos: `financeiro/static/roi/css/app.css` e `financeiro/static/roi/js/app.js`; referenciar `roi/css/app.css` e `roi/js/app.js`. Não usar os caminhos genéricos `/static/css/` ou `/static/js/`, que poderiam colidir.

## 7. Navegação e Home

A sidebar global em `core/templates/core/_sidebar.html` lista o app como **Avançado → ROI Manager** e mantém o disclosure aberto quando o namespace é `roi`. A base interna fornece caminho de volta ao Workspace e links para TPB, LTV e CPA.

`core.views.home` chama `core.analytics.build_metrics_snapshot(request.user)`. Os cards financeiros da Home leem `metrics_snapshot.metrics` para investimento, resultado operacional e ROI, respeitando os estados `available`, `no_data`, `undefined` e `insufficient_data`. O dashboard ROI continua usando `financeiro.services.indicadores.dashboard_metrics` para seus gráficos e detalhamento. Não criar tabela-resumo nem repetir fórmulas no template.

## 8. Automação

Execução única: `python manage.py executar_automacoes`. Loop: `python manage.py executar_automacoes --loop --interval 900`. O parâmetro está em segundos. Com `--interval=0`, o comando usa preferências por usuário e um mínimo operacional de 5 minutos. O worker faz trabalho local, depende de filesystem persistente e não coleta diretamente de APIs de marketplace.

## 9. Migrations

`financeiro/migrations/0001_initial.py` cria o esquema. Não recriar migrations existentes nem excluir banco para corrigir problemas de UI. Faça backup e execute apenas `python manage.py migrate`. A dimensão default é criada por função idempotente no primeiro uso; não é necessário migration de dados para usuários antigos.

## 10. Testes obrigatórios

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test financeiro core.test_advanced_tools
```

Verificar: autenticação central, todos os links namespaced, isolamento entre usuários, cálculo ROI com zero investimento, importação somente após confirmação, arquivos estáticos em `roi/`, igualdade das métricas Home e dashboard e comando de automação.

## 11. Eficiência e observabilidade

`dashboard_metrics` executa `SUM` no banco para comissões aprovadas, pendentes e despesas e retorna contagens de registros. A fachada central agrega os resultados sem materializar linhas financeiras. Os filtros dimensionais ROI usam as FKs do domínio e o nicho de `financeiro.Product.category`; não há correspondência automática com categorias CPA, core ou LTV. O comando `executar_automacoes` é um processo explícito e separado: não é iniciado dentro da requisição web nem pelo `runserver`. Configure `ROI_INBOX_DIR` para um diretório persistente e com acesso restrito quando a importação automática por pasta for habilitada. Não apontar a pasta de entrada para uma pasta pública de estáticos.

## 12. Limites que devem ser preservados

- Não presumir venda/comissão a partir de clique/conversão CPA.
- Não copiar automaticamente despesas CPA para ROI ou comissões ROI para LTV.
- Não chamar API de marketplace inexistente.
- Não tratar valor bruto da venda como comissão/receita.
- Não calcular ROI com investimento zero.
- Não colocar automação local dentro do processo web.

## 13. Proveniência e identidade de importação — Issue 04

O ROI Manager mantém `Expense` e `Commission` como modelos próprios. A Issue 04 acrescenta uma camada de metadados em `core.DataProvenance`; ela não substitui nem renomeia essas tabelas.

- Importação automática de despesas: identidade idempotente pelo SHA-256 do arquivo e número da linha. Linhas diferentes continuam sendo despesas diferentes mesmo que descrição, data e valor coincidam.
- Importação manual de despesas: o mesmo princípio arquivo + linha é usado na confirmação; uma nova submissão do mesmo arquivo não duplica as linhas já registradas.
- Importação automática de comissão: usa `external_id` quando existe; na ausência, usa pedido ou transação somente quando fornecidos. Sem um identificador estável, não se afirma deduplicação externa.
- O hash do payload é metadado de integridade, não identidade. Não associar despesas ou comissões a aquisições, campanhas ou vendas por semelhança de nome, valor ou data.
- A proveniência é escopada ao usuário e removida junto dos metadados genéricos quando o registro financeiro relacionado é excluído. Não há backfill histórico nesta migration.

A implementação compartilhada e a matriz de testes estão em `../docs/MODELO_CANONICO_DADOS.md` e `../docs/TESTES.md` (Issue 04). A validação Django/migration precisa ser executada no ambiente com as dependências instaladas antes de considerar a issue homologada.


## 14. Serviço central de métricas — Issue 06

`financeiro.services.indicadores.dashboard_metrics` continua sendo o agregador do domínio ROI, retorna a contagem de comissões aprovadas/pendentes e despesas, aceita filtro de nicho via `Product.category` e expõe `profit_status`/`roi_status` (`no_data`, `insufficient_data`, `available`, `undefined`). A tela não mostra resultado operacional ou ROI como zero quando falta fonte; exige ao menos uma comissão aprovada e uma despesa registrada para marcar cobertura completa. `core.analytics.build_metrics_snapshot` chama esse serviço e não soma CPA/LTV. O resultado local é aprovado − despesas, e ROI é resultado/investimento × 100. Não declarar isso como lucro líquido global até DEC-02. Para métricas de venda, `sale_value` só é usado se todas as comissões aprovadas no filtro têm ID homogêneo (`order_id` ou `transaction_id`) e valor preenchido. O investimento usa apenas `Expense`, nunca gasto de mídia agregado no CPA.


## 15. Consumo do ROI na Visão Panorâmica — Issue 07

A Home aplica período, marketplace por nome e nicho de `Product.category`. Antes de filtrar o nicho, `financeiro.services.indicadores.dashboard_metrics` verifica se há comissões aprovadas ou despesas sem produto no período/plataforma; se houver, retorna `niche_scope_incomplete` e os indicadores dependentes são suprimidos pela fachada. Isso evita subtotal parcial apresentado como completo.

O ranking de produto na Home agrega `Commission.amount` aprovada menos `Expense.amount` diretamente ligada ao mesmo `Product`; cada candidato precisa ter os dois tipos de lançamento. Não usa correspondência por nome. Foto/preço de `core.Produto` só são enriquecidos quando `url_produto` é idêntica a `Product.url`. Conversão por visitante não existe. O ranking é resultado operacional local e não satisfaz a regra de lucro líquido global até DEC-02.

O termômetro exige datas dentro de um mesmo mês e cobertura de pelo menos uma comissão aprovada e uma despesa no ROI. Retorno, custo e resultado são locais ao ROI Manager; `meta_retorno_mensal` marca a meta. Não há migration nesta Issue. Testes em `core.test_dashboard` foram adicionados, mas não executados sem Django.

## 6. Notificações financeiras — Issue 08

A Central de Notificações não altera os modelos financeiros. O app `notifications` consome `financeiro.services.indicadores.dashboard_metrics` e `PerfilUsuario.meta_retorno_mensal`. Para manter a semântica de `core.panorama._build_financial_thermometer`, o alerta de meta exige `returned >= investment` e `returned >= goal`; alcançar a meta nominal sem cobrir o custo não é estado verde. A condição de prejuízo é uma transição observada de resultado positivo para negativo no mesmo mês.

Não substituir esse resultado operacional pela expressão “lucro líquido consolidado”: `DEC-02` continua aberta. O worker `evaluate_financial_notifications` deve ser programado fora do web worker, e a outbox de e-mail pertence ao app `notifications`; somente alertas de prejuízo podem ser enfileirados (RF016).
