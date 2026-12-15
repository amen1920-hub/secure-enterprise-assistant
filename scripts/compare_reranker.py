"""Compare le reranker de base et le reranker fine-tuné sur le jeu d'évaluation.

Les deux modèles reclassent EXACTEMENT les mêmes 20 candidats de la recherche
hybride, avec le même critère « passage pertinent » que eval_retrieval.py.
Les questions d'évaluation n'ont jamais servi à l'entraînement, et les passages
qui contiennent leur fait attendu étaient exclus des données d'entraînement.

Usage :
    python scripts/compare_reranker.py
"""
import argparse
import json
import sys
from pathlib import Path

from eval_retrieval import EVAL, KS, passage_pertinent, rag  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "evaluation" / "finetune_comparison.json"
TYPES = ("simple", "informelle", "version")
TOP = 10  # comme eval_retrieval.py : seuls les 10 premiers rangs comptent


def rang_du_bon_passage(docs, q):
    for i, d in enumerate(docs[:TOP], start=1):
        if passage_pertinent(d, q):
            return i
    return None


def metriques(rangs):
    n = len(rangs)
    res = {f"R@{k}": sum(1 for r in rangs if r and r <= k) / n for k in KS}
    res["MRR"] = sum(1 / r for r in rangs if r) / n
    return res


def ligne(nom, m):
    return f"{nom:<26}" + "".join(f"{m[f'R@{k}']:>9.1%}" for k in KS) + f"{m['MRR']:>9.3f}"


def entete(titre):
    print(f"\n{titre}")
    print(f"{'Variante':<26}" + "".join(f"{'R@' + str(k):>9}" for k in KS) + f"{'MRR':>9}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default=rag.RERANK_MODEL)
    parser.add_argument("--finetune", default=str(ROOT / "models" / "reranker-finetuned"))
    parser.add_argument("--candidats", type=int, default=20)
    args = parser.parse_args()

    from sentence_transformers import CrossEncoder

    questions = [q for q in json.loads(EVAL.read_text(encoding="utf-8"))
                 if q["doc_attendu"] and not q["refus_attendu"]]
    print(f"{len(questions)} questions avec réponse ; récupération des candidats...")
    candidats = {}
    for i, q in enumerate(questions, start=1):
        candidats[q["id"]] = rag.retrieve_hybrid(q["question"], q["role"], k=args.candidats)[0]
        print(f"  [{i}/{len(questions)}]", end="\r")
    print()

    modeles = {"Hybride sans reranker": None,
               "Reranker de base": CrossEncoder(args.base),
               "Reranker fine-tuné": CrossEncoder(args.finetune)}
    rangs = {nom: {} for nom in modeles}
    for q in questions:
        docs = candidats[q["id"]]
        for nom, ce in modeles.items():
            if ce is None:
                ordre = docs
            else:
                s = ce.predict([(q["question"], d.page_content) for d in docs])
                ordre = [docs[i] for i in sorted(range(len(docs)), key=lambda i: s[i], reverse=True)]
            rangs[nom][q["id"]] = rang_du_bon_passage(ordre, q)

    resultats = {"toutes": {}, "par_type": {}}
    entete(f"PASSAGE pertinent, toutes questions avec réponse ({len(questions)})")
    for nom in modeles:
        m = metriques([rangs[nom][q["id"]] for q in questions])
        resultats["toutes"][nom] = m
        print(ligne(nom, m))
    for t in TYPES:
        sous = [q for q in questions if q["type"] == t]
        if not sous:
            continue
        entete(f"Type « {t} » ({len(sous)})")
        resultats["par_type"][t] = {}
        for nom in modeles:
            m = metriques([rangs[nom][q["id"]] for q in sous])
            resultats["par_type"][t][nom] = m
            print(ligne(nom, m))

    base, ft = rangs["Reranker de base"], rangs["Reranker fine-tuné"]
    mieux = [q["id"] for q in questions if (ft[q["id"]] or 99) < (base[q["id"]] or 99)]
    moins = [q["id"] for q in questions if (ft[q["id"]] or 99) > (base[q["id"]] or 99)]
    par_id = {q["id"]: q for q in questions}
    print(f"\nQuestions mieux classées après fine-tuning : {len(mieux)} | moins bien : {len(moins)} "
          f"| inchangées : {len(questions) - len(mieux) - len(moins)}")
    for titre, ids in (("Mieux classées", mieux), ("Moins bien classées", moins)):
        for i in ids:
            print(f"  {titre[:4]}. {i} [{par_id[i]['type']}] base={base[i]} -> fine-tuné={ft[i]} | {par_id[i]['question']}")
    resultats["mieux"], resultats["moins_bien"] = mieux, moins
    resultats["rangs"] = rangs
    OUT.write_text(json.dumps(resultats, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nRésultats enregistrés : {OUT}")
    print("Rappel : avec 39 questions, une question de différence = 2,6 points ; "
          "interprétez les petits écarts avec prudence.")


if __name__ == "__main__":
    sys.exit(main())
