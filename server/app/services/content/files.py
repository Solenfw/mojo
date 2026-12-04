"""
Content files (server/content, described in docs/DATA_FORMAT.md): their schema, loading them, and every
check that can be made without the database. Nothing here writes anything; see importer.py.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from itertools import count
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import ConfigDict, Field, ValidationError

from app.clients.speech import MAX_SPEAKERS, VOICES
from app.schemas.base import CamelModel
from app.schemas.listening import FillInContent, ListeningContent, ListeningQuestionContent
from app.schemas.practice import BlankContent, BlankSegmentContent, SegmentContent, TextSegmentContent, blanks_in
from app.schemas.writing import (
    FillBlankContent,
    GuidedWritingContent,
    OrderingContent,
    ParagraphClozeContent,
    Requirement,
    SentenceRange,
)
from app.services import kanji_grader
from app.services.practice import WRITING_MATCH, normalize_answer

LEVEL_FOLDERS = {"n5": "N5", "n4": "N4", "n3": "N3", "n2": "N2", "n1": "N1"}
COURSE_FILE = "course.json"
MIN_GOOD_QUESTIONS = 4  # with fewer, one mistake fails a passage (the pass mark is 70%)
LISTENING_QUESTIONS = 3  # the norm: three questions and one fill-in task per audio

# Default XP, matching the database defaults.
XP = {"vocabulary": 5, "reading": 10, "dialogue": 15, "kanji": 10, "listening": 10, "writing": 10}

Slug = Annotated[str, Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=80)]
ItemKey = Annotated[str, Field(pattern=r"^[^/\s]+$", max_length=80)]
Xp = Annotated[int, Field(ge=0, le=1000)]
Text = Annotated[str, Field(min_length=1)]


class FileModel(CamelModel):
    model_config = ConfigDict(extra="forbid")  # a misspelt field is an error, not silently ignored


# Blanks: an object, or {{answer}} inside a string.


class BlankFile(FileModel):
    answer: Text
    accepted: list[Text] = []
    explanation: str | None = None


TextParts = Annotated[list[str | BlankFile], Field(min_length=1)]
SHORTHAND = re.compile(r"\{\{(.+?)\}\}")


# Course and lesson


class CourseFile(FileModel):
    key: Slug
    title: Text
    order: int = Field(ge=1)


class VocabularyFile(FileModel):
    key: ItemKey | None = None  # defaults to the kanji, or the kana
    kanji: str | None = None
    kana: Text
    romaji: Text
    meaning: Text
    example: str | None = None
    example_translation: str | None = None
    xp: Xp | None = None

    @property
    def item_key(self) -> str:
        return self.key or self.kanji or self.kana


class QuestionFile(FileModel):
    question: Text
    options: list[Text] = Field(min_length=2, max_length=6)
    answer: Text  # the text of the correct option


class ReadingFile(FileModel):
    key: ItemKey
    title: str | None = None
    paragraphs: list[Text] = Field(min_length=1)
    translation: list[str] | None = None
    questions: list[QuestionFile] = Field(min_length=1)
    xp: Xp | None = None


class DialogueLineFile(FileModel):
    speaker: Text
    ja: Text
    romaji: Text
    en: Text


class DialogueFile(FileModel):
    key: ItemKey
    title: Text
    description: str | None = None
    learner: str | None = None  # the speaker the learner plays; default: everyone but the first speaker
    lines: list[DialogueLineFile] = Field(min_length=2)
    xp: Xp | None = None


class KanjiFile(FileModel):
    key: ItemKey
    kanji: Text
    meaning: Text
    difficulty: Literal["easy", "medium", "hard"] | None = None
    xp: Xp | None = None


class ListeningQuestionFile(QuestionFile):
    explanation: str | None = None


FillInLine = Text | Annotated[list[str | BlankFile], Field(min_length=1)]  # a string with {{…}}, or parts


class FillInFile(FileModel):
    instruction: str | None = None
    lines: list[FillInLine] = Field(min_length=1)


class TranscriptLineFile(FileModel):
    speaker: Text
    text: Text


class ListeningFile(FileModel):
    key: ItemKey
    title: Text
    audio: Text
    script: str | None = None  # downloadable after the attempt, e.g. a PDF
    questions: list[ListeningQuestionFile] = Field(min_length=1)
    fill_in: FillInFile
    # What scripts/listening_audio.py voices into `audio` (and writes to `script`); never shown to learners.
    transcript: list[TranscriptLineFile] = []
    voices: dict[str, str] = {}  # speaker -> Gemini prebuilt voice
    style: str | None = None  # how it's read, e.g. "speaking slowly and clearly"
    xp: Xp | None = None


class FillBlankFile(FileModel):
    key: ItemKey
    type: Literal["fill-blank"]
    title: Text
    instruction: str | None = None
    text: TextParts
    translation: str | None = None
    xp: Xp | None = None


class OrderingFile(FileModel):
    key: ItemKey
    type: Literal["ordering"]
    title: Text
    tiles: list[Text] = Field(min_length=2)  # in answer order
    distractors: list[Text] = []
    accepted: list[Text] = Field(min_length=1)  # full sentences; the first is revealed
    explanation: Text
    translation: str | None = None
    xp: Xp | None = None


class ParagraphClozeFile(FileModel):
    key: ItemKey
    type: Literal["paragraph-cloze"]
    title: Text
    focus: Text
    text: TextParts
    word_bank: list[Text] = Field(min_length=1)
    translation: str | None = None
    xp: Xp | None = None


class RequirementFile(FileModel):
    key: ItemKey
    kind: Literal["grammar", "vocabulary"]
    label: Text
    detect: list[Text] = Field(min_length=1)


class SentencesFile(FileModel):
    min: int = Field(ge=1)
    max: int = Field(ge=1)


class GuidedWritingFile(FileModel):
    key: ItemKey
    type: Literal["guided-writing"]
    title: Text
    prompt: Text
    prompt_translation: str | None = None
    requirements: list[RequirementFile] = Field(min_length=1)
    sentences: SentencesFile
    sample_answer: Text
    xp: Xp | None = None


WritingFile = Annotated[
    FillBlankFile | OrderingFile | ParagraphClozeFile | GuidedWritingFile, Field(discriminator="type")
]


class LessonFile(FileModel):
    key: Slug
    title: Text
    summary: str | None = None
    order: int = Field(ge=1)
    estimated_minutes: int | None = Field(default=None, ge=1)
    vocabulary: list[VocabularyFile] = []
    reading: list[ReadingFile] = []
    dialogues: list[DialogueFile] = []
    kanji: list[KanjiFile] = []
    listening: list[ListeningFile] = []
    writing: list[WritingFile] = []


# Converting to what the database stores (the same models the API validates content with)


def _ids() -> Iterator[str]:
    return (f"b{n}" for n in count(1))


def _blank(blank: BlankFile, blank_id: str) -> BlankContent:
    return BlankContent(
        id=blank_id, answer=blank.answer, accepted_answers=blank.accepted, explanation=blank.explanation
    )


def segments(parts: list[str | BlankFile], ids: Iterator[str]) -> list[SegmentContent]:
    """Strings and blanks to segments; `{{answer}}` inside a string is a blank."""
    result: list[SegmentContent] = []
    for part in parts:
        if isinstance(part, BlankFile):
            result.append(BlankSegmentContent(type="blank", blank=_blank(part, next(ids))))
            continue
        position = 0
        for match in SHORTHAND.finditer(part):
            if match.start() > position:
                result.append(TextSegmentContent(type="text", text=part[position : match.start()]))
            blank = BlankContent(id=next(ids), answer=match.group(1))
            result.append(BlankSegmentContent(type="blank", blank=blank))
            position = match.end()
        if position < len(part):
            result.append(TextSegmentContent(type="text", text=part[position:]))
    return result


def fill_in_lines(fill_in: FillInFile) -> list[list[SegmentContent]]:
    ids = _ids()  # blank ids run across the lines: b1, b2, …
    return [segments([line] if isinstance(line, str) else line, ids) for line in fill_in.lines]


def listening_content(item: ListeningFile) -> ListeningContent:
    """Call only on checked content: every answer is one of its options."""
    return ListeningContent(
        questions=[
            ListeningQuestionContent(
                id=f"q{number}",
                question=question.question,
                options=question.options,
                answer=question.options.index(question.answer),
                explanation=question.explanation,
            )
            for number, question in enumerate(item.questions, start=1)
        ],
        fill_in=FillInContent(instruction=item.fill_in.instruction, lines=fill_in_lines(item.fill_in)),
    )


def writing_content(
    item: FillBlankFile | OrderingFile | ParagraphClozeFile | GuidedWritingFile,
) -> FillBlankContent | OrderingContent | ParagraphClozeContent | GuidedWritingContent:
    if isinstance(item, FillBlankFile):
        return FillBlankContent(
            type="fill-blank",
            instruction=item.instruction,
            segments=segments(item.text, _ids()),
            translation=item.translation,
        )
    if isinstance(item, OrderingFile):
        return OrderingContent(
            type="ordering",
            tiles=item.tiles,
            distractors=item.distractors,
            accepted_answers=item.accepted,
            explanation=item.explanation,
            translation=item.translation,
        )
    if isinstance(item, ParagraphClozeFile):
        return ParagraphClozeContent(
            type="paragraph-cloze",
            focus=item.focus,
            segments=segments(item.text, _ids()),
            word_bank=item.word_bank,
            translation=item.translation,
        )
    return GuidedWritingContent(
        type="guided-writing",
        prompt=item.prompt,
        prompt_translation=item.prompt_translation,
        requirements=[
            Requirement(id=req.key, kind=req.kind, label=req.label, detect=req.detect) for req in item.requirements
        ],
        target_sentences=SentenceRange(min=item.sentences.min, max=item.sentences.max),
        sample_answer=item.sample_answer,
    )


def item_content_key(lesson_key: str, kind: str, key: str) -> str:
    """The stable key stored on an item's row: unique across all content."""
    return f"{lesson_key}/{kind}/{key}"


# Loading


@dataclass(frozen=True)
class LoadedCourse:
    level: str  # ProficiencyLevel.name, e.g. "N5"
    path: Path
    file: CourseFile


@dataclass(frozen=True)
class LoadedLesson:
    level: str
    course_key: str
    path: Path
    file: LessonFile


@dataclass
class Content:
    courses: list[LoadedCourse] = field(default_factory=list)
    lessons: list[LoadedLesson] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _where(loc: tuple[int | str, ...]) -> str:
    """('reading', 0, 'questions', 2) -> 'reading[0].questions[2]'."""
    text = ""
    for part in loc:
        text += f"[{part}]" if isinstance(part, int) else (f".{part}" if text else str(part))
    return text


def _parse[M: FileModel](model: type[M], path: Path, root: Path, errors: list[str]) -> M | None:
    name = path.relative_to(root).as_posix()
    try:
        data: Any = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as exc:
        errors.append(f"{name}: can't read the file ({exc})")
        return None
    except json.JSONDecodeError as exc:
        errors.append(f"{name}: invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}")
        return None
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        for error in exc.errors():
            # Union members appear in the location ("FillBlankFile", tagged-union tags); leave them out.
            loc = tuple(part for part in error["loc"] if not (isinstance(part, str) and part[:1].isupper()))
            loc = tuple(part for part in loc if part not in {"str", "BlankFile"} and not str(part).startswith("list["))
            errors.append(f"{name}: {_where(loc) or '(file)'}: {error['msg']}")
        return None


def load(root: Path, *, media_dir: Path | None = None) -> Content:
    """
    Read every course and lesson under `root` and check them. Errors make the content unusable; warnings
    don't. `media_dir`, when given, is a local copy of the media root; files missing from it are warnings
    (the media may already be in the bucket, or not be ready yet).
    """
    content = Content()
    if not root.is_dir():
        content.errors.append(f"{root}: no such content folder")
        return content

    for level_dir in sorted(path for path in root.iterdir() if path.is_dir() and not path.name.startswith(".")):
        level = LEVEL_FOLDERS.get(level_dir.name)
        if level is None:
            content.errors.append(f"{level_dir.name}/: not a level folder (use one of: {', '.join(LEVEL_FOLDERS)})")
            continue
        for course_dir in sorted(path for path in level_dir.iterdir() if path.is_dir()):
            course_path = course_dir / COURSE_FILE
            if not course_path.is_file():
                content.errors.append(f"{course_dir.relative_to(root).as_posix()}/: missing {COURSE_FILE}")
                continue
            course = _parse(CourseFile, course_path, root, content.errors)
            if course is None:
                continue
            content.courses.append(LoadedCourse(level, course_path, course))
            for lesson_path in sorted(course_dir.glob("*.json")):
                if lesson_path.name == COURSE_FILE:
                    continue
                lesson_file = _parse(LessonFile, lesson_path, root, content.errors)
                if lesson_file is not None:
                    content.lessons.append(LoadedLesson(level, course.key, lesson_path, lesson_file))

    _check_keys_and_order(content, root)
    for lesson in content.lessons:
        _check_lesson(lesson, root, media_dir, content)
    _check_levels(content)
    return content


def _check_keys_and_order(content: Content, root: Path) -> None:
    def name(path: Path) -> str:
        return path.relative_to(root).as_posix()

    for key, total in Counter(course.file.key for course in content.courses).items():
        if total > 1:
            content.errors.append(f"course key {key!r} is used by {total} courses")
    for key, total in Counter(lesson.file.key for lesson in content.lessons).items():
        if total > 1:
            content.errors.append(f"lesson key {key!r} is used by {total} lessons")
    for (level, order), total in Counter((course.level, course.file.order) for course in content.courses).items():
        if total > 1:
            content.errors.append(f"{total} {level} courses have order {order}")
    for lesson in content.lessons:
        same = [
            other
            for other in content.lessons
            if other.course_key == lesson.course_key and other.file.order == lesson.file.order
        ]
        if len(same) > 1 and same[0] is lesson:
            files = ", ".join(name(other.path) for other in same)
            content.errors.append(f"lessons with the same order {lesson.file.order}: {files}")


def _check_lesson(lesson: LoadedLesson, root: Path, media_dir: Path | None, content: Content) -> None:
    name = lesson.path.relative_to(root).as_posix()
    file = lesson.file

    def error(where: str, message: str) -> None:
        content.errors.append(f"{name}: {where}: {message}")

    def warning(where: str, message: str) -> None:
        content.warnings.append(f"{name}: {where}: {message}")

    def check_questions(where: str, questions: list[QuestionFile] | list[ListeningQuestionFile]) -> None:
        for number, question in enumerate(questions):
            if len(set(question.options)) != len(question.options):
                error(f"{where}.questions[{number}]", "options must be different from each other")
            if question.answer not in question.options:
                error(f"{where}.questions[{number}]", f"no option matches the answer {question.answer!r}")

    # Stored keys include the kind (item_content_key), so a word and a kanji can share one.
    keys = {
        "vocabulary": [word.item_key for word in file.vocabulary],
        "reading": [item.key for item in file.reading],
        "dialogues": [item.key for item in file.dialogues],
        "kanji": [item.key for item in file.kanji],
        "listening": [item.key for item in file.listening],
        "writing": [item.key for item in file.writing],
    }
    for kind, kind_keys in keys.items():
        for key, total in Counter(kind_keys).items():
            if total > 1:
                error(kind, f"key {key!r} is used by {total} items")
    for index, word in enumerate(file.vocabulary):
        if "/" in word.item_key or any(char.isspace() for char in word.item_key):
            error(f"vocabulary[{index}]", f"key {word.item_key!r} can't contain '/' or spaces; set `key`")

    for index, passage in enumerate(file.reading):
        where = f"reading[{index}]"
        if passage.translation is not None and len(passage.translation) != len(passage.paragraphs):
            error(where, f"{len(passage.translation)} translations for {len(passage.paragraphs)} paragraphs")
        check_questions(where, passage.questions)
        text = "\n".join(passage.paragraphs)
        if file.vocabulary and not any((word.kanji or word.kana) in text for word in file.vocabulary):
            warning(where, "uses none of the lesson's vocabulary, so passing it adds no words to review")
        if len(passage.questions) < MIN_GOOD_QUESTIONS:
            warning(where, f"{len(passage.questions)} questions: one mistake fails it; use 4 or 5")

    for index, dialogue in enumerate(file.dialogues):
        speakers = {line.speaker for line in dialogue.lines}
        if len(speakers) < 2:
            error(f"dialogues[{index}]", "needs lines by at least two speakers (the app and the learner)")
        if dialogue.learner is not None and dialogue.learner not in speakers:
            error(f"dialogues[{index}].learner", f"{dialogue.learner!r} speaks no line ({', '.join(sorted(speakers))})")

    for index, practice in enumerate(file.kanji):
        if not kanji_grader.reference(practice.kanji):
            warning(
                f"kanji[{index}]", f"no stroke reference for {practice.kanji}, so it can't be graded; run kanji_strokes"
            )

    for index, item in enumerate(file.listening):
        where = f"listening[{index}]"
        for media in (item.audio, item.script):
            if media and media_dir is not None and not (media_dir / media.lstrip("/")).is_file():
                warning(where, f"media file not found: {media}")
        check_questions(where, item.questions)
        if len(item.questions) != LISTENING_QUESTIONS:
            warning(where, f"{len(item.questions)} questions; the norm is {LISTENING_QUESTIONS}")
        if not any(blanks_in(line) for line in fill_in_lines(item.fill_in)):
            error(f"{where}.fillIn", "has no blanks to fill")
        speakers = {line.speaker for line in item.transcript}
        if len(speakers) > MAX_SPEAKERS:
            error(f"{where}.transcript", f"{len(speakers)} speakers; Gemini voices at most {MAX_SPEAKERS} at once")
        for speaker, voice in item.voices.items():
            if speaker not in speakers:
                error(f"{where}.voices", f"{speaker!r} speaks no line of the transcript")
            if voice not in VOICES:
                error(f"{where}.voices", f"{voice!r} isn't a Gemini voice ({', '.join(sorted(VOICES))})")

    for index, exercise in enumerate(file.writing):
        where = f"writing[{index}]"
        if isinstance(exercise, FillBlankFile | ParagraphClozeFile):
            answers = [blank.answer for blank in blanks_in(segments(exercise.text, _ids()))]
            if not answers:
                error(where, "has no blanks to fill")
            if isinstance(exercise, ParagraphClozeFile) and (
                missing := [a for a in answers if a not in exercise.word_bank]
            ):
                error(f"{where}.wordBank", f"is missing the answers {', '.join(missing)}")
        elif isinstance(exercise, OrderingFile):
            if normalize_answer(exercise.accepted[0], WRITING_MATCH) != normalize_answer(
                "".join(exercise.tiles), WRITING_MATCH
            ):
                error(f"{where}.accepted[0]", "must be the tiles joined in order (final punctuation aside)")
        else:
            if exercise.sentences.min > exercise.sentences.max:
                error(f"{where}.sentences", "min is more than max")
            for key, total in Counter(req.key for req in exercise.requirements).items():
                if total > 1:
                    error(f"{where}.requirements", f"key {key!r} is used {total} times")


SKILL_ITEMS = {
    "vocabulary": lambda file: len(file.vocabulary),
    "reading": lambda file: len(file.reading),
    "speaking": lambda file: len(file.dialogues),
    # Guided writing is feedback only, so it doesn't count towards Writing.
    "writing": lambda file: len(file.kanji) + sum(item.type != "guided-writing" for item in file.writing),
    "listening": lambda file: len(file.listening),
}


def _check_levels(content: Content) -> None:
    """A skill without items at a level counts as 0% there and blocks unlocking the next level."""
    for level in sorted({lesson.level for lesson in content.lessons}, key=list(LEVEL_FOLDERS.values()).index):
        lessons = [lesson.file for lesson in content.lessons if lesson.level == level]
        for skill, items in SKILL_ITEMS.items():
            if not any(items(lesson) for lesson in lessons):
                content.warnings.append(
                    f"{level}: no {skill} items, so learners can never complete {level} or unlock the next level"
                )
