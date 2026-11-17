'use client';

import { useState } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import { Clock, Headphones, Video } from 'lucide-react';
import { BackLink, CategoryCard, ExerciseCard, PageHeader, SectionCard } from '@/components/practice/practice-nav';
import { EmptyState, ErrorState, LoadingState } from '@/components/practice/states';
import { useActiveLevel } from '@/features/curriculum/use-level';
import { usePracticeProgress } from '@/lib/practice/use-practice-progress';
import { submitListeningAttempt } from './api';
import { DialogueExerciseView } from './dialogue-exercise';
import { formatTime } from './exercise-parts';
import { useListeningExercise, useListeningSections } from './use-listening';
import { VideoExerciseView } from './video-exercise';
import type { ListeningExerciseSummary, ListeningMode, ListeningSection } from './types';

const CATEGORIES: Record<ListeningMode, { icon: typeof Video; title: string; description: string }> = {
  video: {
    icon: Video,
    title: 'Video',
    description: 'Watch a short clip without captions and write down the missing sentence.',
  },
  dialogue: {
    icon: Headphones,
    title: 'Dialogue',
    description: 'Follow a dialogue with its transcript and fill in the blanks as you listen.',
  },
};

const fade = {
  initial: { opacity: 0, y: 15 },
  animate: { opacity: 1, y: 0 },
  exit: { opacity: 0, y: -15 },
};

export function Listening({ onBack }: { onBack: () => void }) {
  const { level, loading: levelLoading, error: levelError, reload: reloadLevel } = useActiveLevel();
  const { sections, loading: sectionsLoading, error: sectionsError, reload: reloadSections } = useListeningSections(
    level?.id ?? null,
  );
  const loading = levelLoading || sectionsLoading;
  const error = levelError ?? sectionsError;
  const reload = levelError ? reloadLevel : reloadSections;
  const { progress, recordAttempt } = usePracticeProgress();
  const [screen, setScreen] = useState<'categories' | 'sections' | 'exercises' | 'exercise'>('categories');
  const [mode, setMode] = useState<ListeningMode>('video');
  const [section, setSection] = useState<ListeningSection | null>(null);
  const [exerciseId, setExerciseId] = useState<number | null>(null);
  const { exercise, loading: exerciseLoading, error: exerciseError } = useListeningExercise(exerciseId);

  const exercisesOf = (item: ListeningSection, ofMode = mode) => item.exercises.filter((e) => e.mode === ofMode);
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

  // The next exercise of this category in this lesson, if any.
  const sectionExercises = section ? exercisesOf(section) : [];
  const nextExercise = sectionExercises[sectionExercises.findIndex((item) => item.id === exerciseId) + 1];
  const CategoryIcon = CATEGORIES[mode].icon;

  if (loading && screen === 'categories') return <LoadingState label="Loading Listening Modules..." />;

  return (
    <div className="max-w-5xl mx-auto space-y-6 py-4 font-sans">
      <AnimatePresence mode="wait">
        {/* VIEW 1: CATEGORIES */}
        {screen === 'categories' && (
          <motion.div key="categories" {...fade} className="space-y-8">
            <PageHeader
              title={level ? `Listening Practice · ${level.name}` : 'Listening Practice'}
              subtitle="Choose how you want to train your ear."
              onBack={onBack}
            />
            {error ? (
              <ErrorState message={error} onRetry={reload} />
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                {(Object.keys(CATEGORIES) as ListeningMode[]).map((key) => {
                  const items = sections.flatMap((item) => exercisesOf(item, key));
                  return (
                    <CategoryCard
                      key={key}
                      icon={CATEGORIES[key].icon}
                      title={CATEGORIES[key].title}
                      description={CATEGORIES[key].description}
                      badge={items.length ? `${doneIn(items)}/${items.length} done` : undefined}
                      footer={`${items.length} ${items.length === 1 ? 'exercise' : 'exercises'}`}
                      onClick={() => {
                        setMode(key);
                        setScreen('sections');
                      }}
                    />
                  );
                })}
              </div>
            )}
          </motion.div>
        )}

        {/* VIEW 2: SECTIONS (curriculum lessons) */}
        {screen === 'sections' && (
          <motion.div key={`sections-${mode}`} {...fade} className="space-y-6">
            <BackLink label="All categories" onClick={() => setScreen('categories')} />
            <div>
              <h2 className="text-3xl font-black text-primary tracking-tight">{CATEGORIES[mode].title} Listening</h2>
              <p className="text-muted-foreground font-medium">Pick a lesson.</p>
            </div>
            {sections.length === 0 ? (
              <EmptyState
                icon={Headphones}
                title={`No ${level?.name ?? ''} lessons yet`}
                body="Listening sections follow the curriculum. They will appear here once lessons are published."
              />
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                {sections.map((item, index) => {
                  const items = exercisesOf(item);
                  return (
                    <SectionCard
                      key={item.lessonId}
                      icon={CategoryIcon}
                      eyebrow={`Lesson ${index + 1}`}
                      title={item.title}
                      meta={`${items.length} ${items.length === 1 ? 'exercise' : 'exercises'}`}
                      done={doneIn(items)}
                      total={items.length}
                      onClick={() => {
                        setSection(item);
                        setScreen('exercises');
                      }}
                    />
                  );
                })}
              </div>
            )}
          </motion.div>
        )}

        {/* VIEW 3: EXERCISES IN ONE SECTION */}
        {screen === 'exercises' && section && (
          <motion.div key={`exercises-${section.lessonId}`} {...fade} className="space-y-6">
            <BackLink label="All lessons" onClick={() => setScreen('sections')} />
            <div>
              <span className="text-[10px] font-black uppercase tracking-widest text-primary/50">
                {CATEGORIES[mode].title}
              </span>
              <h2 className="text-3xl font-black text-primary tracking-tight">{section.title}</h2>
            </div>
            {sectionExercises.length === 0 ? (
              <EmptyState
                icon={CategoryIcon}
                title="No exercises in this lesson yet"
                body="New exercises are added as the curriculum grows."
              />
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {sectionExercises.map((item) => {
                  const result = progress[item.id];
                  return (
                    <ExerciseCard
                      key={item.id}
                      icon={CategoryIcon}
                      title={item.title}
                      meta={
                        <>
                          <Clock className="w-3 h-3" /> {formatTime(item.durationSeconds)} · {item.blankCount}{' '}
                          {item.blankCount === 1 ? 'blank' : 'blanks'}
                        </>
                      }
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

        {/* VIEW 4: EXERCISE */}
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
                {exercise.mode === 'video' ? (
                  <VideoExerciseView
                    key={exercise.id}
                    exercise={exercise}
                    best={progress[exercise.id]?.bestCorrect ?? 0}
                    submit={(answers) => submitListeningAttempt(exercise.id, answers)}
                    onGraded={(attempt) => recordAttempt(exercise.id, attempt)}
                    onNext={nextExercise ? () => openExercise(nextExercise) : undefined}
                    onBack={backToExercises}
                  />
                ) : (
                  <DialogueExerciseView
                    key={exercise.id}
                    exercise={exercise}
                    best={progress[exercise.id]?.bestCorrect ?? 0}
                    submit={(answers) => submitListeningAttempt(exercise.id, answers)}
                    onGraded={(attempt) => recordAttempt(exercise.id, attempt)}
                    onNext={nextExercise ? () => openExercise(nextExercise) : undefined}
                    onBack={backToExercises}
                  />
                )}
              </>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
