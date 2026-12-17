Disciplina: $disciplina

Tema de nível 1 (tema_id $tema_id): $titulo
Caminho na taxonomia: $caminho
$descricao
Subtemas deste tema (nível 2):
$subtemas

Outros temas de nível 1 da mesma disciplina:
$irmaos

Escreva uma ficha para o tema $tema_id e uma para cada subtema listado acima, nem mais nem menos. Cada ficha tem três campos:

1. `termos_distintivos`: de $termos_min a $termos_max termos ou expressões curtas que aparecem no texto de enunciados sobre o tema e o separam dos vizinhos (institutos, nomes de crimes, conceitos, expressões da lei). Termos são palavras de enunciado, não afirmações de doutrina: não ponha nos termos prazos, limites de pena ou requisitos. Não cite dispositivos nos termos (artigo, parágrafo, inciso, alínea), que vão só no campo `artigos`, nem precedentes por número. Não use termos genéricos da disciplina, como "crime", "pena", "processo" ou "lei".
2. `nao_confundir_com`: de $confundir_min a $confundir_max temas com que este é mais confundido, escolhidos só entre os `tema_id` listados acima: na ficha do tema $tema_id, só outros temas de nível 1; na ficha de um subtema, outros temas de nível 1 ou os outros subtemas deste tema. Nunca o próprio tema, nem o tema $tema_id na ficha de um de seus subtemas. Para cada um, `pista` é uma frase que diz o que, num enunciado, indica este tema e não aquele. A pista pode citar uma lei ou um artigo de que você tem certeza, mas não parágrafos, incisos ou alíneas, nem precedentes por número.
3. `artigos`: até $artigos_max faixas de artigos da lei que regula o tema, só as de que você tem certeza; lista vazia se o tema não corresponder a artigos específicos. `norma_id` tem a forma `tipo:numero:ano`, com o tipo em minúsculas e sem acento ($tipos_norma); por exemplo, Código Penal `decreto-lei:2848:1940`, Código de Processo Penal `decreto-lei:3689:1941`, Constituição Federal `constituicao:0:1988`, Lei de Drogas `lei:11343:2006`. `artigo_inicial` e `artigo_final` são números inteiros, com `artigo_inicial` menor ou igual a `artigo_final`; para um artigo como "121-A", use 121.

Responda só com este JSON:

{"fichas": [{"tema_id": 0, "termos_distintivos": ["..."], "nao_confundir_com": [{"tema_id": 0, "pista": "..."}], "artigos": [{"norma_id": "tipo:numero:ano", "artigo_inicial": 0, "artigo_final": 0}]}]}
$erros
