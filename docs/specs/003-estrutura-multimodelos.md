# Spec 003: estrutura para comparar vários modelos

| Campo | Valor |
| --- | --- |
| Status | Concluída (em 16/12/2026; etapas 1 a 4 e tarefa final aprovadas e promovidas) |
| Criada em | 16/12/2026 |
| Origem | Sugestão do Claude (Claude Code), feita ao revisar a estrutura de `desafio_vde/` em 16/12/2026. Rafael pediu que ela fosse redigida como spec e a aprovou em 16/12/2026 ([registro](../sugestoes-aceitas.md)) |
| Notebook | [`notebooks/1.2-ra-spec003-estrutura-multimodelos.ipynb`](../../notebooks/1.2-ra-spec003-estrutura-multimodelos.ipynb) |
| Depende de | Pipeline aprovado na [Spec 001](001-modelos-simples.md) (`E8 RRF + E1a` → `E12` → guardrails de `revisar`) |
| Relacionada a | [`decisoes.md`](../decisoes.md#situação-atual-e-próximos-passos); [`sugestoes-aceitas.md`](../sugestoes-aceitas.md) |

## Contexto

O pacote `desafio_vde/` é bem dividido em camadas: carga (`dataset.py`), limpeza (`features.py`), recuperadores que devolvem matrizes questões × temas (`retrieval.py`), regras de hierarquia (`hierarchy.py`), regra de pontuação (`scoring.py`), avaliação pareada (`evaluation.py`), modelo final (`modeling/train.py`) e entregável (`modeling/predict.py`). Para comparar **variações de ranqueamento** dentro de um notebook, isso basta: qualquer matriz de escores entra em `ExperimentEvaluator.evaluate`.

Para comparar **modelos inteiros** (ranqueamento + confiança + decisão de publicar), a revisão de 16/12/2026 encontrou estas limitações:

1. **Modelo fixo no código.** `predict.classify` sempre roda `E8 RRF + E12`. Trocar de modelo exige editar `classify`; não há interface comum ("ajustar nos rótulos, pontuar as questões") nem opção de linha de comando.
2. **O avaliador só mede ranqueamento.** `ExperimentEvaluator` recebe matrizes completas de escores e mede top-k. Ele não avalia a saída do reordenador (top-15 de um pool) nem o que o caso pontua: precisão e cobertura no limiar de publicação, com intervalos.
3. **Código duplicado entre pacote e notebook.** `select_threshold_for_target` está nos dois; o laço de LOO de `fit_reranker` repete `run_e12_loo` do notebook; `paired_sign_summary` e `conclude_vs_ref` repetem `ExperimentEvaluator.conclude_markdown`. A avaliação seletiva honesta (`eval_nested_loo_target`, `eval_e12_nested_targets`, `wilson_ci`, `clopper_pearson_ci`) só existe em `notebooks/1.0-ra-spec001-modelos-simples.ipynb`.
4. **Referência rígida.** `evaluate()` lança `KeyError` se a linha de base `REFERENCE_NAME` não tiver sido avaliada antes, e não compara dois candidatos entre si.
5. **Ajuste e calibração juntos.** `fit_reranker` ajusta o modelo final e calibra o limiar no mesmo passo. O limiar é escolhido sobre as probabilidades LOO das 100 questões, enquanto a estimativa de precisão sem viés (`22/23`) vem do LOO aninhado que só existe no notebook.
6. **Sem cache.** Cada notebook e script recalcula as matrizes BM25/TF-IDF; `models/` e `data/interim/` estão vazios.

## Objetivo

Dar ao repositório uma estrutura em que **acrescentar um modelo** seja escrever uma classe e registrá-la por nome, e em que **comparar modelos** seja um comando que mede todos da mesma forma (top-k, precisão e cobertura seletivas com intervalos em LOO aninhado agrupado por `question_id`, teste pareado contra uma referência escolhida). A estrutura **não muda nenhum resultado**: o `publicacao.csv` e os números aprovados na Spec 001 têm de sair idênticos.

## Fora do escopo

- Novos modelos, atributos ou recuperadores. Esta spec só reorganiza o que já foi aprovado; modelos novos ficam para specs próprias, que passam a usar esta estrutura.
- Mudar a regra de decisão aprovada (`p_top1 ≥ 0,8836`, guardrails, `0` `fora` automáticos) ou os números de `previsao.txt`.
- Gerar o `previsao.txt` por código: continua escrito à mão por Rafael, a partir do relatório de comparação (decisão de 16/12/2026).
- Reescrever o notebook da Spec 001 (`notebooks/1.0-ra-spec001-modelos-simples.ipynb`): fica congelado como registro da spec concluída, com as suas próprias cópias das funções (decisão de 16/12/2026).
- LLM e embeddings semânticos (decisão de Rafael de 15/12/2026).
- Bibliotecas de rastreamento de experimentos (MLflow e similares) ou qualquer dependência nova: os resultados ficam em arquivos do repositório.

## Requisitos

1. **Equivalência exata.** Depois de cada etapa, `make publicacao` gera um `publicacao.csv` idêntico byte a byte ao gerado pelo código atual. O notebook calcula o hash do arquivo antes e depois e faz `assert` da igualdade.
2. **Números aprovados reproduzidos.** Os números de `E12` registrados na [Spec 001](001-modelos-simples.md#resultados) e em [`decisoes.md`](../decisoes.md#decisão-de-publicação-e-previsão) (acertos LOO no 1º colocado e nos 5 primeiros, limiar `0,8836`, `22/23` no LOO aninhado, `94/559` publicadas) são recalculados pela nova estrutura e conferidos com `assert` contra o valor citado.
3. **LOO agrupado por `question_id`.** Toda medida que usa os rótulos é fora da amostra. Quando algo é escolhido nos rótulos (limiar, `C`), a medida é em LOO aninhado.
4. **Sem dependências novas** e sem modelo de linguagem.
5. **Notebook primeiro.** O código novo é escrito no notebook da spec, que importa só o que já está em `desafio_vde/`. Ele só passa para o pacote depois que Rafael roda a etapa e a aprova. Uma etapa por vez; o agente confere que o notebook roda descartando a saída (`--stdout > /dev/null`) e não lê nem relata números antes de Rafael.
6. **Compatibilidade com o notebook congelado.** As mudanças em `evaluation.py` e nos demais módulos mantêm a API que `notebooks/1.0-ra-spec001-modelos-simples.ipynb` importa (`ExperimentEvaluator`, `REFERENCE_NAME` e a referência padrão do avaliador). Ao fim de cada etapa, o agente confere que esse notebook ainda roda sem erros, descartando a saída.
7. **Autodocumentado.** Cada valor fixado (nomes, `k`, alvos, padrões) vem com o motivo ao lado. Cada afirmação numérica do texto é conferida por código, e cada comparação termina numa conclusão automática.

## Estrutura proposta

Os nomes de módulos, classes e funções são indicativos e mudam com o que Rafael decidir nas etapas.

### Dados e previsões

```python
@dataclass(frozen=True)
class CaseData:
    """The three case files, loaded once."""
    questions: pd.DataFrame
    topics: pd.DataFrame
    truth: pd.DataFrame


@dataclass(frozen=True)
class Predictions:
    """What any model returns for every question, best candidate first."""
    question_ids: pd.Index
    candidate_ids: np.ndarray  # (n_questions, k) topic ids
    scores: np.ndarray         # (n_questions, k) model scores, same order
    confidence: np.ndarray     # (n_questions,) value compared with the threshold
    blocked: np.ndarray        # (n_questions,) guardrail flags -> revisar
    reasons: list[str]         # motivo for each blocked row ("" otherwise)
```

`Predictions` cobre os dois tipos de modelo que já existem: um ranqueador puro (`E8 RRF + E1a`) devolve os `k` melhores temas da sua matriz, e o reordenador `E12` devolve o seu top-15 reordenado.

### Interface de modelo

```python
class Model(Protocol):
    name: str

    def fit(self, data: CaseData, train_ids: Sequence[str]) -> "Model":
        """Fit on the labelled questions in train_ids (a no-op for models without labels)."""

    def predict(self, data: CaseData) -> Predictions:
        """Score all 659 questions."""
```

A parte sem rótulos (IDF do corpus conjunto, matrizes BM25/TF-IDF) é calculada sobre todos os textos, como hoje. Só `fit` vê rótulos, e só os de `train_ids`. Com isso um único laço de LOO serve a qualquer modelo:

- `grouped_loo(model, data) -> Predictions` sobre as 100 questões da `folha_verdade.csv`, reajustando o modelo sem a questão deixada de fora (uma única chamada a `predict` quando o modelo não usa rótulos);
- `calibrate_threshold(predictions, hits, target)` é a atual `select_threshold_for_target`, separada de `fit_reranker`;
- `nested_selective_eval(model, data, target)` escolhe o limiar nas 99 questões de treino de cada dobra e mede a questão deixada de fora; é o atual `eval_e12_nested_targets` generalizado.

### Decisão separada do modelo

`decide(predictions, threshold) -> pd.DataFrame` aplica guardrails e limiar e monta as colunas de `publicacao.csv`. `classify` passa a ser `decide(model.fit(...).predict(...), threshold)`. `validate_publicacao` e `write_publicacao` não mudam.

### Avaliação

`evaluation.py` passa a:

- aceitar `Predictions` além de matrizes de escores;
- comparar qualquer par de experimentos (`compare(a, b)`), com a referência escolhida por nome e um erro claro quando ela ainda não foi avaliada;
- medir a parte seletiva: precisão e cobertura no limiar, curva risco–cobertura, ICs de Wilson e Clopper–Pearson (hoje `wilson_ci` e `clopper_pearson_ci` no notebook);
- manter as conclusões automáticas em português, juntando `conclude_markdown` e `conclude_vs_ref` numa só.

### Registro e comandos

- `desafio_vde/modeling/registry.py`: `MODELS = {"tfidf-baseline": ..., "e8-rrf-e1a": ..., "e12-reranker": ...}`. Os nomes são em inglês, como o resto do código (decisão de 16/12/2026). Acrescentar um modelo é uma classe e uma linha aqui.
- `predict --model NOME`, com `e12-reranker` como padrão, para que `make publicacao` não mude.
- `python -m desafio_vde.modeling.compare` (e `make comparar`): mede todos os modelos registrados (ou os passados por `--model`) e grava `reports/comparacao-modelos.csv` mais a conclusão automática em Markdown. A referência do teste pareado é `e12-reranker` por padrão, porque modelos novos disputam com o campeão atual, e pode ser trocada com `--reference NOME` (decisão de 16/12/2026). O padrão de `ExperimentEvaluator` usado pelo notebook da Spec 001 não muda (requisito 6).

## Tarefas

Uma etapa por vez. Spec aprovada por Rafael em 16/12/2026; ele indica quando começar e se passa de uma etapa para a próxima.

- [x] Etapa 1: avaliação. No notebook, generalizar `ExperimentEvaluator` (referência por nome, `compare(a, b)`, entrada `Predictions`) e trazer a avaliação seletiva (precisão/cobertura no limiar, ICs, LOO aninhado) do notebook da Spec 001. Conferir com `assert` que ela reproduz os números de `E12` citados no requisito 2.
  - 16/12/2026: Rafael mandou começar. Etapa escrita no notebook (seções 1 a 3): `Predictions`, `ExperimentEvaluator` generalizado, `binomial_cis`, `selective_summary`, `risk_coverage`, `FoldSelection` / `nested_selective_eval`, `conclude_selective`, e a reprodução de `E8`, `E12` e do `publicacao.csv` (hash). O notebook roda sem erros descartando a saída.
  - 16/12/2026: **aprovada por Rafael** nos quatro itens. `ExperimentEvaluator` generalizado e a avaliação seletiva (com `PRECISION_TARGETS`, `COVERAGE_GRID` e `CI_LEVEL`) foram para `desafio_vde/evaluation.py`; `Predictions` e `predictions_from_scores` para `desafio_vde/modeling/base.py`; o código de `E12` do notebook fica nele até a etapa 2. O notebook passou a importar o pacote.
- [x] Etapa 2: interface de modelo. No notebook, escrever `CaseData`, `Predictions`, `Model`, `grouped_loo` e `decide`, e envolver a linha de base TF-IDF, `E8 RRF + E1a` e `E12` nessa interface. Conferir que `E12` pela interface dá as mesmas probabilidades LOO, o mesmo limiar e o mesmo `publicacao.csv` (hash) que `fit_reranker` / `classify`.
  - 16/12/2026: Rafael mandou começar. Etapa escrita no notebook (seções 4 a 8): `CaseData` (com visões sem rótulos guardadas), `guardrails` comum, protocolo `Model`, `ScoreMatrixModel` / `TfidfBaseline` / `E8RrfE1a` / `E12Reranker`, `grouped_loo`, `top1_hits`, `calibrate_threshold`, `nested_folds` (LOO aninhado genérico), `decide` e `classify_with`. As conferências comparam campo a campo com o pacote e com a seção 2 (LOO, limiar, as 100 dobras do LOO aninhado, `publicacao.csv` por hash) e testam que trocar os rótulos de questões de fora não muda as previsões. A seção 7 mede os três modelos pela mesma interface, e a seção 8 lista as escolhas de desenho sugeridas pelo Claude que Rafael decide ao aprovar. O notebook roda sem erros descartando a saída; o pacote não mudou.
  - 16/12/2026: **Rafael decidiu as escolhas de desenho da etapa**, seguindo as sugestões do Claude, feitas ao comparar as perguntas com o que as Specs 004–006 precisam ([registro](../sugestoes-aceitas.md)): `ids` em `grouped_loo` e `nested_folds`, exigido pela calibração de Platt duplamente aninhada da Spec 004; `fit` muda o modelo e o devolve, com os laços trabalhando numa cópia rasa que usa o mesmo cache sem rótulos (`PerDataCache`); guardrails em `Predictions` pela função comum, com o campo de `fora` só se o `E18` entrar; `predict` sempre em todas as questões; `CaseData` como está; e o lugar de cada peça no pacote ([seção 8 do notebook](../../notebooks/1.2-ra-spec003-estrutura-multimodelos.ipynb)). As duas mudanças de código entraram no notebook, com 4 conferências novas (o laço restrito por `ids` não lê rótulos de fora do subconjunto, no LOO e no LOO aninhado; os laços não mudam o modelo de quem chama; as cópias usam o mesmo pool). O notebook roda sem erros descartando a saída; a etapa ainda aguarda Rafael rodá-la.
  - 16/12/2026: **aprovada por Rafael** depois de rodar o notebook ([resultados](#etapa-2-16122026)). Como na etapa 1, o código foi promovido ao ser aprovado: `CaseData`, `Model`, `take` e `concat` para `desafio_vde/modeling/base.py`; os modelos, `guardrails`, `PerDataCache`, `pair_labels`, `fit_pairwise` e `predict_pairwise` para o novo `desafio_vde/modeling/models.py`; `top1_hits`, `grouped_loo`, `calibrate_threshold`, `nested_folds` e `INNER_FOLDS` para o novo `desafio_vde/modeling/validation.py`; `decide` e `classify_with` para `predict.py`, e `classify` passou a ser `classify_with(E12Reranker(), CaseData(...))`. O notebook passou a importar o pacote; `guardrail`, `e12_loo_predictions` e `e12_nested_folds` da seção 2 ficaram nele como cópias de referência. `fit_reranker` não mudou (vira camada fina na etapa 3).
- [x] Etapa 3: registro e comandos. As etapas 1 e 2 já foram promovidas ao serem aprovadas; criar `registry.py`, a opção `--model` em `predict` e `train`, o comando `compare` e o alvo `make comparar`. `fit_reranker` passa a ser uma camada fina sobre `grouped_loo` e `calibrate_threshold`, e `make comparar` mostra log-loss só dos modelos cuja confiança é uma probabilidade (decisões de Rafael de 16/12/2026). Conferir que `make publicacao` continua idêntico, que `make comparar` roda e que o notebook da Spec 004 continua dando as mesmas saídas na etapa 0, e medir o tempo de `make comparar` para a decisão da etapa 4 e para a de um `predict` restrito a algumas questões.
  - 16/12/2026: Rafael mandou começar. Etapa escrita no notebook (seções 9 a 14), sem mudar o pacote: `MODELS` / `get_model`; `fit_reranker_thin`, com a assinatura e o `TrainedReranker` de `fit_reranker`, sobre `grouped_loo` e `calibrate_threshold`; os comandos `predict --model`, `train --model` (`train_report`) e `compare` (`measure`, log-loss por questão com Wilcoxon pareado quando o modelo e a referência têm probabilidade, `compare_models`, `conclude_comparison`, `comparison_report`) como aplicativos Typer chamados com `CliRunner` numa pasta temporária; e a medida de tempo da seção 13 (parte sem rótulos, LOO, LOO aninhado, `fit` e `predict` do `E12`), com uma conclusão automática do que o cache e um `predict` restrito poderiam economizar. As conferências comparam a camada fina com `fit_reranker` campo a campo, o `publicacao.csv` de `predict` com o hash de antes da spec, e o que `compare` grava com a seção 7. A seção 14 lista 8 escolhas de desenho sugeridas pelo Claude, em aberto. O notebook roda sem erros descartando a saída; `make comparar`, a troca de `fit_reranker` e a conferência do notebook da Spec 004 ficam para a promoção.
  - 16/12/2026: **Rafael adotou as 8 escolhas de desenho da etapa** sugeridas pelo Claude ([registro](../sugestoes-aceitas.md); detalhes na [seção 14 do notebook](../../notebooks/1.2-ra-spec003-estrutura-multimodelos.ipynb) e nas perguntas em aberto abaixo). O notebook já seguia cada uma; só o texto mudou. Rafael também decidiu que `reports/comparacao-modelos.*` entram no repositório, como o `publicacao.csv`. A etapa ainda aguarda a aprovação de Rafael.
  - 16/12/2026: **aprovada por Rafael** depois de rodar o notebook ([resultados](#etapa-3-16122026)). O código foi promovido nos lugares da escolha 8: os novos `desafio_vde/modeling/registry.py` e `compare.py`; `--model`, `default_output` e `run_predict` em `predict.py`; `train_report`, `coefficients` e `--model` em `train.py`, onde `fit_reranker` virou a camada fina (imports locais, escolha 7); `confidence_is_probability` em `base.py` e nos modelos, e `use_pool`, `fitted` e `coefficients` em `E12Reranker`; e o alvo `make comparar` no `Makefile`. O notebook passou a importar o pacote e guarda `fit_reranker_loop`, cópia do laço antigo, só para conferir a camada fina. `reports/comparacao-modelos.csv` e `.md` entraram no repositório.
- [x] Etapa 4 (opcional): cache das matrizes de escores em `data/interim/`, com chave pelo hash dos dados brutos e dos parâmetros. Só entra se, com o tempo de `make comparar` medido na etapa 3, Rafael decidir que ele é lento demais (decisão de 16/12/2026).
  - 16/12/2026: **Rafael decidiu implementar a etapa 4** (e manter `predict` pontuando as 659 questões). Etapa escrita no notebook (seções 15 a 18), sem mudar o pacote e usando pastas temporárias (nada gravado em `data/interim/`): `raw_data_hash` (SHA-256 apenas de `questoes.jsonl` e `temas.csv`, sem `folha_verdade.csv`), `ScoreCache` (`.npy` com `allow_pickle=False` e escrita atômica), `CachedCaseData`, `cached_tfidf`, `cached_bm25`, `build_reranker_pool_cached` e os três modelos atuais lendo as 4 matrizes do cache (`E8` e `E12` compartilhando as 3 da subárvore). As conferências testam equivalência bit a bit (`np.array_equal`), compartilhamento no cache frio, cache quente sem HTML (`texts`), invalidação por parâmetro e por arquivo bruto, independência de `folha_verdade.csv`, desativação em memória, `publicacao.csv` (hash), medição de tempo (sem cache, frio, quente) e as afirmações aprovadas; a seção 18 lista 6 escolhas de desenho sugeridas pelo Antigravity (Gemini), em aberto. O notebook roda sem erros descartando a saída.
  - 16/12/2026: **aprovada por Rafael** depois de rodar o notebook, adotando as 6 escolhas de desenho ([registro](../sugestoes-aceitas.md); [resultados](#etapa-4-16122026)). O código foi promovido para o novo `desafio_vde/cache.py`, `CaseData.score_cache` (`modeling/base.py`), `cached_tfidf` e `cached_bm25` (`modeling/models.py`), `score_matrices` opcional em `build_reranker_pool` (`modeling/train.py`) e `--cache / --no-cache` nos comandos (`predict.py`, `train.py` e `compare.py`), e o notebook passou a importar o pacote.
- [x] Ao fim: remover as cópias duplicadas (`select_threshold_for_target` nos notebooks novos; o laço LOO de `fit_reranker`, que vira a camada fina da etapa 3), atualizar "State of the code" no `AGENTS.md` e registrar as escolhas de Rafael em [`decisoes.md`](../decisoes.md).
  - 16/12/2026: removidas as cópias locais de `E12` (`guardrail`, `fit_pairwise`, `predict_pairwise`, `e12_loo_predictions`, `e12_nested_folds`, `select_threshold_for_target`, `INNER_FOLDS = 5`) de `notebooks/1.3-ra-spec004-calibracao-decisao.ipynb`, que agora importa `CaseData`, `E12Reranker`, `grouped_loo`, `calibrate_threshold`, `nested_folds`, `top1_hits`, `INNER_FOLDS` e `classify_with` diretamente de `desafio_vde`; `AGENTS.md`, [`decisoes.md`](../decisoes.md) e [`sugestoes-aceitas.md`](../sugestoes-aceitas.md) atualizados. O notebook da Spec 001 (congelado) e os das Specs 003 e 004 rodam sem erros.

## Critérios de conclusão

- `make publicacao` gera um `publicacao.csv` idêntico ao anterior à spec (hash conferido no notebook).
- Os números de `E12` aprovados na Spec 001 são reproduzidos pela nova estrutura, com `assert`.
- Acrescentar um modelo exige só uma classe e uma linha no registro; os três modelos atuais estão registrados.
- `make comparar` gera `reports/comparacao-modelos.csv` e a conclusão automática a partir de `data/raw/`.
- Não há mais funções de avaliação duplicadas entre o pacote e os notebooks novos (o notebook da Spec 001 fica congelado e continua rodando).
- As escolhas de Rafael estão em [`decisoes.md`](../decisoes.md) e o `AGENTS.md` descreve a nova estrutura.

## Perguntas em aberto

Todas decididas por Rafael em 16/12/2026, seguindo as sugestões do Claude ([registro](../sugestoes-aceitas.md)):

- ~~**Referência padrão das comparações:** linha de base TF-IDF ou `E12`?~~ **`e12-reranker`** por padrão em `make comparar`, trocável com `--reference`.
- ~~**Notebook da Spec 001:** reescrever para importar a nova estrutura ou congelar?~~ **Congelado**, como registro da spec concluída (requisito 6 garante que continua rodando).
- ~~**Cache (etapa 4):** vale a pena?~~ **Só se for lento:** em 16/12/2026, com o tempo medido na etapa 3, Rafael decidiu **implementar a etapa 4**.
- ~~**Nomes dos modelos no registro:** português ou inglês?~~ **Inglês** (`tfidf-baseline`, `e8-rrf-e1a`, `e12-reranker`), como o resto do código.
- ~~**`previsao.txt`:** escrito à mão ou gerado do relatório?~~ **Continua escrito à mão**; gerá-lo fica fora do escopo.

As escolhas de desenho da etapa 2 também foram decididas por Rafael em 16/12/2026, seguindo as sugestões do Claude ([registro](../sugestoes-aceitas.md); detalhes na seção 8 do notebook):

- ~~**Laços restritos a um subconjunto?**~~ **Sim:** `ids` em `grouped_loo` e `nested_folds`, padrão as 100 rotuladas, para a calibração de Platt da Spec 004.
- ~~**`fit` muda o modelo ou devolve um novo?**~~ **Muda e devolve o próprio modelo**; os laços ajustam uma cópia rasa que usa o mesmo cache sem rótulos.
- ~~**Guardrails no modelo ou só em `decide`?**~~ **Em `Predictions`**, pela função comum `guardrails`; o campo de `fora` só entra se o `E18` (Spec 004) entrar.
- ~~**`predict` em todas as questões ou em algumas?**~~ **Em todas**; em 16/12/2026, com o tempo da etapa 3 medido, Rafael confirmou manter `predict` pontuando as 659 questões.
- ~~**`CaseData` com visões guardadas?**~~ **Sim, como está.**
- ~~**Lugar no pacote?**~~ `base.py` (`CaseData`, `Model`, `take`, `concat`), novos `models.py` e `validation.py`, `decide` e `classify_with` em `predict.py`; `fit_reranker` vira camada fina para não quebrar o notebook da Spec 004. Na etapa 3, `make comparar` mostra log-loss dos modelos com probabilidade.

As escolhas de desenho da etapa 3 também foram decididas por Rafael em 16/12/2026, adotando todas as sugestões do Claude ([registro](../sugestoes-aceitas.md); detalhes na seção 14 do notebook):

- ~~**Marca "confiança é probabilidade": no modelo ou no registro?**~~ **Atributo de classe `confidence_is_probability`** em cada modelo e no protocolo `Model`.
- ~~**Saída de `predict` com outro modelo?**~~ **`reports/publicacao-<nome>.csv`** sem `--output-path`; só o modelo padrão grava `publicacao.csv` na raiz.
- ~~**O que `compare` grava?**~~ **`reports/comparacao-modelos.csv` e `.md`**, sem data nem tempos (tempos só no log).
- ~~**`reports/comparacao-modelos.*` no repositório ou ignorados pelo git?**~~ **No repositório**, como o `publicacao.csv` (decisão de Rafael de 16/12/2026; não havia sugestão).
- ~~**Acesso aos internos de `E12Reranker`?**~~ **`use_pool(data, pool)` e as propriedades `fitted` e `coefficients`**, na promoção.
- ~~**Referência fora de `--model`?**~~ **Acrescentada e medida primeiro**, com uma linha no log.
- ~~**Teste pareado do log-loss?**~~ **Wilcoxon pareado da perda por questão** (protocolo comum da Spec 004), quando o modelo e a referência têm probabilidade.
- ~~**Imports circulares na promoção?**~~ **Imports dentro de `fit_reranker` e de `main` em `train.py`**, sem mover constantes.
- ~~**Lugar no pacote?**~~ Novos `registry.py` e `compare.py`; `--model` em `predict.py` e `train.py`; alvo `comparar` no `Makefile` (item 8 da seção 14).

As escolhas de desenho da etapa 4 também foram decididas por Rafael em 16/12/2026, adotando todas as 6 sugestões do Antigravity (Gemini) ([registro](../sugestoes-aceitas.md); detalhes na seção 18 do notebook):

- ~~**Arquivos no hash dos dados brutos?**~~ **Apenas `questoes.jsonl` e `temas.csv`** (excluindo `folha_verdade.csv`, sem vazamento de rótulos).
- ~~**Formato e pasta em `data/interim/`?**~~ **Um `.npy` por matriz (`allow_pickle=False`)** em `data/interim/score_matrices/`, com escrita atômica (temporário + `replace`).
- ~~**Ativação padrão?**~~ **Ativo em `CaseData.load()`**, desativado em `CaseData(questions, topics, truth)` construído em memória.
- ~~**Opção de linha de comando?**~~ **`--cache / --no-cache`** (padrão `--cache`) em `predict`, `train` e `compare`.
- ~~**Compatibilidade de `build_reranker_pool`?**~~ **Parâmetro opcional `score_matrices`** (somente por nome), mantendo a assinatura usada pelo notebook congelado da Spec 001.
- ~~**Lugar no pacote?**~~ Novo `desafio_vde/cache.py`; `score_cache` em `modeling/base.py`; `cached_tfidf` e `cached_bm25` em `modeling/models.py`; `score_matrices` opcional em `modeling/train.py`; e `--cache / --no-cache` em `predict.py`, `train.py` e `compare.py`.

## Resultados

### Etapa 1 (16/12/2026)

Todos os números citados no requisito 2 foram recalculados pelas funções novas e conferem (23 afirmações com `assert` na seção 3 do notebook):

| Medida | Valor | Observação |
| --- | --- | --- |
| Linha de base TF-IDF / `E8 RRF + E1a` | `49/92` · `72/92` / `56/92` · `81/92` | 1º colocado · 5 primeiros |
| `E12` em LOO (`C = 1,0`) | `58/92` · `86/92` | Contra a linha de base: `ganhou = 12`, `perdeu = 3`, `p = 0,035`. Confiança, acertos e bloqueios idênticos aos de `fit_reranker` |
| Limiar de produção (alvo 95%) | `0,8836` | Igual ao de `fit_reranker` |
| LOO aninhado, alvo 95% | `22/23 = 95,7%` (23% de cobertura) | 1 erro de tema, 0 `fora`; Wilson `[79,0%, 99,2%]`, exato `[78,1%, 99,9%]` |
| LOO aninhado, alvo 90% | `22/25 = 88,0%` (25%) | 1 erro de tema, 2 `fora`; Wilson `[70,0%, 95,8%]`; não atinge o alvo |
| LOO aninhado, alvo 85% | `26/32 = 81,2%` (32%) | 4 erros de tema, 2 `fora`; Wilson `[64,7%, 91,1%]`; não atinge o alvo |
| Curva risco–cobertura de `E12` (LOO, descritiva) | `19/20 = 95,0%` em 20% de cobertura | Maior cobertura da grade com precisão ≥ 95%; Wilson `[76,4%, 99,1%]` |
| `publicacao.csv` | `94/559` publicadas (`41/259` banco, `53/300` recentes) | Cobertura com Wilson `[13,9%, 20,1%]`; SHA-256 igual ao de antes da spec |

**Equivalência antes da promoção:** com a referência padrão, o avaliador do notebook deu linhas idênticas campo a campo e conclusão idêntica caractere a caractere às do avaliador do pacote (linha de base e `E8 + E1a`); `binomial_cis` coincidiu com as fórmulas da Spec 001 em 27 pares `(k, n)`.

**Depois da promoção:** o notebook da Spec 001, congelado, foi executado antes e depois da troca de `desafio_vde/evaluation.py`; as 252 saídas (tabelas, conclusões e textos) são idênticas (requisito 6). O notebook desta spec roda sem erros importando o pacote, e `make lint` passa.

### Etapa 2 (16/12/2026)

Rafael rodou o notebook e aprovou a etapa. As 43 conferências passaram (10 de `CaseData`, 4 do protocolo `Model`, 20 de equivalência com o pacote e de vazamento, 9 afirmações citadas recalculadas pela interface):

| Conferência | Resultado |
| --- | --- |
| `tfidf-baseline` e `e8-rrf-e1a` pela interface | Mesmos 15 candidatos, escores e bloqueios que as matrizes da seção 1; mesmas linhas do avaliador (`49/92` · `72/92` e `56/92` · `81/92`, com o teste pareado de `E8` contra a linha de base) |
| `e12-reranker` pela interface | Mesmo LOO (15 candidatos, escores, confiança, bloqueios) que a cópia da seção 2 e que `fit_reranker` (`58/92` · `86/92`); limiar `0,8836` igual; as 100 `FoldSelection` do LOO aninhado idênticas, e a tabela também (`22/23` no alvo de 95%) |
| `publicacao.csv` por `classify_with` | Igual ao de `predict.classify`, `94/559` publicadas, `0` `fora`, SHA-256 igual ao de antes da spec |
| Vazamento | Com os rótulos das 5 primeiras questões da `folha_verdade.csv` trocados por `fora`, `E12` ajustado nas outras 95 dá as mesmas previsões para as 659; `grouped_loo` e `nested_folds` restritos às 95 (`ids`) dão as mesmas previsões e dobras |
| Cópias | Os laços não mudam o modelo de quem chama; as cópias usam o mesmo pool |

**Os três modelos medidos da mesma forma** (seção 7; LOO, 92 questões com tema, teste do sinal contra `e12-reranker`; 2 comparações, cerca de `0,1` esperada com p < 0,05 por acaso):

| Modelo | 1º colocado | 5 primeiros | Contra `e12-reranker` |
| --- | --- | --- | --- |
| `e12-reranker` | `58/92` | `86/92` | — |
| `tfidf-baseline` | `49/92` | `72/92` | ganha 3, perde 12, `p = 0,035` |
| `e8-rrf-e1a` | `56/92` | `81/92` | ganha 3, perde 5, `p = 0,727` |

**LOO aninhado pela interface** (100 questões; a confiança dos ranqueadores sem rótulos é o escore bruto do 1º colocado):

| Modelo | Alvo 85% | Alvo 90% | Alvo 95% |
| --- | --- | --- | --- |
| `e12-reranker` | `26/32 = 81,2%` (4 de tema, 2 `fora`); Wilson `[64,7%, 91,1%]` | `22/25 = 88,0%` (1 de tema, 2 `fora`); Wilson `[70,0%, 95,8%]` | `22/23 = 95,7%` (1 de tema); Wilson `[79,0%, 99,2%]` |
| `tfidf-baseline` | `32/38 = 84,2%` (6 de tema); Wilson `[69,6%, 92,6%]` | `21/23 = 91,3%` (2 de tema); Wilson `[73,2%, 97,6%]` | `0/2` (2 de tema) |
| `e8-rrf-e1a` | nenhuma publicada | nenhuma publicada | nenhuma publicada |

**Depois da promoção:** o notebook desta spec roda sem erros importando o pacote (com uma conferência de que as 8 peças vêm dele); `python -m desafio_vde.modeling.predict` gera um `publicacao.csv` com o SHA-256 de antes da spec; os notebooks das Specs 001 e 004 foram executados antes e depois da promoção, com saídas idênticas (252 e 35); e `make lint` passa.

**Leitura do Claude (agente), não é decisão:** a seção 7 mostra que o caminho genérico funciona nos modelos sem rótulos, mas a confiança bruta deles não serve para escolher limiar. A do `e8-rrf-e1a` nunca chega aos alvos com pelo menos 10 publicadas no treino; a da linha de base dá `21/23` a 90% e `0/2` a 95%, instável entre alvos vizinhos. Nada disso sugere trocar o `e12-reranker`.

### Etapa 3 (16/12/2026)

Rafael rodou o notebook e aprovou a etapa. As 60 conferências passaram sobre o código promovido (6 de constantes, 19 do registro e da camada fina, 25 dos comandos, 10 afirmações citadas recalculadas pelos comandos), e a célula de promoção confere que as 8 peças vêm do pacote.

| Conferência | Resultado |
| --- | --- |
| Registro | Os 3 modelos com os nomes decididos por Rafael; `get_model` devolve modelos novos e não ajustados; nome desconhecido dá erro com a lista; só `e12-reranker` declara `confidence_is_probability` |
| `fit_reranker` como camada fina | Limiar, confiança, acertos e bloqueios LOO, padronizador, coeficientes e intercepto idênticos aos da cópia do laço antigo (`fit_reranker_loop`), e as mesmas saídas em `score_reranker` |
| `predict` | Sem `--model` e com `--model e12-reranker`: SHA-256 de antes da spec; com os outros modelos, passa por `validate_publicacao`; nome desconhecido dá erro de uso (código 2) |
| `train` | Para `e12-reranker`, `58/100` acertos LOO, limiar `0,8836` e os mesmos coeficientes que o laço antigo |
| `compare` | O CSV do comando é igual, byte a byte, ao da chamada direta; ranqueamento e LOO aninhado idênticos aos da seção 7; log-loss só em `e12-reranker`, igual ao do scikit-learn; a referência fora de `--model` é acrescentada e medida primeiro; o caminho do Wilcoxon foi exercitado com uma variante |

**O relatório de `make comparar`** (`reports/comparacao-modelos.md`) reproduz os números das etapas 1 e 2: `e12-reranker` `58/92` · `86/92`; `tfidf-baseline` `49/92` · `72/92` (ganha 3, perde 12, `p = 0,035`); `e8-rrf-e1a` `56/92` · `81/92` (ganha 3, perde 5, `p = 0,727`); LOO aninhado de `e12-reranker` a 95%: `22/23`. O único número novo é o **log-loss fora da amostra de `e12-reranker`, `0,5786`**, a linha de base para o desfecho primário do `E16` (Spec 004, etapa 1).

**Tempo** (para as decisões da etapa 4 e de um `predict` restrito):

| Medida | Valor |
| --- | --- |
| `make comparar` (wall time, com `uv sync --frozen`, início do Python e imports) | `9,1 s` |
| Comando `compare` no notebook (3 modelos, com a carga de `data/raw/`) | `6,8 s` |
| Parte sem rótulos (visões de `CaseData`, matrizes e pool), o que o cache da etapa 4 evitaria | `2,2 s` (33% do medido parte a parte) |
| Laços do `E12` (LOO + LOO aninhado, 700 chamadas de `fit` e de `predict`) | `4,4 s`; `fit` `4,0 ms` e `predict` das 659 `0,8 ms` (medianas) |
| O que um `predict` restrito pouparia no máximo | cerca de `0,6 s` (13% dos laços do `E12`) |

**Depois da promoção:** `make publicacao` gera um `publicacao.csv` com o SHA-256 de antes da spec; `make comparar` roda duas vezes com os mesmos bytes; `python -m desafio_vde.modeling.train` dá os mesmos acertos, limiar e coeficientes de antes (só o formato dos coeficientes no log mudou, de `np.float64(0.7041)` para `0.7041`); os notebooks das Specs 001 e 004 foram executados antes e depois da promoção, com saídas idênticas (252 e 35); o notebook desta spec roda sem erros importando o pacote; e `make lint` passa.

**Leitura do Claude (agente), não é decisão:** com `make comparar` em cerca de 9 s, nem o cache (no máximo cerca de 2 s) nem um `predict` restrito (no máximo cerca de 0,6 s) parecem necessários; a decisão sobre a etapa 4 é de Rafael.

### Etapa 4 (16/12/2026)

Rafael decidiu implementar a etapa 4 (e manter `predict` pontuando as 659 questões), rodou o notebook e aprovou a etapa. As 40 conferências da etapa passaram (8 de constantes, 20 de equivalência/compartilhamento/invalidação/vazamento e 12 afirmações citadas recalculadas sobre o cache quente), e a célula de promoção confere que as 6 peças vêm do pacote.

| Conferência | Resultado |
| --- | --- |
| Cache frio e compartilhamento | `compare_models` (3 modelos) grava exatamente 4 arquivos `.npy` (`7,46 MB` no total), `0` `.tmp`, com `4 misses` e `3 hits` (`e8-rrf-e1a` reaproveita as 3 matrizes da subárvore gravadas por `e12-reranker`) |
| Cache quente | `0 misses`, `7 hits`, e `data.texts` (parser de HTML) nem chega a ser calculado |
| Equivalência bit a bit | As 4 matrizes lidas do `.npy` (`np.array_equal`), o `RerankerPool`, as previsões LOO, `compare_models`, `comparison_report` e o `publicacao.csv` (SHA-256) coincidem exatamente com o cálculo sem cache |
| Invalidação e sem vazamento | Mudar 1 parâmetro (`k1 = 1,5`) ou 1 byte em `questoes.jsonl` / `temas.csv` altera a chave e causa *miss*; alterar `folha_verdade.csv` não muda `raw_data_hash`; `CaseData.load(cache_dir=None)` e `CaseData(questions, topics, truth)` desativam o cache em disco |

**Tempo medido no notebook** (seção 17; `CaseData` e modelos novos em cada cenário, pasta temporária):

| Fluxo | Sem cache | Cache frio | Cache quente | Economia (quente) |
| --- | --- | --- | --- | --- |
| `compare_models` (3 modelos) | `10,20 s` | `6,48 s` | `5,62 s` | `4,58 s` (`45%`) |
| `classify_with` (`e12-reranker` / `publicacao`) | `1,79 s` | `1,56 s` | `0,80 s` | `0,99 s` (`55%`) |

Parte sem rótulos isolada (sem cache → cache quente): `tfidf-baseline` `0,520 s → 0,013 s`; `e8-rrf-e1a` `1,045 s → 0,166 s`; `e12-reranker` `1,011 s → 0,149 s`.

**Depois da promoção e tarefa final:** `make comparar` (cache quente: `7,3 s` wall time com `uv sync --frozen` e imports; `4,8–6,3 s` no comando) e `--no-cache` geram `reports/comparacao-modelos.csv` e `.md` idênticos byte a byte; `make publicacao` (cache quente: `1,8–2,3 s` wall time) e `--no-cache` geram `publicacao.csv` com o mesmo SHA-256 de antes da spec (`86e3d4743820d33c2689cb3ff23bf4c51cfd72a6d82d079d657091e8dc08e013`); `train --no-cache` reproduz `58/100`, limiar `0,8836` e os mesmos coeficientes; os notebooks das Specs 001 (congelado), 003 e 004 (já sem as cópias locais de `E12`) rodam sem erros; e `make lint` passa nos 18 arquivos.
