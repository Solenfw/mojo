"""
Accounts and sign-in sessions.

A session is one AuthSession row per signed-in device. Access tokens name their session (`sid`),
so revoking the row signs that device out immediately. Refresh tokens rotate on every use.

Accounts sign in with a password, with Google, or both: Google sign-in links to an existing account with the
same (Google-verified) email, and creates a password-less account otherwise.
"""

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import anyio
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.google_identity import GoogleIdentity
from app.core.config import settings
from app.core.security import (
    AccessTokenClaims,
    burn_password_check,
    create_access_token,
    generate_refresh_token,
    get_password_hash,
    hash_refresh_token,
    verify_password,
)
from app.models import AuthSession, User
from app.services import progress

# How long a just-rotated refresh token is still accepted. Covers two tabs refreshing at once:
# the slower one gets a new access token but no new refresh token (the browser already has it).
REFRESH_REUSE_GRACE = timedelta(seconds=30)


class DuplicateAccountError(Exception):
    def __init__(self, fields: list[str]) -> None:
        super().__init__(", ".join(fields))
        self.fields = fields


class InvalidCredentialsError(Exception):
    pass


class AccountDisabledError(Exception):
    """The password is right, but an admin has disabled the account."""


class InvalidRefreshTokenError(Exception):
    pass


@dataclass(frozen=True)
class IssuedTokens:
    user_id: int
    access_token: str
    expires_in: int
    refresh_token: str | None  # None when a concurrent refresh already rotated it
    refresh_expires_at: datetime


def _utcnow() -> datetime:
    return datetime.now(UTC)


async def register_user(
    db: AsyncSession,
    *,
    username: str,
    full_name: str,
    email: str,
    password: str,
) -> User:
    taken = (
        await db.execute(select(User.email, User.username).where(or_(User.email == email, User.username == username)))
    ).all()
    conflicts = [
        field
        for field, value in (("email", email), ("username", username))
        if any(getattr(row, field) == value for row in taken)
    ]
    if conflicts:
        raise DuplicateAccountError(conflicts)

    user = User(
        username=username,
        full_name=full_name,
        email=email,
        hashed_password=await anyio.to_thread.run_sync(get_password_hash, password),
    )
    if level := await progress.entry_level(db):  # every account starts at N5; a placement test may move it later
        await progress.set_level(db, user, level.id)
    db.add(user)
    try:
        await db.commit()
    except IntegrityError as exc:  # lost a race with a concurrent registration
        await db.rollback()
        raise DuplicateAccountError(["username" if "username" in str(exc.orig) else "email"]) from exc
    await db.refresh(user)
    return user


async def authenticate(db: AsyncSession, *, email: str, password: str) -> User:
    user = await db.scalar(select(User).where(User.email == email))
    if user is None:
        await anyio.to_thread.run_sync(burn_password_check, password)
        raise InvalidCredentialsError
    if not await anyio.to_thread.run_sync(verify_password, password, user.hashed_password):
        raise InvalidCredentialsError
    if user.disabled_at is not None:  # only after the password checks out, so it doesn't reveal the account
        raise AccountDisabledError
    return user


async def _free_username(db: AsyncSession, email: str) -> str:
    """A username from the email's local part (linh.tran@gmail.com -> linh.tran), numbered if it's taken."""
    base = re.sub(r"[^a-z0-9_.-]", "", email.split("@")[0].lower())[:40]
    base = base if len(base) >= 2 else "learner"
    taken = set(await db.scalars(select(User.username).where(User.username.like(f"{base}%"))))
    return next(name for name in (base, *(f"{base}{n}" for n in range(2, len(taken) + 3))) if name not in taken)


async def google_sign_in(db: AsyncSession, identity: GoogleIdentity) -> User:
    """
    The account for a verified Google identity: the one already linked to it, else the one with its email
    (now linked, so either way of signing in works), else a new password-less account at the entry level.
    """
    user = await db.scalar(select(User).where(User.google_id == identity.google_id))
    if user is None:
        user = await db.scalar(select(User).where(User.email == identity.email))
        if user is not None and user.disabled_at is None:
            user.google_id = identity.google_id  # Google verified the address, so it's the same person
    if user is None:
        user = User(
            username=await _free_username(db, identity.email),
            full_name=identity.full_name,
            email=identity.email,
            google_id=identity.google_id,
        )
        if level := await progress.entry_level(db):
            await progress.set_level(db, user, level.id)
        db.add(user)
    if user.disabled_at is not None:
        raise AccountDisabledError
    await db.commit()
    await db.refresh(user)
    return user


async def start_session(db: AsyncSession, user: User, *, user_agent: str | None) -> IssuedTokens:
    now = _utcnow()
    refresh_token = generate_refresh_token()
    session = AuthSession(
        user_id=user.id,
        refresh_token_hash=hash_refresh_token(refresh_token),
        user_agent=user_agent[:255] if user_agent else None,
        last_used_at=now,
        expires_at=now + timedelta(days=settings.refresh_token_expire_days),
    )
    db.add(session)
    user.last_login_at = now
    await db.flush()

    access_token, expires_in = create_access_token(user_id=user.id, session_id=session.id)
    await db.commit()
    return IssuedTokens(user.id, access_token, expires_in, refresh_token, session.expires_at)


async def refresh_session(db: AsyncSession, refresh_token: str) -> IssuedTokens:
    """Rotate the refresh token and issue a new access token. Replaying an old token revokes the session."""
    digest = hash_refresh_token(refresh_token)
    # Row lock: concurrent refreshes of one session run one after another, so the second sees the rotation.
    session = await db.scalar(
        select(AuthSession)
        .where(or_(AuthSession.refresh_token_hash == digest, AuthSession.previous_token_hash == digest))
        .with_for_update()
    )
    now = _utcnow()
    if session is None or session.revoked_at is not None or session.expires_at <= now:
        raise InvalidRefreshTokenError

    session.last_used_at = now
    if session.refresh_token_hash != digest:
        if session.rotated_at is None or now - session.rotated_at > REFRESH_REUSE_GRACE:
            session.revoked_at = now
            await db.commit()
            raise InvalidRefreshTokenError
        new_refresh_token = None
    else:
        new_refresh_token = generate_refresh_token()
        session.previous_token_hash = digest
        session.refresh_token_hash = hash_refresh_token(new_refresh_token)
        session.rotated_at = now
        session.expires_at = now + timedelta(days=settings.refresh_token_expire_days)

    access_token, expires_in = create_access_token(user_id=session.user_id, session_id=session.id)
    await db.commit()
    return IssuedTokens(session.user_id, access_token, expires_in, new_refresh_token, session.expires_at)


async def revoke_session(db: AsyncSession, refresh_token: str) -> None:
    digest = hash_refresh_token(refresh_token)
    session = await db.scalar(
        select(AuthSession).where(
            or_(AuthSession.refresh_token_hash == digest, AuthSession.previous_token_hash == digest),
            AuthSession.revoked_at.is_(None),
        )
    )
    if session is not None:
        session.revoked_at = _utcnow()
        await db.commit()


async def change_password(
    db: AsyncSession, user: User, *, current_password: str, new_password: str, keep_session_id: int
) -> None:
    """
    Replace the password once the current one checks out, and sign out every other device (a changed
    password usually means someone else might know the old one). The caller commits.
    """
    if not await anyio.to_thread.run_sync(verify_password, current_password, user.hashed_password):
        raise InvalidCredentialsError
    user.hashed_password = await anyio.to_thread.run_sync(get_password_hash, new_password)
    await db.execute(
        update(AuthSession)
        .where(
            AuthSession.user_id == user.id,
            AuthSession.id != keep_session_id,
            AuthSession.revoked_at.is_(None),
        )
        .values(revoked_at=_utcnow())
    )


async def revoke_all_sessions(db: AsyncSession, user: User) -> None:
    """Sign the user out on every device (their access tokens stop working at once). The caller commits."""
    await db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=_utcnow())
    )


async def load_session_user(db: AsyncSession, claims: AccessTokenClaims) -> User | None:
    """The token's user, provided its session is still active and the account isn't disabled."""
    return await db.scalar(
        select(User)
        .join(AuthSession, AuthSession.user_id == User.id)
        .where(
            User.id == claims.user_id,
            User.disabled_at.is_(None),
            AuthSession.id == claims.session_id,
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > func.now(),
        )
    )
