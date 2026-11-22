import { useCallback, useEffect, useState } from 'react';
import { getListeningExercise, getListeningSections } from './api';
import type { ListeningExerciseRead, ListeningSection } from './types';

const errorText = (err: unknown, fallback: string) => (err instanceof Error ? err.message : fallback);

/** A level's sections; waits while the level is still unknown (null). */
export function useListeningSections(levelId: number | null) {
  const [sections, setSections] = useState<ListeningSection[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    if (levelId === null) return;
    let active = true;
    const load = async () => {
      setLoading(true);
      try {
        const loaded = await getListeningSections(levelId);
        if (!active) return;
        setSections(loaded);
        setError(null);
      } catch (err) {
        console.error('Failed to load listening sections', err);
        if (active) setError(errorText(err, 'Unable to load listening lessons.'));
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

export function useListeningExercise(exerciseId: number | null) {
  const [exercise, setExercise] = useState<ListeningExerciseRead | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!exerciseId) return;
    let active = true;
    const load = async () => {
      setLoading(true);
      setExercise(null);
      try {
        const loaded = await getListeningExercise(exerciseId);
        if (!active) return;
        setExercise(loaded);
        setError(null);
      } catch (err) {
        console.error('Failed to load listening exercise', err);
        if (active) setError(errorText(err, 'Unable to load this exercise.'));
      } finally {
        if (active) setLoading(false);
      }
    };
    void load();
    return () => {
      active = false;
    };
  }, [exerciseId]);

  return { exercise, loading, error };
}
