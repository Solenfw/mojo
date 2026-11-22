'use client';

import { useState } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import { Headphones } from 'lucide-react';
import { BackLink, ExerciseCard, PageHeader, SectionCard } from '@/components/practice/practice-nav';
import { EmptyState, ErrorState, LoadingState } from '@/components/practice/states';
import { useActiveLevel } from '@/features/curriculum/use-level';
import { usePracticeProgress } from '@/lib/practice/use-practice-progress';
import { AudioExerciseView } from './audio-exercise';
import { useListeningExercise, useListeningSections } from './use-listening';
import type { ListeningExerciseSummary, ListeningSection } from './types';

const fade = {
  initial: { opacity: 0, y: 15 },
  animate: { opacity: 1, y: 0 },
  exit: { opacity: 0, y: -15 },
};

const plural = (count: number, word: string) => `${count} ${count === 1 ? word : `${word}s`}`;

export function Listening({ onBack }: { onBack: () => void }) {
  const { level, loading: levelLoading, error: levelError, reload: reloadLevel } = useActiveLevel();
  const { sections, loading: sectionsLoading, error: sectionsError, reload: reloadSections } = useListeningSections(
    level?.id ?? null,
  );
  const loading = levelLoading || sectionsLoading;
  const error = levelError ?? sectionsError;
  const reload = levelError ? reloadLevel : reloadSections;
  const { progress, recordResult } = usePracticeProgress();
  const [screen, setScreen] = useState<'sections' | 'exercises' | 'exercise'>('sections');
  const [section, setSection] = useState<ListeningSection | null>(null);
  const [exerciseId, setExerciseId] = useState<number | null>(null);
  const { exercise, loading: exerciseLoading, error: exerciseError } = useListeningExercise(exerciseId);

  // Passed before this visit (server) or during it.
  const doneIn = (items: ListeningExerciseSummary[]) =>
    items.filter((item) => item.passed || progress[item.id]?.passed).length;

  const openExercise = (summary: ListeningExerciseSummary) => {
    setExerciseId(summary.id);
    setScreen('exercise');
  };

  const backToExercises = () => {
    setExerciseId(null);
    setScreen('exercises');
  };

  // The next exercise in this lesson, if any.
  const sectionExercises = section?.exercises ?? [];
  const nextExercise = sectionExercises[sectionExercises.findIndex((item) => item.id === exerciseId) + 1];

  if (loading && screen === 'sections') return <LoadingState label="Loading Listening Modules..." />;

  return (
    <div className="max-w-5xl mx-auto space-y-6 py-4 font-sans">
      <AnimatePresence mode="wait">
        {/* VIEW 1: SECTIONS (curriculum lessons) */}
        {screen === 'sections' && (
          <motion.div key="sections" {...fade} className="space-y-6">
            <PageHeader
              title={level ? `Listening Practice · ${level.name}` : 'Listening Practice'}
              subtitle="Listen to a recording, answer the questions and fill in the form. Replay it as often as you like."
              onBack={onBack}
            />
            {error ? (
              <ErrorState message={error} onRetry={reload} />
            ) : sections.length === 0 ? (
              <EmptyState
                icon={Headphones}
                title={`No ${level?.name ?? ''} lessons yet`}
                body="Listening sections follow the curriculum. They will appear here once lessons are published."
              />
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                {sections.map((item, index) => (
                  <SectionCard
                    key={item.lessonId}
                    icon={Headphones}
                    eyebrow={`Lesson ${index + 1}`}
                    title={item.title}
                    meta={plural(item.exercises.length, 'recording')}
                    done={doneIn(item.exercises)}
                    total={item.exercises.length}
                    onClick={() => {
                      setSection(item);
                      setScreen('exercises');
                    }}
                  />
                ))}
              </div>
            )}
          </motion.div>
        )}

        {/* VIEW 2: EXERCISES IN ONE SECTION */}
        {screen === 'exercises' && section && (
          <motion.div key={`exercises-${section.lessonId}`} {...fade} className="space-y-6">
            <BackLink label="All lessons" onClick={() => setScreen('sections')} />
            <div>
              <span className="text-[10px] font-black uppercase tracking-widest text-primary/50">Listening</span>
              <h2 className="text-3xl font-black text-primary tracking-tight">{section.title}</h2>
            </div>
            {sectionExercises.length === 0 ? (
              <EmptyState
                icon={Headphones}
                title="No recordings in this lesson yet"
                body="New recordings are added as the curriculum grows."
              />
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {sectionExercises.map((item) => {
                  const result = progress[item.id];
                  return (
                    <ExerciseCard
                      key={item.id}
                      icon={Headphones}
                      title={item.title}
                      meta={`${plural(item.questionCount, 'question')} · ${plural(item.blankCount, 'blank')}`}
                      result={
                        result
                          ? { correct: result.bestCorrect, total: result.total }
                          : item.passed
                            ? { label: 'Passed' }
                            : undefined
                      }
                      onClick={() => openExercise(item)}
                    />
                  );
                })}
              </div>
            )}
          </motion.div>
        )}

        {/* VIEW 3: EXERCISE */}
        {screen === 'exercise' && (
          <motion.div
            key={`exercise-${exerciseId}`}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="space-y-6"
          >
            <div className="flex items-center justify-between gap-4">
              <BackLink label="Exit exercise" onClick={backToExercises} />
              {section && (
                <span className="text-xs font-mono font-bold text-muted-foreground truncate">{section.title}</span>
              )}
            </div>

            {exerciseLoading || (!exercise && !exerciseError) ? (
              <LoadingState label="Loading exercise..." />
            ) : exerciseError || !exercise ? (
              <ErrorState message={exerciseError ?? 'Unable to load this exercise.'} />
            ) : (
              <>
                <h2 className="text-2xl sm:text-3xl font-black text-primary tracking-tight">{exercise.title}</h2>
                <AudioExerciseView
                  key={exercise.id}
                  exercise={exercise}
                  best={progress[exercise.id]?.bestCorrect ?? 0}
                  onGraded={(attempt, correct, total) => recordResult(exercise.id, correct, total, attempt.passed)}
                  onNext={nextExercise ? () => openExercise(nextExercise) : undefined}
                  onBack={backToExercises}
                />
              </>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
