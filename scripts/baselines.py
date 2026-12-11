"""Baselines without a language model, cited in ``docs/decisoes.md``.

Measures each approach on the labelled questions that have a topic, with the
case's scoring rule (central topic, extra, or parent/child of one of them).

Text is cleaned as approved in Spec 002 (variant L5b): questions with
``question_text``, topic titles and paths with ``clean_topic_text`` and
``topic_path``, and ``assunto_origem`` with ``clean_topic_text``.

Usage: ``uv run python scripts/baselines.py``
"""

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from desafio_vde import scoring
from desafio_vde.dataset import load_folha_verdade, load_questoes, load_temas
from desafio_vde.features import clean_topic_text, normalize, question_text, topic_path


def main() -> None:
    questions, topics, truth = load_questoes(), load_temas(), load_folha_verdade()
    labelled = truth[~truth.fora_da_taxonomia]
    candidates = topics[topics.nivel > 0]
    total = len(labelled)
    parents = scoring.parent_map(topics)
    subjects_of = questions.assunto_origem.map(clean_topic_text)

    def is_correct(predicted: int, row) -> bool:
        return scoring.is_correct(predicted, scoring.valid_topics(row), parents)

    # 1) assunto_origem identical to a topic title
    titles: dict[str, list[int]] = {}
    for topic_id, topic in candidates.iterrows():
        titles.setdefault(normalize(clean_topic_text(topic.titulo)), []).append(topic_id)

    def topics_by_subject(question_id: str) -> list[int]:
        subjects = subjects_of[question_id].split(",")
        return [t for s in subjects for t in titles.get(normalize(s), [])]

    matched = hits = 0
    for question_id, row in labelled.iterrows():
        if found := topics_by_subject(question_id):
            matched += 1
            most_specific = max(found, key=lambda t: candidates.nivel[t])
            hits += is_correct(most_specific, row)
    matched_overall = sum(bool(topics_by_subject(i)) for i in questions.index)
    print(f"assunto_origem = title: {hits}/{matched} correct")
    print(f"  matches in {matched_overall}/{len(questions)} questions")

    # 2) TF-IDF of the question text against the topic path
    texts = [question_text(q) for q in questions.itertuples()]
    paths = [topic_path(p) for p in candidates.caminho]
    position = {question_id: n for n, question_id in enumerate(questions.index)}
    variants = {
        "text": texts,
        "text + assunto_origem": [
            text + f" {subject}" * 5 for text, subject in zip(texts, subjects_of)
        ],
    }
    for name, documents in variants.items():
        vectorizer = TfidfVectorizer(
            analyzer="char_wb",
            ngram_range=(3, 5),
            strip_accents="unicode",
            sublinear_tf=True,
        )
        matrix = vectorizer.fit_transform(documents + paths)
        similarity = (matrix[: len(questions)] @ matrix[len(questions) :].T).toarray()
        for k in (1, 5, 15):
            n = 0
            for question_id, row in labelled.iterrows():
                best = similarity[position[question_id]].argsort()[::-1][:k]
                n += any(is_correct(int(candidates.index[j]), row) for j in best)
            print(f"TF-IDF [{name}] in the top {k}: {n}/{total}")

    # 3) topic of the nearest labelled question, leaving one out
    vectorizer = TfidfVectorizer(
        strip_accents="unicode", sublinear_tf=True, ngram_range=(1, 2), min_df=2
    )
    matrix = vectorizer.fit_transform(texts)
    matrix = matrix[[position[i] for i in labelled.index]]
    similarity = (matrix @ matrix.T).toarray()
    np.fill_diagonal(similarity, -1)
    n = sum(
        is_correct(int(labelled.tema_central_id.iloc[similarity[a].argmax()]), row)
        for a, (_, row) in enumerate(labelled.iterrows())
    )
    print(f"nearest labelled question: {n}/{total}")


if __name__ == "__main__":
    main()
