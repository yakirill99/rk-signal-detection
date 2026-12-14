/* Клиент API: openapi-fetch по сгенерированной схеме (T6.3). */

import createClient from "openapi-fetch";
import type { paths, components } from "./schema";

export const client = createClient<paths>({ baseUrl: "" });

export type Summary = components["schemas"]["Summary"];
export type SummaryEntry = components["schemas"]["SummaryEntry"];
export type Curves = components["schemas"]["Curves"];
export type ChannelImportance = components["schemas"]["ChannelImportance"];
export type Abstain = components["schemas"]["Abstain"];
export type AbstainSeries = components["schemas"]["AbstainSeries"];
export type Meta = components["schemas"]["Meta"];
export type TrialsPage = components["schemas"]["TrialsPage"];
export type Health = components["schemas"]["Health"];
export type PreviewResponse = {
  signal_before: number[][];
  signal_after: number[][];
  probs_before: number[];
  probs_after: number[];
  predicted_before: number;
  predicted_after: number;
  accepted: boolean;
  tau: number;
  y_true: number;
  ch_names: string[];
  sfreq: number;
};

type FetchResult<T> = {
  data?: T;
  error?: { error?: string; detail?: unknown };
};

async function unwrap<T>(p: Promise<FetchResult<T>>): Promise<T> {
  const { data, error } = await p;
  if (error || data === undefined) {
    const detail =
      typeof error?.detail === "string"
        ? error.detail
        : error?.error || "Ошибка запроса к API";
    throw new Error(detail);
  }
  return data;
}

export const api = {
  health: () => unwrap(client.GET("/api/health")),
  meta: () => unwrap(client.GET("/api/meta")),
  runs: () => unwrap(client.GET("/api/runs")),
  summary: (runId: string) =>
    unwrap(
      client.GET("/api/runs/{run_id}/summary", {
        params: { path: { run_id: runId } },
      }),
    ),
  curves: (runId: string) =>
    unwrap(
      client.GET("/api/runs/{run_id}/curves", {
        params: { path: { run_id: runId } },
      }),
    ),
  channels: (runId: string) =>
    unwrap(
      client.GET("/api/runs/{run_id}/channels", {
        params: { path: { run_id: runId } },
      }),
    ),
  abstain: (runId: string) =>
    unwrap(
      client.GET("/api/runs/{run_id}/abstain", {
        params: { path: { run_id: runId } },
      }),
    ),
  trials: (runId: string, subject: string, decoder: string, n = 200) =>
    unwrap(
      client.GET("/api/runs/{run_id}/trials", {
        params: { path: { run_id: runId }, query: { subject, decoder, n } },
      }),
    ),
  exportJson: (runId: string) =>
    unwrap(
      client.GET("/api/runs/{run_id}/export", {
        params: { path: { run_id: runId }, query: { format: "json" } },
      }),
    ),
  preview: (body: {
    run_id: string;
    trial_idx: number;
    axis: string;
    level: number;
    tau: number;
    decoder: string;
    subject: string;
  }) =>
    unwrap(
      client.POST("/api/preview", {
        body: body,
      }),
    ) as unknown as Promise<PreviewResponse>,
};
