'use client';

import { useState } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import { AlignLeft, Brush, FileText, ListOrdered, PenLine, TextCursorInput } from 'lucide-react';
import { BackLink, CategoryCard, ExerciseCard, PageHeader, SectionCard } from '@/components/practice/practice-nav';
import { EmptyState, ErrorState, LoadingState } from '@/components/practice/states';
import { useActiveLevel } from '@/features/curriculum/use-level';
import { usePracticeProgress } from '@/lib/practice/use-practice-progress';
import { GuidedWritingView } from './guided-writing-exercise';
import { ParagraphClozeView } from './paragraph-cloze-exercise';
import { submitWritingAttempt } from './practice-api';
import { SentenceSession } from './sentence-session';
import { useWritingExercises, useWritingSections } from './use-writing';
import type {
  PracticeCategory,
  SentenceExercise,
  WritingExerciseSummary,
  WritingSection,
} from './types';

const CATEGORIES: Record<PracticeCategory, { icon: typeof PenLine; title: string; description: string }> = {
  sentence: {
    icon: TextCursorInput,
    title: 'Sentence Completion',
    description: 'Fill in blanks and put words in order, one sentence at a time.',
  },
  paragraph: {
    icon: AlignLeft,
    title: 'Paragraph Writing',
    description: 'Complete short paragraphs, then write your own with guided prompts.',
  },
};

const TYPE_LABELS: Record<WritingExerciseSummary['type'], { label: string; icon: typeof PenLine }> = {
  'fill-blank': { label: 'Fill in the blank', icon: TextCursorInput },
  ordering: { label: 'Ordering', icon: ListOrdered },
  'paragraph-cloze': { label: 'Paragraph cloze', icon: FileText },
  'guided-writing': { label: 'Guided writing', icon: PenLine },
};

const fade = {
  initial: { opacity: 0, y: 15 },
  animate: { opacity: 1, y: 0 },
  exit: { opacity: 0, y: -15 },
};

const plural = (count: number, word: string) => `${count} ${word}${count === 1 ? '' : 's'}`;

export function Writing({ onBack, onOpenKanji }: { onBack: () => void; onOpenKanji: () => void }) {
  const { level, loading: levelLoading, error: levelError, reload: reloadLevel } = useActiveLevel();
  const {
    sections,
    loading: sectionsLoading,
    error: sectionsError,
    reload: reloadSections,
  } = useWritingSections(level?.id ?? null);
  const loading = levelLoading || sectionsLoading;
  const error = levelError ?? sectionsError;
  const reload = levelError ? reloadLevel : reloadSections;
  const { progress, recordResult, recordAttempt } = usePracticeProgress();
  const [screen, setScreen] = useState<'categories' | 'sections' | 'session' | 'exercises' | 'exercise'>(
    'categories',
  );
  const [category, setCategory] = useState<PracticeCategory>('sentence');
  const [section, setSection] = useState<WritingSection | null>(null);
  const [exerciseId, setExerciseId] = useState<number | null>(null);

  const activeIds =
    screen === 'session' && section
      ? section.exercises.map((item) => item.id)
      : screen === 'exercise' && exerciseId
        ? [exerciseId]
        : null;
  const {
    exercises,
    loading: exercisesLoading,
    error: exercisesError,
    reload: reloadExercises,
  } = useWritingExercises(activeIds);

  // Scored exercises count once passed (on the server, or this visit); guided writing once submitted.
  const isDone = (item: WritingExerciseSummary) =>
    item.type === 'guided-writing' ? !!progress[item.id] : item.passed || !!progress[item.id]?.passed;
  const doneIn = (items: WritingExerciseSummary[]) => items.filter(isDone).length;

  const openSection = (item: WritingSection) => {
    setSection(item);
    setScreen(category === 'sentence' ? 'session' : 'exercises');
  };

  const openExercise = (summary: WritingExerciseSummary) => {
    setExerciseId(summary.id);
    setScreen('exercise');
  };

  const backToExercises = () => {
    setExerciseId(null);
    setScreen('exercises');
  };

  const sectionExercises = section?.exercises ?? [];
  const nextExercise = sectionExercises[sectionExercises.findIndex((item) => item.id === exerciseId) + 1];
  const exercise = exercises[0];
  const isLoadingExercises = exercisesLoading;

  if (loading && screen === 'categories') return <LoadingState label="Loading Writing Modules..." />;

  return (
    <div className="max-w-5xl mx-auto space-y-6 py-4 font-sans">
      <AnimatePresence mode="wait">
        {/* VIEW 1: CATEGORIES */}
        {screen === 'categories' && (
          <motion.div key="categories" {...fade} className="space-y-8">
            <PageHeader
              title={level ? `Writing Practice · ${level.name}` : 'Writing Practice'}
              subtitle="Choose what you want to write today." onBack={onBack} />
            {error && <ErrorState message={error} onRetry={reload} />}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              <CategoryCard
                icon={Brush}
                title="Kanji Practice"
                description="Draw kanji stroke by stroke and get instant feedback on stroke order, direction and shape."
                footer="Handwriting canvas"
                onClick={onOpenKanji}
              />
              {!error &&
                (Object.keys(CATEGORIES) as PracticeCategory[]).map((key) => {
                  const items = sections[key].flatMap((item) => item.exercises);
                  return (
                    <CategoryCard
                      key={key}
                      icon={CATEGORIES[key].icon}
                      title={CATEGORIES[key].title}
                      description={CATEGORIES[key].description}
                      badge={items.length ? `${doneIn(items)}/${items.length} done` : undefined}
                      footer={plural(items.length, 'exercise')}
                      onClick={() => {
                        setCategory(key);
                        setScreen('sections');
                      }}
                    />
                  );
                })}
            </div>
          </motion.div>
        )}

        {/* VIEW 2: SECTIONS (curriculum lessons) */}
        {screen === 'sections' && (
          <motion.div key={`sections-${category}`} {...fade} className="space-y-6">
            <BackLink label="All categories" onClick={() => setScreen('categories')} />
            <div>
              <h2 className="text-3xl font-black text-primary tracking-tight">{CATEGORIES[category].title}</h2>
              <p className="text-muted-foreground font-medium">
                {category === 'sentence'
                  ? 'Pick a lesson. Its exercises run as one session.'
                  : 'Pick a lesson, then an exercise.'}
              </p>
            </div>
            {sections[category].length === 0 ? (
              <EmptyState
                icon={CATEGORIES[category].icon}
                title={`No ${level?.name ?? ''} lessons yet`}
                body="Writing sections follow the curriculum. They will appear here once lessons are published."
              />
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                {sections[category].map((item, index) => (
                  <SectionCard
                    key={item.lessonId}
                    icon={CATEGORIES[category].icon}
                    eyebrow={`Lesson ${index + 1}`}
                    title={item.title}
                    meta={plural(item.exercises.length, 'exercise')}
                    done={doneIn(item.exercises)}
                    total={item.exercises.length}
                    onClick={() => openSection(item)}
                  />
                ))}
              </div>
            )}
          </motion.div>
        )}

        {/* VIEW 3a: SENTENCE COMPLETION SESSION */}
        {screen === 'session' && section && (
          <motion.div key={`session-${section.lessonId}`} {...fade}>
            {isLoadingExercises ? (
              <LoadingState label="Loading exercises..." />
            ) : exercisesError ? (
              <ErrorState message={exercisesError} onRetry={reloadExercises} />
            ) : (
              <SentenceSession
                title={section.title}
                exercises={exercises as SentenceExercise[]}
                onExerciseChecked={recordAttempt}
                onExit={() => setScreen('sections')}
              />
            )}
          </motion.div>
        )}

        {/* VIEW 3b: PARAGRAPH WRITING EXERCISE LIST */}
        {screen === 'exercises' && section && (
          <motion.div key={`exercises-${section.lessonId}`} {...fade} className="space-y-6">
            <BackLink label="All lessons" onClick={() => setScreen('sections')} />
            <div>
              <span className="text-[10px] font-black uppercase tracking-widest text-primary/50">
                {CATEGORIES[category].title}
              </span>
              <h2 className="text-3xl font-black text-primary tracking-tight">{section.title}</h2>
            </div>
            {sectionExercises.length === 0 ? (
              <EmptyState title="No exercises in this lesson yet" body="New exercises are added as the curriculum grows." />
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {sectionExercises.map((item) => {
                  const result = progress[item.id];
                  const { label, icon } = TYPE_LABELS[item.type];
                  return (
                    <ExerciseCard
                      key={item.id}
                      icon={icon}
                      title={item.title}
                      meta={
                        item.type === 'guided-writing'
                          ? `${label} · feedback only`
                          : `${label} · ${plural(item.itemCount, 'blank')}`
                      }
                      result={
                        result
                          ? item.type === 'guided-writing'
                            ? { label: 'Done' }
                            : { correct: result.lastCorrect, total: result.total }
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

        {/* VIEW 4: ONE PARAGRAPH WRITING EXERCISE */}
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
            {isLoadingExercises ? (
              <LoadingState label="Loading exercise..." />
            ) : exercisesError || !exercise ? (
              <ErrorState message={exercisesError ?? 'Unable to load this exercise.'} onRetry={reloadExercises} />
            ) : (
              <>
                <h2 className="text-2xl sm:text-3xl font-black text-primary tracking-tight">{exercise.title}</h2>
                {exercise.type === 'paragraph-cloze' ? (
                  <ParagraphClozeView
                    key={exercise.id}
                    exercise={exercise}
                    submit={(answers) => submitWritingAttempt(exercise.id, answers)}
                    onComplete={(attempt) => recordAttempt(exercise.id, attempt)}
                    onNext={nextExercise ? () => openExercise(nextExercise) : undefined}
                    onBack={backToExercises}
                  />
                ) : exercise.type === 'guided-writing' ? (
                  <GuidedWritingView
                    key={exercise.id}
                    exercise={exercise}
                    onGraded={() => recordResult(exercise.id, 0, 0, false)}
                    onNext={nextExercise ? () => openExercise(nextExercise) : undefined}
                    onBack={backToExercises}
                  />
                ) : (
                  <ErrorState message="This exercise belongs to Sentence Completion." />
                )}
              </>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
