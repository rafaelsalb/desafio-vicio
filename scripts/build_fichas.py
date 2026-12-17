"""Build the contrastive topic cards of Spec 007 (``E27``) with an LLM, at build time only.

Usage: ``make fichas-piloto`` (5 topics, into ``data/interim/fichas_piloto/``), then
``make fichas`` (all 109 level-1 topics, into ``references/temas_enriquecidos/``).

The model is called through the ``opencode`` CLI (OpenCode Go). Every fixed value (model,
variant, prices, 5-hour window, cap, parallelism, attempts, field limits, pilot rule) lives in
``references/temas_enriquecidos/config.json`` and the prompts in ``prompt_sistema.md`` and
``prompt_usuario.md`` next to it. The script reads only ``temas.csv`` and
the statute registry, never the questions or ``folha_verdade.csv``, and each call runs in an
empty temporary folder with an agent that has every tool denied, so the model sees only the
prompt. ``make publicacao`` never runs this script.

Each level-1 topic is one call that returns one card for the topic and one per child. A
response that fails the checks of requirement 6 is asked again, with the errors appended, up to
``tentativas_max`` times. Valid responses are kept in ``respostas/`` and not asked again on a new
run, so a run can be resumed. ``fichas.jsonl`` is written only when every topic of the run has a
valid response, and it is never overwritten once a card has been reviewed by hand.

When the cards are assembled, a label-free citation filter (route B of question 12) moves out of
the feature fields every term and clue that cites a numbered precedent, a numbered statute missing
from the E19 registry, or a CP/CPP article outside every structural E30 range. Its patterns live in
``filtro_citacoes.json``; what it removes is kept in ``termos_removidos`` and ``pistas_removidas``
with the rule that fired. The responses keep the model's raw cards, so changing the filter needs
no new calls.

In a card of a code's own tree discipline (CP in Penal, CPP in Processo Penal), the article ranges
of that code are also moved out of ``artigos`` (into ``artigos_sem_faixa_e30``) when the E30 links
no official range of the code to the card's family (a level-1 topic with its children; a subtopic
with its parent): the triage of question 14, chosen by Rafael on 17/12/2026. The E30 never links a
code outside its discipline, so ranges cited there are left as they are.
``--remontar`` re-assembles the cards from the saved responses and refuses to call the model.
"""

from __future__ import annotations

from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import UTC, datetime
import hashlib
import json
import math
import os
from pathlib import Path
import random
import re
import string
import subprocess
import tempfile
import threading
import time
from typing import Annotated

from loguru import logger
import pandas as pd
import typer

from desafio_vde.article_ranges import (
    DEFAULT_RANGES_CSV,
    STRUCTURAL,
    code_ids,
    link_ranges,
    load_codes,
    load_ranges,
)
from desafio_vde.config import INTERIM_DATA_DIR, PROJ_ROOT, RAW_DATA_DIR
from desafio_vde.dataset import load_temas
from desafio_vde.embeddings import clean_topic_description, sha256_file
from desafio_vde.features import clean_topic_text, normalize, topic_path
from desafio_vde.statutes import (
    DEFAULT_NORMAS_CSV,
    CompiledRegistryMatchers,
    NormaRegistry,
    compile_registry_matchers,
    load_registry,
    parse_citations,
)

CARDS_DIR = PROJ_ROOT / "references" / "temas_enriquecidos"
PILOT_DIR = INTERIM_DATA_DIR / "fichas_piloto"
CONFIG_FILE = "config.json"
SYSTEM_PROMPT_FILE = "prompt_sistema.md"
USER_PROMPT_FILE = "prompt_usuario.md"
FILTER_FILE = "filtro_citacoes.json"
CARDS_FILE = "fichas.jsonl"
RESPONSES_DIR = "respostas"
PROVENANCE_FILE = "proveniencia.json"
CARD_KEYS = {"tema_id", "termos_distintivos", "nao_confundir_com", "artigos"}
REVIEW_AUTOMATIC = "automatica"
RULE_PRECEDENT = "precedente_numerado"
RULE_UNKNOWN_NORM = "norma_fora_do_registro"
RULE_MISSING_ARTICLE = "artigo_inexistente"

app = typer.Typer(add_completion=False)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def write_json(path: Path, obj: object) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


# --- prompt -----------------------------------------------------------------------------------


def children_of(cands: pd.DataFrame, l1_id: int) -> list[int]:
    return [int(t) for t in cands.index[(cands.nivel == 2) & (cands.parent_id == l1_id)]]


def siblings_of(cands: pd.DataFrame, l1_id: int) -> list[int]:
    discipline = cands.at[l1_id, "disciplina"]
    mask = (cands.nivel == 1) & (cands.disciplina == discipline) & (cands.index != l1_id)
    return [int(t) for t in cands.index[mask]]


def topic_line(cands: pd.DataFrame, tema_id: int, *, with_description: bool) -> str:
    line = f"- tema_id {tema_id}: {clean_topic_text(cands.at[tema_id, 'titulo'])}"
    desc = clean_topic_description(cands.at[tema_id, "descricao"]) if with_description else ""
    return f"{line} (descrição: {desc})" if desc else line


def render_prompt(
    template: string.Template,
    cands: pd.DataFrame,
    l1_id: int,
    limits: dict[str, int],
    norm_types: list[str],
    errors: list[str] | None = None,
) -> str:
    kids = children_of(cands, l1_id)
    desc = clean_topic_description(cands.at[l1_id, "descricao"])
    error_block = ""
    if errors:
        error_block = (
            "\nUma resposta anterior a este pedido foi rejeitada pelos motivos abaixo. "
            "Corrija-os na nova resposta:\n" + "\n".join(f"- {e}" for e in errors) + "\n"
        )
    return template.substitute(
        disciplina=cands.at[l1_id, "disciplina"],
        tema_id=l1_id,
        titulo=clean_topic_text(cands.at[l1_id, "titulo"]),
        caminho=topic_path(cands.at[l1_id, "caminho"]),
        descricao=f"Descrição: {desc}\n" if desc else "",
        subtemas="\n".join(topic_line(cands, k, with_description=True) for k in kids)
        or "- (nenhum: escreva só a ficha do tema de nível 1)",
        irmaos="\n".join(
            topic_line(cands, s, with_description=False) for s in siblings_of(cands, l1_id)
        ),
        tipos_norma=", ".join(norm_types),
        erros=error_block,
        **limits,
    )


# --- validation (requirement 6 and the field limits) ------------------------------------------


def parse_response(text: str) -> object:
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("a resposta não contém um objeto JSON")
    return json.loads(text[start : end + 1])


def is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def validate_cards(
    obj: object,
    cands: pd.DataFrame,
    l1_id: int,
    limits: dict[str, int],
) -> list[str]:
    if not isinstance(obj, dict) or set(obj) != {"fichas"} or not isinstance(obj["fichas"], list):
        return ['o JSON deve ser um objeto com uma única chave "fichas", que é uma lista']
    kids = children_of(cands, l1_id)
    siblings = set(siblings_of(cands, l1_id))
    expected = {l1_id, *kids}
    errors: list[str] = []
    seen: list[int] = []
    for i, card in enumerate(obj["fichas"]):
        if not isinstance(card, dict) or set(card) != CARD_KEYS:
            errors.append(f"ficha {i + 1}: deve ter exatamente as chaves {sorted(CARD_KEYS)}")
            continue
        tid = card["tema_id"]
        if not is_int(tid) or tid not in expected:
            errors.append(f"ficha {i + 1}: tema_id {tid!r} não é o tema {l1_id} nem um subtema")
            continue
        seen.append(tid)
        allowed = siblings if tid == l1_id else (siblings | set(kids)) - {tid}
        terms = card["termos_distintivos"]
        if not isinstance(terms, list) or not all(isinstance(t, str) and t.strip() for t in terms):
            errors.append(
                f"tema {tid}: termos_distintivos deve ser uma lista de textos não vazios"
            )
        else:
            if not limits["termos_min"] <= len(terms) <= limits["termos_max"]:
                errors.append(
                    f"tema {tid}: {len(terms)} termos_distintivos, fora de "
                    f"{limits['termos_min']} a {limits['termos_max']}"
                )
            if len({normalize(t) for t in terms}) < len(terms):
                errors.append(f"tema {tid}: termos_distintivos repetidos")
        confusions = card["nao_confundir_com"]
        if not isinstance(confusions, list):
            errors.append(f"tema {tid}: nao_confundir_com deve ser uma lista")
        else:
            if not limits["confundir_min"] <= len(confusions) <= limits["confundir_max"]:
                errors.append(
                    f"tema {tid}: {len(confusions)} itens em nao_confundir_com, fora de "
                    f"{limits['confundir_min']} a {limits['confundir_max']}"
                )
            other_ids = []
            for c in confusions:
                if not isinstance(c, dict) or set(c) != {"tema_id", "pista"}:
                    errors.append(
                        f"tema {tid}: cada item de nao_confundir_com tem tema_id e pista"
                    )
                    continue
                if not is_int(c["tema_id"]) or c["tema_id"] not in allowed:
                    errors.append(
                        f"tema {tid}: nao_confundir_com cita o tema_id {c['tema_id']!r}, "
                        "que não está entre os permitidos para esta ficha"
                    )
                if not isinstance(c["pista"], str) or not c["pista"].strip():
                    errors.append(f"tema {tid}: pista vazia em nao_confundir_com")
                other_ids.append(c["tema_id"])
            if len(set(map(str, other_ids))) < len(other_ids):
                errors.append(f"tema {tid}: tema repetido em nao_confundir_com")
        articles = card["artigos"]
        if not isinstance(articles, list):
            errors.append(f"tema {tid}: artigos deve ser uma lista")
            continue
        if len(articles) > limits["artigos_max"]:
            errors.append(
                f"tema {tid}: {len(articles)} faixas em artigos, acima de {limits['artigos_max']}"
            )
        for a in articles:
            if not isinstance(a, dict) or set(a) != {"norma_id", "artigo_inicial", "artigo_final"}:
                errors.append(
                    f"tema {tid}: cada faixa tem norma_id, artigo_inicial e artigo_final"
                )
                continue
            if not isinstance(a["norma_id"], str):
                errors.append(f"tema {tid}: norma_id {a['norma_id']!r} não é texto")
            ini, fim = a["artigo_inicial"], a["artigo_final"]
            if not (is_int(ini) and is_int(fim) and 1 <= ini <= fim):
                errors.append(
                    f"tema {tid}: faixa {ini!r}–{fim!r} inválida (inteiros, inicial ≤ final)"
                )
    missing = sorted(expected - set(seen))
    if missing:
        errors.append(f"faltam fichas para os temas {missing}")
    repeated = sorted({t for t in seen if seen.count(t) > 1})
    if repeated:
        errors.append(f"fichas repetidas para os temas {repeated}")
    return errors


# --- calling the model through opencode -------------------------------------------------------


def opencode_config(cfg: dict, system_prompt: str) -> dict:
    deny = [{"action": "*", "resource": "*", "effect": "deny"}]
    return {
        "$schema": "https://opencode.ai/config.json",
        "share": "disabled",
        "small_model": cfg["modelo"],
        "agents": {
            cfg["agente"]: {
                "model": cfg["modelo"],
                "mode": "primary",
                "system": system_prompt,
                "permissions": deny,
            },
            "title": {"disabled": True},
        },
        "policies": [
            {"action": action, "resource": "*", "effect": "deny"}
            for action in ("tool.use", "skill.use", "mcp.use", "websearch.use")
        ],
    }


def call_model(prompt: str, title: str, cfg: dict, system_prompt: str) -> dict:
    """One isolated ``opencode run``; returns text, tokens and the model the session used."""
    started = datetime.now(UTC)
    t0 = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="fichas-") as tmp:
        tmp = str(Path(tmp).resolve())
        (Path(tmp) / "opencode.json").write_text(
            json.dumps(opencode_config(cfg, system_prompt), ensure_ascii=False), encoding="utf-8"
        )
        # opencode takes its project folder from PWD, not from the process cwd: without this it
        # would run in the repository, with the repository's config and files.
        env = os.environ | {"PWD": tmp}
        run = subprocess.run(
            ["opencode", "run", "--standalone", "--agent", cfg["agente"], "--model", cfg["modelo"]]
            + ["--title", title, "--format", "json", "--archived", prompt],
            cwd=tmp,
            env=env,
            stdin=subprocess.DEVNULL,
            check=False,
            capture_output=True,
            text=True,
            timeout=cfg["timeout_s"],
        )
        events = [json.loads(line) for line in run.stdout.splitlines() if line.strip()]
        session_id = next((e["sessionID"] for e in events if "sessionID" in e), None)
        failures = [e["error"] for e in events if e.get("type") == "error"]
        if run.returncode != 0 or session_id is None or failures:
            raise RuntimeError(
                f"opencode run falhou ({run.returncode}): {failures} {run.stderr[-2000:]}"
            )
        export = subprocess.run(
            ["opencode", "session", "export", "--standalone", session_id],
            cwd=tmp,
            env=env,
            stdin=subprocess.DEVNULL,
            check=False,
            capture_output=True,
            text=True,
            timeout=120,
        )
        if export.returncode != 0:
            raise RuntimeError(f"opencode session export falhou: {export.stderr[-2000:]}")
        session = json.loads(export.stdout)
    ran_in = str(Path(session["info"]["location"]["directory"]).resolve())
    if ran_in != tmp:
        raise RuntimeError(f"a sessão rodou em {ran_in}, não na pasta vazia {tmp}")
    return {
        "session_id": session_id,
        "inicio_utc": started.isoformat(timespec="seconds"),
        "segundos": round(time.perf_counter() - t0, 1),
    } | parse_session(session, cfg)


def parse_session(session: dict, cfg: dict) -> dict:
    """Answer text, tokens, model and transport errors of one exported ``opencode`` session.

    When the provider drops a stream, ``opencode`` keeps the failed attempt as an assistant
    message with ``finish == "error"`` and no ``tokens``, then retries inside the same session.
    The answer is the text of the last message that did not fail; the tokens are summed over
    the messages that have them (the session total counts the same ones), and the failed
    attempts are listed in ``erros_transporte``. Their consumption is not measured.
    """
    if session["info"].get("agent") != cfg["agente"]:
        raise RuntimeError(f"a sessão usou o agente {session['info'].get('agent')!r}")
    assistant = [m for m in session["messages"] if m.get("type") == "assistant"]
    failed = [m for m in assistant if m.get("finish") == "error"]
    answered = [m for m in assistant if m.get("finish") != "error"]
    if not answered:
        raise RuntimeError(f"nenhuma resposta sem erro: {[m.get('error') for m in failed]}")
    models = sorted(
        {
            f"{m['model']['providerID']}/{m['model']['id']}#{m['model']['variant']}"
            for m in assistant
        }
    )
    tokens = session["info"]["tokens"]
    metered = [m for m in assistant if "tokens" in m]
    summed = {k: sum(m["tokens"][k] for m in metered) for k in ("input", "output", "reasoning")}
    if any(summed[k] != tokens[k] for k in summed):
        raise RuntimeError(f"a sessão tem chamadas fora do agente: {tokens} vs {summed}")
    text = "".join(
        part["text"] for part in answered[-1].get("content", []) if part["type"] == "text"
    )
    return {
        "modelos": models,
        "desfecho": session["info"].get("outcome"),
        "tokens": tokens,
        "erros_transporte": [
            str((m.get("error") or {}).get("message", m.get("error")))[:500] for m in failed
        ],
        "texto": text,
    }


def list_price_usd(tokens: dict, prices: dict) -> float:
    cache = tokens.get("cache", {})
    return (
        tokens["input"] * prices["entrada"]
        + cache.get("read", 0) * prices["entrada_cache"]
        + cache.get("write", 0) * prices["entrada"]
        + (tokens["output"] + tokens["reasoning"]) * prices["saida"]
    ) / 1e6


class Budget:
    """Thread-safe running list-price estimate; no new call starts once it passes the cap."""

    def __init__(self, cap_usd: float) -> None:
        self.cap_usd = cap_usd
        self.spent_usd = 0.0
        self.lock = threading.Lock()

    def add(self, usd: float) -> None:
        with self.lock:
            self.spent_usd += usd

    def exhausted(self) -> bool:
        with self.lock:
            return self.spent_usd >= self.cap_usd


def build_topic(
    l1_id: int,
    *,
    cands: pd.DataFrame,
    cfg: dict,
    system_prompt: str,
    template: string.Template,
    norm_types: list[str],
    budget: Budget,
) -> dict:
    limits = cfg["limites"]
    first_prompt = render_prompt(template, cands, l1_id, limits, norm_types)
    record = {
        "tema_id": l1_id,
        "prompt_sha256": sha256_text(first_prompt),
        "sistema_sha256": sha256_text(system_prompt),
        "status": "falhou",
        "tentativas": [],
        "fichas": None,
    }
    errors: list[str] = []
    for attempt in range(1, cfg["tentativas_max"] + 1):
        if budget.exhausted():
            record["tentativas"].append({"erros": ["teto de custo atingido; chamada não feita"]})
            break
        prompt = render_prompt(template, cands, l1_id, limits, norm_types, errors or None)
        try:
            result = call_model(prompt, f"fichas-{l1_id}-{attempt}", cfg, system_prompt)
        except (RuntimeError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError) as exc:
            # Any failure of one call is recorded and retried; it must never stop the whole run.
            record["tentativas"].append({"erros": [f"chamada falhou: {exc!r}"[:2000]]})
            continue
        cost = list_price_usd(result["tokens"], cfg["precos_lista_usd_por_milhao"])
        budget.add(cost)
        result["custo_lista_usd"] = round(cost, 5)
        result["prompt_sha256"] = sha256_text(prompt)
        expected_model = f"{cfg['modelo']}#{cfg['variante']}"
        if result["modelos"] != [expected_model]:
            errors = [f"o modelo usado foi {result['modelos']}, não {expected_model}"]
            result["erros"] = errors
            record["tentativas"].append(result)
            break
        try:
            obj = parse_response(result["texto"])
            errors = validate_cards(obj, cands, l1_id, limits)
        except (ValueError, TypeError) as exc:  # json.JSONDecodeError is a ValueError
            obj, errors = None, [f"JSON inválido: {exc}"]
        result["erros"] = errors
        record["tentativas"].append(result)
        if not errors:
            record["status"] = "ok"
            record["fichas"] = obj["fichas"]
            break
    return record


def split_unknown_norms(card: dict, norm_ids: set[str]) -> dict:
    """Keep only article ranges whose ``norma_id`` is in the E19 registry (requirement 6).

    A range citing a statute missing from the registry is not worth a whole new call: it is
    moved to ``artigos_fora_do_registro``, so every ``norma_id`` left in ``artigos`` exists.
    """
    ranges = card["artigos"] + card.get("artigos_fora_do_registro", [])
    return card | {
        "artigos": [a for a in ranges if a["norma_id"] in norm_ids],
        "artigos_fora_do_registro": [a for a in ranges if a["norma_id"] not in norm_ids],
    }


def e30_linked_codes(
    cands: pd.DataFrame, registry: NormaRegistry
) -> tuple[dict[str, str], dict[int, set[str]]]:
    """CP/CPP ``norma_id`` -> tree discipline, and topic -> codes the E30 links to its family.

    The E30 links are those of the variant chosen for the E31 (structural + rubricas, question 11),
    recomputed from ``temas.csv`` like the notebook does. The family of a level-1 topic is the
    topic and its children; that of a subtopic, the subtopic and its parent.
    """
    codes = load_codes()
    norma_of = code_ids(codes, registry)
    links = link_ranges(load_ranges(DEFAULT_RANGES_CSV), codes, cands)
    direct: dict[int, set[str]] = {}
    for r in links.itertuples():
        direct.setdefault(int(r.tema_id), set()).add(norma_of[r.codigo])
    linked = {}
    for tid in cands.index:
        tid = int(tid)
        if int(cands.at[tid, "nivel"]) == 1:
            family = [tid, *children_of(cands, tid)]
        else:
            family = [tid, int(cands.at[tid, "parent_id"])]
        linked[tid] = set().union(*(direct.get(t, set()) for t in family))
    discipline_of = {norma_of[c.sigla]: c.disciplina_arvore for c in codes.itertuples()}
    return discipline_of, linked


def split_unlinked_code_ranges(
    card: dict, discipline: str, code_discipline: dict[str, str], linked: set[str]
) -> dict:
    """Move ranges of the card's own code when the E30 links none of it to its family (Q14)."""
    ranges = card["artigos"] + card.get("artigos_sem_faixa_e30", [])
    unlinked = [
        a
        for a in ranges
        if code_discipline.get(a["norma_id"]) == discipline and a["norma_id"] not in linked
    ]
    return card | {
        "artigos": [a for a in ranges if a not in unlinked],
        "artigos_sem_faixa_e30": unlinked,
    }


# --- citation filter (route B of question 12) -------------------------------------------------


@dataclass(frozen=True)
class CitationFilter:
    """Label-free rules that take a term or a clue out of a card; patterns come from data."""

    precedents: tuple[re.Pattern[str], ...]
    registry: NormaRegistry
    matchers: CompiledRegistryMatchers
    code_spans: dict[str, tuple[tuple[int, int], ...]]  # CP/CPP norma_id -> structural ranges
    known_real: frozenset[str] = frozenset()  # real statutes missing from the registry

    def unknown_norm(self, norma_id: str) -> bool:
        if norma_id in self.registry.entries or norma_id in self.known_real:
            return False
        # A citation without a year resolves to "tipo:numero:?": match type and number only.
        prefix, _, year = norma_id.rpartition(":")
        return not (year == "?" and prefix in {k.rpartition(":")[0] for k in self.known_real})

    def rules(self, text: str) -> list[str]:
        fired = []
        if any(p.search(text) for p in self.precedents):
            fired.append(RULE_PRECEDENT)
        refs = parse_citations(text, self.registry, matchers=self.matchers)
        if any(r.via == "numero" and self.unknown_norm(r.resolved_id or r.norma_id) for r in refs):
            fired.append(RULE_UNKNOWN_NORM)
        for r in refs:
            spans = self.code_spans.get(r.resolved_id or r.norma_id)
            number = re.match(r"\d+", r.artigo or "")
            if spans and number and not any(a <= int(number[0]) <= b for a, b in spans):
                fired.append(RULE_MISSING_ARTICLE)
                break
        return fired


def load_citation_filter(registry: NormaRegistry, path: Path) -> CitationFilter:
    spec = json.loads(path.read_text(encoding="utf-8"))
    precedents = tuple(
        re.compile(p["regex"], re.IGNORECASE if p["ignorar_caixa"] else 0)
        for p in spec[RULE_PRECEDENT]["padroes"]
    )
    ranges = load_ranges(DEFAULT_RANGES_CSV)
    structural = ranges[ranges.grupo == STRUCTURAL]
    code_spans = {
        norma_id: tuple(
            # Article keys are (number, letter suffix); lettered articles count by base number.
            (int(r.art_ini[0]), int(r.art_fim[0]))
            for r in structural[structural.codigo == sigla].itertuples()
        )
        for sigla, norma_id in code_ids(load_codes(), registry).items()
    }
    known_real = frozenset(spec.get("normas_reais_fora_do_registro", {}).get("norma_ids", []))
    return CitationFilter(
        precedents, registry, compile_registry_matchers(registry), code_spans, known_real
    )


def filter_card(card: dict, flt: CitationFilter) -> dict:
    """Move flagged terms and clues to ``termos_removidos`` / ``pistas_removidas``."""
    terms, removed_terms = [], []
    for term in card["termos_distintivos"]:
        fired = flt.rules(term)
        if fired:
            removed_terms.append({"termo": term, "regras": fired})
        else:
            terms.append(term)
    clues, removed_clues = [], []
    for item in card["nao_confundir_com"]:
        fired = flt.rules(item["pista"])
        if fired:
            removed_clues.append(item | {"regras": fired})
        else:
            clues.append(item)
    return card | {
        "termos_distintivos": terms,
        "termos_removidos": removed_terms,
        "nao_confundir_com": clues,
        "pistas_removidas": removed_clues,
    }


# --- selection, assembly and provenance -------------------------------------------------------


def pilot_topics(cands: pd.DataFrame, seed: int) -> list[int]:
    """One level-1 topic per discipline, drawn with ``seed``, plus the one with most children."""
    l1 = cands[cands.nivel == 1]
    rng = random.Random(seed)
    chosen = [
        rng.choice(sorted(int(t) for t in l1.index[l1.disciplina == d]))
        for d in sorted(l1.disciplina.unique())
    ]
    n_children = {int(t): len(children_of(cands, int(t))) for t in l1.index}
    by_size = sorted(n_children, key=lambda t: (-n_children[t], t))
    chosen.append(next(t for t in by_size if t not in chosen))
    return chosen


def assemble_cards(
    cands: pd.DataFrame,
    records: dict[int, dict],
    norm_ids: set[str],
    flt: CitationFilter,
    e30_links: tuple[dict[str, str], dict[int, set[str]]],
) -> list[dict]:
    code_discipline, linked_codes = e30_links
    rows = []
    for l1_id in sorted(records):
        by_id = {c["tema_id"]: c for c in records[l1_id]["fichas"]}
        for tid in [l1_id, *children_of(cands, l1_id)]:
            card = split_unknown_norms(by_id[tid], norm_ids)
            card = split_unlinked_code_ranges(
                card, cands.at[tid, "disciplina"], code_discipline, linked_codes[tid]
            )
            card = filter_card(card, flt)
            rows.append(
                {
                    "tema_id": tid,
                    "nivel": int(cands.at[tid, "nivel"]),
                    "parent_id": int(cands.at[tid, "parent_id"]),
                    "disciplina": cands.at[tid, "disciplina"],
                    "titulo": clean_topic_text(cands.at[tid, "titulo"]),
                    "chamada": l1_id,
                    "termos_distintivos": card["termos_distintivos"],
                    "termos_removidos": card["termos_removidos"],
                    "nao_confundir_com": card["nao_confundir_com"],
                    "pistas_removidas": card["pistas_removidas"],
                    "artigos": card["artigos"],
                    "artigos_fora_do_registro": card["artigos_fora_do_registro"],
                    "artigos_sem_faixa_e30": card["artigos_sem_faixa_e30"],
                    "revisao": REVIEW_AUTOMATIC,
                    "revisao_data": None,
                }
            )
    return rows


def reviewed_cards(path: Path) -> int:
    if not path.is_file():
        return 0
    lines = path.read_text(encoding="utf-8").splitlines()
    return sum(json.loads(line)["revisao"] != REVIEW_AUTOMATIC for line in lines if line.strip())


def opencode_version() -> str:
    run = subprocess.run(
        ["opencode", "--version"], check=False, capture_output=True, text=True, timeout=30
    )
    return run.stdout.strip()


@app.command()
def main(
    piloto: Annotated[
        bool, typer.Option(help="Run the 5 pilot topics into data/interim/.")
    ] = False,
    saida: Annotated[Path | None, typer.Option(help="Output folder (default by mode).")] = None,
    temas: Annotated[
        str | None, typer.Option(help="Comma-separated level-1 tema_ids to run.")
    ] = None,
    refazer: Annotated[
        bool, typer.Option(help="Ask again even topics with a valid response.")
    ] = False,
    forcar: Annotated[
        bool, typer.Option(help="Overwrite fichas.jsonl even with reviewed cards.")
    ] = False,
    so_prompts: Annotated[
        bool, typer.Option(help="Write the prompts only; call no model.")
    ] = False,
    remontar: Annotated[
        bool,
        typer.Option(
            help="Re-assemble from the saved responses; fail instead of calling the model."
        ),
    ] = False,
) -> None:
    """Build the contrastive topic cards (Spec 007, E27)."""
    cfg = json.loads((CARDS_DIR / CONFIG_FILE).read_text(encoding="utf-8"))
    system_prompt = (CARDS_DIR / SYSTEM_PROMPT_FILE).read_text(encoding="utf-8").strip()
    template = string.Template((CARDS_DIR / USER_PROMPT_FILE).read_text(encoding="utf-8"))
    out_dir = saida or (PILOT_DIR if piloto else CARDS_DIR)
    topics = load_temas()
    cands = topics[topics.nivel > 0]
    registry = load_registry()
    norm_ids = set(registry.entries)
    norm_types = sorted({nid.split(":")[0] for nid in norm_ids})
    citation_filter = load_citation_filter(registry, CARDS_DIR / FILTER_FILE)
    system_sha = sha256_text(system_prompt)

    l1_all = [int(t) for t in cands.index[cands.nivel == 1]]
    if temas:
        selected = [int(t) for t in temas.split(",")]
        unknown = sorted(set(selected) - set(l1_all))
        if unknown:
            raise typer.BadParameter(f"not level-1 topics: {unknown}")
    elif piloto:
        selected = pilot_topics(cands, cfg["piloto"]["semente"])
    else:
        selected = l1_all

    if reviewed_cards(out_dir / CARDS_FILE) and not forcar:
        logger.error(f"{out_dir / CARDS_FILE} has reviewed cards; pass --forcar to overwrite")
        raise typer.Exit(1)
    responses_dir = out_dir / RESPONSES_DIR
    responses_dir.mkdir(parents=True, exist_ok=True)

    if so_prompts:
        prompts_dir = out_dir / "prompts"
        prompts_dir.mkdir(exist_ok=True)
        for l1_id in selected:
            text = render_prompt(template, cands, l1_id, cfg["limites"], norm_types)
            (prompts_dir / f"{l1_id}.md").write_text(text, encoding="utf-8")
        logger.success(f"Wrote {len(selected)} prompts to {prompts_dir}")
        return

    records: dict[int, dict] = {}
    todo = []
    for l1_id in selected:
        path = responses_dir / f"{l1_id}.json"
        prompt_sha = sha256_text(render_prompt(template, cands, l1_id, cfg["limites"], norm_types))
        if path.is_file() and not refazer:
            old = json.loads(path.read_text(encoding="utf-8"))
            if (
                old["status"] == "ok"
                and old["prompt_sha256"] == prompt_sha
                and old.get("sistema_sha256") == system_sha
            ):
                records[l1_id] = old
                continue
        todo.append(l1_id)
    if remontar and todo:
        logger.error(f"--remontar: topics without a valid saved response {sorted(todo)}")
        raise typer.Exit(1)
    logger.info(
        f"{len(selected)} topics: {len(records)} already valid, {len(todo)} to ask "
        f"({cfg['modelo']}, {cfg['paralelo']} at a time, cap {cfg['teto_usd']} USD)"
    )

    budget = Budget(cfg["teto_usd"])
    t0 = time.perf_counter()
    kwargs = {
        "cands": cands,
        "cfg": cfg,
        "system_prompt": system_prompt,
        "template": template,
        "norm_types": norm_types,
        "budget": budget,
    }
    with ThreadPoolExecutor(max_workers=cfg["paralelo"]) as pool:
        futures = {pool.submit(build_topic, l1_id, **kwargs): l1_id for l1_id in todo}
        for done, future in enumerate(as_completed(futures), start=1):
            try:
                record = future.result()
            except BaseException:
                # A bug outside the per-call handling: stop opening calls at once, instead of
                # letting the pool spend the allowance on answers nobody will save.
                pool.shutdown(wait=False, cancel_futures=True)
                raise
            write_json(responses_dir / f"{record['tema_id']}.json", record)
            records[record["tema_id"]] = record
            tries = len(record["tentativas"])
            logger.info(
                f"[{done}/{len(todo)}] tema {record['tema_id']}: {record['status']} "
                f"({tries} tentativa(s); custo estimado acumulado {budget.spent_usd:.2f} USD)"
            )
    wall = time.perf_counter() - t0

    failed = sorted(t for t, r in records.items() if r["status"] != "ok")
    calls = [a for r in records.values() for a in r["tentativas"] if "tokens" in a]
    tokens = {k: sum(a["tokens"][k] for a in calls) for k in ("input", "output", "reasoning")} | {
        "cache_read": sum(a["tokens"].get("cache", {}).get("read", 0) for a in calls)
    }
    cost = sum(a["custo_lista_usd"] for a in calls)
    n_cards = sum(1 + len(children_of(cands, t)) for t in selected)
    window = cfg["janela_5h_usd"]
    logger.info(
        f"{len(calls)} calls, {wall:.0f} s this run, tokens {tokens}, "
        f"estimated {cost:.2f} USD at list price = {cost / window:.1%} of the 5-hour window"
    )
    if piloto and calls:
        full_cards = len(cands)
        projected = cost / n_cards * full_cards
        seconds = [a["segundos"] for a in calls]
        projected_min = (
            (sum(seconds) / len(seconds) * (len(calls) / len(selected)) * len(l1_all))
            / cfg["paralelo"]
            / 60
        )
        logger.info(
            f"Projection for the full build ({full_cards} cards, {len(l1_all)} calls): "
            f"~{projected:.2f} USD = {projected / window:.1%} of the 5-hour window, "
            f"~{math.ceil(projected_min)} min with {cfg['paralelo']} at a time"
        )
    if failed:
        logger.error(f"No {CARDS_FILE} written: topics without a valid response {failed}")
        raise typer.Exit(1)

    cards = assemble_cards(
        cands,
        {t: records[t] for t in selected},
        norm_ids,
        citation_filter,
        e30_linked_codes(cands, registry),
    )
    removed = Counter(
        rule
        for c in cards
        for item in c["termos_removidos"] + c["pistas_removidas"]
        for rule in item["regras"]
    )
    logger.info(
        f"Citation filter removed {sum(len(c['termos_removidos']) for c in cards)} terms and "
        f"{sum(len(c['pistas_removidas']) for c in cards)} clues; rules fired {dict(removed)}"
    )
    cards_path = out_dir / CARDS_FILE
    cards_path.write_text(
        "".join(json.dumps(c, ensure_ascii=False) + "\n" for c in cards), encoding="utf-8"
    )
    models = sorted({m for a in calls for m in a["modelos"]})
    provenance = {
        "schema_version": 1,
        "construido_em_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "modo": "piloto" if piloto else ("temas" if temas else "completo"),
        "modelo_pedido": f"{cfg['modelo']}#{cfg['variante']}",
        "modelos_devolvidos": models,
        "opencode_versao": opencode_version(),
        "sha256": {
            CONFIG_FILE: sha256_file(CARDS_DIR / CONFIG_FILE),
            SYSTEM_PROMPT_FILE: sha256_file(CARDS_DIR / SYSTEM_PROMPT_FILE),
            USER_PROMPT_FILE: sha256_file(CARDS_DIR / USER_PROMPT_FILE),
            FILTER_FILE: sha256_file(CARDS_DIR / FILTER_FILE),
            "temas.csv": sha256_file(RAW_DATA_DIR / "temas.csv"),
            "normas.csv": sha256_file(DEFAULT_NORMAS_CSV),
            "faixas_artigos.csv": sha256_file(DEFAULT_RANGES_CSV),
            CARDS_FILE: sha256_file(cards_path),
            **{
                f"{RESPONSES_DIR}/{t}.json": sha256_file(responses_dir / f"{t}.json")
                for t in sorted(selected)
            },
        },
        "temas_nivel_1": len(selected),
        "fichas": len(cards),
        "chamadas": len(calls),
        "erros_transporte": sum(len(a.get("erros_transporte", [])) for a in calls),
        "filtro_termos_removidos": sum(len(c["termos_removidos"]) for c in cards),
        "filtro_pistas_removidas": sum(len(c["pistas_removidas"]) for c in cards),
        "filtro_regras_disparadas": dict(sorted(removed.items())),
        "artigos_sem_faixa_e30": sum(len(c["artigos_sem_faixa_e30"]) for c in cards),
        "tokens": tokens,
        "custo_lista_usd": round(cost, 4),
        "janela_5h_usd": window,
        "fracao_janela_5h": round(cost / window, 4),
        "segundos_ultima_execucao": round(wall, 1),
        "segundos_somados_chamadas": round(sum(a["segundos"] for a in calls), 1),
    }
    previous = out_dir / PROVENANCE_FILE
    if not todo and previous.is_file():
        # Re-assembly with no model call (e.g. after a filter change): keep the build's own
        # date and timing, and record when the cards were assembled again.
        old = json.loads(previous.read_text(encoding="utf-8"))
        for key in ("construido_em_utc", "segundos_ultima_execucao"):
            provenance[key] = old.get(key, provenance[key])
        provenance["remontado_em_utc"] = datetime.now(UTC).isoformat(timespec="seconds")
    write_json(out_dir / PROVENANCE_FILE, provenance)
    logger.success(f"Wrote {len(cards)} cards to {cards_path}")


if __name__ == "__main__":
    app()
