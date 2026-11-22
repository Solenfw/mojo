"""Speaking practice: scripted dialogues rated by AI, per-line pronunciation feedback, and free conversation."""

from datetime import UTC, datetime

import anyio
from fastapi import APIRouter, status
from sqlalchemy import exists, select
from sqlalchemy.orm import selectinload

from app.api.access import require_lesson_open
from app.api.deps import CurrentUser, DbSession, LocalTimezone
from app.api.errors import invalid, not_found
from app.clients.audio import AudioClient
from app.models import Dialogue, DialogueAttempt
from app.schemas import (
    DialogueExchangeRead,
    DialogueRead,
    DialogueResponse,
    GenerateKaiwaRequest,
    GenerateKaiwaResponse,
    RatePronunciationRequest,
    RatePronunciationResponse,
    SubmitDialogueAttemptData,
    SubmitDialogueAttemptRequest,
    SubmitDialogueAttemptResponse,
)
from app.services import progress
from app.services.gamification import award_xp
from app.services.practice import PASS_MARK, clamp_score, learner_lines

router = APIRouter(prefix="/speaking", tags=["speaking"])
audio = AudioClient()


async def _load_dialogue(db: DbSession, dialogue_id: int) -> Dialogue:
    dialogue = await db.scalar(
        select(Dialogue).where(Dialogue.id == dialogue_id).options(selectinload(Dialogue.exchanges))
    )
    if dialogue is None:
        raise not_found("Dialogue not found.")
    return dialogue


@router.get("/dialogues/{dialogue_id}", response_model=DialogueResponse)
async def get_dialogue(dialogue_id: int, db: DbSession, current_user: CurrentUser) -> DialogueResponse:
    dialogue = await _load_dialogue(db, dialogue_id)
    await require_lesson_open(db, current_user, dialogue.lesson_id)
    learner_ids = {line.id for line in learner_lines(dialogue.exchanges, dialogue.learner_role)}
    exchanges = [
        DialogueExchangeRead(
            id=line.id,
            order_index=line.order_index,
            speaker=line.speaker,
            ja_text=line.ja_text,
            ja_romaji=line.ja_romaji,
            en_text=line.en_text,
            is_learner=line.id in learner_ids,
        )
        for line in dialogue.exchanges
    ]
    return DialogueResponse(
        data=DialogueRead(
            id=dialogue.id,
            title=dialogue.title,
            description=dialogue.description,
            xp_reward=dialogue.xp_reward,
            exchanges=exchanges,
        )
    )


@router.post("/attempts", response_model=SubmitDialogueAttemptResponse, status_code=status.HTTP_201_CREATED)
async def submit_attempt(
    payload: SubmitDialogueAttemptRequest, db: DbSession, current_user: CurrentUser, tz: LocalTimezone
) -> SubmitDialogueAttemptResponse:
    """
    Rates each transcript against the scripted line; the expected text always comes from the dialogue.
    The score covers every line the learner speaks, so a skipped line counts as 0.
    """
    dialogue = await _load_dialogue(db, payload.dialogue_id)
    await require_lesson_open(db, current_user, dialogue.lesson_id)
    lines = learner_lines(dialogue.exchanges, dialogue.learner_role)
    transcripts = {turn.exchange_id: turn.transcript for turn in payload.turns}
    if set(transcripts) - {line.id for line in lines}:
        raise invalid("One or more turns refer to lines the learner doesn't speak in this dialogue.")

    scores, feedback = [], []
    for line in lines:
        transcript = transcripts.get(line.id, "").strip()
        if not transcript:
            scores.append(0)
            feedback.append(f"Line {line.order_index}: skipped.")
            continue
        rating = await anyio.to_thread.run_sync(audio.evaluate_pronunciation, transcript, line.ja_text, line.ja_romaji)
        scores.append(clamp_score(rating.get("score")))
        feedback.append(f"Line {line.order_index}: {rating.get('feedback', '')}")

    score = round(sum(scores) / len(scores), 2) if scores else 0.0
    already_passed = await db.scalar(
        select(
            exists().where(
                DialogueAttempt.user_id == current_user.id,
                DialogueAttempt.dialogue_id == dialogue.id,
                DialogueAttempt.xp_earned > 0,
            )
        )
    )
    xp = dialogue.xp_reward if score >= PASS_MARK and not already_passed else 0
    now = datetime.now(UTC)

    attempt = DialogueAttempt(
        user_id=current_user.id,
        dialogue_id=dialogue.id,
        ai_score=score,
        ai_feedback="\n".join(feedback),
        xp_earned=xp,
        completed_at=now,
    )
    db.add(attempt)
    await award_xp(db, current_user, skill_code="speaking", xp=xp, now=now, tz=tz)
    if score >= PASS_MARK:
        await progress.advance_if_complete(db, current_user)
    await db.commit()

    return SubmitDialogueAttemptResponse(
        data=SubmitDialogueAttemptData(
            attempt_id=attempt.id,
            ai_score=score,
            passed=score >= PASS_MARK,
            ai_feedback=attempt.ai_feedback or "",
            xp_earned=xp,
            completed_at=now,
        )
    )


@router.post("/pronunciation", response_model=RatePronunciationResponse)
async def rate_pronunciation(payload: RatePronunciationRequest, _: CurrentUser) -> RatePronunciationResponse:
    """Per-line feedback while practising; earns no XP."""
    rating = await anyio.to_thread.run_sync(
        audio.evaluate_pronunciation, payload.user_transcript, payload.expected_text, payload.romaji
    )
    return RatePronunciationResponse(
        score=clamp_score(rating.get("score")),
        feedback=str(rating.get("feedback", "")),
        is_correct=bool(rating.get("is_correct", False)),
    )


@router.post("/kaiwa", response_model=GenerateKaiwaResponse)
async def kaiwa_turn(payload: GenerateKaiwaRequest, _: CurrentUser) -> GenerateKaiwaResponse:
    """The next line of a free conversation with the AI partner."""
    history = [{"role": item.role, "content": item.content} for item in payload.history]
    reply = await anyio.to_thread.run_sync(audio.generate_kaiwa_response, history)
    return GenerateKaiwaResponse(
        content=str(reply.get("content", "")),
        romaji=str(reply.get("romaji", "")),
        translation=str(reply.get("translation", "")),
    )
