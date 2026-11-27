"""
Demo users for prototype presentations: one onboarded learner with a week of history, one fresh
account for the onboarding flow, and an admin for the admin portal (/admin). Content is not created
here: it comes from the lesson files (`make content-import`), and levels (N5-N1) from the migrations.

    make seed            # refuses to run twice
    make seed-reset      # deletes every user and their progress, then seeds again (content is kept)
"""

import asyncio
import random
import sys
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select, text

from app.core.security import get_password_hash
from app.db.database import SessionLocal, engine
from app.models import (
    ActivityLog,
    Course,
    LearnerProfile,
    Lesson,
    ProficiencyLevel,
    Skill,
    User,
    Vocabulary,
    VocabularyReview,
)

USERS = [
    # Onboarded learner with a week of history: shows the dashboard, streak, XP chart and due reviews.
    {
        "username": "demo",
        "email": "demo@mojo.io",
        "full_name": "Demo Learner",
        "password": "password123",
        "onboarded": True,
        "level": "N5",
        "xp": 1240,
        "streak": 7,
        "gems": 85,
    },
    # Fresh account for walking through onboarding live.
    {
        "username": "newbie",
        "email": "new@mojo.io",
        "full_name": "New Learner",
        "password": "password123",
        "onboarded": False,
        "level": None,
        "xp": 0,
        "streak": 0,
        "gems": 0,
    },
    # Administrator: opens /admin after signing in (and can still use the learner app).
    {
        "username": "admin",
        "email": "admin@mojo.io",
        "full_name": "Mojo Admin",
        "password": "password123",
        "onboarded": True,
        "level": None,
        "xp": 0,
        "streak": 0,
        "gems": 0,
        "role": "admin",
    },
]

REVIEW_WORDS = 16  # the demo learner has SRS state for the first N5 words


async def seed(reset: bool) -> None:
    engine.echo = False  # the app's engine logs every query; here only the summary matters
    async with SessionLocal() as db:
        if reset:
            # Every learner table references "user", so this deletes all users and their progress, nothing else.
            await db.execute(text('TRUNCATE "user" RESTART IDENTITY CASCADE'))
        elif await db.scalar(select(User.id).limit(1)) is not None:
            sys.exit("Database already has users. Use `make seed-reset` to delete them and seed again.")

        levels = {level.name: level for level in await db.scalars(select(ProficiencyLevel))}
        if "N5" not in levels:
            sys.exit("Levels are missing. Run `make migrate` first.")
        vocabulary = list(
            await db.scalars(
                select(Vocabulary)
                .join(Lesson)
                .join(Course)
                .where(Course.level_id == levels["N5"].id)
                .order_by(Course.sort_order, Lesson.sort_order, Vocabulary.id)
                .limit(REVIEW_WORDS)
            )
        )
        if not vocabulary:
            sys.exit("There is no N5 content yet. Run `make content-import` first.")

        now = datetime.now(UTC)
        users: dict[str, User] = {}
        for data in USERS:
            user = User(
                username=data["username"],
                email=data["email"],
                full_name=data["full_name"],
                hashed_password=get_password_hash(data["password"]),
                is_onboarded=data["onboarded"],
                role=data.get("role", "learner"),
                current_level=levels[data["level"] or "N5"],  # every account has a level; N5 is the entry level
                xp=data["xp"],
                streak=data["streak"],
                gems=data["gems"],
                last_activity_date=date.today() if data["streak"] else None,
            )
            if data["onboarded"]:
                user.profile = LearnerProfile(target_level="N4", study_intention="travel", daily_study_minutes=15)
            users[data["username"]] = user
            db.add(user)
        await db.flush()

        # A week of activity for the demo learner, spread across skills, so charts aren't empty.
        demo = users["demo"]
        rng = random.Random(42)
        skills = list(await db.scalars(select(Skill)))
        for days_ago in range(7):
            day = now - timedelta(days=days_ago, hours=rng.randint(0, 6))
            for skill in rng.sample(skills, k=rng.randint(2, 4)):
                db.add(ActivityLog(user=demo, skill=skill, xp_earned=rng.choice([5, 10, 15, 20]), created_at=day))

        # SRS state for the first words: some due now, some later, so review has cards.
        for idx, word in enumerate(vocabulary):
            due = now - timedelta(hours=1) if idx % 2 == 0 else now + timedelta(days=idx)
            db.add(
                VocabularyReview(
                    user=demo,
                    vocabulary=word,
                    ease_factor=2.5,
                    interval_days=idx % 5,
                    repetitions=1 + idx % 3,
                    next_review_at=due,
                    last_reviewed_at=now - timedelta(days=1 + idx % 3),
                    last_result="good",
                )
            )

        await db.commit()
        print(f"Seeded {len(users)} users; the demo learner has {len(vocabulary)} words in review.")
        for data in USERS:
            print(f"  login: {data['email']} / {data['password']}")


if __name__ == "__main__":
    asyncio.run(seed(reset="--reset" in sys.argv))
