"""Rebuild ``references/normas/faixas_artigos.csv`` (Spec 007, ``E30``), offline.

Reads the compiled CP and CPP texts downloaded once from Planalto
(``references/normas/planalto/``), checks them against ``proveniencia.json`` and writes one row
per heading (structural or rubrica) with the article range it covers. Uses no labels and no
network. To refresh a code after the law changes: download the new compiled text into
``references/normas/planalto/``, update its entry in ``proveniencia.json`` (URL, date,
``Last-Modified``, bytes, SHA-256) and run ``make faixas``.
"""

from __future__ import annotations

from pathlib import Path

from loguru import logger
import typer

from desafio_vde.article_ranges import (
    DEFAULT_CODES_CSV,
    DEFAULT_RANGES_CSV,
    build_ranges,
    load_codes,
    read_code_texts,
    write_ranges,
)

app = typer.Typer(add_completion=False)


@app.command()
def main(codes_csv: Path = DEFAULT_CODES_CSV, output: Path = DEFAULT_RANGES_CSV) -> None:
    """Write the article ranges of every code in ``codigos_planalto.csv``."""
    codes = load_codes(codes_csv)
    ranges = build_ranges(codes, read_code_texts(codes))
    write_ranges(ranges, output)
    for (code, group), n in ranges.groupby(["codigo", "grupo"]).size().items():
        logger.info(f"{code}: {n} {group} ranges")
    logger.success(f"Wrote {len(ranges)} ranges to {output}")


if __name__ == "__main__":
    app()
