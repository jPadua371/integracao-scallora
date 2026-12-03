"""Publicação de invalidações de métricas para WebSocket autenticado."""
import logging

from django.utils import timezone

logger = logging.getLogger(__name__)


def publish_metrics_changed(user_id, source="data_update"):
    """Notifica apenas o grupo privado do usuário; falha de WS não desfaz gravação."""
    if not user_id:
        return False
    try:
        from asgiref.sync import async_to_sync
        from channels.layers import get_channel_layer
        layer = get_channel_layer()
        if layer is None:
            return False
        async_to_sync(layer.group_send)(
            f"scallora_metrics_user_{int(user_id)}",
            {
                "type": "metrics_changed",
                "payload": {
                    "source": str(source)[:80],
                    "updated_at": timezone.now().isoformat(),
                },
            },
        )
        return True
    except Exception:
        logger.exception("metrics_websocket_publish_failed")
        return False
