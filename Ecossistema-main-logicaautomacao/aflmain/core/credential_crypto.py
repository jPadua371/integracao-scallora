"""Cifragem de segredos de integração com chave derivada por usuário/conta.

A chave mestra fica somente no ambiente do servidor (.env ou secret manager).
Cada registro deriva uma chave Fernet distinta com HMAC(user_id, namespace).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


class CredentialCipherError(RuntimeError):
    pass


def _fernet(user_id: int, namespace: str) -> Fernet:
    master = str(getattr(settings, "CREDENTIAL_ENCRYPTION_KEY", "") or "").strip()
    if not master:
        raise ImproperlyConfigured("CREDENTIAL_ENCRYPTION_KEY não está configurada no ambiente local/servidor.")
    scope = f"scallora:v1:user:{int(user_id)}:scope:{namespace}".encode("utf-8")
    derived = hmac.new(master.encode("utf-8"), scope, hashlib.sha256).digest()
    return Fernet(base64.urlsafe_b64encode(derived))


def encrypt_user_payload(user_id: int, namespace: str, payload: dict) -> str:
    if not isinstance(payload, dict):
        raise TypeError("Credenciais devem ser um objeto/dicionário.")
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return "uenc1::" + _fernet(user_id, namespace).encrypt(raw).decode("ascii")


def decrypt_user_payload(user_id: int, namespace: str, ciphertext: str) -> dict:
    if not ciphertext:
        return {}
    value = str(ciphertext)
    if not value.startswith("uenc1::"):
        raise CredentialCipherError("Formato de credencial cifrada desconhecido.")
    try:
        raw = _fernet(user_id, namespace).decrypt(value.split("::", 1)[1].encode("ascii"))
        payload = json.loads(raw.decode("utf-8"))
    except (InvalidToken, ValueError, TypeError, UnicodeDecodeError) as exc:
        raise CredentialCipherError("Não foi possível abrir as credenciais desta conta. Confira a chave mestra original.") from exc
    if not isinstance(payload, dict):
        raise CredentialCipherError("O conteúdo cifrado da conta não é um objeto válido.")
    return payload
