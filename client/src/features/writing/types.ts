/**
 * Writing practice shapes (Sentence Completion, Paragraph Writing). Wire types come from the contract;
 * WritingSection is a UI grouping built in ./practice-api.ts, and WritingFeedback is what the SAMPLE
 * guided-writing grader returns until the server has a real (AI) one.
 */
import type {
  FillBlankExerciseRead,
  GuidedWritingExerciseRead,
  OrderingExerciseRead,
  ParagraphClozeExerciseRead,
  Requirement,
  WritingExerciseResponse,
  WritingExerciseSummary,
} from '@/types/api.generated';

export type {
  FillBlankExerciseRead,
  GuidedWritingExerciseRead,
  OrderingExerciseRead,
  ParagraphClozeExerciseRead,
  WritingExerciseSummary,
};

export type WritingCategory = 'kanji' | 'sentence' | 'paragraph';
export type PracticeCategory = Exclude<WritingCategory, 'kanji'>;

export type WritingExercise = WritingExerciseResponse['data'];
export type SentenceExercise = FillBlankExerciseRead | OrderingExerciseRead;

/** Blank id the server grades an ordering under: the whole sentence (server/app/schemas/writing.py). */
export const ORDERING_BLANK_ID = 'sentence';

/** One curriculum lesson with its exercises in one category. */
export interface WritingSection {
  lessonId: number;
  title: string;
  exercises: WritingExerciseSummary[];
}

export interface WritingError {
  start: number; // offsets into the submitted text, end exclusive
  end: number;
  excerpt: string;
  message: string;
  suggestion?: string;
}

/** What gradeWriting() returns. `isSample` stays true until a real grader exists. */
export interface WritingFeedback {
  isSample: true;
  requirements: { id: string; kind: Requirement['kind']; label: string; used: boolean }[];
  errors: WritingError[];
  corrected: string;
  natural: string;
  sentenceCount: number;
}
