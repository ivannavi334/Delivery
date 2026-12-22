from decimal import DecimalException

import httpx
from django.core.management.base import BaseCommand, CommandError

from ...tasks import calculate_delivery


class Command(BaseCommand):
    help = "Рассчитать доставку для всех посылок без стоимости доставки."

    def handle(self, *args, **options):
        try:
            count = calculate_delivery()
        except (
            httpx.HTTPError,
            ValueError,
            KeyError,
            TypeError,
            DecimalException,
        ) as exc:
            raise CommandError(f"Ошибка получения курса USD: {exc}") from exc
        self.stdout.write(f"Рассчитано посылок: {count}")
