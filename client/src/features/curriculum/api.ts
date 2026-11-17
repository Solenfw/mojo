/**
 * The curriculum tree (levels → courses → lessons) that every practice screen browses, and the
 * learner's progress through it (which levels are open, how far each skill is).
 * A lesson has no type of its own: screens filter on what it contains (vocabularyCount,
 * readingPassages, dialogues, kanjiPractices).
 */
import { api, unwrap } from '@/lib/api-client';
import type {
  CourseRead,
  LessonDetailRead,
  LessonRead,
  ProficiencyLevelRead,
  ProgressData,
} from '@/types/api.generated';

/** Every level with its unlock state and per-skill completion; the server decides all of it. */
export const getProgress = async (): Promise<ProgressData> =>
  unwrap(await api.GET('/api/v1/users/me/progress'), 'Unable to load your progress.').data;

export const getLevels = async (): Promise<ProficiencyLevelRead[]> =>
  unwrap(await api.GET('/api/v1/levels'), 'Unable to load levels.').data;

export const getCourses = async (levelId?: number): Promise<CourseRead[]> =>
  unwrap(await api.GET('/api/v1/courses', { params: { query: { levelId } } }), 'Unable to load courses.').data;

export const getLessons = async (courseId: number): Promise<LessonRead[]> =>
  unwrap(
    await api.GET('/api/v1/courses/{course_id}/lessons', { params: { path: { course_id: courseId } } }),
    'Unable to load lessons.',
  ).data;

export const getLesson = async (lessonId: number): Promise<LessonDetailRead> =>
  unwrap(
    await api.GET('/api/v1/lessons/{lesson_id}', { params: { path: { lesson_id: lessonId } } }),
    'Unable to load the lesson.',
  ).data;

/**
 * Every lesson at a level, course by course in curriculum order, with what each one contains.
 * One request per lesson until the lesson list reports its contents (docs/api-layer.md, gap G1).
 */
export const getLevelLessons = async (levelId: number): Promise<LessonDetailRead[]> => {
  const courses = await getCourses(levelId);
  const lessons = (await Promise.all(courses.map((course) => getLessons(course.id)))).flat();
  return Promise.all(lessons.map((lesson) => getLesson(lesson.id)));
};
