"""Offline loader, integrity validator and helpers for versioned embeddings (Spec 006).

Promoted from ``notebooks/1.5-ra-spec006-representacao-temas.ipynb`` (Spec 006, Req. 5).
This module never imports ``torch`` or ``sentence_transformers``: ``make publicacao`` and
notebooks read precomputed ``.npy`` matrices from ``references/embeddings/`` with SHA-256
verification against ``metadata.json`` and ``data/raw/``. Generating or refreshing those
matrices happens only through ``scripts/build_embeddings.py`` (``make embeddings``).
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re

import numpy as np
import pandas as pd

from desafio_vde.cache import raw_data_hash
from desafio_vde.config import PROJ_ROOT
from desafio_vde.features import clean_topic_text
from desafio_vde.modeling.base import CaseData
from desafio_vde.modeling.models import E8RrfE1a
from desafio_vde.retrieval import subtree_paths

DEFAULT_EMBEDDINGS_DIR: Path = PROJ_ROOT / "references" / "embeddings"
MODEL_NAME: str = "intfloat/multilingual-e5-small"
MODEL_REVISION: str = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
QUERY_PREFIX: str = "query: "
PASSAGE_PREFIX: str = "passage: "
SEED_MARGIN_PCT: float = 75.0
MAX_SEEDS_PER_TOPIC: int = 5
EMBEDDINGS_SCHEMA_VERSION: int = 1

# Derived without labels from temas.csv descricao column (331 boilerplate, 20 empty, 20 prose).
BOILERPLATE_DESC_RE = re.compile(r"^Subtema de .*?\bPath:\s*.*$", re.DOTALL)


@dataclass(frozen=True)
class VersionedEmbeddings:
    """Validated L2-normalized embedding matrices loaded offline from ``references/embeddings/``."""

    questions: np.ndarray
    topics: np.ndarray
    centroids: np.ndarray
    metadata: dict


def clean_topic_description(raw: object) -> str:
    """Return cleaned prose description, or empty string for missing/boilerplate text."""
    if raw is None or (isinstance(raw, float) and np.isnan(raw)):
        return ""
    text = str(raw).strip()
    if not text or BOILERPLATE_DESC_RE.match(text):
        return ""
    return clean_topic_text(text)


def subtree_paths_with_descriptions(candidates: pd.DataFrame) -> list[str]:
    """E4 subtree paths extended with each topic's non-boilerplate cleaned description (Spec 006)."""
    base_docs = subtree_paths(candidates)
    out: list[str] = []
    for doc, raw_desc in zip(base_docs, candidates["descricao"], strict=True):
        desc = clean_topic_description(raw_desc)
        out.append(f"{doc} {desc}".strip() if desc else doc)
    return out


def select_e8_seeds(
    data: CaseData,
    *,
    margin_pct: float = SEED_MARGIN_PCT,
    max_per_topic: int = MAX_SEEDS_PER_TOPIC,
) -> tuple[dict[int, list[str]], pd.DataFrame, float]:
    """Select label-free E8 seeds strictly above ``margin_pct`` capped at ``max_per_topic``."""
    pred_e8 = E8RrfE1a().fit(data, []).predict(data)
    margins = pred_e8.scores[:, 0] - pred_e8.scores[:, 1]
    cutoff = float(np.percentile(margins, margin_pct))
    top1_ids = pred_e8.candidate_ids[:, 0].astype(int)

    rows = [
        {"question_id": qid, "tema_id": int(tid), "margin": float(margin)}
        for qid, tid, margin in zip(data.questions.index, top1_ids, margins, strict=True)
        if margin > cutoff
    ]
    raw_df = pd.DataFrame(rows).sort_values(
        ["tema_id", "margin", "question_id"], ascending=[True, False, True]
    )
    seeds_by_topic = {
        int(tid): grp["question_id"].head(max_per_topic).tolist()
        for tid, grp in raw_df.groupby("tema_id", sort=True)
    }
    return seeds_by_topic, raw_df, cutoff


def compute_centroids(
    q_emb: np.ndarray,
    question_ids: pd.Index,
    l1_topic_ids: np.ndarray,
    seeds_by_topic: dict[int, list[str]],
    *,
    exclude_qids: set[str] | None = None,
) -> np.ndarray:
    """(n_l1, dim) L2-normalized seed centroids; zero vector for unseeded topics."""
    excl = exclude_qids or set()
    row_of = {qid: i for i, qid in enumerate(question_ids)}
    cents = np.zeros((len(l1_topic_ids), q_emb.shape[1]), dtype=np.float64)
    for idx, tid in enumerate(l1_topic_ids):
        qids = [q for q in seeds_by_topic.get(int(tid), []) if q not in excl]
        if not qids:
            continue
        vec = q_emb[[row_of[q] for q in qids]].mean(axis=0)
        norm = float(np.linalg.norm(vec))
        if norm > 0:
            cents[idx] = vec / norm
    return cents


def sha256_file(path: Path) -> str:
    """Hex SHA-256 digest of ``path``."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_embeddings(
    data: CaseData,
    embeddings_dir: Path = DEFAULT_EMBEDDINGS_DIR,
    *,
    check_raw_hash: bool = True,
) -> VersionedEmbeddings:
    """Load and validate versioned embedding matrices from ``embeddings_dir`` without any model."""
    meta_path = embeddings_dir / "metadata.json"
    if not meta_path.exists():
        raise FileNotFoundError(
            f"Versioned embeddings metadata not found at {meta_path}; run `make embeddings`."
        )
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if check_raw_hash and meta.get("raw_data_sha256") != raw_data_hash():
        raise ValueError(
            f"Embeddings in {embeddings_dir} do not match current data/raw/; run `make embeddings`."
        )
    if meta.get("question_ids") != list(data.questions.index):
        raise ValueError("Embeddings question_ids do not match CaseData.questions order.")
    if meta.get("candidate_ids") != [int(x) for x in data.candidate_ids]:
        raise ValueError("Embeddings candidate_ids do not match CaseData.candidates order.")

    files_meta = meta.get("files", {})
    for fname in ("questions.npy", "topics.npy", "centroids.npy"):
        fpath = embeddings_dir / fname
        if not fpath.exists():
            raise FileNotFoundError(f"Missing embedding matrix: {fpath}")
        expected_sha = files_meta.get(fname, {}).get("sha256")
        actual_sha = sha256_file(fpath)
        if actual_sha != expected_sha:
            raise ValueError(
                f"SHA-256 mismatch for {fpath}: expected {expected_sha}, got {actual_sha}"
            )

    questions = np.load(embeddings_dir / "questions.npy", allow_pickle=False).astype(np.float64)
    topics = np.load(embeddings_dir / "topics.npy", allow_pickle=False).astype(np.float64)
    centroids = np.load(embeddings_dir / "centroids.npy", allow_pickle=False).astype(np.float64)

    n_l1 = int((data.hierarchy.level == 1).sum())
    if questions.shape[0] != len(data.questions):
        raise ValueError(f"questions.npy rows {questions.shape[0]} != {len(data.questions)}")
    if topics.shape[0] != len(data.candidates):
        raise ValueError(f"topics.npy rows {topics.shape[0]} != {len(data.candidates)}")
    if centroids.shape[0] != n_l1:
        raise ValueError(f"centroids.npy rows {centroids.shape[0]} != {n_l1}")

    return VersionedEmbeddings(
        questions=questions,
        topics=topics,
        centroids=centroids,
        metadata=meta,
    )
