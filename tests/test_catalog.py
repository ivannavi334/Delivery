import pytest
from rest_framework.test import APIClient

from parcels.models import ParcelType

URL = "/api/parcels/"


@pytest.mark.django_db
def test_parcel_types():
    response = APIClient().get("/api/parcel-types/")
    assert response.status_code == 200
    types = response.json()
    assert [item["name"] for item in types] == ["одежда", "электроника", "разное"]
    assert types == list(ParcelType.objects.order_by("id").values("id", "name"))


def test_new_session_has_empty_list():
    response = APIClient().get(URL)
    assert response.status_code == 200
    assert response.json() == {
        "count": 0,
        "next": None,
        "previous": None,
        "results": [],
    }


def test_pending_parcel(owner, create_parcel):
    parcel = create_parcel("Куртка")
    response = owner.get(f"{URL}{parcel.pk}/")
    assert response.status_code == 200
    assert response.json() == {
        "id": str(parcel.pk),
        "name": "Куртка",
        "weight_kg": "2.500",
        "content_value_usd": "800.00",
        "parcel_type": {"id": parcel.parcel_type_id, "name": "одежда"},
        "delivery_cost_rub": "Не рассчитано",
    }


@pytest.mark.parametrize(
    "clothes_only,calculated,expected",
    [
        (True, None, {"Куртка", "Шарф"}),
        (False, "true", {"Шарф", "Телефон"}),
        (False, "false", {"Куртка", "Книга"}),
        (True, "true", {"Шарф"}),
        (True, "false", {"Куртка"}),
    ],
)
def test_filters(owner, create_parcel, clothes_only, calculated, expected):
    jacket = create_parcel("Куртка")
    create_parcel("Шарф", cost=0)
    create_parcel("Телефон", "электроника", cost=200)
    create_parcel("Книга", "разное")
    params = {}
    if clothes_only:
        params["type_id"] = jacket.parcel_type_id
    if calculated is not None:
        params["calculated"] = calculated

    response = owner.get(URL, params)
    assert response.status_code == 200
    assert response.json()["count"] == len(expected)
    assert {item["name"] for item in response.json()["results"]} == expected


@pytest.mark.parametrize("params", [{"type_id": 0}, {"calculated": "wrong"}])
def test_bad_filters(owner, params):
    response = owner.get(URL, params)
    assert response.status_code == 400
    assert response.json()["error"]["fields"].keys() == params.keys()


def test_pagination(owner, create_parcel):
    ids = sorted(str(create_parcel(str(i)).pk) for i in range(11))
    first = owner.get(URL).json()
    assert first["count"] == 11
    assert first["previous"] is None
    assert first["next"].endswith("?page=2")
    assert [item["id"] for item in first["results"]] == ids[:10]

    second = owner.get(first["next"]).json()
    assert second["next"] is None
    assert second["previous"].endswith(URL)
    assert [item["id"] for item in second["results"]] == ids[10:]
    assert owner.get(URL, {"page": 3}).status_code == 404
