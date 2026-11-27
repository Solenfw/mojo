import { useCallback, useEffect, useState } from 'react';

/**
 * Loads data for an admin page and reloads it on demand. `load` must be stable (a module function or a
 * useCallback); a new `load` loads again. `setData` replaces the data, e.g. with what an update returned.
 */
export function useAdminData<T>(load: () => Promise<T>, fallback: string) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let active = true;
    const run = async () => {
      try {
        const loaded = await load();
        if (!active) return;
        setData(loaded);
        setError(null);
      } catch (err) {
        console.error(fallback, err);
        if (active) setError(err instanceof Error ? err.message : fallback);
      }
    };
    void run();
    return () => {
      active = false;
    };
  }, [load, fallback, reloadKey]);

  const reload = useCallback(() => setReloadKey((key) => key + 1), []);
  return { data, error, reload, setData };
}
