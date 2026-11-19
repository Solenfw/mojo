from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import Field

from app.schemas.base import ApiResponse, CamelModel
from app.schemas.practice import BlankContent, BlankRead, ExerciseAttemptData, SegmentContent, SegmentRead


class ListeningOptionRead(CamelModel):
    id: int
    option_text: str


class ListeningQuestionRead(CamelModel):
    id: int
    question_text: str
    sort_order: int | None = None
    options: list[ListeningOptionRead] = []


class ListeningPracticeRead(CamelModel):
    id: int
    title: str
    source_type: Literal["dialogue", "song", "sentences"]
    audio_url: str | None = None
    transcript_japanese: str | None = None
    transcript_translation: str | None = None  # English
    xp_reward: int
    questions: list[ListeningQuestionRead] = []


class ListeningPracticeResponse(ApiResponse[ListeningPracticeRead]):
    pass


class ListeningAnswerSubmission(CamelModel):
    question_id: int = Field(gt=0)
    selected_option_id: int = Field(gt=0)


class SubmitListeningAttemptRequest(CamelModel):
    practice_id: int = Field(gt=0)
    answers: list[ListeningAnswerSubmission] = Field(min_length=1)


class SubmitListeningAttemptData(CamelModel):
    attempt_id: int
    score: float
    passed: bool
    xp_earned: int
    completed_at: datetime


class SubmitListeningAttemptResponse(ApiResponse[SubmitListeningAttemptData]):
    pass


# Dictation exercises (the Listening page). See app.schemas.practice for the blank/segment shapes.


class VideoContent(CamelModel):
    clip_start: float = Field(ge=0)  # seconds; the clip is clip_start..clip_end
    clip_end: float = Field(gt=0)
    context_before: list[str] = []  # lines around the target, shown as text
    context_after: list[str] = []
    target: BlankContent  # the sentence the learner writes down
    translation: str | None = None


class DialogueLineContent(CamelModel):
    id: str
    speaker: str
    start: float = Field(ge=0)  # seconds into the audio
    end: float = Field(gt=0)
    segments: list[SegmentContent]
    translation: str | None = None


class DialogueContent(CamelModel):
    lines: list[DialogueLineContent]


ListeningMode = Literal["video", "dialogue"]


class ListeningExerciseSummary(CamelModel):
    id: int
    lesson_id: int
    mode: ListeningMode
    title: str
    duration_seconds: float
    blank_count: int
    xp_reward: int
    passed: bool  # by the signed-in learner, at least once


class ListeningExerciseListResponse(ApiResponse[list[ListeningExerciseSummary]]):
    pass


class VideoExerciseRead(CamelModel):
    mode: Literal["video"]
    id: int
    lesson_id: int
    title: str
    video_url: str
    poster_url: str | None = None
    xp_reward: int
    clip_start: float
    clip_end: float
    context_before: list[str]
    context_after: list[str]
    target: BlankRead
    translation: str | None = None


class DialogueLineRead(CamelModel):
    id: str
    speaker: str
    start: float
    end: float
    segments: list[SegmentRead]
    translation: str | None = None


class DialogueExerciseRead(CamelModel):
    mode: Literal["dialogue"]
    id: int
    lesson_id: int
    title: str
    audio_url: str
    xp_reward: int
    lines: list[DialogueLineRead]


ListeningExerciseRead = Annotated[VideoExerciseRead | DialogueExerciseRead, Field(discriminator="mode")]


class ListeningExerciseResponse(ApiResponse[ListeningExerciseRead]):
    pass


class SubmitListeningExerciseAttemptResponse(ApiResponse[ExerciseAttemptData]):
    pass
