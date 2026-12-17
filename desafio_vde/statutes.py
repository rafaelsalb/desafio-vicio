"""Generic Brazilian legal citation grammar, versioned norm registry and dynamic topic linking.

Promoted from Stage 1 (E19) of Spec 005 (``docs/specs/005-ordenacao-e-especificidade.md``),
executed and approved under Rafael's ``/goal`` authorization on 16/12/2026.

Design constraints enforced here (Spec 005, Requirements 2-6):
- Zero hardcoded laws, law numbers, aliases or acronyms in code: all statute content lives in
  ``references/normas/normas.csv`` (built from the official Federal Senate Open Data snapshot
  ``references/normas/senado_apelidos.csv`` plus generic mining from ``data/raw/``, preserving
  ``curado`` rows).
- Zero ``tema_id`` stored in the registry: ``link_to_topics`` recomputes norm -> topic links
  dynamically from ``temas.csv`` at runtime.
- Zero labels used anywhere in this module.
"""

from __future__ import annotations

from collections import Counter, defaultdict
import csv
from dataclasses import dataclass
from pathlib import Path
import re

import pandas as pd

from desafio_vde.config import PROJ_ROOT
from desafio_vde.features import clean_topic_text, normalize, topic_path

# --- A priori constants (documented in Spec 005 / Stage 1 notebook) -------------------------
YEAR_MIN: int = 1824  # first Brazilian Constitution
YEAR_MAX: int = 2026  # current year
TWO_DIGIT_PIVOT: int = 26  # yy <= 26 -> 2000 + yy; yy > 26 -> 1900 + yy
PERIODIC_ALIAS_THRESHOLD: int = 10  # skip periodic annual budget series (e.g., LOA/LDO)
ARTICLE_LOOKBACK_CHARS: int = 55  # max intra-clause lookback for "art. N"
MIN_ALIAS_NORM_CHARS: int = 4
MIN_SIGLA_CHARS: int = 2
MIN_CORE_WORDS: int = 2
MIN_CORE_CHARS: int = 10

DEFAULT_NORMAS_DIR: Path = PROJ_ROOT / "references" / "normas"
DEFAULT_SENADO_CSV: Path = DEFAULT_NORMAS_DIR / "senado_apelidos.csv"
DEFAULT_SENADO_PROV: Path = DEFAULT_NORMAS_DIR / "senado_proveniencia.json"
DEFAULT_NORMAS_CSV: Path = DEFAULT_NORMAS_DIR / "normas.csv"

REGISTRY_COLUMNS: tuple[str, ...] = (
    "norma_id",
    "tipo",
    "numero",
    "ano",
    "nomes",
    "siglas",
    "situacao",
    "sucedida_por",
    "origem",
    "evidencia",
    "atualizado_em",
)
VALID_SITUACOES: frozenset[str] = frozenset({"vigente", "revogada"})
VALID_ORIGENS: frozenset[str] = frozenset({"senado", "minerado", "senado+minerado", "curado"})
VALID_TIPOS: frozenset[str] = frozenset(
    {
        "lei",
        "lei-complementar",
        "decreto-lei",
        "decreto",
        "medida-provisoria",
        "emenda-constitucional",
        "constituicao",
        "sumula",
        "sumula-vinculante",
    }
)

SENADO_TIPO_MAP: dict[str, str] = {
    "LEI": "lei",
    "LCP": "lei-complementar",
    "DEL": "decreto-lei",
    "CON": "constituicao",
}

# Brazilian federative unit (UF) 2-letter geographic codes, never statute acronyms
BRAZIL_UF_SIGLAS: frozenset[str] = frozenset(
    {
        "AC",
        "AL",
        "AP",
        "AM",
        "BA",
        "CE",
        "DF",
        "ES",
        "GO",
        "MA",
        "MT",
        "MS",
        "MG",
        "PA",
        "PB",
        "PR",
        "PE",
        "PI",
        "RJ",
        "RN",
        "RS",
        "RO",
        "RR",
        "SC",
        "SP",
        "SE",
        "TO",
    }
)
ROMAN_RE = re.compile(r"^[IVXLCDM]+$")
PAREN_SIGLA_RE = re.compile(r"\(([A-Z][A-Z0-9/-]{1,9})\)")
TRAILING_SIGLA_RE = re.compile(r"\s+-\s+([A-Z]{2,8})$")
PAREN_STRIP_RE = re.compile(r"\s*\([^)]*\)")

# Generic apposition patterns for mining aliases around numbered citations
MINED_AFTER_PAREN_RE = re.compile(r"^\s*\(\s*([A-ZÀ-Ý][^()]{2,70}?)\s*\)")
MINED_BEFORE_PAREN_RE = re.compile(
    r"((?:Lei|Estatuto|C[óo]digo|Constitui[çc][ãa]o)\s+[A-Za-zÀ-ÿ0-9\s-]{3,60}?)\s*\(\s*$",
    re.IGNORECASE,
)
MINED_DENOM_RE = re.compile(
    r"^\s*,?\s*(?:conhecid[ao]|chamad[ao]|denominad[ao])\s+(?:como|de)\s+"
    r'["“]?([A-ZÀ-Ý][^.,;()"\n]{3,60}?)["”]?(?=[.,;)\n]|$)',
    re.IGNORECASE,
)
MINED_NOISE_TOKENS: frozenset[str] = frozenset(
    {
        "art",
        "artigo",
        "inciso",
        "paragrafo",
        "alterada",
        "revogada",
        "redacao",
        "vide",
        "incluido",
    }
)

# Generic Portuguese legal citation patterns (ordered most specific -> most general)
_MONTH_RE = (
    r"(?:janeiro|fevereiro|mar[çc]o|abril|maio|junho|julho|agosto|"
    r"setembro|outubro|novembro|dezembro)"
)
_YEAR_TAIL_RE = (
    rf"(?:\s*/\s*(\d{{2,4}})"
    rf"|\s*,?\s*de\s+\d{{1,2}}[º°o]?\s+de\s+{_MONTH_RE}\s+de\s+(\d{{4}}))?"
)
_NUM_DOT_RE = r"(\d{1,3}(?:\.\d{3})+|\d{1,6})"
_LEI_NUM_RE = r"(\d{1,3}(?:\.\d{3})+|\d{3,6})"
_NO_RE = r"(?:n[º°o\.]*\s*)?"

NUMBERED_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "lei-complementar",
        re.compile(
            rf"(?<![A-Za-zÀ-ÿ])(?:Lei\s+Complementar|Lei\s+Comp\.?|LCP|LC)\s*"
            rf"{_NO_RE}{_NUM_DOT_RE}{_YEAR_TAIL_RE}(?!\d)",
            re.IGNORECASE,
        ),
    ),
    (
        "decreto-lei",
        re.compile(
            rf"(?<![A-Za-zÀ-ÿ])(?:Decreto[\s-]+Lei|Dec\.?[\s-]+Lei|DL)\s*"
            rf"{_NO_RE}{_NUM_DOT_RE}{_YEAR_TAIL_RE}(?!\d)",
            re.IGNORECASE,
        ),
    ),
    (
        "medida-provisoria",
        re.compile(
            rf"(?<![A-Za-zÀ-ÿ])(?:Medida\s+Provis[óo]ria|MPV|MP)\s*"
            rf"(?:n[º°o\.]+\s*|(?=\d{{2,}})){_NUM_DOT_RE}(?:-\d+)?{_YEAR_TAIL_RE}(?!\d)",
            re.IGNORECASE,
        ),
    ),
    (
        "emenda-constitucional",
        re.compile(
            r"(?<![A-Za-zÀ-ÿ])(?:Emenda\s+Constitucional|EC)\s*"
            r"(?:n[º°o\.]+\s*|(?=\d{1,3}\b))(\d{1,3})(?:\s*/\s*(\d{2,4}))?(?!\d)",
            re.IGNORECASE,
        ),
    ),
    (
        "decreto",
        re.compile(
            rf"(?<![A-Za-zÀ-ÿ])(?:Decreto|Dec\.)\s*(?!-?\s*Lei\b)"
            rf"{_NO_RE}(\d{{1,3}}(?:\.\d{{3}})+|\d{{2,6}}){_YEAR_TAIL_RE}(?!\d)",
            re.IGNORECASE,
        ),
    ),
    (
        "lei",
        re.compile(
            rf"(?<![A-Za-zÀ-ÿ])(?:Lei(?:\s+(?:Federal|Ordin[áa]ria))?|L\.)\s*"
            rf"{_NO_RE}{_LEI_NUM_RE}{_YEAR_TAIL_RE}(?!\d)",
            re.IGNORECASE,
        ),
    ),
)

SUMULA_VINC_RE = re.compile(
    r"(?<![A-Za-zÀ-ÿ])(?:S[úu]mula\s+Vinculante|SV)\s*"
    r"(?:n[º°o\.]*\s*)?(\d{1,3})\b(?:\s*(?:d[oa]\s+|/\s*)?(STF))?",
    re.IGNORECASE,
)
SUMULA_RE = re.compile(
    r"(?<![A-Za-zÀ-ÿ])S[úu]mula\s*(?:n[º°o\.]*\s*)?(\d{1,4})\b"
    r"(?:\s*(?:d[oa]\s+|/\s*|,\s*)(STF|STJ|TST|TSE|STM))?",
    re.IGNORECASE,
)
ARTICLE_RE = re.compile(
    r"\bart(?:igo)?s?\.?\s*(\d+(?:\.\d+)?[º°o]?(?:-[A-Za-z])?)\b",
    re.IGNORECASE,
)
SHORT_SIGLA_PRE_RE = re.compile(
    r"(?:\bart(?:igo)?s?\.?|\binciso\b|\bpar[áa]grafo\b|§|\bd[oa]s?\b|\bn[oa]s?\b|"
    r"\bpel[oa]s?\b|\bconforme\b|\bsegundo\b)\s*$",
    re.IGNORECASE,
)
SHORT_SIGLA_POST_RE = re.compile(r"^\s*/\s*\d{2,4}\b")

BOILERPLATE_DESC_RE = re.compile(
    r"^(?:Subtema\s+de|Tema\s+de)\b.*?Path:\s*.*$",
    re.IGNORECASE | re.DOTALL,
)
LEI_PREFIX_RE = re.compile(r"^lei\s+(?:d[eoa]s?\s+)", re.IGNORECASE)
PT_STOPWORDS: frozenset[str] = frozenset(
    {
        "a",
        "o",
        "as",
        "os",
        "de",
        "do",
        "da",
        "dos",
        "das",
        "e",
        "em",
        "no",
        "na",
        "nos",
        "nas",
        "para",
        "por",
        "com",
        "contra",
        "sobre",
    }
)


@dataclass(frozen=True)
class NormaEntry:
    """One row of ``references/normas/normas.csv``."""

    norma_id: str
    tipo: str
    numero: str
    ano: int | None
    nomes: tuple[str, ...]
    siglas: tuple[str, ...]
    situacao: str
    sucedida_por: str
    origem: str
    evidencia: str
    atualizado_em: str

    def to_csv_row(self) -> dict[str, str]:
        return {
            "norma_id": self.norma_id,
            "tipo": self.tipo,
            "numero": self.numero,
            "ano": "" if self.ano is None else str(self.ano),
            "nomes": ";".join(self.nomes),
            "siglas": ";".join(self.siglas),
            "situacao": self.situacao,
            "sucedida_por": self.sucedida_por,
            "origem": self.origem,
            "evidencia": self.evidencia,
            "atualizado_em": self.atualizado_em,
        }


@dataclass(frozen=True)
class NormaRegistry:
    """Validated norm registry with alias, sigla and ``(tipo, numero)`` indexes."""

    entries: dict[str, NormaEntry]
    alias_to_id: dict[str, str]
    sigla_to_id: dict[str, str]
    type_num_to_ids: dict[tuple[str, str], tuple[str, ...]]


@dataclass(frozen=True)
class NormRef:
    """A parsed legal citation occurrence."""

    norma_id: str
    artigo: str | None
    raw: str
    via: str  # "numero", "sigla", "nome", "sumula"
    resolved_id: str | None = None


@dataclass(frozen=True)
class CompiledRegistryMatchers:
    """Pre-compiled regexes for scanning many texts against one ``NormaRegistry``."""

    sigla_re: re.Pattern[str] | None
    alias_re: re.Pattern[str] | None


def _split_semicolon(raw: str) -> tuple[str, ...]:
    seen: list[str] = []
    seen_norm: set[str] = set()
    for part in raw.split(";"):
        clean = " ".join(part.split()).strip()
        key = normalize(clean)
        if clean and key and key not in seen_norm:
            seen_norm.add(key)
            seen.append(clean)
    return tuple(seen)


def norm_sigla(sigla: str) -> str:
    """Normalize an uppercase acronym to ASCII alphanumerics."""
    return re.sub(r"[^A-Z0-9]+", "", sigla.upper())


def is_valid_sigla(sigla: str) -> bool:
    """Generic filter excluding 1-char strings, digits, Roman numerals and Brazilian UFs."""
    clean = norm_sigla(sigla)
    if (
        len(clean) < MIN_SIGLA_CHARS
        or clean.isdigit()
        or ROMAN_RE.match(clean)
        or clean in BRAZIL_UF_SIGLAS
    ):
        return False
    return bool(re.search(r"[A-Z]", clean))


def make_norma_id(tipo: str, numero: str, ano: int | None) -> str:
    """Build the canonical ``norma_id`` string."""
    if tipo == "constituicao":
        return f"constituicao:0:{ano}"
    if tipo in {"sumula", "sumula-vinculante"}:
        return f"{tipo}:{str(numero).strip().lower()}"
    num_clean = re.sub(r"\D+", "", str(numero))
    ano_part = str(ano) if ano is not None else "?"
    return f"{tipo}:{num_clean}:{ano_part}"


def expand_year(year_str: str | None) -> int | None:
    """Expand 2- or 4-digit year strings using ``TWO_DIGIT_PIVOT``."""
    if not year_str:
        return None
    val = int(year_str)
    if len(year_str) == 2:
        return (2000 + val) if val <= TWO_DIGIT_PIVOT else (1900 + val)
    if YEAR_MIN <= val <= YEAR_MAX:
        return val
    return None


def validate_and_build_registry(
    rows: list[dict[str, str]], *, source_name: str = "<memory>"
) -> NormaRegistry:
    """Validate registry rows (1-based CSV line numbers in errors) and build indexes."""
    entries: dict[str, NormaEntry] = {}
    row_line: dict[str, int] = {}
    alias_to_id: dict[str, str] = {}
    alias_line: dict[str, int] = {}
    sigla_to_id: dict[str, str] = {}
    sigla_line: dict[str, int] = {}
    type_num_map: dict[tuple[str, str], list[str]] = defaultdict(list)

    for idx, row in enumerate(rows, start=2):
        missing_cols = [c for c in REGISTRY_COLUMNS if c not in row]
        if missing_cols:
            raise ValueError(f"{source_name}:{idx}: colunas ausentes: {missing_cols}")

        norma_id = row["norma_id"].strip()
        if not norma_id:
            raise ValueError(f"{source_name}:{idx}: norma_id vazio")
        if norma_id in entries:
            raise ValueError(
                f"{source_name}:{idx}: norma_id duplicado '{norma_id}' "
                f"(já visto na linha {row_line[norma_id]})"
            )

        tipo = row["tipo"].strip()
        if tipo not in VALID_TIPOS:
            raise ValueError(f"{source_name}:{idx}: tipo inválido '{tipo}' em '{norma_id}'")

        numero = row["numero"].strip()
        ano_str = row["ano"].strip()
        ano: int | None = None
        if ano_str:
            if not ano_str.isdigit():
                raise ValueError(f"{source_name}:{idx}: ano inválido '{ano_str}' em '{norma_id}'")
            ano = int(ano_str)
            if not (YEAR_MIN <= ano <= YEAR_MAX):
                raise ValueError(
                    f"{source_name}:{idx}: ano fora da faixa [{YEAR_MIN}, {YEAR_MAX}]: "
                    f"{ano} em '{norma_id}'"
                )

        situacao = row["situacao"].strip()
        if situacao not in VALID_SITUACOES:
            raise ValueError(
                f"{source_name}:{idx}: situacao inválida '{situacao}' em '{norma_id}'"
            )

        origem = row["origem"].strip()
        if origem not in VALID_ORIGENS:
            raise ValueError(f"{source_name}:{idx}: origem inválida '{origem}' em '{norma_id}'")

        sucedida_por = row["sucedida_por"].strip()
        if sucedida_por and situacao != "revogada":
            raise ValueError(
                f"{source_name}:{idx}: norma '{norma_id}' com sucedida_por='{sucedida_por}' "
                "deve ter situacao='revogada'"
            )

        nomes = _split_semicolon(row["nomes"])
        siglas = tuple(
            s for s in _split_semicolon(row["siglas"]) if len(norm_sigla(s)) >= MIN_SIGLA_CHARS
        )

        for nome in nomes:
            key = normalize(nome)
            if key in alias_to_id:
                raise ValueError(
                    f"{source_name}:{idx}: apelido duplicado '{nome}' ('{key}') entre "
                    f"'{norma_id}' e '{alias_to_id[key]}' (linha {alias_line[key]})"
                )
            alias_to_id[key] = norma_id
            alias_line[key] = idx

        for sigla in siglas:
            key = norm_sigla(sigla)
            if key in sigla_to_id:
                raise ValueError(
                    f"{source_name}:{idx}: sigla duplicada '{sigla}' ('{key}') entre "
                    f"'{norma_id}' e '{sigla_to_id[key]}' (linha {sigla_line[key]})"
                )
            sigla_to_id[key] = norma_id
            sigla_line[key] = idx

        entry = NormaEntry(
            norma_id=norma_id,
            tipo=tipo,
            numero=numero,
            ano=ano,
            nomes=nomes,
            siglas=siglas,
            situacao=situacao,
            sucedida_por=sucedida_por,
            origem=origem,
            evidencia=row["evidencia"].strip(),
            atualizado_em=row["atualizado_em"].strip(),
        )
        entries[norma_id] = entry
        row_line[norma_id] = idx
        if numero:
            type_num_map[(tipo, numero)].append(norma_id)

    # Validate sucedida_por chains: target exists, no cycle, ends in a vigente norm
    for norma_id, entry in entries.items():
        if not entry.sucedida_por:
            continue
        visited = {norma_id}
        curr = entry.sucedida_por
        while True:
            if curr not in entries:
                raise ValueError(
                    f"{source_name}:{row_line[norma_id]}: sucedida_por '{curr}' de '{norma_id}' "
                    "não existe no registro"
                )
            if curr in visited:
                raise ValueError(
                    f"{source_name}:{row_line[norma_id]}: ciclo em sucedida_por envolvendo "
                    f"'{norma_id}' e '{curr}'"
                )
            visited.add(curr)
            target = entries[curr]
            if not target.sucedida_por:
                if target.situacao != "vigente":
                    raise ValueError(
                        f"{source_name}:{row_line[norma_id]}: cadeia sucedida_por de "
                        f"'{norma_id}' termina em '{curr}' que tem situacao='{target.situacao}' "
                        "(esperado 'vigente')"
                    )
                break
            curr = target.sucedida_por

    return NormaRegistry(
        entries=entries,
        alias_to_id=alias_to_id,
        sigla_to_id=sigla_to_id,
        type_num_to_ids={k: tuple(sorted(v)) for k, v in type_num_map.items()},
    )


def load_registry(path: Path = DEFAULT_NORMAS_CSV) -> NormaRegistry:
    """Load and strictly validate ``references/normas/normas.csv``."""
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if tuple(reader.fieldnames or ()) != REGISTRY_COLUMNS:
            raise ValueError(
                f"{path}:1: cabeçalho inválido {reader.fieldnames}; "
                f"esperado {list(REGISTRY_COLUMNS)}"
            )
        rows = list(reader)
    return validate_and_build_registry(rows, source_name=str(path))


def write_registry(entries: list[NormaEntry] | dict[str, NormaEntry], path: Path) -> None:
    """Write ``normas.csv`` in deterministic canonical order."""
    items = list(entries.values()) if isinstance(entries, dict) else list(entries)
    items.sort(
        key=lambda e: (e.tipo, e.ano or 0, int(e.numero) if e.numero.isdigit() else 0, e.norma_id)
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(REGISTRY_COLUMNS))
        writer.writeheader()
        for item in items:
            writer.writerow(item.to_csv_row())


def resolve(norma_id: str, registry: NormaRegistry) -> str:
    """Follow ``sucedida_por`` until the active successor (or return ``norma_id`` if absent)."""
    curr = norma_id
    seen: set[str] = set()
    while curr in registry.entries and curr not in seen:
        seen.add(curr)
        nxt = registry.entries[curr].sucedida_por
        if not nxt:
            return curr
        curr = nxt
    return curr


def _lookback_article(text: str, start_pos: int) -> str | None:
    window = text[max(0, start_pos - ARTICLE_LOOKBACK_CHARS) : start_pos]
    for sep in (";", "?", "!", "\n"):
        if sep in window:
            window = window.rsplit(sep, 1)[-1]
    matches = list(ARTICLE_RE.finditer(window))
    if not matches:
        return None
    return matches[-1].group(1).replace(".", "").rstrip("º°o")


def _resolve_missing_year(tipo: str, numero: str, registry: NormaRegistry | None) -> str:
    if registry is None:
        return make_norma_id(tipo, numero, None)
    cands = registry.type_num_to_ids.get((tipo, numero), ())
    if len(cands) == 1:
        return cands[0]
    if len(cands) > 1:
        vigentes = [c for c in cands if registry.entries[c].situacao == "vigente"]
        if len(vigentes) == 1:
            return vigentes[0]
    return make_norma_id(tipo, numero, None)


def _overlaps(span: tuple[int, int], occupied: list[tuple[int, int]]) -> bool:
    s, e = span
    return any(not (e <= os or s >= oe) for os, oe in occupied)


def compile_registry_matchers(registry: NormaRegistry) -> CompiledRegistryMatchers:
    """Compile sigla and alias regexes once for fast repeated calls to ``parse_citations``."""
    siglas_sorted = sorted(
        (s for e in registry.entries.values() for s in e.siglas),
        key=len,
        reverse=True,
    )
    sigla_re = (
        re.compile(
            r"(?<![A-Za-zÀ-ÿ0-9])("
            + "|".join(re.escape(s) for s in dict.fromkeys(siglas_sorted))
            + r")(?![A-Za-zÀ-ÿ0-9])"
        )
        if siglas_sorted
        else None
    )
    aliases_sorted = sorted(
        (k for k in registry.alias_to_id if len(k) >= MIN_ALIAS_NORM_CHARS),
        key=len,
        reverse=True,
    )
    alias_re = (
        re.compile(r"\b(" + "|".join(re.escape(a) for a in aliases_sorted) + r")\b")
        if aliases_sorted
        else None
    )
    return CompiledRegistryMatchers(sigla_re=sigla_re, alias_re=alias_re)


def parse_citations(
    text: str,
    registry: NormaRegistry | None = None,
    *,
    matchers: CompiledRegistryMatchers | None = None,
) -> list[NormRef]:
    """Extract legal citations (numbered statutes, súmulas, and registry siglas/names)."""
    refs: list[NormRef] = []
    occupied: list[tuple[int, int]] = []

    for tipo, pat in NUMBERED_PATTERNS:
        for m in pat.finditer(text):
            if _overlaps(m.span(), occupied):
                continue
            numero = re.sub(r"\D+", "", m.group(1)).lstrip("0") or "0"
            year_raw = m.group(2) if m.lastindex and m.lastindex >= 2 else None
            if not year_raw and m.lastindex and m.lastindex >= 3:
                year_raw = m.group(3)
            ano = expand_year(year_raw)
            norma_id = (
                make_norma_id(tipo, numero, ano)
                if ano is not None
                else _resolve_missing_year(tipo, numero, registry)
            )
            occupied.append(m.span())
            artigo = _lookback_article(text, m.start())
            resolved = resolve(norma_id, registry) if registry is not None else norma_id
            refs.append(
                NormRef(
                    norma_id=norma_id,
                    artigo=artigo,
                    raw=m.group(0).strip(),
                    via="numero",
                    resolved_id=resolved,
                )
            )

    for m in SUMULA_VINC_RE.finditer(text):
        if _overlaps(m.span(), occupied):
            continue
        occupied.append(m.span())
        num = m.group(1).lstrip("0") or "0"
        nid = f"sumula-vinculante:stf:{num}"
        refs.append(
            NormRef(
                norma_id=nid, artigo=None, raw=m.group(0).strip(), via="sumula", resolved_id=nid
            )
        )

    for m in SUMULA_RE.finditer(text):
        if _overlaps(m.span(), occupied):
            continue
        occupied.append(m.span())
        num = m.group(1).lstrip("0") or "0"
        court = (m.group(2) or "geral").lower()
        nid = f"sumula:{court}:{num}"
        refs.append(
            NormRef(
                norma_id=nid, artigo=None, raw=m.group(0).strip(), via="sumula", resolved_id=nid
            )
        )

    if registry is not None:
        if matchers is None:
            matchers = compile_registry_matchers(registry)

        if matchers.sigla_re is not None:
            for m in matchers.sigla_re.finditer(text):
                if _overlaps(m.span(), occupied):
                    continue
                sig_raw = m.group(1)
                sig_key = norm_sigla(sig_raw)
                nid = registry.sigla_to_id.get(sig_key)
                if not nid:
                    continue
                if len(sig_key) == 2:
                    pre = text[max(0, m.start() - 25) : m.start()]
                    post = text[m.end() : m.end() + 10]
                    if not (SHORT_SIGLA_PRE_RE.search(pre) or SHORT_SIGLA_POST_RE.search(post)):
                        continue
                occupied.append(m.span())
                artigo = _lookback_article(text, m.start())
                refs.append(
                    NormRef(
                        norma_id=nid,
                        artigo=artigo,
                        raw=sig_raw,
                        via="sigla",
                        resolved_id=resolve(nid, registry),
                    )
                )

        if matchers.alias_re is not None:
            norm_text = normalize(text)
            for m in matchers.alias_re.finditer(norm_text):
                alias_key = m.group(1)
                nid = registry.alias_to_id.get(alias_key)
                if not nid:
                    continue
                refs.append(
                    NormRef(
                        norma_id=nid,
                        artigo=None,
                        raw=alias_key,
                        via="nome",
                        resolved_id=resolve(nid, registry),
                    )
                )

    return refs


def canonical_tokens(refs: list[NormRef]) -> list[str]:
    """Deduplicated canonical norm tokens (order-preserving)."""
    tokens: list[str] = []
    seen: set[str] = set()
    for ref in refs:
        target = ref.resolved_id or ref.norma_id
        tok = "norma_" + re.sub(r"[^a-z0-9]+", "_", target.lower()).strip("_")
        if tok not in seen:
            seen.add(tok)
            tokens.append(tok)
    return tokens


def _parse_senado_apelido(
    apelido_bruto: str, tipo_consulta: str, norma_nome: str
) -> tuple[list[str], list[str]]:
    parts = [p.strip() for p in apelido_bruto.split(",")[1:] if p.strip()]
    nomes: list[str] = []
    siglas: list[str] = []
    if not parts and tipo_consulta == "CON" and norma_nome.strip():
        nomes.append(norma_nome.strip())
    for part in parts:
        for m in PAREN_SIGLA_RE.finditer(part):
            cand = m.group(1).strip()
            if is_valid_sigla(cand):
                siglas.append(cand)
        clean = PAREN_STRIP_RE.sub("", part).strip()
        m_trail = TRAILING_SIGLA_RE.search(clean)
        if m_trail:
            cand = m_trail.group(1).strip()
            if is_valid_sigla(cand):
                siglas.append(cand)
            clean = clean[: m_trail.start()].strip()
        if len(normalize(clean)) >= MIN_ALIAS_NORM_CHARS:
            nomes.append(clean)
    return nomes, siglas


def ingest_senado_catalog(
    df: pd.DataFrame, *, updated_on: str
) -> tuple[dict[str, NormaEntry], dict[str, list[str]]]:
    """Convert ``senado_apelidos.csv`` into candidate ``NormaEntry`` rows + collision log."""
    alias_freq: Counter[str] = Counter()
    parsed_rows: list[tuple[dict[str, str], list[str], list[str]]] = []
    for row in df.to_dict(orient="records"):
        nomes, siglas = _parse_senado_apelido(
            row["apelido_bruto"], row["tipo_consulta"], row["norma_nome"]
        )
        parsed_rows.append((row, nomes, siglas))
        for n in {normalize(x) for x in nomes}:
            alias_freq[n] += 1

    periodic_aliases = {n for n, c in alias_freq.items() if c >= PERIODIC_ALIAS_THRESHOLD}
    raw_entries: dict[str, dict] = {}
    senado_id_to_norma_id: dict[str, str] = {}
    skipped_periodic = 0

    for row, nomes, siglas in parsed_rows:
        if nomes and all(normalize(n) in periodic_aliases for n in nomes):
            skipped_periodic += 1
            continue
        tipo = SENADO_TIPO_MAP.get(row["tipo_consulta"])
        if not tipo:
            continue
        ano = int(row["ano"]) if str(row["ano"]).isdigit() else None
        if ano is not None and not (YEAR_MIN <= ano <= YEAR_MAX):
            continue
        numero = (
            "0"
            if tipo == "constituicao"
            else re.sub(r"\D+", "", str(row["numero"])).lstrip("0") or "0"
        )
        norma_id = make_norma_id(tipo, numero, ano)
        senado_id_to_norma_id[str(row["senado_id"])] = norma_id
        situacao = "revogada" if row.get("situacao_senado") == "R" else "vigente"
        raw_entries[norma_id] = {
            "norma_id": norma_id,
            "tipo": tipo,
            "numero": numero,
            "ano": ano,
            "nomes": list(dict.fromkeys(nomes)),
            "siglas": list(dict.fromkeys(siglas)),
            "situacao": situacao,
            "revogada_por_senado_id": str(row.get("revogada_por_senado_id", "")).strip(),
            "senado_id": str(row["senado_id"]),
        }

    for rec in raw_entries.values():
        target_sid = rec["revogada_por_senado_id"]
        target_nid = senado_id_to_norma_id.get(target_sid, "")
        rec["sucedida_por"] = (
            target_nid
            if (
                rec["situacao"] == "revogada"
                and target_nid in raw_entries
                and target_nid != rec["norma_id"]
            )
            else ""
        )

    for nid, rec in raw_entries.items():
        if not rec["sucedida_por"]:
            continue
        seen = {nid}
        curr = rec["sucedida_por"]
        ok = True
        while curr:
            if curr in seen or curr not in raw_entries:
                ok = False
                break
            seen.add(curr)
            nxt = raw_entries[curr]["sucedida_por"]
            if not nxt:
                ok = raw_entries[curr]["situacao"] == "vigente"
                break
            curr = nxt
        if not ok:
            rec["sucedida_por"] = ""

    audit: dict[str, list[str]] = {
        "skipped_periodic": [str(skipped_periodic)],
        "dropped_ambiguous_aliases": [],
        "dropped_ambiguous_siglas": [],
    }
    for field_name, norm_fn, audit_key in (
        ("nomes", normalize, "dropped_ambiguous_aliases"),
        ("siglas", norm_sigla, "dropped_ambiguous_siglas"),
    ):
        claimants: dict[str, list[str]] = defaultdict(list)
        for nid, rec in raw_entries.items():
            for val in rec[field_name]:
                claimants[norm_fn(val)].append(nid)

        drop_from: dict[str, set[str]] = defaultdict(set)
        for key, nids in claimants.items():
            uniq_nids = list(dict.fromkeys(nids))
            if len(uniq_nids) <= 1:
                continue
            vigentes = [n for n in uniq_nids if raw_entries[n]["situacao"] == "vigente"]
            if len(vigentes) == 1:
                winner = vigentes[0]
                for loser in uniq_nids:
                    if loser != winner:
                        drop_from[loser].add(key)
            else:
                audit[audit_key].append(f"{key} ({', '.join(sorted(uniq_nids))})")
                for n in uniq_nids:
                    drop_from[n].add(key)

        for nid, keys_to_drop in drop_from.items():
            raw_entries[nid][field_name] = [
                v for v in raw_entries[nid][field_name] if norm_fn(v) not in keys_to_drop
            ]

    entries = {
        nid: NormaEntry(
            norma_id=nid,
            tipo=rec["tipo"],
            numero=rec["numero"],
            ano=rec["ano"],
            nomes=tuple(_split_semicolon(";".join(rec["nomes"]))),
            siglas=tuple(_split_semicolon(";".join(rec["siglas"]))),
            situacao=rec["situacao"],
            sucedida_por=rec["sucedida_por"],
            origem="senado",
            evidencia=f"senado_id={rec['senado_id']}",
            atualizado_em=updated_on,
        )
        for nid, rec in raw_entries.items()
    }
    return entries, audit


def _clean_mined_alias(raw: str) -> tuple[str | None, str | None]:
    text = " ".join(raw.split()).strip(" -–—,.;:")
    if not text:
        return None, None
    if re.fullmatch(r"[A-Z][A-Z0-9/-]{1,7}", text) and is_valid_sigla(text):
        return None, text
    normed = normalize(text)
    tokens = normed.split()
    if len(normed) < MIN_ALIAS_NORM_CHARS or len(tokens) < 2 or len(tokens) > 9:
        return None, None
    if any(t in MINED_NOISE_TOKENS for t in tokens):
        return None, None
    if not re.match(
        r"^(?:Lei|Estatuto|C[óo]digo|Constitui[çc][ãa]o|Regimento|Marco)\b",
        text,
        re.IGNORECASE,
    ):
        return None, None
    return text, None


def mine_from_questions(
    question_ids: list[str],
    question_texts: list[str],
    base_registry: NormaRegistry,
    *,
    updated_on: str,
) -> tuple[dict[str, NormaEntry], list[dict[str, str]]]:
    """Mine numbered norms, corpus evidence and apposition aliases from question texts."""
    norm_qids: dict[str, list[str]] = defaultdict(list)
    norm_nomes: dict[str, list[str]] = defaultdict(list)
    norm_siglas: dict[str, list[str]] = defaultdict(list)
    unresolved_mentions: list[dict[str, str]] = []

    for qid, text in zip(question_ids, question_texts, strict=True):
        occupied: list[tuple[int, int]] = []
        for tipo, pat in NUMBERED_PATTERNS:
            for m in pat.finditer(text):
                if _overlaps(m.span(), occupied):
                    continue
                occupied.append(m.span())
                numero = re.sub(r"\D+", "", m.group(1)).lstrip("0") or "0"
                year_raw = m.group(2) if m.lastindex and m.lastindex >= 2 else None
                if not year_raw and m.lastindex and m.lastindex >= 3:
                    year_raw = m.group(3)
                ano = expand_year(year_raw)
                nid = (
                    make_norma_id(tipo, numero, ano)
                    if ano is not None
                    else _resolve_missing_year(tipo, numero, base_registry)
                )
                if nid.endswith(":?"):
                    unresolved_mentions.append(
                        {"question_id": qid, "norma_id": nid, "raw": m.group(0).strip()}
                    )
                    continue
                if qid not in norm_qids[nid]:
                    norm_qids[nid].append(qid)

                after = text[m.end() : m.end() + 90]
                before = text[max(0, m.start() - 80) : m.start()]
                for cand_m in (
                    MINED_AFTER_PAREN_RE.search(after),
                    MINED_DENOM_RE.search(after),
                    MINED_BEFORE_PAREN_RE.search(before),
                ):
                    if cand_m:
                        nome, sigla = _clean_mined_alias(cand_m.group(1))
                        if nome:
                            norm_nomes[nid].append(nome)
                        if sigla:
                            norm_siglas[nid].append(sigla)

    mined: dict[str, NormaEntry] = {}
    for nid, qids in norm_qids.items():
        tipo, numero, ano_str = nid.split(":")
        ano = int(ano_str) if ano_str.isdigit() else None
        if ano is not None and not (YEAR_MIN <= ano <= YEAR_MAX):
            continue
        sample_qids = ",".join(qids[:5])
        mined[nid] = NormaEntry(
            norma_id=nid,
            tipo=tipo,
            numero=numero,
            ano=ano,
            nomes=tuple(_split_semicolon(";".join(norm_nomes[nid]))),
            siglas=tuple(_split_semicolon(";".join(norm_siglas[nid]))),
            situacao="vigente",
            sucedida_por="",
            origem="minerado",
            evidencia=f"{len(qids)} questoes ({sample_qids})",
            atualizado_em=updated_on,
        )
    return mined, unresolved_mentions


def merge_registry(
    existing: dict[str, NormaEntry],
    senado_entries: dict[str, NormaEntry],
    mined_entries: dict[str, NormaEntry],
    *,
    updated_on: str,
) -> tuple[dict[str, NormaEntry], dict[str, list[str]]]:
    """Incrementally merge Senate catalog + mined norms into ``existing`` (idempotent).

    Rows with ``origem == "curado"`` are never overwritten.
    """
    merged: dict[str, NormaEntry] = {}
    diff: dict[str, list[str]] = {
        "new_norms": [],
        "new_aliases": [],
        "new_siglas": [],
        "skipped_curado": [],
        "skipped_colliding_mined": [],
    }
    claimed_aliases: dict[str, str] = {}
    claimed_siglas: dict[str, str] = {}

    for nid, entry in existing.items():
        if entry.origem == "curado":
            merged[nid] = entry
            for n in entry.nomes:
                claimed_aliases[normalize(n)] = nid
            for s in entry.siglas:
                claimed_siglas[norm_sigla(s)] = nid

    for nid in sorted(set(existing) | set(senado_entries) | set(mined_entries)):
        if nid in merged:
            if nid in senado_entries or nid in mined_entries:
                diff["skipped_curado"].append(nid)
            continue

        ex = existing.get(nid)
        se = senado_entries.get(nid)
        mi = mined_entries.get(nid)
        if ex is None:
            diff["new_norms"].append(nid)

        base = se or ex or mi
        assert base is not None

        if se and mi:
            origem = "senado+minerado"
            evidencia = f"{se.evidencia}; {mi.evidencia}"
        elif se:
            origem = "senado"
            evidencia = se.evidencia
        elif mi:
            origem = "minerado"
            evidencia = mi.evidencia
        else:
            origem = base.origem
            evidencia = base.evidencia

        nomes_acc: list[str] = []
        siglas_acc: list[str] = []
        ex_nome_keys = {normalize(n) for n in (ex.nomes if ex else ())}
        ex_sigla_keys = {norm_sigla(s) for s in (ex.siglas if ex else ())}

        for src_name, src in (("existing", ex), ("senado", se), ("minerado", mi)):
            if src is None:
                continue
            for n in src.nomes:
                k = normalize(n)
                owner = claimed_aliases.get(k)
                if owner and owner != nid:
                    if src_name == "minerado":
                        diff["skipped_colliding_mined"].append(f"nome:{n} ({nid} vs {owner})")
                    continue
                if k not in {normalize(x) for x in nomes_acc}:
                    nomes_acc.append(n)
                    claimed_aliases[k] = nid
                    if ex is not None and k not in ex_nome_keys:
                        diff["new_aliases"].append(f"{nid}: {n}")
            for s in src.siglas:
                k = norm_sigla(s)
                owner = claimed_siglas.get(k)
                if owner and owner != nid:
                    if src_name == "minerado":
                        diff["skipped_colliding_mined"].append(f"sigla:{s} ({nid} vs {owner})")
                    continue
                if k not in {norm_sigla(x) for x in siglas_acc}:
                    siglas_acc.append(s)
                    claimed_siglas[k] = nid
                    if ex is not None and k not in ex_sigla_keys:
                        diff["new_siglas"].append(f"{nid}: {s}")

        unchanged = (
            ex is not None
            and ex.nomes == tuple(nomes_acc)
            and ex.siglas == tuple(siglas_acc)
            and ex.evidencia == evidencia
            and ex.origem == origem
        )
        merged[nid] = NormaEntry(
            norma_id=nid,
            tipo=base.tipo,
            numero=base.numero,
            ano=base.ano,
            nomes=tuple(nomes_acc),
            siglas=tuple(siglas_acc),
            situacao=base.situacao,
            sucedida_por=base.sucedida_por,
            origem=origem,
            evidencia=evidencia,
            atualizado_em=ex.atualizado_em if unchanged else updated_on,
        )

    return merged, diff


def strip_topic_boilerplate(desc: str) -> str:
    """Drop the auto-generated ``Subtema de ... Path: ...`` boilerplate from ``descricao``."""
    text = str(desc or "").strip()
    if not text or BOILERPLATE_DESC_RE.match(text):
        return ""
    return clean_topic_text(text)


def _pt_singular_token(tok: str) -> str:
    if len(tok) <= 3:
        return tok
    if tok.endswith("oes") and len(tok) >= 5:
        return tok[:-3] + "ao"
    if tok.endswith("ais") and len(tok) >= 5:
        return tok[:-3] + "al"
    if tok.endswith("eis") and len(tok) >= 5:
        return tok[:-3] + "el"
    if tok.endswith("s") and not tok.endswith(("ss", "is")):
        return tok[:-1]
    return tok


def _pt_singular_phrase(text: str) -> str:
    return " ".join(_pt_singular_token(t) for t in normalize(text).split())


def link_to_topics(registry: NormaRegistry, topics_df: pd.DataFrame) -> pd.DataFrame:
    """Dynamically link registry norms to active level 1-2 topics (no ``tema_id`` in registry)."""
    active = topics_df[topics_df["nivel"].isin([1, 2])]
    matchers = compile_registry_matchers(registry)

    core_multi_to_nids: dict[str, list[tuple[str, str]]] = defaultdict(list)
    core_exact_to_nids: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for nid, entry in registry.entries.items():
        eff_nid = resolve(nid, registry)
        for nome in entry.nomes:
            norm_nome = normalize(nome)
            m = LEI_PREFIX_RE.match(norm_nome)
            if not m:
                continue
            core_raw = norm_nome[m.end() :].strip()
            core_sing = _pt_singular_phrase(core_raw)
            content_words = [w for w in core_sing.split() if w not in PT_STOPWORDS]
            if len(content_words) >= MIN_CORE_WORDS and len(core_raw) >= MIN_CORE_CHARS:
                core_multi_to_nids[core_sing].append((eff_nid, nome))
            elif len(content_words) == 1 and len(content_words[0]) >= 5:
                core_exact_to_nids[core_sing].append((eff_nid, nome))

    unique_core_multi: dict[str, tuple[str, str]] = {
        core: pairs[0]
        for core, pairs in core_multi_to_nids.items()
        if len({p[0] for p in pairs}) == 1
    }
    unique_core_exact: dict[str, tuple[str, str]] = {
        core: pairs[0]
        for core, pairs in core_exact_to_nids.items()
        if len({p[0] for p in pairs}) == 1
    }

    core_re = (
        re.compile(
            r"\b("
            + "|".join(re.escape(c) for c in sorted(unique_core_multi, key=len, reverse=True))
            + r")\b"
        )
        if unique_core_multi
        else None
    )

    links: list[dict[str, object]] = []
    seen_pairs: set[tuple[str, int]] = set()

    for tema_id, row in active.iterrows():
        tid = int(tema_id)
        title_clean = clean_topic_text(str(row["titulo"]))
        path_clean = topic_path(str(row["caminho"]))
        desc_clean = strip_topic_boilerplate(row.get("descricao", ""))

        title_norm = normalize(title_clean)
        title_sing = _pt_singular_phrase(title_clean)
        path_norm = normalize(path_clean)
        desc_norm = normalize(desc_clean)

        if matchers.alias_re is not None:
            for field_label, text_norm in (
                ("titulo", title_norm),
                ("caminho", path_norm),
                ("descricao", desc_norm),
            ):
                if not text_norm:
                    continue
                for m in matchers.alias_re.finditer(text_norm):
                    alias_key = m.group(1)
                    nid = resolve(registry.alias_to_id[alias_key], registry)
                    if (nid, tid) not in seen_pairs:
                        seen_pairs.add((nid, tid))
                        links.append(
                            {
                                "norma_id": nid,
                                "tema_id": tid,
                                "nivel": int(row["nivel"]),
                                "tema_caminho": str(row["caminho"]),
                                "metodo": "exato_apelido",
                                "evidencia": f"{field_label}: '{alias_key}'",
                            }
                        )

        if matchers.sigla_re is not None:
            for field_label, raw_txt in (("titulo", title_clean), ("descricao", desc_clean)):
                if not raw_txt:
                    continue
                for m in matchers.sigla_re.finditer(raw_txt):
                    sig_raw = m.group(1)
                    sig_key = norm_sigla(sig_raw)
                    if len(sig_key) < 3 and field_label != "titulo":
                        continue
                    nid = resolve(registry.sigla_to_id[sig_key], registry)
                    if (nid, tid) not in seen_pairs:
                        seen_pairs.add((nid, tid))
                        links.append(
                            {
                                "norma_id": nid,
                                "tema_id": tid,
                                "nivel": int(row["nivel"]),
                                "tema_caminho": str(row["caminho"]),
                                "metodo": "exato_sigla",
                                "evidencia": f"{field_label}: '{sig_raw}'",
                            }
                        )

        if core_re is not None and title_sing:
            for m in core_re.finditer(title_sing):
                core = m.group(1)
                nid, orig_nome = unique_core_multi[core]
                if (nid, tid) not in seen_pairs:
                    seen_pairs.add((nid, tid))
                    links.append(
                        {
                            "norma_id": nid,
                            "tema_id": tid,
                            "nivel": int(row["nivel"]),
                            "tema_caminho": str(row["caminho"]),
                            "metodo": "nucleo_apelido",
                            "evidencia": f"titulo: '{core}' <- '{orig_nome}'",
                        }
                    )

        if title_sing in unique_core_exact:
            nid, orig_nome = unique_core_exact[title_sing]
            if (nid, tid) not in seen_pairs:
                seen_pairs.add((nid, tid))
                links.append(
                    {
                        "norma_id": nid,
                        "tema_id": tid,
                        "nivel": int(row["nivel"]),
                        "tema_caminho": str(row["caminho"]),
                        "metodo": "nucleo_apelido",
                        "evidencia": f"titulo_exato: '{title_sing}' <- '{orig_nome}'",
                    }
                )

        for field_label, raw_txt in (
            ("titulo", title_clean),
            ("descricao", str(row.get("descricao", "") or "")),
        ):
            if not raw_txt:
                continue
            for ref in parse_citations(raw_txt, registry, matchers=matchers):
                if ref.via != "numero":
                    continue
                nid = ref.resolved_id or ref.norma_id
                if nid in registry.entries and (nid, tid) not in seen_pairs:
                    seen_pairs.add((nid, tid))
                    links.append(
                        {
                            "norma_id": nid,
                            "tema_id": tid,
                            "nivel": int(row["nivel"]),
                            "tema_caminho": str(row["caminho"]),
                            "metodo": "numero_no_tema",
                            "evidencia": f"{field_label}: '{ref.raw}'",
                        }
                    )

    cols = ["norma_id", "tema_id", "nivel", "tema_caminho", "metodo", "evidencia"]
    if not links:
        return pd.DataFrame(columns=cols)
    return (
        pd.DataFrame(links, columns=cols)
        .sort_values(["norma_id", "nivel", "tema_id"])
        .reset_index(drop=True)
    )
