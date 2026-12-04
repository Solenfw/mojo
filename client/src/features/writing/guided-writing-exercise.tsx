import { Fragment, useState, type ReactNode } from 'react';
import { motion } from 'motion/react';
import { ArrowRight, CheckCircle2, Info, PenLine, Sparkles, XCircle } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { isImeComposing } from '@/lib/practice/ime';
import { reviewWriting } from './practice-api';
import { countSentences } from './sentences';
import type { GuidedWritingExerciseRead, GuidedWritingReviewData, WritingIssue } from './types';

interface Props {
  exercise: GuidedWritingExerciseRead;
  onGraded: () => void;
  onNext?: () => void;
  onBack: () => void;
}

/** The submitted text with each issue marked and numbered to match the list below it. */
const MarkedText = ({ text, errors }: { text: string; errors: WritingIssue[] }) => {
  const parts: ReactNode[] = [];
  let cursor = 0;
  errors.forEach((error, index) => {
    if (error.start < cursor) return; // overlapping marks: keep the first
    parts.push(<Fragment key={`t-${index}`}>{text.slice(cursor, error.start)}</Fragment>);
    parts.push(
      <mark key={`m-${index}`} className="bg-red-100 text-red-800 rounded px-0.5 underline decoration-red-400 decoration-wavy">
        {text.slice(error.start, error.end) || ' '}
        <sup className="ml-0.5 text-[9px] font-black text-red-500">{index + 1}</sup>
      </mark>,
    );
    cursor = error.end;
  });
  parts.push(<Fragment key="rest">{text.slice(cursor)}</Fragment>);
  return <p className="font-jp text-base text-primary leading-loose whitespace-pre-wrap wrap-break-word">{parts}</p>;
};

export function GuidedWritingView({ exercise, onGraded, onNext, onBack }: Props) {
  const [text, setText] = useState('');
  const [feedback, setFeedback] = useState<GuidedWritingReviewData | null>(null);
  const [grading, setGrading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const characters = Array.from(text.replace(/\s/g, '')).length;
  const sentences = countSentences(text);
  const { min, max } = exercise.targetSentences;
  const onTarget = sentences >= min && sentences <= max;

  const submit = async () => {
    if (grading || !text.trim()) return;
    setGrading(true);
    setError(null);
    try {
      setFeedback(await reviewWriting(exercise.id, text));
      onGraded();
    } catch (err) {
      console.error('Failed to review writing', err);
      setError(err instanceof Error ? err.message : 'Unable to review your writing.');
    } finally {
      setGrading(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Prompt */}
      <div className="bg-white rounded-3xl border p-5 sm:p-8 space-y-5">
        <div className="space-y-2">
          <span className="text-[10px] font-black uppercase tracking-widest text-primary/60">Prompt</span>
          <p className="text-xl font-jp font-bold text-primary leading-relaxed">{exercise.prompt}</p>
          {exercise.promptTranslation && <p className="text-xs text-muted-foreground">{exercise.promptTranslation}</p>}
        </div>
        <div className="flex flex-wrap gap-2">
          {exercise.requirements.map((requirement) => (
            <Badge
              key={requirement.id}
              variant="outline"
              className="font-jp text-xs font-bold border-primary/20 text-primary gap-1.5 py-1 px-2.5"
            >
              <span className="text-[9px] font-black uppercase tracking-wider text-primary/50 font-sans">
                {requirement.kind}
              </span>
              {requirement.label}
            </Badge>
          ))}
          <Badge variant="outline" className="text-xs font-bold border-accent/30 text-accent py-1 px-2.5">
            {min}–{max} sentences
          </Badge>
        </div>
      </div>

      {/* Editor */}
      <div className="bg-white rounded-3xl border p-5 sm:p-6 space-y-3">
        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && (e.metaKey || e.ctrlKey) && !isImeComposing(e)) {
              e.preventDefault();
              void submit();
            }
          }}
          disabled={grading}
          rows={7}
          lang="ja"
          spellCheck={false}
          placeholder="ここに書いてください…"
          aria-label="Your writing"
          className="w-full resize-y rounded-2xl border-2 border-dashed border-primary/20 bg-secondary/10 px-4 py-3 font-jp text-base leading-loose outline-none focus:border-primary focus:bg-white transition-colors"
        />
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-3 text-[11px] font-bold text-muted-foreground">
            <span>{characters} characters</span>
            <span className={onTarget ? 'text-emerald-600' : sentences > max ? 'text-amber-600' : ''}>
              {sentences} / {min}–{max} sentences
            </span>
          </div>
          <Button
            onClick={() => void submit()}
            disabled={grading || !text.trim()}
            className="h-11 px-6 bg-primary hover:bg-primary/95 font-bold uppercase text-[10px] tracking-widest rounded-xl gap-2"
          >
            <Sparkles className="w-4 h-4" /> {grading ? 'Reviewing…' : feedback ? 'Review again' : 'Get feedback'}
          </Button>
        </div>
        <p className="text-[10px] text-muted-foreground">
          Ctrl/⌘ + Enter also submits. {grading && 'The AI review takes about ten seconds.'}
        </p>
        {error && <p className="text-xs font-bold text-destructive">{error}</p>}
      </div>

      {/* Feedback */}
      {feedback && !grading && (
        <motion.div
          initial={{ opacity: 0, y: 15 }}
          animate={{ opacity: 1, y: 0 }}
          className="bg-white rounded-3xl border shadow-lg p-5 sm:p-8 space-y-6"
        >
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <h3 className="text-xl font-black text-primary tracking-tight">Feedback</h3>
            {feedback.ai ? (
              <Badge className="bg-primary/5 text-primary border border-primary/10 font-bold uppercase text-[9px] tracking-widest gap-1 self-start">
                <Sparkles className="w-3 h-3" /> AI review
              </Badge>
            ) : (
              <Badge className="bg-amber-50 text-amber-700 border border-amber-200 font-bold uppercase text-[9px] tracking-widest gap-1 self-start">
                <Info className="w-3 h-3" /> AI review unavailable: basic checks only
              </Badge>
            )}
          </div>

          {feedback.comment && (
            <p className="rounded-2xl bg-primary/5 border border-primary/10 p-4 text-sm text-primary leading-relaxed">
              {feedback.comment}
            </p>
          )}

          <div className="space-y-2">
            <span className="text-[10px] font-black uppercase tracking-widest text-primary/60">Requirements</span>
            <ul className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              {feedback.requirements.map((requirement) => (
                <li
                  key={requirement.id}
                  className={`flex items-center gap-2 rounded-xl border px-3 py-2 text-sm font-jp font-bold ${
                    requirement.used
                      ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                      : 'border-red-200 bg-red-50 text-red-700'
                  }`}
                >
                  {requirement.used ? <CheckCircle2 className="w-4 h-4 shrink-0" /> : <XCircle className="w-4 h-4 shrink-0" />}
                  {requirement.label}
                  {!requirement.used && <span className="ml-auto text-[10px] font-sans">not used</span>}
                </li>
              ))}
            </ul>
          </div>

          <div className="space-y-2">
            <span className="text-[10px] font-black uppercase tracking-widest text-primary/60">
              Your text · {feedback.issues.length} {feedback.issues.length === 1 ? 'issue' : 'issues'}
            </span>
            <div className="rounded-2xl bg-secondary/20 border border-primary/5 p-4">
              <MarkedText text={feedback.text} errors={feedback.issues} />
            </div>
            {feedback.issues.length > 0 && (
              <ol className="space-y-1.5">
                {feedback.issues.map((item, index) => (
                  <li key={`${item.start}-${index}`} className="flex gap-2 text-xs">
                    <span className="font-black text-red-500 w-4 shrink-0">{index + 1}</span>
                    <span className="text-gray-700">
                      {item.message}
                      {item.suggestion && (
                        <>
                          {' '}
                          → <span className="font-jp font-bold text-emerald-700">{item.suggestion}</span>
                        </>
                      )}
                    </span>
                  </li>
                ))}
              </ol>
            )}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="rounded-2xl border p-4 space-y-2">
              <span className="text-[10px] font-black uppercase tracking-widest text-emerald-600 flex items-center gap-1">
                <PenLine className="w-3 h-3" /> Corrected
              </span>
              <p className="font-jp text-sm text-primary leading-loose whitespace-pre-wrap">{feedback.corrected}</p>
            </div>
            <div className="rounded-2xl border p-4 space-y-2">
              <span className="text-[10px] font-black uppercase tracking-widest text-accent flex items-center gap-1">
                <Sparkles className="w-3 h-3" /> {feedback.ai ? 'More natural' : 'Model answer'}
              </span>
              <p className="font-jp text-sm text-primary leading-loose whitespace-pre-wrap">{feedback.natural}</p>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {onNext && (
              <Button
                onClick={onNext}
                className="h-12 bg-accent hover:bg-accent/90 font-bold uppercase text-[10px] tracking-widest rounded-xl gap-2"
              >
                Next exercise <ArrowRight className="w-4 h-4" />
              </Button>
            )}
            <Button
              onClick={onBack}
              variant="outline"
              className="h-12 border-2 text-muted-foreground font-bold uppercase text-[10px] tracking-widest rounded-xl hover:bg-gray-50"
            >
              Back to exercises
            </Button>
          </div>
        </motion.div>
      )}
    </div>
  );
}
