"""The current models behind the common ``Model`` interface (Spec 003, Stage 2).

Promoted from ``notebooks/1.2-ra-spec003-estrutura-multimodelos.ipynb`` after Rafael approved
Stage 2 on 16/12/2026: the label-free rankers ``TfidfBaseline`` and ``E8RrfE1a`` and the
``E12Reranker`` approved in Spec 001, plus the ``revisar`` guardrails shared by every model.
Stage 3 (approved on the same day) added ``confidence_is_probability`` and the public
``E12Reranker.use_pool``, ``fitted`` and ``coefficients``. Stage 4 (approved on the same day)
added ``cached_tfidf`` and ``cached_bm25`` so the three models share cached score matrices.
"""

from collections.abc import Callable, Sequence
import copy
from dataclasses import replace
from typing import Literal

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from desafio_vde import scoring
from desafio_vde.cache import CACHE_TEXT_CLEANING
from desafio_vde.features import clean_topic_text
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
# Fixed a priori in Spec 004 (Stage 2): motivo of the zero-parameter duplicate-title guardrail.
DUP_TITLE_REASON: str = "titulo_duplicado_entre_disciplinas"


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


def _topic_docs(data: CaseData, docs: Literal["topic_paths", "subtree_paths"]) -> list[str]:
    if docs == "topic_paths":
        return topic_paths(data.candidates)
    if docs == "subtree_paths":
        return subtree_paths(data.candidates)
    raise ValueError(f"unknown topic document view: {docs}")


def cached_tfidf(
    data: CaseData,
    *,
    docs: Literal["topic_paths", "subtree_paths"],
    analyzer: str = "char_wb",
    ngram_range: tuple[int, int] = (3, 5),
) -> np.ndarray:
    """TF-IDF cosine score matrix, read from ``data.score_cache`` when enabled."""
    params = {
        "docs": docs,
        "analyzer": analyzer,
        "ngram_range": list(ngram_range),
        "strip_accents": "unicode",
        "sublinear_tf": True,
        "text_cleaning": CACHE_TEXT_CLEANING,
    }
    return data.score_cache.get_or_compute(
        "tfidf",
        params,
        lambda: tfidf_scores(
            data.texts, _topic_docs(data, docs), analyzer=analyzer, ngram_range=ngram_range
        ),
    )


def cached_bm25(
    data: CaseData,
    *,
    docs: Literal["topic_paths", "subtree_paths"],
    k1: float = BM25_DEFAULT[0],
    b: float = BM25_DEFAULT[1],
    analyzer: str = "word",
    ngram_range: tuple[int, int] = (1, 1),
    idf_corpus: str = "combined",
) -> np.ndarray:
    """BM25+ score matrix, read from ``data.score_cache`` when enabled."""
    params = {
        "docs": docs,
        "k1": float(k1),
        "b": float(b),
        "analyzer": analyzer,
        "ngram_range": list(ngram_range),
        "idf_corpus": idf_corpus,
        "text_cleaning": CACHE_TEXT_CLEANING,
    }
    return data.score_cache.get_or_compute(
        "bm25",
        params,
        lambda: bm25_scores(
            data.texts,
            _topic_docs(data, docs),
            k1=k1,
            b=b,
            analyzer=analyzer,
            ngram_range=ngram_range,
            idf_corpus=idf_corpus,
        ),
    )


def _subtree_score_matrices(data: CaseData) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The three subtree lexical score matrices shared by E8 and E12."""
    k1, b = BM25_DEFAULT
    return (
        cached_bm25(data, docs="subtree_paths", k1=k1, b=b, analyzer="word", ngram_range=(1, 2)),
        cached_bm25(
            data, docs="subtree_paths", k1=k1, b=b, analyzer="char_wb", ngram_range=(3, 5)
        ),
        cached_tfidf(data, docs="subtree_paths"),
    )


class TfidfBaseline(ScoreMatrixModel):
    """Spec 001 baseline: TF-IDF of the question text against the topic path."""

    name = "tfidf-baseline"

    def scores(self, data: CaseData) -> np.ndarray:
        return cached_tfidf(data, docs="topic_paths")


class E8RrfE1a(ScoreMatrixModel):
    """E8 RRF (k = 60) of BM25 word (1,2), BM25 char_wb (3,5) and TF-IDF on subtree docs + E1a."""

    name = "e8-rrf-e1a"

    def scores(self, data: CaseData) -> np.ndarray:
        fused = rrf_scores(_subtree_score_matrices(data), k=RRF_K)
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
        return self._pool.get(
            data,
            lambda: build_reranker_pool(
                data.questions, data.topics, score_matrices=_subtree_score_matrices(data)
            ),
        )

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


def duplicate_title_twins(data: CaseData) -> dict[int, tuple[int, ...]]:
    """Active topics whose cleaned title (Spec 002) appears in more than one topic, to their twins."""
    cleaned = data.candidates.titulo.map(clean_topic_text).str.strip().str.lower()
    twins: dict[int, tuple[int, ...]] = {}
    for _, group in data.candidates.groupby(cleaned):
        if len(group) > 1:
            ids = [int(t) for t in group.index]
            for tid in ids:
                twins[tid] = tuple(other for other in ids if other != tid)
    return twins


def dup_title_unconfirmed(
    data: CaseData,
    top1_ids: np.ndarray,
    twins: dict[int, tuple[int, ...]],
) -> np.ndarray:
    """Zero-parameter E17 trigger (Spec 004, Stage 2): top-1 is in a duplicate-title pair and
    ``IN_TREE_DISCIPLINE_MAP[disciplina_origem]`` does not uniquely exclude its twin(s).
    """
    triggered = np.zeros(len(top1_ids), dtype=bool)
    for i, (disc_src, tid) in enumerate(zip(data.source_discipline, top1_ids, strict=True)):
        tid_int = int(tid)
        if tid_int not in twins:
            continue
        pred_disc = data.topic_discipline[tid_int]
        twin_discs = {data.topic_discipline[t] for t in twins[tid_int]}
        allowed = IN_TREE_DISCIPLINE_MAP.get(disc_src, frozenset())
        excludes_twins = (pred_disc in allowed) and allowed.isdisjoint(twin_discs)
        triggered[i] = not excludes_twins
    return triggered


class E17DupTitleReranker:
    """E12 + zero-parameter unconfirmed duplicate-title guardrail (Spec 004, Stage 2)."""

    name = "e17-dup-title"
    uses_labels = True
    confidence_is_probability = True

    def __init__(self, C: float = RERANKER_C) -> None:
        self.C = C
        self._base = E12Reranker(C=C)
        self._twins = PerDataCache()

    @property
    def coefficients(self) -> dict[str, float]:
        """Standardized coefficients of the underlying E12 reranker."""
        return self._base.coefficients

    def fit(self, data: CaseData, train_ids: Sequence[str]) -> "E17DupTitleReranker":
        """Fit the underlying E12 reranker on ``train_ids`` (the guardrail has zero parameters)."""
        self._base = copy.copy(self._base).fit(data, train_ids)
        return self

    def predict(self, data: CaseData) -> Predictions:
        """E12 predictions with unconfirmed duplicate-title top-1 predictions routed to revisar."""
        pred = self._base.predict(data)
        twins = self._twins.get(data, lambda: duplicate_title_twins(data))
        triggered = dup_title_unconfirmed(data, pred.candidate_ids[:, 0], twins)
        blocked = pred.blocked | triggered
        reasons = tuple(
            reason if was_blocked else (DUP_TITLE_REASON if trig else "")
            for was_blocked, reason, trig in zip(
                pred.blocked, pred.reasons, triggered, strict=True
            )
        )
        return replace(pred, blocked=blocked, reasons=reasons)
