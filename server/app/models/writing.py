"""
Writing practice: kanji drawn on an HTML canvas and rated by AI, plus typed exercises (Sentence
Completion: fill-blank and ordering; Paragraph Writing: paragraph-cloze and guided-writing).
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Identity, Integer, Numeric, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base

if TYPE_CHECKING:
    from app.models.course import Lesson
    from app.models.user import User


class KanjiPractice(Base):
    __tablename__ = "kanji_practice"

    id: Mapped[int] = mapped_column(Identity(start=1), primary_key=True)
    content_key: Mapped[str | None] = mapped_column(String(200), unique=True)  # stable key from server/content
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lesson.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    kanji: Mapped[str] = mapped_column(String(50), nullable=False)
    difficulty: Mapped[str | None] = mapped_column(String(50))
    xp_reward: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("10"))

    lesson: Mapped[Lesson] = relationship()


class KanjiPracticeAttempt(Base):
    __tablename__ = "kanji_practice_attempt"

    id: Mapped[int] = mapped_column(Identity(start=1), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)
    kanji_practice_id: Mapped[int] = mapped_column(ForeignKey("kanji_practice.id"), nullable=False)
    canvas_image_url: Mapped[str | None] = mapped_column(String(500))
    ai_score: Mapped[float | None] = mapped_column(Numeric(5, 2))
    ai_feedback: Mapped[str | None] = mapped_column(Text)
    xp_earned: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship()
    kanji_practice: Mapped[KanjiPractice] = relationship()


class WritingExercise(Base):
    __tablename__ = "writing_exercise"

    id: Mapped[int] = mapped_column(Identity(start=1), primary_key=True)
    content_key: Mapped[str | None] = mapped_column(String(200), unique=True)  # stable key from server/content
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lesson.id"), nullable=False, index=True)
    type: Mapped[str] = mapped_column(
        String(30), nullable=False
    )  # fill-blank | ordering | paragraph-cloze | guided-writing
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    # The type's body with its answer key: app.schemas.writing.WritingContent.
    content: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    xp_reward: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("10"))
    sort_order: Mapped[int | None] = mapped_column(Integer)

    lesson: Mapped[Lesson] = relationship()


class WritingExerciseAttempt(Base):
    __tablename__ = "writing_exercise_attempt"

    id: Mapped[int] = mapped_column(Identity(start=1), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False, index=True)
    exercise_id: Mapped[int] = mapped_column(ForeignKey("writing_exercise.id"), nullable=False)
    score: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    xp_earned: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    user: Mapped[User] = relationship()
    exercise: Mapped[WritingExercise] = relationship()
