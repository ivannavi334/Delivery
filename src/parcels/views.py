from uuid import uuid4

from rest_framework import status
from rest_framework.decorators import api_view, parser_classes
from rest_framework.generics import ListAPIView
from rest_framework.parsers import JSONParser
from rest_framework.request import Request
from rest_framework.response import Response

from .models import ParcelType
from .serializers import ParcelRegistrationSerializer, ParcelTypeSerializer


class ParcelTypeListView(ListAPIView):
    """Возвращает типы посылок в порядке их идентификаторов."""

    queryset = ParcelType.objects.order_by("id")
    serializer_class = ParcelTypeSerializer


@api_view(["POST"])
@parser_classes([JSONParser])
def register_parcel(request: Request) -> Response:
    """Регистрирует посылку и возвращает её UUID."""
    serializer = ParcelRegistrationSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(
            {"error": {"code": "validation_error", "fields": serializer.errors}},
            status=status.HTTP_400_BAD_REQUEST,
        )
    session = request.session
    if "parcel_owner_id" not in session:
        session["parcel_owner_id"] = str(uuid4())
    parcel = serializer.save(owner_id=session["parcel_owner_id"])
    return Response({"id": parcel.pk}, status=status.HTTP_201_CREATED)
