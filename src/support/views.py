import logging

import httpx
from drf_spectacular.utils import OpenApiExample, extend_schema, inline_serializer
from rest_framework import serializers
from rest_framework.decorators import api_view, parser_classes
from rest_framework.parsers import JSONParser
from rest_framework.request import Request
from rest_framework.response import Response

from config.errors import ErrorResponseSerializer, ServiceUnavailable

from .assistant import NO_ANSWER, SupportUnavailable, answer_question

logger = logging.getLogger(__name__)


class QuestionSerializer(serializers.Serializer):
    question = serializers.CharField(max_length=1000)


@extend_schema(
    summary="Задать вопрос о доставке",
    description="При наличии подходящих правил запрос расходует баланс OpenAI API.",
    request=QuestionSerializer,
    examples=[
        OpenApiExample(
            "Вес", request_only=True, value={"question": "Какие ограничения на вес?"}
        )
    ],
    responses={
        200: inline_serializer(
            "SupportAnswer", fields={"answer": serializers.CharField()}
        ),
        400: ErrorResponseSerializer,
        503: ErrorResponseSerializer,
    },
)
@api_view(["POST"])
@parser_classes([JSONParser])
def ask_support(request: Request) -> Response:
    """Ответить на вопрос по правилам доставки."""
    serializer = QuestionSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    try:
        answer = answer_question(serializer.validated_data["question"])
    except (SupportUnavailable, httpx.HTTPError, OSError, ValueError) as exc:
        raise ServiceUnavailable(
            "Помощник временно недоступен.", code="support_unavailable"
        ) from exc
    logger.info("Запрос поддержки обработан, ответ найден=%s", answer != NO_ANSWER)
    return Response({"answer": answer})
