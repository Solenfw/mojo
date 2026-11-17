import type { ComponentType } from 'react';
import { Inbox, RotateCcw } from 'lucide-react';
import { Button } from '@/components/ui/button';

export const LoadingState = ({ label }: { label: string }) => (
  <div className="flex h-[60vh] items-center justify-center">
    <p className="text-muted-foreground font-bold animate-pulse">{label}</p>
  </div>
);

export const EmptyState = ({
  title,
  body,
  icon: Icon = Inbox,
}: {
  title: string;
  body: string;
  icon?: ComponentType<{ className?: string }>;
}) => (
  <div className="rounded-3xl border border-dashed border-gray-200 bg-white p-10 text-center space-y-2">
    <Icon className="w-8 h-8 text-primary/30 mx-auto" />
    <p className="text-sm font-bold text-primary">{title}</p>
    <p className="text-xs text-muted-foreground max-w-sm mx-auto">{body}</p>
  </div>
);

export const ErrorState = ({ message, onRetry }: { message: string; onRetry?: () => void }) => (
  <div className="rounded-3xl border border-red-100 bg-red-50 p-6 text-center space-y-3">
    <p className="text-xs font-bold text-destructive">{message}</p>
    {onRetry && (
      <Button
        variant="outline"
        onClick={onRetry}
        className="gap-2 text-[10px] font-bold uppercase tracking-widest rounded-xl"
      >
        <RotateCcw className="w-3.5 h-3.5" /> Try again
      </Button>
    )}
  </div>
);
