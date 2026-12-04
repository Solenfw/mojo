/**
 * Sentence Completion and Paragraph Writing, graded on the server; guided writing gets a review (basic checks
 * plus an AI review) instead of a grade. Kanji practice lives in ./api.ts.
 */
import { getCourses, getLessons } from '@/features/curriculum/api';
import { api, unwrap } from '@/lib/api-client';
import type {
  BlankAnswerSubmission,
  ExerciseAttemptData,
  GuidedWritingReviewData,
  WritingExerciseSummary,
} from '@/types/api.generated';
import type { PracticeCategory, WritingExercise, WritingSection } from './types';

export const getWritingExercises = async (
  levelId: number,
  category: PracticeCategory,
): Promise<WritingExerciseSummary[]> =>
  unwrap(
    await api.GET('/api/v1/writing/exercises', { params: { query: { levelId, category } } }),
    'Unable to load writing exercises.',
  ).data;

export const getWritingExercise = async (exerciseId: number): Promise<WritingExercise> =>
  unwrap(
    await api.GET('/api/v1/writing/exercises/{exercise_id}', { params: { path: { exercise_id: exerciseId } } }),
    'Unable to load this exercise.',
  ).data;

export const submitWritingAttempt = async (
  exerciseId: number,
  answers: BlankAnswerSubmission[],
): Promise<ExerciseAttemptData> =>
  unwrap(
    await api.POST('/api/v1/writing/exercise-attempts', { body: { exerciseId, answers } }),
    'Unable to check your answers.',
  ).data;

/** The level's lessons in curriculum order, each with its exercises per category. */
export const getWritingSections = async (levelId: number): Promise<Record<PracticeCategory, WritingSection[]>> => {
  const [courses, sentence, paragraph] = await Promise.all([
    getCourses(levelId),
    getWritingExercises(levelId, 'sentence'),
    getWritingExercises(levelId, 'paragraph'),
  ]);
  const lessons = (await Promise.all(courses.map((course) => getLessons(course.id)))).flat();
  const sectionsFor = (exercises: WritingExerciseSummary[]) =>
    lessons.map((lesson) => ({
      lessonId: lesson.id,
      title: lesson.title,
      exercises: exercises.filter((exercise) => exercise.lessonId === lesson.id),
    }));
  return { sentence: sectionsFor(sentence), paragraph: sectionsFor(paragraph) };
};

/** Feedback on a guided-writing answer. Takes ~10 s with the AI; without it, only the basic checks come back. */
export const reviewWriting = async (exerciseId: number, text: string): Promise<GuidedWritingReviewData> =>
  unwrap(
    await api.POST('/api/v1/writing/exercises/{exercise_id}/review', {
      params: { path: { exercise_id: exerciseId } },
      body: { text },
    }),
    'Unable to review your writing.',
  ).data;
