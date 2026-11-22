"""
Typed-answer building blocks shared by the listening fill-in task and writing exercises.

`*Content` models validate the JSON stored in an exercise's `content` column and include the answer
key. `*Read` models are what the client receives before answering: blanks carry only their id.
The answers, accepted variants and explanations come back in the attempt's results.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import Field

from app.schemas.base import CamelModel


class BlankContent(CamelModel):
    id: str
    answer: str  # canonical form, revealed after the attempt
    accepted_answers: list[str] = []  # kanji/kana variants, compared after normalization
    explanation: str | None = None


class TextSegmentContent(CamelModel):
    type: Literal["text"]
    text: str


class BlankSegmentContent(CamelModel):
    type: Literal["blank"]
    blank: BlankContent


SegmentContent = Annotated[TextSegmentContent | BlankSegmentContent, Field(discriminator="type")]


def blanks_in(segments: list[SegmentContent]) -> list[BlankContent]:
    return [segment.blank for segment in segments if isinstance(segment, BlankSegmentContent)]


class BlankRead(CamelModel):
    id: str


class TextSegmentRead(CamelModel):
    type: Literal["text"]
    text: str


class BlankSegmentRead(CamelModel):
    type: Literal["blank"]
    blank: BlankRead


SegmentRead = Annotated[TextSegmentRead | BlankSegmentRead, Field(discriminator="type")]


def read_segments(segments: list[SegmentContent]) -> list[SegmentRead]:
    return [
        BlankSegmentRead(type="blank", blank=BlankRead(id=segment.blank.id))
        if isinstance(segment, BlankSegmentContent)
        else TextSegmentRead(type="text", text=segment.text)
        for segment in segments
    ]


class BlankAnswerSubmission(CamelModel):
    blank_id: str = Field(min_length=1)
    text: str = Field(max_length=500)


class BlankResult(CamelModel):
    blank_id: str
    correct: bool
    answer: str  # the canonical answer
    explanation: str | None = None


class SubmitExerciseAttemptRequest(CamelModel):
    """Unanswered blanks count as wrong. An ordering exercise has one blank, ORDERING_BLANK_ID."""

    exercise_id: int = Field(gt=0)
    answers: list[BlankAnswerSubmission] = Field(max_length=100)


class ExerciseAttemptData(CamelModel):
    attempt_id: int
    score: float  # percent of blanks answered correctly
    passed: bool
    xp_earned: int
    completed_at: datetime
    results: list[BlankResult]
