import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
_IS_VERCEL = os.environ.get("VERCEL", "").strip() == "1"
_WRITABLE_ROOT = Path("/tmp") if (_IS_VERCEL or not os.access(PROJECT_ROOT, os.W_OK)) else PROJECT_ROOT

CHROME_DEBUGGER = "127.0.0.1:9222"

# =========================================================
# IDENTIDADE / LOGIN
# =========================================================

LOGIN_URL = "https://www.magazinevoce.com.br/login"

# Tempo máximo aguardando o usuário fazer login manualmente.
LOGIN_TIMEOUT = 300


# =========================================================
# LOJA
# =========================================================

# Fallback público; a execução autenticada sempre substitui este valor
# pela vitrine validada da sessão do usuário.
BASE_URL = "https://www.magazinevoce.com.br"


# =========================================================
# COLETA
# =========================================================

LIMITE_POR_CATEGORIA = 20

ARQUIVO_SAIDA = str(_WRITABLE_ROOT / "links_afiliados_magalu.xlsx")


# =========================================================
# CATEGORIAS
# =========================================================

CATEGORIAS_PRINCIPAIS = {
    "1": "cozinha",
    "2": "quarto",
    "3": "sala",
    "4": "banheiro",
    "5": "acessórios",
}