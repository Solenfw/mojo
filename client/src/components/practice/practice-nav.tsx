import type { ComponentType, ReactNode } from 'react';
import { CheckCircle2, ChevronLeft, ChevronRight } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent } from '@/components/ui/card';

type Icon = ComponentType<{ className?: string }>;

/** Top-of-skill header: title on the left, a way back on the right (stacks on phones). */
export const PageHeader = ({
  title,
  subtitle,
  onBack,
  backLabel = 'Back to Dashboard',
}: {
  title: string;
  subtitle: string;
  onBack: () => void;
  backLabel?: string;
}) => (
  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
    <div>
      <h2 className="text-3xl font-black text-primary tracking-tight">{title}</h2>
      <p className="text-muted-foreground font-medium">{subtitle}</p>
    </div>
    <Button variant="ghost" className="gap-2 text-muted-foreground hover:text-primary self-start" onClick={onBack}>
      <ChevronLeft className="w-4 h-4" /> {backLabel}
    </Button>
  </div>
);

/** Small "← Back" link for the screens below the top level. */
export const BackLink = ({ label, onClick }: { label: string; onClick: () => void }) => (
  <Button
    variant="ghost"
    size="sm"
    onClick={onClick}
    className="text-xs font-bold uppercase tracking-widest text-muted-foreground hover:text-primary"
  >
    ← {label}
  </Button>
);

export const CategoryCard = ({
  icon: Icon,
  title,
  description,
  badge,
  footer,
  onClick,
}: {
  icon: Icon;
  title: string;
  description: string;
  badge?: string;
  footer: string;
  onClick: () => void;
}) => (
  <Card
    onClick={onClick}
    className="hover:shadow-xl hover:border-primary/40 transition-all duration-300 group cursor-pointer border-gray-100 rounded-3xl bg-white"
  >
    <CardContent className="p-6 flex flex-col justify-between gap-6 min-h-56">
      <div className="flex justify-between items-start">
        <div className="p-3 bg-secondary rounded-2xl group-hover:bg-primary transition-colors duration-300">
          <Icon className="w-6 h-6 text-primary group-hover:text-white" />
        </div>
        {badge && (
          <Badge className="bg-primary text-white border-none font-bold uppercase tracking-wider text-[9px]">{badge}</Badge>
        )}
      </div>
      <div className="space-y-1">
        <h3 className="text-xl font-bold text-primary group-hover:text-accent transition-colors">{title}</h3>
        <p className="text-xs text-muted-foreground leading-relaxed">{description}</p>
      </div>
      <div className="flex items-center justify-between border-t pt-4">
        <span className="text-xs font-bold text-muted-foreground">{footer}</span>
        <span className="text-xs font-bold text-primary flex items-center gap-1 group-hover:translate-x-0.5 transition-transform">
          Open <ChevronRight className="w-4 h-4" />
        </span>
      </div>
    </CardContent>
  </Card>
);

/** One curriculum lesson. Disabled (shown as "Coming soon") when it has nothing to practice yet. */
export const SectionCard = ({
  icon: Icon,
  eyebrow,
  title,
  meta,
  done,
  total,
  onClick,
}: {
  icon: Icon;
  eyebrow: string;
  title: string;
  meta: string;
  done: number;
  total: number;
  onClick: () => void;
}) => {
  const disabled = total === 0;
  return (
    <Card
      onClick={disabled ? undefined : onClick}
      aria-disabled={disabled}
      className={`transition-all duration-300 group border-gray-100 rounded-3xl bg-white ${
        disabled ? 'opacity-60' : 'hover:shadow-xl hover:border-primary/40 cursor-pointer'
      }`}
    >
      <CardContent className="p-6 flex flex-col justify-between gap-6 min-h-52">
        <div className="flex justify-between items-start">
          <div className="p-3 bg-white rounded-2xl border shadow-sm group-hover:bg-primary transition-colors duration-300">
            <Icon className={`w-6 h-6 text-primary ${disabled ? '' : 'group-hover:text-white'}`} />
          </div>
          <Badge
            className={`${
              disabled ? 'bg-gray-200 text-gray-600' : done === total ? 'bg-emerald-500 text-white' : 'bg-primary text-white'
            } border-none font-bold uppercase tracking-wider text-[9px]`}
          >
            {disabled ? 'Coming soon' : `${done}/${total} done`}
          </Badge>
        </div>
        <div className="space-y-1">
          <span className="text-[10px] font-black uppercase tracking-widest text-primary/50">{eyebrow}</span>
          <h3 className={`text-xl font-bold text-primary transition-colors ${disabled ? '' : 'group-hover:text-accent'}`}>
            {title}
          </h3>
        </div>
        <div className="flex items-center justify-between border-t pt-4">
          <span className="text-xs font-bold text-muted-foreground">{meta}</span>
          {!disabled && (
            <span className="text-xs font-bold text-primary flex items-center gap-1 group-hover:translate-x-0.5 transition-transform">
              Open <ChevronRight className="w-4 h-4" />
            </span>
          )}
        </div>
      </CardContent>
    </Card>
  );
};

export const ExerciseCard = ({
  icon: Icon,
  title,
  meta,
  result,
  onClick,
}: {
  icon: Icon;
  title: string;
  meta: ReactNode;
  /** Last result, when the exercise has been checked this session. */
  result?: { correct: number; total: number } | { label: string };
  onClick: () => void;
}) => (
  <Card
    onClick={onClick}
    className="hover:shadow-lg hover:border-primary/40 transition-all group cursor-pointer border-gray-100 rounded-3xl"
  >
    <CardContent className="p-5 flex items-center gap-4">
      <div className="p-3 bg-secondary rounded-2xl group-hover:bg-primary transition-colors shrink-0">
        <Icon className="w-5 h-5 text-primary group-hover:text-white" />
      </div>
      <div className="flex-1 min-w-0 space-y-1">
        <h3 className="font-bold text-primary truncate group-hover:text-accent transition-colors">{title}</h3>
        <div className="text-[11px] font-bold text-muted-foreground flex items-center gap-1.5">{meta}</div>
      </div>
      {result ? (
        <Badge className="bg-emerald-50 text-emerald-600 border-none font-black text-[10px] gap-1">
          <CheckCircle2 className="w-3 h-3" /> {'label' in result ? result.label : `${result.correct}/${result.total}`}
        </Badge>
      ) : (
        <ChevronRight className="w-4 h-4 text-primary shrink-0" />
      )}
    </CardContent>
  </Card>
);
