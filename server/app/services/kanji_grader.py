"""
Grade a handwritten kanji stroke by stroke against its KanjiVG reference (app/data/kanji_strokes.json, built by
scripts/kanji_strokes.py): stroke count, order, direction, and each stroke's shape and place. No AI and no
network, so it answers instantly and gives the same score for the same drawing.

How: both drawings are scaled to the same size and lined up; every drawn stroke is matched with the reference
stroke it is closest to (by the average distance between evenly spaced points, drawn either way round), and
the score comes from how close each matched stroke is, minus penalties for strokes out of order or drawn
backwards. A drawing with missing or extra strokes is a different character, so it can't pass.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal

STROKES_PATH = Path(__file__).resolve().parents[1] / "data" / "kanji_strokes.json"

POINTS = 16  # points compared per stroke
GOOD = 0.07  # average distance (as a share of the kanji's size) that still counts as a perfect stroke
ZERO = 0.25  # ... and the distance at which a stroke earns nothing
MATCH_LIMIT = 0.3  # a drawn stroke further than this from every reference stroke matches none
REVERSED_PENALTY = 0.5  # a backwards stroke keeps half its marks
ORDER_PENALTY = 0.1  # per stroke drawn out of order
WRONG_COUNT_CAP = 55  # missing or extra strokes: below the pass mark (practice.KANJI_PASS_SCORE)
SHAPE_OFF = 0.6  # a stroke scoring under this is called out in the feedback
SHORT = 0.2  # reference strokes shorter than this share of the kanji (dots) aren't checked for direction

Point = tuple[float, float]
Stroke = list[Point]
StrokeStatus = Literal["good", "off", "reversed", "order", "missing"]


class UnknownKanjiError(Exception):
    """There's no reference for this kanji yet (run scripts/kanji_strokes.py)."""


@dataclass(frozen=True)
class StrokeGrade:
    number: int  # 1-based, in the reference's writing order
    status: StrokeStatus


@dataclass(frozen=True)
class KanjiGrade:
    score: int  # 0-100
    feedback: str
    strokes: list[StrokeGrade]  # one per reference stroke
    drawn: int  # strokes the learner drew


@lru_cache
def _references() -> dict[str, list[list[list[float]]]]:
    data: dict[str, list[list[list[float]]]] = json.loads(STROKES_PATH.read_text(encoding="utf-8"))["kanji"]
    return data


def reference(kanji: str) -> list[list[list[float]]]:
    """The kanji's strokes in writing order, as [x, y] points in KanjiVG's 109x109 box (empty if unknown)."""
    return _references().get(kanji, [])


# Geometry


def _respace(stroke: Stroke, count: int = POINTS) -> Stroke:
    """`count` points evenly spaced along the stroke."""
    if len(stroke) == 1:
        return stroke * count
    lengths = [0.0]
    for a, b in zip(stroke, stroke[1:], strict=False):
        lengths.append(lengths[-1] + math.dist(a, b))
    total = lengths[-1]
    if total == 0:
        return [stroke[0]] * count
    spaced, segment = [], 0
    for step in range(count):
        target = total * step / (count - 1)
        while segment < len(stroke) - 2 and lengths[segment + 1] < target:
            segment += 1
        span = lengths[segment + 1] - lengths[segment] or 1.0
        t = (target - lengths[segment]) / span
        a, b = stroke[segment], stroke[segment + 1]
        spaced.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return spaced


def _fit_box(strokes: list[Stroke]) -> list[Stroke]:
    """Centre the drawing on its bounding box and scale its longer side to 1, keeping its proportions."""
    xs = [x for stroke in strokes for x, _ in stroke]
    ys = [y for stroke in strokes for _, y in stroke]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    size = max(max(xs) - min(xs), max(ys) - min(ys)) or 1.0
    return [[((x - cx) / size, (y - cy) / size) for x, y in stroke] for stroke in strokes]


def _align(drawn: list[Stroke], matched_drawn: list[Stroke], matched_target: list[Stroke]) -> list[Stroke]:
    """Scale and move the drawing so its matched strokes best overlay the reference (least squares, one scale)."""
    pairs = [(a, b) for sa, sb in zip(matched_drawn, matched_target, strict=True) for a, b in zip(sa, sb, strict=True)]
    ax = sum(a[0] for a, _ in pairs) / len(pairs)
    ay = sum(a[1] for a, _ in pairs) / len(pairs)
    bx = sum(b[0] for _, b in pairs) / len(pairs)
    by = sum(b[1] for _, b in pairs) / len(pairs)
    spread = sum((a[0] - ax) ** 2 + (a[1] - ay) ** 2 for a, _ in pairs)
    scale = sum((a[0] - ax) * (b[0] - bx) + (a[1] - ay) * (b[1] - by) for a, b in pairs) / spread if spread else 1.0
    return [[(bx + (x - ax) * scale, by + (y - ay) * scale) for x, y in stroke] for stroke in drawn]


def _distance(a: Stroke, b: Stroke) -> float:
    return sum(math.dist(p, q) for p, q in zip(a, b, strict=True)) / len(a)


def _length(stroke: Stroke) -> float:
    return sum(math.dist(p, q) for p, q in zip(stroke, stroke[1:], strict=False))


def _direction(stroke: Stroke) -> str:
    """Which way a reference stroke goes, in words."""
    dx, dy = stroke[-1][0] - stroke[0][0], stroke[-1][1] - stroke[0][1]
    horizontal = "left to right" if dx > 0 else "right to left"
    vertical = "top to bottom" if dy > 0 else "bottom to top"
    if abs(dx) > 2 * abs(dy):
        return horizontal
    if abs(dy) > 2 * abs(dx):
        return vertical
    start = f"{'top' if dy > 0 else 'bottom'}-{'left' if dx > 0 else 'right'}"
    end = f"{'bottom' if dy > 0 else 'top'}-{'right' if dx > 0 else 'left'}"
    return f"{start} to {end}"


def _longest_in_order(sequence: list[int]) -> set[int]:
    """Positions of a longest increasing run (not necessarily contiguous) in `sequence`."""
    best: list[list[int]] = []
    for position, value in enumerate(sequence):
        chain: list[int] = max((run for run in best if sequence[run[-1]] < value), key=len, default=[])
        best.append([*chain, position])
    longest: list[int] = max(best, key=len, default=[])
    return set(longest)


# Grading


@dataclass
class _Match:
    reference: int
    drawn: int
    distance: float
    reversed: bool


def _match(drawn: list[Stroke], target: list[Stroke]) -> list[_Match]:
    """Pair each drawn stroke with its closest reference stroke, closest pairs first (either direction counts)."""
    candidates = []
    for i, stroke in enumerate(drawn):
        for j, model in enumerate(target):
            forward = _distance(stroke, model)
            backward = _distance(stroke[::-1], model)
            # A short stroke (a dot) can go either way; otherwise backwards only if clearly closer.
            is_reversed = backward < forward and _length(model) >= SHORT
            candidates.append(_Match(j, i, min(forward, backward) if is_reversed else forward, is_reversed))
    matches: list[_Match] = []
    used_drawn: set[int] = set()
    used_target: set[int] = set()
    for candidate in sorted(candidates, key=lambda match: match.distance):
        if candidate.distance > MATCH_LIMIT:
            break
        if candidate.drawn not in used_drawn and candidate.reference not in used_target:
            matches.append(candidate)
            used_drawn.add(candidate.drawn)
            used_target.add(candidate.reference)
    return matches


def _numbers(strokes: list[int]) -> str:
    """'Stroke 3', 'Strokes 2 and 5', 'Strokes 1, 4 and 6'."""
    labels = [str(number) for number in sorted(strokes)]
    if len(labels) == 1:
        return f"Stroke {labels[0]}"
    return f"Strokes {', '.join(labels[:-1])} and {labels[-1]}"


def grade(kanji: str, drawn_strokes: list[list[list[float]]]) -> KanjiGrade:
    """Grade a drawing (strokes as [x, y] points in any coordinates, y pointing down) against `kanji`."""
    model = reference(kanji)
    if not model:
        raise UnknownKanjiError(kanji)
    target = _fit_box([_respace([(x, y) for x, y in stroke]) for stroke in model])
    drawn = _fit_box([_respace([(x, y) for x, y in stroke]) for stroke in drawn_strokes])

    # Match once on the bounding boxes, then line the drawing up with its matched strokes and match again,
    # so a missing or stray stroke doesn't shift the whole comparison.
    matches = _match(drawn, target)
    if matches:
        # A backwards stroke is compared the way it should have gone, or it would skew the fit.
        matched = [drawn[m.drawn][::-1] if m.reversed else drawn[m.drawn] for m in matches]
        drawn = _align(drawn, matched, [target[m.reference] for m in matches])
        matches = _match(drawn, target)

    by_reference = {m.reference: m for m in matches}
    in_drawing_order = sorted(matches, key=lambda m: m.drawn)
    kept = _longest_in_order([m.reference for m in in_drawing_order])
    out_of_order = {m.reference for position, m in enumerate(in_drawing_order) if position not in kept}

    grades, marks = [], []
    for index in range(len(target)):
        match = by_reference.get(index)
        if match is None:
            grades.append(StrokeGrade(index + 1, "missing"))
            marks.append(0.0)
            continue
        mark = min(1.0, max(0.0, 1 - (match.distance - GOOD) / (ZERO - GOOD)))
        if match.reversed:
            mark *= REVERSED_PENALTY
        status: StrokeStatus = (
            "reversed"
            if match.reversed
            else "order"
            if index in out_of_order
            else "off"
            if mark < SHAPE_OFF
            else "good"
        )
        grades.append(StrokeGrade(index + 1, status))
        marks.append(mark)

    missing = [g.number for g in grades if g.status == "missing"]
    extra = len(drawn) - len(matches)
    score = sum(marks) / len(marks) - ORDER_PENALTY * len(out_of_order)
    score = round(100 * min(1.0, max(0.0, score)))
    if missing or extra:
        score = min(score, WRONG_COUNT_CAP)

    return KanjiGrade(score, _feedback(kanji, model, grades, len(drawn), extra, score), grades, len(drawn))


def _feedback(
    kanji: str, model: list[list[list[float]]], grades: list[StrokeGrade], drawn: int, extra: int, score: int
) -> str:
    """Up to three sentences: what's wrong, most important first, or praise."""
    by_status: dict[str, list[int]] = {}
    for g in grades:
        by_status.setdefault(g.status, []).append(g.number)
    notes = []
    if drawn != len(model):
        notes.append(f"You drew {drawn} stroke{'s' if drawn != 1 else ''}; {kanji} has {len(model)}.")
    if missing := by_status.get("missing"):
        one = len(missing) == 1
        notes.append(
            f"{_numbers(missing)} {'is' if one else 'are'} missing or far from {'its' if one else 'their'} place."
        )
    elif extra:
        notes.append(f"There {'is' if extra == 1 else 'are'} {extra} extra stroke{'s' if extra != 1 else ''}.")
    if backwards := by_status.get("reversed"):
        first = backwards[0]
        direction = _direction([(x, y) for x, y in model[first - 1]])
        if len(backwards) == 1:
            notes.append(f"Stroke {first} goes the wrong way: write it from {direction}.")
        else:
            notes.append(f"{_numbers(backwards)} go the wrong way (stroke {first} is written from {direction}).")
    if order := by_status.get("order"):
        notes.append(f"{_numbers(order)} {'is' if len(order) == 1 else 'are'} out of order.")
    if off := by_status.get("off"):
        notes.append(f"{_numbers(off[:3])}: the shape or position is off; compare with the model.")
    if notes:
        return " ".join(notes[:3])
    if score >= 90:
        return f"Excellent! All {len(model)} strokes are in the right order, direction and place."
    return f"Good: all {len(model)} strokes are right. Keep their shapes and spacing closer to the model."
