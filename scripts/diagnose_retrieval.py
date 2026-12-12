import json
import sys
from pathlib import Path

from eval_retrieval import EVAL, hybride, passage_pertinent, reranke, rag

questions = {q["id"]: q for q in json.loads(EVAL.read_text(encoding="utf-8"))}

for qid in sys.argv[1:]:
    q = questions[qid]
    role = q["role"]
    print(f"\n=== {qid} [{role}] {q['question']}")
    print(f"fait de référence : {q['fait']} | chiffres : {q['chiffres']} | mots : {q['mots']}")
    passages, _ = rag.corpus(role)
    du_doc = [d for d in passages if d.metadata["doc_id"] == q["doc_attendu"]]
    pertinents = [d for d in du_doc if passage_pertinent(d, q)]
    print(f"passages de {q['doc_attendu']} : {len(du_doc)} | qui contiennent le fait : {len(pertinents)}")
    for d in pertinents:
        print("   contient le fait :", d.metadata["section"])
    print("top 5 hybride :")
    for r, d in enumerate(hybride(q["question"], role)[:5], start=1):
        marque = "  <- PERTINENT" if passage_pertinent(d, q) else ""
        print(f"   {r}. {d.metadata['doc_id']} - {d.metadata['section']}{marque}")
    docs_rr, _ = reranke(q["question"], role)
    print("top 3 reranker :")
    for r, d in enumerate(docs_rr[:3], start=1):
        marque = "  <- PERTINENT" if passage_pertinent(d, q) else ""
        print(f"   {r}. {d.metadata['doc_id']} - {d.metadata['section']}{marque}")