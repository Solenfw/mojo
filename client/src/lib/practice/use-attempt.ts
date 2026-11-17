import { useCallback, useState } from 'react';
import type { BlankAnswerSubmission, ExerciseAttemptData } from '@/types/api.generated';

export type SubmitAttempt = (answers: BlankAnswerSubmission[]) => Promise<ExerciseAttemptData>;

/** One exercise's check: sends the answers, keeps the server's graded attempt until reset. check() resolves true once graded. */
export function useAttempt(submit: SubmitAttempt, onGraded?: (attempt: ExerciseAttemptData) => void) {
  const [attempt, setAttempt] = useState<ExerciseAttemptData | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const check = useCallback(
    async (answers: BlankAnswerSubmission[]): Promise<boolean> => {
      if (submitting) return false;
      setSubmitting(true);
      setError(null);
      try {
        const graded = await submit(answers);
        setAttempt(graded);
        onGraded?.(graded);
        return true;
      } catch (err) {
        console.error('Failed to check answers', err);
        setError(err instanceof Error ? err.message : 'Unable to check your answers.');
        return false;
      } finally {
        setSubmitting(false);
      }
    },
    [submit, onGraded, submitting],
  );

  const reset = useCallback(() => {
    setAttempt(null);
    setError(null);
  }, []);

  return { attempt, checked: attempt !== null, submitting, error, check, reset };
}
