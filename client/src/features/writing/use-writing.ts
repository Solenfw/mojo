import { useCallback, useEffect, useState } from 'react';
import { getWritingExercise, getWritingSections } from './practice-api';
import type { PracticeCategory, WritingExercise, WritingSection } from './types';

const errorText = (err: unknown, fallback: string) => (err instanceof Error ? err.message : fallback);

const EMPTY: Record<PracticeCategory, WritingSection[]> = { sentence: [], paragraph: [] };

/** A level's sections; waits while the level is still unknown (null). */
export function useWritingSections(levelId: number | null) {
  const [sections, setSections] = useState(EMPTY);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    if (levelId === null) return;
    let active = true;
    const load = async () => {
      setLoading(true);
      try {
        const loaded = await getWritingSections(levelId);
        if (!active) return;
        setSections(loaded);
        setError(null);
      } catch (err) {
        console.error('Failed to load writing sections', err);
        if (active) setError(errorText(err, 'Unable to load writing lessons.'));
      } finally {
        if (active) setLoading(false);
      }
    };
    void load();
    return () => {
      active = false;
    };
  }, [levelId, reloadKey]);

  const reload = useCallback(() => setReloadKey((key) => key + 1), []);
  return { sections, loading, error, reload };
}

/** Loads full exercises by id, in order (a whole section for a session, or a single exercise). */
export function useWritingExercises(exerciseIds: number[] | null) {
  // Results are tagged with the ids they were loaded for, so a change of ids never shows the
  // previous exercises for a render.
  const [loaded, setLoaded] = useState<{ key: string; exercises: WritingExercise[] } | null>(null);
  const [failed, setFailed] = useState<{ key: string; message: string } | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const idsKey = exerciseIds?.join('|') ?? null;

  useEffect(() => {
    if (idsKey === null) return;
    let active = true;
    const load = async () => {
      try {
        const exercises = await Promise.all(idsKey.split('|').filter(Boolean).map((id) => getWritingExercise(Number(id))));
        if (!active) return;
        setLoaded({ key: idsKey, exercises });
        setFailed(null);
      } catch (err) {
        console.error('Failed to load writing exercises', err);
        if (active) setFailed({ key: idsKey, message: errorText(err, 'Unable to load these exercises.') });
      }
    };
    void load();
    return () => {
      active = false;
    };
  }, [idsKey, reloadKey]);

  const reload = useCallback(() => {
    setFailed(null);
    setReloadKey((key) => key + 1);
  }, []);

  const error = failed && failed.key === idsKey ? failed.message : null;
  const isCurrent = loaded !== null && loaded.key === idsKey;
  const exercises = isCurrent ? loaded.exercises : [];
  const loading = idsKey !== null && !error && !isCurrent;
  return { exercises, loading, error, reload };
}
