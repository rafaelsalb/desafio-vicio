# Rascunho: quatro adições propostas para a Spec 008

| Campo | Valor |
| --- | --- |
| Status | Proposta do Claude, não aprovada. Rascunho à parte porque outra sessão está editando a [Spec 008](008-confianca-e-rotulos-recentes.md); Rafael decide se e onde cada item entra |
| Criado em | 17/12/2026 |
| Origem | Proposta do Claude (Claude Code) em 17/12/2026, a pedido de Rafael, depois da etapa 3 da [Spec 007](007-cobertura.md) (`E32` não entrou), da pergunta dele sobre o que poderia ter sido feito diferente na Spec 007 e do pedido de escrever as adições que a Spec 008 ainda não tem. Todos os valores, regras e números de experimento abaixo são sugestões do Claude |
| Relacionada a | [Spec 007](007-cobertura.md) (etapa 2: teste do `E31` e diagnóstico do `σ_Δ`; etapa 3: `E32`), [Spec 008](008-confianca-e-rotulos-recentes.md) (requisito 5, candidatos `C0`–`C4`; etapa 2), [Spec 004](004-calibracao-e-decisao.md) (`E16`) |

## Por que estas adições

A Spec 008 já corrige três pontos fracos da Spec 007: o desfecho do teste passa a ser a régua do case (pergunta 4), entra a variante *listwise* (`E34`) e entra uma regra de limiar menos sensível a um erro (`E35`). Faltam quatro pontos que a Spec 007 mostrou e que nenhum candidato `C0`–`C4` trata:

| O que a Spec 007 mostrou | Onde | Adição |
| --- | --- | --- |
| A confiança do `E31` é o escore por pares do 1º colocado: comprimida no topo (prevê `0,980`, acerta `0,95`), subestimada nos quintis baixos e muito confiante em alguns erros (Q0202 com `0,996`). Publicou `16/17` no LOO aninhado a 95%, contra `22/23` do campeão, apesar de `74/92` contra `58/92` no 1º colocado | Etapa 2, seções 23 e 27 | `E36`: confiança como etapa separada |
| O atributo do `E30` aparece em `9/100` rotuladas no pool, troca de sinal entre as dobras e parece causar a maior perda isolada (Δ da Q0202 cai de `4,43` para `1,07` sem ele) | Etapa 1a; etapa 2, seções 23, 25 e 27 | `E37`: regra de admissão para atributos esparsos |
| `8` das `100` rotuladas são fora da taxonomia, o sistema manda `0` para `fora`, e o único erro a mais do `E32` a 95% foi uma delas | Etapa 2, seção 27; etapa 3, seção 29 | `E38`: guardrail de fora da taxonomia |
| A porta do `E32` foi escrita sem medir antes a precisão das questões logo abaixo do τ, que era o que ela precisava publicar; o subconjunto acerta `77,6%`, longe de 95% | Etapa 3, seções 28 e 29 | `V1`: verificação da faixa abaixo do τ |

**Viés de seleção, declarado:** as três primeiras adições foram propostas depois de ver os resultados da Spec 007 nos mesmos 100 rótulos. Na Spec 008 isso é aceitável porque o teste único é feito no conjunto novo, independente da escolha (requisito 6 da Spec 008); nos 100 rótulos, os números delas continuam sendo exploração, como os de `C1`–`C4`.

## `E36` — confiança como etapa separada

**Proposta.** A ordem dos candidatos continua a do modelo (por pares ou *listwise*); a confiança do 1º colocado passa a vir de um segundo modelo, pequeno, treinado para prever o acerto do 1º colocado:

- **Atributos (no máximo `3`, fixados antes):** (i) logit da confiança do modelo de ordem; (ii) margem entre o 1º e o 2º colocado, na escala do escore do modelo; (iii) concordância do 1º colocado com a visão densa das fichas (`cos_e5_ficha`, a regra da seção 28 da Spec 007).
- **Ajuste:** regressão logística com `C = 1,0` (o mesmo do `E12`), sobre escores fora da amostra: em cada dobra externa, os escores do treino vêm de um `GroupKFold(5)` interno, como o `nested_folds` do pacote. Sem isso, a confiança aprende com escores do próprio ajuste, que são otimistas.
- **Por que pode funcionar onde o `E16` não funcionou:** uma recalibração crescente de um só atributo não muda a ordem das questões, então não muda a cobertura (Contexto da Spec 008). A margem e a concordância podem mudar a ordem. A concordância separa os acertos na Spec 007 (`77,6%` contra `39,2%` no 1º colocado), mas não bastou como porta; como atributo de confiança, ela não precisa chegar a 95% sozinha.
- **Risco:** o `E16` (Spec 004), com 3 coeficientes, piorou o log-loss. Por isso o `E36` é julgado pela régua do case (publicadas certas a 95% no LOO aninhado), não pelo log-loss, e entra só como candidato, não no lugar dos outros.

**Onde entra na Spec 008:** candidato novo no requisito 5:

| Candidato | Ordem | Confiança | Regra do limiar |
| --- | --- | --- | --- |
| `C5` | `E34` (*listwise*) | `E36` | A |

**Perguntas em aberto:** (1) a ordem do `C5` é a *listwise* (sugestão do Claude: foi a de melhor 1º colocado, `75/92`) ou a por pares? (2) acrescentar também `C6` = `E34` + `E36` com a regra B, ou um só candidato para não inflar a tabela?

## `E37` — regra de admissão para atributos esparsos

**Proposta.** Um atributo só entra no modelo se for diferente de zero no pool de pelo menos `K_MIN = 20` das `100` rotuladas. A regra olha só onde o atributo aparece, nunca o desfecho, então não é escolha pelo sinal.

- **Por que `20`** (fixado *a priori* pelo Claude, sem rótulos): é a regra prática de 10 a 20 eventos por parâmetro numa regressão logística, no topo da faixa porque o modelo já tem `13` coeficientes para `100` questões. Com menos de `20` questões, o coeficiente do atributo é estimado por um punhado delas e pode trocar de sinal entre as dobras, como aconteceu com o `E30`.
- **Consequência conhecida:** o `E30` tem `9/100` e sai. O notebook conta todos os `13` atributos antes de rodar qualquer candidato; o `E20` (norma ligada) pode sair também.
- **O que não resolve:** a Q0202 cita um artigo de crime em espécie numa questão sobre erro de tipo. A ligação do `E30` está certa (o artigo é daquele capítulo); o problema é que citar o artigo não diz do que a questão trata. Uma ligação mais estrita não corrige isso, por isso a proposta é a regra de admissão, não um `E30` novo.

**Onde entra na Spec 008:** os candidatos `C1`–`C5` usam os atributos admitidos pela regra. A sensibilidade "sem o `E30`" da Spec 007 (`74/92`, ganho `−0,0417`) dá a ordem de grandeza.

**Perguntas em aberto:** (3) `K_MIN = 20`, ou outro valor? (4) a regra substitui os `13` atributos em todos os candidatos, ou entra como variante de um deles?

## `E38` — guardrail de fora da taxonomia

**Proposta.** Uma questão vai para `revisar` (nunca para `fora` automático) quando nenhum tema se parece com ela nas duas visões: o maior cosseno denso com as fichas (`cos_e5_ficha`) e o maior BM25 contra os caminhos (`E4`) ficam abaixo do percentil `P_FORA = 10` da distribuição das `659`.

- **Por que o p10 das `659`** (fixado *a priori*, sem rótulos): os fora da taxonomia são `8%` das rotuladas; o p10 é o mesmo corte usado na conferência de coorte da Spec 001. Exigir as duas visões abaixo do corte evita mandar para `revisar` uma questão que só uma delas acha estranha.
- **Por que `revisar` e não `fora`:** o `fora` automático só valeria a pena com precisão alta, e com `8` exemplos não há como medi-la. Mandar para `revisar` só remove publicações; o ganho esperado é tirar erros do topo da ordem de confiança, que é o que trava o τ.
- **O que medir (descritivo, nos 100):** quantas das `8` fora o guardrail pega, quantos acertos ele tira das publicadas, e quantas das `559` ele retém, por coorte (Fisher, sem rótulos).

**Onde entra na Spec 008:** a Spec 008 aplica os mesmos guardrails a todos os candidatos (requisito 5). O `E38` entraria em todos, inclusive no `C0`, para a comparação continuar justa.

**Perguntas em aberto:** (5) o `E38` entra em todos os candidatos (sugestão do Claude) ou só como variante? (6) `P_FORA = 10`, ou outro percentil?

## `V1` — verificação da faixa abaixo do τ, antes de escrever uma variante

**Proposta.** Antes de propor ou rodar qualquer variante que mexa na confiança ou no limiar (porta, `E35`, `E36`), o notebook mede, no LOO agrupado de cada candidato, a precisão das `10` questões rotuladas não bloqueadas com maior confiança abaixo do τ do próprio candidato, com Wilson e Clopper–Pearson.

- **Por que `10`** (fixado *a priori*): é o `MIN_TRAIN_PUB` da regra de produção, o menor número de publicadas com que o τ é calculado.
- **Como ler:** uma variante só aumenta a cobertura a 95% sem erro a mais se publicar questões dessa faixa que estejam certas. Se a faixa acerta, digamos, `6/10`, nenhuma regra de limiar publica ali sem cair abaixo de 95%; a variante só ajuda se mudar a ordem e trouxer para cima questões que hoje estão mais abaixo.
- **O que não é:** não é teste nem regra de entrada, e não escolhe nada sozinho. É uma conta descritiva, nos mesmos rótulos, para não gastar uma etapa numa variante que não tem onde ganhar, como aconteceu com o `E32`.

**Onde entra na Spec 008:** primeira tabela da etapa 2, antes da tabela dos candidatos, com uma linha por candidato.

**Pergunta em aberto:** (7) a verificação fica descritiva (sugestão do Claude) ou vira critério para tirar um candidato da tabela antes do pré-registro?

## O que não entra nesta proposta

- Trocar as fichas (rota C, termos que não alcançam nenhuma questão, pistas como contraste): a Spec 008 já decidiu deixar para depois do teste (pergunta 6).
- Qualquer mudança no `publicacao.csv` antes do teste único da Spec 008.
- Testar qualquer item nos 100 rótulos com α: tudo aqui é exploração, e o único teste continua sendo o do conjunto novo.
