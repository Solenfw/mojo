"""
Curriculum structure: levels, courses and lessons. Practice content is served by each skill's router.
Courses are listed at every level (to show what is ahead); a level's lessons open once the learner reaches it.
"""

from collections import defaultdict
from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from app.api.access import require_lesson_open, require_level_open
from app.api.deps import CurrentUser, DbSession
from app.api.errors import not_found
from app.models import (
    Course,
    Dialogue,
    KanjiPractice,
    Lesson,
    ListeningExercise,
    ProficiencyLevel,
    ReadingPassage,
    User,
    Vocabulary,
)
from app.schemas import (
    CourseListResponse,
    CourseRead,
    LessonDetailRead,
    LessonDetailResponse,
    LessonListResponse,
    LessonRead,
    LevelLessonsResponse,
    PracticeRef,
    ProficiencyLevelListResponse,
    ProficiencyLevelRead,
)
from app.services import progress

router = APIRouter(tags=["courses"])


@router.get("/levels", response_model=ProficiencyLevelListResponse)
async def list_levels(db: DbSession, _: CurrentUser) -> ProficiencyLevelListResponse:
    levels = await db.scalars(select(ProficiencyLevel).order_by(ProficiencyLevel.sort_order))
    return ProficiencyLevelListResponse(data=[ProficiencyLevelRead.model_validate(level) for level in levels])


@router.get("/courses", response_model=CourseListResponse)
async def list_courses(
    db: DbSession,
    _: CurrentUser,
    level_id: Annotated[int | None, Query(alias="levelId", gt=0)] = None,
) -> CourseListResponse:
    query = select(Course).order_by(Course.sort_order, Course.id)
    if level_id is not None:
        query = query.where(Course.level_id == level_id)
    courses = await db.scalars(query)
    return CourseListResponse(data=[CourseRead.model_validate(course) for course in courses])


@router.get("/courses/{course_id}/lessons", response_model=LessonListResponse)
async def list_lessons(course_id: int, db: DbSession, current_user: CurrentUser) -> LessonListResponse:
    course = await db.get(Course, course_id)
    if course is None:
        raise not_found("Course not found.")
    await require_level_open(db, current_user, course.level_id)
    lessons = await db.scalars(
        select(Lesson).where(Lesson.course_id == course_id).order_by(Lesson.sort_order, Lesson.id)
    )
    return LessonListResponse(data=[LessonRead.model_validate(lesson) for lesson in lessons])


async def _details(db: DbSession, user: User, lessons: Sequence[Lesson]) -> list[LessonDetailRead]:
    """
    The lessons plus what each contains (with whether the learner passed it), so the client knows which practices
    to offer. One query per kind of item, however many lessons.
    """
    ids = [lesson.id for lesson in lessons]
    passed_ids = progress.passed_ids(user)
    refs: dict[str, dict[int, list[PracticeRef]]] = {}
    kinds: dict[str, type[ReadingPassage | Dialogue | KanjiPractice | ListeningExercise]] = {
        "reading_passages": ReadingPassage,
        "dialogues": Dialogue,
        "kanji_practices": KanjiPractice,
        "listening_exercises": ListeningExercise,
    }
    for field, model in kinds.items():
        rows = await db.execute(
            select(
                model.lesson_id, model.id, model.title, model.xp_reward, model.id.in_(passed_ids[model]).label("passed")
            )
            .where(model.lesson_id.in_(ids))
            .order_by(model.id)
        )
        by_lesson: dict[int, list[PracticeRef]] = defaultdict(list)
        for row in rows:
            by_lesson[row.lesson_id].append(
                PracticeRef(id=row.id, title=row.title, xp_reward=row.xp_reward, passed=row.passed)
            )
        refs[field] = by_lesson
    counted = await db.execute(
        select(Vocabulary.lesson_id, func.count()).where(Vocabulary.lesson_id.in_(ids)).group_by(Vocabulary.lesson_id)
    )
    counts = {lesson_id: count for lesson_id, count in counted}
    return [
        LessonDetailRead(
            **LessonRead.model_validate(lesson).model_dump(),
            vocabulary_count=counts.get(lesson.id, 0),
            **{field: by_lesson.get(lesson.id, []) for field, by_lesson in refs.items()},
        )
        for lesson in lessons
    ]


@router.get("/levels/{level_id}/lessons", response_model=LevelLessonsResponse)
async def list_level_lessons(level_id: int, db: DbSession, current_user: CurrentUser) -> LevelLessonsResponse:
    """A whole level's lessons in one request: what every skill page lists (one call instead of one per lesson)."""
    if await db.get(ProficiencyLevel, level_id) is None:
        raise not_found("Level not found.")
    await require_level_open(db, current_user, level_id)
    lessons = (
        await db.scalars(
            select(Lesson)
            .join(Course, Course.id == Lesson.course_id)
            .where(Course.level_id == level_id)
            .order_by(Course.sort_order, Course.id, Lesson.sort_order, Lesson.id)
        )
    ).all()
    return LevelLessonsResponse(data=await _details(db, current_user, lessons))


@router.get("/lessons/{lesson_id}", response_model=LessonDetailResponse)
async def get_lesson(lesson_id: int, db: DbSession, current_user: CurrentUser) -> LessonDetailResponse:
    """The lesson plus what it contains, so the client knows which practices to offer."""
    lesson = await db.get(Lesson, lesson_id)
    if lesson is None:
        raise not_found("Lesson not found.")
    await require_lesson_open(db, current_user, lesson_id)
    [detail] = await _details(db, current_user, [lesson])
    return LessonDetailResponse(data=detail)
