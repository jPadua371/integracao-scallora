# Auditoria documental e técnica — Commit 10 / Issue 10

**Projeto:** Scallora  
**Base revisada:** `Scallora_Issue09_Metricas_Avancadas.zip`  
**Issue implementada:** 10 — Relatórios PDF configuráveis  
**Commit recomendado:** `feat(reports): gerar relatórios PDF por métricas e período`  
**Data da revisão:** 29/11/2026

## 1. Fonte de entrada e integridade

O trabalho parte do ZIP do Commit 9, conferido antes da alteração:

- Arquivo: `Scallora_Issue09_Metricas_Avancadas.zip`
- Tamanho: 753.310 bytes
- SHA-256: `f5405b677b95cb12312bbb48909d73c0b74d01f0ad30a8d97af7f89466146722`
- Entradas do ZIP: 352

A planilha original `docs/fontes/Analise_de_Requisitos_AffiliMetrics_original.xlsx` foi preservada byte a byte. SHA-256 conferido: `bbe6e6ecf0283d81c63d52acf4e889e1bb15c3bd4ad6e04849bd5875254bae54`. Foram consideradas as cinco abas: `Visão Geral & Métricas`, `Requisitos Funcionais`, `Requisitos Não Funcionais`, `Stakeholders` e `Regra de negocio`.

## 2. Conferência da solicitação e do roadmap

A Issue 10 do roadmap define `feat(reports): gerar relatórios PDF por métricas e período`, dependente das Issues 06 e 09 e vinculada a RF018/RNF017.

- **RF018:** relatório PDF com métricas da tela Avançado escolhidas individualmente e seleção de recorte diário, semanal, mensal ou anual.
- **RNF017:** gerar e disponibilizar o PDF em até 30 segundos.

A fonte original não determina volume de dados, tamanho máximo do documento, equipamento de referência, concorrência, percentil de latência ou retenção. Não foram inventados esses parâmetros. O limite de 30 segundos está **NÃO TESTADO, EXIGE BENCHMARK**, conforme `DEC-05`.

## 3. Inventário documental da base recebida

Foram inventariados os 38 arquivos Markdown recebidos. Dez documentos preexistentes foram atualizados diretamente porque tratam da arquitetura central, requisitos, operação, testes ou reconstrução afetados pela Issue 10. Os demais 28 foram revisados e preservados para evitar reescrita indevida de contratos, documentação de referência, módulos sem alteração ou auditorias históricas.

### 3.1 Documentos preexistentes atualizados (10)

1. `Scallora/README.md`
2. `Scallora/aflmain/README.md`
3. `Scallora/aflmain/docs/BIBLIA_RECONSTRUCAO.md`
4. `Scallora/aflmain/docs/ELICITACAO_REQUISITOS_FONTE_E_DIVERGENCIAS.md`
5. `Scallora/aflmain/docs/IMPEDIMENTOS_E_SOLUCOES_DE_INTEGRACAO.md`
6. `Scallora/aflmain/docs/INTEGRACAO_FERRAMENTAS_AVANCADAS.md`
7. `Scallora/aflmain/docs/METRICAS_AVANCADAS_RF013.md`
8. `Scallora/aflmain/docs/MODELO_CANONICO_DADOS.md`
9. `Scallora/aflmain/docs/ROADMAP_ISSUES_COMMITS.md`
10. `Scallora/aflmain/docs/TESTES.md`

### 3.2 Documentos revisados e preservados (28)

- `Scallora/aflmain/FRONTEND_INTEGRACAO.md`
- `Scallora/aflmain/ads_manager/README.md`
- `Scallora/aflmain/cpa/README.md`
- `Scallora/aflmain/cpa/docs/BIBLIA_RECONSTRUCAO.md`
- `Scallora/aflmain/cpa/docs/CONTRATO_INTEGRACAO_V1.md`
- `Scallora/aflmain/cpa/docs/INTEGRACAO_DJANGO_PRINCIPAL.md`
- `Scallora/aflmain/desktop_app/README.md`
- `Scallora/aflmain/desktop_app/integrations/mercado_livre/README_ORIGINAL.md`
- `Scallora/aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT05.md`
- `Scallora/aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT06.md`
- `Scallora/aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT07.md`
- `Scallora/aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT08.md`
- `Scallora/aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT09.md`
- `Scallora/aflmain/docs/CORRECAO_BUILD_E_CADASTRO.md`
- `Scallora/aflmain/docs/IMPLEMENTACAO_DESKTOP.md`
- `Scallora/aflmain/docs/RENOMEACAO_SCALLORA.md`
- `Scallora/aflmain/financeiro/BIBLIA_RECONSTRUCAO.md`
- `Scallora/aflmain/financeiro/README.md`
- `Scallora/aflmain/financeiro/docs/BIBLIA_ORIGINAL_REFERENCIA.md`
- `Scallora/aflmain/financeiro/docs/README_ORIGINAL_REFERENCIA.md`
- `Scallora/aflmain/integrations/README.md`
- `Scallora/aflmain/ltv/BIBLIA_RECONSTRUCAO.md`
- `Scallora/aflmain/ltv/README.md`
- `Scallora/aflmain/ltv/docs/BIBLIA_RECONSTRUCAO.md`
- `Scallora/aflmain/ltv/docs/INTEGRACOES_EXTERNAS.md`
- `Scallora/aflmain/ltv/docs/README.md`
- `Scallora/aflmain/ltv/integrations/README.md`
- `Scallora/aflmain/notifications/README.md`

### 3.3 Documentos novos (3)

- `Scallora/aflmain/reports/README.md` — arquitetura, configuração, worker, testes e operação do módulo.
- `Scallora/aflmain/docs/RELATORIOS_PDF_RF018.md` — rastreabilidade RF018/RNF017, recortes, consistência dos indicadores, segurança, migration e benchmark.
- `Scallora/aflmain/docs/AUDITORIA_DOCUMENTAL_COMMIT10.md` — este inventário e relatório de validação.

**Total no pacote de saída: 41 arquivos Markdown** (38 herdados + 3 novos). A contagem não trata arquivos `.xlsx`, `.py`, `.html` ou outros formatos como documentação Markdown.

## 4. Alterações de implementação

| Área | Implementação | Rastreabilidade |
|---|---|---|
| Formulário Avançado | Seleção individual de métricas RF013, período, data de referência, plataforma e nicho | RF018 |
| Períodos | Dia; semana ISO (segunda a domingo); mês; ano; período parcial truncado em hoje; rejeição de datas futuras | RF018 |
| Fonte dos valores | `build_metrics_snapshot` + `build_advanced_metrics_catalog`; nenhuma fórmula paralela | RF018 / consistência com Issue 06 e 09 |
| PDF | Usuário, período, filtros, valores, estados, explicações, fórmulas/regras, fontes e limitações | RF018 |
| Histórico | Registro persistente com estado, data, tentativas e falha sanitizada | Rastreabilidade operacional |
| Acesso | Login obrigatório e filtro por proprietário em histórico, download e retry; outro usuário recebe 404 | Segurança / isolamento de conta |
| Arquivo | `PrivateReportStorage`, fora e sem sobreposição com `MEDIA_ROOT`/`STATIC_ROOT`; sem URL pública; permissão restrita em filesystem | Proteção do PDF |
| Processamento | Execução inline para relatórios leves ou fila persistente com `process_pdf_reports` | Preparação para RNF017 e processamento assíncrono |
| Limpeza | Arquivo é removido quando o registro/conta é excluído | Ciclo de vida de arquivo |

Não foi acrescentado Celery, Redis ou serviço externo de filas porque a base não possui essa infraestrutura. O worker é um management command e precisa ser agendado quando `REPORTS_PROCESS_INLINE=False`.

A política de retenção/expurgo não foi definida na elicitação; nenhum apagamento automático foi implementado. A repetição de uma solicitação recalcula o snapshot no momento da nova tentativa, podendo refletir alterações posteriores na origem para o mesmo período.

## 5. Migrations e integridade do schema

A Issue 10 acrescenta somente `reports/migrations/0001_initial.py` e `reports/migrations/__init__.py`. Todos os 31 arquivos de migration preexistentes (24 migrations de operação e 7 `__init__.py`) foram comparados com a base e mantidos byte a byte.

A migration nova cria `reports.PDFReport`, depende de `migrations.swappable_dependency(settings.AUTH_USER_MODEL)` e inclui o índice `reports_user_st_dt_idx`. A comparação estática confirma 14 campos explícitos no modelo e 14 campos declarados na migration, além do `id` automático; opções de status/período, defaults, chave estrangeira, FileField e índice foram conferidos.

A migration é aditiva e não altera tabelas ou migrations históricas. Entretanto, sem Django instalado não foi possível executar `makemigrations --check`, `migrate --plan` ou `migrate`; portanto a migration **não está homologada em banco nesta preparação**.

Comandos no ambiente de execução, após backup:

```powershell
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

Não gerar migration extra automaticamente se `makemigrations --check` apontar alterações. Comparar modelos, migration e histórico de versões primeiro.

## 6. Verificações executadas nesta preparação

| Verificação | Resultado |
|---|---|
| Integridade do ZIP de entrada | 352 entradas conferidas |
| Documentação | 38 herdados inventariados; 10 atualizados; 28 preservados; 3 novos; 41 no total |
| Planilha original | Hash preservado; 5 abas identificadas |
| Python AST/compilação | 225 arquivos Python analisados sem erro de sintaxe |
| Templates | 4 templates novos/alterados aprovados na conferência estrutural |
| Catálogo PDF | Usa as 12 chaves RF013 existentes; não cria valores próprios |
| Renderização ReportLab | PDF de teste com 12 métricas gerou 3 páginas; renderizado e inspecionado visualmente, sem cortes/sobreposições; assinatura `%PDF-` válida |
| Formatação | Moeda BRL, percentual, contagem e estado indisponível verificados em smoke test puro |
| Migrations históricas | 31 arquivos preservados byte a byte |
| Migration nova | Modelo e declaração da migration comparados estaticamente |
| Django `check`/testes/migrate | **NÃO EXECUTADOS** — Django não instalado nesta sessão |
| RNF017 | **NÃO TESTADO, EXIGE BENCHMARK** e cenário aprovado por `DEC-05` |
| Volume privado/backup | **NÃO HOMOLOGADO, EXIGE AMBIENTE DE PRODUÇÃO** |

Os testes Django da Issue 10 estão adicionados em `reports/tests.py` (19 casos), incluindo recortes, PDF, isolamento de usuário, seleção, retry e rejeição de caminhos de armazenamento que se sobreponham às raízes públicas. A suíte não foi executada nesta preparação porque Django não está instalado.

## 7. Limites e decisões pendentes

- **DEC-05 / RNF017:** definir volume de dados, tamanho do PDF, hardware, banco, concorrência, cache e percentil de latência. Medir o tempo ponta a ponta, incluindo consultas e disponibilização.
- **Armazenamento:** apontar `REPORTS_PRIVATE_ROOT` para volume persistente em produção e incluir esse diretório em backup/restauração; não servir o diretório por Nginx, WhiteNoise ou rota de mídia.
- **Retenção:** definir prazo e regra de descarte antes de criar rotina automática.
- **Dados:** métricas indisponíveis continuam como traço e com motivo; relatório não resolve `DEC-02` nem converte resultado operacional em lucro líquido consolidado.
- **Execução por worker:** se `REPORTS_PROCESS_INLINE=False`, agendar e monitorar `python manage.py process_pdf_reports`; sem agendamento, solicitações permanecerão na fila.

## 8. Próxima etapa

A próxima issue numerada do roadmap é **Issue 11 — Produtos, afiliação e recomendações personalizadas**, com mensagem prevista `feat(products): completar catálogo e recomendações personalizadas`. A Issue 12 permanece como etapa transversal de produção e homologação.

## 9. Git

O ZIP recebido não contém `.git`; esta entrega fornece o conteúdo e a mensagem recomendada, não um commit Git efetivamente criado.
