"""
How closely what a learner said matches a scripted Kaiwa line. The browser's speech recognition turns their voice
into text; this compares that text with the line by pronunciation (MeCab), so 私 and わたし, or 十 and 10, count
as the same. It measures whether the line came through as said (speaking accuracy), not accent or pitch.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher

from app.clients.mecab import MeCabTokenizer
from app.services.practice import PASS_MARK

MAX_NOTES = 3
DIGITS = re.compile(r"\d+")
# UniDic reads 私 as the formal わたくし; learners (and the recognizer) say わたし.
PRONUNCIATION_FIXES = {"私": "ワタシ"}
# Kana that are written one way and said another (the particles は, へ, を). Both texts are folded the same way,
# so a word split oddly (はりん as はり + ん) still matches.
SAME_SOUND = str.maketrans({"ハ": "ワ", "ヘ": "エ", "ヲ": "オ"})

tokenizer = MeCabTokenizer()


@dataclass(frozen=True)
class Word:
    text: str
    sound: str  # katakana


@dataclass(frozen=True)
class LineScore:
    score: int  # 0-100
    feedback: str
    passed: bool


def _kanji_number(value: int) -> str:
    """10 -> 十, 2024 -> 二千二十四: how the recognizer's digits are said (below 100 million)."""
    if value == 0:
        return "零"
    digits = "一二三四五六七八九"
    text = ""
    for unit, name in ((10000, "万"), (1000, "千"), (100, "百"), (10, "十"), (1, "")):
        count, value = divmod(value, unit)
        if count:
            text += (_kanji_number(count) if unit == 10000 else "" if count == 1 and name else digits[count - 1]) + name
    return text


def _katakana(text: str) -> str:
    return "".join(chr(ord(char) + 0x60) if "ぁ" <= char <= "ゖ" else char for char in text)


def _is_punctuation(text: str) -> bool:
    return all(unicodedata.category(char)[0] in "PZS" for char in text)


def words(text: str) -> list[Word]:
    """The words of `text` with how each is said; punctuation and spaces are dropped."""
    text = unicodedata.normalize("NFKC", text)  # full-width digits and half-width kana
    text = DIGITS.sub(lambda match: _kanji_number(int(match.group())) if len(match.group()) < 9 else "", text)
    try:
        tokens = tokenizer.tokenize_japanese_sentence(text)
    except RuntimeError:  # no MeCab: compare the characters as written
        tokens = [{"word": char, "reading": char} for char in text]
    return [
        Word(token["word"], _katakana(PRONUNCIATION_FIXES.get(token["word"], token["reading"])).translate(SAME_SOUND))
        for token in tokens
        if token["word"].strip() and not _is_punctuation(token["word"])
    ]


def _notes(expected: list[Word], said: list[Word]) -> list[str]:
    """What differed, word by word, quoting the scripted line and what was heard."""
    notes = []
    matcher = SequenceMatcher(None, [word.sound for word in expected], [word.sound for word in said], autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        line, heard = expected[i1:i2], said[j1:j2]
        if tag == "equal" or "".join(w.sound for w in line) == "".join(w.sound for w in heard):
            continue  # the same sounds, only split into words differently
        line_text, heard_text = "".join(w.text for w in line), "".join(w.text for w in heard)
        if tag == "delete":
            notes.append(f"missing 「{line_text}」")
        elif tag == "insert":
            notes.append(f"extra 「{heard_text}」")
        else:
            notes.append(f"heard 「{heard_text}」 for 「{line_text}」")
    return notes


def score(transcript: str, expected: str) -> LineScore:
    """How much of `expected` the transcript matches, by sound. Blocking (MeCab): call it via anyio.to_thread."""
    said = words(transcript)
    if not said:
        return LineScore(0, "Nothing was recognised. Try saying the line again.", False)
    line = words(expected)
    target, heard = "".join(word.sound for word in line), "".join(word.sound for word in said)
    value = round(SequenceMatcher(None, target, heard, autojunk=False).ratio() * 100)
    if value == 100:
        return LineScore(100, "Every word came through clearly.", True)
    notes = _notes(line, said)[:MAX_NOTES]
    detail = "; ".join(notes)
    feedback = f"{detail[0].upper()}{detail[1:]}." if notes else "Close: a few sounds came through differently."
    return LineScore(value, feedback, value >= PASS_MARK)
