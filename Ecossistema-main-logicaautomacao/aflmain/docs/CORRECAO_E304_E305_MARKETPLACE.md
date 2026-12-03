# Correção dos checks E304/E305 — relacionamentos de Marketplace

**Data:** 02/12/2026  
**Base:** Scallora Django AffiliateCapture v0.7.0  
**Tipo:** hotfix de metadados ORM + migration + teste de regressão

## Sintoma

Ao executar `INICIAR_SCALLORA.bat`, o comando `python manage.py check` interrompia o bootstrap com quatro erros:

- `integrations.MarketplaceRecord.user` e `ltv.Marketplace.user` tentavam registrar o mesmo accessor `User.marketplace_records` (E304);
- as mesmas relações também disputavam o nome de consulta reversa (E305).

O `Marketplace` do LTV herda `user` de `ltv.models.OwnedModel`. O `related_name="%(class)s_records"` é interpolado para `marketplace_records` nessa subclasse. A FK de `integrations.MarketplaceRecord` declarava explicitamente o mesmo nome. Como ambas apontam para `settings.AUTH_USER_MODEL`, os namespaces reversos colidem durante o system check.

## Decisão de correção

Preservar `User.marketplace_records` para `ltv.Marketplace`, pois esse nome deriva da abstração `OwnedModel` e pertence ao domínio LTV. Renomear somente o accessor de `integrations.MarketplaceRecord.user` para:

- accessor: `user.integration_marketplace_records`;
- query name: `integration_marketplace_records`.

Nenhum uso de `user.marketplace_records` para `integrations.MarketplaceRecord` foi encontrado no código desta entrega. O nome antigo permanece reservado ao LTV. Não alterar `ltv.models.OwnedModel` nem as migrations históricas.

## Arquivos alterados

| Arquivo | Alteração |
|---|---|
| `integrations/models.py` | `related_name` exclusivo `integration_marketplace_records` em `MarketplaceRecord.user` |
| `integrations/migrations/0005_marketplace_record_related_name.py` | Migration `AlterField` para manter o estado histórico do ORM sincronizado com o model |
| `integrations/tests.py` | Três testes de regressão: accessor/query name de integrações, preservação do LTV e distinção entre ambos |
| `integrations/README.md` | Explicação da separação dos namespaces reversos |
| `README.md` | Registro da correção e instruções para atualizar |
| `docs/BIBLIA_RECONSTRUCAO.md` | Nova seção 32 com decisão arquitetural e reconstrução |
| `docs/TESTES.md` | Matriz e comandos do teste de regressão |
| `CHANGELOG.md` | Registro do hotfix após v0.7.0 |

## Efeito no banco e compatibilidade

A alteração é de metadados de relacionamento Django. Ela não renomeia tabela/coluna, não remove campos, não altera linhas e não recria tabelas. A migration `integrations.0005_marketplace_record_related_name` registra no estado das migrations o `related_name` atualizado. O `MarketplaceRecord.user_id` e os registros existentes são preservados.

Código que acessa snapshots de integração pelo usuário deve utilizar `user.integration_marketplace_records`. Código LTV continua utilizando `user.marketplace_records`. Pesquisas via ORM que usam o caminho reverso também devem usar o query name correspondente.

## Procedimento de atualização/reconstrução

Na pasta `aflmain/`, com o ambiente virtual ativo e `requirements.txt` instalado:

```bat
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate --plan
python manage.py migrate
python manage.py showmigrations integrations ltv
python manage.py test integrations.tests.MarketplaceReverseRelationTests --verbosity 2
run_tests.cmd issue12
run_tests.cmd all
```

Na distribuição Windows, também execute `INICIAR_SCALLORA.bat` pela raiz do ZIP. O inicializador executa `check`, confere migrations, aplica pendências, verifica superuser e abre `runserver`.

Para reconstruir do zero: extraia mantendo as pastas `aflmain/` e `INICIAR_SCALLORA.bat`; crie/ative `.venv`; instale `aflmain/requirements.txt`; configure `.env` a partir de `.env.example` (o BAT também prepara as chaves locais ausentes); execute as verificações e migrations acima; crie o superuser; então inicie `python manage.py runserver 127.0.0.1:8000` ou use o BAT. Não copie `.env`, bancos, sessões Telegram ou arquivos privados de outra instalação sem decisão explícita.

## Resultado de validação desta entrega

- A inspeção estática confirmou que o nome `marketplace_records` fica no modelo LTV e que `integrations.MarketplaceRecord` agora declara `integration_marketplace_records`.
- O teste de regressão foi incluído em `integrations.tests` e a suíte `run_tests.cmd all` já inclui esse módulo.
- `compileall` e verificações estáticas da migration/modelo serão executados durante a preparação do ZIP.
- **Não foi possível executar `manage.py check`, `makemigrations`, `migrate` ou os testes Django nesta sessão**, porque o Python disponível no ambiente de empacotamento não possui Django instalado (`ModuleNotFoundError: No module named 'django'`). A instalação completa dos requisitos e o teste real pelo `INICIAR_SCALLORA.bat` devem ser confirmados no Windows destinatário. Não declarar o bootstrap homologado antes dessa execução.

## Critério de aceite

O hotfix estará validado no ambiente alvo quando:

1. `python manage.py check` terminar sem E304/E305;
2. `python manage.py makemigrations --check --dry-run` não indicar alterações pendentes;
3. `python manage.py migrate` aplicar `integrations.0005` sem erro;
4. os três testes `MarketplaceReverseRelationTests` passarem;
5. `INICIAR_SCALLORA.bat` chegar ao `runserver` sem interrupção.
