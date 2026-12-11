"""Question and topic text, ready to become features.

The cleaning rules (L1 to L4) were approved by Rafael on 10/12/2026 as variant L5b of
Spec 002 (``docs/specs/002-limpeza-texto-baseline.md``). Every rule was derived without
the labels: from the HTML and Unicode specs, Portuguese spelling, and the raw-text audit in
``notebooks/0.01-ra-eda-text-quality.ipynb``. The ablation that measured each rule is in
``notebooks/1.1-ra-spec002-limpeza-texto.ipynb``.
"""

import html
from html.parser import HTMLParser
import re
import unicodedata

# --- L1: safe HTML parsing --------------------------------------------------------------
# Tags whose content is never visible text. In Q0099 the old ``<[^>]+>`` regex let ~2.1 KB of
# MS Word CSS/XML through as words. Comments ``<!-- -->`` are dropped by HTMLParser itself.
SKIP_TAGS = frozenset({"style", "script", "xml"})
# Block tags become a space, so words from different paragraphs don't glue together. Inline tags
# (<i>, <b>, <sup>, <span>) add nothing, so ``5<sup>o</sup>`` stays one token.
BLOCK_TAGS = frozenset(
    {"br", "p", "div", "li", "tr", "td", "th", "h1", "h2", "h3", "h4", "h5", "h6"}
)

# --- L2: literal escape sequences ---------------------------------------------------------
# 106 questions of Q0001-Q0359 hold a two-character ``\n`` (105) or ``\t`` (Q0240) in
# ``alternativas``. Left alone, the backslash becomes a space and the letter glues to the next
# word (``Ministério\nPúblico`` -> ``npublico``), so they are replaced before anything else.
LITERAL_ESCAPE_RE = re.compile(r"\\[ntr]")

# --- L3: PDF and OCR artifacts --------------------------------------------------------------
SOFT_HYPHEN_RE = re.compile("­\\s*")  # U+00AD line-break hyphen from PDFs (Q0030)
GLUED_CAMEL_RE = re.compile(  # lowercase word glued to a capitalized one (Q0163: noCódigo)
    r"\b([a-záéíóúàâêôãõç]{2,})([A-ZÁÉÍÓÚÀÂÊÔÃÕÇ][a-záéíóúàâêôãõç]+)\b"
)
OCR_WATERMARK_RE = re.compile(r"EM oossstomnioconcunsos come", re.IGNORECASE)  # Q0078
OCR_WORD_FIXES = {  # unambiguous OCR/typing errors found in the audit (Q0078, Q0110, Q0166, Q0521)
    "julzo": "juízo",
    "infãncia": "infância",
    "cárro": "carro",
    "deparouse": "deparou-se",
    "GÜnter": "Günther",
}
OCR_WORD_RE = re.compile(r"\b(" + "|".join(re.escape(k) for k in OCR_WORD_FIXES) + r")\b")

# --- L4: topic titles (also applied to assunto_origem, variant L4b) -------------------------
LEADING_NUMBER_RE = re.compile(r"^\d+\s+")  # stray section numbers (5158, 5531)
TOPIC_TYPO_FIXES = {  # the 10 spelling errors confirmed in temas.csv; Legitimidoras also
    "Crimonológicas": "Criminológicas",  # appears in assunto_origem, hence L4b
    "Legitimidoras": "Legitimadoras",
    "Estaturo de Idoso": "Estatuto do Idoso",
    "Falso Testemunha": "Falso Testemunho",
    "Crimescontra": "Crimes contra",
    "Contra à Paz Pública": "Contra a Paz Pública",
    "Comeptência": "Competência",
    "Caractéristas": "Características",
    "Testemunhavel": "Testemunhável",
}


def normalize(text: str) -> str:
    """Lowercase, without accents, punctuation or "Parte N" markers."""
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"\(?parte\s*\d+\)?", " ", text.lower())
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text).split())


class _VisibleTextParser(HTMLParser):
    """Visible text of an HTML fragment, skipping ``SKIP_TAGS`` and comments."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag.lower() in SKIP_TAGS:
            self._skip_depth += 1
        elif self._skip_depth == 0 and tag.lower() in BLOCK_TAGS:
            self._parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
        elif self._skip_depth == 0 and tag.lower() in BLOCK_TAGS:
            self._parts.append(" ")

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self._parts.append(data)

    def text(self) -> str:
        # A second unescape handles double-escaped entities (``&amp;eacute;``).
        return " ".join(html.unescape("".join(self._parts)).split())


def strip_html(raw: str) -> str:
    """L1: visible text of ``raw``, without the content of <style>, <script> or <xml>."""
    parser = _VisibleTextParser()
    parser.feed(raw)
    parser.close()
    return parser.text()


def unescape_literal_whitespace(text: str) -> str:
    """L2: literal ``\\n``, ``\\t`` and ``\\r`` (backslash + letter) become a space."""
    return LITERAL_ESCAPE_RE.sub(" ", text)


def fix_pdf_ocr_artifacts(text: str) -> str:
    """L3: soft hyphens, the OCR watermark, glued words and the known OCR misspellings."""
    text = SOFT_HYPHEN_RE.sub("", text)
    text = OCR_WATERMARK_RE.sub(" ", text)
    text = GLUED_CAMEL_RE.sub(r"\1 \2", text)
    text = OCR_WORD_RE.sub(lambda match: OCR_WORD_FIXES[match.group(0)], text)
    return " ".join(text.split())


def question_text(question, *, clean: bool = True) -> str:
    """Statement, command and options, without HTML.

    ``question`` is a row of ``load_questoes()`` (from ``itertuples`` or ``iterrows``).
    With ``clean`` (the default) each field goes through L2, L1 and L3, in that order.
    ``clean=False`` is the text before Spec 002 (tags removed by regex), kept only to
    reproduce the L0 reference of that spec.
    """
    parts = [question.enunciado_html, question.comando, *question.alternativas.values()]
    if not clean:
        return html.unescape(re.sub(r"<[^>]+>", " ", " ".join(parts)))
    return " ".join(
        fix_pdf_ocr_artifacts(strip_html(unescape_literal_whitespace(part))) for part in parts
    )


def clean_topic_text(text: str) -> str:
    """L4: without a leading section number and with the confirmed typos fixed.

    Used on topic titles, on each segment of a topic path and, as in L4b, on
    ``assunto_origem`` (where it is applied to the whole string).
    """
    text = LEADING_NUMBER_RE.sub("", text.strip())
    for wrong, right in TOPIC_TYPO_FIXES.items():
        text = text.replace(wrong, right)
    return text


def topic_path(caminho: str) -> str:
    """A topic's ``caminho`` as text: each segment cleaned (L4), ``>`` replaced by spaces."""
    return " ".join(clean_topic_text(segment) for segment in caminho.split(">"))
