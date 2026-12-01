from django.core.management.base import BaseCommand, CommandError

from reports.services import process_pending_reports


class Command(BaseCommand):
    help = "Processa relatórios PDF pendentes e recupera jobs travados."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=25, help="Máximo de relatórios por execução.")
        parser.add_argument("--requeue-stale-minutes", type=int, default=60, help="Reenfileira jobs em processamento há mais tempo que este limite.")

    def handle(self, *args, **options):
        if options["limit"] < 1 or options["requeue_stale_minutes"] < 1:
            raise CommandError("--limit e --requeue-stale-minutes devem ser maiores que zero.")
        result = process_pending_reports(
            limit=options["limit"],
            requeue_stale_minutes=options["requeue_stale_minutes"],
        )
        self.stdout.write(self.style.SUCCESS(
            "Relatórios encontrados: {found}; concluídos: {completed}; falhos/ignorados: {failed_or_skipped}.".format(**result)
        ))
