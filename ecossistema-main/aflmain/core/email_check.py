"""Verificação de existência do domínio de um e-mail (DNS MX/A).

Não há como provar que a *caixa* existe sem enviar um e-mail, mas dá para
recusar domínios que não existem ou não recebem e-mail (ex.: ``gmail.con``,
``hotmail.cm``). Se o DNS estiver indisponível, o e-mail é aceito: a checagem
nunca deve impedir um cadastro legítimo por falha de rede.
"""
from __future__ import annotations

import logging
import socket

from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)

# Domínios muito comuns: dispensam consulta DNS.
_KNOWN_DOMAINS = frozenset({
    "gmail.com", "googlemail.com", "hotmail.com", "hotmail.com.br", "outlook.com",
    "outlook.com.br", "live.com", "msn.com", "yahoo.com", "yahoo.com.br",
    "icloud.com", "me.com", "uol.com.br", "bol.com.br", "terra.com.br",
    "ig.com.br", "proton.me", "protonmail.com",
})

# Serviços de e-mail descartável mais usados.
_DISPOSABLE_DOMAINS = frozenset({
    "mailinator.com", "10minutemail.com", "guerrillamail.com", "tempmail.com",
    "temp-mail.org", "yopmail.com", "trashmail.com", "sharklasers.com",
    "getnada.com", "dispostable.com", "maildrop.cc", "throwawaymail.com",
})

_CACHE_SECONDS = 6 * 60 * 60
_TIMEOUT = 3.0

DOMAIN_NOT_FOUND = "Esse domínio de e-mail não existe. Confira o que vem depois do @."
DOMAIN_DISPOSABLE = "Use um e-mail permanente. E-mails temporários não são aceitos."


def _domain_resolves(domain: str) -> bool | None:
    """True se o domínio recebe e-mail, False se não existe, None se não deu para saber."""
    try:
        import dns.exception
        import dns.resolver
    except ImportError:  # pragma: no cover - dnspython é dependência declarada
        try:
            socket.getaddrinfo(domain, None)
            return True
        except socket.gaierror:
            return None  # sem dnspython não dá para diferenciar "não existe" de "sem rede"

    resolver = dns.resolver.Resolver()
    resolver.lifetime = _TIMEOUT
    resolver.timeout = _TIMEOUT
    try:
        answer = resolver.resolve(domain, "MX")
        # MX nulo (RFC 7505): o domínio declara que não recebe e-mail.
        if all(str(r.exchange) == "." for r in answer):
            return False
        return True
    except dns.resolver.NXDOMAIN:
        return False
    except dns.resolver.NoAnswer:
        pass  # sem MX: pela RFC 5321 o registro A/AAAA serve de destino
    except (dns.resolver.NoNameservers, dns.exception.Timeout, dns.resolver.LifetimeTimeout):
        return None
    except dns.exception.DNSException:
        return None

    for rtype in ("A", "AAAA"):
        try:
            resolver.resolve(domain, rtype)
            return True
        except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer):
            continue
        except dns.exception.DNSException:
            return None
    return False


def email_domain_error(email: str) -> str | None:
    """Mensagem de erro se o domínio do e-mail for inválido; ``None`` se estiver ok."""
    domain = (email or "").rsplit("@", 1)[-1].strip().lower().rstrip(".")
    if not domain:
        return None
    if domain in _DISPOSABLE_DOMAINS:
        return DOMAIN_DISPOSABLE
    if not getattr(settings, "EMAIL_DOMAIN_CHECK", True) or domain in _KNOWN_DOMAINS:
        return None

    key = f"email-domain:{domain}"
    cached = cache.get(key)
    if cached is None:
        result = _domain_resolves(domain)
        if result is None:
            logger.info("Não foi possível verificar o domínio de e-mail %s (DNS indisponível).", domain)
            return None
        cached = "ok" if result else "missing"
        cache.set(key, cached, _CACHE_SECONDS)
    return DOMAIN_NOT_FOUND if cached == "missing" else None
