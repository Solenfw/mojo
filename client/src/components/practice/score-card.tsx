import { motion } from 'motion/react';
import { ArrowRight, Award, RotateCcw, Zap } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';

interface Props {
  correct: number;
  total: number;
  /** A 0-100 score to show instead of correct/total (e.g. Kaiwa's AI rating); `heading` replaces "x / y correct". */
  percent?: number;
  heading?: string;
  /** Shown as "Best this session" when given. */
  best?: number;
  /** The server's verdict (70% to pass); passing for the first time completes the item. */
  passed?: boolean;
  /** XP the server awarded for this attempt. */
  xpEarned?: number;
  onRetry: () => void;
  onNext?: () => void;
  onBack: () => void;
  retryLabel?: string;
  nextLabel?: string;
  backLabel?: string;
}

export function ScoreCard({
  correct,
  total,
  percent: percentOverride,
  heading,
  best,
  passed,
  xpEarned,
  onRetry,
  onNext,
  onBack,
  retryLabel = 'Retry',
  nextLabel = 'Next exercise',
  backLabel = 'Back to lesson',
}: Props) {
  const percent = percentOverride ?? (total ? Math.round((correct / total) * 100) : 0);
  const perfect = percent === 100;
  const notPassed = passed === false;

  return (
    <motion.div
      initial={{ opacity: 0, y: 15 }}
      animate={{ opacity: 1, y: 0 }}
      className="bg-white rounded-3xl border border-gray-100 shadow-xl p-6 sm:p-8 relative overflow-hidden space-y-6"
    >
      <div className={`absolute top-0 left-0 w-full h-2 bg-linear-to-r ${notPassed ? 'from-amber-400' : 'from-emerald-500'} to-primary`} />

      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="space-y-1">
          <Badge
            className={`${notPassed ? 'bg-amber-50 text-amber-600' : 'bg-emerald-50 text-emerald-600'} border-none font-bold uppercase text-[10px] tracking-widest px-3 py-1`}
          >
            {perfect ? 'Perfect!' : passed === false ? 'Not passed yet' : passed ? 'Passed' : 'Complete'}
          </Badge>
          <h3 className="text-2xl font-black text-primary tracking-tight">{heading ?? `${correct} / ${total} correct`}</h3>
          {passed === false && (
            <p className="text-xs text-muted-foreground font-medium">Get 70% or more to complete it.</p>
          )}
          {best !== undefined && (
            <p className="text-xs text-muted-foreground font-medium">
              Best this session: {best} / {total}
            </p>
          )}
        </div>
        <div className="flex items-center gap-3 p-4 bg-[#f8fafc] rounded-2xl border">
          <div
            className={`w-10 h-10 ${notPassed ? 'bg-amber-500' : 'bg-emerald-500'} rounded-xl flex items-center justify-center text-white shadow-md`}
          >
            <Award className="w-5 h-5" />
          </div>
          <span className={`text-3xl font-black ${notPassed ? 'text-amber-500' : 'text-emerald-500'}`}>{percent}%</span>
          {!!xpEarned && (
            <span className="inline-flex items-center gap-1 text-sm font-black text-orange-500">
              <Zap className="w-4 h-4 fill-orange-500" /> +{xpEarned} XP
            </span>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <Button
          onClick={onRetry}
          className="h-12 bg-primary hover:bg-primary/95 font-bold uppercase text-[10px] tracking-widest rounded-xl gap-2"
        >
          <RotateCcw className="w-4 h-4" /> {retryLabel}
        </Button>
        {onNext && (
          <Button
            onClick={onNext}
            className="h-12 bg-accent hover:bg-accent/90 font-bold uppercase text-[10px] tracking-widest rounded-xl gap-2"
          >
            {nextLabel} <ArrowRight className="w-4 h-4" />
          </Button>
        )}
        <Button
          onClick={onBack}
          variant="outline"
          className="h-12 border-2 text-muted-foreground font-bold uppercase text-[10px] tracking-widest rounded-xl hover:bg-gray-50"
        >
          {backLabel}
        </Button>
      </div>
    </motion.div>
  );
}
