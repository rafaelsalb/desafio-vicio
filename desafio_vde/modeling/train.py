"""Pairwise L2 logistic reranker (E12) and LOO threshold calibration (Spec 001, Stage 5).

Approved by Rafael on 16/12/2026: builds the top-15 level-1 candidate pool from
``E8 RRF (k = 60, subárvore, w_alt = 1.0) + E1a``, extracts 5 generic *a priori* features
(per-question z-scores of ``BM25 word (1,2)``, ``BM25 char_wb (3,5)`` and ``E4 TF-IDF``,
raw ``E4 TF-IDF`` support, and soft ``disciplina_origem`` signal), fits an L2 logistic
regression (``C = 1.0``), and calibrates the publication threshold for 95% precision strictly
on out-of-fold 100-fold grouped LOO probabilities.
"""

from dataclasses import dataclass
import re

from loguru import logger
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
import typer

from desafio_vde import scoring
from desafio_vde.dataset import load_folha_verdade, load_questoes, load_temas
from desafio_vde.features import question_text
from desafio_vde.hierarchy import build_hierarchy, lift_to_theme, standardize
from desafio_vde.retrieval import (
    BM25_DEFAULT,
    RRF_K,
    bm25_scores,
    rrf_scores,
    subtree_paths,
    tfidf_scores,
)

app = typer.Typer()

TOP_K_RERANK: int = 15
RERANKER_C: float = 1.0
TARGET_PRECISION: float = 0.95
MIN_TRAIN_PUB: int = 10
FEATURE_NAMES: tuple[str, ...] = (
    "z_bm25_word12",
    "z_bm25_char",
    "z_tfidf_e4",
    "raw_tfidf_e4",
    "disc_signal",
)
# Derived without labels from the 14 disciplina_origem values audited in Pre-Stage 4:
# recent exams fold "Penal" and "Direito Penal - Legislação Especial" into "Direito Penal".
IN_TREE_DISCIPLINE_MAP: dict[str, frozenset[str]] = {
    "Processo Penal": frozenset({"Processo Penal"}),
    "Direito Processual Penal": frozenset({"Processo Penal"}),
    "Criminologia": frozenset({"Criminologia"}),
    "Penal": frozenset({"Penal", "Direito Penal - Legislação Especial"}),
    "Direito Penal": frozenset({"Penal", "Direito Penal - Legislação Especial"}),
    "Direito Penal - Legislação Especial": frozenset(
        {"Penal", "Direito Penal - Legislação Especial"}
    ),
}
IMG_TAG_RE = re.compile(r"<img\b", re.IGNORECASE)


@dataclass(frozen=True)
class RerankerPool:
    """Top-15 level-1 candidate pool and 5 generic features for every question."""

    candidates: pd.DataFrame
    candidate_ids: np.ndarray
    l1_cols: np.ndarray
    top15_cand_col: np.ndarray
    X_pairs: np.ndarray
    has_img: np.ndarray
    disc_clean: np.ndarray
    unknown_disc: np.ndarray


@dataclass(frozen=True)
class TrainedReranker:
    """Fitted E12 pairwise reranker and LOO-calibrated publication threshold."""

    scaler: StandardScaler
    model: LogisticRegression
    threshold: float
    oof_p_top1: np.ndarray
    oof_hits: np.ndarray
    oof_blocked: np.ndarray


def has_discipline_conflict(disc_src: str, pred_disc: str) -> bool:
    """Whether a known in-tree ``disciplina_origem`` disagrees with ``pred_disc``."""
    return disc_src in IN_TREE_DISCIPLINE_MAP and pred_disc not in IN_TREE_DISCIPLINE_MAP[disc_src]


def build_reranker_pool(questions: pd.DataFrame, topics: pd.DataFrame) -> RerankerPool:
    """Compute E8 RRF top-15 level-1 candidates, 5 generic features and guardrail flags."""
    candidates = topics[topics.nivel > 0]
    candidate_ids = candidates.index.to_numpy()
    parents = scoring.parent_map(topics)
    hierarchy = build_hierarchy(candidates, parents)
    l1_cols = np.flatnonzero(hierarchy.level == 1)

    texts = [question_text(q) for q in questions.itertuples()]
    subtree_docs = subtree_paths(candidates)
    k1, b = BM25_DEFAULT

    bm25_w12 = bm25_scores(texts, subtree_docs, k1=k1, b=b, analyzer="word", ngram_range=(1, 2))
    bm25_ch = bm25_scores(texts, subtree_docs, k1=k1, b=b, analyzer="char_wb", ngram_range=(3, 5))
    tfidf_e4 = tfidf_scores(texts, subtree_docs)

    e8_e1a = lift_to_theme(rrf_scores([bm25_w12, bm25_ch, tfidf_e4], k=RRF_K), hierarchy)
    top15_l1_pos = np.argsort(-e8_e1a[:, l1_cols], axis=1, kind="stable")[:, :TOP_K_RERANK]
    top15_cand_col = l1_cols[top15_l1_pos]

    lifted_w12 = lift_to_theme(bm25_w12, hierarchy)[:, l1_cols]
    lifted_ch = lift_to_theme(bm25_ch, hierarchy)[:, l1_cols]
    lifted_tfidf = lift_to_theme(tfidf_e4, hierarchy)[:, l1_cols]

    feat_z_w12 = standardize(lifted_w12)
    feat_z_ch = standardize(lifted_ch)
    feat_z_tfidf = standardize(lifted_tfidf)

    has_img = np.array(
        [
            bool(IMG_TAG_RE.search(str(raw) if pd.notna(raw) else ""))
            for raw in questions["enunciado_html"]
        ],
        dtype=bool,
    )
    disc_clean = questions["disciplina_origem"].fillna("").astype(str).str.strip().to_numpy()
    unknown_disc = np.array([d not in IN_TREE_DISCIPLINE_MAP for d in disc_clean], dtype=bool)

    cand_disc_l1 = candidates["disciplina"].astype(str).to_numpy()[l1_cols]
    disc_signal_l1 = np.zeros((len(questions), len(l1_cols)), dtype=float)
    for i, d_src in enumerate(disc_clean):
        if d_src in IN_TREE_DISCIPLINE_MAP:
            allowed = IN_TREE_DISCIPLINE_MAP[d_src]
            disc_signal_l1[i] = np.array([1.0 if cd in allowed else -1.0 for cd in cand_disc_l1])

    row_grid = np.arange(len(questions))[:, None]
    X_pairs = np.stack(
        [
            feat_z_w12[row_grid, top15_l1_pos],
            feat_z_ch[row_grid, top15_l1_pos],
            feat_z_tfidf[row_grid, top15_l1_pos],
            lifted_tfidf[row_grid, top15_l1_pos],
            disc_signal_l1[row_grid, top15_l1_pos],
        ],
        axis=-1,
    )

    return RerankerPool(
        candidates=candidates,
        candidate_ids=candidate_ids,
        l1_cols=l1_cols,
        top15_cand_col=top15_cand_col,
        X_pairs=X_pairs,
        has_img=has_img,
        disc_clean=disc_clean,
        unknown_disc=unknown_disc,
    )


def build_pair_labels(
    pool: RerankerPool,
    questions: pd.DataFrame,
    topics: pd.DataFrame,
    truth: pd.DataFrame,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Flatten top-15 candidate pairs and binary hit labels for all rows in ``truth``."""
    row_of = {qid: idx for idx, qid in enumerate(questions.index)}
    truth_rows = np.array([row_of[qid] for qid in truth.index], dtype=int)
    parents = scoring.parent_map(topics)

    X_truth = pool.X_pairs[truth_rows].reshape(-1, len(FEATURE_NAMES))
    cand_cols = pool.top15_cand_col[truth_rows].reshape(-1)
    q_groups = np.repeat(np.arange(len(truth)), TOP_K_RERANK)
    y_truth = np.zeros(len(X_truth), dtype=int)

    for i, (_, row) in enumerate(truth.iterrows()):
        if row["fora_da_taxonomia"]:
            continue
        valid = scoring.valid_topics(row)
        for k_pos in range(TOP_K_RERANK):
            flat_idx = i * TOP_K_RERANK + k_pos
            tid = int(pool.candidate_ids[cand_cols[flat_idx]])
            if scoring.is_correct(tid, valid, parents):
                y_truth[flat_idx] = 1

    return truth_rows, X_truth, y_truth, q_groups


def select_threshold_for_target(
    train_scores: np.ndarray,
    train_hits: np.ndarray,
    train_blocked: np.ndarray,
    *,
    target: float = TARGET_PRECISION,
    min_pub: int = MIN_TRAIN_PUB,
) -> float:
    """Lowest threshold publishing ``>= min_pub`` unblocked items with precision ``>= target``."""
    allowed = ~train_blocked
    if int(allowed.sum()) < min_pub:
        return float(np.inf)
    scores_al = train_scores[allowed]
    hits_al = train_hits[allowed]
    for threshold in np.sort(np.unique(scores_al)):
        selected = scores_al >= threshold
        if int(selected.sum()) < min_pub:
            break
        if float(hits_al[selected].mean()) >= target:
            return float(threshold)
    return float(np.inf)


def fit_reranker(
    pool: RerankerPool,
    questions: pd.DataFrame,
    topics: pd.DataFrame,
    truth: pd.DataFrame,
    *,
    C: float = RERANKER_C,
    target_precision: float = TARGET_PRECISION,
    min_pub: int = MIN_TRAIN_PUB,
) -> TrainedReranker:
    """Fit E12 on ``truth`` and calibrate the publication threshold via grouped 100-fold LOO."""
    truth_rows, X_truth, y_truth, q_groups = build_pair_labels(pool, questions, topics, truth)
    cand_cols_truth = pool.top15_cand_col[truth_rows]
    cand_disc = pool.candidates["disciplina"].astype(str).to_numpy()

    n_truth = len(truth)
    oof_p_top1 = np.zeros(n_truth, dtype=float)
    oof_hits = np.zeros(n_truth, dtype=bool)
    oof_blocked = np.zeros(n_truth, dtype=bool)

    for i in range(n_truth):
        tr_mask = q_groups != i
        te_mask = q_groups == i
        scaler_loo = StandardScaler()
        clf_loo = LogisticRegression(C=C, max_iter=1000)
        clf_loo.fit(scaler_loo.fit_transform(X_truth[tr_mask]), y_truth[tr_mask])
        p_te = clf_loo.predict_proba(scaler_loo.transform(X_truth[te_mask]))[:, 1]

        ord_te = np.argsort(-p_te, kind="stable")
        top1_pos = int(ord_te[0])
        oof_p_top1[i] = float(p_te[top1_pos])
        oof_hits[i] = bool(y_truth[te_mask][top1_pos] == 1)

        q_row = truth_rows[i]
        pred_disc = cand_disc[cand_cols_truth[i, top1_pos]]
        oof_blocked[i] = bool(
            pool.has_img[q_row]
            or pool.unknown_disc[q_row]
            or has_discipline_conflict(pool.disc_clean[q_row], pred_disc)
        )

    threshold = select_threshold_for_target(
        oof_p_top1, oof_hits, oof_blocked, target=target_precision, min_pub=min_pub
    )

    scaler_full = StandardScaler()
    model_full = LogisticRegression(C=C, max_iter=1000)
    model_full.fit(scaler_full.fit_transform(X_truth), y_truth)

    return TrainedReranker(
        scaler=scaler_full,
        model=model_full,
        threshold=threshold,
        oof_p_top1=oof_p_top1,
        oof_hits=oof_hits,
        oof_blocked=oof_blocked,
    )


def score_reranker(
    reranker: TrainedReranker, pool: RerankerPool
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Score all top-15 candidate pairs and return ``(probs, top1_col, top2_col, p_top1)``."""
    n_q = pool.X_pairs.shape[0]
    flat_probs = reranker.model.predict_proba(
        reranker.scaler.transform(pool.X_pairs.reshape(-1, len(FEATURE_NAMES)))
    )[:, 1]
    probs_top15 = flat_probs.reshape(n_q, TOP_K_RERANK)
    order = np.argsort(-probs_top15, axis=1, kind="stable")
    row_idx = np.arange(n_q)
    top1_col = pool.top15_cand_col[row_idx, order[:, 0]]
    top2_col = pool.top15_cand_col[row_idx, order[:, 1]]
    p_top1 = probs_top15[row_idx, order[:, 0]]
    return probs_top15, top1_col, top2_col, p_top1


@app.command()
def main() -> None:
    """Fit E12 on ``data/raw/`` and log standardized coefficients and LOO calibration."""
    questions, topics, truth = load_questoes(), load_temas(), load_folha_verdade()
    pool = build_reranker_pool(questions, topics)
    reranker = fit_reranker(pool, questions, topics, truth)
    coefs = dict(zip(FEATURE_NAMES, np.round(reranker.model.coef_[0], 4), strict=True))
    logger.info(f"E12 LOO top-1 hits: {int(reranker.oof_hits.sum())}/{len(truth)}")
    logger.info(f"E12 LOO threshold (target {TARGET_PRECISION:.0%}): {reranker.threshold:.4f}")
    logger.info(f"E12 standardized coefficients (C={RERANKER_C}): {coefs}")


if __name__ == "__main__":
    app()
