from uuid import uuid4

import pytest
from rest_framework.test import APIClient

from parcels.models import Parcel, ParcelType


@pytest.fixture
def owner(db):
    client = APIClient()
    session = client.session
    session["parcel_owner_id"] = str(uuid4())
    session.save()
    return client


@pytest.fixture
def create_parcel(owner):
    def create(name, kind="одежда", cost=None):
        return Parcel.objects.create(
            owner_id=owner.session["parcel_owner_id"],
            name=name,
            parcel_type=ParcelType.objects.get(name=kind),
            weight_kg="2.50",
            content_value_usd="800.00",
            delivery_cost_rub=cost,
        )

    return create
