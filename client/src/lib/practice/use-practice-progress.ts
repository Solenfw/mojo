import { useCallback, useState } from 'react';
import type { ExerciseAttemptData } from '@/types/api.generated';

export interface ExerciseProgress {
  attempts: number;
  lastCorrect: number;
  bestCorrect: number;
  total: number;
  passed: boolean; // in any attempt this visit; the server's `passed` on summaries covers earlier visits
}

/** Per-exercise results for this visit, keyed by exercise id. Completion itself is stored on the server. */
export function usePracticeProgress() {
  const [progress, setProgress] = useState<Record<number, ExerciseProgress>>({});

  const recordResult = useCallback((exerciseId: number, correct: number, total: number, passed: boolean) => {
    setProgress((prev) => {
      const previous = prev[exerciseId];
      return {
        ...prev,
        [exerciseId]: {
          attempts: (previous?.attempts ?? 0) + 1,
          lastCorrect: correct,
          bestCorrect: Math.max(previous?.bestCorrect ?? 0, correct),
          total,
          passed: (previous?.passed ?? false) || passed,
        },
      };
    });
  }, []);

  const recordAttempt = useCallback(
    (exerciseId: number, attempt: ExerciseAttemptData) =>
      recordResult(
        exerciseId,
        attempt.results.filter((result) => result.correct).length,
        attempt.results.length,
        attempt.passed,
      ),
    [recordResult],
  );

  return { progress, recordResult, recordAttempt };
}
