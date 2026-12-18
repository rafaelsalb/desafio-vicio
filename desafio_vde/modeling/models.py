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
from dataclasses import dataclass, replace
import hashlib
import json
from pathlib import Path
from typing import Literal

import numpy as np
from scipy.optimize import minimize
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from desafio_vde import scoring
from desafio_vde.cache import CACHE_TEXT_CLEANING
from desafio_vde.config import PROJ_ROOT
from desafio_vde.features import clean_topic_text
from desafio_vde.hierarchy import lift_to_theme, standardize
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
    FrozenBM25Index,
    FrozenTfidfIndex,
    bm25_scores,
    fit_bm25_index,
    fit_tfidf_index,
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
DEFAULT_CARDS_PATH: Path = PROJ_ROOT / "references" / "temas_enriquecidos" / "fichas.jsonl"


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
            suffix = " — sugerir fora" if "militar" in disc_src.lower() else ""
            reasons.append(f"disciplina_origem fora da taxonomia ({disc_src or 'vazia'}){suffix}")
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


def _apply_dup_title_guardrail(
    data: CaseData, pred: Predictions, twins_cache: PerDataCache
) -> Predictions:
    """Apply the zero-parameter duplicate-title guardrail on top of existing guardrails."""
    twins = twins_cache.get(data, lambda: duplicate_title_twins(data))
    triggered = dup_title_unconfirmed(data, pred.candidate_ids[:, 0], twins)
    blocked = pred.blocked | triggered
    reasons = tuple(
        reason if was_blocked else (DUP_TITLE_REASON if trig else "")
        for was_blocked, reason, trig in zip(pred.blocked, pred.reasons, triggered, strict=True)
    )
    return replace(pred, blocked=blocked, reasons=reasons)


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
        return _apply_dup_title_guardrail(data, self._base.predict(data), self._twins)


def _load_ficha_docs(data: CaseData, cards_path: Path) -> list[str]:
    """One document per level-1 theme with the ``termos_distintivos`` of its subtree."""
    l1_order = [int(data.candidate_ids[c]) for c in np.flatnonzero(data.hierarchy.level == 1)]
    children_of_l1: dict[int, set[int]] = {tid: {tid} for tid in l1_order}
    for child, parent in data.parents.items():
        if int(parent) in children_of_l1:
            children_of_l1[int(parent)].add(int(child))
    cards = {
        int(row["tema_id"]): row
        for row in (
            json.loads(line)
            for line in cards_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        )
    }
    return [
        " ".join(t for tid in sorted(children_of_l1[l1]) for t in cards[tid]["termos_distintivos"])
        for l1 in l1_order
    ]


def cached_bm25_ficha(
    data: CaseData,
    cards_path: Path,
    *,
    k1: float = BM25_DEFAULT[0],
    b: float = BM25_DEFAULT[1],
    analyzer: str = "word",
    ngram_range: tuple[int, int] = (1, 1),
    idf_corpus: str = "combined",
) -> np.ndarray:
    """Per-question standardized BM25+ over ``fichas.jsonl``, stored in ``data.score_cache``."""
    params = {
        "analyzer": analyzer,
        "ngram_range": list(ngram_range),
        "k1": float(k1),
        "b": float(b),
        "idf_corpus": idf_corpus,
        "text_cleaning": CACHE_TEXT_CLEANING,
        "cards_sha256": hashlib.sha256(cards_path.read_bytes()).hexdigest(),
    }
    return data.score_cache.get_or_compute(
        "z_bm25_ficha",
        params,
        lambda: standardize(
            bm25_scores(
                data.texts,
                _load_ficha_docs(data, cards_path),
                k1=k1,
                b=b,
                analyzer=analyzer,
                ngram_range=ngram_range,
                idf_corpus=idf_corpus,
            )
        ),
    )


@dataclass(frozen=True)
class _FrozenE34Lexical:
    """Frozen inductive scorers fitted on the reference corpus for streaming inference."""

    bm25_w12: FrozenBM25Index
    bm25_ch: FrozenBM25Index
    tfidf_e4: FrozenTfidfIndex
    bm25_ficha: FrozenBM25Index


def _concat_ficha_feature(pool: RerankerPool, z_ficha: np.ndarray) -> np.ndarray:
    """Append ``z_bm25_ficha`` to ``pool.X_pairs`` for the top-15 level-1 candidates."""
    pos = np.searchsorted(pool.l1_cols, pool.top15_cand_col)
    rows = np.arange(pool.X_pairs.shape[0])[:, None]
    return np.concatenate([pool.X_pairs, z_ficha[rows, pos][..., None]], axis=-1)


class E34NullLexReranker:
    """Listwise softmax over the top-15 pool + 1 scalar null logit ``s0`` (Spec 012).

    Purely lexical (zero embeddings): combines E12's 5 generic features with ``z_bm25_ficha``
    (BM25+ word (1,1) over reviewed ``termos_distintivos`` in ``fichas.jsonl``) and includes an
    absorbing null/OOD logit ``s0`` in the softmax denominator, plus E17 duplicate-title
    guardrails. Caches ``z_bm25_ficha`` in ``ScoreCache`` and freezes the lexical IDF indices at
    ``fit`` time so streaming inference matches batch inference (Spec 013).
    """

    name = "e34-null-lex"
    uses_labels = True
    confidence_is_probability = True
    feature_names: tuple[str, ...] = (*FEATURE_NAMES, "z_bm25_ficha")

    def __init__(self, C: float = RERANKER_C, cards_path: Path = DEFAULT_CARDS_PATH) -> None:
        self.C = C
        self.cards_path = cards_path
        self._base = E12Reranker(C=C)
        self._twins = PerDataCache()
        self._pairs_cache = PerDataCache()
        self._frozen_cache = PerDataCache()
        self._fit_data: CaseData | None = None
        self._fitted: tuple[StandardScaler, np.ndarray, float] | None = None

    def _pairs(self, data: CaseData) -> np.ndarray:
        """Top-15 pool feature tensor ``(questions, 15, 6)``, cached per ``CaseData``."""

        def compute() -> np.ndarray:
            pool = self._base.pool(data)
            z_ficha = cached_bm25_ficha(data, self.cards_path)
            return _concat_ficha_feature(pool, z_ficha)

        return self._pairs_cache.get(data, compute)

    def _frozen_lexical(self, ref_data: CaseData) -> _FrozenE34Lexical:
        """Build/reuse frozen inductive scorers from ``ref_data`` (Spec 013)."""

        def build() -> _FrozenE34Lexical:
            k1, b = BM25_DEFAULT
            subtree_docs = subtree_paths(ref_data.candidates)
            ficha_docs = _load_ficha_docs(ref_data, self.cards_path)
            return _FrozenE34Lexical(
                bm25_w12=fit_bm25_index(
                    subtree_docs, ref_data.texts, k1=k1, b=b, analyzer="word", ngram_range=(1, 2)
                ),
                bm25_ch=fit_bm25_index(
                    subtree_docs,
                    ref_data.texts,
                    k1=k1,
                    b=b,
                    analyzer="char_wb",
                    ngram_range=(3, 5),
                ),
                tfidf_e4=fit_tfidf_index(subtree_docs, ref_data.texts),
                bm25_ficha=fit_bm25_index(
                    ficha_docs, ref_data.texts, k1=k1, b=b, analyzer="word", ngram_range=(1, 1)
                ),
            )

        return self._frozen_cache.get(ref_data, build)

    def _inductive_pool_and_pairs(self, data: CaseData) -> tuple[RerankerPool, np.ndarray]:
        """Score unseen ``CaseData`` (e.g. single-question streaming) using frozen IDF indices."""
        assert self._fit_data is not None
        frozen = self._frozen_lexical(self._fit_data)
        pool = build_reranker_pool(
            data.questions,
            data.topics,
            score_matrices=(
                frozen.bm25_w12.score(data.texts),
                frozen.bm25_ch.score(data.texts),
                frozen.tfidf_e4.score(data.texts),
            ),
        )
        z_ficha = standardize(frozen.bm25_ficha.score(data.texts))
        return pool, _concat_ficha_feature(pool, z_ficha)

    @property
    def coefficients(self) -> dict[str, float]:
        """Standardized feature weights and scalar null logit ``s0_null`` of the last ``fit``."""
        if self._fitted is None:
            raise RuntimeError(f"{self.name}: fit before reading coefficients")
        _, w, s0 = self._fitted
        out = dict(zip(self.feature_names, np.round(w, 4).tolist(), strict=True))
        out["s0_null"] = round(s0, 4)
        return out

    def fit(self, data: CaseData, train_ids: Sequence[str]) -> "E34NullLexReranker":
        """Fit listwise weights and absorbing null logit ``s0`` on ``train_ids``."""
        self._fit_data = data
        n_feat = len(self.feature_names)
        X_all = self._pairs(data)
        rows = data.questions.index.get_indexer(train_ids)
        X = X_all[rows]
        Y = pair_labels(data, self._base.pool(data), train_ids).astype(bool)
        Y_ext = np.concatenate([Y, (~Y.any(axis=1))[:, None]], axis=1)

        scaler = StandardScaler().fit(X.reshape(-1, n_feat))
        Z = scaler.transform(X.reshape(-1, n_feat)).reshape(X.shape)

        def objective(params: np.ndarray) -> tuple[float, np.ndarray]:
            w, s0 = params[:n_feat], params[n_feat]
            s_ext = np.concatenate([Z @ w, np.full((len(Z), 1), s0)], axis=1)
            s_ext = s_ext - s_ext.max(axis=1, keepdims=True)
            p = np.exp(s_ext)
            p /= p.sum(axis=1, keepdims=True)
            mass = np.clip((p * Y_ext).sum(axis=1), 1e-15, 1.0)
            diff = p - (p * Y_ext) / mass[:, None]
            grad_w = np.einsum("nj,njf->f", diff[:, :TOP_K_RERANK], Z)
            grad_s0 = float(diff[:, TOP_K_RERANK].sum())
            loss = self.C * float(-np.log(mass).sum()) + 0.5 * float(w @ w)
            grad = np.concatenate([self.C * grad_w + w, [self.C * grad_s0]])
            return loss, grad

        res = minimize(objective, np.zeros(n_feat + 1), jac=True, method="L-BFGS-B")
        if not res.success:
            raise RuntimeError(f"{self.name} optimization failed: {res.message}")
        self._fitted = (scaler, res.x[:n_feat], float(res.x[n_feat]))
        return self

    def predict(self, data: CaseData) -> Predictions:
        """Predict normalized probabilities over the top-15 pool and apply guardrails."""
        if self._fitted is None:
            raise RuntimeError(f"{self.name}: fit before predict")
        scaler, w, s0 = self._fitted
        n_feat = len(self.feature_names)
        if data is self._fit_data:
            pool = self._base.pool(data)
            X_all = self._pairs(data)
        else:
            pool, X_all = self._inductive_pool_and_pairs(data)
        Z = scaler.transform(X_all.reshape(-1, n_feat)).reshape(X_all.shape)
        s_ext = np.concatenate([Z @ w, np.full((len(Z), 1), s0)], axis=1)
        s_ext = s_ext - s_ext.max(axis=1, keepdims=True)
        exp_s = np.exp(s_ext)
        p_cand = exp_s[:, :TOP_K_RERANK] / exp_s.sum(axis=1, keepdims=True)

        order = np.argsort(-p_cand, axis=1, kind="stable")
        ids = pool.candidate_ids[np.take_along_axis(pool.top15_cand_col, order, axis=1)]
        ranked = np.take_along_axis(p_cand, order, axis=1)
        blocked, reasons = guardrails(data, ids[:, 0])
        pred = Predictions(
            data.questions.index, ids, ranked, ranked[:, 0].copy(), blocked, reasons
        )
        return _apply_dup_title_guardrail(data, pred, self._twins)
