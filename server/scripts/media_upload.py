"""
Upload lesson media (client/public/listening by default) to the Cloudflare R2 bucket the deployed API
points MEDIA_BASE_URL at. Object keys are the paths the lesson files store (listening/n5/...), so a
lesson's `audio` resolves to <MEDIA_BASE_URL>/<audio>.

    python -m scripts.media_upload [--dry-run] [--force] [--media-dir DIR] [--prefix listening]

Files already in the bucket with the same content are skipped, so it's safe to run again after voicing
more recordings. Scripts (.txt) are served as UTF-8 and offered as a download. Needs R2_ACCOUNT_ID,
R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY and R2_BUCKET.
"""

import argparse
import hashlib
import mimetypes
import os
import sys
from pathlib import Path
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError

MEDIA_DIR = Path(__file__).resolve().parents[2] / "client" / "public"
REQUIRED = ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET")
CACHE_CONTROL = "public, max-age=86400"  # a day: re-voiced recordings show up by the next day


def object_settings(path: Path) -> dict[str, str]:
    """Content type and headers for one file."""
    if path.suffix == ".txt":
        return {
            "ContentType": "text/plain; charset=utf-8",  # the scripts are Japanese
            # The download link is cross-origin, so the browser ignores its `download` attribute.
            "ContentDisposition": f'attachment; filename="{path.name}"',
            "CacheControl": CACHE_CONTROL,
        }
    return {
        "ContentType": mimetypes.guess_type(path.name)[0] or "application/octet-stream",
        "CacheControl": CACHE_CONTROL,
    }


def md5(path: Path) -> str:
    return hashlib.md5(path.read_bytes(), usedforsecurity=False).hexdigest()


def remote_etag(client: Any, bucket: str, key: str) -> str | None:
    """The object's ETag (its MD5 for single-part uploads), or None if it isn't there."""
    try:
        return str(client.head_object(Bucket=bucket, Key=key)["ETag"]).strip('"')
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") in ("404", "NoSuchKey", "NotFound"):
            return None
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--media-dir", type=Path, default=MEDIA_DIR, help="folder the keys are relative to")
    parser.add_argument("--prefix", default="listening", help="subfolder to upload (default: listening)")
    parser.add_argument("--dry-run", action="store_true", help="list what would be uploaded, change nothing")
    parser.add_argument("--force", action="store_true", help="upload even files that are already there")
    args = parser.parse_args()

    missing = [var for var in REQUIRED if not os.environ.get(var)]
    if missing:
        print(f"Not set: {', '.join(missing)} (add them to the secrets file).", file=sys.stderr)
        return 1
    root = args.media_dir / args.prefix
    files = sorted(path for path in root.rglob("*") if path.is_file() and not path.name.startswith("."))
    if not files:
        print(f"Nothing to upload in {root}.")
        return 0

    bucket = os.environ["R2_BUCKET"]
    client = boto3.client(
        "s3",
        endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
        region_name="auto",
    )

    uploaded = skipped = failed = 0
    for path in files:
        key = path.relative_to(args.media_dir).as_posix()
        try:
            if not args.force and remote_etag(client, bucket, key) == md5(path):
                skipped += 1
                continue
            if args.dry_run:
                print(f"would upload {key}")
            else:
                client.upload_file(str(path), bucket, key, ExtraArgs=object_settings(path))
                print(f"uploaded {key}")
            uploaded += 1
        except (ClientError, BotoCoreError, OSError) as exc:
            failed += 1
            print(f"error: {key}: {exc}", file=sys.stderr)
    verb = "would upload" if args.dry_run else "uploaded"
    print(f"{uploaded} {verb}, {skipped} already there, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
