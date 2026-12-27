"""The models that the protocol declares. Each returns the probability that a CVE enters KEV by day 30.

Protocol: docs/research/kev-30-days-protocol.md
"""

from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import replace
from datetime import date
from itertools import pairwise
from typing import Any

import numpy as np
from numpy.typing import NDArray
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, MaxAbsScaler

from sentinel.forecasting.listing import (
    ListingModel,
    Outcome,
    categories,
    log_odds,
    numbers,
    outcome_known_on,
)
from sentinel.research.dataset import Example

Probabilities = NDArray[np.float64]
Predict = Callable[[Sequence[Example]], Probabilities]
Fit = Callable[[Sequence[Example], int], Predict]

# A category that is rarer than this in the training data says too little.
_MIN_CATEGORY_COUNT = 50
_INNER_BLOCKS = 4


def outcomes(examples: Iterable[Example]) -> NDArray[np.int64]:
    return np.array([example.outcome is Outcome.LISTED for example in examples], dtype=np.int64)


def known_before(examples: Iterable[Example], day: date) -> list[Example]:
    """The examples whose outcome was certain when this day began."""
    return [
        item
        for item in examples
        if outcome_known_on(item.published_on) <= day and item.outcome is not Outcome.PENDING
    ]


def complete_days(examples: Sequence[Example]) -> list[Example]:
    """The examples from before the first one without an outcome.

    Later days have only listed CVEs so far, and would teach a model that every CVE is listed.
    """
    first_open = min(
        (item.published_on for item in examples if item.outcome is Outcome.PENDING), default=date.max
    )
    return [item for item in examples if item.published_on < first_open]


def base_rate(train: Sequence[Example], seed: int) -> Predict:
    share = float(outcomes(train).mean())
    return lambda examples: np.full(len(examples), share)


def calibrated_epss(train: Sequence[Example], seed: int) -> Predict:
    """The benchmark: EPSS, turned into this target by a logistic regression on its log-odds."""
    typical, model = _fit_calibration(train)
    return lambda examples: _positive(model.predict_proba(_epss_column(examples, typical)))


def _fit_calibration(train: Sequence[Example]) -> tuple[float, Any]:
    typical = float(np.median([log_odds(item.epss) for item in train if item.epss is not None]))
    return typical, LogisticRegression(alpha=0.0).fit(_epss_column(train, typical), outcomes(train))


def _epss_column(examples: Sequence[Example], typical: float) -> NDArray[np.float64]:
    return np.array([[typical if item.epss is None else log_odds(item.epss)] for item in examples])


def logistic(train: Sequence[Example], seed: int) -> Predict:
    return _predict(*_best(train, _regressions()))


def _regressions() -> list[Any]:
    return [
        make_pipeline(MaxAbsScaler(), LogisticRegression(alpha=penalty, max_iter=5000))
        for penalty in (100.0, 30.0, 10.0, 3.0, 1.0, 0.3)
    ]


def export_logistic(train: Sequence[Example], version: str, dataset_sha256: str) -> ListingModel:
    """The logistic regression as plain numbers, which the application can evaluate itself."""
    encoder, (scaler, regression) = _best(train, _regressions())
    weights = regression.coef_[0] / scaler.scale_
    typical, calibration = _fit_calibration(train)
    return ListingModel(
        version=version,
        dataset_sha256=dataset_sha256,
        trained_until=str(max(item.published_on for item in train)),
        intercept=float(regression.intercept_[0]),
        weights=dict(zip(encoder.names, weights.tolist(), strict=True)),
        benchmark_intercept=float(calibration.intercept_[0]),
        benchmark_weight=float(calibration.coef_[0][0]),
        typical_epss=typical,
        base_rate=float(outcomes(train).mean()),
    )


def boosted_trees(train: Sequence[Example], seed: int) -> Predict:
    candidates = [
        make_pipeline(
            FunctionTransformer(_dense, accept_sparse=True),
            HistGradientBoostingClassifier(
                learning_rate=0.05,
                max_iter=rounds,
                max_leaf_nodes=leaves,
                min_samples_leaf=50,
                l2_regularization=1.0,
                early_stopping=False,
                random_state=seed,
            ),
        )
        for rounds in (50, 100, 200)
        for leaves in (3, 8)
    ]
    return _predict(*_best(train, candidates))


def _predict(encoder: "_Encoder", model: Any) -> Predict:
    return lambda examples: _positive(model.predict_proba(encoder.encode(examples)))


def without_exploitation(fit: Fit) -> Fit:
    """The same model, blind to CISA's own assessment."""

    def blind(examples: Sequence[Example]) -> list[Example]:
        return [replace(item, exploitation="") for item in examples]

    def fit_blind(train: Sequence[Example], seed: int) -> Predict:
        predict = fit(blind(train), seed)
        return lambda examples: predict(blind(examples))

    return fit_blind


def _dense(encoded: Any) -> NDArray[np.float32]:
    dense: NDArray[np.float32] = encoded.astype(np.float32).toarray()
    return dense


def _best(train: Sequence[Example], candidates: Sequence[Any]) -> tuple["_Encoder", Any]:
    """Fit the candidate that did best on later parts of the training data."""
    splits = [
        (_Encoder(earlier), earlier, later)
        for earlier, later in _inner_splits(train)
        if outcomes(earlier).any()
    ]
    prepared = [
        (encoder.encode(earlier), outcomes(earlier), encoder.encode(later), outcomes(later))
        for encoder, earlier, later in splits
    ]

    def loss(model: Any) -> float:
        return sum(
            log_loss(
                y_later, _positive(model.fit(x, y).predict_proba(x_later)), labels=[0, 1], normalize=False
            )
            for x, y, x_later, y_later in prepared
        )

    best = min(candidates, key=loss) if prepared else candidates[0]
    encoder = _Encoder(train)
    return encoder, best.fit(encoder.encode(train), outcomes(train))


def _inner_splits(train: Sequence[Example]) -> list[tuple[list[Example], list[Example]]]:
    """Each part of the training period but the first, with what was known before it began."""
    days = [item.published_on.toordinal() for item in train]
    edges = np.linspace(min(days), max(days) + 1, _INNER_BLOCKS + 1).astype(int)
    return [
        (
            known_before(train, date.fromordinal(start)),
            [item for item in train if start <= item.published_on.toordinal() < end],
        )
        for start, end in pairwise(edges[1:].tolist())
    ]


class _Encoder:
    """Turns examples into numbers. It learns the categories from the training data only."""

    def __init__(self, train: Sequence[Example]) -> None:
        counts = Counter(name for item in train for name in categories(item))
        self._kept = {name for name, count in counts.items() if count >= _MIN_CATEGORY_COUNT}
        self._vectorizer = DictVectorizer(dtype=np.float64)
        self._vectorizer.fit([self._row(item) for item in train])

    @property
    def names(self) -> list[str]:
        return list(self._vectorizer.get_feature_names_out())

    def encode(self, examples: Sequence[Example]) -> Any:
        """A sparse matrix, because most columns are categories."""
        return self._vectorizer.transform([self._row(item) for item in examples])

    def _row(self, item: Example) -> dict[str, float]:
        return numbers(item) | {name: 1.0 for name in categories(item) if name in self._kept}


def _positive(probabilities: NDArray[np.float64]) -> Probabilities:
    column: Probabilities = probabilities[:, 1]
    return column
