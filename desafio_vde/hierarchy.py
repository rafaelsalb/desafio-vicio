"""Topic hierarchy helpers and parent-backoff rules (Spec 001, Stage 1).

Approved by Rafael on 15/12/2026: ``E1a`` (``lift_to_theme``) and ``E1c`` (``expected_hit``)
plus zero-variance-safe score standardization and entropy-based softmax temperature calibration.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class TopicHierarchy:
    """Adjacency structures over the candidate topics (level > 0)."""

    level: np.ndarray
    parent_col: np.ndarray
    cover: np.ndarray
    family: np.ndarray


def build_hierarchy(candidates: pd.DataFrame, parents: dict[int, int]) -> TopicHierarchy:
    """Build ``cover`` (scoring equivalence) and ``family`` (theme + children) matrices."""
    candidate_ids = candidates.index.to_numpy()
    position = {int(topic_id): j for j, topic_id in enumerate(candidate_ids)}
    level = candidates.nivel.to_numpy()
    parent_col = np.array([position.get(parents.get(int(t)), -1) for t in candidate_ids])

    cover = np.eye(len(candidate_ids))
    family = np.eye(len(candidate_ids))
    for j, p in enumerate(parent_col):
        if p >= 0:
            cover[j, p] = cover[p, j] = 1
            family[j, p] = 1
    return TopicHierarchy(level=level, parent_col=parent_col, cover=cover, family=family)


def standardize(scores: np.ndarray) -> np.ndarray:
    """Per-question z-scores across candidates; zero-variance rows become all zeros."""
    mean = scores.mean(axis=1, keepdims=True)
    std = scores.std(axis=1, keepdims=True)
    return np.where(std > 0, (scores - mean) / np.where(std > 0, std, 1.0), 0.0)


def softmax_weights(
    scores: np.ndarray,
    temperature: float,
    prior: np.ndarray | None = None,
) -> np.ndarray:
    """Weights ``∝ exp((z + prior) / temperature)`` per question."""
    logits = standardize(scores)
    if prior is not None:
        logits = logits + prior
    logits = logits / temperature
    logits -= logits.max(axis=1, keepdims=True)
    weights = np.exp(logits)
    return weights / weights.sum(axis=1, keepdims=True)


def effective_candidates(weights: np.ndarray) -> np.ndarray:
    """``exp(entropy)`` per question: 1 when concentrated, k when split equally among k."""
    entropy = -(weights * np.log(np.where(weights > 0, weights, 1))).sum(axis=1)
    return np.exp(entropy)


def temperature_for(scores: np.ndarray, target: float) -> float:
    """Bisection for the softmax temperature whose median effective candidates equals ``target``."""
    low, high = np.log(0.01), np.log(100.0)
    for _ in range(60):
        middle = (low + high) / 2
        median = np.median(effective_candidates(softmax_weights(scores, np.exp(middle))))
        low, high = (middle, high) if median < target else (low, middle)
    return float(np.exp((low + high) / 2))


def lift_to_theme(scores: np.ndarray, hierarchy: TopicHierarchy) -> np.ndarray:
    """E1a: replace every subtheme score by lifting its max into the parent theme."""
    lifted = scores.copy()
    for j in np.flatnonzero(hierarchy.level == 2):
        p = hierarchy.parent_col[j]
        lifted[:, p] = np.maximum(lifted[:, p], scores[:, j])
    lifted[:, hierarchy.level == 2] = -np.inf
    return lifted


def expected_hit(weights: np.ndarray, hierarchy: TopicHierarchy) -> np.ndarray:
    """E1c: expected hit probability under the case scoring rule (``weights @ cover``)."""
    return weights @ hierarchy.cover
