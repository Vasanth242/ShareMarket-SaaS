import { useCallback, useEffect, useRef, useState } from "react";

export interface AsyncState<T> {
  loading: boolean;
  data: T | null;
  error: Error | null;
}

/**
 * Minimal async runner for the foundation. Production screens will use a
 * dedicated data layer (e.g. TanStack Query) as features are built.
 * The provided `fn` must be stable (wrap it in useCallback at the call site).
 */
export function useAsync<T>(fn: () => Promise<T>) {
  const mounted = useRef(true);
  const [state, setState] = useState<AsyncState<T>>({
    loading: true,
    data: null,
    error: null,
  });

  const run = useCallback(() => {
    setState((prev) => ({ ...prev, loading: true, error: null }));
    fn()
      .then((data) => {
        if (mounted.current) setState({ loading: false, data, error: null });
      })
      .catch((error: unknown) => {
        if (mounted.current) {
          setState({
            loading: false,
            data: null,
            error: error instanceof Error ? error : new Error(String(error)),
          });
        }
      });
  }, [fn]);

  useEffect(() => {
    mounted.current = true;
    run();
    return () => {
      mounted.current = false;
    };
  }, [run]);

  return { ...state, reload: run };
}
