"""
Learners' profile pictures. The client crops and shrinks a picture before uploading it; the server checks it
really is a small image (by its bytes, not the declared type), stores it in the media bucket under a fresh key,
and points the user at it. A replaced or removed picture is deleted from the bucket.
"""

import logging
import secrets

import anyio

from app.clients.storage import ObjectStorage, StorageError
from app.models import User

MAX_BYTES = 512 * 1024  # a 256×256 picture is ~20-40 KB; this leaves room for a less-compressed one
# File signature -> (content type, extension). WebP is RIFF....WEBP, so it's checked separately.
SIGNATURES = {b"\xff\xd8\xff": ("image/jpeg", "jpg"), b"\x89PNG\r\n\x1a\n": ("image/png", "png")}

logger = logging.getLogger(__name__)


class InvalidImageError(Exception):
    """Not a JPEG, PNG or WebP picture, or too large."""


def image_type(data: bytes) -> tuple[str, str]:
    """(content type, extension) of a JPEG, PNG or WebP picture; raises InvalidImageError otherwise."""
    if len(data) > MAX_BYTES:
        raise InvalidImageError(f"The picture is larger than {MAX_BYTES // 1024} KB.")
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp", "webp"
    for signature, kind in SIGNATURES.items():
        if data.startswith(signature):
            return kind
    raise InvalidImageError("Upload a JPEG, PNG or WebP picture.")


async def replace(storage: ObjectStorage, user: User, data: bytes) -> str | None:
    """
    Store a new picture and point the user at it. Returns the previous key, which the caller deletes with
    `discard` once the change is committed. Raises InvalidImageError or StorageError.
    """
    content_type, extension = image_type(data)
    key = f"avatars/{user.id}/{secrets.token_hex(8)}.{extension}"  # unguessable, and new on every upload
    await anyio.to_thread.run_sync(storage.put, key, data, content_type)
    previous, user.avatar_path = user.avatar_path, key
    return previous


def remove(user: User) -> str | None:
    """Go back to the default picture. Returns the key to `discard` once the change is committed."""
    previous, user.avatar_path = user.avatar_path, None
    return previous


async def discard(storage: ObjectStorage, key: str | None) -> None:
    """Delete a picture nobody points at any more; a failure only leaves an unused file behind."""
    if not key:
        return
    try:
        await anyio.to_thread.run_sync(storage.delete, key)
    except StorageError:
        logger.warning("Couldn't delete the old avatar %s", key, exc_info=True)
