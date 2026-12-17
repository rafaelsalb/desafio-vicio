"""Build versioned ``intfloat/multilingual-e5-small`` matrices in ``references/embeddings/``.

Usage: ``make embeddings`` (runs in the isolated ``embeddings`` dependency group so
``make publicacao`` never installs or loads PyTorch / ``sentence-transformers``).
Reads only ``data/raw/questoes.jsonl`` and ``data/raw/temas.csv`` (never ``folha_verdade.csv``).
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import time

import numpy as np
import typer

from desafio_vde.cache import raw_data_hash
from desafio_vde.embeddings import (
    DEFAULT_EMBEDDINGS_DIR,
    EMBEDDINGS_SCHEMA_VERSION,
    MAX_SEEDS_PER_TOPIC,
    MODEL_NAME,
    MODEL_REVISION,
    PASSAGE_PREFIX,
    QUERY_PREFIX,
    SEED_MARGIN_PCT,
    compute_centroids,
    select_e8_seeds,
    sha256_file,
    subtree_paths_with_descriptions,
)
from desafio_vde.modeling.base import CaseData

app = typer.Typer(add_completion=False)


@app.command()
def main(
    output_dir: Path = DEFAULT_EMBEDDINGS_DIR,
    batch_size: int = 32,
) -> None:
    """Encode questions, topics and E8-seed centroids and write ``.npy`` + ``metadata.json``."""
    import sentence_transformers
    from sentence_transformers import SentenceTransformer
    import torch
    import transformers

    t0 = time.perf_counter()
    data = CaseData.load()
    q_texts = [QUERY_PREFIX + t for t in data.texts]
    t_docs = [PASSAGE_PREFIX + d for d in subtree_paths_with_descriptions(data.candidates)]
    seeds_by_topic, _, margin_cutoff = select_e8_seeds(data)

    t_load0 = time.perf_counter()
    model = SentenceTransformer(MODEL_NAME, revision=MODEL_REVISION, device="cpu")
    t_load = time.perf_counter() - t_load0

    t_enc0 = time.perf_counter()
    q_emb = model.encode(
        q_texts,
        batch_size=batch_size,
        normalize_embeddings=True,
        show_progress_bar=False,
        convert_to_numpy=True,
    ).astype(np.float32)
    t_emb = model.encode(
        t_docs,
        batch_size=batch_size,
        normalize_embeddings=True,
        show_progress_bar=False,
        convert_to_numpy=True,
    ).astype(np.float32)
    t_enc = time.perf_counter() - t_enc0

    l1_ids = data.candidate_ids[data.hierarchy.level == 1].astype(int)
    centroids = compute_centroids(
        q_emb.astype(np.float64), data.questions.index, l1_ids, seeds_by_topic
    ).astype(np.float32)
    seed_counts = [len(seeds_by_topic.get(int(tid), [])) for tid in l1_ids]

    output_dir.mkdir(parents=True, exist_ok=True)
    q_path = output_dir / "questions.npy"
    t_path = output_dir / "topics.npy"
    c_path = output_dir / "centroids.npy"
    np.save(q_path, q_emb, allow_pickle=False)
    np.save(t_path, t_emb, allow_pickle=False)
    np.save(c_path, centroids, allow_pickle=False)

    total_sec = time.perf_counter() - t0
    meta = {
        "schema_version": EMBEDDINGS_SCHEMA_VERSION,
        "model_name": MODEL_NAME,
        "model_revision": MODEL_REVISION,
        "query_prefix": QUERY_PREFIX,
        "passage_prefix": PASSAGE_PREFIX,
        "dtype": "float32",
        "normalized": True,
        "embedding_dim": int(q_emb.shape[1]),
        "raw_data_sha256": raw_data_hash(),
        "question_ids": list(data.questions.index),
        "candidate_ids": [int(x) for x in data.candidate_ids],
        "l1_topic_ids": [int(x) for x in l1_ids],
        "seed_margin_pct": SEED_MARGIN_PCT,
        "seed_margin_cutoff": margin_cutoff,
        "max_seeds_per_topic": MAX_SEEDS_PER_TOPIC,
        "seeds_by_topic": {str(k): v for k, v in sorted(seeds_by_topic.items())},
        "seed_counts_l1": seed_counts,
        "files": {
            "questions.npy": {"shape": list(q_emb.shape), "sha256": sha256_file(q_path)},
            "topics.npy": {"shape": list(t_emb.shape), "sha256": sha256_file(t_path)},
            "centroids.npy": {"shape": list(centroids.shape), "sha256": sha256_file(c_path)},
        },
        "versions": {
            "sentence_transformers": sentence_transformers.__version__,
            "transformers": transformers.__version__,
            "torch": torch.__version__,
        },
        "timing_seconds": {
            "load_model": round(t_load, 2),
            "encode": round(t_enc, 2),
            "total": round(total_sec, 2),
        },
        "built_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    meta_path = output_dir / "metadata.json"
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    typer.echo(
        f"embeddings: Q={tuple(q_emb.shape)}, T={tuple(t_emb.shape)}, C={tuple(centroids.shape)} "
        f"({sum(c > 0 for c in seed_counts)}/{len(l1_ids)} seeded) in {total_sec:.2f}s -> {output_dir}"
    )


if __name__ == "__main__":
    app()
