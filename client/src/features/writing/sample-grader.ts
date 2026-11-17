/**
 * SAMPLE grader for guided writing, standing in for the real (AI) grader. It runs a few simple,
 * deterministic checks so the feedback UI shows real positions in the learner's own text:
 * required items by substring, half-width punctuation, spaces between Japanese words, plain だ in an
 * otherwise polite text, and a missing final 。. The "natural" version is the exercise's model answer.
 */
import type { GuidedWritingExerciseRead, WritingError, WritingFeedback } from './types';

const HALF_WIDTH_PUNCTUATION: Record<string, string> = { ',': '、', '.': '。', '!': '！', '?': '？' };
const isNonAscii = (char: string) => char !== '' && char.charCodeAt(0) > 0x7f;
const isHalfWidthPunctuation = (char: string) => char in HALF_WIDTH_PUNCTUATION;
const POLITE = /です|ます|ました|でした|ません/;
const SENTENCE_END = /[。！？.!?]/; // half-width ones are flagged separately, not twice
const PLAIN_DA = /だ(?=[。！？.!?\n]|$)/g;

export const countSentences = (text: string) =>
  text.split(/[。！？.!?\n]+/).filter((sentence) => sentence.trim()).length;

const findErrors = (text: string): WritingError[] => {
  const errors: WritingError[] = [];

  for (const match of text.matchAll(/[,.!?]/g)) {
    errors.push({
      start: match.index,
      end: match.index + 1,
      excerpt: match[0],
      message: 'Use Japanese (full-width) punctuation.',
      suggestion: HALF_WIDTH_PUNCTUATION[match[0]],
    });
  }

  for (const match of text.matchAll(/[ \u3000]+/g)) {
    const before = text[match.index - 1] ?? '';
    const after = text[match.index + match[0].length] ?? '';
    // Between Japanese words, or after half-width punctuation that is itself being corrected (". リン").
    if ((isNonAscii(before) || isHalfWidthPunctuation(before)) && isNonAscii(after)) {
      errors.push({
        start: match.index,
        end: match.index + match[0].length,
        excerpt: match[0],
        message: "Japanese doesn't put spaces between words.",
        suggestion: '',
      });
    }
  }

  if (POLITE.test(text)) {
    for (const match of text.matchAll(PLAIN_DA)) {
      errors.push({
        start: match.index,
        end: match.index + 1,
        excerpt: 'だ',
        message: 'This sentence uses plain だ while the rest is polite. Keep one style: use です.',
        suggestion: 'です',
      });
    }
  }

  // Zero-width, at the very end: an insertion, so it never overlaps another fix (e.g. a final だ).
  const trimmed = text.trimEnd();
  if (trimmed && !SENTENCE_END.test(trimmed[trimmed.length - 1])) {
    errors.push({
      start: trimmed.length,
      end: trimmed.length,
      excerpt: '',
      message: 'End the last sentence with 。.',
      suggestion: '。',
    });
  }

  return errors.sort((a, b) => a.start - b.start);
};

/** Applies every suggestion, from the end of the text backwards so earlier offsets stay valid. */
const applySuggestions = (text: string, errors: WritingError[]) =>
  [...errors]
    .filter((error) => error.suggestion !== undefined)
    .sort((a, b) => b.start - a.start)
    .reduce((result, error) => result.slice(0, error.start) + error.suggestion + result.slice(error.end), text);

export const gradeSample = (exercise: GuidedWritingExerciseRead, text: string): WritingFeedback => {
  const errors = findErrors(text);
  return {
    isSample: true,
    requirements: exercise.requirements.map((requirement) => ({
      id: requirement.id,
      kind: requirement.kind,
      label: requirement.label,
      used: requirement.detect.some((needle) => text.includes(needle)),
    })),
    errors,
    corrected: applySuggestions(text.trimEnd(), errors),
    natural: exercise.sampleAnswer,
    sentenceCount: countSentences(text),
  };
};
