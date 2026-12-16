import logging
from uuid import UUID, uuid4

from amqp.exceptions import AMQPError
from django.db.models import QuerySet
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import (
    OpenApiExample,
    OpenApiParameter,
    extend_schema,
    inline_serializer,
)
from kombu.exceptions import OperationalError
from rest_framework import serializers, status
from rest_framework.decorators import api_view, parser_classes
from rest_framework.generics import ListAPIView
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import JSONParser
from rest_framework.request import Request
from rest_framework.response import Response

from config.errors import ErrorResponseSerializer, ServiceUnavailable

from .models import Parcel, ParcelType
from .serializers import (
    ParcelFilterSerializer,
    ParcelReadSerializer,
    ParcelRegistrationSerializer,
    ParcelTypeSerializer,
)
from .tasks import register_parcel

logger = logging.getLogger(__name__)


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
    filters.is_valid(raise_exception=True)
    parcels = session_parcels(request).order_by("id")
    values = filters.validated_data
    if "type_id" in values:
        parcels = parcels.filter(parcel_type_id=values["type_id"])
    if "calculated" in values:
        parcels = parcels.filter(delivery_cost_rub__isnull=not values["calculated"])
    paginator = ParcelPagination()
    page = paginator.paginate_queryset(parcels, request)
    return paginator.get_paginated_response(ParcelReadSerializer(page, many=True).data)


@extend_schema(
    summary="Получить свою посылку по UUID",
    responses={200: ParcelReadSerializer, 404: ErrorResponseSerializer},
)
@api_view(["GET"])
def parcel_detail(request: Request, parcel_id: UUID) -> Response:
    parcel = get_object_or_404(session_parcels(request), pk=parcel_id)
    return Response(ParcelReadSerializer(parcel).data)


@extend_schema(
    methods=["GET"],
    operation_id="parcels_list",
    summary="Показать свои посылки по 10 на странице",
    parameters=[ParcelFilterSerializer, OpenApiParameter("page", int)],
    responses={
        200: inline_serializer(
            "ParcelPage",
            fields={
                "count": serializers.IntegerField(),
                "next": serializers.URLField(allow_null=True),
                "previous": serializers.URLField(allow_null=True),
                "results": ParcelReadSerializer(many=True),
            },
        ),
        400: ErrorResponseSerializer,
        404: ErrorResponseSerializer,
    },
)
@extend_schema(
    methods=["POST"],
    summary="Зарегистрировать посылку",
    description="После ответа 202 дождитесь обработки воркером. До неё запрос по UUID может вернуть 404.",
    request=ParcelRegistrationSerializer,
    examples=[
        OpenApiExample(
            "Ноутбук",
            request_only=True,
            value={
                "name": "Ноутбук",
                "type_id": 2,
                "weight_kg": "2.50",
                "content_value_usd": "800.00",
            },
        )
    ],
    responses={
        202: inline_serializer(
            "AcceptedParcel", fields={"id": serializers.UUIDField()}
        ),
        400: ErrorResponseSerializer,
        503: ErrorResponseSerializer,
    },
)
@api_view(["GET", "POST"])
@parser_classes([JSONParser])
def parcel_collection(request: Request) -> Response:
    """Возвращает список посылок или регистрирует новую."""
    if request.method in ("GET", "HEAD"):
        return list_parcels(request)
    serializer = ParcelRegistrationSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    session = request.session
    if "parcel_owner_id" not in session:
        session["parcel_owner_id"] = str(uuid4())
    parcel_id = str(uuid4())
    try:
        register_parcel.delay(
            parcel_id, session["parcel_owner_id"], dict(serializer.data)
        )
    except (OperationalError, AMQPError, OSError) as exc:
        raise ServiceUnavailable(
            "Очередь недоступна", code="queue_unavailable"
        ) from exc
    logger.info("Посылка %s отправлена в очередь", parcel_id)
    return Response({"id": parcel_id}, status=status.HTTP_202_ACCEPTED)
