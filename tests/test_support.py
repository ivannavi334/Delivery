from unittest.mock import patch

import httpx
import pytest
from rest_framework.test import APIClient

from support import knowledge, search
from support.assistant import NO_ANSWER

URL = "/api/support/questions/"
QUESTION = "Можно ли отправить ноутбук?"


@pytest.fixture(autouse=True)
def fake_key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")


def ask(question=QUESTION):
    return APIClient().post(URL, {"question": question}, format="json")


def test_chunks_skip_blank_paragraphs(tmp_path, monkeypatch):
    path = tmp_path / "rules.txt"
    monkeypatch.setattr(knowledge, "RULES_FILE", path)
    path.write_text(" Вес. \n\n  \n\nОдежда.\n", encoding="utf-8")
    assert knowledge.load_chunks() == ["Вес.", "Одежда."]
    path.write_text("  ", encoding="utf-8")
    with pytest.raises(ValueError, match="Файл правил пуст"):
        search.index_rules()


@pytest.mark.parametrize("question", [" ", None, "я" * 1001])
def test_bad_question(question):
    with patch("support.views.answer_question") as answer:
        response = ask(question)
    assert response.status_code == 400
    assert "question" in response.json()["error"]["fields"]
    answer.assert_not_called()


def test_only_relevant_rules_reach_openai():
    points = [
        {"payload": {"text": "Выключите ноутбук."}, "score": 0.80},
        {"payload": {"text": "Постирайте одежду."}, "score": 0.799},
    ]
    content = [{"type": "output_text", "text": "  Да, выключите ноутбук. "}]
    result = {"status": "completed", "output": [{"content": content}]}
    with (
        patch("support.search.embed", return_value=[0.6, 0.8]) as embed,
        patch("httpx.post") as post,
    ):
        post.side_effect = [
            httpx.Response(
                200,
                request=httpx.Request("POST", search.COLLECTION),
                json={"result": {"points": points}},
            ),
            httpx.Response(
                200,
                request=httpx.Request("POST", "https://api.openai.com"),
                json=result,
            ),
        ]
        response = ask()

    assert response.status_code == 200
    assert response.json() == {"answer": "Да, выключите ноутбук."}
    embed.assert_called_once_with(QUESTION, "query")
    qdrant, openai = post.call_args_list
    assert qdrant.args[0] == f"{search.COLLECTION}/points/query"
    assert qdrant.kwargs["json"] == {
        "query": [0.6, 0.8],
        "limit": 2,
        "with_payload": True,
    }
    assert openai.args[0] == "https://api.openai.com/v1/responses"
    assert openai.kwargs["headers"]["Authorization"] == "Bearer test-key"
    body = openai.kwargs["json"]
    assert body["input"] == QUESTION
    assert body["store"] is False
    assert "Выключите ноутбук." in body["instructions"]
    assert "Постирайте одежду." not in body["instructions"]


@pytest.mark.parametrize("rules", [[], [("Одежда", 0.79)]])
def test_no_relevant_rules(rules):
    with (
        patch("support.assistant.search_rules", return_value=rules),
        patch("httpx.post") as post,
    ):
        response = ask()
    assert response.status_code == 200
    assert response.json() == {"answer": NO_ANSWER}
    post.assert_not_called()


def assert_unavailable(response):
    assert response.status_code == 503
    assert response.json() == {
        "error": {
            "code": "support_unavailable",
            "message": "Помощник временно недоступен.",
        }
    }


def test_missing_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY")
    with (
        patch("support.assistant.search_rules", return_value=[("Ноутбук", 0.9)]),
        patch("httpx.post") as post,
    ):
        assert_unavailable(ask())
    post.assert_not_called()


def test_search_timeout():
    with patch(
        "support.assistant.search_rules", side_effect=httpx.ReadTimeout("timeout")
    ):
        assert_unavailable(ask())


@pytest.mark.parametrize(
    "status,body",
    [
        (429, {"error": "limit"}),
        (200, {"status": "incomplete"}),
        (200, {"status": "completed", "output": []}),
    ],
)
def test_openai_failure(status, body):
    reply = httpx.Response(
        status, request=httpx.Request("POST", "https://api.openai.com"), json=body
    )
    with (
        patch("support.assistant.search_rules", return_value=[("Ноутбук", 0.9)]),
        patch("httpx.post", return_value=reply),
    ):
        assert_unavailable(ask())
