import uuid
from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models


class ParcelType(models.Model):
    """Тип посылки в справочнике."""

    name = models.CharField(max_length=50, unique=True)


class Parcel(models.Model):
    """Посылка, зарегистрированная в анонимной сессии."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner_id = models.UUIDField(db_index=True, editable=False)
    name = models.CharField(max_length=200)
    parcel_type = models.ForeignKey(ParcelType, on_delete=models.PROTECT)
    weight_kg = models.DecimalField(
        max_digits=10,
        decimal_places=3,
        validators=[MinValueValidator(Decimal("0.001"))],
    )
    content_value_usd = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal(0))]
    )
    delivery_cost_rub = models.DecimalField(max_digits=18, decimal_places=2, null=True)
