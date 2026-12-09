from collections.abc import Iterable
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app import create_app
from models import AnswerTurn, Report, StartTurn
from provider import OpenAICompatibleProvider, ProviderBusy, ProviderRejected


class FakeProvider:
    def __init__(self, responses: Iterable[str | Exception]) -> None:
        self.responses = iter(responses)

    def complete(self, _messages: list[dict[str, str]]) -> str:
        response = next(self.responses)
        if isinstance(response, Exception):
            raise response
        return response


def json_response(model: StartTurn | AnswerTurn | Report) -> str:
    return model.model_dump_json()


def follow_up_responses() -> list[str]:
    return [
        json_response(AnswerTurn(feedback="Good reasoning.", question=f"Question {i}?"))
        for i in range(2, 7)
    ]


def test_interview_finishes_after_exactly_six_questions() -> None:
    report = Report(
        score=82,
        verdict="Pass",
        strengths=["Clear explanation"],
        improvements=["Add examples"],
        topics_to_revise=["Hashing"],
    )
    provider = FakeProvider(
        [
            json_response(StartTurn(question="What is a dictionary?")),
            *follow_up_responses(),
            json_response(report),
        ]
    )
    client = TestClient(create_app(provider))
    start = client.post(
        "/api/interviews", json={"topic": "Python dictionaries", "difficulty": "Medium"}
    )

    assert start.status_code == 200
    interview_id = start.json()["interview_id"]
    assert start.json()["question_number"] == 1

    for question_number in range(2, 7):
        response = client.post(
            f"/api/interviews/{interview_id}/answers",
            json={"answer": f"My answer to question {question_number - 1}."},
        )
        assert response.status_code == 200
        assert response.json()["question_number"] == question_number
        assert response.json()["finished"] is False

    final = client.post(
        f"/api/interviews/{interview_id}/answers",
        json={"answer": "My answer to question 6."},
    )
    assert final.status_code == 200
    assert final.json()["finished"] is True
    assert final.json()["question_number"] == 6
    assert final.json()["report"]["score"] == 82


def test_topic_and_answer_limits_are_enforced() -> None:
    client = TestClient(create_app(FakeProvider([])))

    empty_topic = client.post(
        "/api/interviews", json={"topic": "   ", "difficulty": "Easy"}
    )
    long_topic = client.post(
        "/api/interviews", json={"topic": "x" * 81, "difficulty": "Easy"}
    )
    bad_difficulty = client.post(
        "/api/interviews", json={"topic": "Arrays", "difficulty": "Extreme"}
    )

    assert empty_topic.status_code == 422
    assert long_topic.status_code == 422
    assert bad_difficulty.status_code == 422


def test_malformed_report_is_clear_and_does_not_save_unanswered_turn() -> None:
    provider = FakeProvider(
        [
            json_response(StartTurn(question="Question 1?")),
            *follow_up_responses(),
            "not valid JSON",
        ]
    )
    client = TestClient(create_app(provider))
    interview_id = client.post(
        "/api/interviews", json={"topic": "Arrays", "difficulty": "Easy"}
    ).json()["interview_id"]

    for _ in range(5):
        result = client.post(
            f"/api/interviews/{interview_id}/answers", json={"answer": "An answer."}
        )
        assert result.status_code == 200

    failed = client.post(
        f"/api/interviews/{interview_id}/answers", json={"answer": "Final answer."}
    )
    state = client.get(f"/api/interviews/{interview_id}")

    assert failed.status_code == 502
    assert "couldn't understand" in failed.json()["detail"]
    assert state.json()["question_number"] == 6
    assert len([item for item in state.json()["transcript"] if item["role"] == "candidate"]) == 5


def test_busy_model_service_returns_actionable_message() -> None:
    client = TestClient(create_app(FakeProvider([ProviderBusy()])))
    response = client.post(
        "/api/interviews", json={"topic": "Trees", "difficulty": "Hard"}
    )

    assert response.status_code == 503
    assert "busy right now" in response.json()["detail"]


def test_provider_rejection_explains_invalid_credentials_without_leaking_body(
) -> None:
    client = TestClient(create_app(FakeProvider([ProviderRejected(401)])))

    response = client.post(
        "/api/interviews", json={"topic": "Trees", "difficulty": "Easy"}
    )

    assert response.status_code == 502
    assert "GROQ_API_KEY" in response.json()["detail"]
    assert "test-secret" not in response.json()["detail"]


def test_provider_rejection_explains_model_configuration() -> None:
    client = TestClient(create_app(FakeProvider([ProviderRejected(400)])))

    response = client.post(
        "/api/interviews", json={"topic": "Trees", "difficulty": "Easy"}
    )

    assert response.status_code == 502
    assert "GROQ_MODEL" in response.json()["detail"]
    assert "JSON output" in response.json()["detail"]


def test_missing_server_api_key_is_reported_without_exposing_a_key(
    monkeypatch,
) -> None:
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1")
    monkeypatch.setenv("GROQ_MODEL", "openai/gpt-oss-120b")
    client = TestClient(create_app())

    response = client.post(
        "/api/interviews", json={"topic": "Trees", "difficulty": "Easy"}
    )
    browser_script = client.get("/static/app.js")

    assert response.status_code == 503
    assert "GROQ_API_KEY" in response.json()["detail"]
    assert "GROQ_API_KEY" not in browser_script.text


def test_groq_provider_uses_server_credentials_and_default_endpoint(monkeypatch) -> None:
    monkeypatch.setenv("GROQ_API_KEY", "test-secret")
    monkeypatch.setenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1")
    monkeypatch.setenv("GROQ_MODEL", "openai/gpt-oss-120b")
    captured = {}

    def fake_post(url, **kwargs):
        captured["url"] = url
        captured.update(kwargs)
        return SimpleNamespace(
            status_code=200,
            is_error=False,
            json=lambda: {
                "choices": [{"message": {"content": '{"question":"What is a tree?"}'}}]
            },
        )

    monkeypatch.setattr("provider.httpx.post", fake_post)
    result = OpenAICompatibleProvider().complete(
        [{"role": "user", "content": "Begin"}]
    )

    assert result == '{"question":"What is a tree?"}'
    assert captured["url"] == "https://api.groq.com/openai/v1/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer test-secret"
    assert captured["json"]["model"] == "openai/gpt-oss-120b"


def test_health_endpoint_and_root_page_are_served() -> None:
    client = TestClient(create_app(FakeProvider([])))

    health = client.get("/api/health")
    home = client.get("/")

    assert health.status_code == 200
    assert health.json() == {"status": "ok"}
    assert home.status_code == 200
    assert "Set up your session" in home.text


def test_server_restart_shows_session_recovery_message() -> None:
    original = TestClient(
        create_app(FakeProvider([json_response(StartTurn(question="Question 1?"))]))
    )
    interview_id = original.post(
        "/api/interviews", json={"topic": "Trees", "difficulty": "Easy"}
    ).json()["interview_id"]
    restarted = TestClient(create_app(FakeProvider([])))

    response = restarted.get(f"/api/interviews/{interview_id}")

    assert response.status_code == 404
    assert "server may have restarted" in response.json()["detail"]


def test_browser_renders_interview_content_as_text() -> None:
    app_response = TestClient(create_app(FakeProvider([]))).get("/static/app.js")

    assert app_response.status_code == 200
    assert "innerHTML" not in app_response.text
    assert "bubble.textContent = text" in app_response.text
