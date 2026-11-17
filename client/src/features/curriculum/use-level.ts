import { useCallback, useEffect, useState } from 'react';
import { ApiError } from '@/lib/api-client';
import type { LevelProgressRead, ProgressData } from '@/types/api.generated';
import { getProgress } from './api';

/** The URL parameter a skill page reads its level from, e.g. /dashboard/reading?level=N5. */
export const LEVEL_PARAM = 'level';

/** A skill page's URL at a given level; the current level needs no parameter. */
export const skillHref = (path: string, level: LevelProgressRead) =>
  level.current ? path : `${path}?${LEVEL_PARAM}=${encodeURIComponent(level.name)}`;

const requestedLevel = () =>
  typeof window === 'undefined' ? null : new URLSearchParams(window.location.search).get(LEVEL_PARAM);

/** The ?level= one if unlocked, else the current one. */
const pickLevel = (levels: LevelProgressRead[], requested: string | null) =>
  levels.find((item) => item.unlocked && item.name === requested) ?? levels.find((item) => item.current) ?? null;

/** useActiveLevel() for code that loads inside its own effect: same choice, errors thrown as ApiError. */
export const getActiveLevel = async (): Promise<LevelProgressRead> => {
  const level = pickLevel((await getProgress()).levels, requestedLevel());
  if (!level) throw new ApiError('No levels are set up yet.', 404);
  return level;
};

/**
 * The level a skill page shows: the one named in ?level= if the learner has unlocked it,
 * otherwise their current level. Shared by every practice screen (docs/api-layer.md, rule 7).
 */
export function useActiveLevel() {
  const [progress, setProgress] = useState<ProgressData | null>(null);
  const [error, setError] = useState<string | null>(null);
  // Read once; window avoids useSearchParams, which needs a Suspense boundary. Nothing renders from it
  // before progress loads in the browser, so the server render can't disagree.
  const [requested] = useState(requestedLevel);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let active = true;
    getProgress()
      .then((data) => {
        if (!active) return;
        setProgress(data);
        setError(null);
      })
      .catch((err) => {
        console.error('Failed to load progress', err);
        if (active) setError(err instanceof Error ? err.message : 'Unable to load your level.');
      });
    return () => {
      active = false;
    };
  }, [reloadKey]);

  const reload = useCallback(() => setReloadKey((key) => key + 1), []);

  const levels = progress?.levels ?? [];
  const level = pickLevel(levels, requested);
  const loading = !progress && !error;
  return { level, levels, loading, error, reload };
}
