import copy
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.models import (
    Course,
    Dialogue,
    DialogueExchange,
    Lesson,
    ListeningExercise,
    ReadingAttempt,
    ReadingPassage,
    ReadingQuestion,
    User,
    Vocabulary,
    WritingExercise,
)
from app.services.content.files import listening_content, load
from app.services.content.importer import ContentImportError, import_content

pytestmark = pytest.mark.anyio

COURSE = {"key": "n5-basics", "title": "JLPT N5 Foundation", "order": 1}

LESSON = {
    "key": "n5-basics-greetings",
    "title": "Greetings",
    "order": 1,
    "estimatedMinutes": 15,
    "vocabulary": [
        {"kanji": "学生", "kana": "がくせい", "romaji": "gakusei", "meaning": "student"},
        {"kana": "こんにちは", "romaji": "konnichiwa", "meaning": "hello"},
    ],
    "reading": [
        {
            "key": "intro",
            "title": "はじめまして",
            "paragraphs": ["私はアンです。", "大学の学生です。"],
            "translation": ["I'm An.", "I'm a university student."],
            "questions": [
                {"question": "アンさんは何ですか。", "options": ["先生", "学生", "医者", "会社員"], "answer": "学生"},
                {"question": "名前は?", "options": ["アン", "リン", "サト", "ケン"], "answer": "アン"},
                {"question": "どこ?", "options": ["大学", "会社", "駅", "店"], "answer": "大学"},
                {"question": "だれ?", "options": ["私", "母", "父", "兄"], "answer": "私"},
            ],
        }
    ],
    "dialogues": [
        {
            "key": "classmate",
            "title": "Meeting a classmate",
            "learner": "B",
            "lines": [
                {"speaker": "A", "ja": "はじめまして。", "romaji": "Hajimemashite.", "en": "Nice to meet you."},
                {"speaker": "B", "ja": "よろしく。", "romaji": "Yoroshiku.", "en": "Likewise."},
            ],
        }
    ],
    "kanji": [{"key": "hito", "kanji": "人", "meaning": "person", "difficulty": "easy"}],
    "listening": [
        {
            "key": "morning",
            "title": "Morning",
            "audio": "listening/morning.mp3",
            "script": "listening/morning.pdf",
            "questions": [
                {"question": "いつですか。", "options": ["あさ", "ひる", "よる"], "answer": "あさ"},
                {"question": "だれですか。", "options": ["先生", "学生"], "answer": "学生", "explanation": "B."},
                {"question": "どこですか。", "options": ["駅", "学校"], "answer": "学校"},
            ],
            "fillIn": {
                "instruction": "Complete the notes.",
                "lines": ["あいさつ：{{おはよう}}ございます", ["きぶん：", {"answer": "元気", "accepted": ["げんき"]}]],
            },
        }
    ],
    "writing": [
        {
            "key": "coffee",
            "type": "ordering",
            "title": "Build the sentence",
            "tiles": ["私は", "コーヒーを", "飲みます"],
            "accepted": ["私はコーヒーを飲みます。"],
            "explanation": "The verb comes last.",
        },
        {
            "key": "topic",
            "type": "fill-blank",
            "title": "The topic particle",
            "text": ["私{{は}}学生です。"],
        },
    ],
}


def write(root: Path, lesson: dict | None = None, course: dict | None = None) -> Path:
    folder = root / "n5" / "basics"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "course.json").write_text(json.dumps(course or COURSE, ensure_ascii=False), encoding="utf-8")
    (folder / "01-greetings.json").write_text(json.dumps(lesson or LESSON, ensure_ascii=False), encoding="utf-8")
    return root


def lesson_with(**changes) -> dict:
    lesson = copy.deepcopy(LESSON)
    lesson.update(changes)
    return lesson


# Checking files


def test_a_complete_lesson_loads_without_errors_or_warnings(tmp_path):
    content = load(write(tmp_path))

    assert (content.errors, content.warnings) == ([], [])
    assert [(course.level, course.file.key) for course in content.courses] == [("N5", "n5-basics")]
    lesson = content.lessons[0].file
    assert lesson.vocabulary[1].item_key == "こんにちは"  # a kana-only word is keyed by its kana


def test_listening_becomes_questions_by_index_and_fill_in_segments_with_generated_ids(tmp_path):
    item = load(write(tmp_path)).lessons[0].file.listening[0]

    content = listening_content(item).model_dump(mode="json")
    lines = content["fillIn"]["lines"]

    assert [(question["id"], question["answer"]) for question in content["questions"]] == [
        ("q1", 0),
        ("q2", 1),
        ("q3", 1),
    ]
    assert lines[0] == [
        {"type": "text", "text": "あいさつ："},
        {"type": "blank", "blank": {"id": "b1", "answer": "おはよう", "acceptedAnswers": [], "explanation": None}},
        {"type": "text", "text": "ございます"},
    ]
    assert lines[1][1]["blank"] == {
        "id": "b2",
        "answer": "元気",
        "acceptedAnswers": ["げんき"],
        "explanation": None,
    }


def test_errors_name_the_file_and_the_place_in_it(tmp_path):
    lesson = copy.deepcopy(LESSON)
    lesson["reading"][0]["questions"][0]["answer"] = "ベトナム"
    lesson["writing"][0]["accepted"] = ["コーヒーを私は飲みます。"]
    lesson["listening"][0]["questions"][2]["answer"] = "家"
    lesson["listening"][0]["fillIn"]["lines"] = ["no blanks here"]
    lesson["dialogues"][0]["lines"][1]["speaker"] = "A"  # now only A speaks, and the learner is B
    lesson["kanji"].append({"key": "hito", "kanji": "日", "meaning": "sun"})
    lesson["kanji"].append({"key": "intro", "kanji": "本", "meaning": "book"})  # fine: only the reading uses it

    errors = load(write(tmp_path, lesson)).errors

    file = "n5/basics/01-greetings.json"
    assert f"{file}: reading[0].questions[0]: no option matches the answer 'ベトナム'" in errors
    assert f"{file}: writing[0].accepted[0]: must be the tiles joined in order (final punctuation aside)" in errors
    assert f"{file}: listening[0].questions[2]: no option matches the answer '家'" in errors
    assert f"{file}: listening[0].fillIn: has no blanks to fill" in errors
    assert any(error.startswith(f"{file}: dialogues[0]: needs lines by at least two speakers") for error in errors)
    assert f"{file}: dialogues[0].learner: 'B' speaks no line (A)" in errors
    assert f"{file}: kanji: key 'hito' is used by 2 items" in errors
    assert not any("'intro'" in error for error in errors)


def test_misspelt_fields_and_wrong_types_are_errors(tmp_path):
    lesson = lesson_with(titel="Greetings")
    lesson["kanji"][0]["difficulty"] = "trivial"

    errors = load(write(tmp_path, lesson)).errors

    assert any("01-greetings.json: titel: Extra inputs are not permitted" in error for error in errors)
    assert any("01-greetings.json: kanji[0].difficulty:" in error for error in errors)


def test_warnings_for_a_missing_skill_and_a_passage_without_lesson_words(tmp_path):
    lesson = lesson_with(listening=[])
    lesson["reading"][0]["paragraphs"] = ["今日はいい天気です。"]
    lesson["reading"][0]["translation"] = ["It's nice weather today."]

    warnings = load(write(tmp_path, lesson)).warnings

    assert any(warning.startswith("N5: no listening items") for warning in warnings)
    assert any("reading[0]: uses none of the lesson's vocabulary" in warning for warning in warnings)


def test_listening_without_three_questions_is_a_warning(tmp_path):
    lesson = copy.deepcopy(LESSON)
    del lesson["listening"][0]["questions"][2]

    content = load(write(tmp_path, lesson))

    assert content.errors == []
    assert "n5/basics/01-greetings.json: listening[0]: 2 questions; the norm is 3" in content.warnings


def test_a_transcript_has_at_most_two_speakers_and_real_voices(tmp_path):
    lesson = copy.deepcopy(LESSON)
    lesson["listening"][0]["transcript"] = [
        {"speaker": "A", "text": "おはよう。"},
        {"speaker": "B", "text": "おはよう。"},
        {"speaker": "C", "text": "おはよう。"},
    ]
    lesson["listening"][0]["voices"] = {"A": "Kore", "B": "Bob", "D": "Puck"}

    errors = load(write(tmp_path, lesson)).errors

    file = "n5/basics/01-greetings.json"
    assert f"{file}: listening[0].transcript: 3 speakers; Gemini voices at most 2 at once" in errors
    assert any(error.startswith(f"{file}: listening[0].voices: 'Bob' isn't a Gemini voice") for error in errors)
    assert f"{file}: listening[0].voices: 'D' speaks no line of the transcript" in errors


def test_missing_media_is_a_warning_when_a_media_folder_is_given(tmp_path):
    media = tmp_path / "media"
    media.mkdir()

    content = load(write(tmp_path / "content"), media_dir=media)

    assert content.errors == []
    file = "n5/basics/01-greetings.json"
    assert f"{file}: listening[0]: media file not found: listening/morning.mp3" in content.warnings
    assert f"{file}: listening[0]: media file not found: listening/morning.pdf" in content.warnings


# Importing


async def test_import_creates_everything_with_stable_keys(tmp_path, session_factory):
    async with session_factory() as db:
        result = await import_content(db, load(write(tmp_path)))
        await db.commit()

    assert dict(result.created) == {
        "course": 1,
        "lesson": 1,
        "vocabulary": 2,
        "reading": 1,
        "dialogue": 1,
        "kanji": 1,
        "listening": 1,
        "writing": 2,
    }
    async with session_factory() as db:
        lesson = await db.scalar(select(Lesson))
        assert (lesson.content_key, lesson.difficulty) == ("n5-basics-greetings", "N5")
        keys = set(await db.scalars(select(Vocabulary.content_key)))
        assert keys == {"n5-basics-greetings/vocabulary/学生", "n5-basics-greetings/vocabulary/こんにちは"}
        passage = await db.scalar(select(ReadingPassage))
        assert passage.content_japanese == "私はアンです。\n大学の学生です。"
        assert await db.scalar(select(func.count()).select_from(DialogueExchange)) == 2
        assert await db.scalar(select(Dialogue.learner_role)) == "B"
        ordering = await db.scalar(select(WritingExercise).where(WritingExercise.type == "ordering"))
        assert ordering.content["acceptedAnswers"] == ["私はコーヒーを飲みます。"]
        listening = await db.scalar(select(ListeningExercise))
        assert (listening.audio_url, listening.script_url) == ("listening/morning.mp3", "listening/morning.pdf")
        assert listening.content["questions"][1]["answer"] == 1


async def test_reimport_updates_in_place_and_keeps_learner_history(tmp_path, session_factory):
    async with session_factory() as db:
        await import_content(db, load(write(tmp_path)))
        await db.commit()
        passage = await db.scalar(select(ReadingPassage))
        user = User(username="linh", email="linh@example.com", hashed_password="x")
        db.add(user)
        await db.flush()
        db.add(
            ReadingAttempt(
                user_id=user.id, passage_id=passage.id, score=100, passed=True, completed_at=datetime.now(UTC)
            )
        )
        await db.commit()
        passage_id, question_ids = passage.id, set(await db.scalars(select(ReadingQuestion.id)))

    fixed = copy.deepcopy(LESSON)
    fixed["reading"][0]["questions"][0]["question"] = "アンさんの仕事は何ですか。"  # a better wording
    fixed["reading"][0]["questions"].append({"question": "何語?", "options": ["日本語", "英語"], "answer": "日本語"})
    async with session_factory() as db:
        result = await import_content(db, load(write(tmp_path, fixed)))
        await db.commit()

    assert (result.created["reading"], result.updated["reading"]) == (0, 1)
    async with session_factory() as db:
        passage = await db.scalar(select(ReadingPassage))
        questions = list(await db.scalars(select(ReadingQuestion).order_by(ReadingQuestion.sort_order)))
        assert passage.id == passage_id
        assert question_ids < {question.id for question in questions}  # same rows, plus the new question
        assert questions[0].question_text == "アンさんの仕事は何ですか。"
        assert await db.scalar(select(func.count()).select_from(ReadingAttempt)) == 1


async def test_answered_questions_cannot_be_removed(tmp_path, session_factory):
    async with session_factory() as db:
        await import_content(db, load(write(tmp_path)))
        passage = await db.scalar(select(ReadingPassage))
        user = User(username="linh", email="linh@example.com", hashed_password="x")
        db.add(user)
        await db.flush()
        db.add(ReadingAttempt(user_id=user.id, passage_id=passage.id, score=0, completed_at=datetime.now(UTC)))
        await db.commit()

    shorter = copy.deepcopy(LESSON)
    shorter["reading"][0]["questions"].pop()
    async with session_factory() as db:
        with pytest.raises(ContentImportError) as raised:
            await import_content(db, load(write(tmp_path, shorter)))
        await db.rollback()

    assert "learners have answered it, so its questions can't be removed" in raised.value.problems[0]
    async with session_factory() as db:
        assert await db.scalar(select(func.count()).select_from(ReadingQuestion)) == 4


async def test_items_removed_from_the_files_are_reported_not_deleted(tmp_path, session_factory):
    async with session_factory() as db:
        await import_content(db, load(write(tmp_path)))
        await db.commit()

    async with session_factory() as db:
        result = await import_content(db, load(write(tmp_path, lesson_with(vocabulary=LESSON["vocabulary"][:1]))))
        await db.commit()

    assert result.missing == {"vocabulary": ["n5-basics-greetings/vocabulary/こんにちは"]}
    async with session_factory() as db:
        assert await db.scalar(select(func.count()).select_from(Vocabulary)) == 2


async def test_older_unkeyed_rows_are_reported(tmp_path, session_factory):
    async with session_factory() as db:
        await import_content(db, load(write(tmp_path)))
        level = await db.scalar(select(Course.level_id))
        db.add(Course(title="Old demo course", level_id=level, sort_order=9))
        await db.commit()

    async with session_factory() as db:
        result = await import_content(db, load(write(tmp_path)))

    assert result.unkeyed == {"course": 1}


async def test_unanswered_passages_keep_their_question_ids_and_can_lose_questions(tmp_path, session_factory):
    async with session_factory() as db:
        await import_content(db, load(write(tmp_path)))
        await db.commit()
        first_ids = list(await db.scalars(select(ReadingQuestion.id).order_by(ReadingQuestion.sort_order)))

    shorter = copy.deepcopy(LESSON)
    shorter["reading"][0]["questions"].pop()
    async with session_factory() as db:
        await import_content(db, load(write(tmp_path, shorter)))
        await db.commit()
        ids = list(await db.scalars(select(ReadingQuestion.id).order_by(ReadingQuestion.sort_order)))

    assert ids == first_ids[:3]  # edited in place; only the removed question is gone
