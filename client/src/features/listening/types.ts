/**
 * Listening practice shapes. Wire types come from the contract; ListeningSection is a UI grouping
 * (a curriculum lesson with its exercises) built in ./api.ts.
 */
import type { ListeningAttemptData, ListeningExerciseRead, ListeningExerciseSummary } from '@/types/api.generated';

export type { ListeningAttemptData, ListeningExerciseRead, ListeningExerciseSummary };

/** One curriculum lesson with its listening exercises. */
export interface ListeningSection {
  lessonId: number;
  title: string;
  estimatedMinutes: number | null;
  exercises: ListeningExerciseSummary[];
}
