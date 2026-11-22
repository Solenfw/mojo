"""
Listening: an audio file with multiple-choice questions and a fill-in task. `*Content` models validate
the JSON stored in ListeningExercise.content and include the answer key; `*Read` models are what the
client receives before answering. Answers, explanations and the script come back with the attempt.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import Field

from app.schemas.base import ApiResponse, CamelModel
from app.schemas.practice import BlankAnswerSubmission, BlankResult, SegmentContent, SegmentRead


class ListeningQuestionContent(CamelModel):
    id: str  # q1, q2, …
    question: str
    options: list[str]
    answer: int  # index of the correct option
    explanation: str | None = None


class FillInContent(CamelModel):
    instruction: str | None = None
    lines: list[list[SegmentContent]]  # a short form or notes, one entry per line


class ListeningContent(CamelModel):
    questions: list[ListeningQuestionContent]
    fill_in: FillInContent


class ListeningExerciseSummary(CamelModel):
    id: int
    lesson_id: int
    title: str
    question_count: int
    blank_count: int
    xp_reward: int
    passed: bool  # by the signed-in learner, at least once


class ListeningExerciseListResponse(ApiResponse[list[ListeningExerciseSummary]]):
    pass


class ListeningQuestionRead(CamelModel):
    id: str
    question: str
    options: list[str]


class FillInRead(CamelModel):
    instruction: str | None = None
    lines: list[list[SegmentRead]]


class ListeningExerciseRead(CamelModel):
    id: int
    lesson_id: int
    title: str
    audio_url: str
    xp_reward: int
    questions: list[ListeningQuestionRead]
    fill_in: FillInRead


class ListeningExerciseResponse(ApiResponse[ListeningExerciseRead]):
    pass


class ChoiceSubmission(CamelModel):
    question_id: str = Field(min_length=1)
    option: int = Field(ge=0)  # index into the question's options


class SubmitListeningAttemptRequest(CamelModel):
    """Unanswered questions and empty blanks count as wrong."""

    exercise_id: int = Field(gt=0)
    choices: list[ChoiceSubmission] = Field(max_length=50)
    blanks: list[BlankAnswerSubmission] = Field(max_length=100)


class QuestionResult(CamelModel):
    question_id: str
    correct: bool
    answer: int  # index of the correct option
    explanation: str | None = None


class ListeningAttemptData(CamelModel):
    attempt_id: int
    score: float  # percent of questions and blanks answered correctly
    passed: bool
    xp_earned: int
    completed_at: datetime
    question_results: list[QuestionResult]
    blank_results: list[BlankResult]
    script_url: str | None = None  # offered once the learner has a score


class SubmitListeningAttemptResponse(ApiResponse[ListeningAttemptData]):
    pass
