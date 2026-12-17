from rest_framework import serializers

from .models import Parcel, ParcelType


class ParcelTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = ParcelType
        fields = ("id", "name")


class ParcelRegistrationSerializer(serializers.ModelSerializer):
    type_id = serializers.PrimaryKeyRelatedField(
        source="parcel_type", queryset=ParcelType.objects.all()
    )

    class Meta:
        model = Parcel
        fields = ("name", "weight_kg", "type_id", "content_value_usd")


class ParcelReadSerializer(serializers.ModelSerializer):
    parcel_type = ParcelTypeSerializer()
    delivery_cost_rub = serializers.SerializerMethodField()

    class Meta:
        model = Parcel
        fields = (
            "id",
            "name",
            "weight_kg",
            "parcel_type",
            "content_value_usd",
            "delivery_cost_rub",
        )

    def get_delivery_cost_rub(self, parcel: Parcel) -> str:
        if parcel.delivery_cost_rub is None:
            return "Не рассчитано"
        return format(parcel.delivery_cost_rub, ".2f")


class ParcelFilterSerializer(serializers.Serializer):
    type_id = serializers.IntegerField(min_value=1, max_value=2**63 - 1, required=False)
    calculated = serializers.BooleanField(required=False)
