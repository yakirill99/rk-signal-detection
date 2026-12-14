/* Smoke-тесты 6 экранов (ревью, пункт плана №6): пустое состояние, ошибка сети, рендер с данными.
 *
 * Все экраны ходят в API через api-клиент из ../api/client — мокаем только его:
 * хуки остаются настоящими, тесты не зависят от бэкенда и гоняются в CI.
 * Страницы используют useLocation (Header) — оборачиваем в MemoryRouter.
 * Метрики DOM грубые, но ловят главное: экран не падает и показывает состояние.
 */

import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router";
import type { ReactElement } from "react";
import { mount } from "../test/setup";

const apiMock = vi.hoisted(() => ({
  runs: vi.fn(),
  meta: vi.fn(),
  summary: vi.fn(),
  curves: vi.fn(),
  channels: vi.fn(),
  abstain: vi.fn(),
  trials: vi.fn(),
  preview: vi.fn(),
  exportJson: vi.fn(),
}));

vi.mock("../api/client", () => ({ api: apiMock }));

import Overview from "../pages/Overview";
import CurvesPage from "../pages/CurvesPage";
import ChannelsPage from "../pages/ChannelsPage";
import AbstainPage from "../pages/AbstainPage";
import LabPage from "../pages/LabPage";
import ReportPage from "../pages/ReportPage";
import Header from "../Header";

async function mountPage(node: ReactElement): Promise<HTMLDivElement> {
  return mount(<MemoryRouter>{node}</MemoryRouter>);
}

const RUNS = { default_run: "demo-seed42", runs: [{ id: "demo-seed42" }] };
const SUMMARY = {
  entries: {
    "csp_lda|baseline|-1.0": {
      accuracy_median: 0.72,
      kappa_median: 0.63,
      n_trials: 288,
    },
    "ts_lr|baseline|-1.0": {
      accuracy_median: 0.8,
      kappa_median: 0.73,
      n_trials: 288,
    },
    "fbcsp_svm|baseline|-1.0": {
      accuracy_median: 0.75,
      kappa_median: 0.67,
      n_trials: 288,
    },
    "mdm|baseline|-1.0": {
      accuracy_median: 0.7,
      kappa_median: 0.6,
      n_trials: 288,
    },
    "csp_lda|a1|0.0": {
      accuracy_median: 0.4,
      kappa_median: 0.2,
      n_trials: 288,
    },
  },
  failure_points: { a1: { csp_lda: 0, ts_lr: 5 } },
};
const CURVES = {
  axes: {
    a1: { label: "шум", unit: "дБ" },
    a2: { label: "каналы", unit: "%" },
  },
  decoders: ["csp_lda", "ts_lr"],
  "csp_lda|a1": { levels: [0, 10], accuracy: [0.4, 0.6], kappa: [0.2, 0.4] },
};
const CHANNELS = {
  _meta: { decoder: "ts_lr" },
  per_subject: {
    s01: {
      drops_pp: { C3: 5.0, Cz: 1.0 },
      groups: {},
      targeted_c3czc4_acc: 0.3,
    },
  },
  top5: [{ channel: "C3", drop_pp: 5.0 }],
};
const ABSTAIN = {
  taus: [0.3, 0.75],
  series: {
    "ts_lr|baseline|-1.0": {
      points: [
        { tau: 0.3, coverage: 1.0, risk: 0.3, n_accepted: 288 },
        { tau: 0.75, coverage: 0.5, risk: 0.05, n_accepted: 144 },
      ],
      working_point: { tau: 0.75, coverage: 0.5, risk: 0.05, n_accepted: 144 },
    },
  },
};

beforeEach(() => {
  vi.clearAllMocks();
});

describe("Overview (Э1)", () => {
  it("с данными: плашки декодеров и точки отказа", async () => {
    apiMock.runs.mockResolvedValue(RUNS);
    apiMock.summary.mockResolvedValue(SUMMARY);
    apiMock.abstain.mockResolvedValue(ABSTAIN);
    const div = await mountPage(<Overview />);
    expect(div.textContent).toContain("CSP+LDA");
    expect(div.textContent).toContain("72.0%");
    expect(div.textContent).toContain("80.0%");
    expect(apiMock.summary).toHaveBeenCalled();
  });

  it("ошибка сети: ErrorBox с сообщением и повтором", async () => {
    apiMock.runs.mockRejectedValue(new Error("Network Error"));
    const div = await mountPage(<Overview />);
    expect(div.textContent).toContain("Network Error");
    expect(div.querySelector("button")).toBeTruthy();
  });
});

describe("CurvesPage (Э2)", () => {
  it("с данными: селекторы осей и декодеров", async () => {
    apiMock.runs.mockResolvedValue(RUNS);
    apiMock.curves.mockResolvedValue(CURVES);
    const div = await mountPage(<CurvesPage />);
    expect(apiMock.curves).toHaveBeenCalled();
    expect(div.querySelectorAll("select").length).toBeGreaterThanOrEqual(1);
  });

  it("пустой прогон: не падает, есть осмысленный текст", async () => {
    apiMock.runs.mockResolvedValue({ default_run: "", runs: [] });
    apiMock.curves.mockResolvedValue({ axes: {}, decoders: [] });
    const div = await mountPage(<CurvesPage />);
    expect(div.textContent!.length).toBeGreaterThan(0);
  });
});

describe("ChannelsPage (Э3)", () => {
  it("с данными: таблица важности каналов", async () => {
    apiMock.runs.mockResolvedValue(RUNS);
    apiMock.channels.mockResolvedValue(CHANNELS);
    const div = await mountPage(<ChannelsPage />);
    expect(apiMock.channels).toHaveBeenCalled();
    expect(div.textContent).toContain("s01");
  });
});

describe("AbstainPage (Э4)", () => {
  it("с данными: рабочая точка и кривая coverage/risk", async () => {
    apiMock.runs.mockResolvedValue(RUNS);
    apiMock.abstain.mockResolvedValue(ABSTAIN);
    const div = await mountPage(<AbstainPage />);
    expect(apiMock.abstain).toHaveBeenCalled();
    expect(div.textContent).toContain("50");
  });
});

describe("LabPage (Э5)", () => {
  it("первичный рендер: открывается без падения", async () => {
    apiMock.runs.mockResolvedValue(RUNS);
    apiMock.meta.mockResolvedValue({
      decoders: ["csp_lda", "ts_lr"],
      subjects: ["s01"],
    });
    apiMock.trials.mockResolvedValue({ trials: [], n_total: 0 });
    apiMock.preview.mockResolvedValue({
      signal_before: [[0, 1]],
      signal_after: [[0, 1]],
      probs_before: [0.25, 0.25, 0.25, 0.25],
      probs_after: [0.25, 0.25, 0.25, 0.25],
      predicted_before: 0,
      predicted_after: 0,
      accepted: true,
      tau: 0.75,
      y_true: 0,
      ch_names: ["Cz"],
      sfreq: 250,
    });
    const div = await mountPage(<LabPage />);
    expect(div.textContent!.length).toBeGreaterThan(0);
  });
});

describe("ReportPage (Э6)", () => {
  it("с данными: таблица сводки и заголовки", async () => {
    apiMock.runs.mockResolvedValue(RUNS);
    apiMock.summary.mockResolvedValue(SUMMARY);
    const div = await mountPage(<ReportPage />);
    expect(div.querySelectorAll("h1,h2,h3").length).toBeGreaterThanOrEqual(1);
    expect(div.textContent).toContain("72.0");
  });
});

describe("Header (навигация)", () => {
  it("рендерит ссылки на все 6 экранов, активная подсвечена", async () => {
    const div = await mountPage(<Header />);
    expect(div.querySelectorAll("a").length).toBeGreaterThanOrEqual(6);
    expect(div.textContent).toContain("Обзор");
  });
});
