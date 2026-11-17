import { useState } from 'react';
import { Button } from '@/components/ui/button';
import { AnswerVerdict } from '@/components/practice/answer-verdict';
import { useAttempt, type SubmitAttempt } from '@/lib/practice/use-attempt';
import type { ExerciseAttemptData } from '@/types/api.generated';
import { ORDERING_BLANK_ID, type OrderingExerciseRead } from './types';

interface Props {
  exercise: OrderingExerciseRead;
  submit: SubmitAttempt;
  onChecked: (attempt: ExerciseAttemptData) => void;
}

const tileClass =
  'rounded-xl border-2 px-3 py-2 font-jp text-base sm:text-lg font-bold transition-all active:translate-y-px';

/** The server sends the tiles already shuffled, so the tray keeps their order. */
export function OrderingView({ exercise, submit, onChecked }: Props) {
  const [placed, setPlaced] = useState<number[]>([]); // tile indices, in the order tapped
  const { attempt, checked, submitting, error, check: send } = useAttempt(submit, onChecked);
  const verdict = attempt?.results[0];
  const result = verdict?.correct ?? false;

  const sentence = placed.map((index) => exercise.tiles[index]).join('');
  const complete = placed.length === exercise.tiles.length;

  const place = (index: number) => {
    if (!checked) setPlaced((prev) => [...prev, index]);
  };
  const remove = (position: number) => {
    if (!checked) setPlaced((prev) => prev.filter((_, i) => i !== position));
  };

  const check = () => {
    if (checked || !complete) return;
    void send([{ blankId: ORDERING_BLANK_ID, text: sentence }]);
  };

  return (
    <div className="space-y-6">
      <span className="text-[10px] font-black uppercase tracking-widest text-primary/60">
        Tap the tiles in order. Tap a placed tile to remove it.
      </span>

      {/* Answer row */}
      <div
        className={`min-h-20 rounded-2xl border-2 p-3 flex flex-wrap items-center gap-2 transition-colors ${
          !checked
            ? 'border-dashed border-primary/30 bg-secondary/20'
            : result
              ? 'border-emerald-300 bg-emerald-50'
              : 'border-red-300 bg-red-50'
        }`}
      >
        {placed.length === 0 && <span className="text-xs text-muted-foreground px-1">Your sentence appears here</span>}
        {placed.map((tileIndex, position) => (
          <button
            key={`${tileIndex}-${position}`}
            onClick={() => remove(position)}
            disabled={checked}
            className={`${tileClass} border-primary/20 bg-white text-primary shadow-xs hover:border-red-300 disabled:hover:border-primary/20`}
            aria-label={`Remove ${exercise.tiles[tileIndex]}`}
          >
            {exercise.tiles[tileIndex]}
          </button>
        ))}
      </div>

      {/* Tray */}
      <div className="flex flex-wrap gap-2 justify-center">
        {exercise.tiles.map((tile, tileIndex) => {
          const used = placed.includes(tileIndex);
          return (
            <button
              key={tileIndex}
              onClick={() => place(tileIndex)}
              disabled={used || checked || submitting}
              className={`${tileClass} ${
                used
                  ? 'border-dashed border-gray-200 bg-gray-50 text-transparent'
                  : 'border-primary/30 bg-white text-primary shadow-sm hover:border-primary hover:bg-secondary/40'
              }`}
            >
              {tile}
            </button>
          );
        })}
      </div>

      {checked ? (
        <div className="space-y-2 border-t pt-4">
          <AnswerVerdict correct={result} answer={verdict?.answer ?? ''} explanation={verdict?.explanation} />
          {exercise.translation && <p className="text-xs text-muted-foreground italic">{exercise.translation}</p>}
        </div>
      ) : (
        <div className="flex gap-3">
          <Button
            variant="outline"
            onClick={() => setPlaced([])}
            disabled={placed.length === 0}
            className="h-12 border-2 font-bold uppercase text-[10px] tracking-widest rounded-xl"
          >
            Clear
          </Button>
          <Button
            onClick={check}
            disabled={!complete || submitting}
            className="flex-1 h-12 bg-primary hover:bg-primary/95 font-bold uppercase text-[10px] tracking-widest rounded-xl"
          >
            {submitting ? 'Checking…' : complete ? 'Check' : `Place all ${exercise.tiles.length} tiles`}
          </Button>
        </div>
      )}
      {error && <p className="text-xs font-bold text-red-600">{error}</p>}
    </div>
  );
}
