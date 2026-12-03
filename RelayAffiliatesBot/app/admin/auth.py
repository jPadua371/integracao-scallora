from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
from pathlib import Path
from typing import Any

_ALGORITHM = "pbkdf2_sha256"
_ITERATIONS = 310_000
_SALT_BYTES = 16


def is_password_configured(path: str | Path) -> bool:
    file_path = Path(path)
    if not file_path.is_file():
        return False
    try:
        data = json.loads(file_path.read_text(encoding="utf-8"))
        return data.get("algorithm") == _ALGORITHM and bool(data.get("hash")) and bool(data.get("salt"))
    except (OSError, ValueError, TypeError):
        return False


def save_admin_password(password: str, path: str | Path) -> None:
    if len(password) < 12:
        raise ValueError("A senha administrativa precisa ter pelo menos 12 caracteres.")

    file_path = Path(path)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    salt = secrets.token_bytes(_SALT_BYTES)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _ITERATIONS)
    payload: dict[str, Any] = {
        "algorithm": _ALGORITHM,
        "iterations": _ITERATIONS,
        "salt": salt.hex(),
        "hash": digest.hex(),
    }
    temporary = file_path.with_suffix(file_path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    try:
        os.chmod(temporary, 0o600)
    except OSError:
        pass
    temporary.replace(file_path)
    try:
        os.chmod(file_path, 0o600)
    except OSError:
        pass


def verify_admin_password(password: str, path: str | Path) -> bool:
    file_path = Path(path)
    try:
        payload = json.loads(file_path.read_text(encoding="utf-8"))
        if payload.get("algorithm") != _ALGORITHM:
            return False
        iterations = int(payload["iterations"])
        if iterations < 100_000 or iterations > 2_000_000:
            return False
        salt = bytes.fromhex(payload["salt"])
        expected = bytes.fromhex(payload["hash"])
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
        return hmac.compare_digest(actual, expected)
    except (OSError, ValueError, TypeError, KeyError):
        return False
