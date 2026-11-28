import { useCallback, useEffect, useRef, useState } from "react";

import { errorMessage } from "../api/client";

interface AsyncState<T> {
  data: T | null;
  error: string | null;
  loading: boolean;
  reload: () => Promise<void>;
  setData: (updater: T | ((current: T | null) => T)) => void;
}

/** Gọi một hàm async khi deps đổi; bỏ qua kết quả trả về muộn của lần gọi cũ. */
export function useAsync<T>(fn: () => Promise<T>, deps: unknown[]): AsyncState<T> {
  const [data, setDataState] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const callId = useRef(0);

  // eslint-disable-next-line react-hooks/exhaustive-deps
  const run = useCallback(fn, deps);

  const reload = useCallback(async () => {
    const id = ++callId.current;
    setLoading(true);
    try {
      const result = await run();
      if (id === callId.current) {
        setDataState(result);
        setError(null);
      }
    } catch (err) {
      if (id === callId.current) setError(errorMessage(err));
    } finally {
      if (id === callId.current) setLoading(false);
    }
  }, [run]);

  useEffect(() => {
    void reload();
  }, [reload]);

  const setData = useCallback((updater: T | ((current: T | null) => T)) => {
    setDataState((current) =>
      typeof updater === "function" ? (updater as (c: T | null) => T)(current) : updater,
    );
  }, []);

  return { data, error, loading, reload, setData };
}
