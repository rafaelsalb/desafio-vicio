"""Official article ranges of the Penal Code and the Criminal Procedure Code (Spec 007, ``E30``).

Promoted from ``notebooks/1.6-ra-spec007-cobertura.ipynb`` (Stage 1a, approved by Rafael on
17/12/2026). Everything here is label-free:

- ``read_code_texts`` reads the compiled texts downloaded once from Planalto
  (``references/normas/planalto/``) and checks them against ``proveniencia.json``;
- ``parse_code`` turns one text into headings (parts, books, titles, chapters, sections,
  subsections and *rubricas*) with the article range each one covers;
- ``build_ranges`` / ``write_ranges`` / ``load_ranges`` keep those ranges as versioned data
  (``references/normas/faixas_artigos.csv``, rebuilt with ``make faixas``);
- ``link_ranges`` links ranges to topics by the normalized heading text against the topic title,
  within the discipline of each code, with no ``tema_id`` in the code;
- ``cited_articles`` finds the CP/CPP articles each question cites (with the law, or a bare
  "art. N" resolved by ``disciplina_origem`` under Req. 9), and ``artigo_no_candidato`` turns
  them into the ``E31`` feature over the level-1 candidates.

Which codes exist, where their files are and which tree discipline they link to live in
``codigos_planalto.csv``; the ``disciplina_origem`` -> code table lives in ``artigo_sem_lei.csv``.
"""

from __future__ import annotations

import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re

import numpy as np
import pandas as pd

from desafio_vde.features import clean_topic_text, normalize
from desafio_vde.modeling.base import CaseData
from desafio_vde.statutes import (
    ARTICLE_RE,
    DEFAULT_NORMAS_DIR,
    PT_STOPWORDS,
    NormaRegistry,
    NormRef,
    norm_sigla,
)

DEFAULT_PLANALTO_DIR: Path = DEFAULT_NORMAS_DIR / "planalto"
DEFAULT_PROVENANCE_JSON: Path = DEFAULT_PLANALTO_DIR / "proveniencia.json"
DEFAULT_CODES_CSV: Path = DEFAULT_NORMAS_DIR / "codigos_planalto.csv"
DEFAULT_BARE_RULE_CSV: Path = DEFAULT_NORMAS_DIR / "artigo_sem_lei.csv"
DEFAULT_RANGES_CSV: Path = DEFAULT_NORMAS_DIR / "faixas_artigos.csv"

# Grouping of articles in LC 95/1998 (art. 10, V): a heading covers the articles up to the next
# heading of the same or a higher rank; a rubrica, up to the next heading of any rank.
HEADING_RANK: dict[str, int] = {
    "parte": 0,
    "livro": 0,
    "titulo": 1,
    "capitulo": 2,
    "secao": 3,
    "subsecao": 4,
}
RUBRICA_RANK: int = 5
RUBRICA_MAX_CHARS: int = 150  # a rubrica is a short title before an article
STRUCTURAL: str = "estrutural"
RUBRICA: str = "rubrica"
RANGE_COLUMNS: tuple[str, ...] = (
    "codigo",
    "grupo",
    "tipo",
    "nivel",
    "rotulo",
    "nome",
    "art_ini",
    "art_fim",
    "n_artigos",
    "bloco",
)

STRUCK_TAGS = frozenset({"strike", "s", "del"})  # revoked wording in Planalto's compiled texts
SKIP_TAGS = frozenset({"script", "style"})
BLOCK_TAGS = frozenset(
    {"p", "br", "div", "tr", "td", "table", "li", "h1", "h2", "h3", "h4", "h5", "h6"}
)
MARKER_RE = re.compile(
    r"^(PARTE|LIVRO|T[ÍI]TULO|CAP[ÍI]TULO|SE[ÇC][ÃA]O|SUBSE[ÇC][ÃA]O)\s+"
    r"([IVXLCDM]+(?:-[A-Z])?|[ÚU]NIC[OA]|GERAL|ESPECIAL)\b\s*[-–—]?\s*(.*)$",
    re.IGNORECASE,
)
BLOCK_ARTICLE_RE = re.compile(
    r"^Art\.?\s*(\d{1,3}(?:\.\d{3})?)\s*[º°o]?((?:-[A-Z]{1,2})*)(?![A-Za-z])"
)
ANNOTATION_INLINE_RE = re.compile(
    r"\s*\((?:Inclu[íi]d|Reda[çc][ãa]o|Vide|Revogad|Renumerad|Acrescid|Vig[êe]nci|Vetad)"
    r"[^)]*\)\.?",
    re.IGNORECASE,
)
NON_RUBRICA_RE = re.compile(
    r"^(?:§|Par[áa]grafo|Pena\b|[IVXLCDM]+\s*[-–—]|[a-z]\)|\d|\()", re.IGNORECASE
)
ARTICLE_NUMBER_RE = re.compile(r"^(\d+)[º°o]?((?:-[A-Za-z]{1,2})*)")
# Any "art. N" in a question, with or without the law (Spec 007, Stage 0).
ART_MENTION_RE = re.compile(r"\bart(?:igo)?s?\.?\s*\d", re.IGNORECASE)

ArticleKey = tuple[int, str]
CitedArticle = tuple[str, ArticleKey]  # (code sigla, article key)


class StatuteBlocks(HTMLParser):
    """Visible text blocks of a Planalto page, without struck-through (revoked) text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[str] = []
        self._buffer: list[str] = []
        self._struck = 0
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        self._struck += tag in STRUCK_TAGS
        self._skip += tag in SKIP_TAGS
        if tag in BLOCK_TAGS:
            self._flush()

    def handle_endtag(self, tag):
        if tag in STRUCK_TAGS:
            self._struck = max(0, self._struck - 1)
        if tag in SKIP_TAGS:
            self._skip = max(0, self._skip - 1)
        if tag in BLOCK_TAGS:
            self._flush()

    def handle_data(self, data):
        if not self._struck and not self._skip:
            self._buffer.append(data)

    def _flush(self) -> None:
        text = re.sub(r"\s+", " ", "".join(self._buffer)).strip()
        if text:
            self.blocks.append(text)
        self._buffer = []

    def close(self):
        super().close()
        self._flush()


def html_blocks(html: str) -> list[str]:
    """One text block per paragraph or line break, without revoked text."""
    parser = StatuteBlocks()
    parser.feed(html)
    parser.close()
    return parser.blocks


def strip_annotations(text: str) -> str:
    """``text`` without Planalto's editorial notes (``(Incluído pela Lei ...)`` and the like)."""
    return re.sub(r"\s+", " ", ANNOTATION_INLINE_RE.sub(" ", text)).strip(' .-–—”“"')


def is_annotation(block: str) -> bool:
    return block.startswith("(") and strip_annotations(block) == ""


def is_upper(block: str) -> bool:
    letters = [ch for ch in block if ch.isalpha()]
    return bool(letters) and all(ch.isupper() for ch in letters)


def article_key(number: int, suffix: str) -> ArticleKey:
    """Sortable key: ``121`` < ``121-A`` < ``122``; ``359-M`` < ``359-M-A``."""
    return (number, suffix.upper())


def article_label(key: ArticleKey) -> str:
    return f"{key[0]}-{key[1]}" if key[1] else str(key[0])


def parse_article(text: str) -> ArticleKey | None:
    """Key of an article written as ``121``, ``121-A``, ``3º-B`` or ``1.000``; None otherwise."""
    m = ARTICLE_NUMBER_RE.match(text.replace(".", ""))
    return article_key(int(m.group(1)), m.group(2).lstrip("-")) if m else None


def parse_code(html: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Headings (structural and rubricas) with their article ranges, and the articles, of a code.

    Blocks are read from the first structural heading on. An article is a block starting with
    ``Art.`` and its number (grouped revoked articles such as ``Art. 556. a Art. 560`` count by
    the first number). A structural heading's name is the first block after it that is not an
    editorial note, plus the following all-caps blocks (names split over lines). A rubrica is a
    short block right before an article that is not a heading, note, paragraph, item or penalty
    and does not end with ``:``, ``;`` or ``,``.
    """
    blocks = html_blocks(html)
    blocks = blocks[next(i for i, b in enumerate(blocks) if MARKER_RE.match(b)) :]
    n = len(blocks)
    articles = []
    for i, b in enumerate(blocks):
        if m := BLOCK_ARTICLE_RE.match(b):
            number = int(m.group(1).replace(".", ""))
            articles.append({"bloco": i, "chave": article_key(number, m.group(2).lstrip("-"))})
    article_blocks = {a["bloco"] for a in articles}

    headings, consumed = [], set()
    for i, b in enumerate(blocks):
        m = MARKER_RE.match(b)
        if not m:
            continue
        parts = [m.group(3)] if m.group(3).strip() else []
        j = i + 1
        while j < n and not parts:
            if is_annotation(blocks[j]):
                j += 1
                continue
            if MARKER_RE.match(blocks[j]) or j in article_blocks:
                break
            parts.append(blocks[j])
            consumed.add(j)
            j += 1
        while j < n:
            if is_annotation(blocks[j]):
                j += 1
                continue
            if MARKER_RE.match(blocks[j]) or j in article_blocks or not is_upper(blocks[j]):
                break
            parts.append(blocks[j])
            consumed.add(j)
            j += 1
        label = f"{m.group(1).upper()} {m.group(2).upper()}"
        kind = normalize(m.group(1))
        headings.append(
            {
                "bloco": i,
                "tipo": kind,
                "nivel": HEADING_RANK[kind],
                "rotulo": label,
                "nome": strip_annotations(" ".join(parts)) or label,
            }
        )

    for i, b in enumerate(blocks):
        if i in consumed or i in article_blocks or MARKER_RE.match(b) or is_annotation(b):
            continue
        j = i + 1
        while j < n and is_annotation(blocks[j]):
            j += 1
        if j not in article_blocks:
            continue
        text = strip_annotations(b)
        if (
            not text
            or len(text) > RUBRICA_MAX_CHARS
            or text[-1] in ":;,"
            or NON_RUBRICA_RE.match(text)
        ):
            continue
        headings.append(
            {"bloco": i, "tipo": RUBRICA, "nivel": RUBRICA_RANK, "rotulo": RUBRICA, "nome": text}
        )

    headings = pd.DataFrame(headings).sort_values("bloco").reset_index(drop=True)
    art = pd.DataFrame(articles)
    starts, ends, counts = [], [], []
    for h in headings.itertuples():
        later = headings[(headings.bloco > h.bloco) & (headings.nivel <= h.nivel)]
        end_block = int(later.bloco.min()) if len(later) else n
        inside = art[(art.bloco > h.bloco) & (art.bloco < end_block)]
        counts.append(len(inside))
        starts.append(inside.chave.iloc[0] if len(inside) else None)
        ends.append(inside.chave.iloc[-1] if len(inside) else None)
    headings["art_ini"], headings["art_fim"], headings["n_artigos"] = starts, ends, counts
    return headings, art


def load_codes(path: Path = DEFAULT_CODES_CSV) -> pd.DataFrame:
    """``codigos_planalto.csv``: sigla, file, URL and tree discipline of each code."""
    return pd.read_csv(path, dtype=str)


def read_code_texts(
    codes: pd.DataFrame,
    normas_dir: Path = DEFAULT_NORMAS_DIR,
    provenance_path: Path = DEFAULT_PROVENANCE_JSON,
) -> dict[str, str]:
    """Decoded text of each code; raises if a file differs from ``proveniencia.json``."""
    provenance = json.loads(provenance_path.read_text(encoding="utf-8"))
    texts = {}
    for c in codes.itertuples():
        path = normas_dir / c.arquivo
        content = path.read_bytes()
        meta = provenance["arquivos"][path.name]
        problems = [
            what
            for what, ok in (
                ("SHA-256", hashlib.sha256(content).hexdigest() == meta["sha256"]),
                ("bytes", len(content) == meta["bytes"]),
                ("URL", c.url == meta["url"]),
            )
            if not ok
        ]
        if problems:
            raise ValueError(f"{path} differs from {provenance_path.name}: {', '.join(problems)}")
        texts[c.sigla] = content.decode(provenance["codificacao"])
    return texts


def code_ids(codes: pd.DataFrame, registry: NormaRegistry) -> dict[str, str]:
    """Code sigla -> ``norma_id`` in the norm registry."""
    return {c.sigla: registry.sigla_to_id[norm_sigla(c.sigla)] for c in codes.itertuples()}


def load_bare_rule(
    registry: NormaRegistry,
    codes: pd.DataFrame,
    path: Path = DEFAULT_BARE_RULE_CSV,
) -> dict[str, str]:
    """``artigo_sem_lei.csv`` as ``disciplina_origem`` -> ``norma_id`` (Req. 9, question 10)."""
    rule = pd.read_csv(path, dtype=str)
    ids = code_ids(codes, registry)
    unknown = sorted(set(rule.sigla) - set(ids))
    if unknown:
        raise ValueError(f"{path.name} names codes missing from the code list: {unknown}")
    if rule.disciplina_origem.str.contains("Legislação Especial").any():
        raise ValueError(f"{path.name} must never resolve Legislação Especial (Req. 9)")
    return {r.disciplina_origem: ids[r.sigla] for r in rule.itertuples()}


def bare_article_code(
    source_discipline: str, refs: list[NormRef], mapping: dict[str, str]
) -> str | None:
    """The code a bare "art. N" resolves to under Req. 9, or None.

    Only when ``disciplina_origem`` names a code and no citation other than a súmula is of
    another norm.
    """
    code = mapping.get(source_discipline)
    if code is None:
        return None
    other_norms = {r.resolved_id or r.norma_id for r in refs if r.via != "sumula"} - {code}
    return None if other_norms else code


def build_ranges(codes: pd.DataFrame, texts: dict[str, str]) -> pd.DataFrame:
    """Every heading with at least one article, for every code, in ``RANGE_COLUMNS``."""
    frames = []
    for c in codes.itertuples():
        heads, _ = parse_code(texts[c.sigla])
        heads = heads[heads.n_artigos > 0].copy()
        heads["codigo"] = c.sigla
        heads["grupo"] = np.where(heads.tipo == RUBRICA, RUBRICA, STRUCTURAL)
        heads["art_ini"] = heads.art_ini.map(article_label)
        heads["art_fim"] = heads.art_fim.map(article_label)
        frames.append(heads)
    return pd.concat(frames, ignore_index=True)[list(RANGE_COLUMNS)]


def write_ranges(ranges: pd.DataFrame, path: Path = DEFAULT_RANGES_CSV) -> None:
    ranges[list(RANGE_COLUMNS)].to_csv(path, index=False, lineterminator="\n")


def load_ranges(path: Path = DEFAULT_RANGES_CSV) -> pd.DataFrame:
    """``faixas_artigos.csv`` with ``art_ini``/``art_fim`` as sortable article keys."""
    ranges = pd.read_csv(path, dtype={"art_ini": str, "art_fim": str, "rotulo": str})
    ranges["art_ini"] = ranges.art_ini.map(parse_article)
    ranges["art_fim"] = ranges.art_fim.map(parse_article)
    return ranges


def content_tokens(text: str) -> frozenset[str]:
    """Content words: ``normalize`` without the ``PT_STOPWORDS`` of the norm registry."""
    return frozenset(w for w in normalize(text).split() if w not in PT_STOPWORDS)


def link_ranges(
    ranges: pd.DataFrame, codes: pd.DataFrame, candidates: pd.DataFrame
) -> pd.DataFrame:
    """Links between ranges and active topics of the code's tree discipline.

    A range links to a topic when every word of the topic title is in the heading
    (``tema ⊆ cabeçalho``), or every word of a heading of at least 2 words is in the topic title
    (``cabeçalho ⊆ tema``). A heading name repeated among the structural headings, or among the
    rubricas, of the same code is generic and links nothing.
    """
    topic_tokens = {
        int(t): content_tokens(clean_topic_text(str(r.titulo))) for t, r in candidates.iterrows()
    }
    rows = []
    for c in codes.itertuples():
        heads = ranges[ranges.codigo == c.sigla].copy()
        heads["tokens"] = heads.nome.map(content_tokens)
        repeats = heads.groupby(["grupo", "tokens"]).bloco.transform("size")
        heads = heads[(repeats == 1) & (heads.tokens.map(len) > 0)]
        topics_here = candidates[candidates["disciplina"] == c.disciplina_arvore]
        for h in heads.itertuples():
            for t, topic in topics_here.iterrows():
                tt = topic_tokens[int(t)]
                if tt and tt <= h.tokens:
                    rule = "tema ⊆ cabeçalho"
                elif len(h.tokens) >= 2 and h.tokens <= tt:
                    rule = "cabeçalho ⊆ tema"
                else:
                    continue
                rows.append(
                    {
                        "codigo": c.sigla,
                        "grupo": h.grupo,
                        "cabecalho": f"{h.rotulo}: {h.nome}" if h.grupo == STRUCTURAL else h.nome,
                        "art_ini": h.art_ini,
                        "art_fim": h.art_fim,
                        "tema_id": int(t),
                        "nivel_tema": int(topic.nivel),
                        "titulo_tema": clean_topic_text(str(topic.titulo)),
                        "regra": rule,
                    }
                )
    return pd.DataFrame(rows)


def cited_articles(
    data: CaseData,
    refs_by_question: list[list[NormRef]],
    ids: dict[str, str],
    bare_rule: dict[str, str],
) -> tuple[list[set[CitedArticle]], list[set[CitedArticle]]]:
    """CP/CPP articles each question cites: (with the law named, bare "art. N" resolved).

    With the law: citations from ``parse_citations`` with an ``artigo`` whose resolved norm is
    one of the codes. Bare: when the question mentions an article (``ART_MENTION_RE``) but no
    citation has one, and ``bare_article_code`` resolves it, every number ``ARTICLE_RE`` finds
    in the text, assigned to that code.
    """
    sigla_of_id = {nid: s for s, nid in ids.items()}
    explicit_all, bare_all = [], []
    for refs, source, text in zip(
        refs_by_question, data.source_discipline, data.texts, strict=True
    ):
        explicit = {
            (sigla_of_id[nid], key)
            for r in refs
            if r.artigo
            and (nid := r.resolved_id or r.norma_id) in sigla_of_id
            and (key := parse_article(r.artigo))
        }
        bare: set[CitedArticle] = set()
        bare_only = bool(ART_MENTION_RE.search(text)) and not any(r.artigo for r in refs)
        if bare_only and (nid := bare_article_code(source, refs, bare_rule)) is not None:
            bare = {
                (sigla_of_id[nid], key)
                for m in ARTICLE_RE.finditer(text)
                if (key := parse_article(m.group(1)))
            }
        explicit_all.append(explicit)
        bare_all.append(bare)
    return explicit_all, bare_all


def artigo_no_candidato(
    data: CaseData,
    cited: list[set[CitedArticle]],
    links: pd.DataFrame,
    *,
    with_rubricas: bool,
) -> np.ndarray:
    """(questions x level-1 candidates) feature of ``E31``, in ``hierarchy.level == 1`` order.

    For each cited article ``a``, ``L1(a)`` is the set of level-1 topics linked to a range that
    contains ``a`` (a level-2 topic counts as its parent). The value for candidate ``c`` is the
    largest ``1 / |L1(a)|`` among the articles with ``c`` in ``L1(a)``, else ``0``: the form of
    ``norma_no_candidato`` (``E20``).
    """
    sub = links if with_rubricas else links[links.grupo == STRUCTURAL]
    l1_cols = np.flatnonzero(data.hierarchy.level == 1)
    l1_pos = {int(data.candidate_ids[c]): j for j, c in enumerate(l1_cols)}
    level = data.candidates["nivel"]

    def level1_of(topic_id: int) -> int:
        return topic_id if int(level.loc[topic_id]) == 1 else int(data.parents[topic_id])

    l1_of_article: dict[CitedArticle, frozenset[int]] = {}
    for sigla, key in {item for arts in cited for item in arts}:
        inside = np.array(
            [ini <= key <= fim for ini, fim in zip(sub.art_ini, sub.art_fim, strict=True)],
            dtype=bool,
        )
        rows = sub[(sub.codigo == sigla).to_numpy() & inside]
        l1_of_article[(sigla, key)] = frozenset(level1_of(int(t)) for t in rows.tema_id)

    mat = np.zeros((len(cited), len(l1_pos)))
    for q, arts in enumerate(cited):
        for item in arts:
            topics = l1_of_article[item]
            for t in topics:
                mat[q, l1_pos[t]] = max(mat[q, l1_pos[t]], 1.0 / len(topics))
    return mat
