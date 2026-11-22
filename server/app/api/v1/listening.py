"""
Listening practice. Exercises (dictation: a video clip or a dialogue with blanks) are what the Listening
page uses; practices (audio with multiple-choice questions) are the older shape. Passing either earns
its XP once, graded on the server.
"""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Query, status
from sqlalchemy import exists, select
from sqlalchemy.orm import selectinload

from app.api.access import require_lesson_open, require_level_open
from app.api.deps import CurrentUser, DbSession, LocalTimezone
from app.api.errors import invalid, not_found
from app.core.config import settings
from app.models import (
    Course,
    Lesson,
    ListeningAttempt,
    ListeningExercise,
    ListeningExerciseAttempt,
    ListeningPractice,
    ListeningQuestion,
)
from app.schemas import (
    BlankResult,
    DialogueContent,
    DialogueExerciseRead,
    DialogueLineRead,
    ExerciseAttemptData,
    ListeningExerciseListResponse,
    ListeningExerciseResponse,
    ListeningExerciseSummary,
    ListeningPracticeRead,
    ListeningPracticeResponse,
    SubmitListeningAttemptData,
    SubmitListeningAttemptRequest,
    SubmitListeningAttemptResponse,
    SubmitListeningExerciseAttemptResponse,
    VideoContent,
    VideoExerciseRead,
)
from app.schemas.listening import ListeningExerciseRead
from app.schemas.practice import BlankContent, BlankRead, SubmitExerciseAttemptRequest, blanks_in, read_segments
from app.services import progress
from app.services.gamification import award_xp
from app.services.practice import (
    LISTENING_MATCH,
    AnswerKey,
    UnknownBlankError,
    UnknownQuestionError,
    grade_blanks,
    grade_choices,
)

router = APIRouter(prefix="/listening", tags=["listening"])


async def _load_practice(db: DbSession, practice_id: int) -> ListeningPractice:
    practice = await db.scalar(
        select(ListeningPractice)
        .where(ListeningPractice.id == practice_id)
        .options(selectinload(ListeningPractice.questions).selectinload(ListeningQuestion.options))
    )
    if practice is None:
        raise not_found("Listening practice not found.")
    return practice


@router.get("/practices/{practice_id}", response_model=ListeningPracticeResponse)
async def get_practice(practice_id: int, db: DbSession, current_user: CurrentUser) -> ListeningPracticeResponse:
    practice = await _load_practice(db, practice_id)
    await require_lesson_open(db, current_user, practice.lesson_id)
    return ListeningPracticeResponse(data=ListeningPracticeRead.model_validate(practice))


@router.post("/attempts", response_model=SubmitListeningAttemptResponse, status_code=status.HTTP_201_CREATED)
async def submit_attempt(
    payload: SubmitListeningAttemptRequest, db: DbSession, current_user: CurrentUser, tz: LocalTimezone
) -> SubmitListeningAttemptResponse:
    practice = await _load_practice(db, payload.practice_id)
    await require_lesson_open(db, current_user, practice.lesson_id)
    try:
        grade = grade_choices(
            practice.questions, {answer.question_id: answer.selected_option_id for answer in payload.answers}
        )
    except UnknownQuestionError:
        raise invalid("One or more answers refer to questions outside this practice.") from None

    already_passed = await db.scalar(
        select(
            exists().where(
                ListeningAttempt.user_id == current_user.id,
                ListeningAttempt.practice_id == practice.id,
                ListeningAttempt.passed.is_(True),
            )
        )
    )
    xp = practice.xp_reward if grade.passed and not already_passed else 0
    now = datetime.now(UTC)

    attempt = ListeningAttempt(
        user_id=current_user.id,
        practice_id=practice.id,
        score=grade.score,
        passed=grade.passed,
        xp_earned=xp,
        completed_at=now,
    )
    db.add(attempt)
    await award_xp(db, current_user, skill_code="listening", xp=xp, now=now, tz=tz)
    await db.commit()

    return SubmitListeningAttemptResponse(
        data=SubmitListeningAttemptData(
            attempt_id=attempt.id, score=grade.score, passed=grade.passed, xp_earned=xp, completed_at=now
        )
    )


# Dictation exercises


def _content(exercise: ListeningExercise) -> VideoContent | DialogueContent:
    if exercise.mode == "video":
        return VideoContent.model_validate(exercise.content)
    return DialogueContent.model_validate(exercise.content)


def media_url(path: str) -> str:
    """A stored media path (listening/x.mp4) as a URL under MEDIA_BASE_URL; full URLs are left alone."""
    if path.startswith(("http://", "https://")):
        return path
    return f"{settings.media_base_url.rstrip('/')}/{path.lstrip('/')}"


def _blanks(content: VideoContent | DialogueContent) -> list[BlankContent]:
    if isinstance(content, VideoContent):
        return [content.target]
    return [blank for line in content.lines for blank in blanks_in(line.segments)]


def _duration(content: VideoContent | DialogueContent) -> float:
    if isinstance(content, VideoContent):
        return content.clip_end - content.clip_start
    return max((line.end for line in content.lines), default=0)


def _read(exercise: ListeningExercise) -> ListeningExerciseRead:
    content = _content(exercise)
    if isinstance(content, VideoContent):
        return VideoExerciseRead(
            mode="video",
            id=exercise.id,
            lesson_id=exercise.lesson_id,
            title=exercise.title,
            video_url=media_url(exercise.media_url),
            poster_url=media_url(exercise.poster_url) if exercise.poster_url else None,
            xp_reward=exercise.xp_reward,
            clip_start=content.clip_start,
            clip_end=content.clip_end,
            context_before=content.context_before,
            context_after=content.context_after,
            target=BlankRead(id=content.target.id),
            translation=content.translation,
        )
    return DialogueExerciseRead(
        mode="dialogue",
        id=exercise.id,
        lesson_id=exercise.lesson_id,
        title=exercise.title,
        audio_url=media_url(exercise.media_url),
        xp_reward=exercise.xp_reward,
        lines=[
            DialogueLineRead(
                id=line.id,
                speaker=line.speaker,
                start=line.start,
                end=line.end,
                segments=read_segments(line.segments),
                translation=line.translation,
            )
            for line in content.lines
        ],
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
                mode=exercise.mode,
                title=exercise.title,
                duration_seconds=_duration(content),
                blank_count=len(_blanks(content)),
                xp_reward=exercise.xp_reward,
                passed=bool(is_passed),
            )
        )
    return ListeningExerciseListResponse(data=summaries)


@router.get("/exercises/{exercise_id}", response_model=ListeningExerciseResponse)
async def get_exercise(exercise_id: int, db: DbSession, current_user: CurrentUser) -> ListeningExerciseResponse:
    """The exercise without its answers; they come back in the attempt's results."""
    exercise = await _load_exercise(db, exercise_id)
    await require_lesson_open(db, current_user, exercise.lesson_id)
    return ListeningExerciseResponse(data=_read(exercise))


@router.post(
    "/exercise-attempts", response_model=SubmitListeningExerciseAttemptResponse, status_code=status.HTTP_201_CREATED
)
async def submit_exercise_attempt(
    payload: SubmitExerciseAttemptRequest, db: DbSession, current_user: CurrentUser, tz: LocalTimezone
) -> SubmitListeningExerciseAttemptResponse:
    exercise = await _load_exercise(db, payload.exercise_id)
    await require_lesson_open(db, current_user, exercise.lesson_id)
    blanks = _blanks(_content(exercise))
    try:
        grade = grade_blanks(
            [AnswerKey(blank.id, [blank.answer, *blank.accepted_answers]) for blank in blanks],
            {answer.blank_id: answer.text for answer in payload.answers},
            LISTENING_MATCH,
        )
    except UnknownBlankError:
        raise invalid("One or more answers refer to blanks outside this exercise.") from None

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

    return SubmitListeningExerciseAttemptResponse(
        data=ExerciseAttemptData(
            attempt_id=attempt.id,
            score=grade.score,
            passed=grade.passed,
            xp_earned=xp,
            completed_at=now,
            results=[
                BlankResult(
                    blank_id=blank.id,
                    correct=grade.correct[blank.id],
                    answer=blank.answer,
                    explanation=blank.explanation,
                )
                for blank in blanks
            ],
        )
    )
