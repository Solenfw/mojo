/**
 * Blanks and segments shared by the practice screens (Listening, Writing). The server grades every
 * answer (server/app/services/practice.py) and sends the answers back with the attempt's results,
 * so the client never holds an answer key.
 */
import type { BlankAnswerSubmission, BlankRead, BlankResult, BlankSegmentRead, TextSegmentRead } from '@/types/api.generated';

export type Segment = TextSegmentRead | BlankSegmentRead;

export const blanksIn = (segments: Segment[]): BlankRead[] =>
  segments.flatMap((segment) => (segment.type === 'blank' ? [segment.blank] : []));

/** Typed answers keyed by blank id, as the attempt request wants them; an empty blank is sent as "". */
export const toSubmission = (blanks: BlankRead[], answers: Record<string, string>): BlankAnswerSubmission[] =>
  blanks.map((blank) => ({ blankId: blank.id, text: answers[blank.id] ?? '' }));

export const resultsById = (results: BlankResult[] | undefined): Record<string, BlankResult> =>
  Object.fromEntries((results ?? []).map((result) => [result.blankId, result]));

export const correctCount = (results: BlankResult[]) => results.filter((result) => result.correct).length;
