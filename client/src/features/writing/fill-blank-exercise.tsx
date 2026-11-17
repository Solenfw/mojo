import { useMemo, useState } from 'react';
import { Button } from '@/components/ui/button';
import { AnswerVerdict } from '@/components/practice/answer-verdict';
import { BlankInput } from '@/components/practice/blank-input';
import { ClozeText } from '@/components/practice/cloze-text';
import { blanksIn, resultsById, toSubmission } from '@/lib/practice/answers';
import { useAttempt, type SubmitAttempt } from '@/lib/practice/use-attempt';
import type { BlankRead, ExerciseAttemptData } from '@/types/api.generated';
import type { FillBlankExerciseRead } from './types';

interface Props {
  exercise: FillBlankExerciseRead;
  submit: SubmitAttempt;
  onChecked: (attempt: ExerciseAttemptData) => void;
}

export function FillBlankView({ exercise, submit, onChecked }: Props) {
  const blanks = useMemo(() => blanksIn(exercise.segments), [exercise]);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const { attempt, checked, submitting, error, check: send } = useAttempt(submit, onChecked);
  const results = useMemo(() => resultsById(attempt?.results), [attempt]);

  const check = () => {
    if (!checked) void send(toSubmission(blanks, answers));
  };

  const renderBlank = (blank: BlankRead) => (
    <BlankInput
      blank={blank}
      value={answers[blank.id] ?? ''}
      onChange={(value) => setAnswers((prev) => ({ ...prev, [blank.id]: value }))}
      state={!checked ? 'idle' : results[blank.id]?.correct ? 'right' : 'wrong'}
      disabled={checked || submitting}
      onEnter={check}
    />
  );

  return (
    <div className="space-y-6">
      {exercise.instruction && (
        <span className="text-[10px] font-black uppercase tracking-widest text-primary/60">{exercise.instruction}</span>
      )}
      <ClozeText
        segments={exercise.segments}
        renderBlank={renderBlank}
        className="text-2xl sm:text-3xl font-jp text-primary leading-[2.2] wrap-break-word"
      />

      {checked ? (
        <div className="space-y-3 border-t pt-4">
          {blanks.map((blank, index) => (
            <div key={blank.id} className="flex gap-2">
              {blanks.length > 1 && <span className="text-xs font-black text-primary/40 w-4">{index + 1}</span>}
              <AnswerVerdict
                correct={results[blank.id]?.correct ?? false}
                answer={results[blank.id]?.answer ?? ''}
                explanation={results[blank.id]?.explanation}
              />
            </div>
          ))}
          {exercise.translation && <p className="text-xs text-muted-foreground italic">{exercise.translation}</p>}
        </div>
      ) : (
        <div className="space-y-2">
          {error && <p className="text-xs font-bold text-red-600">{error}</p>}
          <Button
            onClick={check}
            disabled={submitting}
            className="w-full h-12 bg-primary hover:bg-primary/95 font-bold uppercase text-[10px] tracking-widest rounded-xl"
          >
            {submitting ? 'Checking…' : 'Check'}
          </Button>
        </div>
      )}
    </div>
  );
}
