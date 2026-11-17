import { CheckCircle2, XCircle } from 'lucide-react';

/** "Correct", or the expected answer; plus an optional explanation either way. */
export function AnswerVerdict({
  correct,
  answer,
  explanation,
}: {
  correct: boolean;
  answer: string;
  explanation?: string | null;
}) {
  return (
    <div className="space-y-0.5">
      {correct ? (
        <span className="inline-flex items-center gap-1 text-xs font-bold text-emerald-600">
          <CheckCircle2 className="w-3.5 h-3.5" /> Correct
        </span>
      ) : (
        <span className="inline-flex items-center gap-1 text-xs font-bold text-red-600">
          <XCircle className="w-3.5 h-3.5" /> Answer: <span className="font-jp">{answer}</span>
        </span>
      )}
      {explanation && <p className="text-xs text-muted-foreground leading-relaxed">{explanation}</p>}
    </div>
  );
}
