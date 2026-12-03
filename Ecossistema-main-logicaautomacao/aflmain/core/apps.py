from django.apps import AppConfig


class CoreConfig(AppConfig):
    name = "core"

    def ready(self):
        from . import data_provenance_signals  # noqa: F401
        from . import metrics_realtime_signals  # noqa: F401
