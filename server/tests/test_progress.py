"""Levels, gating, completion and the listening/writing exercises that feed it."""

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.core.media import media_url
from app.models import (
    Course,
    Dialogue,
    DialogueExchange,
    KanjiPractice,
    Lesson,
    ListeningExercise,
    ProficiencyLevel,
    ReadingPassage,
    ReadingQuestion,
    ReadingQuestionOption,
    User,
    Vocabulary,
    WritingExercise,
)
from app.services import kanji_grader
from app.services.practice import LISTENING_MATCH, WRITING_MATCH, normalize_answer

pytestmark = pytest.mark.anyio

LISTENING = {
    "questions": [{"id": "q1", "question": "何を買いますか。", "options": ["お茶", "コーヒー"], "answer": 1}],
    "fillIn": {
        "instruction": "Complete the order.",
        "lines": [
            [
                {"type": "text", "text": "のみもの："},
                {"type": "blank", "blank": {"id": "b1", "answer": "コーヒー", "acceptedAnswers": []}},
            ]
        ],
    },
}
ORDERING = {
    "type": "ordering",
    "tiles": ["私は", "学生", "です"],
    "acceptedAnswers": ["私は学生です。"],
    "explanation": "The verb comes last.",
}
GUIDED = {
    "type": "guided-writing",
    "prompt": "自己紹介",
    "requirements": [],
    "targetSentences": {"min": 1, "max": 3},
    "sampleAnswer": "リンです。",
}


@pytest.fixture
async def headers(api) -> dict[str, str]:
    await api.post(
        "/api/v1/auth/register",
        json={"username": "linh", "fullName": "Linh", "email": "linh@example.com", "password": "correct-horse"},
    )
    login = await api.post("/api/v1/auth/login", json={"email": "linh@example.com", "password": "correct-horse"})
    return {"Authorization": f"Bearer {login.json()['data']['accessToken']}"}


@pytest.fixture
async def content(session_factory) -> dict[str, int]:
    """One N5 lesson with exactly one item per skill (plus an unscored guided writing), and one N4 lesson."""
    async with session_factory() as db:
        levels = {level.name: level for level in await db.scalars(select(ProficiencyLevel))}
        n5 = Lesson(course=Course(title="N5", level=levels["N5"], sort_order=1), title="Greetings", sort_order=1)
        n4 = Lesson(course=Course(title="N4", level=levels["N4"], sort_order=2), title="Business", sort_order=1)
        passage = ReadingPassage(lesson=n5, title="Station", content_japanese="駅です。", xp_reward=10)
        question = ReadingQuestion(passage=passage, question_text="Where?", sort_order=1)
        right = ReadingQuestionOption(question=question, option_text="Station", is_correct=True)
        word = Vocabulary(lesson=n5, kana="えき", romaji="eki", meaning="station")
        dialogue = Dialogue(lesson=n5, title="Ticket")
        line = DialogueExchange(
            dialogue=dialogue, order_index=1, speaker="A", ja_text="きっぷ", ja_romaji="kippu", en_text="ticket"
        )
        kanji = KanjiPractice(lesson=n5, title="Station", kanji="駅")
        listening = ListeningExercise(
            lesson=n5, title="Cafe", audio_url="listening/a.mp3", script_url="listening/a.pdf", content=LISTENING
        )
        ordering = WritingExercise(lesson=n5, type="ordering", title="Build it", content=ORDERING)
        guided = WritingExercise(lesson=n5, type="guided-writing", title="Introduce yourself", content=GUIDED)
        n4_passage = ReadingPassage(lesson=n4, title="Office", content_japanese="会社です。")
        db.add_all(
            [n5, n4, passage, question, right, word, dialogue, line, kanji, listening, ordering, guided, n4_passage]
        )
        await db.commit()
        return {
            "n5": levels["N5"].id,
            "n4": levels["N4"].id,
            "passage": passage.id,
            "question": question.id,
            "right": right.id,
            "word": word.id,
            "dialogue": dialogue.id,
            "line": line.id,
            "kanji": kanji.id,
            "listening": listening.id,
            "ordering": ordering.id,
            "guided": guided.id,
            "n4_passage": n4_passage.id,
        }


async def get_progress(api, headers) -> dict:
    return (await api.get("/api/v1/users/me/progress", headers=headers)).json()["data"]


def test_answer_normalization_matches_the_client():
    assert normalize_answer("ｺｰﾋｰ を ください。", LISTENING_MATCH) == "こーひーをください"
    assert normalize_answer("コーヒー、ください！", WRITING_MATCH) == "コーヒー、ください"
    assert normalize_answer("２つ", WRITING_MATCH) == "2つ"


async def test_new_accounts_start_at_n5_with_higher_levels_locked(api, headers, content, session_factory):
    data = await get_progress(api, headers)

    async with session_factory() as db:
        user = await db.scalar(select(User))
    assert user.current_level_id == content["n5"] == data["currentLevelId"]
    assert [(level["name"], level["unlocked"]) for level in data["levels"]] == [
        ("N5", True),
        ("N4", False),
        ("N3", False),
        ("N2", False),
        ("N1", False),
    ]
    n5 = data["levels"][0]
    assert [(skill["skill"], skill["completed"], skill["total"]) for skill in n5["skills"]] == [
        ("vocab", 0, 1),
        ("reading", 0, 1),
        ("speaking", 0, 1),
        ("writing", 0, 2),  # kanji + ordering; guided writing isn't scored
        ("listening", 0, 1),
    ]


async def test_content_above_the_learners_level_is_refused(api, headers, content):
    locked = await api.get(f"/api/v1/reading/passages/{content['n4_passage']}", headers=headers)
    listing = await api.get(
        "/api/v1/writing/exercises", params={"levelId": content["n4"], "category": "sentence"}, headers=headers
    )
    open_ = await api.get(f"/api/v1/reading/passages/{content['passage']}", headers=headers)

    assert locked.status_code == listing.status_code == 403
    assert locked.json()["businessCode"] == "LMS-RESP-LEVEL_LOCKED"
    assert open_.status_code == 200


async def test_listening_hides_answers_and_the_script_and_grades_questions_and_blanks_together(api, headers, content):
    exercise = (await api.get(f"/api/v1/listening/exercises/{content['listening']}", headers=headers)).json()["data"]
    assert exercise["questions"] == [{"id": "q1", "question": "何を買いますか。", "options": ["お茶", "コーヒー"]}]
    assert exercise["fillIn"]["lines"][0][1] == {"type": "blank", "blank": {"id": "b1"}}
    assert exercise["audioUrl"] == "/listening/a.mp3"
    assert "scriptUrl" not in exercise

    def attempt(option, text):
        body = {
            "exerciseId": content["listening"],
            "choices": [{"questionId": "q1", "option": option}],
            "blanks": [{"blankId": "b1", "text": text}],
        }
        return api.post("/api/v1/listening/attempts", json=body, headers=headers)

    half = (await attempt(0, "こーひー")).json()["data"]  # wrong option; the blank is right (kana folded)
    full = (await attempt(1, "コーヒー")).json()["data"]
    again = (await attempt(1, "コーヒー")).json()["data"]

    assert (half["score"], half["passed"], half["xpEarned"]) == (50.0, False, 0)
    assert half["questionResults"] == [{"questionId": "q1", "correct": False, "answer": 1, "explanation": None}]
    assert half["blankResults"] == [{"blankId": "b1", "correct": True, "answer": "コーヒー", "explanation": None}]
    assert half["scriptUrl"] == "/listening/a.pdf"
    assert (full["score"], full["passed"], full["xpEarned"]) == (100.0, True, 10)
    assert again["xpEarned"] == 0

    bad = await api.post(
        "/api/v1/listening/attempts",
        json={"exerciseId": content["listening"], "choices": [{"questionId": "q9", "option": 0}], "blanks": []},
        headers=headers,
    )
    assert bad.status_code == 400


async def test_writing_ordering_is_shuffled_and_guided_writing_is_not_scored(api, headers, content):
    listing = (
        await api.get(
            "/api/v1/writing/exercises", params={"levelId": content["n5"], "category": "sentence"}, headers=headers
        )
    ).json()["data"]
    exercise = (await api.get(f"/api/v1/writing/exercises/{content['ordering']}", headers=headers)).json()["data"]
    wrong = (
        await api.post(
            "/api/v1/writing/exercise-attempts",
            json={"exerciseId": content["ordering"], "answers": [{"blankId": "sentence", "text": "学生私はです"}]},
            headers=headers,
        )
    ).json()["data"]
    guided = await api.post(
        "/api/v1/writing/exercise-attempts", json={"exerciseId": content["guided"], "answers": []}, headers=headers
    )

    assert [(item["type"], item["itemCount"], item["passed"]) for item in listing] == [("ordering", 1, False)]
    assert sorted(exercise["tiles"]) == sorted(ORDERING["tiles"]) and "acceptedAnswers" not in exercise
    assert (wrong["passed"], wrong["results"][0]["answer"]) == (False, "私は学生です。")
    assert guided.status_code == 400


async def test_completing_every_skill_opens_the_next_level(api, headers, content):
    await api.post("/api/v1/vocabulary/reviews", json={"vocabId": content["word"], "result": "good"}, headers=headers)
    await api.post(
        "/api/v1/reading/attempts",
        json={
            "passageId": content["passage"],
            "answers": [{"questionId": content["question"], "selectedOptionId": content["right"]}],
        },
        headers=headers,
    )
    await api.post(
        "/api/v1/speaking/attempts",
        json={"dialogueId": content["dialogue"], "turns": [{"exchangeId": content["line"], "transcript": "きっぷ"}]},
        headers=headers,
    )
    await api.post(
        "/api/v1/writing/evaluations",
        json={"kanjiPracticeId": content["kanji"], "strokes": kanji_grader.reference("駅")},
        headers=headers,
    )
    await api.post(
        "/api/v1/listening/attempts",
        json={
            "exerciseId": content["listening"],
            "choices": [{"questionId": "q1", "option": 1}],
            "blanks": [{"blankId": "b1", "text": "コーヒー"}],
        },
        headers=headers,
    )
    before = await get_progress(api, headers)
    assert before["levels"][0]["percent"] == 90  # writing is at 50%: the ordering is still open
    assert before["currentLevelId"] == content["n5"]

    await api.post(
        "/api/v1/writing/exercise-attempts",
        json={"exerciseId": content["ordering"], "answers": [{"blankId": "sentence", "text": "私は学生です"}]},
        headers=headers,
    )
    after = await get_progress(api, headers)

    assert after["currentLevelId"] == content["n4"]
    assert [level["unlocked"] for level in after["levels"]] == [True, True, False, False, False]
    assert after["levels"][0]["percent"] == 100  # an earlier level keeps its real percentage
    assert (await api.get(f"/api/v1/reading/passages/{content['n4_passage']}", headers=headers)).status_code == 200


def test_media_paths_become_urls_under_the_media_base_url(monkeypatch):
    monkeypatch.setattr(settings, "media_base_url", "")
    assert media_url("listening/a.mp3") == "/listening/a.mp3"
    assert media_url("/listening/a.mp3") == "/listening/a.mp3"

    monkeypatch.setattr(settings, "media_base_url", "https://media.example.com/")
    assert media_url("listening/a.mp3") == "https://media.example.com/listening/a.mp3"
    assert media_url("https://cdn.example.org/a.mp3") == "https://cdn.example.org/a.mp3"


async def test_a_levels_lessons_come_in_one_request_like_the_single_lesson_view(api, headers, content):
    await api.post(
        "/api/v1/reading/attempts",
        json={
            "passageId": content["passage"],
            "answers": [{"questionId": content["question"], "selectedOptionId": content["right"]}],
        },
        headers=headers,
    )

    response = await api.get(f"/api/v1/levels/{content['n5']}/lessons", headers=headers)
    [lesson] = response.json()["data"]
    single = (await api.get(f"/api/v1/lessons/{lesson['id']}", headers=headers)).json()["data"]

    assert response.status_code == 200
    assert lesson == single  # the same view of a lesson, whichever way it's asked for
    assert (lesson["title"], lesson["vocabularyCount"]) == ("Greetings", 1)
    assert [(ref["id"], ref["passed"]) for ref in lesson["readingPassages"]] == [(content["passage"], True)]
    assert [ref["id"] for ref in lesson["dialogues"]] == [content["dialogue"]]
    assert [ref["id"] for ref in lesson["kanjiPractices"]] == [content["kanji"]]
    assert [ref["id"] for ref in lesson["listeningExercises"]] == [content["listening"]]


async def test_a_locked_or_unknown_levels_lessons_are_refused(api, headers, content):
    locked = await api.get(f"/api/v1/levels/{content['n4']}/lessons", headers=headers)  # a new learner is at N5
    unknown = await api.get("/api/v1/levels/999/lessons", headers=headers)

    assert (locked.status_code, unknown.status_code) == (403, 404)
