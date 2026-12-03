"""ASGI entrypoint: HTTP Django + WebSocket metrics channel."""
import os
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.append(str(BASE))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "aflmain.settings")

from django.core.asgi import get_asgi_application
from channels.auth import AuthMiddlewareStack
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.security.websocket import AllowedHostsOriginValidator

# Inicialize Django antes de importar consumers que carregam modelos.
django_asgi_app = get_asgi_application()
from core.routing import websocket_urlpatterns

application = ProtocolTypeRouter({
    "http": django_asgi_app,
    "websocket": AllowedHostsOriginValidator(
        AuthMiddlewareStack(URLRouter(websocket_urlpatterns))
    ),
})
