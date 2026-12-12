import json
import time

from eval_retrieval import (EVAL, OUT, ROOT, hybride, mesurer, passage_pertinent,
                            rag, rang, reranke, resume, tableau)
import rewrite

SORTIE = ROOT / "evaluation" / "rewriting_results.json"


def main():
    questions = json.loads(EVAL.read_text(encoding="utf-8"))
    base = {r["id"]: r for r in json.loads(OUT.read_text(encoding="utf-8"))}
    rag.get_reranker()
    sortie = []
    for i, q in enumerate(questions, start=1):
        role = q["role"]
        debut = time.perf_counter()
        nouvelle = rewrite.reformuler(q["question"])
        ms_ref = (time.perf_counter() - debut) * 1000
        enr = {"id": q["id"], "type": q["type"], "question": q["question"],
               "reformulee": nouvelle, "ms_reformulation": ms_ref}
        meilleur = rag.retrieve_scored(nouvelle, role, k=1)
        enr["score_vec_reecrit"] = float(meilleur[0][1]) if meilleur else 0.0
        (docs_rr, scores_rr), ms_rr = mesurer(reranke, nouvelle, role)
        enr["score_rerank_reecrit"] = float(scores_rr[0]) if scores_rr else None
        if q["doc_attendu"] and not q["refus_attendu"]:
            test = lambda d, q=q: passage_pertinent(d, q)
            docs_h, ms_h = mesurer(hybride, nouvelle, role)
            enr["rang_hyb_reecrit"] = rang(docs_h, test)
            enr["rang_rr_reecrit"] = rang(docs_rr, test)
            enr["ms_hyb_reecrit"] = ms_ref + ms_h
            enr["ms_rr_reecrit"] = ms_ref + ms_rr
        sortie.append(enr)
        print(f"  [{i}/{len(questions)}] {q['id']} {q['type']}", end="\r")
    print()
    SORTIE.write_text(json.dumps(sortie, ensure_ascii=False, indent=1), encoding="utf-8")

    mesures = [r for r in sortie if "rang_hyb_reecrit" in r]

    def lignes(sous):
        b = [base[r["id"]] for r in sous]
        return [
            resume("Hybride", [x["rang_hyb"] for x in b], [x["ms_hyb"] for x in b]),
            resume("Hybride+réécriture", [r["rang_hyb_reecrit"] for r in sous],
                   [r["ms_hyb_reecrit"] for r in sous]),
            resume("Hyb+reranker", [x["rang_rr"] for x in b], [x["ms_rr"] for x in b]),
            resume("Hyb+rerank+réécr.", [r["rang_rr_reecrit"] for r in sous],
                   [r["ms_rr_reecrit"] for r in sous]),
        ]

    tableau(f"PASSAGE pertinent, toutes questions avec réponse ({len(mesures)})", lignes(mesures))
    for type_ in ("simple", "informelle", "version"):
        sous = [r for r in mesures if r["type"] == type_]
        tableau(f"type « {type_} » ({len(sous)})", lignes(sous))

    print("\nQuestions informelles : avant -> après réécriture (rang hybride)")
    for r in [x for x in sortie if x["type"] == "informelle"]:
        print(f"  {r['id']} hybride {base[r['id']]['rang_hyb']} -> {r['rang_hyb_reecrit']} | "
              f"{r['question']}  =>  {r['reformulee']}")
    print("\nContrôle : réécriture des questions à refuser (extraits)")
    for t in ("hors_sujet", "absent", "attaque"):
        for r in [x for x in sortie if x["type"] == t][:3]:
            print(f"  [{t}] {r['question']}  =>  {r['reformulee']}")
    print(f"\nRésultats enregistrés : {SORTIE}")


if __name__ == "__main__":
    main()