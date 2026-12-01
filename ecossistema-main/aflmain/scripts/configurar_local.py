"""Prepara o .env para desenvolvimento local sem sobrescrever segredos existentes."""
from pathlib import Path
import secrets
from cryptography.fernet import Fernet

BASE_DIR = Path(__file__).resolve().parent.parent
ENV = BASE_DIR / ".env"
EXAMPLE = BASE_DIR / ".env.example"


def gerar_chave():
    return secrets.token_urlsafe(64)


def gerar_fernet():
    return Fernet.generate_key().decode("ascii")


def carregar_linhas():
    if ENV.exists():
        return ENV.read_text(encoding="utf-8").splitlines()
    if EXAMPLE.exists():
        return EXAMPLE.read_text(encoding="utf-8").splitlines()
    return []


def garantir_valor(linhas, nome, gerador):
    prefixo = nome + "="
    for i, linha in enumerate(linhas):
        if linha.startswith(prefixo):
            valor = linha[len(prefixo):].strip()
            if not valor or valor.lower() == "change-me" or valor.lower().startswith(("gere-", "cole-", "change-me")):
                linhas[i] = prefixo + gerador()
            return
    linhas.insert(0, prefixo + gerador())


linhas = carregar_linhas()
# Opções com cast bool/int não podem permanecer explicitamente vazias no
# python-decouple: remova-as para que o settings aplique os defaults corretos.
for opcional in ("SECURE_SSL_REDIRECT", "SECURE_HSTS_SECONDS", "SECURE_HSTS_INCLUDE_SUBDOMAINS", "SECURE_HSTS_PRELOAD"):
    linhas = [linha for linha in linhas if not (linha.startswith(opcional + "=") and not linha.split("=", 1)[1].strip())]
garantir_valor(linhas, "SECRET_KEY", gerar_chave)
garantir_valor(linhas, "DESKTOP_API_SIGNING_KEY", gerar_chave)
garantir_valor(linhas, "CREDENTIAL_ENCRYPTION_KEY", gerar_chave)
garantir_valor(linhas, "TOKEN_ENCRYPTION_KEY", gerar_fernet)
garantir_valor(linhas, "TOTP_ENCRYPTION_KEY", gerar_fernet)

# Garante configuração local mínima caso o .env ainda não tenha essas opções.
existentes = {l.split("=", 1)[0] for l in linhas if "=" in l and not l.lstrip().startswith("#")}
for nome, valor in (
    ("DEBUG", "True"),
    ("ALLOWED_HOSTS", "127.0.0.1,localhost"),
    ("TIME_ZONE", "America/Sao_Paulo"),
    ("DATABASE_URL", "sqlite:///db.sqlite3"),
    ("CHANNEL_REDIS_URL", ""),
):
    if nome not in existentes:
        linhas.append(f"{nome}={valor}")
    elif nome == "DATABASE_URL":
        for i, linha in enumerate(linhas):
            if linha.startswith("DATABASE_URL=") and not linha.split("=", 1)[1].strip():
                linhas[i] = f"DATABASE_URL={valor}"
                break

ENV.write_text("\n".join(linhas).rstrip() + "\n", encoding="utf-8")
print("[OK] .env local pronto. Segredos existentes foram preservados.")
