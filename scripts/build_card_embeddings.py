"""Encode the E27 topic cards with ``intfloat/multilingual-e5-small`` (Spec 007, Stage 2).

Usage: ``make embeddings-fichas`` (isolated ``embeddings`` dependency group, CPU).

One passage per candidate topic (the 371 cards, in ``CaseData.candidate_ids`` order), made of the
card's ``termos_distintivos`` only, joined by ``"; "``: reading (a) of question 13 of Spec 007,
chosen by Rafael on 17/12/2026, so the ``nao_confundir_com`` clues, which name the neighbouring
topic, never enter the text. Same model, revision and ``passage:`` prefix as the versioned
matrices of Spec 006, which this script does not touch: it writes only ``fichas.npy`` and
``fichas_metadata.json`` next to them, with the SHA-256 of ``fichas.jsonl`` it read. Reads no
question text and no label; ``make publicacao`` never runs it.
"""

from __future__ import annotations

from datetime import UTC, datetime
import json
from pathlib import Path
import time

import numpy as np
import typer

from desafio_vde.config import PROJ_ROOT
from desafio_vde.dataset import load_temas
from desafio_vde.embeddings import (
    DEFAULT_EMBEDDINGS_DIR,
    MODEL_NAME,
    MODEL_REVISION,
    PASSAGE_PREFIX,
    sha256_file,
)

CARDS_PATH = PROJ_ROOT / "references" / "temas_enriquecidos" / "fichas.jsonl"
TERM_SEPARATOR = "; "
CARD_FIELD = "termos_distintivos"

app = typer.Typer(add_completion=False)


def card_passages(cards_path: Path, candidate_ids: list[int]) -> list[str]:
    """``passage: `` + the card's terms, one per candidate, in ``candidate_ids`` order."""
    cards = {
        int(c["tema_id"]): c
        for c in (json.loads(line) for line in cards_path.read_text(encoding="utf-8").splitlines())
    }
    missing = sorted(set(candidate_ids) - set(cards))
    if missing:
        raise ValueError(f"topics without a card: {missing}")
    return [PASSAGE_PREFIX + TERM_SEPARATOR.join(cards[t][CARD_FIELD]) for t in candidate_ids]


@app.command()
def main(output_dir: Path = DEFAULT_EMBEDDINGS_DIR, batch_size: int = 32) -> None:
    """Write ``fichas.npy`` (candidates x 384, normalized) and ``fichas_metadata.json``."""
    import sentence_transformers
    from sentence_transformers import SentenceTransformer
    import torch
    import transformers

    t0 = time.perf_counter()
    topics = load_temas()
    # Same candidate order as CaseData.candidate_ids: active topics below the disciplines.
    candidate_ids = [int(t) for t in topics.index[topics.nivel > 0]]
    passages = card_passages(CARDS_PATH, candidate_ids)
    model = SentenceTransformer(MODEL_NAME, revision=MODEL_REVISION, device="cpu")
    emb = model.encode(
        passages,
        batch_size=batch_size,
        normalize_embeddings=True,
        show_progress_bar=False,
        convert_to_numpy=True,
    ).astype(np.float32)
    tokenizer = model.tokenizer
    n_tokens = [len(tokenizer(p)["input_ids"]) for p in passages]

    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "fichas.npy"
    np.save(path, emb, allow_pickle=False)
    meta = {
        "schema_version": 1,
        "model_name": MODEL_NAME,
        "model_revision": MODEL_REVISION,
        "passage_prefix": PASSAGE_PREFIX,
        "card_field": CARD_FIELD,
        "term_separator": TERM_SEPARATOR,
        "origin": "Spec 007, Stage 2: reading (a) of question 13 (terms only, no clues), Rafael, 17/12/2026",
        "dtype": "float32",
        "normalized": True,
        "embedding_dim": int(emb.shape[1]),
        "candidate_ids": candidate_ids,
        "max_seq_length": int(model.max_seq_length),
        "passage_tokens_max": int(max(n_tokens)),
        "passages_truncated": int(sum(n > model.max_seq_length for n in n_tokens)),
        "sha256": {
            "fichas.jsonl": sha256_file(CARDS_PATH),
            "fichas.npy": sha256_file(path),
        },
        "shape": list(emb.shape),
        "versions": {
            "sentence_transformers": sentence_transformers.__version__,
            "transformers": transformers.__version__,
            "torch": torch.__version__,
        },
        "built_at_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "seconds": round(time.perf_counter() - t0, 2),
    }
    meta_path = output_dir / "fichas_metadata.json"
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    typer.echo(f"card embeddings: {tuple(emb.shape)} -> {path}")


if __name__ == "__main__":
    app()
