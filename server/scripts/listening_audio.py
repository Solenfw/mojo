"""
Voice listening transcripts with Gemini text-to-speech (server/content; the format is in docs/DATA_FORMAT.md).

    python -m scripts.listening_audio [--only TEXT] [--force] [--media-dir DIR] [--model NAME] [--key-var NAME ...]

For every listening item with a `transcript`, writes its `audio` file (.wav as is; .mp3/.m4a through ffmpeg)
and, when `script` ends in .txt, the script learners can download. Existing audio is skipped unless --force.
--only keeps items whose lesson key or item key contains TEXT. The API key is read from GEMINI_API_KEY, or from
the variables named with --key-var (repeatable): when one key's daily quota runs out, the next one is used.
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from app.clients.speech import DEFAULT_MODEL, DEFAULT_VOICES, QuotaExhaustedError, SpeechClient, Turn
from app.services.content.files import ListeningFile, LoadedLesson, load
from scripts.content import CONTENT_DIR, report

MEDIA_DIR = Path(__file__).resolve().parents[2] / "client" / "public"
# How each level is read unless an item sets `style`.
STYLES = {
    "N5": "speaking slowly and clearly, like a teacher recording a listening test for beginners",
    "N4": "speaking a little slowly and clearly, for learners of Japanese",
    "N3": "speaking at a natural, clear pace",
    "N2": "speaking at a natural pace",
    "N1": "speaking at a natural pace",
}


def voices_for(item: ListeningFile) -> dict[str, str]:
    speakers = list(dict.fromkeys(line.speaker for line in item.transcript))
    return {speaker: item.voices.get(speaker, DEFAULT_VOICES[index]) for index, speaker in enumerate(speakers)}


def script_text(item: ListeningFile) -> str:
    one_speaker = len({line.speaker for line in item.transcript}) == 1
    lines = [line.text if one_speaker else f"{line.speaker}：{line.text}" for line in item.transcript]
    return f"{item.title}\n\n" + "\n".join(lines) + "\n"


def save_audio(wav: bytes, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix == ".wav":
        path.write_bytes(wav)
        return
    with tempfile.NamedTemporaryFile(suffix=".wav") as tmp:
        tmp.write(wav)
        tmp.flush()
        codec = ["-c:a", "aac", "-b:a", "64k"] if path.suffix == ".m4a" else ["-c:a", "libmp3lame", "-b:a", "64k"]
        subprocess.run(
            ["ffmpeg", "-loglevel", "error", "-y", "-i", tmp.name, "-ac", "1", *codec, str(path)], check=True
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dir", type=Path, default=CONTENT_DIR, help="content folder (default: server/content)")
    parser.add_argument("--media-dir", type=Path, default=MEDIA_DIR, help="where audio and scripts are written")
    parser.add_argument("--only", help="only items whose lesson key or item key contains this")
    parser.add_argument("--force", action="store_true", help="voice items again even if their audio exists")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument(
        "--key-var", action="append", help="env var holding an API key; repeat to fall back (default: GEMINI_API_KEY)"
    )
    args = parser.parse_args()

    content = load(args.dir)
    if content.errors:
        report(content)
        return 1

    todo: list[tuple[LoadedLesson, ListeningFile]] = [
        (lesson, item)
        for lesson in content.lessons
        for item in lesson.file.listening
        if item.transcript and (not args.only or args.only in lesson.file.key or args.only in item.key)
    ]
    todo = [(lesson, item) for lesson, item in todo if args.force or not (args.media_dir / item.audio).is_file()]
    if not todo:
        print("Nothing to voice: no matching items with a transcript, or their audio exists (use --force).")
        return 0
    if any(Path(item.audio).suffix != ".wav" for _, item in todo) and shutil.which("ffmpeg") is None:
        print("ffmpeg is needed for .mp3/.m4a audio (brew install ffmpeg), or use .wav paths.", file=sys.stderr)
        return 1
    key_vars = args.key_var or ["GEMINI_API_KEY"]
    missing = [var for var in key_vars if not os.environ.get(var)]
    if missing:
        print(f"Not set: {', '.join(missing)}.", file=sys.stderr)
        return 1
    clients = [(var, SpeechClient(os.environ[var], model=args.model)) for var in key_vars]

    voiced = failed = 0
    for lesson, item in todo:
        name = f"{lesson.file.key}/{item.key}"
        turns = [Turn(line.speaker, line.text) for line in item.transcript]
        try:
            while True:
                try:
                    wav = clients[0][1].synthesize(turns, voices_for(item), item.style or STYLES[lesson.level])
                    break
                except QuotaExhaustedError:
                    print(f"{clients.pop(0)[0]}: daily quota used up", file=sys.stderr)
                    if not clients:
                        raise
            save_audio(wav, args.media_dir / item.audio)
        except QuotaExhaustedError:
            break
        except (RuntimeError, OSError, subprocess.CalledProcessError) as exc:
            failed += 1
            print(f"error: {name}: {exc}", file=sys.stderr)
            continue
        if item.script and item.script.endswith(".txt"):
            script = args.media_dir / item.script
            script.parent.mkdir(parents=True, exist_ok=True)
            script.write_text(script_text(item), encoding="utf-8")
        voiced += 1
        print(f"voiced {name} -> {item.audio}")
    left = len(todo) - voiced - failed
    print(f"{voiced} voiced, {failed} failed" + (f", {left} left (every key's quota is used up)" if left else ""))
    return 1 if failed or left else 0


if __name__ == "__main__":
    sys.exit(main())
