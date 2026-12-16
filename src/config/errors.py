import logging

from django.http import JsonResponse
from drf_spectacular.utils import inline_serializer
from rest_framework import serializers
from rest_framework.exceptions import APIException
from rest_framework.response import Response
from rest_framework.views import exception_handler, set_rollback

logger = logging.getLogger(__name__)


class ServiceUnavailable(APIException):
    status_code = 503


class ErrorResponseSerializer(serializers.Serializer):
    error = inline_serializer(
        "ApiError",
        fields={
            "code": serializers.CharField(),
            "message": serializers.CharField(),
            "fields": serializers.DictField(required=False),
        },
    )


def api_not_found(get_response):
    """Вернуть JSON для неизвестных адресов API, которые не попали в DRF."""

    def middleware(request):
        response = get_response(request)
        if (
            response.status_code == 404
            and request.path.startswith("/api/")
            and not request.resolver_match
        ):
            return JsonResponse(
                {"error": {"code": "not_found", "message": "Маршрут не найден."}},
                status=404,
            )
        return response

    return middleware


def api_exception_handler(exc: Exception, context: dict) -> Response:
    """Сохранить статус и заголовки DRF, привести ошибки к общему формату."""
    response = exception_handler(exc, context)
    if response is None:
        set_rollback()
        response = Response(status=500)
    status = response.status_code
    error: dict = {}
    if isinstance(exc, serializers.ValidationError):
        code, message = "validation_error", "Проверьте значения полей."
        error["fields"] = response.data
    elif isinstance(exc, ServiceUnavailable):
        code, message = str(exc.get_codes()), str(exc.detail)
    else:
        code, message = {
            400: ("parse_error", "Некорректный JSON."),
            404: ("not_found", "Объект или страница не найдены."),
            405: ("method_not_allowed", "Метод не поддерживается."),
            406: ("not_acceptable", "Запрошенный формат ответа недоступен."),
            415: ("unsupported_media_type", "Отправьте данные в формате JSON."),
            500: ("internal_error", "Внутренняя ошибка сервера."),
        }.get(status, ("request_error", "Не удалось выполнить запрос."))
    request = context["request"]
    logger.log(
        logging.ERROR if status >= 500 else logging.WARNING,
        "%s %s status=%s code=%s cause=%s",
        request.method,
        request.path,
        status,
        code,
        type(exc.__cause__ or exc).__name__,
    )
    response.data = {"error": {"code": code, "message": message, **error}}
    return response
