"""
Feedback on a guided-writing answer. Two layers:

- Checks that always run: which required items the text uses (each requirement's `detect` substrings), how
  many sentences it has, and mechanical slips (half-width punctuation, spaces between Japanese words, a
  missing final 。).
- An AI review (Gemini): grammar and vocabulary issues in the learner's own words, a corrected version, a more
  natural rewrite and a short comment. If Gemini can't be reached, the checks above are returned on their own.

Gemini quotes each issue's exact words rather than giving character offsets (which language models get
wrong); the server finds the quote in the text to mark it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from app.clients.gemini import GeminiClient, GeminiUnavailableError
from app.schemas.writing import GuidedWritingContent

MAX_ISSUES = 8
HALF_WIDTH = {",": "、", ".": "。", "!": "！", "?": "？"}
SENTENCE_BREAK = re.compile(r"[。！？.!?\n]+")
SENTENCE_END = "。！？.!?"


@dataclass(frozen=True)
class Issue:
    start: int  # offsets into the text, end exclusive; start == end is an insertion
    end: int
    excerpt: str
    message: str
    suggestion: str | None  # None: no single replacement ("rephrase this")


@dataclass(frozen=True)
class RequirementCheck:
    id: str
    kind: str
    label: str
    used: bool


@dataclass
class Review:
    requirements: list[RequirementCheck]
    sentence_count: int
    issues: list[Issue]
    corrected: str
    natural: str
    comment: str | None
    ai: bool  # False: Gemini was unavailable, so only the checks ran


def sentence_count(text: str) -> int:
    """Sentences ended by 。！？ (or their half-width forms) or a line break; matches the client's live count."""
    return len([part for part in SENTENCE_BREAK.split(text) if part.strip()])


def _is_japanese(char: str) -> bool:
    return char != "" and ord(char) > 0x7F


def mechanical_issues(text: str) -> list[Issue]:
    issues = []
    for match in re.finditer(r"[,.!?]", text):
        # Only after Japanese text, so "3.5" or an English word in quotes isn't flagged.
        if _is_japanese(text[match.start() - 1] if match.start() else ""):
            issues.append(
                Issue(
                    match.start(),
                    match.end(),
                    match.group(),
                    "Use Japanese (full-width) punctuation.",
                    HALF_WIDTH[match.group()],
                )
            )
    for match in re.finditer(r"[ 　]+", text):
        before = text[match.start() - 1] if match.start() else ""
        after = text[match.end()] if match.end() < len(text) else ""
        if (_is_japanese(before) or before in HALF_WIDTH) and _is_japanese(after):
            issues.append(
                Issue(match.start(), match.end(), match.group(), "Japanese doesn't put spaces between words.", "")
            )
    trimmed = text.rstrip()
    if trimmed and trimmed[-1] not in SENTENCE_END:
        issues.append(Issue(len(trimmed), len(trimmed), "", "End the last sentence with 。.", "。"))
    return issues


def apply_suggestions(text: str, issues: list[Issue]) -> str:
    """The text with every replacement applied (from the end backwards, so earlier offsets stay valid)."""
    for issue in sorted(issues, key=lambda item: item.start, reverse=True):
        if issue.suggestion is not None:
            text = text[: issue.start] + issue.suggestion + text[issue.end :]
    return text


def _overlaps(issue: Issue, others: list[Issue]) -> bool:
    return any(issue.start < other.end and other.start < issue.end for other in others)


def locate(text: str, found: list[dict[str, Any]], taken: list[Issue]) -> list[Issue]:
    """Place the AI's issues in the text by their quoted excerpt, in order; drop ones that can't be found."""
    placed: list[Issue] = []
    cursor = 0
    for item in found[:MAX_ISSUES]:
        excerpt = str(item.get("excerpt", ""))
        message = str(item.get("message", "")).strip()
        if not excerpt or not message:
            continue
        start = text.find(excerpt, cursor)
        if start < 0:
            start = text.find(excerpt)  # the AI may list issues out of order
        if start < 0:
            continue
        suggestion = item.get("suggestion")
        issue = Issue(start, start + len(excerpt), excerpt, message, str(suggestion) if suggestion else None)
        if not _overlaps(issue, taken + placed):
            placed.append(issue)
            cursor = issue.end
    return placed


REVIEW_SCHEMA: dict[str, Any] = {  # JSON Schema for the model's answer
    "type": "object",
    "properties": {
        "comment": {"type": "string"},
        "issues": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "excerpt": {"type": "string"},
                    "suggestion": {"type": "string"},
                    "message": {"type": "string"},
                },
                "required": ["excerpt", "suggestion", "message"],
            },
        },
        "corrected": {"type": "string"},
        "natural": {"type": "string"},
    },
    "required": ["comment", "issues", "corrected", "natural"],
}


def review_prompt(exercise: GuidedWritingContent, level: str | None, text: str) -> str:
    requirements = "\n".join(f"- {item.label} ({item.kind})" for item in exercise.requirements)
    return f"""You are a kind, precise Japanese teacher reviewing a short piece of writing by a learner
at JLPT {level or "N5"} level.

The task was: {exercise.prompt}
({exercise.prompt_translation or ""})
They were asked to write {exercise.target_sentences.min}-{exercise.target_sentences.max} sentences and to use:
{requirements}

The learner wrote:
<<<
{text}
>>>

Review it for a learner at this level:
- "issues": up to {MAX_ISSUES} real mistakes in grammar, particles, conjugation, word choice or politeness consistency.
  For each, "excerpt" must be copied exactly, character for character, from the learner's text (the shortest span
  that shows the mistake); "suggestion" is the corrected Japanese for just that span; "message" explains the
  mistake in one short English sentence. Ignore punctuation and spacing (checked separately). Don't flag
  correct, merely simple writing. List the issues in the order they appear.
- "corrected": the learner's text with only the mistakes fixed (including punctuation), keeping their words.
- "natural": how a native speaker might write the same content at this level, in the same politeness style.
- "comment": one or two encouraging English sentences on what went well and the most useful thing to improve.
Write all explanations in English and all Japanese in standard Japanese script."""


def review(exercise: GuidedWritingContent, level: str | None, text: str, client: GeminiClient) -> Review:
    """The checks, plus the AI review when `client` can reach Gemini. Blocking: call it via anyio.to_thread."""
    text = text.rstrip()
    checks = [
        RequirementCheck(item.id, item.kind, item.label, any(needle in text for needle in item.detect))
        for item in exercise.requirements
    ]
    mechanical = mechanical_issues(text)
    base = Review(
        requirements=checks,
        sentence_count=sentence_count(text),
        issues=mechanical,
        corrected=apply_suggestions(text, mechanical),
        natural=exercise.sample_answer,
        comment=None,
        ai=False,
    )
    try:
        answer = client.generate_json(review_prompt(exercise, level, text), REVIEW_SCHEMA)
    except GeminiUnavailableError:
        return base

    found = answer.get("issues")
    ai_issues = locate(text, found if isinstance(found, list) else [], mechanical)
    corrected = str(answer.get("corrected") or "").strip()
    natural = str(answer.get("natural") or "").strip()
    comment = str(answer.get("comment") or "").strip()
    base.issues = sorted(mechanical + ai_issues, key=lambda issue: (issue.start, issue.end))
    base.corrected = corrected or apply_suggestions(text, base.issues)
    base.natural = natural or exercise.sample_answer
    base.comment = comment or None
    base.ai = True
    return base
