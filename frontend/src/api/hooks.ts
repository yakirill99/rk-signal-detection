/* Хуки данных: useRun (мета+сводка), usePreview (debounce 250 мс), loading/error. */

import { useCallback, useEffect, useRef, useState } from "react";
import { api, type PreviewResponse } from "./client";
export type ApiState<T> = {
  data: T | null;
  loading: boolean;
  error: string | null;
};

export function useRun(): ApiState<{ runId: string }> & { reload: () => void } {
  const [state, setState] = useState<ApiState<{ runId: string }>>({
    data: null,
    loading: true,
    error: null,
  });
  const reload = useCallback(() => {
    setState({ data: null, loading: true, error: null });
    api
      .runs()
      .then((r) => {
        const id = r.default_run || (r.runs[0]?.id ?? "");
        setState({
          data: { runId: id },
          loading: false,
          error: id ? null : "Прогоны не найдены — запустите just run",
        });
      })
      .catch((e: Error) =>
        setState({ data: null, loading: false, error: friendlyError(e) }),
      );
  }, []);
  useEffect(() => reload(), [reload]);
  return { ...state, reload };
}

export function useApi<T>(
  fetcher: () => Promise<T>,
  deps: unknown[],
): ApiState<T> & { reload: () => void } {
  const [state, setState] = useState<ApiState<T>>({
    data: null,
    loading: true,
    error: null,
  });
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let alive = true;
    setState((s) => ({ ...s, loading: true, error: null }));
    fetcher()
      .then((data) => alive && setState({ data, loading: false, error: null }))
      .catch(
        (e: Error) =>
          alive &&
          setState({ data: null, loading: false, error: friendlyError(e) }),
      );
    return () => {
      alive = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick]);
  const reload = useCallback(() => setTick((t) => t + 1), []);
  return { ...state, reload };
}

export function useDebounced<T>(value: T, delayMs = 250): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setDebounced(value), delayMs);
    return () => clearTimeout(t);
  }, [value, delayMs]);
  return debounced;
}

export function usePreview(params: {
  runId: string;
  trialIdx: number;
  axis: string;
  level: number;
  tau: number;
  decoder: string;
  subject: string;
}): ApiState<PreviewResponse> {
  const { runId, trialIdx, axis, level, tau, decoder, subject } = params;
  const key = `${runId}|${trialIdx}|${axis}|${level}|${tau}|${decoder}|${subject}`;
  const [state, setState] = useState<ApiState<PreviewResponse>>({
    data: null,
    loading: false,
    error: null,
  });
  const lastKey = useRef("");
  useEffect(() => {
    if (!runId || !subject || lastKey.current === key) return;
    lastKey.current = key;
    let alive = true;
    setState((s) => ({ ...s, loading: true, error: null }));
    api
      .preview({
        run_id: runId,
        trial_idx: trialIdx,
        axis,
        level,
        tau,
        decoder,
        subject,
      })
      .then((data) => alive && setState({ data, loading: false, error: null }))
      .catch(
        (e: Error) =>
          alive &&
          setState({ data: null, loading: false, error: friendlyError(e) }),
      );
    return () => {
      alive = false;
    };
  }, [key, runId, trialIdx, axis, level, tau, decoder, subject]);
  return state;
}

export function friendlyError(e: Error): string {
  const msg = e.message || "";
  if (/Failed to fetch|NetworkError|load failed/i.test(msg)) {
    return "Нет связи с сервером. Проверьте, что бэкенд запущен (just serve).";
  }
  return msg;
}

export { api };
