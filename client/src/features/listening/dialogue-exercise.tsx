import { useEffect, useMemo, useRef, useState } from 'react';
import { motion } from 'motion/react';
import { Headphones, Pause, Play, RotateCcw, Volume2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Progress } from '@/components/ui/progress';
import { AnswerVerdict } from '@/components/practice/answer-verdict';
import { BlankInput } from '@/components/practice/blank-input';
import { ClozeText } from '@/components/practice/cloze-text';
import { ScoreCard } from '@/components/practice/score-card';
import { blanksIn, correctCount, resultsById, toSubmission } from '@/lib/practice/answers';
import { useAttempt, type SubmitAttempt } from '@/lib/practice/use-attempt';
import type { BlankRead, ExerciseAttemptData } from '@/types/api.generated';
import { MediaErrorCard, formatTime } from './exercise-parts';
import type { DialogueExerciseRead } from './types';

interface Props {
  exercise: DialogueExerciseRead;
  best: number;
  submit: SubmitAttempt;
  onGraded: (attempt: ExerciseAttemptData) => void;
  onNext?: () => void;
  onBack: () => void;
}

const blanksOf = (exercise: DialogueExerciseRead) => exercise.lines.map((line) => blanksIn(line.segments));

export function DialogueExerciseView({ exercise, best, submit, onGraded, onNext, onBack }: Props) {
  const lineBlanks = useMemo(() => blanksOf(exercise), [exercise]);
  const allBlanks = useMemo(() => lineBlanks.flat(), [lineBlanks]);
  const duration = Math.max(0, ...exercise.lines.map((line) => line.end));

  const audioRef = useRef<HTMLAudioElement>(null);
  const frameRef = useRef<number | null>(null);
  const lastTimeRef = useRef(0);
  const autoPausedRef = useRef(new Set<number>()); // lines already paused after in this playthrough
  const checkedRef = useRef(false);
  const lineRefs = useRef<(HTMLDivElement | null)[]>([]);
  const inputRefs = useRef(new Map<string, HTMLInputElement>());

  const [answers, setAnswers] = useState<Record<string, string>>({});
  const { attempt, checked, submitting, error, check, reset } = useAttempt(submit, onGraded);
  const [isPlaying, setIsPlaying] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [currentLine, setCurrentLine] = useState(-1);
  const [pausedLine, setPausedLine] = useState<number | null>(null);
  const [mediaError, setMediaError] = useState(false);
  const [mediaKey, setMediaKey] = useState(0);

  const results = useMemo(() => resultsById(attempt?.results), [attempt]);
  const correct = attempt ? correctCount(attempt.results) : 0;

  const stopTicking = () => {
    if (frameRef.current !== null) cancelAnimationFrame(frameRef.current);
    frameRef.current = null;
  };

  // Polls the playhead every frame while playing: timeupdate fires only ~4×/s,
  // too coarse to stop right at the end of a line.
  const tick = () => {
    const audio = audioRef.current;
    if (!audio) return;
    const now = audio.currentTime;
    const previous = lastTimeRef.current;
    lastTimeRef.current = now;

    if (!checkedRef.current) {
      const crossed = exercise.lines.findIndex(
        (line, index) =>
          lineBlanks[index].length > 0 &&
          !autoPausedRef.current.has(index) &&
          previous < line.end &&
          now >= line.end,
      );
      if (crossed !== -1) {
        autoPausedRef.current.add(crossed);
        audio.pause();
        setPausedLine(crossed);
        setCurrentLine(crossed);
        setElapsed(now);
        return;
      }
    }

    setElapsed(now);
    setCurrentLine(exercise.lines.findIndex((line) => now >= line.start && now < line.end));
    frameRef.current = requestAnimationFrame(tick);
  };

  useEffect(() => stopTicking, []);

  // Keep the highlighted line in view, and put the cursor in the blank the learner should fill.
  useEffect(() => {
    if (currentLine >= 0) lineRefs.current[currentLine]?.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  }, [currentLine]);

  useEffect(() => {
    if (pausedLine === null) return;
    const firstBlank = lineBlanks[pausedLine][0];
    if (firstBlank) inputRefs.current.get(firstBlank.id)?.focus();
  }, [pausedLine, lineBlanks]);

  const play = () => {
    const audio = audioRef.current;
    if (!audio) return;
    if (audio.ended) {
      audio.currentTime = 0;
      lastTimeRef.current = 0;
      autoPausedRef.current.clear();
    }
    void audio.play().catch((err) => console.error('Audio playback failed', err));
  };

  const togglePlay = () => {
    if (audioRef.current && !audioRef.current.paused) audioRef.current.pause();
    else play();
  };

  const replayLine = (index: number) => {
    const audio = audioRef.current;
    if (!audio) return;
    autoPausedRef.current.delete(index); // pause again at the end of this line
    audio.currentTime = exercise.lines[index].start;
    lastTimeRef.current = audio.currentTime;
    setCurrentLine(index);
    void audio.play().catch((err) => console.error('Audio playback failed', err));
  };

  // Locks auto-pause while checking, so playback can't stop mid-request.
  const handleSubmit = () => {
    if (checked || submitting) return;
    checkedRef.current = true;
    setPausedLine(null);
    audioRef.current?.pause();
    void check(toSubmission(allBlanks, answers)).then((graded) => {
      if (!graded) checkedRef.current = false; // the request failed: keep practising
    });
  };

  const handleRetry = () => {
    checkedRef.current = false;
    autoPausedRef.current.clear();
    lastTimeRef.current = 0;
    const audio = audioRef.current;
    if (audio) {
      audio.pause();
      audio.currentTime = 0;
    }
    setAnswers({});
    reset();
    setPausedLine(null);
    setCurrentLine(-1);
    setElapsed(0);
  };

  const handleMediaRetry = () => {
    stopTicking();
    setMediaError(false);
    setIsPlaying(false);
    setMediaKey((key) => key + 1); // remounts the <audio>, which requests the file again
  };

  const renderBlank = (blank: BlankRead) => (
    <BlankInput
      blank={blank}
      value={answers[blank.id] ?? ''}
      onChange={(value) => setAnswers((prev) => ({ ...prev, [blank.id]: value }))}
      state={!checked ? 'idle' : results[blank.id]?.correct ? 'right' : 'wrong'}
      disabled={checked || submitting}
      inputRef={(node) => {
        if (node) inputRefs.current.set(blank.id, node);
        else inputRefs.current.delete(blank.id);
      }}
    />
  );

  return (
    <div className="space-y-6">
      {/* Player */}
      {mediaError ? (
        <MediaErrorCard kind="audio" onRetry={handleMediaRetry} />
      ) : (
        <div className="bg-white rounded-3xl border p-4 sm:p-5 flex items-center gap-3 sticky top-0 z-[1] shadow-sm">
          <audio
            key={mediaKey}
            ref={audioRef}
            src={exercise.audioUrl}
            preload="metadata"
            onPlay={() => {
              setIsPlaying(true);
              setPausedLine(null);
              stopTicking();
              lastTimeRef.current = audioRef.current?.currentTime ?? 0;
              frameRef.current = requestAnimationFrame(tick);
            }}
            onPause={() => {
              setIsPlaying(false);
              stopTicking();
            }}
            onEnded={() => {
              setIsPlaying(false);
              stopTicking();
              setCurrentLine(-1);
            }}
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
              <span>{formatTime(duration)}</span>
            </div>
          </div>
          <Badge className="hidden sm:inline-flex bg-secondary text-primary border-none font-bold text-[9px] uppercase">
            <Headphones className="w-3 h-3 mr-1" /> Dialogue
          </Badge>
        </div>
      )}

      {/* Auto-pause prompt */}
      {pausedLine !== null && !checked && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          className="rounded-2xl border border-accent/30 bg-accent/5 p-4 flex flex-col sm:flex-row sm:items-center gap-3"
        >
          <p className="flex-1 text-xs font-bold text-primary">
            Paused after line {pausedLine + 1}. Fill in the blank, then resume.
          </p>
          <div className="flex gap-2">
            <Button
              variant="outline"
              onClick={() => replayLine(pausedLine)}
              className="gap-2 font-bold text-[10px] uppercase tracking-widest rounded-xl"
            >
              <RotateCcw className="w-3.5 h-3.5" /> Replay line
            </Button>
            <Button
              onClick={play}
              className="gap-2 bg-primary font-bold text-[10px] uppercase tracking-widest rounded-xl"
            >
              <Play className="w-3.5 h-3.5" /> Resume
            </Button>
          </div>
        </motion.div>
      )}

      {/* Transcript */}
      <div className="bg-white rounded-3xl border p-3 sm:p-4 space-y-1">
        {exercise.lines.map((line, index) => {
          const active = index === currentLine;
          return (
            <div
              key={line.id}
              ref={(node) => {
                lineRefs.current[index] = node;
              }}
              className={`group flex gap-3 rounded-2xl p-3 sm:p-4 transition-colors ${
                active ? 'bg-secondary/60 ring-1 ring-primary/20' : 'hover:bg-gray-50'
              }`}
            >
              <span
                className={`w-12 shrink-0 pt-1 text-[10px] font-black uppercase tracking-widest font-jp ${
                  active ? 'text-accent' : 'text-primary/50'
                }`}
              >
                {line.speaker}
              </span>
              <div className="flex-1 min-w-0 space-y-2">
                <ClozeText segments={line.segments} renderBlank={renderBlank} />
                {checked && (
                  <div className="space-y-1">
                    {lineBlanks[index].map((blank) => (
                      <div key={blank.id}>
                        <AnswerVerdict
                          correct={results[blank.id]?.correct ?? false}
                          answer={results[blank.id]?.answer ?? ''}
                          explanation={results[blank.id]?.explanation}
                        />
                      </div>
                    ))}
                    {line.translation && <p className="text-xs text-muted-foreground">{line.translation}</p>}
                  </div>
                )}
              </div>
              <button
                onClick={() => replayLine(index)}
                disabled={mediaError}
                className="self-start p-2 rounded-full text-primary/40 hover:text-primary hover:bg-gray-100 transition-colors disabled:opacity-30"
                aria-label={`Replay line ${index + 1}`}
              >
                <Volume2 className="w-4 h-4" />
              </button>
            </div>
          );
        })}
      </div>

      {checked ? (
        <ScoreCard
          correct={correct}
          total={allBlanks.length}
          best={best}
          passed={attempt?.passed}
          xpEarned={attempt?.xpEarned}
          onRetry={handleRetry}
          onNext={onNext}
          onBack={onBack}
        />
      ) : (
        <div className="space-y-2">
          {error && <p className="text-xs font-bold text-red-600">{error}</p>}
          <Button
            onClick={handleSubmit}
            disabled={submitting}
            className="w-full h-12 bg-primary hover:bg-primary/95 font-bold uppercase text-[10px] tracking-widest rounded-xl"
          >
            {submitting ? 'Checking…' : `Check answers (${allBlanks.length} blanks)`}
          </Button>
        </div>
      )}
    </div>
  );
}
