# Spec 004: diagnóstico, calibração e decisão sobre o `E12`

| Campo | Valor |
| --- | --- |
| Status | Concluída (aprovada por Rafael em 16/12/2026; etapa 0 aprovada em 16/12/2026; etapas 1–4 executadas pelo Antigravity / Gemini sob autorização de Rafael e confirmadas por ele em 16/12/2026) |
| Criada em | 16/12/2026 |
| Origem | **v1** ("arquitetura lexical com calibração honesta"): sugestão do GLM (OpenCode), redigida a pedido de Rafael depois da avaliação isolada da arquitetura de outro agente (bi-encoder, cross-encoder e enriquecimento de temas por LLM, não adotada). **v2:** reescrita pelo Claude (Claude Code) em 16/12/2026, a pedido de Rafael, a partir das críticas de um conselho de ciência de dados convocado por ele (Estatística, Sistemas de ML, RI/PLN clássico, Qualidade de dados e Comunicação). Ao responder as perguntas em aberto da v2, Rafael decidiu dividi-la em três specs: esta, a [Spec 005](005-ordenacao-e-especificidade.md) e a [Spec 006](006-representacao-dos-temas.md) ([registro](../sugestoes-aceitas.md)). O conteúdo continua proposta |
| Notebook | [`notebooks/1.3-ra-spec004-calibracao-decisao.ipynb`](../../notebooks/1.3-ra-spec004-calibracao-decisao.ipynb) |
| Depende de | Pipeline aprovado na [Spec 001](001-modelos-simples.md) (`E8 RRF + E1a` → `E12` → guardrails), limpeza L5b da [Spec 002](002-limpeza-texto-baseline.md) e [Spec 003](003-estrutura-multimodelos.md): a etapa 0 usa só a etapa 1 dela (já aprovada); as etapas 1–4 esperam as etapas 2–3 (decisão de Rafael de 16/12/2026) |
| Relacionada a | [Spec 005](005-ordenacao-e-especificidade.md) e [Spec 006](006-representacao-dos-temas.md), que usam o protocolo desta; [`decisoes.md`](../decisoes.md); [`sugestoes-aceitas.md`](../sugestoes-aceitas.md); [`LEIA-ME.md`](../../data/raw/LEIA-ME.md) |

## Contexto

O campeão vigente é o `E12`: pool top-15 de temas de **nível 1** de `E8 RRF + E1a`, reordenador logístico L2 por pares com 5 atributos e limiar `p_top1 ≥ 0,8836` (alvo de 95% de precisão pontual). As perdas ao longo do funil, nas 92 questões rotuladas com tema:

| Ponto do funil | Acertos (regra da árvore) | Fonte |
| --- | --- | --- |
| Tema certo no pool top-15 de `E8 RRF + E1a` | `89/92` | [Spec 001](001-modelos-simples.md), linha `E12` |
| Tema certo nos 5 primeiros do `E12` (LOO) | `86/92` | [Spec 003](003-estrutura-multimodelos.md#resultados) |
| Tema certo em 1º no `E12` (LOO) | `58/92` | idem |
| Publicadas no LOO aninhado, alvo 95% | `22/23 = 95,7%` (23% de cobertura; Wilson `[79,0%, 99,2%]`) | idem |
| Publicadas nas 559 avaliadas | `94/559 = 16,8%` | [`decisoes.md`](../decisoes.md#decisão-de-publicação-e-previsão) |

Ou seja, **31 das 34 perdas no 1º colocado acontecem dentro do pool** (`89 − 58`) e só 3 na recuperação (`92 − 89`). O que mais limita a cobertura é ordenar os candidatos e estimar a confiança, não recuperá-los.

Fatos medidos sem modelo novo, em 16/12/2026, que orientam as três specs (a etapa 0 os recalcula com `assert`):

| Fato | Valor | Consequência |
| --- | --- | --- |
| Temas ativos de nível 1–2 | `371` (`109` de nível 1, `262` de nível 2) | — |
| `descricao` dos 371 | `331` seguem o modelo automático ("Subtema de … N questões no source. Path: …"), `20` têm texto próprio, `20` estão vazias (todas de nível 1) | O problema não é perfil curto, é texto de modelo ([Spec 006](006-representacao-dos-temas.md)) |
| Pares de títulos idênticos entre disciplinas | `9`, todos de nível 1, depois da limpeza de títulos da Spec 002 (`8` no texto bruto: a correção de "Estaturo de Idoso" revela o par "Estatuto do Idoso - Crimes") | Trava sem parâmetro possível (etapa 2) |
| Citações de lei ("Lei nº 11.340", "Lei 9.099") | Aparecem em `91` das 659 questões (texto limpo), em `0` caminhos de tema e em `5` descrições | O BM25 `word` monta o vocabulário só com o texto dos temas (`prepare_bm25_index`), então esses números nunca pontuam; o tokenizador padrão ainda parte `11.340` em `11`/`340` e reduz `9.099` a `099` ([Spec 005](005-ordenacao-e-especificidade.md)) |
| Questões rotuladas com tema central ou extra de nível 1 | `60/92` (centrais: `53` de nível 1, `39` de nível 2) | Um alvo "estrito" sobre o pool de nível 1 deixaria 32 questões sem nenhum positivo |
| `extras_ids` na folha-verdade | `39` linhas com extras (`54` extras); `22` com extra em outro ramo de nível 1; `8` extras são subtemas irmãos do central | Pouca base para calibrar um limiar de extras |
| `fora` rotuladas | `8`, todas com `disciplina_origem` dentro da árvore | Nenhuma regra de `fora` se calibra com 8 casos |
| Faixa das rotuladas | `Q0002`–`Q0356` (banco próprio) | Toda conclusão com rótulo vale para o banco próprio; nas 300 recentes, só diagnósticos sem rótulo |

**Duas consequências da regra de pontuação** (dedução da regra em `scoring.is_correct`, conferida por código na etapa 0):

1. Um tema de nível 2 publicado só conta como certo se o seu pai de nível 1 também contar. Logo, publicar no nível 1 nunca acerta menos que publicar num filho dele: descer ao nível 2 só ganha especificidade e pode custar acertos (subtema irmão). Como Rafael decidiu que a especificidade importa (16/12/2026), a descida entra como decisão controlada na [Spec 005](005-ordenacao-e-especificidade.md), com custo medido.
2. Sobre um pool de nível 1, o alvo tolerante do `E12` (`is_correct`) é idêntico a um alvo estrito elevado ao nível 1. A ablação "estrito vs. tolerante" da v1 compararia o modelo com ele mesmo; o alvo estrito só faz sentido entre subtemas, e é lá que a Spec 005 o usa.

**Limites estatísticos com N = 100** (aritmética, conferida por código na etapa 0):

- Limite inferior de Wilson (95%) ≥ 95% exige **pelo menos 73 publicadas sem erro** (`110` com um erro). Mesmo publicando os 58 acertos do 1º colocado sem nenhum erro, o limite seria `93,8%`. Como critério de limiar, levaria a 0% de cobertura.
- Teste de sinal pareado: com 15 pares discordantes, `p < 0,05` exige `12–3` (ganho líquido de `+9/92`) e `p < 0,01` exige `13–2`. No melhor caso (só vitórias), são `6` vitórias a `0,05` e `8` a `0,01`. Diferenças na cobertura seletiva, perto de 23 publicadas, não são testáveis.

### O que muda em relação à v1

| Ponto da v1 | Agora | Motivo (quem apontou no conselho) |
| --- | --- | --- |
| τ pelo limite inferior de Wilson ≥ 95% | τ pela precisão pontual ≥ 95%, como hoje; Wilson e Clopper–Pearson sempre ao lado | Inviável com N = 100 (Estatística; Comunicação) |
| Atributos de margem (`gap_top1_top2`, entropia, concordâncias) no reordenador | Na calibração (etapa 1) | Têm um valor por questão: não mudam a ordem dos candidatos de uma mesma questão numa LR por pares (Sistemas de ML) |
| Alvo estrito e rollup 2→1 no pool de nível 1 | Descida controlada 1→2, com alvo estrito entre subtemas ([Spec 005](005-ordenacao-e-especificidade.md)) | Sobre o pool de nível 1 o alvo estrito é o tolerante (Qualidade de dados; RI); Rafael quer especificidade |
| Dicionário normativo escrito à mão | Registro de normas em arquivo de dados, atualizável sem mexer em código, com ligação automática aos temas ([Spec 005](005-ordenacao-e-especificidade.md)) | Decisão de Rafael de 16/12/2026: dicionários são aceitos, um script enorme com as leis fixas no código não |
| Perfis minerados do corpus como primeira etapa | Último, opcional, com salvaguardas ([Spec 006](006-representacao-dos-temas.md)) | É o `E9` (pulado) com outro nome, e a recuperação já tem `89/92` (RI; Sistemas de ML) |
| "Porta de recall" para bi-encoder | Removida | Contraria a decisão de 15/12/2026 (RI; Comunicação) |
| `extras_ids` validado OOF | Fora do escopo; coluna continua vazia | 22 linhas com extra de outro ramo; a regra de acerto avalia o tema publicado (Qualidade de dados) |
| "Ganho grande" sem número; efeito pequeno = descarte | Regra de entrada numérica fixada a priori, α dividido entre as comparações das três specs, "inconclusivo" separado de "descartado" | Critério circular (Comunicação; Estatística); Rafael escolheu "inconclusivo" |
| Uma spec com sete etapas na ordem da arquitetura | Três specs, começando pelo diagnóstico | A perda está dentro do pool (Sistemas de ML); Rafael escolheu dividir |
| Pergunta sobre o `previsao.txt` | Removida: continua escrito à mão | Já decidido em 16/12/2026 (Comunicação) |

## Objetivo

Medir onde o `E12` erra, calibrar a `confianca` fora da amostra e completar a regra de decisão (trava de títulos duplicados, `fora` com evidência), para aumentar a cobertura a 95% de precisão ou deixar medido que não aumenta. Esta spec também fixa o **protocolo comum** (requisitos 2–8) que as Specs 005 e 006 seguem, e entrega as tabelas que Rafael usa para escrever o `previsao.txt`.

## Fora do escopo

- LLM, cross-encoders e "porta de recall" densa nesta spec. Embeddings como atributo foram liberados por Rafael em 16/12/2026 e são testados nas etapas 3 e 4 da [Spec 006](006-representacao-dos-temas.md) (`E25`, `E26`); nenhuma etapa desta spec os usa.
- Ordenação, normas citadas e descida ao nível 2: [Spec 005](005-ordenacao-e-especificidade.md). Representação dos temas: [Spec 006](006-representacao-dos-temas.md).
- Preencher `extras_ids`: base pequena (22 linhas com extra de outro ramo) e a regra de acerto do [`LEIA-ME.md`](../../data/raw/LEIA-ME.md) avalia o tema publicado. A coluna continua vazia.
- Isotonic, modelos de árvore, one-hot de metadados e `assunto_origem` como atributo (`E13`, descartado pela deriva entre coortes).
- Gerar o `previsao.txt` por código: continua escrito à mão (decisão de 16/12/2026).
- Rotular questões recentes (sugestão do Claude ainda em aberto em [`decisoes.md`](../decisoes.md)).
- Mudar a regra de pontuação ou os formatos do [`LEIA-ME.md`](../../data/raw/LEIA-ME.md).

## Requisitos

Os requisitos 2 a 8 são o **protocolo comum** das Specs 004, 005 e 006.

1. **Sem LLM e sem dependências novas no caminho de classificação.** Só as bibliotecas já em `pyproject.toml`. Exceção (v3, 16/12/2026, embeddings liberados por Rafael): a [Spec 006](006-representacao-dos-temas.md) pode acrescentar um pacote de embeddings fixado por versão, usado **apenas** no comando que gera as matrizes versionadas de `references/embeddings/`; `make publicacao` lê as matrizes e continua sem a dependência e sem chamar modelo.
2. **Toda medida com rótulo é fora da amostra.** LOO agrupado por `question_id`; o que for escolhido nos rótulos (τ, parâmetros de calibração) é medido em LOO aninhado com as funções de `evaluation.py` (`nested_selective_eval`, `binomial_cis`). Calibração de Platt é **duplamente aninhada**: em cada dobra externa, um LOO interno nas 99 de treino gera os escores fora da amostra em que o Platt é ajustado, e a questão externa recebe o Platt da sua dobra.
3. **Regra de entrada fixada a priori.** Cada etapa com componente novo declara, antes de rodar, um **desfecho primário** e a regra numérica de entrada:
   - componentes de ordenação: acertos no 1º colocado (regra da árvore, LOO), teste de sinal pareado contra o campeão vigente;
   - calibração: log-loss de P(acerto) fora da amostra por questão, Wilcoxon pareado contra a probabilidade bruta do campeão;
   - α = `0,05` dividido igualmente entre as **7 comparações primárias das três specs** (`E16` nesta; `E20` e `E21` na Spec 005; `E22`, `E23`, `E25` e `E26` na Spec 006 — as duas últimas desde a v3 de 16/12/2026): `p < 0,05/7 ≈ 0,0071` em cada uma. O notebook tabela, antes de cada etapa, o ganho mínimo detectável nesse α.
   Guardrails sem parâmetro e decisões de especificidade não têm teste de superioridade: seguem a regra própria da etapa.
4. **O campeão vence o empate.** Componente que não cumpre a regra não entra. O registro diz **"inconclusivo"** quando o intervalo do ganho ainda inclui ganhos relevantes e **"descartado"** só quando o exclui (decisão de Rafael de 16/12/2026).
5. **Intervalos honestos.** τ é o menor limiar com precisão pontual OOF ≥ 95% (`TARGET_PRECISION` de `train.py`, como hoje); cada precisão seletiva sai com Wilson e Clopper–Pearson; nenhuma alegação de limite inferior ≥ 95% (exigiria ≥ 73 publicadas sem erro).
6. **Viés de seleção declarado.** A escolha de quais componentes entram não é aninhada no LOO externo. Se algum entrar, a precisão do pipeline final é otimista por um valor desconhecido; o `22/23` do `E12` continua como a última estimativa limpa, e as tabelas do `previsao.txt` dizem qual estimativa cada número usa.
7. **Coorte.** Toda conclusão com rótulo vale para o banco próprio (`Q0002`–`Q0356`). Cada etapa que muda escores repete o diagnóstico sem rótulos entre `Q0001–Q0359` e `Q0360–Q0659` (KS dos escores e das margens, fração abaixo do p10 do banco, como na Spec 001).
8. **Autodocumentado.** Cada valor fixado vem com o método que o produziu e se foi fixado a priori, derivado sem rótulos ou ajustado nos rótulos. Cada afirmação numérica da spec e do notebook é conferida por célula com `assert`; cada etapa termina numa conclusão automática escrita a partir da própria tabela.
9. **Notebook primeiro, sobre a estrutura da Spec 003.** Uma etapa por vez; o notebook importa só o que está em `desafio_vde/`; o agente confere que ele roda descartando a saída e não lê nem relata números antes de Rafael. A partir da etapa 1, cada componente é escrito como `Model` registrado e comparado com `make comparar` contra `e12-reranker`.
10. **Regeneração preservada.** `make publicacao` continua sem modelo de linguagem; troca do classificador de produção só com aprovação de Rafael, com hash do `publicacao.csv` antes e depois conferido no notebook.
11. **Atribuição.** Propostas de agente nunca em primeira pessoa; as escolhas de Rafael ficam registradas na seção `Resultados` desta spec.

## Plano

Os nomes de experimentos seguem a numeração da Spec 001 (`E16` em diante, compartilhada com as Specs 005 e 006). Os nomes de funções são indicativos.

### Etapa 0 — diagnóstico (sem componente novo; pode rodar antes da Spec 003)

- **Funil e erros do `E12`:** a partir das probabilidades LOO do `E12` (as de `fit_reranker`, já reproduzidas na Spec 003), posição do primeiro candidato certo (1º, 2º–5º, 6º–15º, fora do pool) e tipo de cada erro no 1º colocado: outro tema da mesma disciplina, outra disciplina, tema com título duplicado. Quantos erros têm `p_top1 ≥ 0,8836` (custam precisão) e quantos ficam abaixo (custam só cobertura).
- **Tetos por spec:** ganho máximo alcançável mudando os escores que o reordenador vê (acertos nas posições 2–15: Specs 005 e 006) e só pela recuperação (os 3 fora do pool: Spec 006), comparado com o ganho mínimo detectável do requisito 3. A conclusão automática diz qual teto fica acima do detectável; Rafael decide se as etapas de ordenação da Spec 005 e a Spec 006 seguem.
- **Teto da descida ao nível 2** (para a Spec 005): entre os acertos de nível 1, quantos têm o central ou extra no próprio tema (qualquer filho conta como certo) e quantos têm o central num subtema (descer pode errar por irmão); quantos temas de nível 1 têm filhos ativos.
- **Conferências:** os números do Contexto (tabela de fatos, dedução sobre a regra da árvore, limites de Wilson e do teste de sinal) recalculados com `assert`.

### Etapa 1 — `E16`, calibração da `confianca`

Platt (regressão logística sem penalidade) de P(acerto pela regra da árvore | top-1) sobre o escore do `E12` e **no máximo 2 atributos por questão**, escolhidos a priori entre: `gap_top1_top2` (diferença de probabilidade entre os dois primeiros), entropia do top-5 e concordância do 1º colocado entre BM25 `word` e `char_wb`. O limite de 3 coeficientes mais o intercepto vem de N = 100 com ~42 erros no LOO (34 de tema e as 8 `fora`): cerca de 14 eventos por coeficiente. Duplamente aninhado (requisito 2). Desfecho primário: log-loss OOF (requisito 3); secundários: curva de confiabilidade e cobertura no LOO aninhado a 95% com Wilson e Clopper–Pearson. Conferência sem rótulos: distribuição da probabilidade do modelo final nas 559 contra a das probabilidades LOO nas 100 (deve ser parecida; se não for, o limiar calibrado no LOO não vale na produção).

### Etapa 2 — `E17`, trava de títulos duplicados

Se o 1º colocado pertence a um dos 9 pares de títulos idênticos entre disciplinas → `revisar`, `motivo="titulo_duplicado_entre_disciplinas"`. Zero parâmetros. A mesma tabela mede a variante que só bloqueia quando `disciplina_origem` não confirma a disciplina do tema. Tabela: quantas das 100 e das 559 disparam, quantas delas eram publicadas e quantas dessas acertavam no LOO. Entra ou não por decisão de Rafael sobre essa tabela.

### Etapa 3 — `E18`, regra de `fora`

O padrão é manter `0` `fora` automáticos. Uma regra só é proposta se, fora da amostra, gerar **`0/92` falsos `fora`** e capturar pelo menos 1 das 8; é declarada heurística, sem estimativa de taxa. Limítrofes vão para `revisar` com `motivo="possivel_fora_da_taxonomia"`.

### Etapa 4 — tabelas para o `previsao.txt`

- Precisão: a do LOO aninhado do pipeline escolhido, com Wilson e Clopper–Pearson, e a média de `confianca` nas publicadas, com a diferença explicada. Se algum componente entrou, a tabela diz também o `22/23` do `E12` e o viés de seleção do requisito 6.
- Cobertura: fração realizada nas 559 (exata), por coorte, com Wilson.
- Quais números do `previsao.txt` atual (`0,95` e `0,17`) mudam e por quê. Rafael escreve o texto. As Specs 005 e 006 refazem estas tabelas se mudarem o classificador de produção.
- Tempo de `make publicacao` e de um re-treino.

## Tarefas

Uma etapa por vez. Spec aprovada por Rafael em 16/12/2026; ele indica se passa de uma etapa para a próxima.

- [x] Etapa 0: funil e erros do `E12`, tetos por spec contra o ganho mínimo detectável, teto da descida ao nível 2, conferência dos números do Contexto. Não depende das etapas 2–3 da Spec 003.
  - 16/12/2026: Rafael aprovou a spec. Etapa escrita no notebook (seções 0 a 8); o notebook roda sem erros descartando a saída.
  - 16/12/2026: **aprovada por Rafael** depois de rodar o notebook ([resultados](#etapa-0-16122026)). Não há código novo a promover: o código de `E12` copiado da Spec 003 vai para o pacote na etapa 2 daquela spec. A decisão sobre os portões (etapas 2–3 da Spec 005 e a Spec 006) fica para quando Rafael decidir sobre essas specs.
- [x] (Espera as etapas 2–3 da [Spec 003](003-estrutura-multimodelos.md) — concluída em 16/12/2026; cópias locais de `E12` removidas do notebook.)
- [x] Etapa 1: `E16`, Platt duplamente aninhado com até 2 atributos por questão; log-loss pareado; curva de confiabilidade; conferência sem rótulos produção × LOO.
  - 16/12/2026 (Antigravity / Gemini, confirmada por Rafael em 16/12/2026): executada no notebook (seções 9–14). **`E16` não entra (`inconclusivo`)**: log-loss `0,5813` vs `0,5786` de `e12-reranker` (`Δ = +0,0027`, IC 95% `[-0,0478, +0,0495]`, Wilcoxon exato `p = 0,0116` na direção desfavorável); cobertura aninhada a 95% cai para `19/20` (`1` erro `fora`) vs `22/23` (`0` `fora`). Probabilidade bruta de `e12-reranker` mantida ([resultados](#etapa-1--e16-16122026)).
- [x] Etapa 2: `E17`, trava dos 9 pares de títulos duplicados; tabela de efeitos.
  - 16/12/2026 (Antigravity / Gemini, confirmada por Rafael em 16/12/2026): executada no notebook (seções 15–16). **`E17` entra na variante `unconfirmed-strict`** (`e17-dup-title`): `0/5` acertos (`0%` precisão) nos disparos do LOO, LOO aninhado a 95% preservado em `22/23 (95,7%)`, e nas 559 avaliadas intercepta exatamente as 2 publicações ambíguas não confirmadas (`Q0203` e `Q0578`, ambas `Lavagem de Dinheiro (Penal)` com gêmeo em `Legislação Especial`), mantendo `Q0019` (`Processo Penal` confirmada) publicada ([resultados](#etapa-2--e17-16122026)).
- [x] Etapa 3: `E18`, regra de `fora` só com `0/92` falsos `fora` fora da amostra; senão `0` automáticos mantidos.
  - 16/12/2026 (Antigravity / Gemini, confirmada por Rafael em 16/12/2026): executada no notebook (seção 17). **Mantidos `0` `fora` automáticos**: maior AUROC `0,5788` (`e12_p_top1`), `0/8` `fora` publicadas no LOO; a única combinação que passa `0/92` (`e4_tfidf_max < 0,0950`, `1/8`, AUROC `0,5353`) depende do fator arbitrário `0,90`, tem mediana de `fora` maior que a de válidas e dispara em apenas `1/559` (`Q0403`, já em `revisar`) ([resultados](#etapa-3--e18-16122026)).
- [x] Etapa 4: tabelas do `previsao.txt`, por coorte, com o viés de seleção declarado.
  - 16/12/2026 (Antigravity / Gemini, confirmada por Rafael em 16/12/2026): executada no notebook (seções 18–19). Precisão aninhada `22/23 (95,7%)` (Wilson `[79,0%, 99,2%]`, Clopper–Pearson `[78,1%, 99,9%]`), cobertura exata nas 559 `92/559 (16,5%)` (banco `40/259 = 15,4%`, recentes `52/300 = 17,3%`, Fisher `p = 0,5692`, Wilson `[13,6%, 19,8%]`), tempos e hashes conferidos. `previsao.txt` não alterado por código (redação manual de Rafael) ([resultados](#etapa-4--tabelas-para-o-previsaotxt-promoção-e-hashes-16122026)).
- [x] Ao fim: promover o aprovado para `desafio_vde/` (hash do `publicacao.csv` em cada troca de classificador), atualizar "State of the code" no `AGENTS.md` e registrar as escolhas na seção `Resultados` desta spec.
  - 16/12/2026: `E17DupTitleReranker` (`e17-dup-title`) promovido para `desafio_vde/modeling/models.py` e registrado em `registry.py` como `DEFAULT_MODEL` (mantendo `e12-reranker` como `DEFAULT_REFERENCE`), confirmado por Rafael em 16/12/2026; `make lint`, `make publicacao` e `make comparar` passaram; hashes de `publicacao.csv` conferidos no notebook; `AGENTS.md` atualizado.

## Critérios de conclusão

- A etapa 0 está registrada, com os tetos e a escolha de Rafael sobre as etapas de ordenação da Spec 005 e a Spec 006.
- `E16` tem o desfecho primário, o p-valor contra o α do requisito 3 e o rótulo "entrou", "inconclusivo" ou "descartado"; `confianca` vem de calibração fora da amostra, ou o registro diz com o número por que a probabilidade bruta do `E12` foi mantida.
- `E17` e `E18` têm a tabela de efeitos e a decisão de Rafael; `fora` só com `0/92` falsos `fora`, senão `0` automáticos com motivos.
- As tabelas da etapa 4 dão precisão (Wilson e Clopper–Pearson) e cobertura por coorte, e dizem qual estimativa cada número usa.
- `make publicacao` regenera o `publicacao.csv` sem modelo de linguagem, com hash antes e depois de cada troca.
- `AGENTS.md` atualizado e as escolhas de Rafael registradas na seção `Resultados` desta spec.

## Perguntas em aberto

As cinco perguntas da v2 foram decididas por Rafael em 16/12/2026 ([registro](../sugestoes-aceitas.md)):

- ~~**Esperar as etapas 2–3 da Spec 003?**~~ **Sim**, como sugeriu o especialista de Sistemas de ML; a etapa 0 roda antes.
- ~~**Uma spec ou três?**~~ **Três** (sugestão do especialista de Sistemas de ML), numeradas 004, 005 e 006.
- ~~**Normas citadas: mapa derivado por código ou nada?**~~ **Dicionários de normas são aceitos, mas não como um script enorme com as leis fixas no código:** um registro em arquivo de dados, fácil de atualizar quando a lei muda ou chegam questões de outros temas. Desenho na [Spec 005](005-ordenacao-e-especificidade.md).
- ~~**Efeito pequeno: "inconclusivo" ou "descartado"?**~~ **"Inconclusivo"** quando o intervalo ainda inclui ganhos relevantes (sugestão do especialista de Estatística).
- ~~**Especificidade: o nível 2 vale algo fora da métrica?**~~ **Sim:** a descida controlada ao nível 2 entra na [Spec 005](005-ordenacao-e-especificidade.md), com o custo em precisão medido.

Nenhuma pergunta nova.

## Resultados

### Etapa 0 (16/12/2026)

Rafael rodou o notebook e aprovou a etapa. As 61 afirmações conferidas passaram (30 fatos do Contexto, 2 da regra de pontuação, 8 limites estatísticos, 15 do funil do `E12` e 6 constantes): o Contexto desta spec vale como está. As duas consequências da regra de pontuação valem em todas as combinações: em 24.104 (questão × subtema), nenhum subtema conta como certo com o pai errado, e em 345 o pai está certo e o filho não; em 10.028 (questão × tema de nível 1), o alvo tolerante e o estrito elevado coincidem sempre.

**Posição do primeiro candidato certo no `E12` (LOO, 92 questões com tema):**

| 1º | 2º–5º | 6º–15º | Fora do pool |
| --- | --- | --- | --- |
| `58` | `28` | `3` | `3` |

**Erros no 1º colocado e custo** (com o limiar de produção `0,8836` sobre a confiança LOO; descritivo):

| Tipo | Custa precisão (seria publicada) | Custa cobertura | Total |
| --- | --- | --- | --- |
| Outro tema da mesma disciplina | `1` | `23` | `24` |
| Outra disciplina | `0` | `8` | `8` |
| Gêmeo de título duplicado | `0` | `2` | `2` |
| `fora` da taxonomia | `0` | `8` | `8` |

Com esse limiar, 23 questões seriam publicadas, 22 certas; **36 acertos no 1º colocado ficam abaixo do limiar**. Quase todos os erros (41 de 42) já custam só cobertura.

**Tetos contra o ganho mínimo detectável** (melhor caso, só vitórias, `p < 0,01`: 8 vitórias):

| Rota | Teto | Pode cumprir a regra de entrada? |
| --- | --- | --- |
| Mudar os escores do reordenador (etapas 2–3 da Spec 005; Spec 006 como atributos) | `31` (`28` em 2º–5º) | Sim, no melhor caso. Com 15 pares discordantes, precisa de `13–2` (ganho líquido de `+11`) |
| Só a recuperação (Spec 006) | `3` | Não |

**Teto da descida ao nível 2** (58 acertos no 1º colocado; 51 dos 109 temas de nível 1 têm subtemas ativos):

| Grupo | Seria publicada | Não seria | Total |
| --- | --- | --- | --- |
| Descida livre (o tema é central ou extra) | `14` | `20` | `34` |
| Descida com risco de irmão | `7` | `14` | `21` |
| Sem filhos ativos | `1` | `2` | `3` |

LOO aninhado do `E12` (reproduzido): alvo 95% `22/23 = 95,7%` (Wilson `[79,0%, 99,2%]`); alvo 90% `22/25 = 88,0%`; alvo 85% `26/32 = 81,2%`.

**Leitura do Claude (agente), apresentada a Rafael antes da aprovação; não é decisão sobre as próximas etapas:**

- A maior alavanca de cobertura é a confiança: 36 acertos ficam abaixo do limiar, contra 31 erros com o tema certo no pool. É o alvo do `E16`, que só ajuda se separar esses acertos dos 41 erros abaixo do limiar.
- `E17` tem pouco a ganhar nas rotuladas (2 erros de gêmeo, nenhum publicado; o guardrail de conflito de `disciplina_origem` provavelmente já os segura). `E18` não tem precisão em jogo: nenhuma das 8 `fora` seria publicada.
- Os erros de ordenação são quase todos próximos (28 em 2º–5º) e dentro da mesma disciplina (24), o perfil em que atributos que distinguem temas de uma mesma disciplina, como normas citadas, podem ajudar.
- A Spec 006 não passa só pela recuperação; só vale se mudar os escores que o reordenador vê.
- O `E24` teria 21 questões para treinar a pontuação entre irmãos; das 22 acertadas que seriam publicadas, 14 descem sem risco pela regra da árvore e 7 com risco.
- Aviso de ambiente: o scikit-learn instalado avisa que o parâmetro `C` de `LogisticRegression`, usado em `train.py`, será removido na versão 1.14.

### Etapa 1 — `E16` (16/12/2026)

Executada pelo **Antigravity (Gemini)** em 16/12/2026 com autorização explícita de Rafael para rodar o notebook (`seções 9–14`), salvar os resultados e aplicar as recomendações do agente até a revisão final.

**Modelo primário declarado *a priori* (`e16-platt`):** Platt sem penalidade (`LogisticRegression(alpha=0.0, max_iter=1000)` sobre atributos padronizados por dobra), duplamente aninhado (requisito 2), sobre `("logit_p_top1", "gap_top1_top2", "bm25_agree")` (3 coeficientes + intercepto, ~14 eventos por coeficiente). Todas as 19 conferências de código, equivalência do cache de LOO interno, zero vazamento e invariância de ranqueamento/guardrails passaram.

**Ganho mínimo detectável (Wilcoxon pareado, N = 100, α = `0,01`):** 80% de poder exige $|\Delta|/\sigma \ge 0,350$ (soma de postos $\ge 64,8\%$ do total; com o desvio-padrão observado $\sigma_\Delta = 0,2509$, equivale a ~`0,088` nats).

**Desfecho primário e secundários (`e16-platt` vs. `e12-reranker`):**

| Métrica | `e12-reranker` | `e16-platt` | Diferença / teste |
| --- | --- | --- | --- |
| Log-loss OOF (N = 100) | `0,5786` | `0,5813` | `Δ = +0,0027`, IC 95% `[-0,0478, +0,0495]`; melhorou `32`, piorou `68`; Wilcoxon exato `p = 0,0116` (direção desfavorável) |
| Brier score OOF | `0,2012` | `0,2029` | `+0,0017` |
| Calibração LOO (viés médio; ECE 5 faixas) | `+0,0037`; `0,0808` (`5/5` no IC Wilson; quintil superior prevê `96,0%` e acerta `95,0%`) | `+0,0011`; `0,0353` (`5/5` no IC Wilson; quintil superior prevê `91,6%` e acerta `90,0%`) | — |
| LOO aninhado (alvo 95%) | `22/23 = 95,7%` (`0` `fora`; Wilson `[79,0%, 99,2%]`, CP `[78,1%, 99,9%]`) | `19/20 = 95,0%` (`1` `fora`; Wilson `[76,4%, 99,1%]`, CP `[75,1%, 99,9%]`) | `-3` publicadas, `+1` erro `fora` |
| Projeção nas 559 avaliadas | `94/559 (16,8%)` (`15,8%` banco vs `17,7%` recentes; Fisher `p = 0,5731`) | `67/559 (12,0%)` (`10,0%` banco vs `13,7%` recentes; Fisher `p = 0,1947`) | `-27` publicadas |
| Produção (559) × LOO (100) | KS = `0,1289` (`p = 0,1079`) | KS = `0,1279` (`p = 0,1131`) | Estável entre coortes (`E16` banco × recentes: KS = `0,0488`, `p = 0,8072`) |

**Grade diagnóstica (7 subconjuntos de 0, 1 e 2 atributos extras; secundária, não altera o teste primário):** apenas `platt-only` (1 atributo, transformação monótona) reduziu o log-loss médio (`0,5721`, `Δ = -0,0065`, `p = 0,0469 > 0,01`, mantendo o LOO aninhado idêntico em `22/23 = 95,7%`). Todos os 6 modelos com 1 ou 2 atributos extras pioraram o log-loss (`0,5795`–`0,5946`) e reduziram a cobertura aninhada a 95% (`17`–`21/100`). `0/7` variantes atingiram melhora com `p < 0,01`.

**Situação e decisão (recomendação do Antigravity / Gemini, confirmada por Rafael em 16/12/2026):** **`E16` não entra (`inconclusivo`)** — não cumpre a regra do requisito 3 (`Δ > 0`, `p = 0,0116`), mas o IC 95% ainda inclui reduções de `0,02` nats (requisito 4). Mantida a probabilidade bruta de `e12-reranker`, que já está calibrada no topo (`96,0%` vs `95,0%`).

### Etapa 2 — `E17` (16/12/2026)

Executada pelo **Antigravity (Gemini)** em 16/12/2026 no notebook (`seções 15–16`). Os 9 pares de títulos duplicados (18 temas de nível 1) dividem-se em **7 pares `Penal ↔ Direito Penal - Legislação Especial`** e **2 pares envolvendo `Processo Penal`** (`Ação Penal` e `Lei de Execução Penal`).

| Variante (`E17`, zero parâmetros) | Disparam LOO (100) | Acertos / Erros nos disparos LOO | Interceptam pub. LOO | Disparam 559 | Interceptam pub. 559 (banco / recentes) | LOO aninhado (95%) | LOO aninhado (85%) | Pub. 559 final |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `e17-dup-always` | `7` (`5` novos) | `0 / 7` (`0%`) | `0` | `55` (`45` novos) | `3` (`2` / `1`) | `22/23 (95,7%)` | `29/35 (82,9%)` | `91/559 (16,3%)` |
| `e17-dup-unconfirmed-strict` | `5` (`3` novos) | `0 / 5` (`0%`) | `0` | `29` (`19` novos) | `2` (`1` / `1`) | `22/23 (95,7%)` | `29/35 (82,9%)` | `92/559 (16,5%)` |
| `e17-dup-unconfirmed-exact` | `5` (`3` novos) | `0 / 5` (`0%`) | `0` | `28` (`18` novos) | `2` (`1` / `1`) | `22/23 (95,7%)` | `29/35 (82,9%)` | `92/559 (16,5%)` |

As 2 questões avaliadas interceptadas por `e17-dup-unconfirmed-strict` são `Q0203` (`disciplina_origem = "Direito Penal - Legislação Especial"`, prevista como `6723: Lavagem de Dinheiro (Penal)` a `0,9627`) e `Q0578` (`disciplina_origem = "Direito Penal"`, prevista como `6723: Lavagem de Dinheiro (Penal)` a `0,9306`), ambas com gêmeo `4702` em `Direito Penal - Legislação Especial`. Já `e17-dup-always` bloquearia também `Q0019` (`disciplina_origem = "Processo Penal"` → `5466: Ação Penal (Processo Penal)` a `0,9525`), caso em que `disciplina_origem` exclui o gêmeo `5063 (Penal)`.

**Decisão (recomendação do Antigravity / Gemini, confirmada por Rafael em 16/12/2026):** **adotar `e17-dup-unconfirmed-strict`** (zero parâmetros, usa apenas `temas.csv` e `IN_TREE_DISCIPLINE_MAP`), promovida em `desafio_vde/modeling/models.py` como `E17DupTitleReranker` (`e17-dup-title`) e registrada em `registry.py` como `DEFAULT_MODEL`, mantendo `e12-reranker` como `DEFAULT_REFERENCE`.

### Etapa 3 — `E18` (16/12/2026)

Executada pelo **Antigravity (Gemini)** em 16/12/2026 no notebook (`seção 17`). Foram avaliadas 15 combinações (5 sinais × 3 regras LOO: `abaixo_min_treino`, `margem_90pct_min` e `conflito_e_abaixo_min`) contra o portão `0/92` falsos `fora` e `≥ 1/8` capturadas:

- Maior AUROC para separar `fora`: **`0,5788`** (`e12_p_top1`); nos sinais lexicais brutos: `bm25_ch_max` `0,5516`, `e4_tfidf_max` `0,5353`, `e8_rrf_max` `0,5068`, `bm25_w12_max` `0,4742`.
- Todas as `8/8` `fora` da folha-verdade já ficam em `revisar` no LOO (`0/8` publicadas).
- Apenas `1/15` combinações cumpriu `0/92` e `≥ 1/8` (`e4_tfidf_max` + `margem_90pct_min`: `1/8` capturada, `Q0002`, `0/92` falsos `fora`), mas depende do fator arbitrário `0,90` cair na fresta de `0,012` entre `0,0934` e `0,1055` (`AUROC = 0,5353`, mediana de `fora` `0,2358` > mediana de válidas `0,2290`; sem `0,90`, gera `1/92` falso `fora`) e dispara em apenas **`1/559`** avaliadas (`Q0403`, que já vai para `revisar` com confiança `0,20`).
- Nas 18 questões com `disciplina_origem` vazia ou fora da árvore (já em `revisar`), as `2` presentes na folha-verdade (`Direito Civil - Legislação Especial`) são na verdade questões **válidas dentro da taxonomia** (`0/2` `fora`).

**Decisão (recomendação do Antigravity / Gemini, confirmada por Rafael em 16/12/2026):** **não entra**; mantidos **`0` `fora` automáticos** (o padrão da spec).

### Etapa 4 — tabelas para o `previsao.txt`, promoção e hashes (16/12/2026)

Executada pelo **Antigravity (Gemini)** em 16/12/2026 no notebook (`seções 18–19`).

- **Hashes de `publicacao.csv` (conferidos por `assert` no notebook, requisito 10):**
  - Antes (`e12-reranker`, `94/559`): `86e3d4743820d33c2689cb3ff23bf4c51cfd72a6d82d079d657091e8dc08e013`
  - Depois (`e17-dup-title`, `92/559`): `22cefd814389cd23742b75952b10371581a02b87029b9c68bacef6fb51ca0402`
  - Diferença em `publicacao.csv`: `22` linhas alteradas (`2` de `publicar` → `revisar`: `Q0203` e `Q0578`; `20` já em `revisar` cujo `motivo` passou para `titulo_duplicado_entre_disciplinas`).
- **Precisão (LOO aninhado, alvo 95%):**
  - Pipeline escolhido (`e17-dup-title`): **`22/23 = 95,7%`**, Wilson `[79,0%, 99,2%]`, Clopper–Pearson `[78,1%, 99,9%]`. Viés de seleção declarado (requisito 6): a seleção de `E17` entre variantes não é aninhada no LOO externo, embora `E17` tenha 0 parâmetros e não altere nenhuma das 23 publicadas do LOO; a estimativa limpa de referência continua sendo o `22/23` do `E12`.
  - Média de `confianca` nas publicadas: **`95,1%`** no LOO (`n = 23`, diferença `-0,6 pp` vs. LOO aninhado) e **`95,2%`** nas 559 avaliadas (`n = 92`: `95,2%` banco e `95,2%` recentes; diferença `-0,5 pp`).
- **Cobertura realizada nas 559 avaliadas (exata, por coorte, Wilson 95%):**
  - Total: **`92/559 = 16,5%`**, Wilson `[13,6%, 19,8%]` (antes: `94/559 = 16,8%`, Wilson `[13,9%, 20,1%]`).
  - Banco próprio (`Q0001–Q0359`): **`40/259 = 15,4%`**, Wilson `[11,6%, 20,3%]`.
  - Concursos recentes (`Q0360–Q0659`): **`52/300 = 17,3%`**, Wilson `[13,5%, 22,0%]` (Fisher banco × recentes: `p = 0,5692`).
- **O que muda no `previsao.txt` (não editado por código; Rafael escreve o texto):**
  - `precisao_prevista`: mantém **`0.95`**.
  - `precisao_intervalo`: mantém **`0.78-0.99`**.
  - `cobertura_prevista`: ajusta de `0.17` para **`0.16`** (`92/559 = 16,5%`, se Rafael aprovar `e17-dup-title`).
  - `cobertura_intervalo`: mantém **`0.14-0.20`** (Wilson `[13,6%, 19,8%]`).
- **Tempos medidos (sem modelo de linguagem):**
  - Regeneração (`make publicacao` / `run_predict`, `e17-dup-title`): **`0,78 s`** com cache quente (`1,57 s` sem cache).
  - Re-treino (`train_report`, `e17-dup-title`): **`0,78 s`** com cache quente (`1,56 s` sem cache).
  - `make comparar` (4 modelos registrados: `e12-reranker`, `tfidf-baseline`, `e8-rrf-e1a`, `e17-dup-title`): **`10,9 s`**; `make lint` passou sem avisos.

### Escolhas de Rafael (16/12/2026)

- **16/12/2026:** confirmou a não entrada de `E16` (`e16-platt`, `inconclusivo`, recomendação do Antigravity / Gemini), mantendo a probabilidade bruta de `e12-reranker`.
- **16/12/2026:** confirmou a adoção e promoção de `E17` na variante `unconfirmed-strict` (`E17DupTitleReranker` / `e17-dup-title`, recomendação do Antigravity / Gemini) como `DEFAULT_MODEL` em `desafio_vde/` (`DEFAULT_REFERENCE` mantido como `e12-reranker`) e o ajuste consequente de `cobertura_prevista` (`0.17` → `0.16`) para o `previsao.txt`.
- **16/12/2026:** confirmou a não entrada de `E18` (recomendação do Antigravity / Gemini), mantendo `0` `fora` automáticos.
