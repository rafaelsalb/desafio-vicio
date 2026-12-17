# Spec 009: margem de segurança do alvo de precisão

| Campo | Valor |
| --- | --- |
| Status | **Concluída** em 17/12/2026: Rafael manteve o alvo de 95%; etapa 2 não roda, produção e `publicacao.csv` inalterados |
| Criada em | 17/12/2026 |
| Origem | Pedida por Rafael em 17/12/2026, depois do encerramento da [Spec 008](008-confianca-e-rotulos-recentes.md) sem rótulos novos |
| Notebook | `notebooks/1.8-ra-spec009-margem-seguranca.ipynb` |
| Depende de | [Spec 008](008-confianca-e-rotulos-recentes.md) (encerrada; o campeão `e17-dup-title` segue em produção) |
| Relacionada a | [Spec 004](004-calibracao-e-decisao.md) (LOO aninhado, etapa 4: tabelas do `previsao.txt`), [Spec 007](007-cobertura.md) (etapa 4: divergências do `previsao.txt`), etapa 4 da Spec 008; seções 3 e 7 do [PDF do case](../../data/raw/case-ia-classificacao-de-topicos.pdf) |

## Contexto

- **A régua** (seção 3 do PDF): das publicadas, pelo menos 95% certas; respeitada a condição, quanto mais publicar, melhor. A seção 7 também avalia quanto o `previsao.txt` acerta o resultado.
- **Produção hoje** (`e17-dup-title`, alvo interno de 95%, τ `0,8836`): `92/559` publicadas. No LOO aninhado a 95%, `22/23` certas (Wilson `[79,0%, 99,2%]`).
- **Mirar exatamente 95% dá chances parecidas de ficar abaixo da régua.** Só pela amostragem, com `92` publicadas e precisão verdadeira de `95%`, o desvio-padrão da precisão realizada é `≈ 2,3` pontos, e a chance de ela ficar abaixo de 95% (`≤ 87` certas) é `≈ 49%`. A isso se soma a incerteza sobre a própria precisão verdadeira, estimada com cerca de `23` publicadas rotuladas.
- **Sem rótulos novos** (Spec 008), não há como testar um modelo novo. Escolher um alvo interno mais alto é uma decisão sobre o risco, que pode ser medida descritivamente nos `100` rótulos, sem trocar o modelo.
- **A régua do case não muda:** um alvo interno de 96% ou 97% só torna o τ mais exigente; a precisão prometida no `previsao.txt` continua sendo julgada contra 95%.

## Objetivo

Medir, para o campeão vigente, a troca entre o alvo interno de precisão e duas coisas: a cobertura projetada nas `559` e a chance de a precisão realizada ficar abaixo de 95%. Rafael escolhe o alvo a partir dessa tabela, ou mantém 95%.

## Fora do escopo

- Baixar o alvo abaixo de 95%.
- Trocar o modelo (o `E31`/`E34` da Spec 008 não foi testado, e sem rótulos novos não há como).
- Rótulos novos e qualquer chamada a LLM.
- Editar o `previsao.txt`, que continua escrito por Rafael. O notebook relata as divergências.

## Requisitos

1. **Protocolo.** Mesmo LOO aninhado da [Spec 004](004-calibracao-e-decisao.md#requisitos). Tudo é descritivo: não há teste, só uma tabela para decidir.
2. **Grade de alvos, fixada antes de rodar:** `95%`, `96%`, `97%`, `98%`. Passos de um ponto, da régua até 98%. Com `MIN_TRAIN_PUB = 10` e cerca de `20` publicadas rotuladas, 96–98% tendem a exigir zero erros no topo, então alvos vizinhos podem dar o mesmo τ. O notebook mostra quantos τ distintos a grade produz, em vez de esconder o colapso.
3. **Por alvo, sem trocar o modelo** (`e17-dup-title`, mesma regra A de produção, `calibrate_threshold` com o alvo da grade):
   - LOO aninhado (`nested_folds` + `nested_selective_eval`): publicadas, certas, erros (tema e fora), precisão com Wilson e Clopper–Pearson, τ mediano;
   - τ de produção e projeção nas `559`: publicadas por coorte, com Fisher entre o banco e as recentes;
   - cobertura projetada e número esperado de certas nas `559`.
4. **Risco de ficar abaixo da régua, por alvo.**
   - A precisão verdadeira `p` das publicadas recebe a posterior `Beta(k + ½, n − k + ½)` (Jeffreys, *a priori*), com `k/n` as certas/publicadas do LOO aninhado naquele alvo. Usa o aninhado, e não o LOO no τ de produção, porque o τ escolhido no mesmo LOO é otimista.
   - A precisão realizada nas `N` publicadas da projeção segue a beta-binomial dessa posterior, e o risco é `P(certas / N < 0,95)`.
   - **Sensibilidade:** a mesma conta com `k/n` do LOO no τ de produção (otimista), ao lado.
   - **Limites declarados no notebook:** supõe que as publicadas rotuladas representam as publicadas avaliadas; nas recentes isso é extrapolação, porque nenhuma recente tem rótulo (Spec 008). E o `n` é pequeno, então o risco tem ele mesmo bastante incerteza.
5. **Resumo da tabela:** para cada alvo, cobertura e certas esperadas contra o risco, a troca marginal em relação a 95% e o número de τ distintos. Não escolhe o alvo.
6. **Se Rafael trocar o alvo:** o novo valor entra no pacote como uma constante própria de produção (`PUBLICATION_TARGET` em `desafio_vde/modeling/predict.py`, usada por `classify_with` e `make publicacao`, com a opção `--target`), com o SHA-256 do `publicacao.csv` antes e depois. `TARGET_PRECISION = 0,95` continua sendo a régua do case: é o padrão de `calibrate_threshold`, `select_threshold_for_target` e `train_report`, e os notebooks `1.2` a `1.7` dependem dele. As tabelas do `previsao.txt` (etapa 4 da Spec 004, requisito 11 da Spec 007) são refeitas para o novo τ, e o notebook relata as divergências com o texto atual.

## Plano

### Etapa 1 — tabela da margem

- Tabela por alvo (requisitos 2 a 4), τ distintos e resumo (requisito 5).
- Rafael escolhe o alvo, ou mantém 95%.

### Etapa 2 — produção e `previsao.txt` (só se o alvo mudar)

- Requisito 6: `PUBLICATION_TARGET` e `--target` no pacote, `TARGET_PRECISION` inalterado, hash do `publicacao.csv` antes e depois, tabelas do `previsao.txt` e divergências.

## Tarefas

Uma etapa por vez, depois da aprovação de Rafael.

- [x] Etapa 1: tabela da margem por alvo, risco e resumo; escolha de Rafael.
- [ ] ~~Etapa 2 (se o alvo mudar): `PUBLICATION_TARGET` no pacote, `publicacao.csv` com hash antes e depois, tabelas do `previsao.txt`.~~ Não roda: o alvo ficou em 95%.
- [x] Ao fim: `Resultados` atualizados.

## Critérios de conclusão

- A tabela por alvo está registrada, com cobertura projetada, certas esperadas, risco (aninhado e sensibilidade) e τ distintos.
- A escolha de Rafael está em `Resultados`.
- Se o alvo mudou: `make publicacao` regenera o `publicacao.csv` sem modelo de linguagem, com hash antes e depois, e as tabelas do `previsao.txt` refletem o novo τ.

## Perguntas em aberto

1. **Grade `95–98%`?** Sugestão: sim. Acima de 98%, com cerca de `20` publicadas rotuladas, o τ só pode ser "zero erros", como em 97–98%.
2. **Prior da posterior?** Sugestão: Jeffreys (`Beta(½, ½)`), o padrão para uma proporção sem informação prévia; a uniforme (`Beta(1, 1)`) entra como sensibilidade se Rafael quiser.
3. **Critério para escolher o alvo?** A spec não fixa nenhum: Rafael decide pela tabela. Para referência, sugestão: considerar o menor alvo com risco aninhado `≤ 20%`, um valor ilustrativo sem justificativa estatística própria, que Rafael pode trocar ou ignorar.
4. **Medir também o `E34` (*listwise*)?** Sugestão: não. Ele não foi testado (Spec 008), e escolher entre modelo e alvo nos mesmos `100` rótulos voltaria ao problema que a Spec 008 tentou evitar.

## Resultados

- **17/12/2026:** Rafael aprovou a spec, com o alvo de produção separado da régua do case (`PUBLICATION_TARGET`, requisito 6).
- **17/12/2026:** pediu que o Claude começasse a etapa 1.

### Etapa 1 — tabela da margem (17/12/2026)

Rodada pelo Claude (notebook `1.8`, ~1 min).

| Alvo | τ | Aninhado: certas/publicadas | LOO no τ | Publicadas nas 559 (banco/recentes) | Certas esperadas | Risco < 95% (aninhado) | Risco (otimista) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 95% | `0,8836` | `22/23` | `22/23` | `92` (`40`/`52`) | `86,2` | `50,1%` | `50,1%` |
| 96–98% | `0,9299` | `18/19` | `17/17` | `67` (`30`/`37`) | `62,0` | `54,6%` | `18,5%` |

- **A grade colapsa em `2` τ:** com ~20 publicadas rotuladas, qualquer alvo acima de 95% vira "zero erros no topo", e 96%, 97% e 98% dão o mesmo τ.
- **O alvo mais alto custa cobertura sem comprar segurança mensurável:** `25` publicadas a menos (`16,5%` → `12,0%`, ~`24` certas esperadas a menos). O risco honesto (aninhado) não cai, `50%` → `55%`, porque o erro do LOO aninhado continua acima do τ mais alto (`18/19`). Só o risco otimista cai (`18,5%`), e ele vem do τ escolhido nos mesmos rótulos.
- **Mirar 95% é uma moeda:** com a precisão estimada em torno de 95%, a chance de a precisão realizada ficar abaixo da régua é ~`50%` em qualquer alvo da grade. Com 100 rótulos, os dados não distinguem os dois τ.
- Coorte: sem diferença de taxa de publicação entre o banco e as recentes em nenhum τ (Fisher `p ≥ 0,57`).
- **17/12/2026:** Rafael manteve o alvo interno de 95% e encerrou a spec. `PUBLICATION_TARGET` não foi criado; produção e `publicacao.csv` inalterados.
