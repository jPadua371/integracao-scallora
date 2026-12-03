# Relatórios PDF configuráveis — RF018 / Issue 10

**Commit:** `feat(reports): gerar relatórios PDF por métricas e período`  
**Tela de origem:** `/avancado/`  
**Histórico:** `/relatorios/`  
**Fonte de valores:** `core.analytics.build_metrics_snapshot` + `build_advanced_metrics_catalog`  
**Fonte de opções:** `core.metrics.ADVANCED_METRIC_CATALOG`

## 1. Requisito original

RF018, conforme a aba **Requisitos Funcionais** da planilha original: “O sistema deve permitir que o usuário gere um relatório em PDF contendo as métricas da tela Avançado selecionadas pelo usuário mediante seleção individual, permitindo também escolher o recorte de tempo entre dia, semana, mês e ano.”

RNF017, conforme a aba **Requisitos Não Funcionais**: “O sistema deve gerar e disponibilizar o relatório em PDF da tela Avançado em até 30 segundos.”

A fonte não especifica tamanho máximo do PDF, número máximo de métricas selecionadas, massa de dados, máquina de referência, concorrência, percentil de latência ou política de retenção. Não foram inventados esses parâmetros.

## 2. Fluxo de usuário

1. O usuário autenticado abre `/avancado/`.
2. Na seção **Gerar relatório em PDF**, escolhe dia/semana/mês/ano, uma data de referência, plataforma/nicho e uma ou mais das 12 métricas.
3. A view valida a seleção contra o catálogo RF013 e valida os filtros dimensionais contra opções da própria conta.
4. A solicitação é persistida com estado `queued` antes do processamento.
5. No modo padrão `REPORTS_PROCESS_INLINE=True`, o job leve é processado na requisição; com `False`, fica na fila para o management command.
6. O usuário vê o estado no painel/histórico. Quando `ready`, pode baixar pelo endpoint autenticado.
7. Se a geração falhar, o erro técnico fica registrado de forma sanitizada e o proprietário pode tentar novamente.

## 3. Semântica de datas

| Tipo | Intervalo calculado | Regra adicional |
|---|---|---|
| Dia | Data de referência | Um único dia |
| Semana | Segunda a domingo (ISO) | Final é truncado em hoje se a semana estiver em andamento |
| Mês | Primeiro ao último dia do mês | Final é truncado em hoje no mês atual |
| Ano | 1º de janeiro a 31 de dezembro | Final é truncado em hoje no ano atual |

Datas de referência futuras são rejeitadas. O recorte de datas, plataforma e nicho é reaplicado pelo mesmo serviço usado na tela Avançado. A tela é redirecionada para o intervalo exato calculado, permitindo comparar os cards com o PDF.

## 4. Consistência dos indicadores

O serviço não consulta diretamente tabelas CPA/ROI/LTV e não calcula fórmula própria. A chamada a `build_metrics_snapshot` usa as datas, plataforma e nicho do relatório, seguida por `build_advanced_metrics_catalog`. A seleção só filtra as chaves do catálogo.

A formatação segue as unidades do catálogo:

- `currency`: BRL com duas casas decimais;
- `percent`: percentual com duas casas;
- `count`: inteiro;
- demais unidades: decimal com duas casas;
- status diferente de `available`: traço (—), com estado e razão quando há limitação.

A descrição, fórmula/regra, fonte e limitação são incluídas. Métrica ausente não se transforma em zero; resultado operacional do ROI Manager não passa a ser chamado de lucro líquido consolidado.

## 5. Segurança e armazenamento

- O modelo `PDFReport` possui `user` como proprietário.
- Histórico usa `PDFReport.objects.filter(user=request.user)`.
- Download usa `get_object_or_404(PDFReport, pk=..., user=request.user)` e exige estado `ready`.
- Retry usa o mesmo filtro de proprietário e só aceita estado `failed`.
- Resposta usa `Content-Type: application/pdf`, `Cache-Control: private, no-store` e `X-Content-Type-Options: nosniff`.
- `PrivateReportStorage` salva em `REPORTS_PRIVATE_ROOT`, sem sobreposição com `MEDIA_ROOT`/`STATIC_ROOT`; não fornece URL pública. Arquivo não deve ser servido por Nginx, WhiteNoise ou rota estática.
- O sinal `pre_delete` apaga arquivo quando o relatório ou a conta é removido.

O volume privado deve ter permissão mínima de leitura/escrita para o serviço, persistência e backup. Não foi definida retenção automática porque a fonte não estabelece prazo.

## 6. Processamento e recuperação

O padrão síncrono atende relatórios leves sem acrescentar infraestrutura externa. Para gerar fora da requisição:

```env
REPORTS_PROCESS_INLINE=False
```

Agendar `python manage.py process_pdf_reports --limit 25 --requeue-stale-minutes 60`. O comando processa `queued` e recupera `processing` antigo. O retry recalcula os indicadores no instante da nova execução; o resultado pode refletir dados de origem atualizados para o mesmo período.

## 7. Migration

`reports/migrations/0001_initial.py` cria `reports.PDFReport` e tem dependência `migrations.swappable_dependency(settings.AUTH_USER_MODEL)`. A migration é aditiva, não altera tabelas de métricas e não modifica arquivos históricos.

Antes da homologação:

```bash
python -m pip install -r requirements.txt
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py showmigrations
python manage.py migrate --plan
python manage.py migrate
python manage.py showmigrations reports
run_tests.cmd relatorios
run_tests.cmd all
```

Backup do banco e do volume privado deve preceder a migration. Nesta preparação Django não está instalado (`ModuleNotFoundError: No module named 'django'`), então estes comandos e os testes Django estão **NÃO EXECUTADOS**.

## 8. Validação RNF017

O teste rápido desta preparação executou o renderizador ReportLab isoladamente e confirmou a assinatura `%PDF-1.4`; ele não mediu consultas ORM, autenticação, gravação, entrega do arquivo nem concorrência. O requisito de 30 segundos está **NÃO TESTADO, EXIGE BENCHMARK**.

`DEC-05` deve aprovar cenário com: tamanho e conteúdo do dataset, usuário e filtros de referência, número de métricas selecionadas, hardware/versões, banco e cache (aquecido/frio), carga concorrente, início/fim da medição e percentil/critério de sucesso. Só então é possível declarar RNF017 validado.
