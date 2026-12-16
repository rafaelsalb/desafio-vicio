# Spec 003: estrutura para comparar vários modelos

| Campo | Valor |
| --- | --- |
| Status | Aprovada, aguardando início (aprovada por Rafael em 16/12/2026, com as perguntas em aberto decididas) |
| Criada em | 16/12/2026 |
| Origem | Sugestão do Claude (Claude Code), feita ao revisar a estrutura de `desafio_vde/` em 16/12/2026. Rafael pediu que ela fosse redigida como spec e a aprovou em 16/12/2026 ([registro](../sugestoes-aceitas.md)) |
| Notebook | `notebooks/1.2-ra-spec003-estrutura-multimodelos.ipynb` (a criar quando Rafael mandar começar a etapa 1) |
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

- [ ] Etapa 1: avaliação. No notebook, generalizar `ExperimentEvaluator` (referência por nome, `compare(a, b)`, entrada `Predictions`) e trazer a avaliação seletiva (precisão/cobertura no limiar, ICs, LOO aninhado) do notebook da Spec 001. Conferir com `assert` que ela reproduz os números de `E12` citados no requisito 2.
- [ ] Etapa 2: interface de modelo. No notebook, escrever `CaseData`, `Predictions`, `Model`, `grouped_loo` e `decide`, e envolver a linha de base TF-IDF, `E8 RRF + E1a` e `E12` nessa interface. Conferir que `E12` pela interface dá as mesmas probabilidades LOO, o mesmo limiar e o mesmo `publicacao.csv` (hash) que `fit_reranker` / `classify`.
- [ ] Etapa 3: registro e comandos. Promover o que Rafael aprovou nas etapas 1 e 2, criar `registry.py`, a opção `--model` em `predict` e `train`, o comando `compare` e o alvo `make comparar`. Conferir que `make publicacao` continua idêntico e que `make comparar` roda, e medir o tempo de `make comparar` para a decisão da etapa 4.
- [ ] Etapa 4 (opcional): cache das matrizes de escores em `data/interim/`, com chave pelo hash dos dados brutos e dos parâmetros. Só entra se, com o tempo de `make comparar` medido na etapa 3, Rafael decidir que ele é lento demais (decisão de 16/12/2026).
- [ ] Ao fim: remover as cópias duplicadas (`select_threshold_for_target`, laço LOO de `fit_reranker`), atualizar "State of the code" no `AGENTS.md` e registrar as escolhas de Rafael em [`decisoes.md`](../decisoes.md).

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
- ~~**Cache (etapa 4):** vale a pena?~~ **Só se for lento:** a etapa 4 continua opcional e Rafael decide com o tempo de `make comparar` medido na etapa 3.
- ~~**Nomes dos modelos no registro:** português ou inglês?~~ **Inglês** (`tfidf-baseline`, `e8-rrf-e1a`, `e12-reranker`), como o resto do código.
- ~~**`previsao.txt`:** escrito à mão ou gerado do relatório?~~ **Continua escrito à mão**; gerá-lo fica fora do escopo.

## Resultados

Nada medido ainda.
