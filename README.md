<h1 align="center">Scallora</h1>

<p align="center">
  <b>Plataforma de gestão, métricas e automação para afiliados de marketplaces</b><br>
  Trabalho de Conclusão de Curso · Análise e Desenvolvimento de Sistemas · Etec Pref. Alberto Feres
</p>

<p align="center">
  <a href="https://integracao-scallora.vercel.app"><img src="https://img.shields.io/badge/Acessar%20o%20Scallora-1F3A5F?style=for-the-badge&logo=vercel&logoColor=white" alt="Acessar"></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Django-092E20?logo=django&logoColor=white" alt="Django">
  <img src="https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB" alt="React">
  <img src="https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white" alt="TypeScript">
  <img src="https://img.shields.io/badge/Tailwind-06B6D4?logo=tailwindcss&logoColor=white" alt="Tailwind">
  <img src="https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white" alt="PostgreSQL">
</p>

---

## 📖 Sobre o projeto

O **Scallora** ajuda afiliados que divulgam produtos da Amazon, Mercado Livre, Magazine Luiza, Shopee e TikTok Shop a organizar o trabalho em um só lugar. A plataforma reúne o catálogo de produtos, as métricas de vendas e comissões, o retorno do tráfego pago e a publicação automática de ofertas.

## ✨ Funcionalidades

- 📊 **Painel de métricas:** vendas, cliques, comissões, CPA, ROI e LTV por período
- 🌡️ **Termômetro financeiro:** mostra se o retorno está cobrindo os gastos do mês
- 🔥 **Produtos em alta:** ranking de produtos recomendados conforme o perfil do afiliado
- 🛒 **Catálogo de produtos** com filtros e links de afiliado
- 🔌 **Integrações** com Mercado Livre, Magalu, Amazon e Meta Ads (Facebook/Instagram)
- 📣 **Central de divulgação:** publicação automática de ofertas no Telegram
- 🔔 **Notificações** de prejuízo, meta atingida e falhas de integração
- 📄 **Relatórios em PDF** configuráveis
- 🔐 **Segurança:** login com verificação em duas etapas (TOTP) e proteção contra força bruta
- 🖥️ **Aplicativo desktop** para coleta de produtos

## 🛠️ Tecnologias

| Camada | Tecnologias |
|---|---|
| Front-end | React, TypeScript, Vite, Tailwind CSS, Material UI, Recharts, Framer Motion |
| Back-end | Python, Django, Django Channels (WebSocket) |
| Banco de dados | PostgreSQL |
| Desktop | PySide6, Playwright |
| Deploy | Vercel |

## 📁 Estrutura

```
integracao-scallora/
├── ecossistema-feat-dashboard-screen-2/   # Front-end React (interface principal)
├── ecossistema-main/                      # Back-end Django + aplicativo desktop
└── RelayAffiliatesBot/                    # Bot de repasse de ofertas no Telegram
```

## ▶️ Como rodar localmente

**Back-end**

```bash
cd ecossistema-main/aflmain
python -m venv .venv
source .venv/bin/activate        # no Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py runserver
```

**Front-end** (em outro terminal)

```bash
cd ecossistema-feat-dashboard-screen-2
npm install
npm run dev
```

O front abre em `http://localhost:5173` e se comunica com o Django em `http://127.0.0.1:8000`.

## 👥 Autor

**João Pedro de Padua** · [LinkedIn](https://www.linkedin.com/in/jo%C3%A3o-pedro-padua-9b10a9333/) · [Portfólio](https://meuportifolio-padua3.vercel.app)
