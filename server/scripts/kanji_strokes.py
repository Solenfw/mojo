"""
Build the stroke reference the kanji grader compares drawings with (app/data/kanji_strokes.json), from
KanjiVG (https://kanjivg.tagaini.net, CC BY-SA 3.0, by Ulrich Apel and contributors).

    python -m scripts.kanji_strokes [--dir server/content]

For every kanji in the lesson files, it downloads KanjiVG's SVG and turns each stroke, in order, into
evenly spaced points in KanjiVG's 109x109 box. Run it again after adding kanji to the lessons; the output is
committed, so the API never downloads anything.
"""

import argparse
import json
import math
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

from app.services.content.files import load
from app.services.kanji_grader import STROKES_PATH
from scripts.content import CONTENT_DIR

SOURCE = "https://raw.githubusercontent.com/KanjiVG/kanjivg/master/kanji/{code:05x}.svg"
POINTS = 24  # per stroke, evenly spaced along it
CURVE_STEPS = 12  # points sampled along each Bézier segment before respacing
STROKE_ID = re.compile(r"-s(\d+)$")
TOKEN = re.compile(r"[MmCcSsLlHhVvZz]|-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")

Point = tuple[float, float]


def cubic(p0: Point, p1: Point, p2: Point, p3: Point) -> list[Point]:
    points = []
    for step in range(1, CURVE_STEPS + 1):
        t = step / CURVE_STEPS
        u = 1 - t
        points.append(
            (
                u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1],
            )
        )
    return points


def path_points(d: str) -> list[Point]:
    """Points along an SVG path made of the commands KanjiVG uses (M, C, S, L, H, V, Z; either case)."""
    tokens = TOKEN.findall(d)
    points: list[Point] = []
    current: Point = (0.0, 0.0)
    start: Point = current
    last_control: Point | None = None
    command = ""
    index = 0

    def numbers(count: int) -> list[float]:
        nonlocal index
        values = [float(token) for token in tokens[index : index + count]]
        index += count
        return values

    while index < len(tokens):
        if tokens[index].isalpha():
            command = tokens[index]
            index += 1
            if command in "Zz":
                points.append(start)
                current = start
                continue
        relative = command.islower()
        kind = command.upper()

        def at(x: float, y: float, relative: bool = relative, origin: Point = current) -> Point:
            return (origin[0] + x, origin[1] + y) if relative else (x, y)

        if kind == "M":
            current = start = at(*numbers(2))
            points.append(current)
            command = "l" if relative else "L"  # further pairs after a move are lines
            last_control = None
        elif kind == "L":
            current = at(*numbers(2))
            points.append(current)
            last_control = None
        elif kind in "HV":
            [value] = numbers(1)
            if kind == "H":
                current = (current[0] + value if relative else value, current[1])
            else:
                current = (current[0], current[1] + value if relative else value)
            points.append(current)
            last_control = None
        elif kind == "C":
            x1, y1, x2, y2, x, y = numbers(6)
            c1, c2, end = at(x1, y1), at(x2, y2), at(x, y)
            points.extend(cubic(current, c1, c2, end))
            current, last_control = end, c2
        elif kind == "S":
            x2, y2, x, y = numbers(4)
            c1 = (2 * current[0] - last_control[0], 2 * current[1] - last_control[1]) if last_control else current
            c2, end = at(x2, y2), at(x, y)
            points.extend(cubic(current, c1, c2, end))
            current, last_control = end, c2
        else:
            raise ValueError(f"unsupported path command {command!r} in {d!r}")
    return points


def respace(points: list[Point], count: int = POINTS) -> list[Point]:
    """`count` points evenly spaced along the polyline (a dot becomes `count` copies of one point)."""
    lengths = [0.0]
    for a, b in zip(points, points[1:], strict=False):
        lengths.append(lengths[-1] + math.dist(a, b))
    total = lengths[-1]
    if total == 0:
        return [points[0]] * count
    spaced, segment = [], 0
    for step in range(count):
        target = total * step / (count - 1)
        while segment < len(points) - 2 and lengths[segment + 1] < target:
            segment += 1
        span = lengths[segment + 1] - lengths[segment] or 1.0
        t = (target - lengths[segment]) / span
        a, b = points[segment], points[segment + 1]
        spaced.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return spaced


def strokes_from_svg(svg: str) -> list[list[list[float]]]:
    """The kanji's strokes in writing order, each as evenly spaced [x, y] points."""
    strokes = []
    for element in ET.fromstring(svg).iter():
        if element.tag.endswith("path") and (match := STROKE_ID.search(element.get("id", ""))):
            points = respace(path_points(element.get("d", "")))
            strokes.append((int(match.group(1)), [[round(x, 1), round(y, 1)] for x, y in points]))
    return [points for _, points in sorted(strokes)]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dir", type=Path, default=CONTENT_DIR, help="content folder (default: server/content)")
    args = parser.parse_args()

    content = load(args.dir)
    characters = sorted({item.kanji for lesson in content.lessons for item in lesson.file.kanji})
    data: dict[str, list[list[list[float]]]] = {}
    failed = []
    for character in characters:
        if len(character) != 1:
            failed.append(character)
            continue
        url = SOURCE.format(code=ord(character))
        try:
            with urllib.request.urlopen(url, timeout=30) as response:
                data[character] = strokes_from_svg(response.read().decode("utf-8"))
        except (OSError, ValueError, ET.ParseError) as exc:
            failed.append(character)
            print(f"error: {character}: {exc}", file=sys.stderr)

    STROKES_PATH.write_text(
        json.dumps(
            {
                "source": "KanjiVG (https://kanjivg.tagaini.net) by Ulrich Apel and contributors",
                "license": "CC BY-SA 3.0",
                "box": 109,
                "kanji": data,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
        + "\n",
        encoding="utf-8",
    )
    print(
        f"{len(data)} kanji written to {STROKES_PATH}; {len(failed)} failed{': ' + ''.join(failed) if failed else ''}"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
