# Spec 008: confiança do `E31`, regra do limiar e rótulos das questões recentes

| Campo | Valor |
| --- | --- |
| Status | **Encerrada** em 17/12/2026 sem o teste único: Rafael disse que não consegue rotular as questões (fora da área dele), e o Claude não pode rotular (seção 4 do PDF). Etapas 0 e 2 feitas; etapas 1 e 3 descartadas; etapa 4 reduzida ao que não depende dos rótulos novos. O campeão `e17-dup-title` segue em produção, com o `publicacao.csv` inalterado. Perguntas em aberto 1–8 respondidas por Rafael em 17/12/2026 |
| Criada em | 17/12/2026 |
| Origem | Proposta do Claude (Claude Code) em 17/12/2026, a pedido de Rafael, depois da análise do que já foi testado e da pergunta dele sobre a cobertura baixa e as questões recentes. As rotas, valores e regras são sugestões do Claude; as escolhas de Rafael nas perguntas em aberto estão em `Resultados` |
| Notebook | `notebooks/1.7-ra-spec008-confianca-rotulos-recentes.ipynb` |
| Depende de | [Spec 007](007-cobertura.md): `E31` rodado (`inconclusivo`), o diagnóstico do `σ_Δ` (seção 27 do notebook `1.6`, que Rafael ainda não rodou) e as etapas 3 (`E32`) e 4, que terminam antes desta spec começar (pergunta 5) |
| Relacionada a | [Spec 004](004-calibracao-e-decisao.md) (protocolo comum, `E16`), [Spec 007](007-cobertura.md) (`E31`, variante *listwise*, `E32`); item "Decidir se vale rotular de 30 a 50 questões recentes" de [`decisoes.md`](../decisoes.md); seções 3, 4 e 7 do [PDF do case](../../data/raw/case-ia-classificacao-de-topicos.pdf) |

## Contexto

A régua do case (seção 3 do PDF): das publicadas, pelo menos 95% certas; respeitada a condição, quanto mais publicar, melhor. A seção 7 também avalia quanto o `previsao.txt` acerta o resultado. Hoje o `make publicacao` (`e17-dup-title`) publica `92/559` avaliadas (`16,5%`): `40/259` no banco próprio e `52/300` nas recentes.

- **A ordenação deixou de ser o gargalo.** No teste do `E31` ([Spec 007, etapa 2](007-cobertura.md#etapa-2-teste-do-e31-17122026)), o 1º colocado subiu de `58/92` para `74/92` (`17` ganhas, `1` perdida; sinal `p = 0,0001`, descritivo), e o top-5 de `86` para `88`. Sem os atributos do `E27`, cai para `61/92`.
- **A confiança do `E31` piorou no topo.** No LOO aninhado no alvo de 95%, o `E31` publica `16/17`, contra `22/23` do campeão. A calibração OOF por quintil fica comprimida no topo (prevê `0,980`, acerta `0,95`). Em alvos mais frouxos o ganho aparece: `34/38` contra `22/25` a 90%, e `49/58` contra `29/35` a 85%.
- **O desfecho primário da Spec 007 não enxergava esse ganho.** Com `σ_Δ = 0,7147`, o ganho mínimo detectável no log-loss a `α = 0,05` é `0,2049` nats; o `E31` ganhou `0,0041` (`p = 0,2355`).
- **A variante *listwise* do `E31`** (softmax no pool, confiança = massa do 1º colocado) teve `75/92` e ganho de log-loss `−0,0385` (Wilcoxon `p = 0,015`). Foi medida como sensibilidade descritiva, e adotá-la agora seria uma comparação nova nos mesmos rótulos.
- **Recalibrar de forma monótona não aumenta a cobertura sozinho.** Uma transformação crescente da confiança (Platt de um atributo, isotônica) não muda a ordem das questões, então não muda quais são publicadas para uma dada cobertura; só muda o τ. A cobertura só muda com outra ordem de confiança (outro escore) ou outra regra de limiar. O `E16` (Spec 004) recalibrou com 3 atributos e piorou o log-loss.
- **O limite que trava tudo é `N = 100`.** A regra de produção ("menor τ com precisão pontual OOF ≥ 95%") se apoia em cerca de 20 publicadas: um erro a mais ou a menos desloca o τ. Desde a Spec 005, os atributos testados um a um e o `E31` terminaram `inconclusivo` ou não entraram contra esse limite.
- **Nenhuma questão recente foi testada com rótulo.** Os ids da `folha_verdade.csv` vão de `Q0002` a `Q0356`: nenhuma das `300` recentes (`Q0360–Q0659`) tem rótulo, embora o `LEIA-ME.md` diga que a seleção é aleatória e estratificada por disciplina. Tudo o que se sabe das recentes vem de conferências sem rótulos:
  - deriva de `assunto_origem` (Jaccard `0,080`; casamento exato com títulos ativos de `66,3%` para `19,7%`), que levou ao descarte do `E13`;
  - KS dos escores e das margens entre coortes, sem deslocamento;
  - taxa de publicação por coorte (Fisher `p = 0,5692`);
  - alcance das citações por coorte;
  - as `10` questões de Direito Militar, só nas recentes, enviadas a `revisar`.

  A precisão nas recentes é, portanto, extrapolação (requisito 11 da Spec 007).
- **Quem pode rotular.** A seção 4 do PDF proíbe o modelo de linguagem de "escolher o tema, votar, julgar ou validar as questões avaliadas", e as recentes estão entre as avaliadas: um agente não pode rotulá-las. A mesma seção diz que o case não espera classificação à mão ("A folha-verdade existe para isso"); a rotulação por uma pessoa é permitida, mas o padrão dela pode diferir do da equipe, daí a conferência do requisito 3.
- **`disciplina_origem` nas recentes** (sem rótulos): `Direito Penal` `150`, `Processo Penal` `115`, `Criminologia` `25`, `Direito Penal Militar` `5`, `Direito Processual Penal Militar` `5`. Nenhuma vem marcada `Direito Penal - Legislação Especial`, que no banco tem `32`.
- **Poder de um teste do 1º colocado com rótulos novos** (conta do Claude, sem rótulos novos; teste do sinal exato bilateral, `α = 0,05`, a partir da taxa de pares discordantes `d` e da fração `w` deles que o desafiante ganha; a etapa 0 refaz a conta). Pela pergunta 4, esse teste é só apoio à regra de entrada:

| Cenário | `n = 40` | `n = 50` | `n = 60` | `n = 80` |
| --- | --- | --- | --- | --- |
| Como no LOO do `E31` (`d = 18/92`, `w = 17/18`) | `0,64` | `0,80` | `0,89` | `0,97` |
| Efeito menor (`d = 18/92`, `w = 0,75`) | `0,17` | `0,23` | `0,30` | `0,43` |
| Efeito bem menor (`d = 0,12`, `w = 0,75`) | `0,06` | `0,10` | `0,14` | `0,23` |

  O primeiro cenário é otimista: o `E31` foi escolhido depois de ver os mesmos 100 rótulos e as recentes podem ser mais difíceis.

## Objetivo

Publicar bem mais questões certas sem publicar mais erradas, usando o ganho de ordenação que o `E31` já mostrou, e medir pela primeira vez o desempenho nas questões recentes:

- construir um conjunto de `80` questões recentes rotuladas por Rafael às cegas (`E33`), primeiro como teste e depois, se ele concordar o bastante com a equipe, como treino;
- explorar nos 100 rótulos, sem gasto de α, uma confiança que ordene melhor (`E34`, o `E31` *listwise*) e uma regra de limiar menos sensível a um erro (`E35`);
- testar uma única vez, no conjunto novo e pela régua do case, um desafiante escolhido por Rafael antes de abrir os rótulos, contra o campeão;
- deixar as tabelas do `previsao.txt` com uma medida da coorte recente.

## Fora do escopo

- Baixar o alvo de 95%, publicar no nó da disciplina (nível 0) e mexer nos guardrails (só `3` das retidas passariam o limiar).
- Usar os rótulos novos antes do teste único para treinar, calibrar, escolher atributos ou fixar o τ.
- Publicar o rótulo de Rafael no lugar da previsão do modelo, e prever uma das `80` com um modelo que viu o rótulo dela: o `publicacao.csv` continua saindo só do modelo (requisito 9).
- Qualquer chamada a LLM, inclusive para rotular (seção 4 do PDF).
- Novo build das fichas (rota C da pergunta 12 da Spec 007), pistas como atributo de contraste, bi-encoder maior e autotreino nas `559`: ficam para depois do teste (pergunta 6).
- `assunto_origem` como atributo (`E13`) e cross-encoders.

## Requisitos

1. **Protocolo comum.** Valem os requisitos 2 e 4 a 11 da [Spec 004](004-calibracao-e-decisao.md#requisitos), com a regra de entrada substituída pelo requisito 7 abaixo.
2. **Amostra fixada sem rótulos e sem o modelo (`E33`).** `80` questões das `300` recentes (pergunta 2), sorteadas com semente fixa e estratificadas por `disciplina_origem` com alocação proporcional pelo maior resto: `40` `Direito Penal`, `31` `Processo Penal`, `7` `Criminologia` e `1` de cada disciplina militar. O sorteio não pode depender de escore, confiança ou decisão de nenhum modelo, senão o conjunto deixa de representar as recentes. As militares entram como as outras: medem também se o `revisar` delas é justo.
3. **Rotulação às cegas, por Rafael, no formato da folha-verdade.**
   - O notebook gera a folha de rotulação: texto limpo (enunciado, comando e alternativas), em ordem aleatória, com um código no lugar do id, e a árvore ativa de `temas.csv` à parte. Não mostra `disciplina_origem`, `assunto_origem` nem nada que venha de um modelo.
   - Rafael preenche `tema_central_id`, `extras_ids` e `fora_da_taxonomia` como na `folha_verdade.csv`, e registra o tempo gasto. Nenhum agente rotula, sugere ou confere o tema de uma questão (seção 4 do PDF).
   - **Conferência do rotulador** (pergunta 3): `20` questões da `folha_verdade.csv`, sorteadas com semente fixa, vão misturadas na folha sem marca. A concordância de Rafael com a equipe nelas é contada pela regra do case: o tema central de Rafael conta como certo se for o central da equipe, um extra ou pai ou filho de um deles; `fora` conta como certo só se a equipe também marcou `fora`.
4. **Envelope lacrado.**
   - O arquivo de rótulos (`references/rotulos_recentes/rotulos.csv`, pergunta 8) é commitado e o SHA-256 dele é registrado em `Resultados` antes de qualquer modelo ser pontuado nele. O mapa código → id e as `20` de conferência ficam em arquivo à parte na mesma pasta.
   - Até a abertura (etapa 3), o notebook só confere o formato (ids válidos, temas ativos, contagens) e a concordância do rotulador; nenhuma célula cruza os rótulos novos com previsões. Isso vale também para os agentes.
   - A pontuação confere por `assert` o SHA-256 dos rótulos e o do pré-registro do requisito 6.
5. **Exploração nos 100 rótulos, sem α.** Candidatos fixados antes de rodar, todos com os mesmos guardrails do campeão (`revisar` + `E17`):

   | Candidato | Ordem e confiança | Regra do limiar |
   | --- | --- | --- |
   | `C0` | campeão vigente (`e17-dup-title`, ou o `E32` se entrar na Spec 007) | A (a de produção) |
   | `C1` | `E31` por pares, como pré-registrado na Spec 007 | A |
   | `C2` | `E34`: `E31` *listwise*, confiança = massa do 1º colocado | A |
   | `C3` | `E31` por pares | B (`E35`) |
   | `C4` | `E34` | B (`E35`) |

   Se o `E32` entrar na Spec 007 (pergunta 5), ele vira o `C0`, e a porta aplicada a `C1`–`C4` entra como variante de cada um.

   - **Regra A:** o menor τ com precisão pontual OOF ≥ 95%.
   - **Regra B (`E35`):** um Platt de 2 parâmetros (inclinação e intercepto sobre o logit da confiança) ajustado nas confianças OOF dos rótulos de treino; τ_B é a menor confiança `c` tal que a média da confiança calibrada das `559` avaliadas com confiança ≥ `c` fica ≥ `0,95`. Usa a distribuição das `559` sem rótulos, e não o punhado de publicadas dos rótulos. O risco é a calibração no topo estar errada, que o LOO aninhado mede.
   - **Medidas, todas descritivas:**
     - LOO aninhado nos alvos 85/90/95%, com Wilson e Clopper–Pearson, e as questões certas e erradas publicadas;
     - dispersão do τ entre as dobras externas (a regra B só se justifica se variar menos);
     - calibração OOF por quintil;
     - projeção nas `559` por coorte;
     - coeficientes entre as dobras;
     - curva de aprendizado: o LOO dos candidatos treinados em subamostras de `50`, `70` e `90` dos 100, para ver se mais rótulos devem ajudar (requisito 9).
6. **Pré-registro do desafiante antes de abrir.** Depois da etapa 2, Rafael escolhe um desafiante entre `C1`–`C4` pelo critério que quiser, porque o conjunto novo é independente da escolha. A escolha vai para `references/rotulos_recentes/preregistro.json`: candidato, regra do limiar, `τ` de produção ajustado nos 100, SHA-256 do código e dos dados de entrada. O arquivo é commitado antes da abertura, e o hash do commit vai para `Resultados`.
7. **Um teste único, no conjunto novo, pela régua do case** (pergunta 4). Desafiante contra `C0`, cada um treinado e com o τ fixado só nos 100 rótulos, nas `80` questões do conjunto novo.
   - **Regra de entrada, sem p-valor:** o desafiante entra se publicar mais questões certas do que o `C0` **e** a precisão pontual das publicadas dele for ≥ 95%. Com `p` publicadas, isso admite no máximo `⌊0,05·p⌋` erros (com `20` publicadas, `1`). O resultado é "entrou" ou "não entrou"; empate em questões certas não entra.
   - **Apoio, descritivo:** acerto do 1º colocado pelo teste do sinal exato pareado (tabela de poder do Contexto).
   - **Secundárias, descritivas:** precisão nas publicadas com Wilson e Clopper–Pearson, cobertura, `fora` publicadas, calibração e 1º colocado do `C0` no conjunto novo contra o LOO nos 100 (Fisher), que é a primeira medida direta de deriva entre as coortes.
8. **Proteção do `previsao.txt`.** As tabelas separam o banco das recentes, declaram a concordância do rotulador e o viés de seleção da escolha do `E31` nos 100, e trazem o resultado do teste único. Se os rótulos forem incorporados (requisito 9), a estimativa vem do LOO aninhado nos `180`, por coorte, com o viés de os `80` já terem decidido o teste declarado. O notebook relata as divergências com o cabeçalho atual e não edita o arquivo, que continua escrito por Rafael.
9. **Incorporação dos rótulos novos depois do teste** (pergunta 7). Só depois do teste único, e só se Rafael concordar com a equipe em pelo menos `16` das `20` questões de conferência (`80%`, a ordem do 1º colocado do `E31` no LOO, `74/92 = 80,4%`: rótulos menos certos que o modelo trariam mais ruído do que informação; valor fixado a priori pelo Claude, sem os rótulos novos).
   - O modelo vigente depois do teste (o desafiante, se entrou, ou o `C0`) é retreinado nos `100 + 80` rótulos, e o τ é recalculado pela mesma regra.
   - **Previsões cruzadas para as `80`:** no `publicacao.csv`, cada uma das `80` recebe a previsão de um modelo treinado nos outros `179` rótulos (LOO), nunca a de um modelo que viu o rótulo dela; as outras `479` avaliadas usam o modelo treinado nos `180`. `make publicacao` faz isso sem modelo de linguagem, e o tempo é medido.
   - Abaixo de `16/20`, os rótulos novos ficam só como teste, e o modelo final continua treinado nos 100.

## Plano

### Etapa 0 — sorteio e conferências, sem rótulos

- Conferência por código de cada número do Contexto (`assert`), inclusive a tabela de poder.
- Sorteio da amostra (requisito 2) e das `20` questões de conferência (requisito 3).
- Geração da folha de rotulação e da árvore ativa, e do mapa código → id, guardado à parte.

### Etapa 1 — rotulação (Rafael)

- Rafael rotula a folha (`100` questões: `80` recentes e `20` de conferência) e registra o tempo.
- O notebook confere o formato, calcula a concordância nas `20` de conferência contra o portão de `16/20` e registra o SHA-256 dos rótulos (requisito 4). Não cruza rótulos novos com previsões.

### Etapa 2 — exploração nos 100 rótulos (`E34`, `E35`), sem α

- O código do `E31` (`LeaveOutFeatureReranker`, construtores dos atributos, `E31Reranker`, `ListwiseE31Reranker`) é importado do pacote, se a Spec 007 o tiver promovido, ou copiado do notebook `1.6` com `assert` de reprodução dos números da Spec 007.
- Tabela dos candidatos `C0`–`C4` e curva de aprendizado (requisito 5), com conclusão automática por candidato contra o `C0`.
- Rafael escolhe o desafiante e o pré-registro é commitado (requisito 6).

### Etapa 3 — abertura do envelope e teste único

- Conferência dos hashes, regra de entrada (requisito 7), apoio, secundárias e deriva entre coortes.
- Conclusão automática a partir da tabela.

### Etapa 4 — incorporação, produção, `previsao.txt` e próximos candidatos

- Se o portão de concordância passar: retreino nos `180`, previsões cruzadas para as `80` e LOO aninhado nos `180` por coorte (requisito 9).
- Se o modelo de produção mudar: promoção do código aprovado ao pacote, registro como `Model`, `DEFAULT_MODEL` novo e hash do `publicacao.csv` antes e depois.
- Em qualquer caso: tabelas do `previsao.txt` (requisito 8) e lista dos próximos candidatos de cobertura, entre eles as melhorias das fichas (pergunta 6) e a margem de segurança do alvo (com cerca de 100 publicadas nas `559`, a precisão realizada varia uns ±2 pontos, então mirar exatamente 95% dá chances parecidas de ficar abaixo da régua; observação do Claude, não decidida). Quem testar uma melhoria depois desta spec sabe que o conjunto novo já decidiu um teste.

## Tarefas

Uma etapa por vez. Aprovada por Rafael em 17/12/2026; ele indica quando começar, depois das etapas 3 e 4 da Spec 007 (pergunta 5).

- [x] Etapa 0: conferência do Contexto, sorteio e folha de rotulação.
- [ ] ~~Etapa 1: rotulação por Rafael, conferência do formato, concordância do rotulador e SHA-256 dos rótulos.~~ Descartada: Rafael não consegue rotular.
- [x] Etapa 2: candidatos `C0`–`C4` e curva de aprendizado nos 100 rótulos, escolha do desafiante e pré-registro commitado (feita antes da etapa 1, porque não usa os rótulos novos).
- [ ] ~~Etapa 3: abertura do envelope, teste único e deriva entre coortes.~~ Descartada: sem rótulos novos.
- [x] Etapa 4, reduzida: sem incorporação nem troca de produção; consequências para o `previsao.txt` e próximos candidatos registradas abaixo.
- [ ] Ao fim: código aprovado no pacote, hash do `publicacao.csv` conferido, `AGENTS.md` e `Resultados` atualizados.

## Critérios de conclusão

- O conjunto novo está rotulado e versionado, com sorteio, semente, tempo gasto, concordância do rotulador e SHA-256 registrados.
- A tabela dos candidatos `C0`–`C4` nos 100 rótulos está registrada, com a dispersão do τ das regras A e B e a curva de aprendizado.
- O pré-registro foi commitado antes da abertura, e o teste único tem o resultado da regra de entrada.
- A decisão de incorporar ou não os rótulos novos segue o portão de concordância, e, se incorporados, as `80` têm previsões cruzadas.
- As tabelas do `previsao.txt` têm a coorte recente medida.
- `make publicacao` regenera o `publicacao.csv` sem modelo de linguagem, com hash antes e depois de qualquer troca.

## Perguntas em aberto

Rafael respondeu as perguntas 1 a 8 em 17/12/2026 (registro em `Resultados`):

1. ~~**Rotular questões recentes?**~~ **Sim, por Rafael.** Rafael pediu primeiro que o Claude rotulasse; o Claude recusou pela seção 4 do PDF (o modelo de linguagem não pode escolher nem validar o tema das avaliadas), e Rafael decidiu rotular ele mesmo.
2. ~~**Tamanho `n`?**~~ **`80`**, acima da sugestão de `50` do Claude.
3. ~~**Conferência do rotulador?**~~ **Sim, com `20` questões** da folha-verdade, acima da sugestão de `10` do Claude.
4. ~~**Regra do teste único?**~~ **A régua do case, sem p-valor** (sugestão do Claude, depois que Rafael pediu um jeito de aumentar bastante as publicadas certas sem publicar erradas): mais questões certas publicadas que o campeão e precisão das publicadas ≥ 95%; o teste do sinal do 1º colocado fica como apoio. A sugestão original do Claude (teste do sinal com salvaguarda dos erros) não foi adotada.
5. ~~**Relação com as etapas 3–4 da Spec 007?**~~ **Terminar a Spec 007 antes** (sugestão do Claude); se o `E32` entrar, a porta vem para cá.
6. ~~**Melhorias das fichas antes ou depois do teste?**~~ **Depois** (sugestão do Claude).
7. ~~**Os rótulos novos entram no treino depois do teste?**~~ **Sim, com salvaguardas** (sugestão do Claude, depois que Rafael pediu os prós e contras estatísticos): portão de `16/20` de concordância e previsões cruzadas para as `80` (requisito 9).
8. ~~**Onde guardar os rótulos?**~~ **`references/rotulos_recentes/`** (sugestão do Claude).

## Resultados

### Escolhas de Rafael (17/12/2026)

- **17/12/2026:** pediu que o Claude rotulasse as questões recentes; o Claude recusou pela seção 4 do PDF, e Rafael decidiu rotulá-las ele mesmo (pergunta 1).
- **17/12/2026:** fixou o conjunto novo em `80` questões recentes (pergunta 2), acima da sugestão de `50` do Claude.
- **17/12/2026:** escolheu a conferência do rotulador com `20` questões da folha-verdade (pergunta 3), acima da sugestão de `10` do Claude.
- **17/12/2026:** escolheu a régua do case, sem p-valor, como regra do teste único (pergunta 4), pela sugestão do Claude.
- **17/12/2026:** decidiu terminar as etapas 3 e 4 da Spec 007 antes desta spec (pergunta 5), pela sugestão do Claude.
- **17/12/2026:** decidiu deixar as melhorias das fichas para depois do teste (pergunta 6), pela sugestão do Claude.
- **17/12/2026:** decidiu incorporar os rótulos novos ao treino depois do teste, com o portão de `16/20` e previsões cruzadas para as `80` (pergunta 7), pela sugestão do Claude.
- **17/12/2026:** escolheu guardar os rótulos em `references/rotulos_recentes/` (pergunta 8), pela sugestão do Claude.
- **17/12/2026:** aprovou a Spec 008 com as respostas acima; o início fica para depois das etapas 3 e 4 da Spec 007.
- **17/12/2026:** pediu que o Claude executasse a spec etapa por etapa, avaliando e corrigindo cada etapa e seguindo as recomendações do Claude onde a spec deixa uma escolha (inclusive a do desafiante do requisito 6). A rotulação continua só dele.

### Etapa 0 — sorteio e conferências (17/12/2026)

Executada pelo Claude (seções 0 a 5 do notebook `1.7`).

- As `33` afirmações conferidas valem: produção `92/559` (`40/259` banco, `52/300` recentes), ids da folha-verdade `Q0002–Q0356`, `disciplina_origem` das recentes e a tabela de poder do Contexto, refeita por soma exata.
- Amostra (semente `20261217`): `40` Direito Penal, `31` Processo Penal, `7` Criminologia, `1` de cada militar. Conferência: `20` da folha-verdade, `2` delas fora da taxonomia pela equipe.
- Arquivos em `references/rotulos_recentes/`: `folha_rotulacao.md` (`R001`–`R100`, sem id nem `disciplina_origem`), `arvore_temas.md` (`375` temas ativos), `rotulos.csv` e `tempo_rotulacao.csv` a preencher, `mapa_codigos.csv` (não abrir antes de terminar).
- Avaliação do Claude: nada a corrigir. Limite conhecido: as questões de conferência vêm do banco próprio e podem ser reconhecíveis pelo estilo; isso afeta só o cegamento sobre quais são de conferência, não o sorteio.

### Etapa 2 — exploração nos 100 rótulos (17/12/2026)

Executada pelo Claude antes da etapa 1, porque não lê `rotulos.csv` (seções 6 a 14 do notebook `1.7`; ~8 min). Descritiva, sem α.

- **Reprodução:** o código do `E31` e do *listwise* copiado do notebook `1.6` reproduz por `assert` os números da Spec 007 citados no Contexto (`58`/`74`/`75` de 92 no 1º colocado, `17/1`, `σ_Δ = 0,7147`, ganho mínimo `0,2049`, *listwise* `−0,0385`, `p = 0,015`) e o LOO aninhado do pacote (`22/23` e `16/17` a 95%).
- **LOO aninhado, alvo de 95% (certas/publicadas):** `C0` `22/23`; `C1` `16/17`; `C2` `22/24`; `C3` `9/10`; `C4` `20/22`. Nenhum desafiante publica mais certas que o `C0` a 95%. Nos alvos frouxos o ganho de ordenação aparece (a 90%: `C2` `30/32`, `C4` `38/44`, `C0` `22/25`).
- **Regra B (`E35`):** não varia menos nos dois modelos (IQR das publicadas nas 559 a 95%: `C3` `21` contra `C1` `87`; `C4` `27` contra `C2` `14`) e é conservadora no topo (o Platt prevê `0,928` no quintil de cima do `E31`, que acerta `0,95`); o `C3` publicaria só `20` das 559.
- **Projeção nas 559 (τ de produção):** `C0` `92`, `C1` `116`, `C2` `94`, `C3` `20`, `C4` `107`; Fisher banco × recentes sem diferença em nenhum (`p ≥ 0,14`).
- **`V1`** (rascunho de adições, descritiva): das 10 rotuladas logo abaixo do τ, certas: `C0` `6`, `C1` `7`, `C2` `8`, `C3` `10`, `C4` `8`.
- **Curva de aprendizado:** plana nos três modelos (inclinação ≤ `0,002` no acerto do 1º por 10 rótulos a mais), então mais rótulos devem ajudar pouco a ordenação; o que limita é o τ.
- **Correção feita pelo Claude durante a etapa:** a conclusão automática contava as comparações pareadas com `p < 0,05` sem o sentido; passou a separar (`6` a favor do candidato, todas a 85–90%; `1` a favor do `C0`, o `C3` a 95%).
- **Desafiante (regra fixada pelo Claude na seção 6 antes de rodar, por delegação de Rafael):** nenhum candidato teve precisão pontual ≥ 95% a 95%, e o critério de reserva (maior Wilson inferior) escolheu o **`C2`** (`E34` *listwise*, regra A, τ `0,9857`). Pré-registro em `references/rotulos_recentes/preregistro.json`, com os SHA-256 das decisões do `C0` e do `C2` para as `80` (as decisões não ficam legíveis, para a rotulação seguir cega).
- **Avaliação do Claude:** a etapa está correta, mas a chance de o `C2` entrar é pequena. Ele publica quase o mesmo que o `C0` nas 559 (`94` contra `92`), e com menos de `20` publicadas nas `80` a regra de entrada admite `0` erros.
- **Pré-registro commitado** em `b786179` (17/12/2026), antes de qualquer rótulo novo; SHA-256 de `preregistro.json`: `21d169377c9b147a0d85b5343f1975380087e3fe62ce22b3d652d5194852ae7e`, conferido por `assert` na etapa 3 (`PREREG_SHA256`).

### Encerramento sem o teste único (17/12/2026)

- **17/12/2026:** Rafael disse que não consegue rotular as `100` questões, por estarem fora da área dele, e perguntou o que fazer. O Claude listou três caminhos: (1) encerrar sem os rótulos novos; (2) outra pessoa com conhecimento de direito penal rotular a mesma folha; (3) uma conferência sim/não só das publicadas, por uma pessoa com conhecimento de direito penal, o que exigiria revisar a spec. Recomendou o (1) e o aplicou, pela delegação de Rafael (seguir as recomendações do Claude). Os caminhos (2) e (3) ficam em aberto; se um deles for retomado, a folha, o sorteio e o pré-registro commitado (`b786179`) continuam válidos, e o notebook `1.7` já tem as seções 15 e 16 prontas.
- **Produção:** nenhuma troca. Na etapa 2 nenhum desafiante publicou mais certas que o `C0` a 95% nos 100 rótulos, e o `C2` pré-registrado não foi testado. `publicacao.csv` inalterado.
- **Para o `previsao.txt` (requisito 8, sem editar o arquivo):** a precisão nas recentes continua extrapolação, sem medida direta; o que se tem são as conferências sem rótulos (a projeção da etapa 2 não mostra diferença de taxa de publicação entre o banco e as recentes em nenhum candidato, Fisher `p ≥ 0,14`; `C0` `40/259` contra `52/300`). O texto deve dizer isso e não citar um teste nas recentes.
- **Próximos candidatos de cobertura (sugestões do Claude, não decididas):** o ganho de ordenação do `E31`/`E34` só aparece em alvos mais frouxos (a 90%, `C2` `30/32` e `C4` `38/44` contra `22/25` do `C0`), e a curva de aprendizado plana indica que o limite é o τ com `100` rótulos, não a ordenação. Sem rótulos novos, nenhum candidato pode ser testado sem reusar os mesmos `100`. Os caminhos (2) e (3) acima são os únicos que trazem informação nova; as adições do rascunho (`E36`–`E38`) seguem sem aprovação e teriam o mesmo limite.
