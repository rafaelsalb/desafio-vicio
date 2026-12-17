# Spec 007: cobertura (fichas contrastivas dos temas, faixas de artigos e um modelo final pré-registrado)

| Campo | Valor |
| --- | --- |
| Status | Em andamento: etapas 0 e 1a aprovadas por Rafael em 17/12/2026; etapa 1b em andamento (piloto interrompido em 4/5 temas; prompt mais restrito, filtro de citações e destaques da revisão em escrita, pergunta 12). Perguntas em aberto 1–12 respondidas por Rafael em 17/12/2026; a 13 fica para depois das métricas |
| Criada em | 17/12/2026 (v1 e v2) |
| Origem | **v1:** proposta do Claude (Claude Code) em 17/12/2026, a pedido de Rafael, depois da pergunta dele sobre a cobertura baixa (`92/559 = 16,5%` publicadas). **v2 (17/12/2026):** reescrita pelo Claude a pedido de Rafael, a partir de duas fontes: a análise do Antigravity (Gemini), pedida por Rafael, e um conselho de três agentes (Claude Sonnet: estatística e avaliação, RI jurídica e representação dos temas, arquitetura de ML) convocado pelo Claude com autorização de Rafael, com o Claude na presidência. Todas as rotas e valores abaixo são sugestões desses agentes, com o autor indicado em cada uma; nenhuma foi aprovada |
| Notebook | [`notebooks/1.6-ra-spec007-cobertura.ipynb`](../../notebooks/1.6-ra-spec007-cobertura.ipynb) |
| Depende de | Campeão `e17-dup-title` das Specs 004–006; embeddings versionados (`desafio_vde/embeddings.py`) e registro de normas (`desafio_vde/statutes.py`), promovidos nas Specs 005–006; código dos atributos `E20`, `E21`, `E23`, `E25` e `E26` nos notebooks `1.4` e `1.5` (não promovido) |
| Relacionada a | [Spec 004](004-calibracao-e-decisao.md) (protocolo comum, `E16`), [Spec 005](005-ordenacao-e-especificidade.md) (`E19`–`E21`), [Spec 006](006-representacao-dos-temas.md) (`E22`–`E26`); seções 3, 4 e 7 do [PDF do case](../../data/raw/case-ia-classificacao-de-topicos.pdf) |

## Contexto

A régua do case é publicar o máximo possível com precisão ≥ 95%. Hoje o `make publicacao` publica `114/659` questões, das quais `92` entre as `559` avaliadas (`16,5%`).

- **Quem segura a cobertura é o limiar, não os guardrails.** Nas `559` avaliadas, `467` vão para `revisar`: `400` por confiança abaixo de `0,8836` e `67` por guardrail (`31` conflito de disciplina, `19` título duplicado, `16` disciplina fora da árvore, `1` imagem). Só `3` das retidas por guardrail passariam o limiar.
- **O teto vem da ordenação e da separação.** O `E12` acerta o 1º colocado em `58/92` (LOO), com o tema certo no pool em `89/92`. Dos `34` erros no 1º colocado, `24` são outro tema da mesma disciplina. No limiar de produção, `23` seriam publicadas (`22` certas), e **`36` acertos ficam abaixo do limiar**, misturados a `41` erros ([Spec 004, etapa 0](004-calibracao-e-decisao.md#etapa-0-16122026)).
- **O texto dos temas é quase vazio.** Das descrições ativas, `331` são texto automático, `20` estão vazias e só `20` têm texto próprio. Há `109` temas de nível 1 (`44` em Penal, `28` em Processo Penal, `26` em Legislação Especial, `11` em Criminologia) para `100` rótulos.
- **Testados um a um, ganhos pequenos não passam.** Os sete experimentos das Specs 005–006 terminaram `inconclusivo` ou não entraram. Os melhores ganhos de log-loss OOF foram `−0,0094` (`E21`) e `−0,0118` (`E23`, *leave-out*), contra `0,5786` do campeão.
- **Trocar o teste do sinal pelo log-loss não resolve sozinho** (conta do membro de estatística do conselho, refeita pelo Claude). Ganho médio mínimo detectável no log-loss (Wilcoxon pareado, `N = 100`, bilateral, poder de 80%, aproximação normal dividida pela eficiência relativa `0,955`; sem simulação; a etapa 0 refaz a conta):

| α | Ganho mínimo / σ_Δ | σ_Δ = 0,05 | σ_Δ = 0,10 | σ_Δ = 0,25 |
| --- | --- | --- | --- | --- |
| `0,05` (uma comparação) | `0,287` | `0,014` | `0,029` | `0,072` |
| `0,05/3` (regra da v1) | `0,331` | `0,017` | `0,033` | `0,083` |
| `0,05/8` (contando as 7 anteriores) | `0,366` | `0,018` | `0,037` | `0,091` |

O `E16` teve `σ_Δ = 0,2509`. Para `E21` e `E23` passarem a `0,05/3`, seria preciso `σ_Δ` abaixo de `0,028` e `0,036`, respectivamente. Por isso o `E28` da v1, que somava atributos já medidos, terminaria provavelmente `inconclusivo`.
- **Fatos sem rótulos medidos pelo Claude em 17/12/2026** (script avulso; a etapa 0 os refaz com `assert`):

| Fato | Valor | Consequência |
| --- | --- | --- |
| Questões em que `parse_citations` liga um artigo a uma lei | `50/659` (`29` com artigo do CP ou do CPP) | Faixas de artigos alcançam no máximo ~8% das questões, não os "35–40%" da análise do Antigravity (Gemini), que somou qualquer citação de lei (`269/659`) |
| Questões com "art. N" no texto, com ou sem a lei | `94/659` (`14%`) | Teto das faixas, se o artigo sem lei puder ser resolvido |
| Temas ligados pelo `E19` à lei inteira | CPP `18`, CF `8`, CP `3` | A diluição por lei inteira existe, mas no CPP |
| Similaridade com o vizinho mais próximo entre as `659` (TF-IDF de n-gramas de caracteres `char_wb` 3–5, texto limpo) | p50 `0,295`, p95 `0,502`, p99 `0,64` | Não há questões quase repetidas no corpus |
| Avaliadas com um vizinho rotulado a similaridade ≥ `0,5` / ≥ `0,7` | `3/559` / `0/559` | kNN nas 100 rotuladas não tem questões repetidas para aproveitar |

- **O case permite LLM só antes da decisão.** A seção 4 do PDF permite usar um modelo de linguagem para "enriquecer a descrição dos temas", "extrair a lei e o artigo citados" e "propor termos ou exemplos que você revisa e guarda como dado". Proíbe que ele escolha, vote, julgue ou valide o tema das questões avaliadas. Rafael excluiu LLM em 15/12/2026 e liberou só embeddings em 16/12/2026. Em 17/12/2026, reviu essa decisão e liberou o LLM só para o build das fichas do `E27` (pergunta 1).
- **A seção 7 do PDF também avalia quanto a previsão acerta o resultado**, além da cobertura, da organização dos dados e da regeneração. O relatório (até 4 páginas) e o memo para o professor ainda não estão no repositório.

### O que muda em relação à v1

| Ponto da v1 | Agora (v2) | Motivo (quem apontou) |
| --- | --- | --- |
| Três comparações primárias (`E27`, `E28`, `E29`) a `0,05/3` | **Uma** comparação primária, o `E31` (modelo final pré-registrado com todos os atributos, inclusive os de `E27` e `E30`), a `α = 0,05` com a salvaguarda no 1º colocado (Rafael, pergunta 2) | Com o ganho mínimo detectável da tabela acima, três testes pequenos repetem as Specs 005–006 (membro de estatística, conta conferida pelo Claude) |
| `E27`: descrição, termos, normas e `k = 5` questões sintéticas por tema (~1.850 a revisar) | `E27`: **fichas contrastivas** com termos distintivos, "não confundir com" (irmão + pista) e artigos. Sem questões sintéticas nem protótipos (Rafael, pergunta 4) | `24` dos `34` erros são entre temas da mesma disciplina. A ideia de fronteiras com irmãos vem do Antigravity (Gemini); o formato e a retirada das sintéticas, do membro de RI |
| Filtro de memorização das questões sintéticas | Sem filtro, porque não há questões sintéticas nem protótipos | Decisão de Rafael (pergunta 4); o membro de RI apontou que o filtro de n-gramas não pegaria paráfrase |
| Artigos só pelo LLM | `E30`: faixas de artigos do CP e do CPP tiradas da estrutura oficial dos códigos, sem LLM e sem rótulos | Proposta do Antigravity (Gemini); alcance corrigido pelo Claude (tabela acima); fonte oficial preferida pelo membro de RI |
| `E29`: Platt com 3 coeficientes sobre concordância e norma | `E32`: **porta de concordância** com 1 parâmetro (`τ_conc`) | O `E16`, com 3 coeficientes, piorou o log-loss (membro de arquitetura de ML) |
| Ordem das etapas em aberto | Construção dos dados (etapa 1) antes do modelo (etapa 2) | Evita gastar os rótulos num texto de tema que ainda vai mudar (membros de ML e de RI) |
| Sem limite de esforço | A frente de cobertura continua depois desta spec | O membro de estatística e o Claude propuseram encerrá-la aqui; Rafael decidiu mantê-la, porque a cobertura continua entre o que mais importa melhorar (pergunta 7) |
| — | Requisito 11, que protege o `previsao.txt` | Viés de seleção no τ e extrapolação para a coorte recente (membros de estatística e de ML) |

Sugestões do conselho que o Claude não incorporou, registradas para Rafael decidir se quer revê-las:

- **Cross-encoder pré-computado** (o membro de RI o achou aceitável se versionado). Continua fora, como queriam o membro de ML e a v1: a seção 4 aceita embeddings porque cada texto é codificado sozinho e quem calcula a similaridade é o sistema. Um cross-encoder devolve quanto esta questão serve a este tema, ou seja, o modelo julga a questão avaliada; pré-computar não muda quem julgou.
- **Escolher os atributos do modelo final pelo sinal que tiveram nas Specs 005–006** (membro de ML: só `E21`, `E23` e `E25`). Seria escolher nos mesmos 100 rótulos, o que o requisito 3 evita.

## Objetivo

Aumentar a cobertura com precisão ≥ 95% com um pacote testado uma vez, em vez de mais testes de um atributo por vez:

- construir, sem rótulos, duas fontes novas de conhecimento sobre os temas, versionadas como dado: as faixas oficiais de artigos (`E30`) e as fichas contrastivas por LLM (`E27`, com o LLM só no build);
- testar uma vez um modelo final declarado a priori com todos os atributos (`E31`);
- testar uma porta de concordância entre a visão lexical e a densa para a confiança (`E32`);
- deixar as tabelas do `previsao.txt` coerentes com o que entrar e listar os próximos candidatos de cobertura.

## Fora do escopo

- Baixar o alvo de 95% (no LOO aninhado, o alvo de 90% dá `22/25 = 88,0%`).
- Publicar no nó da disciplina (nível 0) e nova descida ao nível 2 (`E24`).
- `assunto_origem` como atributo (`E13`, descartado por Rafael em 16/12/2026 pela deriva entre coortes).
- Mexer nos guardrails (só `3` das retidas passariam o limiar).
- Rotular questões à mão, e usar LLM para escolher, votar, julgar ou validar o tema de qualquer questão. Isso inclui pedir ao LLM o artigo que uma questão **não** cita: deduzir o artigo dos fatos já é julgar a questão. Só citações literais, como já faz o `parse_citations`.
- Cross-encoders (motivo acima).
- kNN ou protótipos supervisionados nas 100 rotuladas (`3/559` avaliadas com vizinho rotulado a similaridade ≥ `0,5`).
- Trocar o `multilingual-e5-small` por um bi-encoder maior (`bge-m3`, `e5-large`). Adiado: o gargalo é o texto dos temas, não o codificador (membros de ML e de RI). Pode virar spec própria depois do `E27`.
- Questões sintéticas e protótipos de enunciado (decisão de Rafael de 17/12/2026, pergunta 4).
- Escolher atributos pelo sinal medido nos rótulos.

## Requisitos

1. **Protocolo comum.** Valem os requisitos 2 e 4 a 11 da [Spec 004](004-calibracao-e-decisao.md#requisitos). O requisito 3 (regra de entrada) é substituído pelo requisito 2 abaixo, só nesta spec.
2. **Uma comparação primária, a `α = 0,05`** (regra (b), escolhida por Rafael em 17/12/2026 pela sugestão do Claude). A única comparação primária é `E31` contra `e17-dup-title`. Desfecho primário: log-loss OOF de P(acerto do 1º colocado), Wilcoxon pareado, `p < 0,05`. Salvaguarda fixada a priori: o `E31` não entra se perder mais questões do que ganha no 1º colocado. As 7 comparações das Specs 004–006 são relatadas como exploração e não entram na conta; a influência delas na escolha desta rota é o viés de seleção do requisito 3. Opções descartadas: (a) `α = 0,05/8`, contando as 7 anteriores; (c) regra em degraus sem significância (membro de estatística), que teria admitido `E20` e `E21` pelos valores das Specs 005–006.

   Secundárias, descritivas: 1º colocado (teste do sinal), LOO aninhado nos alvos 85/90/95% e projeção nas `559` por coorte.
3. **Atributos do `E31` fixados a priori, sem escolha pelo sinal.** São os 5 do `E12`, mais:
   - os 5 das Specs 005–006: `norma_no_candidato` (`E20`), `z_bm25_focus` (`E21`), perfil minerado *leave-out* (`E23`), cosseno denso com o texto do tema (`E25`) e com o centróide *leave-out* (`E26`);
   - os 2 do `E27`: BM25 padronizado da questão contra o campo da ficha; cosseno denso da questão com o texto da ficha;
   - o do `E30`: `artigo_no_candidato`, sobre as faixas estruturais e as rubricas (variante escolhida por Rafael em 17/12/2026, pergunta 11).

   São no máximo `13` coeficientes, com `C = 1,0` fixo como no `E12`. Sensibilidades descritivas, sem α:
   - `C = 0,1`;
   - versão *listwise* (softmax sobre o pool, com a verossimilhança somando a massa de todos os candidatos certos; membro de ML);
   - `E31` sem os atributos do `E27`, e sem o do `E30`.

   A escolha desta rota veio depois de ver os resultados nos mesmos 100 rótulos; o viés de seleção é declarado (requisito 6 da Spec 004).
4. **Código dos atributos reproduzido antes de combinar.** O código de `E20`, `E21`, `E23`, `E25` e `E26` está nos notebooks `1.4` e `1.5`, não no pacote. O notebook copia esse código e reproduz, por `assert`, o 1º colocado e o log-loss que as Specs 005–006 registraram para cada atributo isolado.
5. **LLM só no build, nunca na decisão (`E27`).** Um comando separado (`make fichas`) chama o LLM e grava as fichas em `references/temas_enriquecidos/`, com modelo e versão, prompt, data e SHA-256 de cada arquivo. `make publicacao` lê os arquivos e não chama modelo nenhum. Desde a pergunta 9 (17/12/2026), o LLM é chamado pelo CLI `opencode` (OpenCode Go), não por um SDK; o comando não acrescenta dependência Python, então não precisa do grupo isolado que o `make embeddings` usa.
6. **O que o LLM vê e o que devolve.**
   - **Entrada:** só `temas.csv`. É uma chamada por tema de nível 1, com o título e o caminho dele, os títulos dos filhos, os títulos dos outros temas de nível 1 da mesma disciplina e as descrições com texto próprio que houver. Nunca `questoes.jsonl`, `folha_verdade.csv`, `assunto_origem` ou `disciplina_origem`.
   - **Saída:** uma ficha para o tema de nível 1 e uma para cada filho, com três campos:
     - `termos_distintivos`;
     - `nao_confundir_com`: lista de `(tema_id, pista)`, em que a pista diz o que indica este tema e não aquele;
     - `artigos`: lista de `(norma_id, artigo_inicial, artigo_final)`.
   - **Conferência automática:** todo `tema_id` é ativo e da mesma disciplina, todo `norma_id` existe no registro do `E19` e `artigo_inicial ≤ artigo_final`.
   - **Prompt restrito (rota A da pergunta 12):** os termos e as pistas não trazem número de precedente (súmula, ADI, HC, REsp, tema de repercussão geral, informativo); os termos não citam dispositivos (artigo, parágrafo, inciso, alínea), que ficam só no campo `artigos`, no nível do artigo; os termos são palavras que aparecem num enunciado, não afirmações de doutrina; na dúvida, o modelo omite.
   - **Filtro de citações sem LLM (rota B da pergunta 12):** aplicado ao montar `fichas.jsonl`, sobre os termos e as pistas, com as regras num arquivo de dados (`references/temas_enriquecidos/filtro_citacoes.json`). Sai o termo ou a pista que (i) cita precedente com número; (ii) cita lei com número que não está no registro do `E19`, pela gramática de citações do `E19`; ou (iii) cita artigo do CP ou do CPP fora de todas as faixas estruturais do `E30`. O que sai vai para `termos_removidos` e `pistas_removidas`, com a regra que o tirou, para a revisão ver e poder devolver. Os limites de quantidade valem para a resposta do modelo, antes do filtro. O filtro não pega erro de conteúdo (um limite de pena errado) nem parágrafo errado em lei sem texto versionado; isso fica para a revisão.
7. **Sem protótipos nem questões sintéticas** (decisão de Rafael de 17/12/2026, pergunta 4). As fichas não trazem enunciados, então não há filtro de memorização. O risco de o LLM levar para os termos a redação de provas que viu no treino fica coberto pelas conferências sem rótulos por coorte da etapa 1b.
8. **Revisão humana, como pede o case** (protocolo escolhido por Rafael em 17/12/2026, pela sugestão do Claude).
   - Conferências automáticas em todas as fichas (requisito 6), mais a conferência dos `artigos` contra as faixas oficiais do `E30`.
   - Rafael lê as `109` fichas de nível 1, com atenção ao campo `nao_confundir_com`, que é o que mais mexe na ordenação e o mais sujeito a erro.
   - Rafael lê uma amostra aleatória de `30` fichas de nível 2, estratificada por disciplina na proporção dos temas, com semente fixa. O tamanho foi fixado a priori pelo Claude, sem rótulos, para caber numa sessão de revisão.
   - Cada ficha registra o estado da revisão (`automatica`, `lida` ou `corrigida`) e a data; o que for corrigido à mão fica no próprio arquivo de dados.
   - **Destaques para a leitura (rota E da pergunta 12):** o notebook lista, por ficha a ler, os termos e as pistas com número, citação de norma ou de dispositivo (os pontos em que o piloto errou) e o que o filtro tirou, para a leitura começar por eles.
9. **Faixas oficiais sem LLM (`E30`).** O texto oficial do CP (Decreto-Lei 2.848/1940) e do CPP (Decreto-Lei 3.689/1941) é baixado uma vez, com fonte, data e SHA-256, para `references/normas/`. Fonte escolhida por Rafael em 17/12/2026 (pergunta 3): o texto compilado do Planalto (`del2848compilado` e `del3689compilado`). O download em si é confirmado com Rafael quando a etapa 1a começar.
   - Os títulos, capítulos e seções viram faixas de artigos.
   - As faixas são ligadas aos temas pelo texto normalizado do cabeçalho contra o título do tema, como o `link_to_topics` do `E19`, sem rótulos e sem `tema_id` no código Python.
   - "Art. N" sem lei: a lei sai de um arquivo de dados `disciplina_origem` → código (`Penal` e `Direito Penal` → CP; `Processo Penal` e `Direito Processual Penal` → CPP; leitura ampliada, escolhida por Rafael em 17/12/2026, pergunta 10), aplicado só quando a questão não cita outra lei e nunca em Legislação Especial, onde o artigo sem lei é ambíguo.
   - O `E31` usa as faixas oficiais, estruturais e rubricas (pergunta 11); os `artigos` das fichas do `E27` servem só de conferência, e a concordância entre os dois é tabelada.
10. **Calibração junto com o modelo.** Se o `E31` entrar, o τ é recalculado pela mesma regra (menor limiar com precisão pontual OOF ≥ 95%), medido em LOO aninhado. A calibração OOF por quintil é tabelada, como no `E16`.
11. **Proteção do `previsao.txt`** (membros de estatística e de ML).
    - As tabelas da etapa 4 usam a estimativa do LOO aninhado, com Wilson e Clopper–Pearson, e a cobertura separada por coorte.
    - A precisão na coorte recente é declarada como extrapolação, porque os 100 rótulos são do banco próprio.
    - O notebook lê os quatro números do cabeçalho do `previsao.txt` atual e relata as divergências com as tabelas, sem editar o arquivo, que continua escrito por Rafael.

## Plano

### Etapa 0 — diagnóstico, sem rótulos e sem gasto de α

- Conferência por código de cada número do Contexto (`assert`), inclusive a tabela de fatos sem rótulos e a do ganho mínimo detectável.
- Por coorte (`Q0001–Q0359` vs. `Q0360–Q0659`):
  - quantas questões têm o 1º colocado do campeão igual ao 1º colocado denso dentro do pool, elevado ao nível 1 (tamanho do subconjunto do `E32`);
  - quantas citam artigo com lei, quantas só "art. N" e quantas destas a regra do requisito 9 resolve;
  - quantas têm norma ligada ao 1º colocado.

### Etapa 1 — construção dos dados, sem rótulos

As faixas oficiais vêm primeiro, porque a revisão das fichas as usa para conferir os artigos.

- **1a, `E30`, faixas oficiais (aprovado por Rafael em 17/12/2026):**
  - **Build:** download versionado do texto compilado do Planalto, extração das faixas, ligação aos temas e resolução do "art. N" sem lei (requisito 9).
  - **Conferências sem rótulos:** temas ligados por lei e questões alcançadas, por coorte.
- **1b, `E27`, fichas contrastivas (LLM liberado por Rafael só no build, em 17/12/2026):**
  - **Build:** `109` chamadas, uma por tema de nível 1 (requisito 6), com `opencode-go/glm-5.3` pelo OpenCode Go (pergunta 9). Detalhes:
    - **Valores fixados antes:** modelo, variante, preços de lista, janela de 5 h, teto, paralelismo, tentativas e limites dos campos ficam em `references/temas_enriquecidos/config.json`, e os prompts em `prompt_sistema.md` e `prompt_usuario.md` na mesma pasta, todos versionados antes do build.
    - **Isolamento:** cada chamada roda numa pasta temporária vazia, com um agente sem ferramentas (permissões e políticas `deny`), para que o modelo veja só o prompt montado a partir de `temas.csv`. O Claude conferiu em 17/12/2026, com um arquivo plantado na pasta, que o agente não consegue lê-lo.
    - **Piloto primeiro:** `make fichas-piloto` roda `5` temas (um por disciplina, sorteado com semente fixa, mais o tema com mais subtemas, que testa a resposta mais longa) em `data/interim/fichas_piloto/`, e projeta o custo do build completo contra a janela de 5 h. Depois, `make fichas` roda os `109`.
    - **Validação e novas tentativas:** cada resposta passa pelas conferências automáticas do requisito 6 e pelos limites dos campos; se falhar, a chamada é refeita até o número máximo de tentativas, com os erros anexados ao prompt. Respostas válidas não são refeitas numa nova execução. Uma faixa de artigos com `norma_id` fora do registro do `E19` não provoca nova chamada: sai de `artigos` e fica em `artigos_fora_do_registro`, de modo que todo `norma_id` em `artigos` existe no registro.
    - **Teste de fumaça (Claude, 17/12/2026, sem rótulos):** uma chamada real num tema de Criminologia com 2 subtemas, numa pasta temporária, só para conferir o comando; as fichas foram descartadas. Mostrou dois pontos que mudaram o plano:
      - o `opencode` toma a pasta do projeto da variável `PWD`, não da pasta corrente; o script define `PWD` e confere, na sessão exportada, que ela rodou na pasta vazia com o agente sem ferramentas;
      - o `glm-5.3` gasta muito raciocínio: ~13–15 mil tokens e ~2,5 min por chamada, ~US$ 0,07 em preço de lista para 3 fichas. Isso projeta ~US$ 9 para o build completo, acima da estimativa da pergunta 9, mas ainda dentro da janela de US$ 40. O teto foi revisto para US$ 30, o paralelismo para 8 e o tempo limite por chamada para 30 min; o piloto refaz a projeção.
    - **Saída:** `fichas.jsonl` (uma linha por ficha, com o estado da revisão do requisito 8), `respostas/` (texto bruto, sessão, tokens e tempo de cada chamada) e `proveniencia.json` (modelo devolvido pela sessão, versão do `opencode`, SHA-256 dos prompts, da configuração, dos dados de entrada e das saídas).
  - **Piloto interrompido e correções (17/12/2026, pergunta 12):** o primeiro piloto foi interrompido depois de `4/5` temas, todos válidos na 1ª tentativa. Na leitura de duas fichas, o Claude achou citações erradas com aparência correta (Súmula 504 do STJ, que é de direito civil; ADI 1571 no lugar da Súmula Vinculante 24; Lei 11.713/2008 ao lado da 11.719/2008; evasão de divisas atribuída à Lei 8.383/91) e erros de conteúdo (pena mínima de 1 ano como requisito do rito sumário; § 2º no lugar do § 4º no art. 1º da Lei 9.613/98). Rafael escolheu as rotas A, B e E (requisitos 6 e 8); o piloto roda de novo com o prompt novo antes do build completo. As respostas antigas não são reaproveitadas, porque o SHA-256 dos prompts mudou.
  - **Build interrompido por um erro do script (17/12/2026):** às 13h53, 8 chamadas ficaram ~26 min sem resposta até o provedor derrubar a conexão (`ECONNRESET`); o `opencode` refez cada uma na mesma sessão, com sucesso. A tentativa que caiu fica na sessão sem `tokens`, e o script, sem tratar esse caso, parou de gravar respostas enquanto as chamadas seguiam. O Claude parou o build às 14h29 com `19/109` temas gravados; `22` respostas válidas se perderam (~US$ 1,84 em preço de lista, mais o consumo não medido das tentativas que caíram). Correções do Claude: a resposta é a da última mensagem sem erro e as tentativas que caíram ficam em `erros_transporte` (contadas na proveniência, consumo não medido); a falha de uma chamada vira nova tentativa e nunca para o build; um erro fora disso cancela as chamadas pendentes em vez de deixá-las gastar; o log sai sem buffer. O build retoma dos `19` temas gravados.
  - **Conferências:** as automáticas do requisito 6, o filtro de citações (contagem do que saiu, por regra), a concordância dos `artigos` com as faixas do `E30` e a revisão do requisito 8.
  - **Conferências sem rótulos nas `659`, por coorte:** concentração do 1º colocado de um BM25 só sobre o campo das fichas (HHI, temas com mais de 10% das questões), como no `E23`.
  - **Tabela de custo:** tempo e custo do build.

### Etapa 2 — `E31`, modelo final pré-registrado

- **Preparação:**
  - reprodução dos atributos isolados (requisito 4);
  - `σ_Δ` observado de cada um e ganho mínimo detectável a `α = 0,05`.
- **Modelo:** `E12` com os atributos do requisito 3, registrado como `Model` e comparado com `make comparar`.
- **Desfecho primário e salvaguarda:** requisito 2.
- **Conferências:**
  - coeficientes estáveis entre as dobras do LOO;
  - KS por coorte dos escores e das margens (requisito 7 da Spec 004);
  - sensibilidades descritivas do requisito 3.

### Etapa 3 — `E32`, porta de concordância

- **Subconjunto:** questões em que o 1º colocado do modelo vigente (o campeão, ou o `E31` se entrar) é também o 1º colocado denso dentro do pool, elevado ao nível 1. A visão densa é fixada a priori: o cosseno com a ficha do `E27` se ela existir, senão o do `E25`.
- **Regra de decisão:**
  - fora do subconjunto, vale o τ vigente;
  - dentro dele, vale um `τ_conc ≤ τ`, o menor que mantém a precisão pontual OOF total ≥ 95%.

  É `1` parâmetro, escolhido dentro de cada dobra do LOO aninhado.
- **Regra própria de entrada, sem α** (versão estrita, escolhida por Rafael em 17/12/2026 pela sugestão do Claude; mesma forma da regra do `E24`): no LOO aninhado no alvo de 95%, a porta não acrescenta nenhum erro e publica pelo menos uma questão a mais que o modelo vigente. Além disso, a fração do subconjunto não difere entre o banco e as recentes (Fisher, sem rótulos). A versão é estrita porque o `τ_conc` é escolhido num subconjunto pequeno dos rótulos, a peça mais sujeita a sobreajuste.

### Etapa 4 — tabelas do `previsao.txt` e próximos candidatos

- Se o classificador de produção mudar, refazer as tabelas da [etapa 4 da Spec 004](004-calibracao-e-decisao.md#etapa-4--tabelas-para-o-previsaotxt) com o requisito 11, o viés de seleção declarado e o tempo e custo do build do `E27`, com hash do `publicacao.csv` antes e depois.
- Em qualquer caso, relatar as divergências entre o cabeçalho do `previsao.txt` e as tabelas vigentes (requisito 11).
- Listar os próximos candidatos de cobertura com o que esta spec mediu (por exemplo, um bi-encoder maior sobre as fichas), para a próxima spec. A frente de cobertura continua aberta (decisão de Rafael de 17/12/2026, pergunta 7).

## Tarefas

Uma etapa por vez. A spec é uma proposta: Rafael decide se a aprova e indica quando começar.

- [x] Etapa 0: conferência do Contexto, ganho mínimo detectável e contagens sem rótulos por coorte (aprovada por Rafael em 17/12/2026; [resultados](#etapa-0-17122026)).
- [x] Etapa 1a: `E30`, faixas oficiais de artigos do CP e do CPP e resolução do "art. N" sem lei (aprovada por Rafael em 17/12/2026; código promovido para `desafio_vde/article_ranges.py` e `make faixas`; [resultados](#etapa-1a-17122026)).
- [ ] Etapa 1b: `E27`, fichas contrastivas por LLM, conferências e revisão.
- [ ] Etapa 2: `E31`, reprodução dos atributos isolados e teste único do modelo final.
- [ ] Etapa 3: `E32`, porta de concordância com `τ_conc` no LOO aninhado.
- [ ] Etapa 4: tabelas do `previsao.txt` (se o campeão mudar), divergências do cabeçalho e próximos candidatos de cobertura.
- [ ] Ao fim: código aprovado promovido ao pacote, hash de `publicacao.csv` conferido antes e depois, `AGENTS.md` e `Resultados` atualizados.

## Critérios de conclusão

- `E31` tem o desfecho primário, o p-valor contra `0,05`, a salvaguarda no 1º colocado e o rótulo "entrou", "inconclusivo" ou "descartado".
- `E32` tem o resultado da regra própria e o rótulo "entrou" ou "não entrou".
- `E27` e `E30` estão construídos, com fonte, modelo, prompt, data e hash registrados, conferências e revisão documentadas.
- A cobertura nos três alvos do LOO aninhado está registrada para cada componente, com Wilson e Clopper–Pearson e por coorte nas `559`.
- `make publicacao` regenera o `publicacao.csv` sem modelo de linguagem, com hash antes e depois de cada troca.
- `AGENTS.md` atualizado e as escolhas de Rafael registradas na seção `Resultados` desta spec.

## Perguntas em aberto

Rafael respondeu as perguntas 1 a 12 em 17/12/2026 (registro em `Resultados`); a 13 está em aberto:

1. ~~**Liberar LLM no build das fichas (`E27`)?**~~ **Sim**, só no build, com modelo forte por API paga, versão fixada e teto de gasto rígido (sugestão do Claude). A API paga foi trocada pela assinatura do OpenCode Go na pergunta 9.
2. ~~**Regra de entrada do `E31`?**~~ **(b):** `α = 0,05` numa comparação, com a salvaguarda no 1º colocado (sugestão do Claude).
3. ~~**Faixas oficiais (`E30`)?**~~ **Sim**, do texto compilado do Planalto. O "art. N" sem lei é resolvido pela `disciplina_origem` (`Penal` → CP, `Processo Penal` → CPP), só quando a questão não cita outra lei e nunca em Legislação Especial (sugestão do Claude).
4. ~~**Protótipos?**~~ **Nenhum** (sugestão do membro de RI e do Claude).
5. ~~**Revisão das fichas?**~~ Conferências automáticas em todas, conferência dos artigos contra o `E30` e leitura das `109` fichas de nível 1 e de uma amostra de `30` de nível 2 (sugestão do Claude; requisito 8).
6. ~~**Regra própria do `E32`?**~~ **Versão estrita:** `0` erros a mais, pelo menos `1` publicada a mais e sem diferença entre coortes (sugestão do Claude).
7. ~~**Encerrar a frente de cobertura nesta spec?**~~ **Não**, contra a sugestão do membro de estatística e do Claude: a cobertura continua entre o que mais importa melhorar.
8. ~~**Ordem?**~~ **Construção dos dados primeiro** (sugestão dos membros de ML e de RI e do Claude).
10\. ~~**Leitura da tabela `disciplina_origem` → código do requisito 9?**~~ **Ampliada** (Rafael, 17/12/2026, pela sugestão do Claude). Contexto da pergunta: o requisito escrevia `Penal` → CP e `Processo Penal` → CPP, mas `disciplina_origem` traz `Penal` (27 questões) e `Direito Penal` (279), `Processo Penal` (246) e `Direito Processual Penal` (1). Opções: *literal*, só os valores `Penal` e `Processo Penal`; *ampliada*, também `Direito Penal` e `Direito Processual Penal`, os sinônimos que o `IN_TREE_DISCIPLINE_MAP` da Spec 001 já trata assim. O Claude sugeriu a ampliada, porque a literal deixa de fora a maior parte das questões de Penal. A seção 6a do notebook conta as duas, a literal só para comparação.
11\. ~~**Variante das faixas do `E30` que o `E31` usa?**~~ **Estrutural + rubricas** (Rafael, 17/12/2026, pela sugestão do Claude). A escolha era entre *estrutural* (títulos, capítulos e seções, como escreve o requisito 9) e *estrutural + rubricas* (os títulos curtos antes dos artigos, como `Homicídio simples`, que alcançam temas de nível 2 que nenhum capítulo nomeia). Na etapa 1a, a variante com rubricas ligou `121/183` temas do CP (contra `61/183`) e `45/137` do CPP (contra `44/137`), e alcançou `47/659` questões (contra `44/659`).

13\. **As pistas entram nos atributos do `E27`?** (em aberto; Rafael, 17/12/2026, deixou para depois, caso as métricas não satisfaçam). O requisito 3 diz "campo da ficha" (BM25) e "texto da ficha" (denso), sem dizer se as pistas de `nao_confundir_com` entram. Por construção, a pista de uma ficha traz o vocabulário do tema vizinho ("Lei 9.099, transação penal → sumaríssimo", na ficha do sumário), e nem o BM25 nem o e5 leem a negação, então esse vocabulário contaria a favor do tema errado. Opções levantadas pelo Claude: (a) só os termos nos dois atributos (sugestão do Claude, sem rótulos); (b) termos no BM25 e termos + pistas no denso; (c) termos + pistas nos dois. Observação do Claude: a etapa 2 precisa de uma leitura fixada antes de rodar; trocar de leitura depois de ver as métricas é uma segunda comparação, fora do requisito 2, a declarar como viés de seleção (requisito 6 da Spec 004).

12\. ~~**Como corrigir as citações erradas das fichas do piloto?**~~ **A + B + E** (Rafael, 17/12/2026, pela sugestão do Claude): prompt mais restrito (A), filtro de citações sem LLM (B) e destaques na revisão humana (E); ver requisitos 6 e 8. Opções em aberto para uma próxima spec: (C) pôr no prompt o texto dos artigos do CP e do CPP ligados ao tema pelo `E30`; (D) segunda passada do LLM conferindo as fichas, não recomendada pelo Claude por dobrar o gasto e repetir os pontos cegos do mesmo modelo.

9\. ~~**Modelo e teto de gasto do build do `E27`?**~~ **`opencode-go/glm-5.3` (variante `default`) pelo OpenCode Go, chamado pelo CLI `opencode run`; o teto é a assinatura de US$ 10/mês com o saldo avulso desligado, e o build completo tem de caber numa janela de 5 h** (Rafael, 17/12/2026). Como se chegou aí:
   - **Sugestão inicial do Claude, recusada por Rafael pelo custo:** Claude Opus 5.5 pela API da Anthropic, com Batch, ~US$ 8 por build e teto de US$ 40.
   - **Rota escolhida por Rafael:** OpenCode Go, que ele preferiu, com o build cabendo numa janela de 5 h, o mais rápido possível.
   - **Modelo, sugestão do Claude escolhida por Rafael:** `glm-5.3`. A janela de 5 h é 20% do limite mensal de cada modelo, e o de `glm-5.3` é US$ 200 no plano Go, o que dá US$ 40 por janela. Um build completo custa ~US$ 3,24 em preço de lista, `8%` da janela. As alternativas mais fortes (`glm-5.4`, `qwen4-max`, `grok-4.7`) têm janela de US$ 3 e não cabem; `kimi-k3.1-pro` usaria `59%` e não caberia se o consumo fosse o dobro do estimado.
   - **Estimativa do Claude, sem rótulos, a partir de `temas.csv`:** `109` chamadas, `371` fichas (`3,4` por chamada, até `17`), ~`0,27` M tokens de entrada e ~`0,4–0,65` M de saída, com raciocínio. Os preços são os da lista pública de modelos do OpenCode Go, consultada em 17/12/2026. O piloto mede o consumo real antes do build completo.

## Resultados

### Escolhas de Rafael (17/12/2026)

- **17/12/2026:** liberou o LLM só no build das fichas contrastivas (`E27`), com modelo forte por API paga, versão fixada e teto de gasto rígido (sugestão do Claude); o modelo e o teto exatos ficam para a pergunta 9.
- **17/12/2026:** escolheu a regra de entrada (b) para o `E31`: `α = 0,05` numa comparação, com a salvaguarda no 1º colocado (sugestão do Claude, sobre opção do membro de estatística).
- **17/12/2026:** aprovou construir as faixas oficiais (`E30`) a partir do texto compilado do Planalto, com o "art. N" sem lei resolvido por arquivo de dados (`Penal` → CP, `Processo Penal` → CPP), só sem outra lei citada e nunca em Legislação Especial (sugestão do Claude).
- **17/12/2026:** decidiu não gerar protótipos nem questões sintéticas (sugestão do membro de RI e do Claude).
- **17/12/2026:** adotou o protocolo de revisão do requisito 8 (sugestão do Claude).
- **17/12/2026:** adotou a versão estrita da regra própria do `E32` (sugestão do Claude).
- **17/12/2026:** manteve a frente de cobertura aberta depois desta spec, contra a sugestão do membro de estatística e do Claude, porque a cobertura continua entre o que mais importa melhorar.
- **17/12/2026:** decidiu construir os dados (etapa 1) antes do `E31` (sugestão dos membros de ML e de RI).
- **17/12/2026:** mandou iniciar a etapa 0.
- **17/12/2026:** rodou a etapa 0, aprovou-a e mandou iniciar a etapa 1a.
- **17/12/2026:** confirmou o download do texto compilado do CP e do CPP no Planalto (requisito 9).
- **17/12/2026:** rodou a etapa 1a e aprovou-a; a variante das faixas (pergunta 11) ficou em aberto.
- **17/12/2026:** escolheu a variante estrutural + rubricas das faixas do `E30` para o `E31` (pergunta 11), pela sugestão do Claude.
- **17/12/2026:** escolheu a leitura ampliada da tabela `disciplina_origem` → código do requisito 9 (`Penal` e `Direito Penal` → CP; `Processo Penal` e `Direito Processual Penal` → CPP), pela sugestão do Claude (pergunta 10).
- **17/12/2026:** recusou o build das fichas por API paga (Claude Opus 5.5, sugestão do Claude), por não ter verba para isso, e preferiu o OpenCode Go (pergunta 9).
- **17/12/2026:** exigiu que o build completo caiba numa janela de 5 h do OpenCode Go e fique pronto o mais rápido possível (pergunta 9).
- **17/12/2026:** escolheu `opencode-go/glm-5.3` para o build das fichas, pela sugestão do Claude, e mandou escrever a etapa 1b (pergunta 9).
- **17/12/2026:** mandou o Claude rodar o piloto das fichas, que parou depois de `4/5` temas.
- **17/12/2026:** escolheu as rotas A (prompt restrito), B (filtro de citações sem LLM) e E (destaques na revisão), pela sugestão do Claude, contra as citações erradas vistas no piloto; C e D ficam em aberto (pergunta 12).
- **17/12/2026:** rodou-se o novo piloto (`5/5` temas válidos na 1ª tentativa); Rafael perguntou se os erros de conteúdo das fichas afetam as métricas e deixou para depois, caso as métricas não satisfaçam, a decisão sobre as pistas entrarem nos atributos do `E27` (pergunta 13).

### Resultados medidos

#### Etapa 0 (17/12/2026)

Rafael rodou o notebook e aprovou a etapa. As `71` afirmações conferidas passaram (`3` constantes, `14` da produção, `15` do funil do `E12` e do campeão, `9` dos temas, `16` do ganho mínimo detectável, `14` fatos sem rótulos): o Contexto vale como está. Não há código novo a promover: a regra do "art. N" sem lei vira arquivo de dados e código na etapa 1a.

- **Ganho mínimo detectável:** a simulação (`4000` repetições, diferenças normais) deu poder `0,793`, `0,788` e `0,782` a `α = 0,05`, `0,05/3` e `0,05/8`, todos a `0,03` de `0,80`. Com o `σ_Δ = 0,2509` do `E16`, o ganho mínimo a `α = 0,05` é `0,072` nats, contra `−0,0094` (`E21`) e `−0,0118` (`E23`).
- **Artigos (`659` questões):**

| Coorte | Artigo com lei | Só "art. N" | Resolvidas (literal) | Resolvidas (ampliada) |
| --- | --- | --- | --- | --- |
| Banco (`Q0001–Q0359`) | `29/359` (`8,1%`) | `29/359` (`8,1%`) | `5` | `16` |
| Recentes (`Q0360–Q0659`) | `21/300` (`7,0%`) | `15/300` (`5,0%`) | `3` | `13` |
| Total | `50/659` (`7,6%`) | `44/659` (`6,7%`) | `8` | `29` |

  **Correção do alcance (Claude, 17/12/2026):** a conclusão automática do notebook soma as `29` resolvidas às `50` com artigo de qualquer lei (`79/659 = 12,0%`), mas as faixas do `E30` só cobrem o CP e o CPP. Das `50`, `29` têm artigo do CP ou do CPP; as resolvidas não têm artigo com lei, então os dois grupos são disjuntos, e o alcance do `E30` com a leitura ampliada é de no máximo `29 + 29 = 58/659` (`8,8%`). A etapa 1a mede esse alcance por coorte com `assert`.
- **Subconjunto do `E32`** (1º colocado do campeão igual ao 1º denso do `E25` no pool): `226/559` (`40,4%`) avaliadas, banco `102/259` (`39,4%`) contra recentes `124/300` (`41,3%`), Fisher `p = 0,6661`; rotuladas (LOO) `44/100`.
- **Norma ligada ao 1º colocado:** `60/559` (`10,7%`) avaliadas, banco `22/259` (`8,5%`) contra recentes `38/300` (`12,7%`), Fisher `p = 0,1319`; rotuladas (LOO) `12/100`.

#### Etapa 1a (17/12/2026)

Rafael rodou o notebook e aprovou a etapa. Todas as conferências passaram (fontes e dados, estrutura dos códigos e alcance).

**Download (17/12/2026, confirmado por Rafael):** texto compilado do Planalto, guardado com os bytes exatos (`cp1252`, CRLF; `.gitattributes` marca os arquivos como `-text`) e com a proveniência em `references/normas/planalto/proveniencia.json`.

| Arquivo | Bytes | `Last-Modified` | SHA-256 |
| --- | --- | --- | --- |
| `del2848compilado.htm` (CP) | `684.080` | 09/12/2026 | `824ab1d1…f431d6f` |
| `del3689compilado.htm` (CPP) | `908.608` | 07/08/2026 | `3ea67947…10d3133` |

Arquivos de dados novos: `references/normas/codigos_planalto.csv` (código, arquivo, URL e disciplina da árvore) e `references/normas/artigo_sem_lei.csv` (leitura ampliada da pergunta 10). 
**Estrutura extraída** (sem texto riscado; artigos em ordem estritamente crescente e todos dentro de um cabeçalho estrutural):

| Código | Artigos | Faixa | Números ausentes | Cabeçalhos estruturais | Rubricas |
| --- | --- | --- | --- | --- | --- |
| CP | `434` | `1`–`361` | nenhum | `88` (`1` capítulo vetado, sem artigo) | `373` |
| CPP | `846` | `1`–`811` | `194`, `557`–`560`, `562`, `611` (revogados que somem do texto compilado) | `119` | `4` |

**Temas ligados** (regra da seção 9 do notebook, dentro da disciplina de cada código):

| Código | Variante | Temas ligados / na disciplina | Nível 1 | Nível 2 | Ligações |
| --- | --- | --- | --- | --- | --- |
| CP | estrutural | `61/183` | `24` | `37` | `75` |
| CP | estrutural + rubricas | `121/183` | `28` | `93` | `184` |
| CPP | estrutural | `44/137` | `9` | `35` | `81` |
| CPP | estrutural + rubricas | `45/137` | `9` | `36` | `82` |

**Alcance nas `659`** (`0` questões citam artigo inexistente no código):

| Coorte | Artigo do CP/CPP com lei | Só "art. N" resolvido | Algum artigo do CP/CPP | Com tema ligado (estrutural) | Com tema ligado (+ rubricas) |
| --- | --- | --- | --- | --- | --- |
| Banco (`Q0001–Q0359`) | `12/359` | `16/359` | `28/359` (`7,8%`) | `23/359` (`6,4%`) | `24/359` (`6,7%`) |
| Recentes (`Q0360–Q0659`) | `17/300` | `13/300` | `30/300` (`10,0%`) | `21/300` (`7,0%`) | `23/300` (`7,7%`) |
| Total | `29/659` | `29/659` | `58/659` (`8,8%`) | `44/659` (`6,7%`) | `47/659` (`7,1%`) |

A fração das avaliadas com tema ligado não difere entre o banco e as recentes (Fisher `p = 0,6074` estrutural; `p = 0,4045` com rubricas).

**`artigo_no_candidato` no pool e no 1º colocado do campeão:**

| Variante | Grupo | Atributo > 0 no pool | Atributo > 0 no 1º colocado |
| --- | --- | --- | --- |
| estrutural | banco, avaliadas | `15/259` | `9/259` |
| estrutural | recentes, avaliadas | `20/300` | `11/300` |
| estrutural | rotuladas (LOO) | `8/100` | `7/100` |
| + rubricas | banco, avaliadas | `15/259` | `10/259` |
| + rubricas | recentes, avaliadas | `22/300` | `12/300` |
| + rubricas | rotuladas (LOO) | `9/100` | `7/100` |

**Promoção (17/12/2026):** `desafio_vde/article_ranges.py` (leitura conferida dos textos, extração das faixas, ligação aos temas, artigos citados, `bare_article_code` e `artigo_no_candidato`), `scripts/build_faixas.py` e `make faixas`, que grava `references/normas/faixas_artigos.csv` (`583` faixas com artigo, as duas variantes juntas, coluna `grupo`). A ligação aos temas é recalculada de `temas.csv` a cada uso, como a do `E19`. O notebook importa o pacote e confere por `assert` que reproduz a execução aprovada. `publicacao.csv` não muda: SHA-256 `22cefd81…ca0402` antes e depois.
