"""Cifragem Fernet para tokens Meta, com chave derivada por usuário/conta.

O formato legado sem namespace é preservado para testes e registros antigos.
TOKEN_ENCRYPTION_KEY permanece uma chave mestra de servidor, nunca enviada ao browser.
"""
from __future__ import annotations

import base64
import hashlib
import hmac

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings


class TokenEncryptionError(RuntimeError):
    """Erro quando não é possível proteger um token antes de persistir."""


def _master_fernet() -> Fernet:
    key = settings.TOKEN_ENCRYPTION_KEY
    if not key or key == "COLE_A_CHAVE_FERNET_AQUI":
        raise TokenEncryptionError("Configure TOKEN_ENCRYPTION_KEY no ambiente antes de conectar a Meta.")
    try:
        return Fernet(key.encode("utf-8"))
    except (ValueError, TypeError) as exc:
        raise TokenEncryptionError("TOKEN_ENCRYPTION_KEY não é uma chave Fernet válida.") from exc


def _account_fernet(user_id: int, namespace: str) -> Fernet:
    key = str(getattr(settings, "TOKEN_ENCRYPTION_KEY", "") or "")
    if not key:
        raise TokenEncryptionError("Configure TOKEN_ENCRYPTION_KEY no ambiente antes de conectar a Meta.")
    context = f"scallora:meta-token:v1:user:{int(user_id)}:account:{namespace}".encode("utf-8")
    derived = hmac.new(key.encode("utf-8"), context, hashlib.sha256).digest()
    return Fernet(base64.urlsafe_b64encode(derived))


def encrypt_token(token: str, *, user_id=None, namespace="") -> str:
    if not token:
        raise TokenEncryptionError("Token vazio não pode ser armazenado.")
    raw = token.encode("utf-8")
    if user_id is not None:
        if not namespace:
            raise TokenEncryptionError("Namespace de conta obrigatório para cifragem multiusuário.")
        return "utok1::" + _account_fernet(user_id, namespace).encrypt(raw).decode("ascii")
    return _master_fernet().encrypt(raw).decode("utf-8")


def decrypt_token(encrypted_token: str, *, user_id=None, namespace="") -> str:
    try:
        value = str(encrypted_token or "")
        if value.startswith("utok1::"):
            if user_id is None or not namespace:
                raise TokenEncryptionError("Contexto de usuário/conta é obrigatório para abrir este token.")
            token = _account_fernet(user_id, namespace).decrypt(value.split("::", 1)[1].encode("ascii"))
        else:
            # Compatibilidade para tokens gravados antes da Issue 12.
            token = _master_fernet().decrypt(value.encode("utf-8"))
        return token.decode("utf-8")
    except InvalidToken as exc:
        raise TokenEncryptionError("Não foi possível descriptografar o token salvo. Confira a chave mestra original e o vínculo de conta.") from exc
