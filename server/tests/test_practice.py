from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import select

from app.models import (
    Course,
    Dialogue,
    DialogueExchange,
    KanjiPractice,
    Lesson,
    ProficiencyLevel,
    ReadingPassage,
    ReadingQuestion,
    ReadingQuestionOption,
    User,
    Vocabulary,
    VocabularyReview,
)
from app.services import kanji_grader
from app.services.gamification import current_streak, record_practice_day
from app.services.srs import schedule_next

pytestmark = pytest.mark.anyio


@pytest.fixture
async def headers(api) -> dict[str, str]:
    await api.post(
        "/api/v1/auth/register",
        json={
            "username": "alexj",
            "fullName": "Alex Johnson",
            "email": "alex@example.com",
            "password": "correct-horse",
        },
    )
    login = await api.post("/api/v1/auth/login", json={"email": "alex@example.com", "password": "correct-horse"})
    return {"Authorization": f"Bearer {login.json()['data']['accessToken']}"}


@pytest.fixture
async def lesson(session_factory) -> dict[str, int]:
    """One lesson with a two-question reading passage, a word, a dialogue and a kanji practice."""
    async with session_factory() as db:
        level = await db.scalar(select(ProficiencyLevel).where(ProficiencyLevel.name == "N5"))  # seeded by migration
        course = Course(title="Basics", level=level, sort_order=1)
        lesson = Lesson(course=course, title="Greetings", sort_order=1)
        passage = ReadingPassage(lesson=lesson, title="At the station", content_japanese="駅です。", xp_reward=10)
        q1 = ReadingQuestion(passage=passage, question_text="Where?", sort_order=1)
        q2 = ReadingQuestion(passage=passage, question_text="When?", sort_order=2)
        q1_right = ReadingQuestionOption(question=q1, option_text="Station", is_correct=True)
        q1_wrong = ReadingQuestionOption(question=q1, option_text="School", is_correct=False)
        q2_right = ReadingQuestionOption(question=q2, option_text="Morning", is_correct=True)
        word = Vocabulary(lesson=lesson, kana="えき", romaji="eki", meaning="station", xp_reward=5)
        dialogue = Dialogue(lesson=lesson, title="Buying a ticket", xp_reward=15)
        line = DialogueExchange(
            dialogue=dialogue, order_index=1, speaker="A", ja_text="きっぷ", ja_romaji="kippu", en_text="ticket"
        )
        kanji = KanjiPractice(lesson=lesson, title="Station", kanji="駅", xp_reward=10)
        db.add_all([course, lesson, passage, q1, q2, q1_right, q1_wrong, q2_right, word, dialogue, line, kanji])
        await db.commit()
        return {
            "level": level.id,
            "course": course.id,
            "lesson": lesson.id,
            "passage": passage.id,
            "q1": q1.id,
            "q2": q2.id,
            "q1_right": q1_right.id,
            "q1_wrong": q1_wrong.id,
            "q2_right": q2_right.id,
            "word": word.id,
            "dialogue": dialogue.id,
            "line": line.id,
            "kanji": kanji.id,
        }


async def current_xp(session_factory) -> int:
    async with session_factory() as db:
        return (await db.scalar(select(User))).xp


# Curriculum


async def test_lesson_detail_lists_its_practices(api, headers, lesson):
    courses = (await api.get("/api/v1/courses", params={"levelId": lesson["level"]}, headers=headers)).json()["data"]
    lessons = (await api.get(f"/api/v1/courses/{lesson['course']}/lessons", headers=headers)).json()["data"]
    detail = (await api.get(f"/api/v1/lessons/{lesson['lesson']}", headers=headers)).json()["data"]

    assert [course["title"] for course in courses] == ["Basics"]
    assert [item["title"] for item in lessons] == ["Greetings"]
    assert detail["vocabularyCount"] == 1
    assert [ref["id"] for ref in detail["readingPassages"]] == [lesson["passage"]]
    assert [ref["id"] for ref in detail["dialogues"]] == [lesson["dialogue"]]
    assert [ref["id"] for ref in detail["kanjiPractices"]] == [lesson["kanji"]]


async def test_lesson_detail_marks_what_the_learner_has_passed(api, headers, lesson):
    def passed(detail):
        return [ref["passed"] for ref in detail["readingPassages"] + detail["dialogues"]]

    before = (await api.get(f"/api/v1/lessons/{lesson['lesson']}", headers=headers)).json()["data"]
    answers = [
        {"questionId": lesson["q1"], "selectedOptionId": lesson["q1_right"]},
        {"questionId": lesson["q2"], "selectedOptionId": lesson["q2_right"]},
    ]
    await api.post(
        "/api/v1/reading/attempts", json={"passageId": lesson["passage"], "answers": answers}, headers=headers
    )
    after = (await api.get(f"/api/v1/lessons/{lesson['lesson']}", headers=headers)).json()["data"]

    assert passed(before) == [False, False]
    assert passed(after) == [True, False]  # the passage, not the dialogue


async def test_missing_lesson_is_404(api, headers):
    response = await api.get("/api/v1/lessons/999", headers=headers)

    assert response.status_code == 404
    assert response.json()["businessCode"] == "LMS-RESP-NOT_FOUND"


# Reading


async def test_passage_never_reveals_correct_answers(api, headers, lesson):
    passage = (await api.get(f"/api/v1/reading/passages/{lesson['passage']}", headers=headers)).json()["data"]

    options = [option for question in passage["questions"] for option in question["options"]]
    assert options and all(set(option) == {"id", "optionText"} for option in options)


async def test_passing_a_passage_awards_xp_only_once(api, headers, lesson, session_factory):
    answers = [
        {"questionId": lesson["q1"], "selectedOptionId": lesson["q1_right"]},
        {"questionId": lesson["q2"], "selectedOptionId": lesson["q2_right"]},
    ]

    first = (
        await api.post(
            "/api/v1/reading/attempts", json={"passageId": lesson["passage"], "answers": answers}, headers=headers
        )
    ).json()["data"]
    second = (
        await api.post(
            "/api/v1/reading/attempts", json={"passageId": lesson["passage"], "answers": answers}, headers=headers
        )
    ).json()["data"]

    assert (first["score"], first["passed"], first["xpEarned"]) == (100.0, True, 10)
    assert (second["passed"], second["xpEarned"]) == (True, 0)
    assert await current_xp(session_factory) == 10


async def test_unanswered_and_foreign_options_count_as_wrong(api, headers, lesson):
    # Answer q2 with q1's correct option and skip q1 entirely.
    answers = [{"questionId": lesson["q2"], "selectedOptionId": lesson["q1_right"]}]

    result = (
        await api.post(
            "/api/v1/reading/attempts", json={"passageId": lesson["passage"], "answers": answers}, headers=headers
        )
    ).json()["data"]

    assert (result["score"], result["passed"], result["xpEarned"]) == (0.0, False, 0)
    assert result["results"] == [
        {"questionId": lesson["q1"], "selectedOptionId": None, "correctOptionId": lesson["q1_right"], "correct": False},
        {
            "questionId": lesson["q2"],
            "selectedOptionId": lesson["q1_right"],
            "correctOptionId": lesson["q2_right"],
            "correct": False,
        },
    ]
    assert result["newWords"] == []


async def test_passing_queues_the_passages_words_for_review_once(api, headers, lesson, session_factory):
    async with session_factory() as db:
        # 駅 is in the passage ("駅です。"); the fixture's kana-only えき isn't, and kanji words match by kanji.
        station = Vocabulary(lesson_id=lesson["lesson"], kanji="駅", kana="えき", romaji="eki", meaning="station")
        db.add(station)
        await db.commit()
    wrong = [{"questionId": lesson["q1"], "selectedOptionId": lesson["q1_wrong"]}]
    right = [
        {"questionId": lesson["q1"], "selectedOptionId": lesson["q1_right"]},
        {"questionId": lesson["q2"], "selectedOptionId": lesson["q2_right"]},
    ]

    async def submit(answers):
        response = await api.post(
            "/api/v1/reading/attempts", json={"passageId": lesson["passage"], "answers": answers}, headers=headers
        )
        return response.json()["data"]

    failed = await submit(wrong)
    first = await submit(right)
    second = await submit(right)

    assert failed["newWords"] == []
    assert [word["id"] for word in first["newWords"]] == [station.id]
    assert second["newWords"] == []
    queue = (await api.get("/api/v1/vocabulary/review-queue", headers=headers)).json()["data"]
    assert [word["id"] for word in queue] == [station.id]
    # Queued isn't reviewed: vocabulary progress only moves once the learner reviews the card.
    progress = (await api.get("/api/v1/users/me/progress", headers=headers)).json()["data"]
    vocab = next(skill for skill in progress["levels"][0]["skills"] if skill["skill"] == "vocab")
    assert (vocab["completed"], vocab["total"]) == (0, 2)


async def test_answers_to_other_passages_questions_are_rejected(api, headers, lesson):
    answers = [{"questionId": 999, "selectedOptionId": lesson["q1_right"]}]

    response = await api.post(
        "/api/v1/reading/attempts", json={"passageId": lesson["passage"], "answers": answers}, headers=headers
    )

    assert response.status_code == 400


# Vocabulary (SRS)


async def test_reviewing_a_new_card_schedules_it_and_early_reviews_earn_nothing(api, headers, lesson, session_factory):
    first = (
        await api.post(
            "/api/v1/vocabulary/reviews", json={"vocabId": lesson["word"], "result": "good"}, headers=headers
        )
    ).json()["data"]
    early = (
        await api.post(
            "/api/v1/vocabulary/reviews", json={"vocabId": lesson["word"], "result": "good"}, headers=headers
        )
    ).json()["data"]
    queue = (await api.get("/api/v1/vocabulary/review-queue", headers=headers)).json()["data"]

    assert (first["repetitions"], first["intervalDays"], first["xpEarned"]) == (1, 1, 5)
    assert early["xpEarned"] == 0
    assert queue == []  # nothing is due until tomorrow

    async with session_factory() as db:
        review = await db.scalar(select(VocabularyReview))
        review.next_review_at = datetime.now(UTC) - timedelta(minutes=1)
        await db.commit()
    queue = (await api.get("/api/v1/vocabulary/review-queue", headers=headers)).json()["data"]
    assert [card["id"] for card in queue] == [lesson["word"]]


def test_sm2_schedule():
    assert schedule_next(4, 0, 2.5, 0).interval_days == 1
    assert schedule_next(4, 1, 2.5, 1).interval_days == 6
    assert schedule_next(4, 2, 2.5, 6).interval_days == 15
    failed = schedule_next(1, 5, 1.4, 30)
    assert (failed.repetitions, failed.interval_days, failed.ease_factor) == (0, 1, 1.3)


# Speaking and writing


async def test_dialogue_lines_are_scored_against_the_script(api, headers, lesson):
    body = {"dialogueId": lesson["dialogue"], "turns": [{"exchangeId": lesson["line"], "transcript": "切符"}]}

    result = (await api.post("/api/v1/speaking/attempts", json=body, headers=headers)).json()["data"]

    assert (result["score"], result["passed"], result["xpEarned"]) == (100.0, True, 15)  # 切符 is said きっぷ
    assert result["lines"] == [
        {
            "exchangeId": lesson["line"],
            "text": "きっぷ",
            "transcript": "切符",
            "score": 100,
            "feedback": "Every word came through clearly.",
        }
    ]


async def test_a_line_is_rated_while_practising(api, headers):
    body = {"expectedText": "コーヒーをください。", "userTranscript": "すしをください"}

    rating = (await api.post("/api/v1/speaking/pronunciation", json=body, headers=headers)).json()

    assert (rating["isCorrect"], rating["feedback"]) == (False, "Heard 「すし」 for 「コーヒー」.")


async def test_skipped_dialogue_lines_score_zero(api, headers, lesson, session_factory):
    async with session_factory() as db:
        # The app opens as A; the learner plays B's two lines.
        dialogue = Dialogue(lesson_id=lesson["lesson"], title="At the shop", xp_reward=15)
        lines = [
            DialogueExchange(
                dialogue=dialogue, order_index=index, speaker=speaker, ja_text=ja, ja_romaji="", en_text=""
            )
            for index, (speaker, ja) in enumerate(
                [("A", "いらっしゃい"), ("B", "これ"), ("A", "はい"), ("B", "どうも")], 1
            )
        ]
        db.add_all([dialogue, *lines])
        await db.commit()

    def attempt(turns):
        return api.post(
            "/api/v1/speaking/attempts",
            json={
                "dialogueId": dialogue.id,
                "turns": [{"exchangeId": line.id, "transcript": line.ja_text} for line in turns],
            },
            headers=headers,
        )

    one_line = (await attempt([lines[1]])).json()["data"]
    nothing = (await attempt([])).json()["data"]
    partner_line = await attempt([lines[0]])

    assert (one_line["score"], one_line["passed"], one_line["xpEarned"]) == (50.0, False, 0)  # 100 and a skipped 0
    assert [(line["transcript"], line["score"]) for line in one_line["lines"]] == [("これ", 100), (None, 0)]
    assert nothing["score"] == 0.0
    assert partner_line.status_code == 400


async def test_a_dialogue_can_name_the_learners_role(api, headers, lesson, session_factory):
    async with session_factory() as db:
        # The learner's character opens, so the default (learner plays all but the first) would be backwards.
        dialogue = Dialogue(lesson_id=lesson["lesson"], title="Lost", learner_role="You", xp_reward=15)
        lines = [
            DialogueExchange(
                dialogue=dialogue, order_index=index, speaker=speaker, ja_text=ja, ja_romaji="", en_text=""
            )
            for index, (speaker, ja) in enumerate([("You", "すみません"), ("Passer-by", "はい"), ("You", "どうも")], 1)
        ]
        db.add_all([dialogue, *lines])
        await db.commit()

    served = (await api.get(f"/api/v1/speaking/dialogues/{dialogue.id}", headers=headers)).json()["data"]
    turns = [
        {"exchangeId": lines[0].id, "transcript": "すみません"},
        {"exchangeId": lines[2].id, "transcript": "どうも"},
    ]
    result = await api.post(
        "/api/v1/speaking/attempts", json={"dialogueId": dialogue.id, "turns": turns}, headers=headers
    )

    assert [line["isLearner"] for line in served["exchanges"]] == [True, False, True]
    assert result.json()["data"]["score"] == 100.0


def drawing(kanji: str) -> list[list[list[float]]]:
    """The model strokes of `kanji`, drawn bigger and further down the canvas, as a learner would."""
    return [[[x * 3.5 + 20, y * 3.5 + 30] for x, y in stroke] for stroke in kanji_grader.reference(kanji)]


async def test_kanji_practice_comes_with_its_model_strokes(api, headers, lesson):
    practice = (await api.get(f"/api/v1/writing/kanji/{lesson['kanji']}", headers=headers)).json()["data"]

    assert practice["kanji"] == "駅"
    assert len(practice["strokes"]) == 14


async def test_writing_grades_the_strokes_against_the_practice_kanji(api, headers, lesson):
    right = {"kanjiPracticeId": lesson["kanji"], "strokes": drawing("駅")}
    wrong = {"kanjiPracticeId": lesson["kanji"], "strokes": drawing("道")}  # another kanji: the target is 駅

    passed = (await api.post("/api/v1/writing/evaluations", json=right, headers=headers)).json()["data"]
    failed = (await api.post("/api/v1/writing/evaluations", json=wrong, headers=headers)).json()["data"]

    assert (passed["score"], passed["xpEarned"]) == (100, 10)
    assert [stroke["status"] for stroke in passed["strokes"]] == ["good"] * 14
    assert (failed["score"] < 60, failed["xpEarned"]) == (True, 0)
    assert "missing" in [stroke["status"] for stroke in failed["strokes"]]


async def test_writing_reports_a_kanji_it_cannot_check(api, headers, lesson, monkeypatch):
    monkeypatch.setattr(kanji_grader, "_references", lambda: {})
    body = {"kanjiPracticeId": lesson["kanji"], "strokes": [[[0, 0], [10, 10]]]}

    response = await api.post("/api/v1/writing/evaluations", json=body, headers=headers)

    assert response.status_code == 503


async def test_writing_needs_at_least_one_stroke(api, headers, lesson):
    body = {"kanjiPracticeId": lesson["kanji"], "strokes": []}

    assert (await api.post("/api/v1/writing/evaluations", json=body, headers=headers)).status_code == 422


# Dashboard, profile and gamification


async def test_dashboard_reports_logged_xp_by_day_and_skill(api, headers, lesson):
    answers = [
        {"questionId": lesson["q1"], "selectedOptionId": lesson["q1_right"]},
        {"questionId": lesson["q2"], "selectedOptionId": lesson["q2_right"]},
    ]
    await api.post(
        "/api/v1/reading/attempts", json={"passageId": lesson["passage"], "answers": answers}, headers=headers
    )

    data = (await api.get("/api/v1/users/me/dashboard", headers=headers)).json()["data"]

    assert data["user"]["xp"] == 10
    assert data["user"]["streak"] == 1
    assert len(data["activity"]) == 7 and data["activity"][-1]["xp"] == 10
    assert {skill["skill"]: skill["xp"] for skill in data["skills"]} == {
        "vocab": 0,
        "reading": 10,
        "speaking": 0,
        "writing": 0,
        "listening": 0,
    }


# Streaks


def test_streak_grows_on_consecutive_days_and_restarts_after_a_miss():
    user = User(streak=0, last_activity_date=None)
    for day in (date(2026, 3, 1), date(2026, 3, 1), date(2026, 3, 2), date(2026, 3, 3)):
        record_practice_day(user, day)
    assert user.streak == 3  # practising twice on one day counts once

    assert current_streak(user, date(2026, 3, 4)) == 3  # yesterday still holds the streak
    assert current_streak(user, date(2026, 3, 5)) == 0  # a missed day shows 0

    record_practice_day(user, date(2026, 3, 5))
    assert (user.streak, user.last_activity_date) == (1, date(2026, 3, 5))


async def test_practice_without_xp_keeps_the_streak_and_a_miss_reads_as_zero(api, headers, lesson, session_factory):
    wrong = [{"questionId": lesson["q1"], "selectedOptionId": lesson["q1_wrong"]}]
    await api.post("/api/v1/reading/attempts", json={"passageId": lesson["passage"], "answers": wrong}, headers=headers)

    status = (await api.get("/api/v1/gamification/status", headers=headers)).json()["data"]
    assert (status["streak"], status["xp"]) == (1, 0)  # a failed attempt is still practice

    async with session_factory() as db:
        user = await db.scalar(select(User))
        user.streak, user.xp = 12, 300
        user.last_activity_date = datetime.now(UTC).date() - timedelta(days=3)
        await db.commit()
    me = (await api.get("/api/v1/users/me", headers=headers)).json()
    status = (await api.get("/api/v1/gamification/status", headers=headers)).json()["data"]

    assert (me["streak"], status["streak"], status["xp"]) == (0, 0, 300)  # XP never resets


async def test_days_are_utc_days(api, headers, lesson):
    # One day boundary for everyone: the dashboard's last day (and the XP logged on it) is today's UTC date.
    answers = [
        {"questionId": lesson["q1"], "selectedOptionId": lesson["q1_right"]},
        {"questionId": lesson["q2"], "selectedOptionId": lesson["q2_right"]},
    ]
    await api.post(
        "/api/v1/reading/attempts", json={"passageId": lesson["passage"], "answers": answers}, headers=headers
    )

    dashboard = (await api.get("/api/v1/users/me/dashboard", headers=headers)).json()["data"]

    assert dashboard["activity"][-1] == {"day": datetime.now(UTC).date().isoformat(), "xp": 10}


async def test_profile_shows_onboarding_answers(api, headers):
    await api.post(
        "/api/v1/onboarding",
        json={"studyReason": "work", "targetLevel": "N2", "dailyStudyMinutes": 30},
        headers=headers,
    )

    profile = (await api.get("/api/v1/users/me/profile", headers=headers)).json()["data"]

    assert (profile["studyIntention"], profile["targetLevel"], profile["dailyStudyMinutes"]) == ("work", "N2", 30)
    assert profile["dailyPracticeGoal"] == 6  # 30 minutes at about 5 minutes a practice


async def test_profile_week_counts_practices_with_or_without_xp(api, headers, lesson, session_factory):
    async with session_factory() as db:  # eleven more cards, so twelve reviews in all: one practice
        db.add_all(
            Vocabulary(lesson_id=lesson["lesson"], kana=f"ご{i}", romaji="", meaning="", xp_reward=5) for i in range(11)
        )
        await db.commit()
        word_ids = list(await db.scalars(select(Vocabulary.id)))
    wrong = [{"questionId": lesson["q1"], "selectedOptionId": lesson["q1_wrong"]}]
    for _ in range(2):  # failed attempts earn nothing but are still practice
        await api.post(
            "/api/v1/reading/attempts", json={"passageId": lesson["passage"], "answers": wrong}, headers=headers
        )
    for word_id in word_ids:
        await api.post("/api/v1/vocabulary/reviews", json={"vocabId": word_id, "result": "good"}, headers=headers)

    profile = (await api.get("/api/v1/users/me/profile", headers=headers)).json()["data"]

    assert len(profile["week"]) == 7
    assert profile["week"][-1] == {"day": datetime.now(UTC).date().isoformat(), "practices": 3}
    assert all(day["practices"] == 0 for day in profile["week"][:-1])
    assert profile["dailyPracticeGoal"] is None  # no daily time set


async def test_goals_can_be_edited_without_onboarding(api, headers):
    updated = await api.patch("/api/v1/users/me/profile", json={"dailyStudyMinutes": 60}, headers=headers)
    again = await api.patch(
        "/api/v1/users/me/profile", json={"studyReason": "travel", "targetLevel": "N3"}, headers=headers
    )
    invalid = await api.patch("/api/v1/users/me/profile", json={"dailyStudyMinutes": 45}, headers=headers)

    assert (updated.status_code, updated.json()["data"]["dailyPracticeGoal"]) == (200, 12)
    profile = again.json()["data"]
    assert (profile["studyIntention"], profile["targetLevel"], profile["dailyStudyMinutes"]) == ("travel", "N3", 60)
    assert invalid.status_code == 422


async def test_gamification_status_is_stable_across_calls(api, headers):
    first = await api.get("/api/v1/gamification/status", headers=headers)
    second = await api.get("/api/v1/gamification/status", headers=headers)  # the old code crashed here

    assert first.status_code == second.status_code == 200
    assert second.json()["data"]["hearts"] == 5


async def test_refilling_full_hearts_is_rejected(api, headers):
    response = await api.post("/api/v1/gamification/hearts/refill", headers=headers)

    assert response.status_code == 400
