"""Loaders for the case files in ``anexos/`` (format described in its LEIA-ME.md)."""

from pathlib import Path

import pandas as pd

ANEXOS_DIR = Path(__file__).resolve().parents[2] / "anexos"


def load_questoes(path: Path = ANEXOS_DIR / "questoes.jsonl") -> pd.DataFrame:
    """Questions indexed by ``id``.

    ``enunciado_html`` stays raw and ``alternativas`` stays a ``{letter: text}``
    dict. Missing text in the source is an empty string, not NaN.
    """
    return pd.read_json(path, lines=True).set_index("id", verify_integrity=True)


def load_temas(
    path: Path = ANEXOS_DIR / "temas.csv", *, include_inactive: bool = False
) -> pd.DataFrame:
    """Topic tree indexed by ``tema_id``, without inactive topics by default.

    ``parent_id`` is a nullable integer, missing for the discipline roots.
    """
    temas = pd.read_csv(path, dtype={"tema_id": "int64", "parent_id": "Int64"})
    temas = temas.set_index("tema_id", verify_integrity=True)
    if not include_inactive:
        temas = temas[temas["status"] != "inactive"]
    return temas


def load_folha_verdade(path: Path = ANEXOS_DIR / "folha_verdade.csv") -> pd.DataFrame:
    """Team-labelled questions indexed by ``id``.

    ``tema_central_id`` is a nullable integer, missing when
    ``fora_da_taxonomia`` is true. ``extras_ids`` is a list of ints, possibly
    empty.
    """
    folha = pd.read_csv(
        path,
        dtype={"tema_central_id": "Int64", "extras_ids": "str"},
    ).set_index("id", verify_integrity=True)
    folha["extras_ids"] = folha["extras_ids"].fillna("").map(_parse_ids)
    folha["fora_da_taxonomia"] = folha["fora_da_taxonomia"].astype(bool)
    return folha


def _parse_ids(value: str) -> list[int]:
    return [int(part) for part in value.split(";") if part.strip()]
