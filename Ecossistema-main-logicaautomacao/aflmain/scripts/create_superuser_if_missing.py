"""Cria superuser interativamente no primeiro bootstrap, sem imprimir senha."""
from __future__ import annotations

import os
import sys
from getpass import getpass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
os.chdir(BASE_DIR)
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "aflmain.settings")

import django
django.setup()

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

User = get_user_model()


def main():
    if User.objects.filter(is_superuser=True).exists():
        print("[OK] Já existe um superuser. Nenhuma conta administrativa foi alterada.")
        return 0

    print("\nPrimeiro acesso: cadastre as credenciais do superuser Django.")
    while True:
        username = input("Usuário administrador: ").strip()
        if username:
            break
        print("O usuário não pode ficar vazio.")
    email = input("E-mail (opcional): ").strip()

    while True:
        password = getpass("Senha: ")
        confirmation = getpass("Confirme a senha: ")
        if not password:
            print("A senha não pode ficar vazia.")
            continue
        if password != confirmation:
            print("As senhas não coincidem.")
            continue
        candidate = User(username=username, email=email)
        try:
            validate_password(password, user=candidate)
        except ValidationError as exc:
            print("A senha não atende à política:")
            for error in exc.messages:
                print(f" - {error}")
            continue
        try:
            User.objects.create_superuser(username=username, email=email, password=password)
        except Exception as exc:
            print(f"[ERRO] Não foi possível criar o superuser: {exc}")
            return 1
        print("[OK] Superuser criado. A senha não foi exibida nem gravada em arquivo.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
