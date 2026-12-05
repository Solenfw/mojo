import { useCallback, useEffect, useState } from 'react';
import { getCurrentUser } from '@/features/auth/session';
import { ApiError } from '@/lib/api-client';
import type { LevelProgressRead, ProficiencyLevelRead, ProgressData } from '@/types/api.generated';
import { getLevels, getProgress } from './api';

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

// The levels never change while the app is open: load them once.
let levelList: Promise<ProficiencyLevelRead[]> | null = null;
const loadLevels = () => {
  levelList ??= getLevels().catch((err: unknown) => {
    levelList = null;
    throw err;
  });
  return levelList;
};

/**
 * The level a skill page shows: the one named in ?level= if the learner has unlocked it (every level up to
 * theirs is open), otherwise their current level. Comes from the signed-in user and the level list, both
 * already loaded, so a skill page doesn't wait for the progress report. Errors are thrown as ApiError.
 */
export const getActiveLevel = async (): Promise<ProficiencyLevelRead> => {
  const [user, levels] = await Promise.all([getCurrentUser(), loadLevels()]);
  const ordered = [...levels].sort((a, b) => a.sortOrder - b.sortOrder);
  const current = ordered.find((item) => item.id === user?.currentLevelId) ?? ordered[0];
  if (!current) throw new ApiError('No levels are set up yet.', 404);
  const requested = requestedLevel();
  return ordered.find((item) => item.name === requested && item.sortOrder <= current.sortOrder) ?? current;
};

/** getActiveLevel() as a hook, for every practice screen (docs/api-layer.md, rule 7). */
export function useActiveLevel() {
  const [level, setLevel] = useState<ProficiencyLevelRead | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let active = true;
    getActiveLevel()
      .then((found) => {
        if (!active) return;
        setLevel(found);
        setError(null);
      })
      .catch((err) => {
        console.error('Failed to load the level', err);
        if (active) setError(err instanceof Error ? err.message : 'Unable to load your level.');
      });
    return () => {
      active = false;
    };
  }, [reloadKey]);

  const reload = useCallback(() => setReloadKey((key) => key + 1), []);
  return { level, loading: !level && !error, error, reload };
}

/**
 * The active level (same choice as getActiveLevel) with every level's unlock state and per-skill completion:
 * for the curriculum screen, which shows the percentages. Practice screens use useActiveLevel().
 */
export function useLevelProgress() {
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
