"""
Writing practice: a kanji drawn on a canvas and graded stroke by stroke, and typed exercises graded on the server
(Sentence Completion: fill-blank, ordering; Paragraph Writing: paragraph-cloze, guided-writing).
A passing score earns the item's XP once. Guided writing is feedback only, so it has no attempts here.
"""

import random
from datetime import UTC, datetime
from typing import Annotated

import anyio
from fastapi import APIRouter, Query, status
from pydantic import TypeAdapter
from sqlalchemy import exists, select

from app.api.access import require_lesson_open, require_level_open
from app.api.deps import CurrentUser, DbSession
from app.api.errors import invalid, not_found, unavailable
from app.clients.gemini import GeminiClient
from app.core.config import settings
from app.models import (
    Course,
    KanjiPractice,
    KanjiPracticeAttempt,
    Lesson,
    ProficiencyLevel,
    WritingExercise,
    WritingExerciseAttempt,
)
from app.schemas import (
    BlankResult,
    EvaluateWritingData,
    EvaluateWritingRequest,
    EvaluateWritingResponse,
    GuidedWritingReviewData,
    GuidedWritingReviewRequest,
    GuidedWritingReviewResponse,
    KanjiPracticeRead,
    KanjiPracticeResponse,
    RequirementCheck,
    StrokeResult,
    SubmitWritingExerciseAttemptResponse,
    WritingExerciseListResponse,
    WritingExerciseResponse,
    WritingExerciseSummary,
    WritingIssue,
)
from app.schemas.practice import ExerciseAttemptData, SubmitExerciseAttemptRequest, blanks_in, read_segments
from app.schemas.writing import (
    CATEGORY_TYPES,
    ORDERING_BLANK_ID,
    FillBlankContent,
    FillBlankExerciseRead,
    GuidedWritingContent,
    GuidedWritingExerciseRead,
    OrderingContent,
    OrderingExerciseRead,
    ParagraphClozeContent,
    ParagraphClozeExerciseRead,
    WritingCategory,
    WritingContent,
    WritingExerciseRead,
)
from app.services import kanji_grader, progress, writing_review
from app.services.gamification import award_xp
from app.services.practice import (
    KANJI_PASS_SCORE,
    WRITING_MATCH,
    AnswerKey,
    UnknownBlankError,
    grade_blanks,
)

router = APIRouter(prefix="/writing", tags=["writing"])
content_adapter: TypeAdapter[WritingContent] = TypeAdapter(WritingContent)
reviewer = GeminiClient(
    settings.gemini_api_key,
    settings.gemini_text_models,
    base_url=settings.gemini_base_url,
    proxy_secret=settings.gemini_proxy_secret,
)


@router.get("/kanji/{practice_id}", response_model=KanjiPracticeResponse)
async def get_kanji_practice(practice_id: int, db: DbSession, current_user: CurrentUser) -> KanjiPracticeResponse:
    practice = await db.get(KanjiPractice, practice_id)
    if practice is None:
        raise not_found("Kanji practice not found.")
    await require_lesson_open(db, current_user, practice.lesson_id)
    read = KanjiPracticeRead.model_validate(practice)
    read.strokes = kanji_grader.reference(practice.kanji)
    return KanjiPracticeResponse(data=read)


@router.post("/evaluations", response_model=EvaluateWritingResponse, status_code=status.HTTP_201_CREATED)
async def evaluate(
    payload: EvaluateWritingRequest, db: DbSession, current_user: CurrentUser
) -> EvaluateWritingResponse:
    """Grades the drawing stroke by stroke against the practice's kanji (taken from the database, never the client)."""
    practice = await db.get(KanjiPractice, payload.kanji_practice_id)
    if practice is None:
        raise not_found("Kanji practice not found.")
    await require_lesson_open(db, current_user, practice.lesson_id)

    try:
        result = kanji_grader.grade(practice.kanji, payload.strokes)
    except kanji_grader.UnknownKanjiError:
        raise unavailable(f"{practice.kanji} can't be checked yet.") from None
    score, feedback = result.score, result.feedback

    already_passed = await db.scalar(
        select(
            exists().where(
                KanjiPracticeAttempt.user_id == current_user.id,
                KanjiPracticeAttempt.kanji_practice_id == practice.id,
                KanjiPracticeAttempt.xp_earned > 0,
            )
        )
    )
    xp = practice.xp_reward if score >= KANJI_PASS_SCORE and not already_passed else 0
    now = datetime.now(UTC)

    attempt = KanjiPracticeAttempt(
        user_id=current_user.id,
        kanji_practice_id=practice.id,
        ai_score=score,
        ai_feedback=feedback,
        xp_earned=xp,
        completed_at=now,
    )
    db.add(attempt)
    await award_xp(db, current_user, skill_code="writing", xp=xp, now=now)
    if score >= KANJI_PASS_SCORE:
        await progress.advance_if_complete(db, current_user)
    await db.commit()

    return EvaluateWritingResponse(
        data=EvaluateWritingData(
            attempt_id=attempt.id,
            score=score,
            feedback=feedback,
            xp_earned=xp,
            strokes=[StrokeResult(number=stroke.number, status=stroke.status) for stroke in result.strokes],
        )
    )


# Typed exercises


def _content(exercise: WritingExercise) -> WritingContent:
    return content_adapter.validate_python(exercise.content)


def _answer_keys(content: WritingContent) -> list[tuple[AnswerKey, str, str | None]]:
    """(key, canonical answer, explanation) per gradable blank; guided writing has none."""
    if isinstance(content, FillBlankContent | ParagraphClozeContent):
        return [
            (AnswerKey(blank.id, [blank.answer, *blank.accepted_answers]), blank.answer, blank.explanation)
            for blank in blanks_in(content.segments)
        ]
    if isinstance(content, OrderingContent):
        return [
            (AnswerKey(ORDERING_BLANK_ID, content.accepted_answers), content.accepted_answers[0], content.explanation)
        ]
    return []


def _read(exercise: WritingExercise) -> WritingExerciseRead:
    content = _content(exercise)
    common = {
        "id": exercise.id,
        "lesson_id": exercise.lesson_id,
        "title": exercise.title,
        "xp_reward": exercise.xp_reward,
    }
    if isinstance(content, FillBlankContent):
        return FillBlankExerciseRead(
            type="fill-blank",
            **common,
            instruction=content.instruction,
            segments=read_segments(content.segments),
            translation=content.translation,
        )
    if isinstance(content, OrderingContent):
        # Stored in answer order, so always shuffle; distractors aren't offered yet.
        tiles = random.sample(content.tiles, len(content.tiles))
        return OrderingExerciseRead(type="ordering", **common, tiles=tiles, translation=content.translation)
    if isinstance(content, ParagraphClozeContent):
        return ParagraphClozeExerciseRead(
            type="paragraph-cloze",
            **common,
            focus=content.focus,
            segments=read_segments(content.segments),
            word_bank=content.word_bank,
            translation=content.translation,
        )
    assert isinstance(content, GuidedWritingContent)
    return GuidedWritingExerciseRead(
        type="guided-writing",
        **common,
        prompt=content.prompt,
        prompt_translation=content.prompt_translation,
        requirements=content.requirements,
        target_sentences=content.target_sentences,
        sample_answer=content.sample_answer,
    )


async def _load_exercise(db: DbSession, exercise_id: int) -> WritingExercise:
    exercise = await db.get(WritingExercise, exercise_id)
    if exercise is None:
        raise not_found("Writing exercise not found.")
    return exercise


@router.get("/exercises", response_model=WritingExerciseListResponse)
async def list_exercises(
    db: DbSession,
    current_user: CurrentUser,
    level_id: Annotated[int, Query(alias="levelId", gt=0)],
    category: WritingCategory,
) -> WritingExerciseListResponse:
    """A level's exercises in one category, in curriculum order, each with whether the learner has passed it."""
    await require_level_open(db, current_user, level_id)
    passed = (
        select(WritingExerciseAttempt.exercise_id)
        .where(WritingExerciseAttempt.user_id == current_user.id, WritingExerciseAttempt.passed)
        .scalar_subquery()
    )
    rows = await db.execute(
        select(WritingExercise, WritingExercise.id.in_(passed))
        .join(Lesson, Lesson.id == WritingExercise.lesson_id)
        .join(Course, Course.id == Lesson.course_id)
        .where(Course.level_id == level_id, WritingExercise.type.in_(CATEGORY_TYPES[category]))
        .order_by(
            Course.sort_order, Course.id, Lesson.sort_order, Lesson.id, WritingExercise.sort_order, WritingExercise.id
        )
    )
    return WritingExerciseListResponse(
        data=[
            WritingExerciseSummary(
                id=exercise.id,
                lesson_id=exercise.lesson_id,
                type=exercise.type,
                title=exercise.title,
                item_count=len(_answer_keys(_content(exercise))),
                xp_reward=exercise.xp_reward,
                passed=bool(is_passed),
            )
            for exercise, is_passed in rows
        ]
    )


@router.get("/exercises/{exercise_id}", response_model=WritingExerciseResponse)
async def get_exercise(exercise_id: int, db: DbSession, current_user: CurrentUser) -> WritingExerciseResponse:
    """The exercise without its answers; they come back in the attempt's results."""
    exercise = await _load_exercise(db, exercise_id)
    await require_lesson_open(db, current_user, exercise.lesson_id)
    return WritingExerciseResponse(data=_read(exercise))


@router.post("/exercises/{exercise_id}/review", response_model=GuidedWritingReviewResponse)
async def review_guided_writing(
    exercise_id: int, payload: GuidedWritingReviewRequest, db: DbSession, current_user: CurrentUser
) -> GuidedWritingReviewResponse:
    """
    Feedback on a guided-writing answer: required items and sentence count, mechanical slips, and an AI review
    (corrections, a natural version, a comment). If the AI can't be reached, the basic checks still come back
    (`ai` is false). Feedback only: no attempt is stored and no XP is earned.
    """
    exercise = await _load_exercise(db, exercise_id)
    await require_lesson_open(db, current_user, exercise.lesson_id)
    content = _content(exercise)
    if not isinstance(content, GuidedWritingContent):
        raise invalid("Only guided-writing exercises are reviewed; the others are graded as attempts.")
    level = await db.scalar(
        select(ProficiencyLevel.name)
        .join(Course, Course.level_id == ProficiencyLevel.id)
        .join(Lesson, Lesson.course_id == Course.id)
        .where(Lesson.id == exercise.lesson_id)
    )
    result = await anyio.to_thread.run_sync(writing_review.review, content, level, payload.text, reviewer)
    return GuidedWritingReviewResponse(
        data=GuidedWritingReviewData(
            text=payload.text.rstrip(),
            requirements=[
                RequirementCheck(id=item.id, kind=item.kind, label=item.label, used=item.used)
                for item in result.requirements
            ],
            sentence_count=result.sentence_count,
            issues=[
                WritingIssue(
                    start=issue.start,
                    end=issue.end,
                    excerpt=issue.excerpt,
                    message=issue.message,
                    suggestion=issue.suggestion,
                )
                for issue in result.issues
            ],
            corrected=result.corrected,
            natural=result.natural,
            comment=result.comment,
            ai=result.ai,
        )
    )


@router.post(
    "/exercise-attempts", response_model=SubmitWritingExerciseAttemptResponse, status_code=status.HTTP_201_CREATED
)
async def submit_exercise_attempt(
    payload: SubmitExerciseAttemptRequest, db: DbSession, current_user: CurrentUser
) -> SubmitWritingExerciseAttemptResponse:
    """Grades fill-blank, ordering and paragraph-cloze. For an ordering, answer blank "sentence"."""
    exercise = await _load_exercise(db, payload.exercise_id)
    await require_lesson_open(db, current_user, exercise.lesson_id)
    keys = _answer_keys(_content(exercise))
    if not keys:
        raise invalid("Guided writing is feedback only and can't be submitted for a score.")
    try:
        grade = grade_blanks(
            [key for key, _, _ in keys], {answer.blank_id: answer.text for answer in payload.answers}, WRITING_MATCH
        )
    except UnknownBlankError:
        raise invalid("One or more answers refer to blanks outside this exercise.") from None

    already_passed = await db.scalar(
        select(
            exists().where(
                WritingExerciseAttempt.user_id == current_user.id,
                WritingExerciseAttempt.exercise_id == exercise.id,
                WritingExerciseAttempt.passed.is_(True),
            )
        )
    )
    xp = exercise.xp_reward if grade.passed and not already_passed else 0
    now = datetime.now(UTC)

    attempt = WritingExerciseAttempt(
        user_id=current_user.id,
        exercise_id=exercise.id,
        score=grade.score,
        passed=grade.passed,
        xp_earned=xp,
        completed_at=now,
    )
    db.add(attempt)
    await award_xp(db, current_user, skill_code="writing", xp=xp, now=now)
    if grade.passed:
        await progress.advance_if_complete(db, current_user)
    await db.commit()

    return SubmitWritingExerciseAttemptResponse(
        data=ExerciseAttemptData(
            attempt_id=attempt.id,
            score=grade.score,
            passed=grade.passed,
            xp_earned=xp,
            completed_at=now,
            results=[
                BlankResult(
                    blank_id=key.blank_id, correct=grade.correct[key.blank_id], answer=answer, explanation=explanation
                )
                for key, answer, explanation in keys
            ],
        )
    )
