from unittest.mock import patch

import pytest
from rest_framework.test import APIClient


@pytest.mark.parametrize(
    "method,url,content_type,status,code",
    [
        ("POST", "/api/parcels/", "application/json", 400, "parse_error"),
        ("POST", "/api/parcels/", "text/plain", 415, "unsupported_media_type"),
        ("DELETE", "/api/parcels/", "application/json", 405, "method_not_allowed"),
        ("GET", "/api/unknown/", "application/json", 404, "not_found"),
    ],
)
def test_api_errors(method, url, content_type, status, code):
    response = APIClient().generic(method, url, data=b"{", content_type=content_type)
    assert response.status_code == status
    error = response.json()["error"]
    assert error["code"] == code
    assert error["message"]


def test_unexpected_error_is_logged_without_private_data():
    with (
        patch("support.views.answer_question", side_effect=RuntimeError("private")),
        patch("config.errors.logger") as logger,
    ):
        response = APIClient().post(
            "/api/support/questions/", {"question": "secret"}, format="json"
        )
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "private" not in response.content.decode()
    logger.log.assert_called_once()
    assert "RuntimeError" in logger.log.call_args.args
    assert "secret" not in str(logger.log.call_args)
    assert "private" not in str(logger.log.call_args)


def test_swagger_and_schema():
    client = APIClient()
    assert client.get("/api/docs/").status_code == 200
    response = client.get(
        "/api/schema/", HTTP_ACCEPT="application/vnd.oai.openapi+json"
    )
    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "get" in paths["/api/parcel-types/"]
    assert {"get", "post"} <= paths["/api/parcels/"].keys()
    assert "get" in paths["/api/parcels/{parcel_id}/"]
    assert "post" in paths["/api/support/questions/"]
