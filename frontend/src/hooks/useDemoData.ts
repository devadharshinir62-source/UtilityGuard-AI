import { useState, useEffect } from 'react';

/**
 * Generic hook to lazy‑load static JSON data from the `src/data` folder.
 * Returns the data (or undefined while loading) and a loading flag.
 */
export function useDemoData<T>(path: string): { data: T | undefined; loading: boolean } {
  const [data, setData] = useState<T | undefined>(undefined);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    import(/* @vite-ignore */ `${path}`)
      .then((module) => {
        if (!cancelled) {
          setData(module.default as T);
          setLoading(false);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setData(undefined);
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path]);

  return { data, loading };
}
