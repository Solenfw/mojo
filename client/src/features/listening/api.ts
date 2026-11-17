/**
 * Listening practice data: dictation exercises (a video clip or a dialogue with blanks), graded on the
 * server. Sections are the level's curriculum lessons, each with its exercises.
 */
import { getCourses, getLessons } from '@/features/curriculum/api';
import { api, unwrap } from '@/lib/api-client';
import type { BlankAnswerSubmission, ExerciseAttemptData, ListeningExerciseSummary } from '@/types/api.generated';
import type { ListeningExercise, ListeningSection } from './types';

export const getListeningExercises = async (levelId: number): Promise<ListeningExerciseSummary[]> =>
  unwrap(
    await api.GET('/api/v1/listening/exercises', { params: { query: { levelId } } }),
    'Unable to load listening exercises.',
  ).data;

export const getListeningExercise = async (exerciseId: number): Promise<ListeningExercise> =>
  unwrap(
    await api.GET('/api/v1/listening/exercises/{exercise_id}', { params: { path: { exercise_id: exerciseId } } }),
    'Unable to load this exercise.',
  ).data;

export const submitListeningAttempt = async (
  exerciseId: number,
  answers: BlankAnswerSubmission[],
): Promise<ExerciseAttemptData> =>
  unwrap(
    await api.POST('/api/v1/listening/exercise-attempts', { body: { exerciseId, answers } }),
    'Unable to check your answers.',
  ).data;

/** The level's lessons in curriculum order, each with its exercises (lessons without any included). */
export const getListeningSections = async (levelId: number): Promise<ListeningSection[]> => {
  const [courses, exercises] = await Promise.all([getCourses(levelId), getListeningExercises(levelId)]);
  const lessons = (await Promise.all(courses.map((course) => getLessons(course.id)))).flat();
  return lessons.map((lesson) => ({
    lessonId: lesson.id,
    title: lesson.title,
    estimatedMinutes: lesson.estimatedMinutes ?? null,
    exercises: exercises.filter((exercise) => exercise.lessonId === lesson.id),
  }));
};
