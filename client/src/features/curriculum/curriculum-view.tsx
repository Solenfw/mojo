'use client';

import { useState, type ComponentType } from 'react';
import { useRouter } from 'next/navigation';
import { motion } from 'motion/react';
import { Book, Headphones, Library, Lock, Mic, PenTool, RotateCcw } from 'lucide-react';
import { Button } from '@/components/ui/button';
import type { LevelProgressRead, SkillCompletionRead } from '@/types/api.generated';
import { skillHref, useLevelProgress } from './use-level';

type Skill = SkillCompletionRead['skill'];

const SKILLS: Record<Skill, { label: string; path: string; icon: ComponentType<{ className?: string }> }> = {
  vocab: { label: 'Vocabulary', path: '/dashboard/vocabulary', icon: Library },
  reading: { label: 'Reading', path: '/dashboard/reading', icon: Book },
  speaking: { label: 'Speaking', path: '/dashboard/speaking', icon: Mic },
  writing: { label: 'Writing', path: '/dashboard/writing', icon: PenTool },
  listening: { label: 'Listening', path: '/dashboard/listening', icon: Headphones },
};

// Pentagon geometry, in percent of the square board: first vertex at the top, then clockwise.
const RADIUS = 38;
const vertex = (index: number, radius = RADIUS) => {
  const angle = (-90 + index * 72) * (Math.PI / 180);
  return { x: 50 + radius * Math.cos(angle), y: 50 + radius * Math.sin(angle) };
};
const points = (radii: number[]) =>
  radii.map((radius, index) => vertex(index, radius)).map(({ x, y }) => `${x},${y}`).join(' ');

/** Stronger, wider glow as the skill fills up; green once complete. */
const glow = (percent: number) => {
  const color = percent >= 100 ? '16, 185, 129' : '0, 35, 111';
  const alpha = 0.12 + (percent / 100) * 0.5;
  return `0 0 ${6 + percent * 0.3}px ${percent * 0.06}px rgba(${color}, ${alpha})`;
};

const SkillNode = ({
  skill,
  index,
  locked,
  onOpen,
}: {
  skill: SkillCompletionRead;
  index: number;
  locked: boolean;
  onOpen: () => void;
}) => {
  const { label, icon: Icon } = SKILLS[skill.skill];
  const { x, y } = vertex(index);
  const complete = skill.percent >= 100;
  const circumference = 2 * Math.PI * 45;

  return (
    <motion.button
      initial={{ opacity: 0, scale: 0.8 }}
      animate={{ opacity: 1, scale: 1 }}
      transition={{ delay: 0.05 * index }}
      onClick={onOpen}
      disabled={locked}
      aria-label={`${label}: ${skill.percent}%${locked ? ', locked' : ''}`}
      className="absolute -translate-x-1/2 -translate-y-1/2 flex flex-col items-center gap-1.5 group disabled:cursor-not-allowed"
      style={{ left: `${x}%`, top: `${y}%` }}
    >
      <span
        className={`relative w-16 h-16 sm:w-20 sm:h-20 rounded-full bg-card flex items-center justify-center transition-transform group-enabled:group-hover:scale-105 ${
          locked ? 'opacity-50' : ''
        }`}
        style={{ boxShadow: locked ? undefined : glow(skill.percent) }}
      >
        <svg viewBox="0 0 100 100" className="absolute inset-0 -rotate-90" aria-hidden>
          <circle cx="50" cy="50" r="45" fill="none" strokeWidth="6" className="stroke-gray-100" />
          <circle
            cx="50"
            cy="50"
            r="45"
            fill="none"
            strokeWidth="6"
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={circumference * (1 - skill.percent / 100)}
            className={`transition-[stroke-dashoffset] duration-700 ${complete ? 'stroke-emerald-500' : 'stroke-primary'}`}
          />
        </svg>
        <Icon className={`w-6 h-6 sm:w-7 sm:h-7 ${complete ? 'text-emerald-600' : 'text-primary'}`} />
      </span>
      <span className="text-center leading-tight">
        <span className="block text-[11px] sm:text-xs font-black text-primary">{label}</span>
        <span className={`block text-xs sm:text-sm font-black ${complete ? 'text-emerald-600' : 'text-accent'}`}>
          {skill.total === 0 ? '—' : `${skill.percent}%`}
        </span>
      </span>
    </motion.button>
  );
};

const LevelTabs = ({
  levels,
  selected,
  onSelect,
}: {
  levels: LevelProgressRead[];
  selected: LevelProgressRead;
  onSelect: (level: LevelProgressRead) => void;
}) => (
  <div className="flex flex-wrap justify-center gap-2" role="tablist" aria-label="Levels">
    {levels.map((level) => (
      <button
        key={level.id}
        role="tab"
        aria-selected={level.id === selected.id}
        onClick={() => onSelect(level)}
        className={`inline-flex items-center gap-1.5 rounded-full px-4 py-1.5 text-xs font-black transition-all ${
          level.id === selected.id
            ? 'bg-primary text-white shadow-md'
            : level.unlocked
              ? 'bg-secondary text-primary hover:bg-secondary/70'
              : 'bg-gray-100 text-gray-400'
        }`}
      >
        {!level.unlocked && <Lock className="w-3 h-3" />}
        {level.name}
        {level.current && <span className="w-1.5 h-1.5 rounded-full bg-accent" aria-label="current level" />}
      </button>
    ))}
  </div>
);

export function CurriculumView() {
  const router = useRouter();
  const { level: activeLevel, levels, loading, error, reload } = useLevelProgress();
  const [selectedId, setSelectedId] = useState<number | null>(null);

  if (loading) {
    return <p className="flex h-[60vh] items-center justify-center font-bold text-muted-foreground animate-pulse">Loading your path...</p>;
  }
  if (error || !activeLevel) {
    return (
      <div className="flex flex-col h-[60vh] items-center justify-center gap-4 text-center">
        <p className="font-bold text-destructive">{error ?? 'No levels are set up yet.'}</p>
        <Button variant="outline" onClick={reload} className="gap-2">
          <RotateCcw className="w-4 h-4" /> Retry
        </Button>
      </div>
    );
  }

  const level = levels.find((item) => item.id === selectedId) ?? activeLevel;
  const locked = !level.unlocked;
  const next = levels.find((item) => item.sortOrder > level.sortOrder);
  const radii = level.skills.map((skill) => (RADIUS * skill.percent) / 100);

  return (
    <div className="max-w-3xl mx-auto space-y-8 py-4">
      <div className="text-center space-y-2">
        <h2 className="text-3xl font-black tracking-tight text-primary">Curriculum</h2>
        <p className="text-muted-foreground font-medium">Tap a skill to practise it at this level.</p>
      </div>

      <LevelTabs levels={levels} selected={level} onSelect={(item) => setSelectedId(item.id)} />

      <div className="relative w-full max-w-[460px] aspect-square mx-auto">
        <svg viewBox="0 0 100 100" className="absolute inset-0 w-full h-full" aria-hidden>
          <polygon points={points([RADIUS, RADIUS, RADIUS, RADIUS, RADIUS])} className="fill-secondary/40 stroke-primary/15" strokeWidth="0.4" />
          {[0, 1, 2, 3, 4].map((index) => {
            const { x, y } = vertex(index);
            return <line key={index} x1="50" y1="50" x2={x} y2={y} className="stroke-primary/10" strokeWidth="0.4" />;
          })}
          {/* How far each skill is, as a shape: a full pentagon is a complete level. */}
          <motion.polygon
            initial={false}
            animate={{ points: points(radii) }}
            transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
            className={level.percent >= 100 ? 'fill-emerald-400/25 stroke-emerald-500' : 'fill-primary/15 stroke-primary/50'}
            strokeWidth="0.6"
          />
        </svg>

        <div className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 w-24 h-24 sm:w-28 sm:h-28 rounded-full bg-primary text-white flex flex-col items-center justify-center shadow-xl ring-4 ring-white">
          {locked ? <Lock className="w-5 h-5 opacity-70" /> : null}
          <span className="text-2xl sm:text-3xl font-black leading-none">{level.name}</span>
          <span className="text-xs font-bold opacity-80">{level.percent}%</span>
        </div>

        {level.skills.map((skill, index) => (
          <SkillNode
            key={skill.skill}
            skill={skill}
            index={index}
            locked={locked}
            onOpen={() => router.push(skillHref(SKILLS[skill.skill].path, level))}
          />
        ))}
      </div>

      <p className="text-center text-sm text-muted-foreground font-medium max-w-md mx-auto">
        {locked
          ? `Complete every skill at the level before ${level.name} to unlock it.`
          : !next
            ? `${level.name} is the highest level.`
            : level.percent >= 100 || next.unlocked
              ? `${next.name} is unlocked.`
              : `Bring all five skills to 100% to unlock ${next.name}.`}
        {!locked && level.skills.some((skill) => skill.total === 0) && (
          <span className="block mt-1 text-xs">Skills marked — have no lessons at this level yet.</span>
        )}
      </p>
    </div>
  );
}
