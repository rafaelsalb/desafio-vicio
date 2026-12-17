"""The current models behind the common ``Model`` interface (Spec 003, Stage 2).

Promoted from ``notebooks/1.2-ra-spec003-estrutura-multimodelos.ipynb`` after Rafael approved
Stage 2 on 16/12/2026: the label-free rankers ``TfidfBaseline`` and ``E8RrfE1a`` and the
``E12Reranker`` approved in Spec 001, plus the ``revisar`` guardrails shared by every model.
Stage 3 (approved on the same day) added ``confidence_is_probability`` and the public
``E12Reranker.use_pool``, ``fitted`` and ``coefficients``.
"""

from collections.abc import Callable, Sequence
from dataclasses import replace

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from desafio_vde import scoring
from desafio_vde.hierarchy import lift_to_theme
from desafio_vde.modeling.base import CaseData, Predictions, predictions_from_scores
from desafio_vde.modeling.train import (
    FEATURE_NAMES,
    IN_TREE_DISCIPLINE_MAP,
    RERANKER_C,
    TOP_K_RERANK,
    RerankerPool,
    build_reranker_pool,
    has_discipline_conflict,
)
from desafio_vde.retrieval import (
    BM25_DEFAULT,
    RRF_K,
    bm25_scores,
    rrf_scores,
    subtree_paths,
    tfidf_scores,
    topic_paths,
)

# Fixed a priori in Spec 003 (Stage 2): the depth of E12's top-15, so every model returns
# Predictions of the same shape; enough for the evaluator's top-5 and the runner-up in motivo.
PREDICTION_DEPTH: int = TOP_K_RERANK


class PerDataCache:
    """A label-free value computed once per ``CaseData``; shallow copies of a model share it."""

    def __init__(self) -> None:
        self._data: CaseData | None = None
        self._value = None

    def get(self, data: CaseData, compute: Callable[[], object]):
        """The value for ``data``, computing it only when ``data`` is not the cached one."""
        if self._data is not data:
            self._data, self._value = data, compute()
        return self._value


def guardrails(data: CaseData, top1_ids: np.ndarray) -> tuple[np.ndarray, tuple[str, ...]]:
    """``revisar`` guardrails approved in Spec 001 for every question and its predicted topic.

    In order: image in the statement, missing or out-of-tree ``disciplina_origem``, and a
    conflict between ``disciplina_origem`` and the discipline of the predicted topic.
    """
    reasons = []
    for has_image, disc_src, topic_id in zip(
        data.has_image, data.source_discipline, top1_ids, strict=True
    ):
        pred_disc = data.topic_discipline[int(topic_id)]
        if has_image:
            reasons.append("enunciado contém imagem (<img>)")
        elif disc_src not in IN_TREE_DISCIPLINE_MAP:
            reasons.append(f"disciplina_origem fora da taxonomia ({disc_src or 'vazia'})")
        elif has_discipline_conflict(disc_src, pred_disc):
            reasons.append(
                f"conflito entre disciplina_origem ({disc_src}) e tema previsto ({pred_disc})"
            )
        else:
            reasons.append("")
    return np.array([reason != "" for reason in reasons]), tuple(reasons)


class ScoreMatrixModel:
    """Label-free ranker: a questions x candidates score matrix, computed once per ``CaseData``."""

    name = ""
    uses_labels = False
    confidence_is_probability = False  # a cosine or an RRF sum, not P(hit)

    def __init__(self, k: int = PREDICTION_DEPTH) -> None:
        self.k = k
        self._predictions = PerDataCache()

    def scores(self, data: CaseData) -> np.ndarray:
        """The (questions x candidates) score matrix."""
        raise NotImplementedError

    def fit(self, data: CaseData, train_ids: Sequence[str]) -> "ScoreMatrixModel":
        """Nothing to fit: the model uses no labels."""
        return self

    def predict(self, data: CaseData) -> Predictions:
        return self._predictions.get(data, lambda: self._rank(data))

    def _rank(self, data: CaseData) -> Predictions:
        ranked = predictions_from_scores(
            self.scores(data), data.questions.index, data.candidate_ids, k=self.k
        )
        blocked, reasons = guardrails(data, ranked.candidate_ids[:, 0])
        return replace(ranked, blocked=blocked, reasons=reasons)


class TfidfBaseline(ScoreMatrixModel):
    """Spec 001 baseline: TF-IDF of the question text against the topic path."""

    name = "tfidf-baseline"

    def scores(self, data: CaseData) -> np.ndarray:
        return tfidf_scores(data.texts, topic_paths(data.candidates))


class E8RrfE1a(ScoreMatrixModel):
    """E8 RRF (k = 60) of BM25 word (1,2), BM25 char_wb (3,5) and TF-IDF on subtree docs + E1a."""

    name = "e8-rrf-e1a"

    def scores(self, data: CaseData) -> np.ndarray:
        k1, b = BM25_DEFAULT
        docs = subtree_paths(data.candidates)
        fused = rrf_scores(
            [
                bm25_scores(data.texts, docs, k1=k1, b=b, analyzer="word", ngram_range=(1, 2)),
                bm25_scores(data.texts, docs, k1=k1, b=b, analyzer="char_wb", ngram_range=(3, 5)),
                tfidf_scores(data.texts, docs),
            ],
            k=RRF_K,
        )
        return lift_to_theme(fused, data.hierarchy)


def fit_pairwise(
    X: np.ndarray, y: np.ndarray, C: float
) -> tuple[StandardScaler, LogisticRegression]:
    """Standardize the pair features and fit the L2 logistic regression."""
    scaler = StandardScaler()
    model = LogisticRegression(C=C, max_iter=1000)
    model.fit(scaler.fit_transform(X), y)
    return scaler, model


def predict_pairwise(
    fitted: tuple[StandardScaler, LogisticRegression], X: np.ndarray
) -> np.ndarray:
    """Probability that each pair is a hit."""
    scaler, model = fitted
    return model.predict_proba(scaler.transform(X))[:, 1]


def pair_labels(data: CaseData, pool: RerankerPool, question_ids: Sequence[str]) -> np.ndarray:
    """(questions, 15) hit labels of the pool candidates; all zero for fora_da_taxonomia."""
    rows = data.questions.index.get_indexer(question_ids)
    labels = np.zeros((len(rows), TOP_K_RERANK), dtype=int)
    truth_rows = data.truth.loc[list(question_ids)].itertuples()
    for n, (row, label) in enumerate(zip(rows, truth_rows, strict=True)):
        if label.fora_da_taxonomia:
            continue
        valid = scoring.valid_topics(label)
        labels[n] = [
            scoring.is_correct(int(pool.candidate_ids[c]), valid, data.parents)
            for c in pool.top15_cand_col[row]
        ]
    return labels


class E12Reranker:
    """E12: pairwise L2 logistic reranker over the top-15 level-1 pool of E8 + E1a (Spec 001)."""

    name = "e12-reranker"
    uses_labels = True
    confidence_is_probability = True  # the logistic P(hit) of the top-1 pair

    def __init__(self, C: float = RERANKER_C) -> None:
        self.C = C
        self._pool = PerDataCache()
        self._fitted: tuple[StandardScaler, LogisticRegression] | None = None

    def pool(self, data: CaseData) -> RerankerPool:
        """Label-free pool, features and guardrail inputs, computed once per ``CaseData``."""
        return self._pool.get(data, lambda: build_reranker_pool(data.questions, data.topics))

    def use_pool(self, data: CaseData, pool: RerankerPool) -> "E12Reranker":
        """Use an already computed ``pool`` for ``data`` instead of building it again."""
        self._pool.get(data, lambda: pool)
        return self

    @property
    def fitted(self) -> tuple[StandardScaler, LogisticRegression]:
        """The standardizer and the logistic regression of the last ``fit``."""
        if self._fitted is None:
            raise RuntimeError(f"{self.name}: fit before reading the fitted model")
        return self._fitted

    @property
    def coefficients(self) -> dict[str, float]:
        """Standardized coefficients of the last ``fit``, rounded to 4 decimals, by feature."""
        coef = np.round(self.fitted[1].coef_[0], 4).tolist()
        return dict(zip(FEATURE_NAMES, coef, strict=True))

    def fit(self, data: CaseData, train_ids: Sequence[str]) -> "E12Reranker":
        """Fit on the pairs of ``train_ids`` only, in the given order."""
        pool = self.pool(data)
        rows = data.questions.index.get_indexer(train_ids)
        X = pool.X_pairs[rows].reshape(-1, len(FEATURE_NAMES))
        y = pair_labels(data, pool, train_ids).reshape(-1)
        self._fitted = fit_pairwise(X, y, self.C)
        return self

    def predict(self, data: CaseData) -> Predictions:
        """Rerank the 15 pool candidates of every question (stable sort, as ``score_reranker``)."""
        if self._fitted is None:
            raise RuntimeError(f"{self.name}: fit before predict")
        pool = self.pool(data)
        probs = predict_pairwise(self._fitted, pool.X_pairs.reshape(-1, len(FEATURE_NAMES)))
        probs = probs.reshape(len(data.questions), TOP_K_RERANK)
        order = np.argsort(-probs, axis=1, kind="stable")
        ids = pool.candidate_ids[np.take_along_axis(pool.top15_cand_col, order, axis=1)]
        ranked = np.take_along_axis(probs, order, axis=1)
        blocked, reasons = guardrails(data, ids[:, 0])
        return Predictions(
            data.questions.index, ids, ranked, ranked[:, 0].copy(), blocked, reasons
        )
