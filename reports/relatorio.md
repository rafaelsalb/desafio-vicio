# Relatório Técnico — Classificação de Tópicos (Case Método VDE)

## a) O sistema e o que foi testado e descartado

O sistema em produção (`e34-null-lex`, `make publicacao`, **`~1,3 s`** com cache em disco e **`~4,2 s`** sem cache em CPU, zero LLM na inferência) decide em quatro camadas determinísticas:

1. **Higiene (`desafio_vde/features.py`):** parser HTML que descarta `<style>`, `<script>` e `<xml>` (`~2,1 KB` de CSS em `Q0099`), corrige `\n`/`\t`/`\r` literais (`106` questões com palavras coladas como `npublico`) e artefatos de PDF/OCR, e exclui `2` nós inativos (restam `375` ativos: `4` L0, `109` L1, `262` L2), revelando **`9` pares** de títulos duplicados entre disciplinas (*Estatuto/Estaturo do Idoso*). `alternativas` mantêm peso `1,0` e `comando` é concatenado sem peso próprio (cai de `71,9%` no banco para `0,0%` nas recentes).
2. **Recuperação híbrida + recuo ao nível 1 (`E4 + E8 RRF + E1a`):** cada tema L1 é indexado por seu caminho mais os títulos dos filhos (`E4`). `BM25+ word (1,2)`, `BM25+ char_wb (3,5)` (`k1=1,2; b=0,75`, IDF conjunto) e `TF-IDF char_wb (3,5)` são fundidos via RRF (`k=60`) e agregados por máximo ao nível 1 (`E1a`). Em todos os `24.104` pares questão × subtema, L2 nunca acerta quando L1 erra, enquanto L1 zera erros entre irmãos. O pool top-15 L1 atinge **`89/92 (96,7%)`** de revocação.
3. **Reordenador *listwise* enxuto (`e34-null-lex`, `models.py`):** softmax L2 (`C=1,0` fixo) sobre os `15` candidatos mais **`1` logit escalar nulo absorvente (`s0 = 3,2829`)** com **`6` atributos sem ID de tema**: z-scores por questão dos `3` sinais do pool (`z_bm25_word12`, `z_bm25_char`, `z_tfidf_e4`), `raw_tfidf_e4`, `disc_signal` (`+1`/`0`/`-1` via `IN_TREE_DISCIPLINE_MAP`) e **`z_bm25_ficha`** (`BM25+ word (1,1)` sobre `termos_distintivos` revisados das `371` fichas em `fichas.jsonl`, geradas offline com `glm-5.3` vendo só `temas.csv` + `E19`, filtradas por `filtro_citacoes.json` e marcadas `revisao="lida"` por Rafael em `2026-12-17`). Em LOO: **`74/92` top-1**, **`88/92` top-5**, log-loss OOF **`0,4742`** (vs. `58/92` e `0,5786` do `e12-reranker`, Wilcoxon `p = 0,017`).
4. **Decisão e `4` guardrails (`0` parâmetros):** publica se `p_top1 ≥ 0,8828` (calibrado para `PUBLICATION_TARGET = 0,96`) e não cair nas travas de `revisar`: (i) `<img>` (`Q0641`, `0,98`); (ii) `disciplina_origem` vazia/fora (`16/559`, incl. `10` Direito Militar `— sugerir fora`); (iii) conflito de disciplina (`28/559`; `15,8%` vs. `65,4%` acerto); (iv) título duplicado sem confirmação (`E17`, `22/559`).

| Ideia testada e descartada | Resultado medido | Motivo do descarte |
| --- | --- | --- |
| `E2` prior / `E1c` soma esperada | Piorou top-1 (`E2`); `AUROC=0,487` (`E1c`) | Viés de raspagem e inflação por `n_filhos` |
| `E6` reduzir `alternativas` (`0,0`/`0,5`) | Top-1 `56 → 32–43/92`; piorou `KS` | Enunciado curto (~32 pal.); 57–60% dos termos nas alts |
| `E13` usar `assunto_origem` | `Jaccard=0,080`; exato `66,3% → 19,7%` | Deriva severa entre banco e provas recentes |
| `E18` `fora` / `E16` Platt / `E35` | `AUROC=0,47–0,58`; `19/20`; `9/10` | `8` `fora` indistinguíveis; `2/2` fora-da-árvore válidas |
| `E23`/`E26` centróides e kNN | `+1/92 (p=1,0)`; `3/559` vizinhos `≥0,5` | Sem quase-duplicadas (`char_wb` NN `p50=0,295`) |
| `E24` descida para nível 2 | `0/23` descidas (`r=0,771` com `n_filhos`) | Z-score escala com `√n_filhos`; falta `N` para `95%` |
| `E30` artigo linear / `E31` (13 atrib.) | `Q0202` `p=0,996` (`39%` de `ΣΔ²`); `16/17` | Alcance CP/CPP `8,8%`; citação incidental em Parte Geral |
| `E34-null-lex+e5` (embeddings) | `34/37 (91,9%)`, `2` `fora`; Fisher `p=0,038` | `cos_e5_ficha` (`AUROC OOD=0,645`) vazou `fora` |

## b) Como os 100 rótulos foram usados e o que mostraram

- **Protocolo:** os `100` rótulos (`92` válidos em `61/371` temas + `8` `fora`) passaram por **LOO aninhado (`100` dobras)** com limiar interno via `GroupKFold(5)` nas `99` de treino e por **`GroupKFold(5)` por tema L1** (`100%` temas inéditos na validação).
- **Zero memorização de IDs:** em `GroupKFold`-by-L1 (com estratificação das `8` `fora` na Spec 013), manteve **`74/92` top-1** e **`32/33 (97,0%)`** no alvo `96%` (`30/31 = 96,8%` antes da estratificação), consistente com o LOO por questão (`30/31`, `0` erro de tema, `1` `fora`), confirmando paridade para os `>83%` de temas inéditos.
- **Alvo `0,96`:** em `95%`, o corte vai até a posição `34` (`Q0202`) e cai para `31/34 = 91,2%`; em `96%`, estabiliza em `0,8828` (**`30/31 = 96,8%`**, **`150/559 = 26,8%`** vs. `92/559 = 16,5%` do `e17-dup-title`), reduzindo o risco beta-binomial `<95%` de `50,1%` para **`37,0%`**. *(Limitação: seleção de `6` atributos e alvo `96%` ocorreu após ver as métricas nesses `100` rótulos.)*
- **Convenção da equipe:** `39/92` têm `extras_ids` (`54` extras, `28` em L1 distinto); `53/92` têm tema central em L1 (validando publicar no nível 1); `8/8` `fora` têm `disciplina_origem` da árvore (lacuna de tópico, não de disciplina).

## c) Diagnóstico dos dados, dos temas e dos erros restantes

- **Coorte recente sem rótulos (`Q0360–Q0659`):** todas as `100` rotuladas vêm do banco (`Q0001–Q0359`). As recentes têm `0%` de `comando`, textos mais longos (`130` vs. `105` pal.), `assunto_origem` incompatível (`Jaccard = 0,080`), `10` de Direito Militar e *Legislação Especial* dobrada em *Direito Penal*. Embora `p_top1` (`KS = 0,037`, `p = 0,970`) e publicação (`23,6%` vs. `29,7%`, Fisher `p = 0,126`) estejam estáveis, deriva `P(Y|X)` ou taxa de `fora` exige amostra recente.
- **Defeitos de texto/árvore:** `331/371` descrições genéricas (`20` vazias), `9` pares duplicados, `10` erros de grafia (*Estaturo*, *Crimonológicas*), CSS (`Q0099`), `\n` literal e `<img>` (`Q0641`).
- **Erros restantes:** (1) **`fora` com pico lexical** (`Q0043` `p = 0,972` em *Teoria da Pena*) — mitiga com mais `N` de `fora` e regras/tópicos novos; (2) **citação incidental** (`Q0202`) — mitiga ponderando o `comando` quando houver ou via `revisar`; (3) **duplicados (`22/559`) e L2** — exigem `revisar` ou ajuste na árvore.

## d) Produção: 50 mil questões/semana, correção e retreinamento

- **Custo e tempo:** `4,2 s` sem cache (`1,3 s` com cache) para `659` questões em 1 vCPU (`~2–6 ms/questão`). Para `50.000/semana`: **`~2–5 min` de CPU/semana** (`< US$ 0,05/semana`, zero GPU/LLM em inferência; build das `371` fichas custou `~US$ 14,45`). Na Spec 013, os índices lexicais e o `ScoreCache` de `z_bm25_ficha` foram congelados em `fit()` (`combined_frozen`), garantindo paridade unitária (*streaming*) de `4,4 × 10⁻¹⁶` contra o lote.
- **Feedback e cadência:** correções de `revisar` gravam `(questao_id, tema_central_id, extras_ids, fora, coorte, data)`; audita-se **`1–2%`** (`~150–250/sem`) das publicadas novas (Sim/Não) para medir precisão sem viés; revisões de termos atualizam `fichas.jsonl`. **Semanalmente (`< 5 s`):** recalibrar `τ` e os `6` pesos em janela deslizante. **Trimestralmente (`N > 500–1.000`):** reavaliar *embeddings*, descida L2 (`E24` ajustado por `√n_filhos`) e filtro de `fora`.

### O que faria com mais tempo

1. **Rótulos da coorte recente (`Q0360–Q0659`):** pediria à equipe `50–100` questões recentes rotuladas. É o maior risco da previsão: a precisão `0,95` assume que `P(tema | texto)` não mudou, e isso não pude testar.
2. **Mais exemplos de `fora`:** só `8` das `100` rotuladas são `fora`, e o erro mais grave vem delas (`Q0043`, `p = 0,972` em *Teoria da Pena*). Com mais exemplos, um filtro próprio de `fora` seria viável.
3. **Mais rótulos em geral e um teste limpo:** com `100` rótulos o intervalo de precisão é largo (`0,85–1,00`) e o alvo interno de `96%` foi escolhido nos mesmos dados. Um conjunto novo, aberto uma única vez, daria uma medida sem viés.
4. **Corrigir a árvore com o professor:** `9` pares de temas duplicados, `331` descrições genéricas, erros de grafia e o destino de Direito Militar. Isso reduz os erros de duplicados sem mexer no modelo.
5. **Peso do `comando`:** a citação incidental de lei (`Q0202`) engana o sistema; ponderar o `comando`, quando existir, atacaria esse erro.
6. **Mais modelos de *embeddings*:** só testei um (`multilingual-e5-small`), e ele vazou `fora` (`AUROC OOD = 0,645`). Com mais rótulos (`N > 500`), testaria outros modelos, inclusive multilíngues maiores e específicos para português, e reavaliaria se algum supera o sistema lexical.

<div style="page-break-before: always;"></div>

## e) Memo para o professor (especialista em Direito)

**Para:** Equipe Pedagógica / Professor de Direito Penal e Processual Penal  
**Assunto:** O que encontramos na árvore de tópicos e como destravar mais publicações seguras

### 1. O que encontramos nos dados e nos temas

- **Por que existiam "lixeiras":** em `351` dos `371` temas ativos, a descrição original era um texto automático sem conteúdo jurídico. Sem referência lexical, classificadores antigos dependiam do metadado do site de origem — que erra a disciplina em `~45%` das questões e muda de nomenclatura entre provas antigas e novas.
- **Como o sistema decide hoje:** lê a questão inteira (enunciado e alternativas, onde costuma estar o instituto jurídico), compara com uma lista revisada de termos de cada tema e calcula uma confiança de `0` a `1`. Com **`≥ 96%` de segurança estimada**, publica no tema principal (**nível 1**, pois quem estuda o tema também vê seus subtemas, evitando erros entre subtemas vizinhos). Hoje publicamos **`150/559` (`26,8%`)** e enviamos **`409`** para revisão com 1ª e 2ª sugestões e motivo da dúvida.
- **Fora da árvore sinalizadas:** identificamos **`10` questões recentes de Direito Penal Militar e Processual Penal Militar**, disciplinas ausentes da árvore atual, retidas na revisão com o aviso `"sugerir fora"`.

### 2. O que recomendamos ajustar na árvore (3 ações de alto impacto)

1. **Resolver os `9` pares de temas duplicados:** há tópicos repetidos em duas disciplinas (*Lei Maria da Penha*, *Lavagem de Dinheiro*, *Abuso de Autoridade* e *Crimes contra o Meio Ambiente* em *Penal* e *Legislação Especial*; *Lei de Execução Penal* em *Legislação Especial* e *Processo Penal*; *Ação Penal* em *Penal* e *Processo Penal*), travando **`22` questões**. Recomendamos unificar cada tema numa só disciplina ou definir regra explícita de fronteira.
2. **Definir temas ausentes e Direito Militar:** decidir se *Direito Penal Militar* e *Processual Penal Militar* ficam fora do recorte (`fora`) ou ganham disciplina própria, além de revisar os assuntos que hoje caem fora da taxonomia (`8%` da amostra).
3. **Corrigir grafias antigas:** ajustar erros de digitação nos títulos da plataforma (ex.: *"Estaturo de Idoso"*, *"Crimonológicas"*, *"Comeptência"*).

### 3. Do que precisamos de você agora

Duas ações rápidas destravam o próximo salto de cobertura (de `~27%` para `>40–50%` mantendo `≥95%` de acerto):

1. **Conferência rápida (~20 min) das publicações recentes:** validar as **`89`** questões de concursos novos (`Q0360–Q0659`) já publicadas (e opcionalmente `60` de `revisar`, já pré-exportadas em `references/auditoria/micro_auditoria_recentes.csv`) respondendo só **"Correto / Errado / Fora"** — isso mede nossa precisão real nas provas novas, hoje sem gabarito.
2. **Marcar `fora` ao corrigir a fila `revisar`:** especialmente nos casos de conflito de disciplina e títulos duplicados; cada correção sua entra diretamente na recalibração semanal.
