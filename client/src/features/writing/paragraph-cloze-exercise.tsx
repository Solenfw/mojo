import { useMemo, useRef, useState } from 'react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { AnswerVerdict } from '@/components/practice/answer-verdict';
import { BlankInput } from '@/components/practice/blank-input';
import { ClozeText } from '@/components/practice/cloze-text';
import { ScoreCard } from '@/components/practice/score-card';
import { blanksIn, correctCount, resultsById, toSubmission } from '@/lib/practice/answers';
import { useAttempt, type SubmitAttempt } from '@/lib/practice/use-attempt';
import type { BlankRead, ExerciseAttemptData } from '@/types/api.generated';
import type { ParagraphClozeExerciseRead } from './types';

interface Props {
  exercise: ParagraphClozeExerciseRead;
  submit: SubmitAttempt;
  onComplete: (attempt: ExerciseAttemptData) => void;
  onNext?: () => void;
  onBack: () => void;
}

type Difficulty = 'easy' | 'hard';

export function ParagraphClozeView({ exercise, submit, onComplete, onNext, onBack }: Props) {
  const blanks = useMemo(() => blanksIn(exercise.segments), [exercise]);
  const [difficulty, setDifficulty] = useState<Difficulty>('easy');
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const { attempt, checked, submitting, error, check: send, reset } = useAttempt(submit, onComplete);
  const lastFocused = useRef<string | null>(null);
  const inputRefs = useRef(new Map<string, HTMLInputElement>());

  const results = useMemo(() => resultsById(attempt?.results), [attempt]);
  const usedWords = Object.values(answers);

  const check = () => {
    if (!checked) void send(toSubmission(blanks, answers));
  };

  const retry = () => {
    setAnswers({});
    reset();
    lastFocused.current = null;
  };

  // Word bank: fill the blank the learner last focused, or else the first empty one.
  const pickWord = (word: string) => {
    const target =
      blanks.find((blank) => blank.id === lastFocused.current) ?? blanks.find((blank) => !answers[blank.id]);
    if (!target) return;
    setAnswers((prev) => ({ ...prev, [target.id]: word }));
    const nextEmpty = blanks.find((blank) => blank.id !== target.id && !answers[blank.id]);
    lastFocused.current = nextEmpty?.id ?? null;
    if (nextEmpty) inputRefs.current.get(nextEmpty.id)?.focus();
  };

  const renderBlank = (blank: BlankRead) => (
    <BlankInput
      blank={blank}
      value={answers[blank.id] ?? ''}
      onChange={(value) => setAnswers((prev) => ({ ...prev, [blank.id]: value }))}
      state={!checked ? 'idle' : results[blank.id]?.correct ? 'right' : 'wrong'}
      disabled={checked || submitting}
      onFocus={() => {
        lastFocused.current = blank.id;
      }}
      inputRef={(node) => {
        if (node) inputRefs.current.set(blank.id, node);
        else inputRefs.current.delete(blank.id);
      }}
    />
  );

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-3xl border p-5 sm:p-8 space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="space-y-1">
            <span className="text-[10px] font-black uppercase tracking-widest text-primary/60">Focus</span>
            <p className="text-sm font-bold text-primary font-jp">{exercise.focus}</p>
          </div>
          <div className="inline-flex rounded-xl bg-muted p-1 self-start" role="group" aria-label="Difficulty">
            {(['easy', 'hard'] as const).map((value) => (
              <button
                key={value}
                onClick={() => setDifficulty(value)}
                disabled={checked}
                aria-pressed={difficulty === value}
                className={`px-4 py-1.5 rounded-lg text-xs font-bold transition-all disabled:opacity-60 ${
                  difficulty === value ? 'bg-white text-primary shadow-sm' : 'text-muted-foreground hover:text-primary'
                }`}
              >
                {value === 'easy' ? 'Easy · word bank' : 'Hard · no bank'}
              </button>
            ))}
          </div>
        </div>

        {difficulty === 'easy' && !checked && (
          <div className="flex flex-wrap gap-2 rounded-2xl bg-secondary/30 border border-primary/5 p-3">
            {exercise.wordBank.map((word) => {
              const used = usedWords.includes(word);
              return (
                <button
                  key={word}
                  onClick={() => pickWord(word)}
                  onMouseDown={(e) => e.preventDefault()} // keep focus (and lastFocused) on the blank
                  disabled={used}
                  className={`rounded-xl border px-3 py-1.5 font-jp text-sm font-bold transition-all ${
                    used
                      ? 'border-dashed border-gray-200 text-gray-300'
                      : 'border-primary/20 bg-white text-primary hover:border-primary hover:shadow-sm'
                  }`}
                >
                  {word}
                </button>
              );
            })}
          </div>
        )}

        <ClozeText
          segments={exercise.segments}
          renderBlank={renderBlank}
          className="text-lg sm:text-xl font-jp text-primary leading-[2.4] wrap-break-word"
        />

        {checked && (
          <div className="space-y-3 border-t pt-4">
            {blanks.map((blank, index) => (
              <div key={blank.id} className="flex gap-2">
                <span className="text-xs font-black text-primary/40 w-4">{index + 1}</span>
                <AnswerVerdict
                  correct={results[blank.id]?.correct ?? false}
                  answer={results[blank.id]?.answer ?? ''}
                  explanation={results[blank.id]?.explanation}
                />
              </div>
            ))}
            {exercise.translation && <p className="text-xs text-muted-foreground italic">{exercise.translation}</p>}
          </div>
        )}

        {error && <p className="text-xs font-bold text-red-600">{error}</p>}
        {!checked && (
          <div className="flex items-center justify-between gap-3">
            <Badge variant="outline" className="text-[10px] font-bold text-muted-foreground border-gray-200">
              {blanks.filter((blank) => answers[blank.id]?.trim()).length}/{blanks.length} filled
            </Badge>
            <Button
              onClick={check}
              disabled={submitting}
              className="h-12 px-8 bg-primary hover:bg-primary/95 font-bold uppercase text-[10px] tracking-widest rounded-xl"
            >
              {submitting ? 'Checking…' : 'Check answers'}
            </Button>
          </div>
        )}
      </div>

      {checked && (
        <ScoreCard
          correct={attempt ? correctCount(attempt.results) : 0}
          total={blanks.length}
          passed={attempt?.passed}
          xpEarned={attempt?.xpEarned}
          onRetry={retry}
          onNext={onNext}
          onBack={onBack}
          backLabel="Back to exercises"
        />
      )}
    </div>
  );
}
