# Relatórios PDF — Scallora (Issue 10)

## Funcionalidade

A geração é iniciada na tela Avançado (`/avancado/`) e permite selecionar individualmente as métricas do catálogo RF013 e o recorte dia/semana/mês/ano. O PDF inclui usuário, datas, filtros de plataforma/nicho, valores, estados, descrições, fórmulas/regras, fontes e limitações.

O histórico fica em `/relatorios/`. O usuário só visualiza, baixa ou repete as próprias solicitações. `reports.PDFReport` guarda o estado e o arquivo; `PrivateReportStorage` não oferece URL pública.

## Arquitetura

- `models.py`: solicitação persistida e estado (`queued`, `processing`, `ready`, `failed`).
- `periods.py`: calcula recortes de calendário e bloqueia datas futuras.
- `services.py`: reivindica jobs com transação, calcula pelo snapshot central, renderiza e persiste sucesso/falha.
- `pdf_builder.py`: composição PDF ReportLab independente do ORM.
- `storage.py`: armazenamento privado fora de mídia/estáticos.
- `views.py`: criação, histórico, download e retry com `login_required` e filtro de proprietário.
- `management/commands/process_pdf_reports.py`: worker operacional da fila.

## Configuração

A dependência `reportlab>=4.2,<5` já está em `requirements.txt`.

```env
REPORTS_PROCESS_INLINE=True
# REPORTS_PRIVATE_ROOT=/volume-privado/scallora-reports
```

O padrão usa `BASE_DIR/private_reports/`, sempre fora de `MEDIA_ROOT` e `STATIC_ROOT`. Em produção, apontar para volume persistente com acesso restrito, limitar leitura ao processo do app e incluir esse volume em backup. O storage rejeita diretórios configurados dentro das raízes públicas ou que as contenham e o método `url()` falha explicitamente.

## Operação

### Processamento inline

Com `REPORTS_PROCESS_INLINE=True`, a view gera o PDF leve durante a requisição. O job fica persistido antes da execução, permitindo diagnóstico se a requisição falhar.

### Worker/agendador

Para mover a geração para fora do web worker, definir `REPORTS_PROCESS_INLINE=False` e agendar:

```bash
python manage.py process_pdf_reports --limit 25 --requeue-stale-minutes 60
```

O worker drena jobs `queued` e recupera `processing` sem atualização por mais de 60 minutos. No Windows, pode ser executado pelo Agendador de Tarefas; em Linux, por cron/systemd timer. A frequência e concorrência devem ser homologadas no ambiente real.

### Testes e migrations

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate --plan
python manage.py migrate
python manage.py showmigrations reports
run_tests.cmd relatorios
```

A migration `0001_initial` é aditiva e depende de `AUTH_USER_MODEL`. Nesta preparação, Django não está instalado; `check`, `makemigrations`, `migrate` e a suíte Django estão **NÃO EXECUTADOS**. RNF017 (30 segundos) está **NÃO TESTADO, EXIGE BENCHMARK** conforme `DEC-05`.

## Limites

- A nova tentativa recalcula o snapshot no momento da execução; os dados de origem podem mudar desde a primeira tentativa.
- A política de retenção/expurgo não foi definida na fonte original; nenhum apagamento automático foi criado.
- Relatórios não alteram nem consolidam o modelo financeiro. `net_profit` pode permanecer indisponível, e resultado operacional ROI não equivale a lucro líquido global.
- O smoke test local cobre apenas a geração binária ReportLab, não a view Django, o banco, backup, concorrência ou ambiente de produção.
