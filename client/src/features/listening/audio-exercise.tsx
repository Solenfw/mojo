import { useMemo, useRef, useState } from 'react';
import { CheckCircle2, Download, Headphones, Pause, Play, RotateCcw, XCircle } from 'lucide-react';
import { Button, buttonVariants } from '@/components/ui/button';
import { Progress } from '@/components/ui/progress';
import { AnswerVerdict } from '@/components/practice/answer-verdict';
import { BlankInput } from '@/components/practice/blank-input';
import { ClozeText } from '@/components/practice/cloze-text';
import { ScoreCard } from '@/components/practice/score-card';
import { blanksIn, resultsById, toSubmission } from '@/lib/practice/answers';
import { cn } from '@/lib/utils';
import type { BlankRead } from '@/types/api.generated';
import { submitListeningAttempt } from './api';
import { MediaErrorCard, formatTime } from './exercise-parts';
import type { ListeningAttemptData, ListeningExerciseRead } from './types';

interface Props {
  exercise: ListeningExerciseRead;
  /** Best number of correct items this session. */
  best: number;
  onGraded: (attempt: ListeningAttemptData, correct: number, total: number) => void;
  onNext?: () => void;
  onBack: () => void;
}

/** One recording: multiple-choice questions and a fill-in form, checked together on the server. */
export function AudioExerciseView({ exercise, best, onGraded, onNext, onBack }: Props) {
  const blanks = useMemo(() => exercise.fillIn.lines.flatMap((line) => blanksIn(line)), [exercise]);
  const total = exercise.questions.length + blanks.length;

  const audioRef = useRef<HTMLAudioElement>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [duration, setDuration] = useState(0);
  const [mediaError, setMediaError] = useState(false);
  const [mediaKey, setMediaKey] = useState(0);

  const [choices, setChoices] = useState<Record<string, number>>({});
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [attempt, setAttempt] = useState<ListeningAttemptData | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const checked = attempt !== null;

  const questionResults = useMemo(
    () => Object.fromEntries((attempt?.questionResults ?? []).map((result) => [result.questionId, result])),
    [attempt],
  );
  const blankResults = useMemo(() => resultsById(attempt?.blankResults), [attempt]);
  const correct = attempt
    ? attempt.questionResults.filter((result) => result.correct).length +
      attempt.blankResults.filter((result) => result.correct).length
    : 0;

  const togglePlay = () => {
    const audio = audioRef.current;
    if (!audio) return;
    if (!audio.paused) {
      audio.pause();
      return;
    }
    void audio.play().catch((err) => console.error('Audio playback failed', err));
  };

  const restart = () => {
    const audio = audioRef.current;
    if (!audio) return;
    audio.currentTime = 0;
    setElapsed(0);
    void audio.play().catch((err) => console.error('Audio playback failed', err));
  };

  const handleMediaRetry = () => {
    setMediaError(false);
    setIsPlaying(false);
    setMediaKey((key) => key + 1); // remounts the <audio>, which requests the file again
  };

  const handleSubmit = async () => {
    if (checked || submitting) return;
    setSubmitting(true);
    setError(null);
    try {
      const graded = await submitListeningAttempt(
        exercise.id,
        Object.entries(choices).map(([questionId, option]) => ({ questionId, option })),
        toSubmission(blanks, answers),
      );
      audioRef.current?.pause();
      setAttempt(graded);
      onGraded(
        graded,
        graded.questionResults.filter((result) => result.correct).length +
          graded.blankResults.filter((result) => result.correct).length,
        total,
      );
    } catch (err) {
      console.error('Failed to check answers', err);
      setError(err instanceof Error ? err.message : 'Unable to check your answers.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleRetry = () => {
    setChoices({});
    setAnswers({});
    setAttempt(null);
    setError(null);
  };

  const renderBlank = (blank: BlankRead) => (
    <BlankInput
      blank={blank}
      value={answers[blank.id] ?? ''}
      onChange={(value) => setAnswers((prev) => ({ ...prev, [blank.id]: value }))}
      state={!checked ? 'idle' : blankResults[blank.id]?.correct ? 'right' : 'wrong'}
      disabled={checked || submitting}
    />
  );

  const optionClass = (questionId: string, index: number) => {
    const selected = choices[questionId] === index;
    if (!checked) {
      return selected ? 'border-primary bg-primary/5 shadow-xs' : 'border-gray-100 hover:border-primary/50';
    }
    if (questionResults[questionId]?.answer === index) return 'border-emerald-400 bg-emerald-50 text-emerald-800';
    return selected ? 'border-red-400 bg-red-50 text-red-800' : 'border-gray-100 opacity-60';
  };

  return (
    <div className="space-y-6">
      {/* Player: replay as often as needed */}
      {mediaError ? (
        <MediaErrorCard onRetry={handleMediaRetry} />
      ) : (
        <div className="bg-white rounded-3xl border p-4 sm:p-5 flex items-center gap-3 sticky top-0 z-[1] shadow-sm">
          <audio
            key={mediaKey}
            ref={audioRef}
            src={exercise.audioUrl}
            preload="metadata"
            onLoadedMetadata={(e) => setDuration(Number.isFinite(e.currentTarget.duration) ? e.currentTarget.duration : 0)}
            onTimeUpdate={(e) => setElapsed(e.currentTarget.currentTime)}
            onPlay={() => setIsPlaying(true)}
            onPause={() => setIsPlaying(false)}
            onEnded={() => setIsPlaying(false)}
            onError={() => setMediaError(true)}
          />
          <Button
            onClick={togglePlay}
            className="w-12 h-12 rounded-full bg-accent hover:bg-accent/90 shadow-lg shadow-accent/25 shrink-0"
            aria-label={isPlaying ? 'Pause' : 'Play'}
          >
            {isPlaying ? <Pause className="w-5 h-5 text-white" /> : <Play className="w-5 h-5 text-white" />}
          </Button>
          <div className="flex-1 space-y-1">
            <Progress value={duration ? Math.min((elapsed / duration) * 100, 100) : 0} className="h-2" />
            <div className="flex justify-between text-[10px] font-mono font-bold text-muted-foreground">
              <span>{formatTime(elapsed)}</span>
              <span>{duration ? formatTime(duration) : '--:--'}</span>
            </div>
          </div>
          <button
            onClick={restart}
            className="p-2 rounded-full text-primary/50 hover:text-primary hover:bg-gray-100 transition-colors"
            aria-label="Play from the start"
          >
            <RotateCcw className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Multiple-choice questions */}
      <section className="bg-white rounded-3xl border p-5 sm:p-6 space-y-8">
        {exercise.questions.map((question, index) => {
          const result = questionResults[question.id];
          return (
            <div key={question.id} className="space-y-3">
              <div className="font-jp font-bold text-gray-800 flex gap-3">
                <span className="w-7 h-7 rounded-full bg-primary/5 text-primary flex items-center justify-center text-xs shrink-0 border border-primary/10">
                  {index + 1}
                </span>
                <span className="pt-0.5 flex-1">{question.question}</span>
                {checked &&
                  (result?.correct ? (
                    <CheckCircle2 className="w-5 h-5 text-emerald-500 shrink-0" />
                  ) : (
                    <XCircle className="w-5 h-5 text-red-500 shrink-0" />
                  ))}
              </div>
              <div className="grid gap-2 sm:pl-10" role="radiogroup" aria-label={`Question ${index + 1}`}>
                {question.options.map((option, optionIndex) => (
                  <button
                    key={optionIndex}
                    role="radio"
                    aria-checked={choices[question.id] === optionIndex}
                    disabled={checked || submitting}
                    onClick={() => setChoices((prev) => ({ ...prev, [question.id]: optionIndex }))}
                    className={`text-left py-3 px-5 rounded-2xl border transition-all font-jp font-medium text-gray-700 ${optionClass(question.id, optionIndex)}`}
                  >
                    {option}
                  </button>
                ))}
              </div>
              {checked && result?.explanation && (
                <p className="sm:pl-10 text-xs text-muted-foreground leading-relaxed">{result.explanation}</p>
              )}
            </div>
          );
        })}
      </section>

      {/* Fill-in form */}
      <section className="bg-white rounded-3xl border p-5 sm:p-6 space-y-4">
        <div className="flex items-center gap-2 text-primary">
          <Headphones className="w-4 h-4" />
          <h3 className="font-black tracking-tight">{exercise.fillIn.instruction ?? 'Fill in the blanks.'}</h3>
        </div>
        <div className="space-y-3">
          {exercise.fillIn.lines.map((line, index) => (
            <div key={index} className="space-y-1">
              <ClozeText segments={line} renderBlank={renderBlank} />
              {checked &&
                blanksIn(line).map((blank) => (
                  <AnswerVerdict
                    key={blank.id}
                    correct={blankResults[blank.id]?.correct ?? false}
                    answer={blankResults[blank.id]?.answer ?? ''}
                    explanation={blankResults[blank.id]?.explanation}
                  />
                ))}
            </div>
          ))}
        </div>
      </section>

      {checked && attempt ? (
        <div className="space-y-4">
          <ScoreCard
            correct={correct}
            total={total}
            best={best}
            passed={attempt.passed}
            xpEarned={attempt.xpEarned}
            onRetry={handleRetry}
            onNext={onNext}
            nextLabel="Next lesson"
            onBack={onBack}
            backLabel="All lessons"
          />
          {attempt.scriptUrl && (
            <a
              href={attempt.scriptUrl}
              target="_blank"
              rel="noopener noreferrer"
              download
              className={cn(
                buttonVariants({ variant: 'outline' }),
                'w-full h-12 gap-2 border-2 font-bold uppercase text-[10px] tracking-widest rounded-xl',
              )}
            >
              <Download className="w-4 h-4" /> Download the script
            </a>
          )}
        </div>
      ) : (
        <div className="space-y-2">
          {error && <p className="text-xs font-bold text-red-600">{error}</p>}
          <Button
            onClick={() => void handleSubmit()}
            disabled={submitting}
            className="w-full h-12 bg-primary hover:bg-primary/95 font-bold uppercase text-[10px] tracking-widest rounded-xl"
          >
            {submitting
              ? 'Checking…'
              : `Check answers (${exercise.questions.length} questions, ${blanks.length} ${blanks.length === 1 ? 'blank' : 'blanks'})`}
          </Button>
        </div>
      )}
    </div>
  );
}
