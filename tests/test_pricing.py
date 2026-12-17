from decimal import Decimal
from io import StringIO
from unittest.mock import patch

import httpx
import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from redis.exceptions import RedisError

from parcels import pricing
from parcels.tasks import calculate_delivery, save_cost


@pytest.fixture
def cache():
    with patch("parcels.pricing.cache") as mock:
        mock.get.return_value = None
        yield mock


@pytest.fixture
def cbr():
    with patch("parcels.pricing.httpx.get") as get:
        get.return_value = httpx.Response(
            200,
            request=httpx.Request("GET", pricing.RATE_URL),
            json={"Valute": {"USD": {"Value": 902.35, "Nominal": 10}}},
        )
        yield get


def test_cached_rate(cache, cbr):
    cache.get.return_value = "91.2345"
    assert pricing.get_usd_rate() == Decimal("91.2345")
    cache.get.assert_called_once_with(pricing.RATE_KEY)
    cbr.assert_not_called()


def test_rate_cached_for_one_hour(cache, cbr):
    assert pricing.get_usd_rate() == Decimal("90.235")
    cbr.assert_called_once_with(pricing.RATE_URL, timeout=5)
    cache.set.assert_called_once_with(pricing.RATE_KEY, "90.235", ex=3600)


def test_redis_outage(cache, cbr):
    cache.get.side_effect = RedisError
    cache.set.side_effect = RedisError
    assert pricing.get_usd_rate() == Decimal("90.235")
    cbr.assert_called_once()


@pytest.mark.parametrize("value,nominal", [(0, 1), (-1, 1), ("NaN", 1), (90, 0)])
def test_bad_rate_is_not_cached(cache, cbr, value, nominal):
    cbr.return_value = httpx.Response(
        200,
        request=httpx.Request("GET", pricing.RATE_URL),
        json={"Valute": {"USD": {"Value": value, "Nominal": nominal}}},
    )
    with pytest.raises(ValueError):
        pricing.get_usd_rate()
    cache.set.assert_not_called()


def test_manual_calculation(create_parcel):
    pending = create_parcel("Куртка")
    another = create_parcel("Шарф")
    ready = create_parcel("Пальто", cost=500)
    output = StringIO()
    with patch("parcels.tasks.get_usd_rate", return_value=Decimal(90)) as rate:
        call_command("calculate_delivery", stdout=output)
        assert "Рассчитано посылок: 2" in output.getvalue()
        assert calculate_delivery() == 0
        rate.assert_called_once()

    for parcel in (pending, another, ready):
        parcel.refresh_from_db()
    assert pending.delivery_cost_rub == another.delivery_cost_rub == Decimal("832.50")
    assert ready.delivery_cost_rub == 500
    assert save_cost(pending, Decimal(100)) == 0


def test_cbr_timeout_leaves_parcel_pending(create_parcel, cache, cbr):
    parcel = create_parcel("Куртка")
    cbr.side_effect = httpx.ReadTimeout("timeout")
    with pytest.raises(CommandError, match="Ошибка получения курса"):
        call_command("calculate_delivery")
    parcel.refresh_from_db()
    assert parcel.delivery_cost_rub is None
    cache.set.assert_not_called()
