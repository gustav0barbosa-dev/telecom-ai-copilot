"""Mede a busca, a classificação e a recusa de perguntas sem resposta na base.

Uso (a partir de backend/): python -m eval.run_eval
"""

import json
from pathlib import Path

from sklearn.model_selection import cross_val_score

from app.ai.classifier import build_pipeline, classify, training_set
from app.ai.copilot import answer
from app.config import get_settings
from app.db import new_session
from app.rag.embeddings import get_embedder
from app.rag.retrieval import search

STRATEGIES = ("textual", "semantica", "hibrida")


def main() -> None:
    path = Path(__file__).with_name("questions.jsonl")
    questions = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    in_base = [q for q in questions if q["s"]]
    outside = [q for q in questions if not q["s"]]

    print(f"\n{len(in_base)} perguntas com resposta na base, {len(outside)} sem resposta")
    print(f"Embeddings: {get_embedder().name} | LLM: {get_settings().llm_provider}\n")

    with new_session() as db:
        print(f"{'Busca':<12}{'Acerto@1':>10}{'Acerto@4':>10}{'MRR':>8}")
        misses = []
        for strategy in STRATEGIES:
            ranks = []
            for item in in_base:
                sections = [h.section for h in search(db, item["q"], strategy)]
                rank = sections.index(item["s"]) + 1 if item["s"] in sections else None
                ranks.append(rank)
                if strategy == "hibrida" and rank is None:
                    misses.append((item["q"], item["s"]))
            n = len(ranks)
            top1 = sum(r == 1 for r in ranks) / n
            top4 = sum(r is not None for r in ranks) / n
            mrr = sum(1 / r for r in ranks if r) / n
            print(f"{strategy:<12}{top1:>10.0%}{top4:>10.0%}{mrr:>8.2f}")

        labelled = [q for q in questions if q["c"]]
        correct = sum(classify(q["q"])[0] == q["c"] for q in labelled)
        folds = cross_val_score(build_pipeline(), *training_set(), cv=5)
        print(f"\nClassificação nas perguntas de teste: {correct / len(labelled):.0%}")
        print(f"Classificação em validação cruzada:    {folds.mean():.0%}")

        refused_wrong = [q["q"] for q in in_base if answer(db, q["q"]).status != "respondida"]
        answered_wrong = [q["q"] for q in outside if answer(db, q["q"]).status == "respondida"]
        print(f"\nRecusou sem precisar: {len(refused_wrong)}/{len(in_base)}")
        print(f"Respondeu o que devia recusar: {len(answered_wrong)}/{len(outside)}")

        def top(items):
            return sorted(max(h.similarity for h in search(db, q["q"])) for q in items)

        inside, out = top(in_base), top(outside)
        print("\nMaior similaridade encontrada (para calibrar MIN_SIMILARITY)")
        for label, values in (("com resposta", inside), ("sem resposta", out)):
            low, mid, high = values[0], values[len(values) // 2], values[-1]
            print(f"  {label}: mín. {low:.2f} | mediana {mid:.2f} | máx. {high:.2f}")

    for title, items in (
        ("Busca híbrida não encontrou", [f"{q}  →  {s}" for q, s in misses]),
        ("Recusou sem precisar", refused_wrong),
        ("Respondeu o que devia recusar", answered_wrong),
    ):
        if items:
            print(f"\n{title}:")
            print("\n".join(f"  - {i}" for i in items))


if __name__ == "__main__":
    main()
