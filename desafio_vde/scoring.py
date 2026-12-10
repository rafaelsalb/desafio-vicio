"""The case's scoring rule, described in ``data/raw/LEIA-ME.md``."""

from collections.abc import Iterable

import pandas as pd


def parent_map(topics: pd.DataFrame) -> dict[int, int]:
    """``{tema_id: parent_id}`` for the topics of ``load_temas()`` that have a parent."""
    return {
        int(topic): int(parent) for topic, parent in topics.parent_id.items() if pd.notna(parent)
    }


def valid_topics(row) -> list[int]:
    """Central and extra topics of a ``load_folha_verdade()`` row that has a topic."""
    return [int(row.tema_central_id), *row.extras_ids]


def is_correct(predicted: int, valid: Iterable[int], parents: dict[int, int]) -> bool:
    """Whether publishing ``predicted`` counts as correct.

    It does when ``predicted`` is one of ``valid`` or a parent or child of one of
    them. Another subtopic of the same topic (a sibling) counts as wrong.
    """
    return any(
        predicted == topic or parents.get(predicted) == topic or parents.get(topic) == predicted
        for topic in valid
    )
