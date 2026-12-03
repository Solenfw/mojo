"""
Cloudflare R2 (its S3-compatible API) for files learners upload, such as avatars. They're served from the
bucket's public address (MEDIA_BASE_URL), like listening media. boto3 blocks, so call it via anyio.to_thread.
"""

from functools import lru_cache

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import settings

UPLOAD_CACHE_CONTROL = "public, max-age=31536000, immutable"  # every upload gets a new key, so it never changes


class StorageError(Exception):
    """The bucket couldn't be reached or refused the request."""


class ObjectStorage:
    def __init__(self, *, account_id: str, access_key_id: str, secret_access_key: str, bucket: str) -> None:
        self.bucket = bucket
        self._client = boto3.client(
            "s3",
            endpoint_url=f"https://{account_id}.r2.cloudflarestorage.com",
            aws_access_key_id=access_key_id,
            aws_secret_access_key=secret_access_key,
            region_name="auto",
        )

    def put(self, key: str, data: bytes, content_type: str) -> None:
        try:
            self._client.put_object(
                Bucket=self.bucket, Key=key, Body=data, ContentType=content_type, CacheControl=UPLOAD_CACHE_CONTROL
            )
        except (BotoCoreError, ClientError) as exc:
            raise StorageError(str(exc)) from exc

    def delete(self, key: str) -> None:
        try:
            self._client.delete_object(Bucket=self.bucket, Key=key)
        except (BotoCoreError, ClientError) as exc:
            raise StorageError(str(exc)) from exc


@lru_cache
def configured_storage() -> ObjectStorage | None:
    """The bucket from settings; None when R2 isn't configured (uploads are then unavailable)."""
    if not (
        settings.r2_account_id and settings.r2_access_key_id and settings.r2_secret_access_key and settings.r2_bucket
    ):
        return None
    return ObjectStorage(
        account_id=settings.r2_account_id,
        access_key_id=settings.r2_access_key_id,
        secret_access_key=settings.r2_secret_access_key,
        bucket=settings.r2_bucket,
    )
