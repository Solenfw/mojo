import { AlertTriangle, RotateCcw } from 'lucide-react';
import { Button } from '@/components/ui/button';

export const formatTime = (seconds: number) => {
  const whole = Math.max(0, Math.floor(seconds));
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, '0')}`;
};

export const MediaErrorCard = ({ kind, onRetry }: { kind: 'video' | 'audio'; onRetry: () => void }) => (
  <div className="rounded-3xl border border-amber-200 bg-amber-50 p-6 flex flex-col sm:flex-row items-start sm:items-center gap-4">
    <div className="p-2 bg-white rounded-xl border border-amber-200 shrink-0">
      <AlertTriangle className="w-5 h-5 text-amber-600" />
    </div>
    <div className="flex-1 space-y-1">
      <p className="text-sm font-bold text-amber-900">This {kind} couldn&apos;t be loaded.</p>
      <p className="text-xs text-amber-800">
        The file may be missing or unsupported. You can still fill in your answers.
      </p>
    </div>
    <Button
      variant="outline"
      onClick={onRetry}
      className="gap-2 border-amber-300 text-amber-900 hover:bg-amber-100 font-bold text-[10px] uppercase tracking-widest rounded-xl"
    >
      <RotateCcw className="w-3.5 h-3.5" /> Retry
    </Button>
  </div>
);
