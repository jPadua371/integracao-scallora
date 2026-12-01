"""Correlação simples de requisições sem registrar query strings ou payloads."""
import contextvars
import logging
import re
import uuid

request_id_var = contextvars.ContextVar("scallora_request_id", default="-")


class RequestIdMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request_id = uuid.uuid4().hex
        request.request_id = request_id
        token = request_id_var.set(request_id)
        try:
            response = self.get_response(request)
            response["X-Request-ID"] = request_id
            return response
        finally:
            request_id_var.reset(token)


class SecretScrubbingJsonFormatter(logging.Formatter):
    _secret_pattern = re.compile(
        r"(?i)(client_secret|app_secret|credential_secret|access_token|refresh_token|authorization|password|secret)\s*[:=]\s*([^\s,;&]+)"
    )

    def format(self, record):
        message = record.getMessage()
        # Redige o header inteiro, incluindo o token que vem depois de "Bearer".
        message = re.sub(
            r"(?i)(authorization\s*[:=]\s*)(?:bearer\s+)?[^\s,;&]+",
            r"\1[REDACTED]",
            message,
        )
        message = self._secret_pattern.sub(r"\1=[REDACTED]", message)
        # URLs de callback e logs de requisição podem incluir credenciais na
        # query string (especialmente code/state OAuth); não as propagar.
        message = re.sub(
            r"(?i)([?&](?:client_secret|app_secret|access_token|refresh_token|password|secret|code|state|signature|appsecret_proof)=)[^&\s]+",
            r"\1[REDACTED]",
            message,
        )
        import json
        from datetime import datetime, timezone
        payload = {
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": message,
            "request_id": request_id_var.get(),
        }
        if record.exc_info:
            payload["exception_type"] = record.exc_info[0].__name__ if record.exc_info[0] else "Exception"
        return json.dumps(payload, ensure_ascii=False)


class ApiCorsMiddleware:
    """CORS mínimo para /api/desktop/* (front React em outra origem).

    Só libera origens listadas em CORS_ALLOWED_ORIGINS; sem a variável, não faz
    nada (mesma origem ou proxy do Vite). Autenticação é por token Bearer, sem
    cookies, então não há ``Allow-Credentials``.
    """

    def __init__(self, get_response):
        from django.conf import settings
        self.get_response = get_response
        self.allowed = set(getattr(settings, "CORS_ALLOWED_ORIGINS", []) or [])

    def __call__(self, request):
        origin = request.headers.get("Origin", "")
        applies = bool(self.allowed) and origin in self.allowed and request.path.startswith("/api/desktop/")
        if applies and request.method == "OPTIONS":
            from django.http import HttpResponse
            response = HttpResponse(status=204)
        else:
            response = self.get_response(request)
        if applies:
            response["Access-Control-Allow-Origin"] = origin
            response["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
            response["Access-Control-Allow-Methods"] = "GET, POST, PATCH, PUT, DELETE, OPTIONS"
            response["Access-Control-Max-Age"] = "600"
            response["Vary"] = "Origin"
        return response
