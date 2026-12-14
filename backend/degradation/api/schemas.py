"""Pydantic-схемы API (контракт, T5.0). Отсюда генерируется openapi.json → schema.d.ts."""

from __future__ import annotations

from pydantic import BaseModel, Field


class Health(BaseModel):
    status: str
    version: str
    artifacts_found: bool
    n_runs: int


class Meta(BaseModel):
    datasets: list[str]
    decoders: list[str]
    axes: list[dict[str, object]] = Field(description="оси деградации: id, label, unit, levels")
    default_seed: int
    versions: dict[str, str]


class RunInfo(BaseModel):
    id: str
    has_summary: bool
    has_config: bool


class RunsList(BaseModel):
    runs: list[RunInfo]
    default_run: str | None


class MetricsPoint(BaseModel):
    accuracy: float
    kappa: float
    macro_f1: float
    ci_lo: float
    ci_hi: float
    n: int


class SummaryEntry(BaseModel):
    accuracy_median: float
    accuracy_mean: float
    accuracy_min: float
    accuracy_max: float
    accuracy_ci_lo: float
    accuracy_ci_hi: float
    kappa_median: float
    macro_f1_median: float
    n_subjects: int
    n_trials: int


class Summary(BaseModel):
    run_id: str
    entries: dict[str, SummaryEntry] = Field(description="ключ: decoder|axis|level")
    failure_points: dict[str, dict[str, float | None]]


class Curves(BaseModel):
    run_id: str
    decoders: list[str]
    axes: dict[str, dict[str, object]]
    series: dict[str, dict[str, object]] = Field(
        description="ключ: decoder|axis → levels/accuracy/kappa"
    )


class ChannelImportance(BaseModel):
    run_id: str
    decoder: str
    per_subject: dict[str, dict[str, object]]
    top5: list[dict[str, object]]


class AbstainPoint(BaseModel):
    tau: float
    coverage: float
    risk: float
    n_accepted: int


class AbstainSeries(BaseModel):
    points: list[AbstainPoint]
    working_point: AbstainPoint | None


class Abstain(BaseModel):
    run_id: str
    taus: list[float]
    series: dict[str, AbstainSeries] = Field(description="ключ: decoder|axis|level")


class TrialRow(BaseModel):
    trial_idx: int
    y_true: int
    predicted: int
    confidence: float


class TrialsPage(BaseModel):
    run_id: str
    subject: str
    total: int
    trials: list[TrialRow]


class PreviewRequest(BaseModel):
    run_id: str
    trial_idx: int = Field(ge=0)
    axis: str
    level: float
    tau: float = 0.75
    decoder: str = "csp_lda"
    subject: str = "s01"


class PreviewResponse(BaseModel):
    signal_before: list[list[float]]
    signal_after: list[list[float]]
    probs_before: list[float]
    probs_after: list[float]
    predicted_before: int
    predicted_after: int
    accepted: bool
    tau: float
    y_true: int
    ch_names: list[str]
    sfreq: float


class ErrorBody(BaseModel):
    error: str
    detail: str
