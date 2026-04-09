"use client";

import { useCallback, useEffect, useRef, useState } from "react";

export type PollingState<T> = {
  data: T | null;
  error: Error | null;
  isLoading: boolean;
  isRefreshing: boolean;
  lastUpdated: Date | null;
  retry: () => Promise<void>;
};

export function usePollingResource<T>(fetcher: () => Promise<T>, intervalMs = 30000): PollingState<T> {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const mountedRef = useRef(true);

  const load = useCallback(
    async (background = false) => {
      if (!mountedRef.current) {
        return;
      }
      if (background) {
        setIsRefreshing(true);
      } else {
        setIsLoading(true);
      }
      try {
        const nextData = await fetcher();
        if (!mountedRef.current) {
          return;
        }
        setData(nextData);
        setError(null);
        setLastUpdated(new Date());
      } catch (nextError) {
        if (!mountedRef.current) {
          return;
        }
        setError(nextError instanceof Error ? nextError : new Error("Unknown request failure"));
      } finally {
        if (!mountedRef.current) {
          return;
        }
        setIsLoading(false);
        setIsRefreshing(false);
      }
    },
    [fetcher],
  );

  useEffect(() => {
    mountedRef.current = true;
    void load(false);
    const timer = window.setInterval(() => {
      void load(true);
    }, intervalMs);
    return () => {
      mountedRef.current = false;
      window.clearInterval(timer);
    };
  }, [intervalMs, load]);

  return {
    data,
    error,
    isLoading,
    isRefreshing,
    lastUpdated,
    retry: async () => load(false),
  };
}
