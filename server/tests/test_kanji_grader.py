"""The stroke-by-stroke kanji grader, with drawings made from the reference itself (no database needed)."""

import random

import pytest

from app.services.kanji_grader import UnknownKanjiError, grade, reference
from app.services.practice import KANJI_PASS_SCORE


def drawing(
    kanji: str, *, scale: float = 3.5, shift: tuple[float, float] = (20, 35), wobble: float = 0.0, seed: int = 1
):
    """The reference strokes as a learner might draw them on a ~400px canvas: bigger, moved, a little shaky."""
    rng = random.Random(seed)
    return [
        [
            [x * scale + shift[0] + rng.uniform(-wobble, wobble), y * scale + shift[1] + rng.uniform(-wobble, wobble)]
            for x, y in stroke
        ]
        for stroke in reference(kanji)
    ]


def statuses(result) -> dict[int, str]:
    return {stroke.number: stroke.status for stroke in result.strokes if stroke.status != "good"}


def test_a_faithful_drawing_scores_full_marks_wherever_and_however_big_it_is():
    result = grade("学", drawing("学", scale=2.1, shift=(90, 10)))

    assert result.score == 100
    assert statuses(result) == {}
    assert result.drawn == 8
    assert result.feedback.startswith("Excellent")


def test_a_shaky_but_correct_drawing_still_passes_well():
    result = grade("書", drawing("書", wobble=9))  # about ±2.5% of the kanji's size, on every point

    assert result.score >= 85


def test_a_stroke_drawn_backwards_is_called_out_with_its_direction():
    strokes = drawing("十")
    strokes[0] = strokes[0][::-1]  # 十's first stroke goes left to right

    result = grade("十", strokes)

    assert statuses(result) == {1: "reversed"}
    assert "Stroke 1 goes the wrong way: write it from left to right." in result.feedback
    assert result.score < 100


def test_strokes_out_of_order_lose_marks():
    strokes = drawing("三")
    strokes[0], strokes[2] = strokes[2], strokes[0]  # bottom line first

    result = grade("三", strokes)

    assert set(statuses(result).values()) == {"order"}
    assert "out of order" in result.feedback
    assert result.score < 100


def test_a_missing_stroke_cannot_pass():
    strokes = drawing("日")[:-1]

    result = grade("日", strokes)

    assert statuses(result) == {4: "missing"}
    assert result.score < KANJI_PASS_SCORE
    assert "You drew 3 strokes; 日 has 4." in result.feedback


def test_an_extra_stroke_cannot_pass():
    strokes = [*drawing("十"), [[60, 60], [300, 300]]]

    result = grade("十", strokes)

    assert result.score < KANJI_PASS_SCORE
    assert "extra stroke" in result.feedback


def test_a_different_character_fails():
    assert grade("人", drawing("入")).score < KANJI_PASS_SCORE


def test_a_misshapen_stroke_is_named():
    strokes = drawing("川")
    stroke = strokes[2]  # the long right-hand line, bent sharply to the left halfway down
    for index in range(len(stroke) // 2, len(stroke)):
        stroke[index] = [stroke[index][0] - 3 * (index - len(stroke) // 2) * 4, stroke[index][1]]

    result = grade("川", strokes)

    assert statuses(result).get(3) in {"off", "missing"}
    assert result.score < 100


def test_a_dot_may_be_drawn_either_way():
    strokes = drawing("犬")
    strokes[-1] = strokes[-1][::-1]  # the dot

    assert "reversed" not in statuses(grade("犬", strokes)).values()


def test_kanji_without_a_reference_are_refused():
    with pytest.raises(UnknownKanjiError):
        grade("鬱", [[[0, 0], [10, 10]]])


def test_every_lesson_kanji_has_a_reference():
    from app.services.content.files import load
    from scripts.content import CONTENT_DIR

    content = load(CONTENT_DIR)
    lesson_kanji = {item.kanji for lesson in content.lessons for item in lesson.file.kanji}

    assert lesson_kanji and not {kanji for kanji in lesson_kanji if not reference(kanji)}
