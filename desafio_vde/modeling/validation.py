"""Grouped LOO, nested LOO and threshold calibration for any ``Model`` (Spec 003, Stage 2).

Promoted from ``notebooks/1.2-ra-spec003-estrutura-multimodelos.ipynb`` after Rafael approved
Stage 2 on 16/12/2026. Every loop fits a shallow copy of the model (which shares its label-free
cache), so the caller's model never changes, and ``ids`` restricts a loop to a subset of the
labelled questions, so a model can run an inner LOO on its own training questions.
"""

from collections.abc import Sequence
import copy

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold

from desafio_vde import scoring
from desafio_vde.evaluation import FoldSelection
from desafio_vde.modeling.base import CaseData, Model, Predictions, concat, take
from desafio_vde.modeling.train import (
    MIN_TRAIN_PUB,
    TARGET_PRECISION,
    select_threshold_for_target,
)

# Copied from Spec 001 (GroupKFold(5) in the nested LOO of E12): out-of-sample confidence on the
# training questions of each outer fold, to choose the threshold without optimism.
INNER_FOLDS: int = 5


def top1_hits(predictions: Predictions, data: CaseData) -> np.ndarray:
    """Top-1 hit of every (labelled) question in ``predictions``; fora questions never hit."""
    labels = data.truth.loc[predictions.question_ids].itertuples()
    return np.array(
        [
            (not label.fora_da_taxonomia)
            and scoring.is_correct(int(t), scoring.valid_topics(label), data.parents)
            for t, label in zip(predictions.candidate_ids[:, 0], labels, strict=True)
        ],
        dtype=bool,
    )


def grouped_loo(model: Model, data: CaseData, ids: Sequence[str] | None = None) -> Predictions:
    """Out-of-sample predictions of the labelled questions ``ids`` (all by default).

    One question_id is left out per fold. A model that uses no labels predicts once.
    """
    ids = data.truth.index if ids is None else pd.Index(ids)
    model = copy.copy(model)
    if not model.uses_labels:
        return take(model.fit(data, ids[:0]).predict(data), ids)
    return concat([take(model.fit(data, ids.drop(qid)).predict(data), [qid]) for qid in ids])


def groupkfold_by_l1(
    model: Model,
    data: CaseData,
    ids: Sequence[str] | None = None,
    *,
    n_splits: int = INNER_FOLDS,
) -> Predictions:
    """Out-of-sample predictions grouped by level-1 central theme (100% unseen L1 per fold).

    Out-of-taxonomy rows get distinct negative group IDs (``-1, -2, ...``) so ``GroupKFold``
    distributes them evenly across validation and training folds (Spec 013).
    """
    ids = data.truth.index if ids is None else pd.Index(ids)
    groups = []
    fora_group = 0
    for _, row in data.truth.loc[ids].iterrows():
        if row["fora_da_taxonomia"]:
            fora_group -= 1
            groups.append(fora_group)
        else:
            tid = int(row["tema_central_id"])
            while data.topics.loc[tid, "nivel"] > 1:
                tid = data.parents[tid]
            groups.append(tid)
    model = copy.copy(model)
    if not model.uses_labels:
        return take(model.fit(data, ids[:0]).predict(data), ids)
    gkf = GroupKFold(n_splits=n_splits)
    parts = [
        take(model.fit(data, ids[fit_idx]).predict(data), ids[val_idx])
        for fit_idx, val_idx in gkf.split(np.zeros(len(ids)), groups=np.array(groups))
    ]
    return take(concat(parts), ids)


def calibrate_threshold(
    loo: Predictions,
    data: CaseData,
    *,
    target: float = TARGET_PRECISION,
    min_pub: int = MIN_TRAIN_PUB,
) -> float:
    """Publication threshold chosen on out-of-sample predictions (``select_threshold_for_target``)."""
    return select_threshold_for_target(
        loo.confidence, top1_hits(loo, data), loo.blocked, target=target, min_pub=min_pub
    )


def nested_folds(
    model: Model,
    data: CaseData,
    ids: Sequence[str] | None = None,
    *,
    inner_folds: int = INNER_FOLDS,
) -> list[FoldSelection]:
    """``FoldSelection`` of every outer grouped-LOO fold over ``ids`` (all labelled by default).

    For a model with labels, the training side's confidence comes from an inner
    ``GroupKFold(inner_folds)`` over the training questions, and the held-out question is scored
    by the model fitted on all of them. For a label-free model, the training side is simply the
    other questions.
    """
    ids = data.truth.index if ids is None else pd.Index(ids)
    model = copy.copy(model)
    if not model.uses_labels:
        loo = grouped_loo(model, data, ids)
        hits = top1_hits(loo, data)
        others = [np.arange(len(ids)) != i for i in range(len(ids))]
        return [
            FoldSelection(
                loo.confidence[o],
                hits[o],
                loo.blocked[o],
                float(loo.confidence[i]),
                bool(hits[i]),
                bool(loo.blocked[i]),
            )
            for i, o in enumerate(others)
        ]
    inner_cv = GroupKFold(n_splits=inner_folds)
    folds = []
    for qid in ids:
        train = ids.drop(qid)
        splits = inner_cv.split(np.zeros(len(train)), groups=ids.get_indexer(train))
        inner = concat(
            [take(model.fit(data, train[fit]).predict(data), train[val]) for fit, val in splits]
        )
        inner = take(inner, train)
        outer = take(model.fit(data, train).predict(data), [qid])
        folds.append(
            FoldSelection(
                train_confidence=inner.confidence,
                train_hits=top1_hits(inner, data),
                train_blocked=inner.blocked,
                test_confidence=float(outer.confidence[0]),
                test_hit=bool(top1_hits(outer, data)[0]),
                test_blocked=bool(outer.blocked[0]),
            )
        )
    return folds
