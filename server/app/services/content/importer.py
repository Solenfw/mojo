"""
Load checked content (files.py) into the database: rows are matched by their stable content key, then
created or updated in place, so learners' attempts, XP and progress survive a re-import. Nothing is
deleted except what a file no longer contains *inside* an item that no learner has answered (reading
questions); items, lessons and courses missing from the files are only reported.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import delete, exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Course,
    Dialogue,
    DialogueExchange,
    KanjiPractice,
    Lesson,
    ListeningExercise,
    ProficiencyLevel,
    ReadingAttempt,
    ReadingPassage,
    ReadingQuestion,
    ReadingQuestionOption,
    Vocabulary,
    WritingExercise,
)
from app.services.content.files import (
    XP,
    Content,
    QuestionFile,
    ReadingFile,
    item_content_key,
    listening_content,
    writing_content,
)

KEYED_MODELS: dict[str, type[Any]] = {
    "course": Course,
    "lesson": Lesson,
    "vocabulary": Vocabulary,
    "reading": ReadingPassage,
    "dialogue": Dialogue,
    "kanji": KanjiPractice,
    "listening": ListeningExercise,
    "writing": WritingExercise,
}


class ContentImportError(Exception):
    """The files are valid, but importing them would break existing data; nothing was written."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("\n".join(problems))
        self.problems = problems


@dataclass
class ImportResult:
    created: Counter[str] = field(default_factory=Counter)
    updated: Counter[str] = field(default_factory=Counter)
    missing: dict[str, list[str]] = field(default_factory=dict)  # in the database, no longer in the files
    unkeyed: dict[str, int] = field(default_factory=dict)  # rows with no content key (e.g. older demo data)


class _Rows:
    """Every keyed row of one kind, loaded once, so each item is a dict lookup instead of a query."""

    def __init__(self, db: AsyncSession, kind: str, rows: Sequence[Any], result: ImportResult) -> None:
        self.db, self.kind, self.result = db, kind, result
        self.by_key: dict[str, Any] = {row.content_key: row for row in rows}
        self.seen: set[str] = set()

    def upsert(self, model: type[Any], key: str, **values: Any) -> Any:
        self.seen.add(key)
        row = self.by_key.get(key)
        if row is None:
            row = model(content_key=key, **values)
            self.db.add(row)
            self.by_key[key] = row
            self.result.created[self.kind] += 1
        else:
            for name, value in values.items():
                setattr(row, name, value)
            self.result.updated[self.kind] += 1
        return row

    def missing(self) -> list[str]:
        return sorted(set(self.by_key) - self.seen)


async def import_content(db: AsyncSession, content: Content) -> ImportResult:
    """Create or update everything in `content`. The caller commits (or rolls back on an exception)."""
    if content.errors:
        raise ContentImportError(["the content has errors; run the check and fix them first"])
    result = ImportResult()
    problems: list[str] = []

    levels = {level.name: level.id for level in await db.scalars(select(ProficiencyLevel))}
    for name in {course.level for course in content.courses} - set(levels):
        problems.append(f"level {name} doesn't exist in the database (levels come from migrations)")
    if problems:
        raise ContentImportError(problems)

    rows: dict[str, _Rows] = {}
    for kind, model in KEYED_MODELS.items():
        keyed = await db.scalars(select(model).where(model.content_key.is_not(None)))
        rows[kind] = _Rows(db, kind, list(keyed), result)
        if unkeyed := await db.scalar(select(func.count()).select_from(model).where(model.content_key.is_(None))):
            result.unkeyed[kind] = unkeyed

    courses: dict[str, Course] = {}
    for course in content.courses:
        courses[course.file.key] = rows["course"].upsert(
            Course,
            course.file.key,
            title=course.file.title,
            level_id=levels[course.level],
            sort_order=course.file.order,
            status="active",
        )
    await db.flush()

    for loaded in content.lessons:
        file = loaded.file
        lesson = rows["lesson"].upsert(
            Lesson,
            file.key,
            course_id=courses[loaded.course_key].id,
            title=file.title,
            content=file.summary,
            difficulty=loaded.level,
            estimated_minutes=file.estimated_minutes,
            sort_order=file.order,
            status="active",
        )
        await db.flush()

        def key(kind: str, item_key: str, lesson_key: str = file.key) -> str:
            return item_content_key(lesson_key, kind, item_key)

        for word in file.vocabulary:
            rows["vocabulary"].upsert(
                Vocabulary,
                key("vocabulary", word.item_key),
                lesson_id=lesson.id,
                kanji=word.kanji,
                kana=word.kana,
                romaji=word.romaji,
                meaning=word.meaning,
                example_sentence=word.example,
                example_translation=word.example_translation,
                xp_reward=word.xp if word.xp is not None else XP["vocabulary"],
            )

        for passage_file in file.reading:
            passage = rows["reading"].upsert(
                ReadingPassage,
                key("reading", passage_file.key),
                lesson_id=lesson.id,
                title=passage_file.title,
                content_japanese="\n".join(passage_file.paragraphs),
                translation="\n".join(passage_file.translation) if passage_file.translation else None,
                xp_reward=passage_file.xp if passage_file.xp is not None else XP["reading"],
            )
            await db.flush()
            problems += await _sync_questions(db, passage, passage_file, loaded.path.name)

        for dialogue_file in file.dialogues:
            dialogue = rows["dialogue"].upsert(
                Dialogue,
                key("dialogue", dialogue_file.key),
                lesson_id=lesson.id,
                title=dialogue_file.title,
                description=dialogue_file.description,
                learner_role=dialogue_file.learner,
                xp_reward=dialogue_file.xp if dialogue_file.xp is not None else XP["dialogue"],
            )
            await db.flush()
            # Attempts don't point at lines, so the script can simply be replaced.
            await db.execute(delete(DialogueExchange).where(DialogueExchange.dialogue_id == dialogue.id))
            db.add_all(
                DialogueExchange(
                    dialogue_id=dialogue.id,
                    order_index=order,
                    speaker=line.speaker,
                    ja_text=line.ja,
                    ja_romaji=line.romaji,
                    en_text=line.en,
                )
                for order, line in enumerate(dialogue_file.lines, start=1)
            )

        for kanji_file in file.kanji:
            rows["kanji"].upsert(
                KanjiPractice,
                key("kanji", kanji_file.key),
                lesson_id=lesson.id,
                title=kanji_file.meaning,
                kanji=kanji_file.kanji,
                difficulty=kanji_file.difficulty,
                xp_reward=kanji_file.xp if kanji_file.xp is not None else XP["kanji"],
            )

        for order, listening_file in enumerate(file.listening, start=1):
            rows["listening"].upsert(
                ListeningExercise,
                key("listening", listening_file.key),
                lesson_id=lesson.id,
                mode=listening_file.mode,
                title=listening_file.title,
                media_url=listening_file.media,
                poster_url=listening_file.poster,
                content=listening_content(listening_file).model_dump(mode="json"),
                xp_reward=listening_file.xp if listening_file.xp is not None else XP["listening"],
                sort_order=order,
            )

        for order, writing_file in enumerate(file.writing, start=1):
            rows["writing"].upsert(
                WritingExercise,
                key("writing", writing_file.key),
                lesson_id=lesson.id,
                type=writing_file.type,
                title=writing_file.title,
                content=writing_content(writing_file).model_dump(mode="json"),
                xp_reward=writing_file.xp if writing_file.xp is not None else XP["writing"],
                sort_order=order,
            )

    if problems:
        raise ContentImportError(problems)
    await db.flush()
    result.missing = {kind: missing for kind, kind_rows in rows.items() if (missing := kind_rows.missing())}
    return result


async def _sync_questions(db: AsyncSession, passage: ReadingPassage, file: ReadingFile, file_name: str) -> list[str]:
    """
    Make the passage's questions match the file. Questions and options are matched by position and edited
    in place, so their ids stay stable. Learners' saved answers point at them, so once a passage has been
    answered, questions and options can be edited and added but not removed; returns the problems found.
    """
    questions = list(
        await db.scalars(
            select(ReadingQuestion).where(ReadingQuestion.passage_id == passage.id).order_by(ReadingQuestion.sort_order)
        )
    )
    answered = await db.scalar(select(exists().where(ReadingAttempt.passage_id == passage.id)))
    where = f"{file_name}: reading {file.key!r}"
    problems: list[str] = []

    removed = questions[len(file.questions) :]
    if removed and answered:
        return [f"{where}: learners have answered it, so its questions can't be removed (change its key instead)"]
    if removed:
        removed_ids = [question.id for question in removed]
        await db.execute(delete(ReadingQuestionOption).where(ReadingQuestionOption.question_id.in_(removed_ids)))
        await db.execute(delete(ReadingQuestion).where(ReadingQuestion.id.in_(removed_ids)))

    for order, question_file in enumerate(file.questions, start=1):
        if order > len(questions):
            await _add_question(db, passage, question_file, order)
            continue
        question = questions[order - 1]
        question.question_text = question_file.question
        question.sort_order = order
        options = list(
            await db.scalars(
                select(ReadingQuestionOption)
                .where(ReadingQuestionOption.question_id == question.id)
                .order_by(ReadingQuestionOption.id)
            )
        )
        extra = options[len(question_file.options) :]
        if extra and answered:
            problems.append(f"{where}: question {order} has saved answers, so its options can't be removed")
            continue
        if extra:
            await db.execute(
                delete(ReadingQuestionOption).where(ReadingQuestionOption.id.in_([option.id for option in extra]))
            )
        for index, text in enumerate(question_file.options):
            correct = text == question_file.answer
            if index < len(options):
                options[index].option_text = text
                options[index].is_correct = correct
            else:
                db.add(ReadingQuestionOption(question_id=question.id, option_text=text, is_correct=correct))
    return problems


async def _add_question(db: AsyncSession, passage: ReadingPassage, file: QuestionFile, order: int) -> None:
    question = ReadingQuestion(passage_id=passage.id, question_text=file.question, sort_order=order)
    db.add(question)
    await db.flush()
    db.add_all(
        ReadingQuestionOption(question_id=question.id, option_text=text, is_correct=text == file.answer)
        for text in file.options
    )
