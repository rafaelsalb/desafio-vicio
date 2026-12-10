"""Question and topic text, ready to become features."""

import html
import re
import unicodedata


def normalize(text: str) -> str:
    """Lowercase, without accents, punctuation or "Parte N" markers."""
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"\(?parte\s*\d+\)?", " ", text.lower())
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text).split())


def question_text(question) -> str:
    """Statement, command and options, without HTML.

    ``question`` is a row of ``load_questoes()`` (from ``itertuples`` or ``iterrows``).
    """
    parts = [question.enunciado_html, question.comando, *question.alternativas.values()]
    return html.unescape(re.sub(r"<[^>]+>", " ", " ".join(parts)))
