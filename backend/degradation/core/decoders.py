"""Декодеры MI: CSP+LDA, FBCSP+SVM, римановы MDM и TS+LR.

Все декодеры — sklearn.Pipeline, fit только на train (ТЗ §2.3, риск R2).
CSP реализован самостоятельно (без mne в рантайме, ADR-0001): решение задачи
обобщённых собственных векторов для ковариаций классов через scipy.linalg.eigh.
pyriemann обёрнут в классы-адаптеры, совместимые со sklearn Pipeline.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from scipy import linalg, signal
from sklearn.base import BaseEstimator, ClassifierMixin, TransformerMixin, clone
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.pipeline import Pipeline
from sklearn.svm import SVC

# ---------------------------------------------------------------------------
# CSP: собственная реализация (mne в рантайме запрещён ADR-0001)
# ---------------------------------------------------------------------------


class CSP(TransformerMixin, BaseEstimator):
    """Common Spatial Patterns для 2+ классов (one-vs-rest, top-k компонент на класс).

    Строится на объединённой ковариации классов; для каждого класса берутся
    k/2 наибольших и k/2 наименьших собственных векторов (one-vs-rest).
    Признаки — лог-дисперсия проекций (n_trials, n_classes*k).
    """

    def __init__(self, n_components: int = 4) -> None:
        self.n_components = n_components

    def fit(self, x: np.ndarray, y: np.ndarray) -> CSP:
        """x: (n_trials, n_ch, n_times). Фильтры — one-vs-rest: eigh(C_class, C_rest)."""
        x = np.asarray(x, dtype=np.float64)
        self.classes_ = np.unique(y)
        covs = {}
        for c in self.classes_:
            xc = x[y == c]
            covs[c] = np.mean([np.cov(tr) for tr in xc], axis=0)

        def reg(cov: np.ndarray) -> np.ndarray:
            return cov + 1e-10 * np.eye(cov.shape[0]) * np.trace(cov) / cov.shape[0]

        filters_all: list[np.ndarray] = []
        k2 = max(self.n_components // 2, 1)
        for c in self.classes_:
            others = [cc for cc in self.classes_ if cc != c]
            cov_rest = np.mean([covs[cc] for cc in others], axis=0)
            # обобщённая задача C_class w = λ C_rest w; края спектра — дискриминативны
            d, v = linalg.eigh(reg(covs[c]), reg(cov_rest))
            order = np.argsort(d)
            idx = np.concatenate([order[-k2:], order[:k2]])  # top и bottom
            filters_all.append(v[:, idx])
        self.filters_ = np.concatenate(filters_all, axis=1)  # (n_ch, n_classes*k)
        return self

    def transform(self, x: np.ndarray) -> np.ndarray:
        """Лог-дисперсия CSP-компонент: (n_trials, n_components_total)."""
        x = np.asarray(x, dtype=np.float64)
        if x.ndim != 3:
            raise ValueError("transform ожидает (n_trials, n_ch, n_times)")
        # проекция: filters_ (n_ch, k); выход (n_trials, k, n_times)
        proj = np.einsum("tcx,ck->tkx", x, self.filters_)
        var = np.var(proj, axis=-1)  # (n_trials, k)
        return np.log(var + 1e-10)


# ---------------------------------------------------------------------------
# Фильтр-банк: полосы FBCSP
# ---------------------------------------------------------------------------


class FilterBank(TransformerMixin, BaseEstimator):
    """Полосовая фильтрация по банку частот + сборка признаков вдоль оси каналов.

    Вход (n_trials, n_ch, n_times) → выход (n_trials, n_bands*n_ch, n_times).
    """

    def __init__(
        self,
        bands: Sequence[tuple[float, float]] = (
            (4, 8),
            (8, 12),
            (12, 16),
            (16, 20),
            (20, 24),
            (24, 28),
            (28, 32),
        ),
    ) -> None:
        self.bands = tuple(bands)

    def fit(self, x: np.ndarray, y: np.ndarray | None = None) -> FilterBank:
        sos_list = []
        for lo, hi in self.bands:
            sos_list.append(signal.butter(4, [lo, hi], btype="bandpass", fs=250.0, output="sos"))
        self.sos_list_ = np.asarray(sos_list)
        return self

    def transform(self, x: np.ndarray) -> np.ndarray:
        x = np.asarray(x, dtype=np.float64)
        outs = [signal.sosfiltfilt(sos, x, axis=-1) for sos in self.sos_list_]
        return np.concatenate(outs, axis=1)  # (n_trials, n_bands*n_ch, n_times)


# ---------------------------------------------------------------------------
# pyriemann-адаптеры (sklearn-совместимые)
# ---------------------------------------------------------------------------


class RiemannCov(TransformerMixin, BaseEstimator):
    """Ковариации по триалам через pyriemann (OAS-оценка), fit — no-op."""

    def __init__(self, estimator: str = "oas") -> None:
        self.estimator = estimator

    def fit(self, x: np.ndarray, y: np.ndarray | None = None) -> RiemannCov:
        return self

    def transform(self, x: np.ndarray) -> np.ndarray:
        from pyriemann.estimation import Covariances

        cov = Covariances(estimator=self.estimator)
        return np.asarray(cov.fit_transform(x))


class SklEstimatorWrapper(ClassifierMixin, BaseEstimator):
    """Обёртка pyriemann-классификаторов под sklearn API (fit/predict/predict_proba)."""

    def __init__(self, estimator: str = "mdm") -> None:
        self.estimator = estimator

    def fit(self, x: np.ndarray, y: np.ndarray) -> SklEstimatorWrapper:
        if self.estimator == "mdm":
            from pyriemann.classification import MDM

            self.model_ = MDM(metric="riemann")
        elif self.estimator == "ts_lr":
            from pyriemann.classification import TSClassifier

            self.model_ = TSClassifier(metric="riemann", tsupdate=True)
        else:
            raise ValueError(f"неизвестный estimator {self.estimator!r}")
        self.model_.fit(x, y)
        self.classes_ = np.asarray(self.model_.classes_)
        return self

    def predict(self, x: np.ndarray) -> np.ndarray:
        return np.asarray(self.model_.predict(x))

    def predict_proba(self, x: np.ndarray) -> np.ndarray:
        return np.asarray(self.model_.predict_proba(x))


# ---------------------------------------------------------------------------
# Фабрики пайплайнов
# ---------------------------------------------------------------------------


def make_csp_lda(n_components: int = 4) -> Pipeline:
    """CSP (по 4 компоненты на класс) → LDA."""
    return Pipeline(
        [("csp", CSP(n_components=n_components)), ("clf", LinearDiscriminantAnalysis())]
    )


def make_fbcsp_svm() -> Pipeline:
    """FilterBank → CSP → SVM-RBF; признаки отбираются L1-штрафом неявно (scale)."""
    return Pipeline(
        [
            ("fb", FilterBank()),
            ("csp", CSP(n_components=2)),
            ("clf", SVC(kernel="rbf", C=1.0, probability=True)),
        ]
    )


def make_mdm() -> Pipeline:
    """Ковариации (OAS) → риманов MDM."""
    return Pipeline(
        [("cov", RiemannCov(estimator="oas")), ("clf", SklEstimatorWrapper(estimator="mdm"))]
    )


def make_ts_lr() -> Pipeline:
    """Ковариации → TangentSpace → LogisticRegression."""
    return Pipeline(
        [("cov", RiemannCov(estimator="oas")), ("clf", SklEstimatorWrapper(estimator="ts_lr"))]
    )


DECODERS: dict[str, Pipeline] = {
    "csp_lda": make_csp_lda(),
    "fbcsp_svm": make_fbcsp_svm(),
    "mdm": make_mdm(),
    "ts_lr": make_ts_lr(),
}

DECODER_NAMES: tuple[str, ...] = ("csp_lda", "fbcsp_svm", "mdm", "ts_lr")


def make_decoder(name: str) -> Pipeline:
    """Создать свежий пайплайн декодера по имени."""
    if name == "csp_lda":
        return make_csp_lda()
    if name == "fbcsp_svm":
        return make_fbcsp_svm()
    if name == "mdm":
        return make_mdm()
    if name == "ts_lr":
        return make_ts_lr()
    raise ValueError(f"неизвестный декодер {name!r}; доступные: {DECODER_NAMES}")


__all__ = [
    "CSP",
    "FilterBank",
    "RiemannCov",
    "SklEstimatorWrapper",
    "make_csp_lda",
    "make_fbcsp_svm",
    "make_mdm",
    "make_ts_lr",
    "make_decoder",
    "DECODERS",
    "DECODER_NAMES",
    "clone",
]
