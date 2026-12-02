# API para o front React/Vite

Todas as rotas usam o mesmo token Bearer de `POST /api/desktop/login/` e ficam em `core/frontend_api.py` (e `core/desktop_api.py` para Coleta/Login). Dados são sempre do usuário autenticado.

| Rota | Método | Uso no front |
|---|---|---|
| `/api/desktop/register/` | POST | Cadastro (mesmas regras do `/cadastro/`); devolve token. Perfil nasce com onboarding pendente. |
| `/api/desktop/hot-products/` | GET | Produtos em Alta: dados brutos + `backendScore`/`backendReason`. `salesCount30d` é `null` quando a fonte não informou vendas (hoje o bot Magalu não coleta vendas). |
| `/api/desktop/hot-products/refresh/` | POST | Recalcula o ranking. |
| `/api/desktop/categories/` | GET / POST | Lista e cria categorias personalizadas (palavra-chave + template). |
| `/api/desktop/catalog/` | GET / POST | Catálogo: filtros `search`, `platform`, `category`, `status`, `ordering`, `page`, `page_size`. |
| `/api/desktop/catalog/<id>/` | PATCH / DELETE | Editar/remover produto. |
| `/api/desktop/catalog/stats/` | GET | Indicadores do catálogo. |
| `/api/desktop/catalog/sync/` | POST | Reavalia o catálogo (novos produtos vêm pela Coleta Geral). |
| `/api/desktop/metrics/` | GET | Snapshot RF013, domínios CPA/ROI/LTV, termômetro financeiro e série vendas×cliques (`?range=today\|yesterday\|7d\|18d\|month\|all`). |
| `/api/desktop/integrations/` | GET | Lista conexões de marketplace do usuário (sem expor segredos) e capacidades por provedor. |

Notas:
- A interface principal web é o front React/Vite (`ecossistema-feat-dashboard-screen-2/`), servido em conjunto com o backend Django (que mantém as rotas `/admin/`, `/integracoes/`, `/trafego-pago/`, `/ltv/`, `/cpa/`, `/roi/`, `/relatorios/` e templates legados para operações avançadas e OAuth).
- `status` do catálogo é `active` (tem link de afiliado) ou `pending_link`; `inactive`/`out_of_stock` ainda não existem no modelo.
- `salesCount30d` é um campo legado de compatibilidade que reflete `Produto.vendas_count` (acumulado informado pela fonte), não uma janela de 30 dias.
- Produção em outra origem: defina `CORS_ALLOWED_ORIGINS` no Django e `VITE_DJANGO_URL` no front. Em dev, o Vite faz proxy de `/api`.
