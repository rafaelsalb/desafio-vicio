"""Texto das questões e dos temas, pronto para virar atributo."""

import html
import re
import unicodedata


def normaliza(texto: str) -> str:
    """Minúsculas, sem acentos, pontuação ou marcações de "Parte N"."""
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    texto = re.sub(r"\(?parte\s*\d+\)?", " ", texto.lower())
    return " ".join(re.sub(r"[^a-z0-9]+", " ", texto).split())


def texto_da_questao(questao) -> str:
    """Enunciado, comando e alternativas, sem HTML.

    ``questao`` é uma linha de ``load_questoes()`` (``itertuples`` ou ``iterrows``).
    """
    partes = [questao.enunciado_html, questao.comando, *questao.alternativas.values()]
    return html.unescape(re.sub(r"<[^>]+>", " ", " ".join(partes)))
