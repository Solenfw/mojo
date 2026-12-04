"""Speaking skill: scripted Kaiwa dialogues, scored by how closely the learner's speech matches each line."""

from __future__ import annotations

from datetime import datetime

from pydantic import Field

from app.schemas.base import ApiResponse, CamelModel


class DialogueExchangeRead(CamelModel):
    id: int
    order_index: int
    speaker: str
    ja_text: str
    ja_romaji: str
    en_text: str
    is_learner: bool  # the learner speaks this line; the app speaks the others


class DialogueRead(CamelModel):
    id: int
    title: str
    description: str | None = None
    xp_reward: int
    exchanges: list[DialogueExchangeRead] = []


class DialogueResponse(ApiResponse[DialogueRead]):
    pass


class DialogueTurnSubmission(CamelModel):
    exchange_id: int = Field(gt=0)
    transcript: str = Field(max_length=1000)


class SubmitDialogueAttemptRequest(CamelModel):
    """
    The learner's transcripts per exchange (from the browser's speech recognition); the server scores them and
    awards XP. A line of the learner's without a turn (skipped) scores 0.
    """

    dialogue_id: int = Field(gt=0)
    turns: list[DialogueTurnSubmission] = Field(max_length=200)


class DialogueLineResult(CamelModel):
    exchange_id: int
    text: str  # the scripted line
    transcript: str | None  # what was heard; None when the line was skipped
    score: int  # 0-100
    feedback: str


class SubmitDialogueAttemptData(CamelModel):
    attempt_id: int
    score: float  # the average over every learner line, skipped ones counting 0
    passed: bool  # score reached the pass mark
    lines: list[DialogueLineResult]
    xp_earned: int
    completed_at: datetime


class SubmitDialogueAttemptResponse(ApiResponse[SubmitDialogueAttemptData]):
    pass


# One line while practising (feedback only; awards no XP)
class RatePronunciationRequest(CamelModel):
    expected_text: str = Field(max_length=500)
    user_transcript: str = Field(max_length=500)


class RatePronunciationResponse(CamelModel):
    score: int  # speaking accuracy, 0-100
    feedback: str
    is_correct: bool  # reached the pass mark
