"""Lexical topic retrieval: TF-IDF cosine, Okapi/BM25+, subtree indexing and RRF (Spec 001).

Approved by Rafael on 15/12/2026 (Stage 2): keeps TF-IDF cosine, BM25 (``word`` and ``char_wb``
with combined-corpus IDF by default) and subtree-extended level-1 topics (``E4``) as active blocks.
Approved on 16/12/2026 (Stage 4): adds Reciprocal Rank Fusion (``rrf_scores``, ``RRF_K = 60``).
"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.sparse import csc_matrix, csr_matrix
from scipy.stats import rankdata
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer

from desafio_vde.features import clean_topic_text, topic_path

BM25_DEFAULT: tuple[float, float] = (1.2, 0.75)
RRF_K: int = 60


def topic_paths(candidates: pd.DataFrame) -> list[str]:
    """Cleaned ``caminho`` strings for all candidate topics."""
    return [topic_path(path) for path in candidates.caminho]


def subtree_paths(candidates: pd.DataFrame) -> list[str]:
    """E4: level-1 paths extended with active children's cleaned titles; leaves unchanged."""
    children_titles: dict[int, list[str]] = {}
    for _, row in candidates[candidates.nivel == 2].iterrows():
        children_titles.setdefault(int(row.parent_id), []).append(clean_topic_text(row.titulo))
    return [
        " ".join([topic_path(row.caminho), *children_titles.get(int(topic_id), [])])
        for topic_id, row in candidates.iterrows()
    ]


@dataclass(frozen=True)
class FrozenTfidfIndex:
    """Inductive TF-IDF index fitted once on reference + topic documents (Spec 013)."""

    vectorizer: TfidfVectorizer
    topic_matrix_t: csc_matrix

    def score(self, documents: Sequence[str]) -> np.ndarray:
        """TF-IDF cosine similarity matrix ``(len(documents) x n_topics)``."""
        return (self.vectorizer.transform(documents) @ self.topic_matrix_t).toarray()


def fit_tfidf_index(
    topic_documents: list[str],
    reference_documents: Sequence[str] | None = None,
    *,
    analyzer: str = "char_wb",
    ngram_range: tuple[int, int] = (3, 5),
) -> FrozenTfidfIndex:
    """Fit a ``TfidfVectorizer`` on ``reference_documents + topic_documents`` for streaming."""
    vectorizer = TfidfVectorizer(
        analyzer=analyzer,
        ngram_range=ngram_range,
        strip_accents="unicode",
        sublinear_tf=True,
    )
    fit_corpus = (
        list(reference_documents) + topic_documents
        if reference_documents is not None
        else topic_documents
    )
    vectorizer.fit(fit_corpus)
    topic_matrix_t = vectorizer.transform(topic_documents).T.tocsc()
    return FrozenTfidfIndex(vectorizer=vectorizer, topic_matrix_t=topic_matrix_t)


def tfidf_scores(
    documents: list[str],
    topic_documents: list[str],
    *,
    analyzer: str = "char_wb",
    ngram_range: tuple[int, int] = (3, 5),
    reference_documents: Sequence[str] | None = None,
) -> np.ndarray:
    """TF-IDF cosine similarity matrix (questions x candidates)."""
    ref = documents if reference_documents is None else reference_documents
    return fit_tfidf_index(topic_documents, ref, analyzer=analyzer, ngram_range=ngram_range).score(
        documents
    )


@dataclass(frozen=True)
class BM25Index:
    """Precomputed BM25+ index with candidate topics as documents and questions as queries."""

    X_topics: csr_matrix
    Q_mat: csr_matrix
    dl: np.ndarray
    avgdl: float
    idf: np.ndarray
    vocab_size: int


@dataclass(frozen=True)
class FrozenBM25Index:
    """Inductive BM25+ index with frozen vocabulary, topic lengths and IDF (Spec 013)."""

    vectorizer: CountVectorizer
    W_t: csc_matrix

    def score(self, documents: Sequence[str]) -> np.ndarray:
        """BM25+ score matrix ``(len(documents) x n_topics)``."""
        Q_mat = self.vectorizer.transform(documents).tocsr().astype(float)
        Q_mat.data = 1.0 + np.log(Q_mat.data)
        return (Q_mat @ self.W_t).toarray()


def _bm25_idf(
    vectorizer: CountVectorizer,
    X_topics: csr_matrix,
    reference_documents: Sequence[str] | None,
    idf_corpus: str,
) -> np.ndarray:
    """Compute BM25+ IDF vector from ``topics`` or ``combined`` reference corpus."""
    df = np.asarray((X_topics > 0).sum(axis=0), dtype=float).ravel()
    n_docs = X_topics.shape[0]
    if idf_corpus == "topics":
        pass
    elif idf_corpus == "combined":
        if reference_documents:
            X_ref = vectorizer.transform(reference_documents).tocsr()
            df = df + np.asarray((X_ref > 0).sum(axis=0), dtype=float).ravel()
            n_docs += len(reference_documents)
    else:
        raise ValueError(f"unknown idf_corpus: {idf_corpus}")
    return np.log1p((n_docs - df + 0.5) / (df + 0.5))


def _bm25_topic_weights(
    X_topics: csr_matrix,
    dl: np.ndarray,
    avgdl: float,
    idf: np.ndarray,
    k1: float,
    b: float,
) -> csr_matrix:
    """Pre-weighted topic term matrix ``W`` for BM25+ inner product."""
    W = X_topics.copy()
    norm = k1 * (1.0 - b + b * dl / avgdl)
    row_idx = np.repeat(np.arange(W.shape[0]), np.diff(W.indptr))
    tf = W.data
    W.data = (tf * (k1 + 1.0)) / (tf + norm[row_idx]) * idf[W.indices]
    return W


def fit_bm25_index(
    topic_documents: list[str],
    reference_documents: Sequence[str] | None = None,
    *,
    k1: float = BM25_DEFAULT[0],
    b: float = BM25_DEFAULT[1],
    analyzer: str = "word",
    ngram_range: tuple[int, int] = (1, 1),
    idf_corpus: str = "combined",
) -> FrozenBM25Index:
    """Fit a frozen inductive BM25+ index on ``topic_documents`` and ``reference_documents``."""
    vectorizer = CountVectorizer(
        analyzer=analyzer,
        ngram_range=ngram_range,
        strip_accents="unicode",
    )
    X_topics = vectorizer.fit_transform(topic_documents).tocsr().astype(float)
    dl = np.asarray(X_topics.sum(axis=1), dtype=float).ravel()
    avgdl = float(dl.mean())
    idf = _bm25_idf(vectorizer, X_topics, reference_documents, idf_corpus)
    W = _bm25_topic_weights(X_topics, dl, avgdl, idf, k1=k1, b=b)
    return FrozenBM25Index(vectorizer=vectorizer, W_t=W.T.tocsc())


def prepare_bm25_index(
    documents: list[str],
    topic_documents: list[str],
    *,
    analyzer: str = "word",
    ngram_range: tuple[int, int] = (1, 1),
    idf_corpus: str = "combined",
    reference_documents: Sequence[str] | None = None,
) -> BM25Index:
    """Precompute term counts, sublinear query TF, document lengths and BM25+ IDF."""
    vectorizer = CountVectorizer(
        analyzer=analyzer,
        ngram_range=ngram_range,
        strip_accents="unicode",
    )
    X_topics = vectorizer.fit_transform(topic_documents).tocsr().astype(float)
    X_docs = vectorizer.transform(documents).tocsr().astype(float)
    Q_mat = X_docs.copy()
    Q_mat.data = 1.0 + np.log(Q_mat.data)
    dl = np.asarray(X_topics.sum(axis=1), dtype=float).ravel()
    ref_docs = documents if reference_documents is None else reference_documents
    idf = _bm25_idf(vectorizer, X_topics, ref_docs, idf_corpus)
    return BM25Index(
        X_topics=X_topics,
        Q_mat=Q_mat,
        dl=dl,
        avgdl=float(dl.mean()),
        idf=idf,
        vocab_size=len(idf),
    )


def bm25_scores_from_index(
    index: BM25Index,
    *,
    k1: float = 1.2,
    b: float = 0.75,
) -> np.ndarray:
    """Score matrix (questions x candidates) for a prepared ``BM25Index``."""
    W = _bm25_topic_weights(index.X_topics, index.dl, index.avgdl, index.idf, k1=k1, b=b)
    return (index.Q_mat @ W.T).toarray()


def bm25_scores(
    documents: list[str],
    topic_documents: list[str],
    *,
    k1: float = 1.2,
    b: float = 0.75,
    analyzer: str = "word",
    ngram_range: tuple[int, int] = (1, 1),
    idf_corpus: str = "combined",
    reference_documents: Sequence[str] | None = None,
) -> np.ndarray:
    """One-shot BM25+ score matrix (questions x candidates)."""
    index = prepare_bm25_index(
        documents,
        topic_documents,
        analyzer=analyzer,
        ngram_range=ngram_range,
        idf_corpus=idf_corpus,
        reference_documents=reference_documents,
    )
    return bm25_scores_from_index(index, k1=k1, b=b)


def rrf_scores(score_matrices: Sequence[np.ndarray], *, k: int = RRF_K) -> np.ndarray:
    """E8: Reciprocal Rank Fusion (Cormack et al., 2009) with average-rank tie handling."""
    if not score_matrices:
        raise ValueError("score_matrices must not be empty")
    total = np.zeros_like(score_matrices[0], dtype=float)
    for scores in score_matrices:
        ranks = np.apply_along_axis(lambda row: rankdata(-row, method="average"), 1, scores)
        total += 1.0 / (k + ranks)
    return total
