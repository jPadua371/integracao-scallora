from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth import get_user_model

from notifications.services import evaluate_all_users_financial_notifications, evaluate_user_financial_notifications


class Command(BaseCommand):
    help = "Avalia alertas mensais de prejuízo e meta com base no ROI Manager."

    def add_arguments(self, parser):
        parser.add_argument("--user-id", type=int, help="Avalia somente a conta informada.")

    def handle(self, *args, **options):
        user_id = options.get("user_id")
        if user_id:
            user = get_user_model().objects.filter(pk=user_id).first()
            if user is None:
                raise CommandError("Usuário não encontrado.")
            result = evaluate_user_financial_notifications(user)
            self.stdout.write(self.style.SUCCESS(f"Avaliação do usuário {user_id}: {result['status']}"))
            return

        results = evaluate_all_users_financial_notifications()
        self.stdout.write(self.style.SUCCESS(f"Contas avaliadas: {len(results)}"))
        for result in results:
            self.stdout.write(f"{result.get('period', '—')}: {result['status']}")
