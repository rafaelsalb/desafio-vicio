# desafio-vde — Classificação de Tópicos (Case Método VDE)

<a target="_blank" href="https://cookiecutter-data-science.drivendata.org/">
    <img src="https://img.shields.io/badge/CCDS-Project%20template-328F97?logo=cookiecutter" />
</a>

Sistema determinístico de classificação e roteamento (`publicar`, `revisar`, `fora`) para 659 questões de concursos jurídicos (Penal, Processo Penal, Legislação Penal Especial e Criminologia) na árvore de 377 temas (375 ativos).

## Como regenerar `publicacao.csv` (sem LLM na decisão)

Pré-requisitos: Python 3.13 e `uv`.

```bash
uv sync --frozen
make publicacao
```

O comando `make publicacao` executa `uv run --frozen python -m desafio_vde.modeling.predict`, lê exclusivamente `data/raw/` e o artefato estático revisado `references/temas_enriquecidos/fichas.jsonl`, e regenera [`publicacao.csv`](publicacao.csv) na raiz **sem chamar nenhum modelo de linguagem** (e sem embeddings neurais).

- **Tempo de execução em CPU comum:** **`~4,2 s`** sem cache (`--no-cache`) e **`~1,3 s`** com cache em disco, medidos só no `predict`. Num clone limpo, `uv sync` mais a primeira execução de `make publicacao` levaram cerca de **1 min** no total (medido em 2026-12-17).
- **Comparar todos os modelos registrados (LOO e LOO aninhado, incluindo alvo `96%`):** `make comparar` (`~33 s`, gera [`reports/comparacao-modelos.md`](reports/comparacao-modelos.md) e `.csv`).
- **Verificação de código:** `make lint`.

## Entregáveis do Case

| Entregável | Arquivo | Resumo |
| --- | --- | --- |
| 1. Classificações (659 questões) | [`publicacao.csv`](publicacao.csv) | Modelo `e34-null-lex` (`PUBLICATION_TARGET = 0,96`, limiar `0,8828`): `150/559` (`26,8%`) `publicar`, `409` `revisar`, `0` `fora` nas avaliadas |
| 2. Autoavaliação e intervalos | [`previsao.txt`](previsao.txt) | `precisao_prevista: 0.95` (`0.85-1.00`), `cobertura_prevista: 0.27` (`0.23-0.31`) |
| 3. Código e artefatos | [`desafio_vde/`](desafio_vde/), [`references/`](references/) | Pipeline 100% lexical reproduzível a partir de `data/raw/` |
| 4. Relatório + Memo ao professor | [`reports/relatorio.md`](reports/relatorio.md) | Sistema, uso dos 100 rótulos, diagnóstico, produção 50k/semana e memo de 1 página |

## Origem dos artefatos versionados

| Artefato | Origem e proveniência | Uso em `make publicacao` |
| --- | --- | --- |
| `references/temas_enriquecidos/fichas.jsonl` | Gerado em build isolado (Spec 007, `opencode-go/glm-5.3#default` vendo **apenas** `temas.csv` + registro `E19`, sem acesso a questões ou rótulos), filtrado por `filtro_citacoes.json`, com revisão humana dos `termos_distintivos` expostos registrada por Rafael Albuquerque em `2026-12-17` (`revisao = "lida"` nas 371 fichas; SHA-256 em `proveniencia.json`). | **Sim** (lê exclusivamente o campo `termos_distintivos` para o `z_bm25_ficha`) |
| `references/auditoria/micro_auditoria_recentes.csv` | Folha pré-registrada (`149` questões recentes de `Q0360–Q0659`, Spec 014) para validação humana pós-entrega pelo especialista em Direito (`89` `publicar` + `60` `revisar`). | Não (artefato de auditoria pós-entrega) |
| `references/normas/normas.csv`, `codigos_planalto.csv`, `faixas_artigos.csv` | Registro de normas do Senado Federal (`update_normas.py`) e textos compilados do Planalto (`build_faixas.py`, `make faixas`). | Não usado diretamente na inferência (usado no filtro e validação de build) |
| `references/embeddings/*.npy` | Codificação CPU com `intfloat/multilingual-e5-small` (`make embeddings`, `make embeddings-fichas`). | Não usado em produção (`e34-null-lex+e5` reprovou na Spec 011 por vazar `fora` e falhar na estabilidade de coorte) |

## Decisões manuais registradas (e por quê)

1. **Zero `fora` automáticos (`e34-null-lex` + guardrails):** nenhum sinal lexical ou denso separou as 8 questões `fora` da `folha_verdade.csv` acima do acaso (`AUROC = 0,47–0,65`), e `2/2` questões rotuladas com `disciplina_origem` fora da árvore eram válidas. As 10 questões de `Direito Penal Militar` / `Processual Penal Militar` em `Q0360–Q0659` vão para `revisar` com `motivo` explícito (`— sugerir fora`) em vez de `fora` automático, evitando ocultar questões válidas por ruído de metadado.
2. **Publicação sempre no nível 1 (`E1a` max-lift):** pela regra do case, acertar o tema pai (nível 1) cobre todos os subtemas filhos sem erro entre irmãos (`0` casos em `24.104` pares onde o filho acerta e o pai erra), enquanto a descida para nível 2 (`E24`) não possui amostra suficiente em `N=100` para calibrar a 95%.
3. **Alvo interno `PUBLICATION_TARGET = 0,96` (Spec 012):** separado da régua `TARGET_PRECISION = 0,95`. Na curva LOO do `e34-null-lex`, `95%` avança até um erro em rank 34 (`31/34 = 91,2%`), enquanto `96%` estabiliza em `30/31 = 96,8%` (`150/559` publicadas, reduzindo o risco beta-binomial `< 95%` para `37,0%`).
4. **Descarte explícito de `assunto_origem` (`E13`), redução de `alternativas` (`E6`), `E30` linear e `embeddings` (`E25`/`E26`/`E34+e5`):** `assunto_origem` sofreu deriva severa (`Jaccard = 0,080`); remover `alternativas` derrubou top-1 (`56 → 32–43/92`); `E30` esparso (`9/100`) causou erro de `0,996` em `Q0202`; embeddings densos não superaram a versão puramente lexical e pioraram a estabilidade entre coortes (`Fisher p = 0,0384`).
5. **Mapeamento manual de disciplinas (`IN_TREE_DISCIPLINE_MAP`):** agrupa `Direito Penal`, `Penal` e `Direito Penal - Legislação Especial` (necessário porque as provas recentes dobram `Penal` e `Legislação Especial` sob `Direito Penal`), mantendo `Direito Penal Militar` e `Direito Processual Penal Militar` fora da árvore.

## Organização do projeto

```
├── Makefile               <- Comandos (`make publicacao`, `make comparar`, `make lint`, `make faixas`)
├── publicacao.csv         <- Entregável 1: decisões para todas as 659 questões
├── previsao.txt           <- Entregável 2: precisão e cobertura previstas com intervalos
├── reports/relatorio.md   <- Entregável 4: relatório (até 4 páginas) + memo de 1 página ao professor
├── data/raw/              <- Anexos imutáveis do case (`RAW_DATA_DIR`)
├── references/            <- Artefatos versionados (fichas revisadas, normas, embeddings)
├── docs/specs/            <- Especificações 001–014 com planos, aprovações e resultados
├── notebooks/             <- Notebooks de exploração, validação e protótipos (`0.01` a `2.3`)
└── desafio_vde/           <- Pacote Python (`features.py`, `retrieval.py`, `hierarchy.py`, `modeling/`)
```
