import logging
import os
import tempfile
from pathlib import Path
from datetime import datetime

# Pasta dos logs (respeita variável de ambiente e cai para diretório temporário em filesystem somente leitura)
LOG_DIR = Path(os.environ.get("MAGALU_BOT_LOG_DIR", "logs"))
try:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
except OSError:
    LOG_DIR = Path(tempfile.gettempdir()) / "scallora-logs"
    LOG_DIR.mkdir(parents=True, exist_ok=True)

# Nome do arquivo baseado na data
LOG_FILE = LOG_DIR / f"coletor_{datetime.now():%Y-%m-%d}.log"

logger = logging.getLogger("coletor")
if not logger.handlers:
    try:
        handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s", "%H:%M:%S"))
        logger.addHandler(handler)
    except OSError:
        pass
    logger.setLevel(logging.INFO)
    logger.propagate = False


def log_info(mensagem):
    print(f"[INFO] {mensagem}")
    logger.info(mensagem)


def log_ok(mensagem):
    print(f"[OK] {mensagem}")
    logger.info(f"OK | {mensagem}")


def log_revisar(mensagem):
    print(f"[REVISAR] {mensagem}")
    logger.warning(f"REVISAR | {mensagem}")


def log_erro(mensagem):
    print(f"[ERRO] {mensagem}")
    logger.error(mensagem)