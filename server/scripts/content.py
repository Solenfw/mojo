"""
Check or import curriculum content (server/content; the format is in docs/DATA_FORMAT.md).

    python -m scripts.content check  [--media-dir DIR]   # validate only; writes nothing
    python -m scripts.content import [--media-dir DIR]   # validate, then create/update in one transaction

--media-dir points at a local copy of the media root, to check that referenced files exist.
"""

import argparse
import asyncio
import sys
from pathlib import Path

from app.db.database import SessionLocal, engine
from app.services.content.files import Content, load
from app.services.content.importer import ContentImportError, import_content

CONTENT_DIR = Path(__file__).resolve().parent.parent / "content"


def report(content: Content) -> None:
    for warning in content.warnings:
        print(f"warning: {warning}")
    for error in content.errors:
        print(f"error: {error}", file=sys.stderr)
    print(
        f"{len(content.courses)} courses, {len(content.lessons)} lessons: "
        f"{len(content.errors)} errors, {len(content.warnings)} warnings"
    )


async def run_import(content: Content) -> int:
    engine.echo = False  # the app's engine logs every query; here only the summary matters
    async with SessionLocal() as db:
        try:
            result = await import_content(db, content)
        except ContentImportError as exc:
            await db.rollback()
            for problem in exc.problems:
                print(f"error: {problem}", file=sys.stderr)
            print("Nothing was imported.", file=sys.stderr)
            return 1
        await db.commit()

    kinds = sorted(set(result.created) | set(result.updated))
    for kind in kinds:
        print(f"{kind}: {result.created[kind]} created, {result.updated[kind]} updated")
    for kind, keys in result.missing.items():
        print(f"not in the files any more ({kind}, left as they are): {', '.join(keys)}")
    for kind, total in result.unkeyed.items():
        print(f"{kind}: {total} rows without a content key (older data, left as they are)")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["check", "import"])
    parser.add_argument("--dir", type=Path, default=CONTENT_DIR, help="content folder (default: server/content)")
    parser.add_argument("--media-dir", type=Path, help="local media root, to check that media files exist")
    args = parser.parse_args()

    content = load(args.dir, media_dir=args.media_dir)
    report(content)
    if content.errors:
        return 1
    if args.command == "check":
        return 0
    return asyncio.run(run_import(content))


if __name__ == "__main__":
    sys.exit(main())
