/**
 * Writing practice shapes (Sentence Completion, Paragraph Writing). Wire types come from the contract;
 * WritingSection is a UI grouping built in ./practice-api.ts.
 */
import type {
  FillBlankExerciseRead,
  GuidedWritingExerciseRead,
  GuidedWritingReviewData,
  OrderingExerciseRead,
  ParagraphClozeExerciseRead,
  WritingExerciseResponse,
  WritingExerciseSummary,
} from '@/types/api.generated';

export type {
  FillBlankExerciseRead,
  GuidedWritingExerciseRead,
  GuidedWritingReviewData,
  OrderingExerciseRead,
  ParagraphClozeExerciseRead,
  WritingExerciseSummary,
};
export type WritingIssue = GuidedWritingReviewData['issues'][number];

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
