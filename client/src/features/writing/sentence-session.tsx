import { useState } from 'react';
import { motion } from 'motion/react';
import { ArrowRight, RotateCcw } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Progress } from '@/components/ui/progress';
import { BackLink } from '@/components/practice/practice-nav';
import { ScoreCard } from '@/components/practice/score-card';
import { correctCount } from '@/lib/practice/answers';
import type { ExerciseAttemptData } from '@/types/api.generated';
import { FillBlankView } from './fill-blank-exercise';
import { OrderingView } from './ordering-exercise';
import { submitWritingAttempt } from './practice-api';
import type { SentenceExercise } from './types';

interface Props {
  title: string;
  exercises: SentenceExercise[];
  onExerciseChecked: (exerciseId: number, attempt: ExerciseAttemptData) => void;
  onExit: () => void;
}

type Result = { correct: number; total: number; xpEarned: number };

/**
 * Runs a section's exercises in order. Each exercise is checked, may be retried, and the section score
 * counts the last check of each exercise.
 */
export function SentenceSession({ title, exercises, onExerciseChecked, onExit }: Props) {
  const [index, setIndex] = useState(0);
  const [attempt, setAttempt] = useState(0); // remounts the exercise on retry
  const [results, setResults] = useState<Record<number, Result>>({});
  const [currentChecked, setCurrentChecked] = useState(false);
  const [finished, setFinished] = useState(false);

  const exercise = exercises[index];
  const isLast = index === exercises.length - 1;
  const totals = Object.values(results).reduce(
    (sum, result) => ({
      correct: sum.correct + result.correct,
      total: sum.total + result.total,
      xpEarned: sum.xpEarned + result.xpEarned,
    }),
    { correct: 0, total: 0, xpEarned: 0 },
  );

  // A retry replaces the exercise's result (the section counts the last check), but XP stays earned.
  const handleChecked = (attempt: ExerciseAttemptData) => {
    setResults((prev) => ({
      ...prev,
      [exercise.id]: {
        correct: correctCount(attempt.results),
        total: attempt.results.length,
        xpEarned: (prev[exercise.id]?.xpEarned ?? 0) + attempt.xpEarned,
      },
    }));
    setCurrentChecked(true);
    onExerciseChecked(exercise.id, attempt);
  };
  const submit = (answers: Parameters<typeof submitWritingAttempt>[1]) => submitWritingAttempt(exercise.id, answers);

  const retryExercise = () => {
    setCurrentChecked(false);
    setAttempt((value) => value + 1);
  };

  const next = () => {
    setCurrentChecked(false);
    setAttempt(0);
    if (isLast) setFinished(true);
    else setIndex((value) => value + 1);
  };

  const restart = () => {
    setIndex(0);
    setAttempt(0);
    setResults({});
    setCurrentChecked(false);
    setFinished(false);
  };

  if (finished) {
    return (
      <div className="max-w-2xl mx-auto space-y-6">
        <BackLink label="Exit session" onClick={onExit} />
        <ScoreCard
          correct={totals.correct}
          total={totals.total}
          xpEarned={totals.xpEarned}
          onRetry={restart}
          onBack={onExit}
          retryLabel="Retry section"
          backLabel="Back to lessons"
        />
      </div>
    );
  }

  return (
    <div className="max-w-2xl mx-auto space-y-6">
      <div className="flex items-center justify-between gap-4">
        <BackLink label="Exit session" onClick={onExit} />
        <span className="text-xs font-mono font-bold text-muted-foreground truncate">
          {title} · {index + 1} of {exercises.length}
        </span>
      </div>
      <Progress value={((index + (currentChecked ? 1 : 0)) / exercises.length) * 100} className="h-2" />

      <motion.div
        key={`${exercise.id}-${attempt}`}
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        className="bg-white rounded-4xl border border-primary/10 shadow-md p-6 sm:p-8 space-y-4"
      >
        <div className="flex items-center justify-between gap-3">
          <h3 className="text-lg font-black text-primary tracking-tight">{exercise.title}</h3>
          <Badge className="bg-secondary text-primary border-none font-bold text-[9px] uppercase shrink-0">
            {exercise.type === 'ordering' ? 'Ordering' : 'Fill in the blank'}
          </Badge>
        </div>
        {exercise.type === 'fill-blank' ? (
          <FillBlankView exercise={exercise} submit={submit} onChecked={handleChecked} />
        ) : (
          <OrderingView exercise={exercise} submit={submit} onChecked={handleChecked} />
        )}
      </motion.div>

      {currentChecked && (
        <div className="grid grid-cols-2 gap-3">
          <Button
            variant="outline"
            onClick={retryExercise}
            className="h-12 border-2 font-bold uppercase text-[10px] tracking-widest rounded-xl gap-2"
          >
            <RotateCcw className="w-4 h-4" /> Retry
          </Button>
          <Button
            onClick={next}
            className="h-12 bg-accent hover:bg-accent/90 font-bold uppercase text-[10px] tracking-widest rounded-xl gap-2"
          >
            {isLast ? 'See score' : 'Next'} <ArrowRight className="w-4 h-4" />
          </Button>
        </div>
      )}
    </div>
  );
}
