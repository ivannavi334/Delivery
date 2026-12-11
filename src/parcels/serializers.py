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
