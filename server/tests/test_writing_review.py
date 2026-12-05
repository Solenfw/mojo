"""Guided-writing review: the checks that always run, the AI review on top, and falling back without it."""

import contextlib
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.api.v1 import writing
from app.clients.gemini import GeminiClient, GeminiUnavailableError
from app.models import Course, Lesson, ProficiencyLevel, WritingExercise
from app.schemas.writing import GuidedWritingContent
from app.services.writing_review import locate, mechanical_issues, review, sentence_count

GUIDED = {
    "type": "guided-writing",
    "prompt": "家族について書いてください。",
    "promptTranslation": "Write about your family.",
    "requirements": [
        {"id": "imasu", "kind": "grammar", "label": "〜がいます", "detect": ["います"]},
        {"id": "family", "kind": "vocabulary", "label": "父・母", "detect": ["父", "母"]},
    ],
    "targetSentences": {"min": 2, "max": 4},
    "sampleAnswer": "私の家族は三人です。父と母がいます。",
}
EXERCISE = GuidedWritingContent.model_validate(GUIDED)


class FakeGemini:
    def __init__(self, answer: dict | None = None, error: bool = False) -> None:
        self.answer, self.error, self.prompts = answer or {}, error, []

    def generate_json(self, prompt, schema):
        self.prompts.append(prompt)
        if self.error:
            raise GeminiUnavailableError("down")
        return self.answer


# The checks


def test_sentences_are_counted_by_their_endings_and_line_breaks():
    assert sentence_count("父がいます。母もいます！\n弟は十さいです") == 3
    assert sentence_count("   ") == 0


def test_mechanical_slips_are_marked_where_they_are():
    text = "父がいます. 母もいます"

    issues = mechanical_issues(text)

    assert [(i.start, i.end, i.suggestion) for i in issues] == [(5, 6, "。"), (6, 7, ""), (12, 12, "。")]


def test_half_width_punctuation_in_numbers_is_left_alone():
    assert mechanical_issues("体重は3.5キロです。") == []


def test_ai_issues_are_placed_by_their_quoted_words():
    text = "父がいます。母がいます。犬がいるです。"
    found = [
        {"excerpt": "いるです", "suggestion": "います", "message": "Don't add です after a verb."},
        {"excerpt": "存在しない", "suggestion": "x", "message": "Not in the text."},  # dropped
        {"excerpt": "母が", "suggestion": "母も", "message": "Use も for 'also'."},  # earlier: found anyway
    ]

    placed = locate(text, found, [])

    assert [(i.excerpt, i.start, i.end) for i in placed] == [("いるです", 14, 18), ("母が", 6, 8)]


# Reviewing


def test_without_the_ai_the_checks_still_come_back():
    result = review(EXERCISE, "N5", "父がいます", FakeGemini(error=True))

    assert result.ai is False
    assert [(r.id, r.used) for r in result.requirements] == [("imasu", True), ("family", True)]
    assert result.sentence_count == 1
    assert result.corrected == "父がいます。"  # the final 。 inserted
    assert result.natural == GUIDED["sampleAnswer"]
    assert result.comment is None


def test_the_ai_review_adds_corrections_a_natural_version_and_a_comment():
    fake = FakeGemini(
        {
            "comment": "Nice and clear. Watch verb endings.",
            "issues": [{"excerpt": "いるです", "suggestion": "います", "message": "Don't add です after a verb."}],
            "corrected": "家族は三人です。犬がいます。",
            "natural": "家族は三人です。犬も一匹います。",
        }
    )

    result = review(EXERCISE, "N5", "家族は三人です。犬がいるです", fake)

    assert result.ai is True
    assert [(i.excerpt, i.suggestion) for i in result.issues] == [("いるです", "います"), ("", "。")]
    assert (result.corrected, result.natural) == ("家族は三人です。犬がいます。", "家族は三人です。犬も一匹います。")
    assert result.comment == "Nice and clear. Watch verb endings."
    assert "JLPT N5" in fake.prompts[0] and "家族は三人です。犬がいるです" in fake.prompts[0]


# The Gemini client


class FakeInteractions:
    """Stands in for the SDK's client.interactions: each model answers with text or raises."""

    def __init__(self, answers: dict) -> None:
        self.answers, self.calls = answers, []

    def create(self, **request):
        self.calls.append(request)
        answer = self.answers[request["model"]]
        if isinstance(answer, Exception):
            raise answer
        return SimpleNamespace(output_text=answer)


def client_with(answers: dict) -> tuple[GeminiClient, FakeInteractions]:
    client = GeminiClient("key", list(answers))
    fake = FakeInteractions(answers)
    client._client = SimpleNamespace(interactions=fake)  # type: ignore[assignment]
    return client, fake


def test_the_client_needs_a_key():
    with pytest.raises(GeminiUnavailableError):
        GeminiClient(None, ["gemini-4-hydrogen"]).generate_json("hi", {})


def test_the_first_model_answers_with_json_that_follows_the_schema():
    client, fake = client_with({"gemini-4-hydrogen": '{"ok": 1}', "gemini-3.5-flash-lite": '{"ok": 2}'})

    assert client.generate_json("hi", {"type": "object"}) == {"ok": 1}
    [request] = fake.calls
    assert request["response_format"] == {"type": "text", "mime_type": "application/json", "schema": {"type": "object"}}
    assert request["generation_config"] == {"thinking_level": "low"}


def test_an_overloaded_or_garbled_model_falls_back_to_the_next():
    client, fake = client_with(
        {
            "gemini-4-hydrogen": RuntimeError("503 high demand"),
            "garbled": "not json",
            "gemini-3.5-flash-lite": '{"ok": 2}',
        }
    )

    assert client.generate_json("hi", {}) == {"ok": 2}
    assert [call["model"] for call in fake.calls] == ["gemini-4-hydrogen", "garbled", "gemini-3.5-flash-lite"]


def test_when_every_model_fails_the_review_is_unavailable():
    client, _ = client_with({"gemini-4-hydrogen": TimeoutError(), "gemini-3.5-flash-lite": "[1, 2]"})

    with pytest.raises(GeminiUnavailableError, match="gemini-4-hydrogen: TimeoutError"):
        client.generate_json("hi", {})


def test_requests_can_go_through_a_forwarder():
    """With a base URL the SDK sends to it, with the secret the forwarder checks and the key it passes on."""
    seen: dict = {}

    class Forwarder(BaseHTTPRequestHandler):
        def do_POST(self):
            seen.update(
                path=self.path, secret=self.headers.get("x-mojo-proxy-secret"), key=self.headers.get("x-goog-api-key")
            )
            self.rfile.read(int(self.headers.get("content-length", 0)))
            body = json.dumps({"id": "1", "status": "completed", "outputs": [{"type": "text", "text": '{"ok": 1}'}]})
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Forwarder)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        client = GeminiClient(
            "key",
            ["gemini-3.5-flash-lite"],
            base_url=f"http://127.0.0.1:{server.server_port}/gemini",
            proxy_secret="s3",
        )
        with contextlib.suppress(GeminiUnavailableError):  # the answer needn't parse: only what was sent matters
            client.generate_json("hi", {})
    finally:
        server.shutdown()

    assert seen == {"path": "/gemini/v1/interactions", "secret": "s3", "key": "key"}


# The route


@pytest.fixture
async def guided(session_factory) -> dict[str, int]:
    async with session_factory() as db:
        n5 = await db.scalar(select(ProficiencyLevel).where(ProficiencyLevel.name == "N5"))
        lesson = Lesson(course=Course(title="Basics", level=n5, sort_order=1), title="Family", sort_order=1)
        exercise = WritingExercise(lesson=lesson, type="guided-writing", title="My family", content=GUIDED)
        ordering = WritingExercise(
            lesson=lesson,
            type="ordering",
            title="Build it",
            content={"type": "ordering", "tiles": ["父", "です"], "acceptedAnswers": ["父です。"], "explanation": "x"},
        )
        db.add_all([lesson, exercise, ordering])
        await db.commit()
        return {"guided": exercise.id, "ordering": ordering.id}


@pytest.fixture
async def headers(api) -> dict[str, str]:
    await api.post(
        "/api/v1/auth/register",
        json={"username": "linh", "fullName": "Linh", "email": "linh@example.com", "password": "correct-horse"},
    )
    login = await api.post("/api/v1/auth/login", json={"email": "linh@example.com", "password": "correct-horse"})
    return {"Authorization": f"Bearer {login.json()['data']['accessToken']}"}


@pytest.mark.anyio
async def test_reviewing_an_answer_returns_the_checks_and_the_ai_review(api, headers, guided, monkeypatch):
    fake = FakeGemini({"comment": "Good.", "issues": [], "corrected": "父がいます。", "natural": "父がいます。"})
    monkeypatch.setattr(writing, "reviewer", fake)

    response = await api.post(
        f"/api/v1/writing/exercises/{guided['guided']}/review", json={"text": "父がいます \n"}, headers=headers
    )

    data = response.json()["data"]
    assert response.status_code == 200
    assert (data["text"], data["ai"], data["comment"], data["sentenceCount"]) == ("父がいます", True, "Good.", 1)
    assert [(r["id"], r["used"]) for r in data["requirements"]] == [("imasu", True), ("family", True)]
    assert "JLPT N5" in fake.prompts[0]


@pytest.mark.anyio
async def test_an_unavailable_ai_still_gives_feedback(api, headers, guided, monkeypatch):
    monkeypatch.setattr(writing, "reviewer", FakeGemini(error=True))

    response = await api.post(
        f"/api/v1/writing/exercises/{guided['guided']}/review", json={"text": "母がいます。"}, headers=headers
    )

    assert response.status_code == 200
    assert (response.json()["data"]["ai"], response.json()["data"]["natural"]) == (False, GUIDED["sampleAnswer"])


@pytest.mark.anyio
async def test_only_guided_writing_is_reviewed(api, headers, guided, monkeypatch):
    monkeypatch.setattr(writing, "reviewer", FakeGemini())

    other = await api.post(
        f"/api/v1/writing/exercises/{guided['ordering']}/review", json={"text": "父です。"}, headers=headers
    )
    empty = await api.post(f"/api/v1/writing/exercises/{guided['guided']}/review", json={"text": ""}, headers=headers)

    assert (other.status_code, empty.status_code) == (400, 422)
