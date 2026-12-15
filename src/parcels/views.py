from uuid import UUID, uuid4

from django.db.models import QuerySet
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view, parser_classes
from rest_framework.generics import ListAPIView
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import JSONParser
from rest_framework.request import Request
from rest_framework.response import Response

from .models import Parcel, ParcelType
from .serializers import (
    ParcelFilterSerializer,
    ParcelReadSerializer,
    ParcelRegistrationSerializer,
    ParcelTypeSerializer,
)


class ParcelTypeListView(ListAPIView):
    """Возвращает типы посылок в порядке их идентификаторов."""

    queryset = ParcelType.objects.order_by("id")
    serializer_class = ParcelTypeSerializer


class ParcelPagination(PageNumberPagination):
    page_size = 10


def session_parcels(request: Request) -> QuerySet[Parcel]:
    """Ограничивает оба запроса чтения посылками текущей сессии."""
    owner_id = request.session.get("parcel_owner_id")
    if owner_id is None:
        return Parcel.objects.none()
    return Parcel.objects.filter(owner_id=owner_id).select_related("parcel_type")


def list_parcels(request: Request) -> Response:
    filters = ParcelFilterSerializer(data=request.query_params.dict())
    if not filters.is_valid():
        return Response(
            {"error": {"code": "validation_error", "fields": filters.errors}},
            status=400,
        )
    parcels = session_parcels(request).order_by("id")
    values = filters.validated_data
    if "type_id" in values:
        parcels = parcels.filter(parcel_type_id=values["type_id"])
    if "calculated" in values:
        parcels = parcels.filter(delivery_cost_rub__isnull=not values["calculated"])
    paginator = ParcelPagination()
    page = paginator.paginate_queryset(parcels, request)
    return paginator.get_paginated_response(ParcelReadSerializer(page, many=True).data)


@api_view(["GET"])
def parcel_detail(request: Request, parcel_id: UUID) -> Response:
    parcel = get_object_or_404(session_parcels(request), pk=parcel_id)
    return Response(ParcelReadSerializer(parcel).data)


@api_view(["GET", "POST"])
@parser_classes([JSONParser])
def parcel_collection(request: Request) -> Response:
    """Возвращает список посылок или регистрирует новую."""
    if request.method in ("GET", "HEAD"):
        return list_parcels(request)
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
