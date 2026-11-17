/**
 * Sentence Completion and Paragraph Writing data, graded on the server. Guided writing is the exception:
 * gradeWriting() runs a SAMPLE grader (./sample-grader.ts) in the browser until the server has an AI one.
 * Kanji practice lives in ./api.ts.
 */
import { getCourses, getLessons } from '@/features/curriculum/api';
import { api, unwrap } from '@/lib/api-client';
import type {
  BlankAnswerSubmission,
  ExerciseAttemptData,
  GuidedWritingExerciseRead,
  WritingExerciseSummary,
} from '@/types/api.generated';
import { gradeSample } from './sample-grader';
import type { PracticeCategory, WritingExercise, WritingFeedback, WritingSection } from './types';

const SAMPLE_GRADING_DELAY_MS = 500; // so the grading state is visible, as it will be with a real grader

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

/** Keep the async signature: a real grader will be a server call. */
export const gradeWriting = async (exercise: GuidedWritingExerciseRead, text: string): Promise<WritingFeedback> => {
  await new Promise((resolve) => setTimeout(resolve, SAMPLE_GRADING_DELAY_MS));
  return gradeSample(exercise, text);
};
