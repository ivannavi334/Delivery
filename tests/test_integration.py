import os
import subprocess
from decimal import Decimal
from time import monotonic, sleep
from unittest.mock import patch
from uuid import uuid4

import httpx
import pytest
from celery.contrib.testing.worker import start_worker
from redis import Redis
from rest_framework.test import APIClient

from config.celery import app
from parcels import pricing
from parcels.models import Parcel, ParcelType
from support import search

pytestmark = pytest.mark.integration


@pytest.fixture(scope="session")
def services():
    project = f"delivery-test-{uuid4().hex}"
    password = uuid4().hex

    def compose(*args):
        return subprocess.check_output(
            ["docker", "compose", "-p", project, "-f", "tests/compose.yaml", *args],
            env={**os.environ, "TEST_PASSWORD": password},
            text=True,
        ).strip()

    try:
        compose("up", "-d", "--wait", "--wait-timeout", "90")
        broker = compose("port", "rabbitmq", "5672")
        redis = compose("port", "redis", "6379")
        qdrant = compose("port", "qdrant", "6333")
        yield {
            "broker": f"amqp://tester:{password}@{broker}//",
            "redis": f"redis://{redis}/0",
            "collection": f"http://{qdrant}/collections/test_rules",
        }
    finally:
        compose("down", "-v")


@pytest.mark.django_db(transaction=True)
def test_rabbitmq_worker(services, monkeypatch):
    monkeypatch.setenv("CELERY_BROKER_URL", services["broker"])
    monkeypatch.setenv("CELERY_BROKER_READ_URL", services["broker"])
    monkeypatch.setenv("CELERY_BROKER_WRITE_URL", services["broker"])
    client = APIClient()
    kind, _ = ParcelType.objects.get_or_create(name="электроника")
    data = {
        "name": "Ноутбук",
        "type_id": kind.pk,
        "weight_kg": "2.5",
        "content_value_usd": "800",
    }
    with (
        patch("parcels.tasks.get_usd_rate", return_value=Decimal(90)),
        start_worker(app, pool="solo", perform_ping_check=False),
    ):
        response = client.post("/api/parcels/", data, format="json")
        assert response.status_code == 202
        pk = response.json()["id"]
        deadline = monotonic() + 15
        while not Parcel.objects.filter(
            pk=pk, delivery_cost_rub__isnull=False
        ).exists():
            if monotonic() > deadline:
                pytest.fail("Воркер не рассчитал доставку за 15 секунд")
            sleep(0.1)
        assert client.get(f"/api/parcels/{pk}/").json()["delivery_cost_rub"] == "832.50"


def test_real_redis(services, monkeypatch):
    with Redis.from_url(services["redis"], decode_responses=True) as cache:
        monkeypatch.setattr(pricing, "cache", cache)
        response = httpx.Response(
            200,
            request=httpx.Request("GET", pricing.RATE_URL),
            json={"Valute": {"USD": {"Value": 90.25, "Nominal": 1}}},
        )
        with patch("parcels.pricing.httpx.get", return_value=response) as get:
            assert pricing.get_usd_rate() == Decimal("90.25")
            assert pricing.get_usd_rate() == Decimal("90.25")
            get.assert_called_once()
        assert 0 < cache.ttl(pricing.RATE_KEY) <= 3600


def test_vector_search_and_reindex(services, monkeypatch):
    monkeypatch.setattr(search, "COLLECTION", services["collection"])
    chunks = search.load_chunks()
    assert search.index_rules() == len(chunks)
    rules = search.search_rules("Можно ли отправить ноутбук?", limit=1)
    assert len(rules) == 1
    text, score = rules[0]
    assert "ноутбук" in text.lower()
    assert score >= 0.80

    monkeypatch.setattr(search, "load_chunks", lambda: ["Новые правила"])
    assert search.index_rules() == 1
    results = search.search_rules("Можно ли отправить ноутбук?")
    assert [text for text, _ in results] == ["Новые правила"]
