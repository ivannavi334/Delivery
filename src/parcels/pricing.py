import logging
import os
from decimal import ROUND_HALF_UP, Decimal

import httpx
from redis import Redis
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)
RATE_URL = "https://www.cbr-xml-daily.ru/daily_json.js"
RATE_KEY = "delivery:usd_rub"
cache = Redis.from_url(
    os.getenv("REDIS_URL", "redis://127.0.0.1:6380/0"),
    decode_responses=True,
    socket_timeout=2,
)


def delivery_cost(
    weight_kg: Decimal, content_value_usd: Decimal, rate: Decimal
) -> Decimal:
    """Рассчитать стоимость доставки в рублях с округлением до копеек."""
    base = weight_kg * Decimal("0.5") + content_value_usd * Decimal("0.01")
    return (base * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def get_usd_rate() -> Decimal:
    """Получить цену одного доллара в рублях и сохранить на час."""
    try:
        cached = cache.get(RATE_KEY)
        if isinstance(cached, str):
            return Decimal(cached)
    except RedisError:
        logger.warning("Не удалось прочитать курс из Redis", exc_info=True)

    response = httpx.get(RATE_URL, timeout=5)
    response.raise_for_status()
    usd = response.json(parse_float=Decimal)["Valute"]["USD"]
    value = Decimal(str(usd["Value"]))
    nominal = Decimal(str(usd["Nominal"]))
    if not value.is_finite() or not nominal.is_finite() or min(value, nominal) <= 0:
        raise ValueError("Некорректный курс USD")
    rate = value / nominal
    try:
        cache.set(RATE_KEY, str(rate), ex=3600)
    except RedisError:
        logger.warning("Не удалось записать курс в Redis", exc_info=True)
    return rate
