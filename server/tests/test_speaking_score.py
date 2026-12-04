"""Kaiwa line scoring: what the speech recognizer heard, compared with the scripted line by how it is said."""

import pytest

from app.services.speaking_score import _kanji_number, score


@pytest.mark.parametrize(
    ("heard", "line"),
    [
        ("わたしはりんです", "私はリンです。"),  # kana for kanji, and an odd word split (はり + ん)
        ("10歳です", "十さいです。"),  # the recognizer writes numbers as digits
        ("はじめまして、よろしくお願いします", "はじめまして。よろしくおねがいします。"),  # punctuation is ignored
        ("ｺｰﾋｰをください", "コーヒーをください"),  # half-width kana
    ],
)
def test_the_same_words_written_differently_score_full_marks(heard, line):
    assert score(heard, line).score == 100


def test_a_missing_word_is_named():
    result = score("おはよう", "おはようございます。")

    assert (result.score, result.passed, result.feedback) == (62, False, "Missing 「ございます」.")


def test_a_wrong_word_is_named_with_what_was_heard():
    result = score("すしをください", "コーヒーをください。")

    assert result.feedback == "Heard 「すし」 for 「コーヒー」."
    assert not result.passed


def test_a_small_slip_still_passes():
    result = score("コーヒーください", "コーヒーをください。")

    assert (result.passed, result.feedback) == (True, "Missing 「を」.")


def test_nothing_heard_scores_zero():
    assert score("  。", "はい").score == 0


def test_numbers_are_read_the_japanese_way():
    assert [_kanji_number(n) for n in (1, 10, 11, 105, 2024, 35000)] == [
        "一",
        "十",
        "十一",
        "百五",
        "二千二十四",
        "三万五千",
    ]
