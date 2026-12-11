# Spec 002: limpeza de texto e artefatos sobre as linhas de base

| Campo | Valor |
| --- | --- |
| Status | Em andamento (etapa 1 aprovada na variação L5b; etapa 2 aguarda Rafael) |
| Criada em | 10/12/2026 |
| Origem | Pedido de Rafael Albuquerque, a partir dos artefatos documentados em `notebooks/0.01-ra-eda-text-quality.ipynb` |
| Notebook | [`notebooks/1.1-ra-spec002-limpeza-texto.ipynb`](../../notebooks/1.1-ra-spec002-limpeza-texto.ipynb) |
| Relacionada a | Auditoria de texto (`notebooks/0.01-ra-eda-text-quality.ipynb`); linhas de base em [`decisoes.md`](../decisoes.md#linhas-de-base-medidas); [`001-modelos-simples.md`](001-modelos-simples.md) |

## Contexto

A auditoria de qualidade de texto (`0.01-ra-eda-text-quality.ipynb`) levantou evidências concretas de artefatos em `data/raw/questoes.jsonl` e `data/raw/temas.csv` que hoje entram sem tratamento nas linhas de base de `scripts/baselines.py`:

- **Vazamento de HTML/XML/CSS do MS Word:** a regex atual `<[^>]+>` em `desafio_vde.features.question_text` remove tags, mas deixa passar ~2,1 KB de CSS/XML do Word nas alternativas de `Q0099` (que está na `folha_verdade.csv`).
- **Escapes literais `\n` e `\t` em `alternativas`:** 106 questões (100% em `Q0001–Q0359`) têm sequências literais de barra invertida (`\n` em 105 questões, `\t` em `Q0240`), corrompendo 1.000 tokens quando a pontuação é removida (`Ministério\nPúblico` → `ministerio npublico`, `15\tdias` → `15 tdias`).
- **Artefatos de PDF/OCR:** hífen mole (`as\xad segurado` em `Q0030`), palavras coladas (`noCódigo` em `Q0163`), hífen omitido (`deparouse` em `Q0166`), marca d'água corrompida por OCR (`EM oossstomnioconcunsos come` em `Q0078`) e trocas de caracteres (`julzo`, `infãncia`, `cárro`, `GÜnter`).
- **Typos e prefixos numéricos em `temas.csv`:** 10 títulos ativos com erros ortográficos/espaçamento/crase (`Crimonológicas`, `Legitimidoras`, `Estaturo de Idoso`, `Falso Testemunha`, `Crimescontra`, `Contra à Paz Pública`, `Comeptência`, `Caractéristas`, `Testemunhavel`) e 2 títulos com número solto no início (`12 Disposições...`, `2 Oferecimento...`).

Além disso, a auditoria mostrou que `temas.csv` tem 20 descrições em prosa real (além de 335 boilerplates automáticos e 20 `NaN`), que `Q0641` depende de `<img>` e que 8 questões têm enunciado puramente genérico (`"Assinale a alternativa correta."`).

## Objetivo

Medir, de forma isolada (ablação) e acumulada, quanto a limpeza determinística desses artefatos — sem alterar o algoritmo das linhas de base nem ajustar parâmetros sobre os 92 rótulos — melhora as linhas de base de `scripts/baselines.py`. Depois da aprovação de Rafael, as limpezas aprovadas sobem para `desafio_vde/features.py`.

## Fora do escopo

- Mudanças de modelo ou de regra de decisão (recuo para o pai, prior de popularidade, BM25, subárvore, dicionário de leis): são tratadas na [`001-modelos-simples.md`](001-modelos-simples.md).
- Alterar `desafio_vde/` ou `scripts/baselines.py` antes que Rafael rode o notebook e aprove a etapa.
- Escolher limiares de `publicar`/`revisar`/`fora` ou preencher `previsao.txt`.

## Requisitos para todos os experimentos

1. Não chamar modelo de linguagem; todas as transformações devem ser determinísticas e reproduzíveis a partir de `data/raw/`.
2. Medir nas 92 questões rotuladas que têm tema, com `desafio_vde.scoring.is_correct`, mantendo os mesmos hiperparâmetros de `scripts/baselines.py` e reportando: `TF-IDF texto × caminho` (1º, 5 e 15 primeiros), `TF-IDF texto + assunto_origem` (1º, 5 e 15 primeiros), `1-NN` (deixando uma de fora) e `assunto_origem = título` (acertos/casamentos).
3. Comparar cada variação diretamente com a linha de base reproduzida no mesmo notebook (`L0`).
4. Derivar todas as regras **sem usar os 92 rótulos**: apenas da especificação HTML/Unicode, da ortografia padrão do português e dos artefatos brutos documentados na auditoria.
5. Escrever o código experimental no notebook da spec, importando apenas o código já aprovado em `desafio_vde/`. Só mover para `desafio_vde/features.py` depois da aprovação de Rafael.
6. Documentar no próprio notebook o motivo e a origem de cada regex, lista de tags e mapeamento, com uma célula de conferência sem rótulos que recalcula quantos textos/temas cada regra afeta.
7. O agente confere que o notebook roda sem erros descartando a saída (`--stdout > /dev/null`) e não lê nem relata os números antes de Rafael.

## Experimentos

**Nada foi reportado ainda:** a coluna "por que pode ajudar" resume a hipótese vinda da auditoria de texto, não resultado medido.

| ID | Etapa | Variação | Por que pode ajudar | Custo ou risco |
| --- | --- | --- | --- | --- |
| L0 | 1 | Linha de base exata (`question_text` e `normalize` atuais) | Referência idêntica a `scripts/baselines.py` para medir ganho real | Nenhum |
| L1 | 1 | Parser HTML seguro (`HTMLParser` ignorando `<style>`, `<script>`, `<xml>` e comentários `<!-- ... -->`) | Elimina vazamento de ~2,1 KB de CSS/XML do Word (`Q0099`), preserva separação de blocos (`<br>`, `<p>`) sem quebrar tags inline (`5<sup>o</sup>`) e desescapa entidades em todos os campos | Baixo; stdlib pura |
| L2 | 1 | Desescape de `\n`, `\t`, `\r` literais antes da limpeza de pontuação | Corrige 1.000 tokens corrompidos em 106 questões de `Q0001–Q0359` (`npublico` → `publico`, `15 tdias` → `15 dias`) | Baixo; melhora principalmente o vocabulário de palavras (`1-NN`) e fronteiras de `char_wb` |
| L3 | 1 | Correção determinística de artefatos de PDF/OCR (`\xad\s*`, palavra colada `minúscula+Maiúscula`, marca d'água OCR e 5 grafias de OCR inequívocas) | Restaura palavras quebradas ou corrompidas (`assegurado`, `no Código`, `juízo`, `infância`) e remove ruído puro (`EM oossstomnioconcunsos come`) | Muito baixo; regras pontuais têm alcance restrito |
| L4 | 1 | Limpeza de títulos/caminhos de `temas.csv` (remove prefixo numérico solto e corrige os 10 typos confirmados) | Evita perda de casamento entre palavras corretas das questões e títulos com typo (`Comeptência`, `Crimescontra`, `Estaturo`, `Crimonológicas`) | Atenção: `Legitimidoras` também aparece em `assunto_origem`; se corrigido só em `temas.csv`, pode desfazer casamento literal com `assunto_origem` (medido na ablação) |
| L5 | 1 | Limpeza completa da etapa 1 (`L1 + L2 + L3 + L4`) | Mede o efeito conjunto de todas as correções de texto sobre as linhas de base | Nenhum parâmetro adicional |
| L6 | 2 | Aproveitamento da prosa real em `temas.csv.descricao` (20 temas, descartando boilerplate automático) | Acrescenta vocabulário jurídico real aos 20 temas que têm prosa | Assimetria de comprimento entre os 20 temas com prosa e os demais 351 (pode distorcer o cosseno do TF-IDF) |
| L7 | 2 | Remoção de boilerplate genérico de prova (`"Assinale a alternativa correta."`, `"Certo"`/`"Errado"`) e inspeção por campo (`enunciado` × `comando` × `alternativas`) | Reduz ruído de instrução mantendo o sinal das alternativas (crítico para `Q0641` e os 8 enunciados genéricos) | Risco de remover termos úteis se a lista de boilerplate for agressiva |

## Tarefas

Uma etapa por vez. Rafael roda o notebook, decide o que aprova e indica se passa à etapa 2.

- [x] Etapa 1: L0 (referência) e ablação + combinação de L1 a L5 sobre as linhas de base. Aprovada por Rafael em 10/12/2026 na variação L5b; o código está em `desafio_vde/features.py`.
- [ ] Etapa 2: L6 e L7 (prosa real de `descricao` e boilerplate/campos), se Rafael aprovar seguir.

## Critérios de conclusão

- Cada variação da etapa 1 foi rodada por Rafael e registrada em [Resultados](#resultados).
- As transformações aprovadas por Rafael foram movidas para `desafio_vde/features.py`, o notebook passou a importá-las, e as decisões foram registradas em [`docs/decisoes.md`](../decisoes.md).

## Perguntas em aberto

- A correção de `Legitimidoras` em `temas.csv` ajuda no texto livre mais do que atrapalha no casamento exato com `assunto_origem` (onde o mesmo typo se repete)?
- Vale incluir na etapa 2 os 20 textos de prosa real em `temas.csv.descricao`, ou a diferença de tamanho entre esses 20 temas e os outros 351 piora o TF-IDF por cosseno?

## Resultados

| ID | Data | TF-IDF texto (top1 / top5 / top15) | TF-IDF texto+assunto (top1 / top5 / top15) | 1-NN (LOO) | `assunto_origem` = título | Observação |
| --- | --- | --- | --- | --- | --- | --- |
| L0 (linha de base) | 10/12/2026 | 49/92 · 71/92 · 84/92 | 46/92 · 66/92 · 84/92 | 40/92 | 28/70 | Referência de `uv run python scripts/baselines.py` antes da limpeza; casamentos em 316/659 questões |
| L1 | 10/12/2026 | 49/92 · 71/92 · 84/92 | 46/92 · 66/92 · 84/92 | 40/92 | 28/70 | Muda o texto de 39 questões (Q0099: de 8.905 para 1.524 caracteres) |
| L2 | 10/12/2026 | 49/92 · 72/92 · 84/92 | 46/92 · 66/92 · 84/92 | 40/92 | 28/70 | Muda o texto de 106 questões |
| L3 | 10/12/2026 | 49/92 · 71/92 · 84/92 | 46/92 · 66/92 · 84/92 | 40/92 | 28/70 | Muda o texto de 6 questões |
| L4a | 10/12/2026 | 49/92 · 71/92 · 84/92 | 46/92 · 68/92 · 84/92 | 40/92 | 26/65 | Muda 12 títulos; casamentos caem para 306/659 questões |
| L4b | 10/12/2026 | 49/92 · 71/92 · 84/92 | 46/92 · 68/92 · 84/92 | 40/92 | 28/70 | Casamentos voltam a 316/659 |
| L5 | 10/12/2026 | 49/92 · 72/92 · 84/92 | 46/92 · 68/92 · 84/92 | 40/92 | 26/65 | L1 + L2 + L3 + L4a |
| **L5b** | 10/12/2026 | **49/92 · 72/92 · 84/92** | **46/92 · 68/92 · 84/92** | **40/92** | **28/70** | L1 + L2 + L3 + L4b. **Aprovada por Rafael**; é a nova linha de base de `scripts/baselines.py` |

Entre L0 e L5, só duas questões mudam de 1º colocado (Q0124 e Q0216), e as duas estão erradas antes e depois.

**Decisão (10/12/2026):** Rafael aprovou a L5b. As regras foram para `desafio_vde/features.py` (`question_text`, `clean_topic_text`, `topic_path`); o notebook passou a importá-las, com uma célula que confere que o texto do notebook e o do pacote são idênticos; `scripts/baselines.py` e o notebook da Spec 001 passaram a usar o texto limpo. `question_text(..., clean=False)` mantém o texto antigo só para reproduzir `L0`.
