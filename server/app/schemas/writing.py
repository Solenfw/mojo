"""Writing skill: kanji canvas with AI rating, and typed exercises (Sentence Completion, Paragraph Writing)."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field

from app.schemas.base import ApiResponse, CamelModel
from app.schemas.practice import ExerciseAttemptData, SegmentContent, SegmentRead


class KanjiPracticeRead(CamelModel):
    id: int
    title: str
    kanji: str
    difficulty: str | None = None
    xp_reward: int


class KanjiPracticeResponse(ApiResponse[KanjiPracticeRead]):
    pass


class EvaluateWritingRequest(CamelModel):
    """The target kanji is loaded from the KanjiPractice row, not taken from the client."""

    kanji_practice_id: int = Field(gt=0)
    image_base64: str


class EvaluateWritingData(CamelModel):
    attempt_id: int
    score: int
    feedback: str
    xp_earned: int


class EvaluateWritingResponse(ApiResponse[EvaluateWritingData]):
    pass


# Typed exercises. See app.schemas.practice for the blank/segment shapes.

WritingExerciseType = Literal["fill-blank", "ordering", "paragraph-cloze", "guided-writing"]
WritingCategory = Literal["sentence", "paragraph"]
CATEGORY_TYPES: dict[str, tuple[str, ...]] = {
    "sentence": ("fill-blank", "ordering"),
    "paragraph": ("paragraph-cloze", "guided-writing"),
}
ORDERING_BLANK_ID = "sentence"  # an ordering exercise is graded as one blank: the whole sentence


class FillBlankContent(CamelModel):
    type: Literal["fill-blank"]
    instruction: str | None = None
    segments: list[SegmentContent]  # each blank carries its own explanation
    translation: str | None = None


class OrderingContent(CamelModel):
    type: Literal["ordering"]
    tiles: list[str] = Field(min_length=2)  # in answer order; served shuffled
    distractors: list[str] = []  # tiles that don't belong in the sentence; not served yet
    accepted_answers: list[str] = Field(min_length=1)  # full sentences; the first is the one revealed
    explanation: str
    translation: str | None = None


class ParagraphClozeContent(CamelModel):
    type: Literal["paragraph-cloze"]
    focus: str  # the grammar or vocabulary the blanks target
    segments: list[SegmentContent]
    word_bank: list[str]  # answers plus distractors, shown in Easy mode only
    translation: str | None = None


class Requirement(CamelModel):
    id: str
    kind: Literal["grammar", "vocabulary"]
    label: str
    detect: list[str]  # substrings that count as "used" (the client's sample grader)


class SentenceRange(CamelModel):
    min: int = Field(ge=1)
    max: int = Field(ge=1)


class GuidedWritingContent(CamelModel):
    """Feedback only: never scored, so it has no attempts and doesn't count towards progress."""

    type: Literal["guided-writing"]
    prompt: str
    prompt_translation: str | None = None
    requirements: list[Requirement]
    target_sentences: SentenceRange
    sample_answer: str  # a natural model answer


WritingContent = Annotated[
    FillBlankContent | OrderingContent | ParagraphClozeContent | GuidedWritingContent, Field(discriminator="type")
]


class WritingExerciseSummary(CamelModel):
    id: int
    lesson_id: int
    type: WritingExerciseType
    title: str
    item_count: int  # blanks, 1 for an ordering, 0 for guided writing (no score)
    xp_reward: int
    passed: bool  # by the signed-in learner, at least once


class WritingExerciseListResponse(ApiResponse[list[WritingExerciseSummary]]):
    pass


class FillBlankExerciseRead(CamelModel):
    type: Literal["fill-blank"]
    id: int
    lesson_id: int
    title: str
    xp_reward: int
    instruction: str | None = None
    segments: list[SegmentRead]
    translation: str | None = None


class OrderingExerciseRead(CamelModel):
    type: Literal["ordering"]
    id: int
    lesson_id: int
    title: str
    xp_reward: int
    tiles: list[str]  # shuffled; joined without spaces to form the answer
    translation: str | None = None


class ParagraphClozeExerciseRead(CamelModel):
    type: Literal["paragraph-cloze"]
    id: int
    lesson_id: int
    title: str
    xp_reward: int
    focus: str
    segments: list[SegmentRead]
    word_bank: list[str]
    translation: str | None = None


class GuidedWritingExerciseRead(CamelModel):
    type: Literal["guided-writing"]
    id: int
    lesson_id: int
    title: str
    xp_reward: int
    prompt: str
    prompt_translation: str | None = None
    requirements: list[Requirement]
    target_sentences: SentenceRange
    sample_answer: str


WritingExerciseRead = Annotated[
    FillBlankExerciseRead | OrderingExerciseRead | ParagraphClozeExerciseRead | GuidedWritingExerciseRead,
    Field(discriminator="type"),
]


class WritingExerciseResponse(ApiResponse[WritingExerciseRead]):
    pass


class SubmitWritingExerciseAttemptResponse(ApiResponse[ExerciseAttemptData]):
    pass
