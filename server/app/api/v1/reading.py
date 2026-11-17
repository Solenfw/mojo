"""
Reading practice: a passage with multiple-choice comprehension questions. Passing earns the passage's XP
once and puts the lesson words it uses into the learner's review queue.
"""

from datetime import UTC, datetime

from fastapi import APIRouter, status
from sqlalchemy import exists, select
from sqlalchemy.orm import selectinload

from app.api.access import require_lesson_open
from app.api.deps import CurrentUser, DbSession, LocalTimezone
from app.api.errors import invalid, not_found
from app.models import ReadingAttempt, ReadingAttemptAnswer, ReadingPassage, ReadingQuestion, Vocabulary
from app.schemas import (
    ReadingPassageRead,
    ReadingPassageResponse,
    ReadingQuestionResult,
    SubmitReadingAttemptData,
    SubmitReadingAttemptRequest,
    SubmitReadingAttemptResponse,
    VocabularyRead,
)
from app.services import progress, srs
from app.services.gamification import award_xp
from app.services.practice import UnknownQuestionError, grade_choices

router = APIRouter(prefix="/reading", tags=["reading"])


async def _load_passage(db: DbSession, passage_id: int) -> ReadingPassage:
    passage = await db.scalar(
        select(ReadingPassage)
        .where(ReadingPassage.id == passage_id)
        .options(selectinload(ReadingPassage.questions).selectinload(ReadingQuestion.options))
    )
    if passage is None:
        raise not_found("Reading passage not found.")
    return passage


@router.get("/passages/{passage_id}", response_model=ReadingPassageResponse)
async def get_passage(passage_id: int, db: DbSession, current_user: CurrentUser) -> ReadingPassageResponse:
    passage = await _load_passage(db, passage_id)
    await require_lesson_open(db, current_user, passage.lesson_id)
    return ReadingPassageResponse(data=ReadingPassageRead.model_validate(passage))


@router.post("/attempts", response_model=SubmitReadingAttemptResponse, status_code=status.HTTP_201_CREATED)
async def submit_attempt(
    payload: SubmitReadingAttemptRequest, db: DbSession, current_user: CurrentUser, tz: LocalTimezone
) -> SubmitReadingAttemptResponse:
    passage = await _load_passage(db, payload.passage_id)
    await require_lesson_open(db, current_user, passage.lesson_id)
    try:
        grade = grade_choices(
            passage.questions, {answer.question_id: answer.selected_option_id for answer in payload.answers}
        )
    except UnknownQuestionError:
        raise invalid("One or more answers refer to questions outside this passage.") from None

    already_passed = await db.scalar(
        select(
            exists().where(
                ReadingAttempt.user_id == current_user.id,
                ReadingAttempt.passage_id == passage.id,
                ReadingAttempt.passed.is_(True),
            )
        )
    )
    xp = passage.xp_reward if grade.passed and not already_passed else 0
    now = datetime.now(UTC)

    attempt = ReadingAttempt(
        user_id=current_user.id,
        passage_id=passage.id,
        score=grade.score,
        passed=grade.passed,
        xp_earned=xp,
        completed_at=now,
    )
    db.add(attempt)
    await db.flush()
    db.add_all(
        ReadingAttemptAnswer(
            attempt_id=attempt.id,
            question_id=answer.question_id,
            selected_option_id=answer.selected_option_id,
            is_correct=answer.is_correct,
        )
        for answer in grade.answers
    )
    await award_xp(db, current_user, skill_code="reading", xp=xp, now=now, tz=tz)
    new_words: list[Vocabulary] = []
    if grade.passed:
        lesson_words = await db.scalars(
            select(Vocabulary).where(Vocabulary.lesson_id == passage.lesson_id).order_by(Vocabulary.id)
        )
        new_words = await srs.enqueue(db, current_user, srs.words_in(passage.content_japanese, lesson_words), now)
        await progress.advance_if_complete(db, current_user)
    await db.commit()

    correct_options = {
        question.id: next((option.id for option in question.options if option.is_correct), None)
        for question in passage.questions
    }
    return SubmitReadingAttemptResponse(
        data=SubmitReadingAttemptData(
            attempt_id=attempt.id,
            score=grade.score,
            passed=grade.passed,
            xp_earned=xp,
            completed_at=now,
            results=[
                ReadingQuestionResult(
                    question_id=answer.question_id,
                    selected_option_id=answer.selected_option_id,
                    correct_option_id=correct_options[answer.question_id],
                    correct=answer.is_correct,
                )
                for answer in grade.answers
            ],
            new_words=[VocabularyRead.model_validate(word) for word in new_words],
        )
    )
