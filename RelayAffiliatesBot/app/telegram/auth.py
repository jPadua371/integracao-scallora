from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any


AuthInputProvider = Callable[[str], Awaitable[str]]
StatusCallback = Callable[[str], None]


class AuthenticationCancelled(RuntimeError):
    """O operador cancelou a autenticação da conta leitora."""


async def authorize_user(
    client: Any,
    phone: str,
    request_input: AuthInputProvider,
    notify: StatusCallback | None = None,
) -> None:
    """Autentica uma conta Telethon sem depender do input() interno de client.start().

    A sequência explícita é compatível com interfaces desktop: conecta, solicita o código,
    recebe o código por callback e trata a senha de verificação em duas etapas quando exigida.
    """
    emit = notify or (lambda _message: None)
    await client.connect()
    if await client.is_user_authorized():
        emit("Sessão Telegram existente autorizada; não foi necessário solicitar novo código.")
        return

    errors_module = None
    try:
        from telethon import errors as errors_module  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError("Telethon não está instalado; execute install.bat.") from exc

    try:
        sent_code = await client.send_code_request(phone)
    except errors_module.PhoneNumberInvalidError as exc:
        raise RuntimeError(
            "O Telegram rejeitou TELEGRAM_PHONE. Informe o telefone em formato internacional, por exemplo +5511999999999."
        ) from exc
    except errors_module.FloodWaitError as exc:
        seconds = int(getattr(exc, "seconds", 0) or 0)
        raise RuntimeError(
            f"O Telegram limitou novas tentativas de login. Aguarde {seconds} segundos antes de solicitar outro código."
        ) from exc
    except Exception as exc:
        raise RuntimeError(
            f"Não foi possível solicitar o código ao Telegram ({type(exc).__name__}): {exc}"
        ) from exc

    emit(f"TELEGRAM_CODE_SENT:{_delivery_description(sent_code)}")
    while True:
        code = (await request_input("CODE")).strip()
        if code == "__CANCEL__":
            raise AuthenticationCancelled("Autenticação cancelada pelo operador.")
        if code == "__RESEND__":
            try:
                sent_code = await client.send_code_request(phone)
                emit(f"TELEGRAM_CODE_SENT:{_delivery_description(sent_code)}")
            except errors_module.FloodWaitError as exc:
                emit(f"AUTH_FEEDBACK:O Telegram pediu para aguardar {int(getattr(exc, 'seconds', 0) or 0)} segundos antes de reenviar.")
            except Exception as exc:
                emit(f"AUTH_FEEDBACK:Não foi possível solicitar outro código ({type(exc).__name__}).")
            continue
        if not code:
            emit("AUTH_FEEDBACK:Digite o código recebido antes de continuar.")
            continue
        try:
            await client.sign_in(
                phone=phone,
                code=code,
                phone_code_hash=getattr(sent_code, "phone_code_hash", None),
            )
            emit("Autenticação do Telegram concluída.")
            return
        except errors_module.PhoneCodeInvalidError:
            emit("AUTH_FEEDBACK:O código informado está incorreto. Confira o código mais recente recebido.")
        except errors_module.PhoneCodeExpiredError:
            emit("AUTH_FEEDBACK:O código expirou. Solicite um novo código.")
            try:
                sent_code = await client.send_code_request(phone)
                emit(f"TELEGRAM_CODE_SENT:{_delivery_description(sent_code)}")
            except errors_module.FloodWaitError as exc:
                emit(f"AUTH_FEEDBACK:O Telegram pediu para aguardar {int(getattr(exc, 'seconds', 0) or 0)} segundos antes de tentar novamente.")
        except errors_module.SessionPasswordNeededError:
            await _request_two_factor_password(client, request_input, errors_module, emit)
            emit("Autenticação do Telegram concluída após verificação em duas etapas.")
            return
        except errors_module.FloodWaitError as exc:
            seconds = int(getattr(exc, "seconds", 0) or 0)
            emit(f"AUTH_FEEDBACK:O Telegram limitou tentativas. Aguarde {seconds} segundos.")
            raise RuntimeError(f"Limite de tentativas de autenticação; aguarde {seconds} segundos.") from exc


def _delivery_description(sent_code: Any) -> str:
    """Explica o canal de entrega informado pelo Telegram sem presumir que será SMS."""
    delivery_type = getattr(sent_code, "type", None)
    type_name = type(delivery_type).__name__ if delivery_type is not None else ""
    descriptions = {
        "SentCodeTypeApp": "o Telegram informou envio pelo aplicativo Telegram (mensagem de serviço em um dispositivo já conectado)",
        "SentCodeTypeSms": "o Telegram informou envio por SMS para o telefone cadastrado",
        "SentCodeTypeCall": "o Telegram informou verificação por ligação telefônica",
        "SentCodeTypeFlashCall": "o Telegram informou verificação por ligação automática",
        "SentCodeTypeMissedCall": "o Telegram informou verificação por chamada perdida",
        "SentCodeTypeEmailCode": "o Telegram informou envio por e-mail",
        "SentCodeTypeFragmentSms": "o Telegram informou envio por SMS via Fragment",
    }
    description = descriptions.get(type_name)
    if description is None:
        description = "o Telegram aceitou a solicitação; confira o método de entrega indicado no aplicativo/dispositivo conectado"
    email_pattern = getattr(delivery_type, "email_pattern", None)
    if type_name == "SentCodeTypeEmailCode" and email_pattern:
        description += f" ({email_pattern})"
    next_type = getattr(sent_code, "next_type", None)
    next_name = type(next_type).__name__ if next_type is not None else ""
    if next_name and next_name in descriptions:
        description += f". Próximo método que o Telegram pode oferecer: {descriptions[next_name]}"
    return description[:500]


async def _request_two_factor_password(
    client: Any,
    request_input: AuthInputProvider,
    errors_module: Any,
    emit: StatusCallback,
) -> None:
    while True:
        password = await request_input("PASSWORD")
        if password == "__CANCEL__":
            raise AuthenticationCancelled("Autenticação cancelada pelo operador.")
        if not password:
            emit("AUTH_FEEDBACK:Digite a senha de verificação em duas etapas.")
            continue
        try:
            await client.sign_in(password=password)
            return
        except errors_module.PasswordHashInvalidError:
            emit("AUTH_FEEDBACK:A senha de verificação em duas etapas está incorreta. Tente novamente.")
        except errors_module.FloodWaitError as exc:
            seconds = int(getattr(exc, "seconds", 0) or 0)
            raise RuntimeError(f"O Telegram limitou a verificação em duas etapas. Aguarde {seconds} segundos.") from exc
