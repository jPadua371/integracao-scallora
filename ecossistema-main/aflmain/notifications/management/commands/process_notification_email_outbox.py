from django.core.management.base import BaseCommand

from notifications.services import process_notification_email_outbox


class Command(BaseCommand):
    help = "Processa a fila persistente de e-mails de alertas de prejuízo (RF016)."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=50)

    def handle(self, *args, **options):
        result = process_notification_email_outbox(limit=max(1, min(options["limit"], 500)))
        self.stdout.write(
            self.style.SUCCESS(
                "Fila processada: "
                f"{result['sent']} enviados, {result['deferred']} adiados, "
                f"{result['failed']} falhas de envio."
            )
        )
