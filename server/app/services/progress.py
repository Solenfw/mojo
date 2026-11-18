"""
Levels and completion: which levels a learner can open, how far each skill is at each level, and
moving up a level.

Rules (client/docs/client-review.md, "Spec gaps"):
- A learner's level is User.current_level. Every level at or below it is open; nothing else gates access.
- A new account starts at the entry level (the lowest sort_order, N5). set_level() is the one way to
  change it, so a placement test can call it when it returns.
- A skill's percentage at a level is the share of that level's practice items the learner has
  passed at least once (vocabulary: a word reviewed once; a word a reading passage only queued
  doesn't count). Adding content lowers the percentage but never re-locks a level, because access
  depends only on current_level, which only moves up.
- When every skill at the current level is at 100% (and has content), the next level opens.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.models import (
    Course,
    Dialogue,
    DialogueAttempt,
    KanjiPractice,
    KanjiPracticeAttempt,
    Lesson,
    ListeningExercise,
    ListeningExerciseAttempt,
    ProficiencyLevel,
    ReadingAttempt,
    ReadingPassage,
    User,
    Vocabulary,
    VocabularyReview,
    WritingExercise,
    WritingExerciseAttempt,
)
from app.services.practice import KANJI_PASS_SCORE, PASS_MARK

SKILLS = ("vocab", "reading", "speaking", "writing", "listening")  # Skill.code values, in display order
UNSCORED_WRITING_TYPES = ("guided-writing",)  # feedback only, so it can't be passed or counted


class LevelLockedError(Exception):
    """The content belongs to a level above the learner's."""


class UnknownLevelError(Exception):
    pass


@dataclass(frozen=True)
class SkillCompletion:
    skill: str
    completed: int
    total: int

    @property
    def percent(self) -> int:
        # Rounded down, so 99.6% never shows as 100% before the skill is actually complete.
        return 100 * self.completed // self.total if self.total else 0

    @property
    def is_complete(self) -> bool:
        return self.total > 0 and self.completed == self.total


@dataclass(frozen=True)
class LevelProgress:
    level: ProficiencyLevel
    unlocked: bool
    skills: list[SkillCompletion]

    @property
    def percent(self) -> int:
        """Each skill weighs the same, as on the curriculum pentagon."""
        return sum(skill.percent for skill in self.skills) // len(self.skills)

    @property
    def is_complete(self) -> bool:
        return all(skill.is_complete for skill in self.skills)


async def _levels(db: AsyncSession) -> list[ProficiencyLevel]:
    return list(await db.scalars(select(ProficiencyLevel).order_by(ProficiencyLevel.sort_order)))


async def entry_level(db: AsyncSession) -> ProficiencyLevel | None:
    """The lowest level (N5); None only on a database without levels."""
    return await db.scalar(select(ProficiencyLevel).order_by(ProficiencyLevel.sort_order).limit(1))


async def set_level(db: AsyncSession, user: User, level_id: int) -> None:
    """Place the learner at a level (registration, a placement test). The caller commits."""
    if await db.get(ProficiencyLevel, level_id) is None:
        raise UnknownLevelError(level_id)
    user.current_level_id = level_id


async def _user_rank(db: AsyncSession, user: User) -> int:
    """The sort_order of the learner's level; an account without one is treated as at the entry level."""
    if user.current_level_id is not None:
        rank = await db.scalar(select(ProficiencyLevel.sort_order).where(ProficiencyLevel.id == user.current_level_id))
        if rank is not None:
            return rank
    return await db.scalar(select(func.min(ProficiencyLevel.sort_order))) or 0


async def ensure_level_open(db: AsyncSession, user: User, level_id: int) -> None:
    rank = await db.scalar(select(ProficiencyLevel.sort_order).where(ProficiencyLevel.id == level_id))
    if rank is not None and rank > await _user_rank(db, user):
        raise LevelLockedError(level_id)


async def ensure_lesson_open(db: AsyncSession, user: User, lesson_id: int) -> None:
    level_id = await db.scalar(
        select(Course.level_id).join(Lesson, Lesson.course_id == Course.id).where(Lesson.id == lesson_id)
    )
    if level_id is not None:
        await ensure_level_open(db, user, level_id)


def _counts(
    item_id: InstrumentedAttribute[int], item_lesson_id: InstrumentedAttribute[int], passed_ids: Select[tuple[int]]
) -> Select[tuple[int, int, int]]:
    """(level id, items, items passed) for one kind of practice item."""
    return (
        select(Course.level_id, func.count(item_id), func.count(item_id).filter(item_id.in_(passed_ids)))
        .join(Lesson, Lesson.id == item_lesson_id)
        .join(Course, Course.id == Lesson.course_id)
        .group_by(Course.level_id)
    )


PracticeItem = type[Vocabulary | ReadingPassage | Dialogue | KanjiPractice | WritingExercise | ListeningExercise]


def passed_ids(user: User) -> dict[PracticeItem, Select[tuple[int]]]:
    """
    For each kind of practice item, the ids the learner has passed at least once (vocabulary: a word
    reviewed once). The one definition of "passed", shared by level progress and the lesson lists.
    """
    return {
        Vocabulary: select(VocabularyReview.vocabulary_id).where(
            VocabularyReview.user_id == user.id, VocabularyReview.last_reviewed_at.is_not(None)
        ),
        ReadingPassage: select(ReadingAttempt.passage_id).where(
            ReadingAttempt.user_id == user.id, ReadingAttempt.passed
        ),
        Dialogue: select(DialogueAttempt.dialogue_id).where(
            DialogueAttempt.user_id == user.id, DialogueAttempt.ai_score >= PASS_MARK
        ),
        KanjiPractice: select(KanjiPracticeAttempt.kanji_practice_id).where(
            KanjiPracticeAttempt.user_id == user.id, KanjiPracticeAttempt.ai_score >= KANJI_PASS_SCORE
        ),
        WritingExercise: select(WritingExerciseAttempt.exercise_id).where(
            WritingExerciseAttempt.user_id == user.id, WritingExerciseAttempt.passed
        ),
        ListeningExercise: select(ListeningExerciseAttempt.exercise_id).where(
            ListeningExerciseAttempt.user_id == user.id, ListeningExerciseAttempt.passed
        ),
    }


def _item_queries(user: User) -> list[tuple[str, Select[tuple[int, int, int]]]]:
    """
    What counts towards each skill. ListeningPractice (multiple choice) is left out: no page offers it,
    so counting it would keep Listening below 100% for good.
    """
    passed = passed_ids(user)
    return [
        ("vocab", _counts(Vocabulary.id, Vocabulary.lesson_id, passed[Vocabulary])),
        ("reading", _counts(ReadingPassage.id, ReadingPassage.lesson_id, passed[ReadingPassage])),
        ("speaking", _counts(Dialogue.id, Dialogue.lesson_id, passed[Dialogue])),
        ("writing", _counts(KanjiPractice.id, KanjiPractice.lesson_id, passed[KanjiPractice])),
        (
            "writing",
            _counts(WritingExercise.id, WritingExercise.lesson_id, passed[WritingExercise]).where(
                WritingExercise.type.not_in(UNSCORED_WRITING_TYPES)
            ),
        ),
        ("listening", _counts(ListeningExercise.id, ListeningExercise.lesson_id, passed[ListeningExercise])),
    ]


async def progress(db: AsyncSession, user: User, *, level_id: int | None = None) -> list[LevelProgress]:
    """Every level (or just `level_id`), lowest first, with per-skill completion."""
    totals: dict[tuple[int, str], list[int]] = defaultdict(lambda: [0, 0])
    for skill, query in _item_queries(user):
        if level_id is not None:
            query = query.where(Course.level_id == level_id)
        for row_level_id, items, passed in await db.execute(query):
            counts = totals[(row_level_id, skill)]
            counts[0] += passed
            counts[1] += items

    rank = await _user_rank(db, user)
    return [
        LevelProgress(
            level=level,
            unlocked=level.sort_order <= rank,
            skills=[SkillCompletion(skill, *totals.get((level.id, skill), (0, 0))) for skill in SKILLS],
        )
        for level in await _levels(db)
        if level_id is None or level.id == level_id
    ]


async def advance_if_complete(db: AsyncSession, user: User) -> ProficiencyLevel | None:
    """
    Open the next level once every skill at the current one is complete. Call after recording a passed
    practice; returns the new level, if any. N1 is the last level, so it never advances. The caller commits.
    """
    rank = await _user_rank(db, user)
    current = await db.scalar(select(ProficiencyLevel).where(ProficiencyLevel.sort_order == rank))
    if current is None:
        return None
    [level_progress] = await progress(db, user, level_id=current.id)
    if not level_progress.is_complete:
        return None
    following = await db.scalar(
        select(ProficiencyLevel)
        .where(ProficiencyLevel.sort_order > rank)
        .order_by(ProficiencyLevel.sort_order)
        .limit(1)
    )
    if following is not None:
        user.current_level_id = following.id
    return following
