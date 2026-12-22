from decimal import Decimal
from unittest.mock import patch

import pytest
from rest_framework.test import APIClient

from parcels.models import Parcel, ParcelType
from parcels.pricing import delivery_cost
from parcels.tasks import register_parcel

URL = "/api/parcels/"


@pytest.mark.parametrize(
    "weight,value,expected",
    [("2.50", "800", "832.50"), ("0.001", "0", "0.05")],
)
def test_delivery_cost(weight, value, expected):
    cost = delivery_cost(Decimal(weight), Decimal(value), Decimal(90))
    assert cost == Decimal(expected)


@pytest.fixture
def parcel_data(db):
    return {
        "name": "Ноутбук",
        "weight_kg": "2.50",
        "type_id": ParcelType.objects.get(name="электроника").pk,
        "content_value_usd": "800.00",
    }


@pytest.mark.parametrize(
    "field,value",
    [("name", " "), ("weight_kg", "0"), ("content_value_usd", "-1"), ("type_id", -1)],
)
def test_invalid_parcel_is_not_queued(parcel_data, field, value):
    parcel_data[field] = value
    with patch("parcels.views.register_parcel.delay") as publish:
        response = APIClient().post(URL, parcel_data, format="json")

    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert field in error["fields"]
    publish.assert_not_called()


def test_queue_unavailable(parcel_data):
    with patch("parcels.views.register_parcel.delay", side_effect=OSError):
        response = APIClient().post(URL, parcel_data, format="json")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "queue_unavailable"


def test_registration_and_session_isolation(parcel_data):
    owner = APIClient()
    other = APIClient()
    with patch("parcels.views.register_parcel.delay") as publish:
        response = owner.post(URL, parcel_data, format="json")
        assert response.status_code == 202
        parcel_id = response.json()["id"]
        publish.assert_called_once()
        assert not Parcel.objects.exists()
        second = other.post(URL, parcel_data, format="json")
        assert second.status_code == 202

    with patch("parcels.tasks.get_usd_rate", return_value=Decimal(90)) as rate:
        for call in publish.call_args_list:
            register_parcel.run(*call.args)
        register_parcel.run(*publish.call_args_list[0].args)
        assert rate.call_count == 2

    assert Parcel.objects.count() == 2
    detail_url = f"{URL}{parcel_id}/"
    detail = owner.get(detail_url)
    assert detail.status_code == 200
    assert detail.json()["delivery_cost_rub"] == "832.50"
    assert detail.json()["parcel_type"]["name"] == "электроника"
    assert owner.get(URL).json()["results"] == [detail.json()]
    assert other.get(detail_url).status_code == 404
    items = other.get(URL).json()["results"]
    assert [item["id"] for item in items] == [second.json()["id"]]


def test_worker_recovers_after_rate_failure(parcel_data):
    client = APIClient()
    with patch("parcels.views.register_parcel.delay") as publish:
        response = client.post(URL, parcel_data, format="json")
    detail = f"{URL}{response.json()['id']}/"
    args = publish.call_args.args
    with patch(
        "parcels.tasks.get_usd_rate", side_effect=[ValueError("USD"), Decimal(90)]
    ):
        with pytest.raises(ValueError, match="USD"):
            register_parcel.run(*args)
        assert client.get(detail).json()["delivery_cost_rub"] == "Не рассчитано"
        register_parcel.run(*args)

    assert Parcel.objects.count() == 1
    assert client.get(detail).json()["delivery_cost_rub"] == "832.50"
