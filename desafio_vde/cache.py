"""Disk cache for label-free score matrices in ``data/interim/`` (Spec 003, Stage 4).

Promoted from ``notebooks/1.2-ra-spec003-estrutura-multimodelos.ipynb`` after Rafael approved
Stage 4 on 16/12/2026. Matrices are stored as ``.npy`` files (``allow_pickle=False``) under
``data/interim/score_matrices/``, keyed by the SHA-256 of the label-free raw files
(``questoes.jsonl`` and ``temas.csv``; never ``folha_verdade.csv``) and the canonical JSON of
the matrix parameters. Writes are atomic (temporary file + ``replace``).
"""

from collections.abc import Callable, Mapping
import hashlib
import json
import os
from pathlib import Path
from typing import Any
import uuid

import numpy as np

from desafio_vde.config import INTERIM_DATA_DIR, RAW_DATA_DIR

# Fixed a priori in Spec 003 (Stage 4), bumped to v2 in Spec 013 (z_bm25_ficha caching).
CACHE_SCHEMA_VERSION: int = 2
KEY_HEX_LENGTH: int = 16
RAW_LABEL_FREE_FILES: tuple[str, ...] = ("questoes.jsonl", "temas.csv")
CACHE_SUBDIR: str = "score_matrices"
CACHE_TEXT_CLEANING: str = "L5b"
DEFAULT_CACHE_DIR: Path = INTERIM_DATA_DIR / CACHE_SUBDIR


def raw_data_hash(raw_dir: Path = RAW_DATA_DIR) -> str:
    """SHA-256 over the label-free raw files (``questoes.jsonl`` and ``temas.csv``)."""
    hasher = hashlib.sha256()
    for filename in RAW_LABEL_FREE_FILES:
        file_path = raw_dir / filename
        if not file_path.is_file():
            raise FileNotFoundError(f"missing raw data file for cache key: {file_path}")
        raw_bytes = file_path.read_bytes()
        hasher.update(filename.encode("utf-8"))
        hasher.update(b"\x00")
        hasher.update(str(len(raw_bytes)).encode("ascii"))
        hasher.update(b"\x00")
        hasher.update(raw_bytes)
    return hasher.hexdigest()


class ScoreCache:
    """Disk cache of label-free score matrices, keyed by raw-data hash and parameters."""

    def __init__(self, cache_dir: Path | None, *, data_hash: str | None) -> None:
        self.cache_dir = cache_dir
        self.data_hash = data_hash
        self.hits = 0
        self.misses = 0
        self.bypasses = 0

    @classmethod
    def disabled(cls) -> "ScoreCache":
        """A no-op cache that never reads or writes disk."""
        return cls(None, data_hash=None)

    @property
    def enabled(self) -> bool:
        return self.cache_dir is not None and self.data_hash is not None

    def key(self, kind: str, params: Mapping[str, Any]) -> str:
        """Deterministic key from schema version, raw-data hash, matrix kind and parameters."""
        if self.data_hash is None:
            raise ValueError("cannot build a cache key without data_hash")
        payload = json.dumps(
            {
                "version": CACHE_SCHEMA_VERSION,
                "data_hash": self.data_hash,
                "kind": kind,
                "params": params,
            },
            sort_keys=True,
            separators=(",", ":"),
        )
        digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:KEY_HEX_LENGTH]
        return f"{kind}-{digest}"

    def path(self, kind: str, params: Mapping[str, Any]) -> Path:
        """Target ``.npy`` file path for ``(kind, params)``."""
        if not self.enabled or self.cache_dir is None:
            raise ValueError("cache is disabled")
        return self.cache_dir / f"{self.key(kind, params)}.npy"

    def get_or_compute(
        self,
        kind: str,
        params: Mapping[str, Any],
        compute: Callable[[], np.ndarray],
    ) -> np.ndarray:
        """Return the cached matrix, or compute and persist it atomically as ``.npy``."""
        if not self.enabled:
            self.bypasses += 1
            return compute()
        target = self.path(kind, params)
        if target.exists():
            self.hits += 1
            return np.load(target, allow_pickle=False)
        self.misses += 1
        matrix = compute()
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.parent / f".{target.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp"
        try:
            with tmp.open("wb") as handle:
                np.save(handle, matrix)
            tmp.replace(target)
        except Exception:
            tmp.unlink(missing_ok=True)
            raise
        return matrix
