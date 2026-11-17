/**
 * Listening practice shapes. Wire types come from the contract; ListeningSection is a UI grouping
 * (a curriculum lesson with its exercises) built in ./api.ts.
 */
import type {
  DialogueExerciseRead,
  ListeningExerciseResponse,
  ListeningExerciseSummary,
  VideoExerciseRead,
} from '@/types/api.generated';

export type { DialogueExerciseRead, ListeningExerciseSummary, VideoExerciseRead };
export type ListeningExercise = ListeningExerciseResponse['data'];
export type ListeningMode = ListeningExercise['mode'];

/** One curriculum lesson with its listening exercises. */
export interface ListeningSection {
  lessonId: number;
  title: string;
  estimatedMinutes: number | null;
  exercises: ListeningExerciseSummary[];
}
