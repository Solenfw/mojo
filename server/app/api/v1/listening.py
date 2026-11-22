"""
Listening practice: an audio file with multiple-choice questions and a fill-in task, graded together
on the server. Passing earns the exercise's XP once; the script link comes back with the attempt.
"""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Query, status
from sqlalchemy import exists, select

from app.api.access import require_lesson_open, require_level_open
from app.api.deps import CurrentUser, DbSession, LocalTimezone
from app.api.errors import invalid, not_found
from app.core.config import settings
from app.models import Course, Lesson, ListeningExercise, ListeningExerciseAttempt
from app.schemas import (
    BlankResult,
    FillInRead,
    ListeningAttemptData,
    ListeningContent,
    ListeningExerciseListResponse,
    ListeningExerciseRead,
    ListeningExerciseResponse,
    ListeningExerciseSummary,
    ListeningQuestionRead,
    QuestionResult,
    SubmitListeningAttemptRequest,
    SubmitListeningAttemptResponse,
)
from app.schemas.practice import BlankContent, blanks_in, read_segments
from app.services import progress
from app.services.gamification import award_xp
from app.services.practice import (
    AnswerKey,
    ChoiceKey,
    UnknownBlankError,
    UnknownQuestionError,
    grade_listening,
)

router = APIRouter(prefix="/listening", tags=["listening"])


def media_url(path: str) -> str:
    """A stored media path (listening/x.mp3) as a URL under MEDIA_BASE_URL; full URLs are left alone."""
    if path.startswith(("http://", "https://")):
        return path
    return f"{settings.media_base_url.rstrip('/')}/{path.lstrip('/')}"


def _content(exercise: ListeningExercise) -> ListeningContent:
    return ListeningContent.model_validate(exercise.content)


def _blanks(content: ListeningContent) -> list[BlankContent]:
    return [blank for line in content.fill_in.lines for blank in blanks_in(line)]


def _read(exercise: ListeningExercise) -> ListeningExerciseRead:
    content = _content(exercise)
    return ListeningExerciseRead(
        id=exercise.id,
        lesson_id=exercise.lesson_id,
        title=exercise.title,
        audio_url=media_url(exercise.audio_url),
        xp_reward=exercise.xp_reward,
        questions=[
            ListeningQuestionRead(id=question.id, question=question.question, options=question.options)
            for question in content.questions
        ],
        fill_in=FillInRead(
            instruction=content.fill_in.instruction,
            lines=[read_segments(line) for line in content.fill_in.lines],
        ),
    )


async def _load_exercise(db: DbSession, exercise_id: int) -> ListeningExercise:
    exercise = await db.get(ListeningExercise, exercise_id)
    if exercise is None:
        raise not_found("Listening exercise not found.")
    return exercise


@router.get("/exercises", response_model=ListeningExerciseListResponse)
async def list_exercises(
    db: DbSession,
    current_user: CurrentUser,
    level_id: Annotated[int, Query(alias="levelId", gt=0)],
) -> ListeningExerciseListResponse:
    """A level's exercises in curriculum order, each with whether the learner has passed it."""
    await require_level_open(db, current_user, level_id)
    passed = (
        select(ListeningExerciseAttempt.exercise_id)
        .where(ListeningExerciseAttempt.user_id == current_user.id, ListeningExerciseAttempt.passed)
        .scalar_subquery()
    )
    rows = await db.execute(
        select(ListeningExercise, ListeningExercise.id.in_(passed))
        .join(Lesson, Lesson.id == ListeningExercise.lesson_id)
        .join(Course, Course.id == Lesson.course_id)
        .where(Course.level_id == level_id)
        .order_by(
            Course.sort_order,
            Course.id,
            Lesson.sort_order,
            Lesson.id,
            ListeningExercise.sort_order,
            ListeningExercise.id,
        )
    )
    summaries = []
    for exercise, is_passed in rows:
        content = _content(exercise)
        summaries.append(
            ListeningExerciseSummary(
                id=exercise.id,
                lesson_id=exercise.lesson_id,
                title=exercise.title,
                question_count=len(content.questions),
                blank_count=len(_blanks(content)),
                xp_reward=exercise.xp_reward,
                passed=bool(is_passed),
            )
        )
    return ListeningExerciseListResponse(data=summaries)


@router.get("/exercises/{exercise_id}", response_model=ListeningExerciseResponse)
async def get_exercise(exercise_id: int, db: DbSession, current_user: CurrentUser) -> ListeningExerciseResponse:
    """The exercise without its answers or script; they come back with the attempt."""
    exercise = await _load_exercise(db, exercise_id)
    await require_lesson_open(db, current_user, exercise.lesson_id)
    return ListeningExerciseResponse(data=_read(exercise))


@router.post("/attempts", response_model=SubmitListeningAttemptResponse, status_code=status.HTTP_201_CREATED)
async def submit_attempt(
    payload: SubmitListeningAttemptRequest, db: DbSession, current_user: CurrentUser, tz: LocalTimezone
) -> SubmitListeningAttemptResponse:
    exercise = await _load_exercise(db, payload.exercise_id)
    await require_lesson_open(db, current_user, exercise.lesson_id)
    content = _content(exercise)
    blanks = _blanks(content)
    try:
        grade = grade_listening(
            [ChoiceKey(question.id, question.answer) for question in content.questions],
            {choice.question_id: choice.option for choice in payload.choices},
            [AnswerKey(blank.id, [blank.answer, *blank.accepted_answers]) for blank in blanks],
            {answer.blank_id: answer.text for answer in payload.blanks},
        )
    except (UnknownQuestionError, UnknownBlankError):
        raise invalid("One or more answers refer to questions or blanks outside this exercise.") from None

    already_passed = await db.scalar(
        select(
            exists().where(
                ListeningExerciseAttempt.user_id == current_user.id,
                ListeningExerciseAttempt.exercise_id == exercise.id,
                ListeningExerciseAttempt.passed.is_(True),
            )
        )
    )
    xp = exercise.xp_reward if grade.passed and not already_passed else 0
    now = datetime.now(UTC)

    attempt = ListeningExerciseAttempt(
        user_id=current_user.id,
        exercise_id=exercise.id,
        score=grade.score,
        passed=grade.passed,
        xp_earned=xp,
        completed_at=now,
    )
    db.add(attempt)
    await award_xp(db, current_user, skill_code="listening", xp=xp, now=now, tz=tz)
    if grade.passed:
        await progress.advance_if_complete(db, current_user)
    await db.commit()

    return SubmitListeningAttemptResponse(
        data=ListeningAttemptData(
            attempt_id=attempt.id,
            score=grade.score,
            passed=grade.passed,
            xp_earned=xp,
            completed_at=now,
            question_results=[
                QuestionResult(
                    question_id=question.id,
                    correct=grade.choices[question.id],
                    answer=question.answer,
                    explanation=question.explanation,
                )
                for question in content.questions
            ],
            blank_results=[
                BlankResult(
                    blank_id=blank.id,
                    correct=grade.blanks[blank.id],
                    answer=blank.answer,
                    explanation=blank.explanation,
                )
                for blank in blanks
            ],
            script_url=media_url(exercise.script_url) if exercise.script_url else None,
        )
    )
