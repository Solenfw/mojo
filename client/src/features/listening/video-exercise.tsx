import { useRef, useState } from 'react';
import { Pause, Play, RotateCcw, Video } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Progress } from '@/components/ui/progress';
import { AnswerVerdict } from '@/components/practice/answer-verdict';
import { ScoreCard } from '@/components/practice/score-card';
import { submitOnEnter } from '@/lib/practice/ime';
import { useAttempt, type SubmitAttempt } from '@/lib/practice/use-attempt';
import type { ExerciseAttemptData } from '@/types/api.generated';
import { MediaErrorCard, formatTime } from './exercise-parts';
import type { VideoExerciseRead } from './types';

interface Props {
  exercise: VideoExerciseRead;
  best: number;
  submit: SubmitAttempt;
  onGraded: (attempt: ExerciseAttemptData) => void;
  onNext?: () => void;
  onBack: () => void;
}

export function VideoExerciseView({ exercise, best, submit, onGraded, onNext, onBack }: Props) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const [answer, setAnswer] = useState('');
  const [isPlaying, setIsPlaying] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [replays, setReplays] = useState(0);
  const [mediaError, setMediaError] = useState(false);
  const [mediaKey, setMediaKey] = useState(0);

  const { attempt, checked, submitting, error, check, reset } = useAttempt(submit, onGraded);
  const verdict = attempt?.results.find((item) => item.blankId === exercise.target.id);
  const result = verdict?.correct ?? false;
  const clipLength = exercise.clipEnd - exercise.clipStart;

  // The clip is a window into the file: start at clipStart and stop at clipEnd.
  const playFromStart = () => {
    const video = videoRef.current;
    if (!video) return;
    video.currentTime = exercise.clipStart;
    void video.play().catch((err) => console.error('Video playback failed', err));
  };

  const togglePlay = () => {
    const video = videoRef.current;
    if (!video) return;
    if (!video.paused) {
      video.pause();
    } else if (video.currentTime >= exercise.clipEnd || video.currentTime < exercise.clipStart) {
      playFromStart();
    } else {
      void video.play().catch((err) => console.error('Video playback failed', err));
    }
  };

  const handleReplay = () => {
    setReplays((count) => count + 1);
    playFromStart();
  };

  const handleTimeUpdate = () => {
    const video = videoRef.current;
    if (!video) return;
    if (video.currentTime >= exercise.clipEnd) video.pause();
    setElapsed(Math.min(Math.max(video.currentTime - exercise.clipStart, 0), clipLength));
  };

  const handleSubmit = () => {
    if (checked) return;
    void check([{ blankId: exercise.target.id, text: answer }]);
  };

  const handleRetry = () => {
    setAnswer('');
    reset();
    videoRef.current?.pause();
    if (videoRef.current) videoRef.current.currentTime = exercise.clipStart;
    setElapsed(0);
  };

  const handleMediaRetry = () => {
    setMediaError(false);
    setIsPlaying(false);
    setElapsed(0);
    setMediaKey((key) => key + 1); // remounts the <video>, which requests the file again
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
      {/* Player */}
      <div className="lg:col-span-3 space-y-4">
        {mediaError ? (
          <MediaErrorCard kind="video" onRetry={handleMediaRetry} />
        ) : (
          <div className="rounded-3xl overflow-hidden bg-black aspect-video border shadow-sm">
            {/* No <track> and no native controls: the clip plays without captions or a transcript. */}
            <video
              key={mediaKey}
              ref={videoRef}
              src={exercise.videoUrl}
              poster={exercise.posterUrl ?? undefined}
              preload="metadata"
              playsInline
              disablePictureInPicture
              onLoadedMetadata={() => {
                if (videoRef.current) videoRef.current.currentTime = exercise.clipStart;
              }}
              onTimeUpdate={handleTimeUpdate}
              onPlay={() => setIsPlaying(true)}
              onPause={() => setIsPlaying(false)}
              onError={() => setMediaError(true)}
              onClick={togglePlay}
              className="w-full h-full object-contain cursor-pointer"
            />
          </div>
        )}

        <div className="bg-white rounded-3xl border p-4 sm:p-5 space-y-4">
          <div className="flex items-center gap-3">
            <Button
              onClick={togglePlay}
              disabled={mediaError}
              className="w-12 h-12 rounded-full bg-accent hover:bg-accent/90 shadow-lg shadow-accent/25 shrink-0"
              aria-label={isPlaying ? 'Pause' : 'Play'}
            >
              {isPlaying ? <Pause className="w-5 h-5 text-white" /> : <Play className="w-5 h-5 text-white" />}
            </Button>
            <div className="flex-1 space-y-1">
              <Progress value={clipLength ? (elapsed / clipLength) * 100 : 0} className="h-2" />
              <div className="flex justify-between text-[10px] font-mono font-bold text-muted-foreground">
                <span>{formatTime(elapsed)}</span>
                <span>{formatTime(clipLength)}</span>
              </div>
            </div>
            <Button
              variant="ghost"
              onClick={handleReplay}
              disabled={mediaError}
              className="gap-2 text-primary hover:bg-secondary text-[10px] font-bold uppercase tracking-widest"
            >
              <RotateCcw className="w-4 h-4" /> Replay
            </Button>
          </div>
          <p className="text-[10px] font-black text-muted-foreground uppercase tracking-wider text-center">
            Unlimited replays{replays > 0 ? ` · replayed ${replays}×` : ''}
          </p>
        </div>
      </div>

      {/* Context and answer */}
      <div className="lg:col-span-2 space-y-4">
        <div className="bg-white rounded-3xl border p-5 sm:p-6 space-y-4">
          <div className="flex items-center justify-between">
            <span className="text-[10px] font-black uppercase tracking-widest text-primary/60">Fill in the missing sentence</span>
            <Badge className="bg-secondary text-primary border-none font-bold text-[9px] uppercase">
              <Video className="w-3 h-3 mr-1" /> Video
            </Badge>
          </div>

          <div className="space-y-3">
            {exercise.contextBefore.map((line, index) => (
              <p key={`before-${index}`} className="text-sm font-jp text-primary/70 leading-relaxed">
                {line}
              </p>
            ))}

            <div className="space-y-2">
              <textarea
                value={answer}
                onChange={(e) => setAnswer(e.target.value)}
                onKeyDown={submitOnEnter(handleSubmit)}
                disabled={checked || submitting}
                rows={2}
                lang="ja"
                placeholder="Type what you hear…"
                aria-label="Missing sentence"
                className={`w-full resize-none rounded-2xl border-2 px-4 py-3 text-base font-jp outline-none transition-colors ${
                  !checked
                    ? 'border-dashed border-primary/30 bg-secondary/20 focus:border-primary focus:bg-white'
                    : result
                      ? 'border-emerald-300 bg-emerald-50 text-emerald-800'
                      : 'border-red-300 bg-red-50 text-red-800'
                }`}
              />
              {verdict && <AnswerVerdict correct={verdict.correct} answer={verdict.answer} explanation={verdict.explanation} />}
              {checked && exercise.translation && (
                <p className="text-xs text-muted-foreground">{exercise.translation}</p>
              )}
            </div>

            {exercise.contextAfter.map((line, index) => (
              <p key={`after-${index}`} className="text-sm font-jp text-primary/70 leading-relaxed">
                {line}
              </p>
            ))}
          </div>

          {error && <p className="text-xs font-bold text-red-600">{error}</p>}
          {!checked && (
            <Button
              onClick={handleSubmit}
              disabled={submitting}
              className="w-full h-12 bg-primary hover:bg-primary/95 font-bold uppercase text-[10px] tracking-widest rounded-xl"
            >
              {submitting ? 'Checking…' : 'Check answer'}
            </Button>
          )}
        </div>
      </div>

      {checked && (
        <div className="lg:col-span-5">
          <ScoreCard
            correct={result ? 1 : 0}
            total={1}
            best={best}
            passed={attempt?.passed}
            xpEarned={attempt?.xpEarned}
            onRetry={handleRetry}
            onNext={onNext}
            onBack={onBack}
          />
        </div>
      )}
    </div>
  );
}
