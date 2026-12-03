from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from affiliate_capture.models import AffiliateRuntimeState
from affiliate_capture.services.runtime import AffiliateCaptureWorker


class _ProcessLock:
    """Lock exclusivo por usuário, compatível com Windows e POSIX."""

    def __init__(self, path: Path):
        self.path = path
        self.handle = None

    def acquire(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.handle = self.path.open("a+b")
        try:
            if os.name == "nt":
                import msvcrt
                self.handle.seek(0)
                if self.path.stat().st_size == 0:
                    self.handle.write(b"0")
                    self.handle.flush()
                self.handle.seek(0)
                msvcrt.locking(self.handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (OSError, BlockingIOError):
            self.handle.close()
            self.handle = None
            return False
        return True

    def release(self):
        if not self.handle:
            return
        try:
            if os.name == "nt":
                import msvcrt
                self.handle.seek(0)
                msvcrt.locking(self.handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.handle.fileno(), fcntl.LOCK_UN)
        finally:
            self.handle.close()
            self.handle = None


class Command(BaseCommand):
    help = "Executa a captura de links afiliados Telegram para um superuser do Scallora."

    def add_arguments(self, parser):
        parser.add_argument("--owner-id", type=int, required=True)

    def handle(self, *args, **options):
        owner_id = options["owner_id"]
        from django.contrib.auth import get_user_model
        User = get_user_model()
        if not User.objects.filter(pk=owner_id, is_superuser=True, is_active=True).exists():
            raise CommandError("A captação só pode ser executada por um superuser ativo.")

        root = Path(getattr(settings, "AFFILIATE_CAPTURE_SESSION_DIR", settings.BASE_DIR / "private_data" / "affiliate_capture"))
        if not root.is_absolute():
            root = Path(settings.BASE_DIR) / root
        lock = _ProcessLock(root / f"worker_{owner_id}.lock")
        if not lock.acquire():
            raise CommandError("Já existe um worker de captação ativo para este administrador.")

        state, _ = AffiliateRuntimeState.objects.get_or_create(owner_id=owner_id)
        state.status = "STARTING"
        state.pid = os.getpid()
        state.stop_requested = False
        state.last_error = ""
        state.started_at = timezone.now()
        state.stopped_at = None
        state.save(update_fields=["status", "pid", "stop_requested", "last_error", "started_at", "stopped_at", "updated_at"])
        self.stdout.write(self.style.SUCCESS(f"Iniciando Relay/Affiliate Capture para superuser {owner_id}."))
        try:
            asyncio.run(AffiliateCaptureWorker(owner_id).run())
            state.refresh_from_db()
            state.status = "STOPPED"
            state.last_error = ""
        except KeyboardInterrupt:
            state.status = "STOPPED"
            state.last_error = "Interrompido pelo operador."
        except Exception as exc:
            state.status = "ERROR"
            state.last_error = f"{type(exc).__name__}: {exc}"[:4000]
            state.save(update_fields=["status", "last_error", "updated_at"])
            raise CommandError(state.last_error) from exc
        finally:
            state.refresh_from_db()
            state.status = state.status if state.status == "ERROR" else "STOPPED"
            state.pid = None
            state.stop_requested = False
            state.auth_input = ""
            state.stopped_at = timezone.now()
            state.save(update_fields=["status", "pid", "stop_requested", "auth_input", "stopped_at", "updated_at"])
            lock.release()
        self.stdout.write(self.style.SUCCESS("Worker de captação encerrado."))
