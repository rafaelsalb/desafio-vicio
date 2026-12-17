"""Registered models by name (Spec 003, Stage 3).

Promoted from ``notebooks/1.2-ra-spec003-estrutura-multimodelos.ipynb`` after Rafael approved
Stage 3 on 16/12/2026. Adding a model is writing its class and one line in ``MODELS``.
"""

from collections.abc import Callable, Sequence

import typer

from desafio_vde.modeling.base import Model
from desafio_vde.modeling.models import (
    E8RrfE1a,
    E12Reranker,
    E17DupTitleReranker,
    E34NullLexReranker,
    TfidfBaseline,
)

# Names decided by Rafael on 16/12/2026 (in English, like the rest of the code). Each key is the
# class's ``name``, so the same name shows up in the registry, the reports and ``--model``.
MODELS: dict[str, Callable[[], Model]] = {
    "tfidf-baseline": TfidfBaseline,
    "e8-rrf-e1a": E8RrfE1a,
    "e12-reranker": E12Reranker,
    "e17-dup-title": E17DupTitleReranker,
    "e34-null-lex": E34NullLexReranker,
}
# Production model (Spec 012: 6-feature lexical listwise softmax + scalar null logit s0 over
# reviewed E27 terms + E17 duplicate-title guardrail, approved by Rafael on 17/12/2026).
DEFAULT_MODEL: str = E34NullLexReranker.name
# Rafael's decision of 16/12/2026: new models compete with the clean E12 reference.
DEFAULT_REFERENCE: str = E12Reranker.name


def get_model(name: str) -> Model:
    """A new, unfitted instance of the registered model ``name``."""
    if name not in MODELS:
        raise ValueError(f"unknown model {name!r}; registered models: {', '.join(MODELS)}")
    return MODELS[name]()


def check_registered(names: Sequence[str]) -> None:
    """Usage error (exit code 2, listing the registered models) for unknown names."""
    unknown = [name for name in names if name not in MODELS]
    if unknown:
        raise typer.BadParameter(
            f"unknown models {unknown}; registered models: {', '.join(MODELS)}"
        )
