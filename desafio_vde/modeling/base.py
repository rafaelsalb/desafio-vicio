"""Case data, model interface and model outputs shared by every model (Spec 003).

Promoted from ``notebooks/1.2-ra-spec003-estrutura-multimodelos.ipynb``: ``Predictions`` after
Rafael approved Stage 1 on 16/12/2026, and ``CaseData``, ``Model``, ``take`` and ``concat``
after he approved Stage 2 on the same day. ``Model.confidence_is_probability`` was added in
Stage 3 and ``CaseData.score_cache`` in Stage 4 (both approved on the same day).
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import Protocol, runtime_checkable

import numpy as np
import pandas as pd

from desafio_vde import scoring
from desafio_vde.cache import DEFAULT_CACHE_DIR, ScoreCache, raw_data_hash
from desafio_vde.config import RAW_DATA_DIR
from desafio_vde.dataset import load_folha_verdade, load_questoes, load_temas
from desafio_vde.features import question_text
from desafio_vde.hierarchy import TopicHierarchy, build_hierarchy
from desafio_vde.modeling.train import IMG_TAG_RE


@dataclass(frozen=True)
class Predictions:
    """Ranked candidates for a set of questions (best first) plus the inputs of the decision."""

    question_ids: pd.Index
    candidate_ids: np.ndarray  # (n, k) topic ids
    scores: np.ndarray  # (n, k) model scores, same order
    confidence: np.ndarray  # (n,) value compared with the publication threshold
    blocked: np.ndarray  # (n,) guardrail flags that force revisar
    reasons: tuple[str, ...]  # motivo of each blocked row, "" otherwise

    def __post_init__(self) -> None:
        n = len(self.question_ids)
        if self.candidate_ids.ndim != 2 or self.candidate_ids.shape[0] != n:
            raise ValueError("candidate_ids must have one row per question")
        if self.scores.shape != self.candidate_ids.shape:
            raise ValueError("scores must have the same shape as candidate_ids")
        if self.confidence.shape != (n,) or self.blocked.shape != (n,) or len(self.reasons) != n:
            raise ValueError("confidence, blocked and reasons need one value per question")

    @property
    def k(self) -> int:
        """Number of candidates kept per question."""
        return self.candidate_ids.shape[1]

    def rows(self, question_ids) -> np.ndarray:
        """Positions of ``question_ids`` in these predictions; fails if any is missing."""
        positions = self.question_ids.get_indexer(question_ids)
        if (positions < 0).any():
            missing = list(pd.Index(question_ids)[positions < 0][:5])
            raise KeyError(f"questions missing from the predictions: {missing}")
        return positions


def predictions_from_scores(
    scores: np.ndarray,
    question_ids,
    candidate_ids: np.ndarray,
    *,
    k: int,
    confidence: np.ndarray | None = None,
    blocked: np.ndarray | None = None,
    reasons: tuple[str, ...] | None = None,
) -> Predictions:
    """Top-``k`` candidates of a (questions x candidates) score matrix.

    Sorts with the same stable ``argsort`` as ``ExperimentEvaluator``, so ties fall the same
    way. ``confidence`` defaults to the top score; nothing is blocked by default.
    """
    order = np.argsort(-scores, axis=1, kind="stable")[:, :k]
    ranked = np.take_along_axis(scores, order, axis=1)
    n = len(scores)
    return Predictions(
        question_ids=pd.Index(question_ids),
        candidate_ids=np.asarray(candidate_ids)[order],
        scores=ranked,
        confidence=ranked[:, 0].copy() if confidence is None else confidence,
        blocked=np.zeros(n, dtype=bool) if blocked is None else blocked,
        reasons=("",) * n if reasons is None else reasons,
    )


def take(predictions: Predictions, question_ids: Sequence[str]) -> Predictions:
    """The rows of ``question_ids``, in that order."""
    rows = predictions.rows(question_ids)
    return Predictions(
        predictions.question_ids[rows],
        predictions.candidate_ids[rows],
        predictions.scores[rows],
        predictions.confidence[rows],
        predictions.blocked[rows],
        tuple(predictions.reasons[r] for r in rows),
    )


def concat(parts: Sequence[Predictions]) -> Predictions:
    """Rows of all ``parts``, in order."""
    return Predictions(
        parts[0].question_ids.append([p.question_ids for p in parts[1:]]),
        np.concatenate([p.candidate_ids for p in parts]),
        np.concatenate([p.scores for p in parts]),
        np.concatenate([p.confidence for p in parts]),
        np.concatenate([p.blocked for p in parts]),
        tuple(reason for p in parts for reason in p.reasons),
    )


@dataclass(frozen=True, eq=False)
class CaseData:
    """The three case files, loaded once, with the label-free views every model shares.

    Each view is computed on first use and kept. Only ``truth`` holds labels: models read it in
    ``fit``, and only for ``train_ids``.
    """

    questions: pd.DataFrame
    topics: pd.DataFrame
    truth: pd.DataFrame
    score_cache: ScoreCache = field(default_factory=ScoreCache.disabled)

    @classmethod
    def load(
        cls,
        raw_dir: Path = RAW_DATA_DIR,
        *,
        cache_dir: Path | None = DEFAULT_CACHE_DIR,
    ) -> "CaseData":
        """The case files in ``raw_dir``, with disk score-matrix caching enabled by default."""
        cache = (
            ScoreCache.disabled()
            if cache_dir is None
            else ScoreCache(cache_dir, data_hash=raw_data_hash(raw_dir))
        )
        return cls(
            load_questoes(raw_dir / "questoes.jsonl"),
            load_temas(raw_dir / "temas.csv"),
            load_folha_verdade(raw_dir / "folha_verdade.csv"),
            score_cache=cache,
        )

    @cached_property
    def candidates(self) -> pd.DataFrame:
        """Topics a model can predict (levels 1 and 2)."""
        return self.topics[self.topics.nivel > 0]

    @cached_property
    def candidate_ids(self) -> np.ndarray:
        return self.candidates.index.to_numpy()

    @cached_property
    def parents(self) -> dict[int, int]:
        return scoring.parent_map(self.topics)

    @cached_property
    def hierarchy(self) -> TopicHierarchy:
        return build_hierarchy(self.candidates, self.parents)

    @cached_property
    def texts(self) -> list[str]:
        """Cleaned question texts (Spec 002, L5b)."""
        return [question_text(q) for q in self.questions.itertuples()]

    @cached_property
    def has_image(self) -> np.ndarray:
        """Whether each question's ``enunciado_html`` has an ``<img>`` tag."""
        raw = self.questions["enunciado_html"]
        return np.array(
            [bool(IMG_TAG_RE.search(str(r) if pd.notna(r) else "")) for r in raw], dtype=bool
        )

    @cached_property
    def source_discipline(self) -> np.ndarray:
        """``disciplina_origem`` without surrounding spaces, ``""`` when missing."""
        return self.questions["disciplina_origem"].fillna("").astype(str).str.strip().to_numpy()

    @cached_property
    def topic_discipline(self) -> dict[int, str]:
        """Discipline of every candidate topic."""
        return {int(t): str(d) for t, d in self.candidates["disciplina"].items()}


@runtime_checkable
class Model(Protocol):
    """Any classifier: fit on labelled questions, then rank candidates for every question.

    ``fit`` changes the model and returns it (as in scikit-learn); the loops in
    ``desafio_vde.modeling.validation`` fit a shallow copy, so the caller's model never changes.
    """

    name: str
    uses_labels: bool  # False: fit ignores train_ids, so grouped_loo calls predict once
    # True when confidence is a probability of a top-1 hit, so make comparar shows its log-loss.
    # Declared by each model from its definition: a cosine in [0, 1] is not a probability.
    confidence_is_probability: bool

    def fit(self, data: CaseData, train_ids: Sequence[str]) -> "Model":
        """Fit on the labels of ``train_ids`` only and return the model itself."""
        ...

    def predict(self, data: CaseData) -> Predictions:
        """Ranked candidates, confidence and guardrails for every question in ``data``."""
        ...
