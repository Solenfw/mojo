"""
Grading shared by the practices: multiple choice (reading questions), typed answers to blanks (writing
exercises) and listening, which combines both: questions by option index and a fill-in task's blanks.
"""

import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

PASS_MARK = 70.0  # percent
KANJI_PASS_SCORE = 60  # stroke-by-stroke handwriting score, 0-100 (services/kanji_grader.py)


class _Option(Protocol):
    id: int
    is_correct: bool


class _Question(Protocol):
    id: int

    @property
    def options(self) -> Iterable[_Option]: ...


class UnknownQuestionError(Exception):
    """An answer refers to a question that isn't part of the practice."""


@dataclass(frozen=True)
class GradedAnswer:
    question_id: int
    selected_option_id: int | None
    is_correct: bool


@dataclass(frozen=True)
class Grade:
    answers: list[GradedAnswer]
    score: float  # percent of all questions, unanswered ones count as wrong
    passed: bool


def clamp_score(value: object) -> int:
    """An AI-reported 0-100 score; anything malformed counts as 0 so it can never earn XP."""
    try:
        return max(0, min(100, round(float(value))))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0


def grade_choices(questions: Iterable[_Question], selected: Mapping[int, int]) -> Grade:
    """`selected` maps question id -> chosen option id. An option from another question counts as wrong."""
    questions = list(questions)
    if unknown := set(selected) - {question.id for question in questions}:
        raise UnknownQuestionError(sorted(unknown))

    answers = []
    for question in questions:
        option_id = selected.get(question.id)
        correct_ids = {option.id for option in question.options if option.is_correct}
        answers.append(GradedAnswer(question.id, option_id, option_id in correct_ids))

    score = round(100 * sum(answer.is_correct for answer in answers) / len(answers), 2) if answers else 0.0
    return Grade(answers, score, bool(answers) and score >= PASS_MARK)


class _Line(Protocol):
    order_index: int
    speaker: str


def learner_lines[LineT: _Line](lines: Iterable[LineT], learner_role: str | None = None) -> list[LineT]:
    """
    The lines the learner speaks in a scripted dialogue; the app speaks the rest. With a `learner_role`,
    the learner plays that speaker. Without one, the partner (the app) opens the dialogue and plays that
    speaker, and the learner plays everyone else. A one-speaker dialogue is all the learner's.
    """
    ordered = sorted(lines, key=lambda line: line.order_index)
    if not ordered:
        return []
    if learner_role is not None:
        return [line for line in ordered if line.speaker == learner_role]
    return [line for line in ordered if line.speaker != ordered[0].speaker] or ordered


# Typed answers. The server is the only grader: exercises are served without their answers, and the
# client shows the results each attempt returns.


@dataclass(frozen=True)
class MatchOptions:
    fold_kana: bool  # treat katakana and hiragana as equal (fine for listening, wrong for writing practice)
    punctuation: Literal["all", "trailing"]  # ignore all punctuation and symbols, or only at the end


LISTENING_MATCH = MatchOptions(fold_kana=True, punctuation="all")
WRITING_MATCH = MatchOptions(fold_kana=False, punctuation="trailing")

_KATAKANA = range(ord("ァ"), ord("ヶ") + 1)
_KATAKANA_TO_HIRAGANA = 0x60


def _is_punctuation(char: str) -> bool:
    return unicodedata.category(char).startswith("P")


def _is_ignored(char: str) -> bool:
    """Whitespace, punctuation and symbols. The long-vowel mark ー is a letter (Lm), so it is kept."""
    return char.isspace() or unicodedata.category(char)[0] in "PS"


def normalize_answer(text: str, options: MatchOptions) -> str:
    """
    Canonical form for comparing answers. NFKC folds full/half width (ｺｰﾋｰ -> コーヒー, ２ -> 2);
    kanji are never converted, so kanji/kana variants are listed as accepted answers.
    """
    result = unicodedata.normalize("NFKC", text).lower()
    if options.punctuation == "all":
        result = "".join(char for char in result if not _is_ignored(char))
    else:
        result = "".join(char for char in result if not char.isspace())
        while result and _is_punctuation(result[-1]):
            result = result[:-1]
    if options.fold_kana:
        result = "".join(chr(ord(char) - _KATAKANA_TO_HIRAGANA) if ord(char) in _KATAKANA else char for char in result)
    return result


def matches_any(given: str, accepted: Iterable[str], options: MatchOptions) -> bool:
    """True when the input matches any accepted form; an empty answer never matches."""
    normalized = normalize_answer(given, options)
    return bool(normalized) and any(normalize_answer(candidate, options) == normalized for candidate in accepted)


class UnknownBlankError(Exception):
    """An answer refers to a blank that isn't part of the exercise."""


@dataclass(frozen=True)
class AnswerKey:
    blank_id: str
    accepted: Sequence[str]  # the canonical answer first


@dataclass(frozen=True)
class BlankGrade:
    correct: dict[str, bool]  # blank id -> answered correctly
    score: float  # percent of all blanks, unanswered ones count as wrong
    passed: bool


def grade_blanks(keys: Sequence[AnswerKey], given: Mapping[str, str], options: MatchOptions) -> BlankGrade:
    """`given` maps blank id -> typed answer."""
    if unknown := set(given) - {key.blank_id for key in keys}:
        raise UnknownBlankError(sorted(unknown))
    correct = {key.blank_id: matches_any(given.get(key.blank_id, ""), key.accepted, options) for key in keys}
    score = round(100 * sum(correct.values()) / len(correct), 2) if correct else 0.0
    return BlankGrade(correct, score, bool(correct) and score >= PASS_MARK)


@dataclass(frozen=True)
class ChoiceKey:
    question_id: str
    answer: int  # index of the correct option


@dataclass(frozen=True)
class ListeningGrade:
    choices: dict[str, bool]  # question id -> answered correctly
    blanks: dict[str, bool]  # blank id -> answered correctly
    score: float  # percent of questions and blanks together; each counts once, unanswered ones as wrong
    passed: bool


def grade_listening(
    questions: Sequence[ChoiceKey], chosen: Mapping[str, int], blanks: Sequence[AnswerKey], typed: Mapping[str, str]
) -> ListeningGrade:
    """`chosen` maps question id -> option index; `typed` maps blank id -> typed answer."""
    if unknown := set(chosen) - {question.question_id for question in questions}:
        raise UnknownQuestionError(sorted(unknown))
    blank_grade = grade_blanks(blanks, typed, LISTENING_MATCH)
    choices = {question.question_id: chosen.get(question.question_id) == question.answer for question in questions}
    items = [*choices.values(), *blank_grade.correct.values()]
    score = round(100 * sum(items) / len(items), 2) if items else 0.0
    return ListeningGrade(choices, blank_grade.correct, score, bool(items) and score >= PASS_MARK)
