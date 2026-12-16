import logging
from decimal import Decimal, DecimalException

import httpx
from celery import shared_task
from django.db import OperationalError

from .models import Parcel
from .pricing import delivery_cost, get_usd_rate

logger = logging.getLogger(__name__)


@shared_task(
    acks_late=True,
    reject_on_worker_lost=True,
    autoretry_for=(
        OperationalError,
        httpx.HTTPError,
        DecimalException,
        ValueError,
        KeyError,
        TypeError,
    ),
    retry_backoff=10,
    max_retries=5,
)
def register_parcel(parcel_id: str, owner_id: str, data: dict) -> None:
    """Сохранить посылку один раз и рассчитать доставку при наличии курса."""
    parcel, created = Parcel.objects.get_or_create(
        pk=parcel_id,
        defaults={
            "owner_id": owner_id,
            "name": data["name"],
            "parcel_type_id": data["type_id"],
            "weight_kg": Decimal(data["weight_kg"]),
            "content_value_usd": Decimal(data["content_value_usd"]),
        },
    )
    if created:
        logger.info("Посылка %s сохранена", parcel_id)
    if parcel.delivery_cost_rub is not None:
        return
    try:
        rate = get_usd_rate()
    except (httpx.HTTPError, DecimalException, ValueError, KeyError, TypeError) as exc:
        logger.warning(
            "Посылка %s: ошибка курса USD (%s)", parcel_id, type(exc).__name__
        )
        raise
    if save_cost(parcel, rate):
        logger.info("Рассчитана доставка посылки %s", parcel_id)


def save_cost(parcel: Parcel, rate: Decimal) -> int:
    """Обновить стоимость, только пока она не рассчитана другим воркером."""
    cost = delivery_cost(parcel.weight_kg, parcel.content_value_usd, rate)
    return Parcel.objects.filter(pk=parcel.pk, delivery_cost_rub__isnull=True).update(
        delivery_cost_rub=cost
    )


@shared_task
def calculate_delivery() -> int:
    """Рассчитать доставку по одному курсу для всех посылок без расчёта."""
    pending = Parcel.objects.filter(delivery_cost_rub__isnull=True)
    if not pending.exists():
        return 0
    rate = get_usd_rate()
    updated = 0
    for parcel in pending.iterator():
        updated += save_cost(parcel, rate)
    logger.info("Рассчитана доставка для %d посылок", updated)
    return updated
