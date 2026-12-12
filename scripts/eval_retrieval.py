import json
import re
import sys
import time
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "rag"))
import rag  # noqa: E402

EVAL = ROOT / "evaluation" / "eval_set.json"
OUT = ROOT / "evaluation" / "retrieval_results.json"
KS = (1, 3, 5, 10)


def sans_accents(texte):
    t = unicodedata.normalize("NFD", texte.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def normaliser(texte):
    return re.sub(r"(?<=\d)[\s\u00a0\u202f](?=\d{3}\b)", "", texte)


MOTS_NOMBRES = {"2": "deux", "3": "trois", "4": "quatre", "5": "cinq", "6": "six",
                "7": "sept", "8": "huit", "9": "neuf", "10": "dix", "11": "onze",
                "12": "douze", "13": "treize", "14": "quatorze", "15": "quinze",
                "16": "seize", "20": "vingt", "30": "trente"}


def corps(doc):
    """Texte du passage sans l'en-tête d'indexation, sans titres ni numéros de liste."""
    lignes = doc.page_content.split("\n")[1:]
    texte = "\n".join(l for l in lignes if not l.lstrip().startswith("#"))
    return re.sub(r"(?m)^\s*\d+[.)]\s", "", texte)


def nombres_requis(chiffres):
    sans_annee = [c for c in chiffres if not re.fullmatch(r"20\d\d", c)]
    return sans_annee or chiffres


def contient_nombre(texte, c):
    if re.search(r"(?<!\d)" + re.escape(c) + r"(?!\d)", normaliser(texte)):
        return True
    mot = MOTS_NOMBRES.get(c)
    return bool(mot and re.search(r"\b" + mot + r"\b", sans_accents(texte)))


def passage_pertinent(doc, q):
    """Bon document ET chiffres (en chiffres ou en lettres) ou mots du fait présents."""
    if doc.metadata["doc_id"] != q["doc_attendu"]:
        return False
    texte = corps(doc)
    if q["chiffres"]:
        return all(contient_nombre(texte, c) for c in nombres_requis(q["chiffres"]))
    if q["mots"]:
        return all(sans_accents(m) in sans_accents(doc.page_content) for m in q["mots"])
    return True


def rang(docs, test):
    for i, d in enumerate(docs, start=1):
        if test(d):
            return i
    return None


def vectoriel(question, role):
    return [d for d, _ in rag.retrieve_scored(question, role, k=10)]


def hybride(question, role):
    return rag.retrieve_hybrid(question, role, k=10)[0]


def reranke(question, role):
    docs, _, scores = rag.retrieve_reranked(question, role, k=10, n=20)
    return docs, scores


def mesurer(fonction, question, role):
    debut = time.perf_counter()
    resultat = fonction(question, role)
    return resultat, (time.perf_counter() - debut) * 1000


def resume(nom, rangs, ms):
    n = len(rangs)
    ligne = f"{nom:<18}"
    for k in KS:
        ligne += f"{sum(1 for r in rangs if r and r <= k) / n:>10.1%}"
    mrr = sum(1 / r for r in rangs if r) / n
    return ligne + f"{mrr:>8.3f}{sum(ms) / len(ms):>10.0f}"


def tableau(titre, lignes):
    print(f"\n{titre}")
    print(f"{'Variante':<18}" + "".join(f"{'R@' + str(k):>10}" for k in KS)
          + f"{'MRR':>8}{'ms/q':>10}")
    for ligne in lignes:
        print(ligne)


def main():
    questions = json.loads(EVAL.read_text(encoding="utf-8"))
    rag.get_reranker()  # charge le reranker avant de mesurer le temps
    resultats = []
    for i, q in enumerate(questions, start=1):
        role, texte = q["role"], q["question"]
        enr = {"id": q["id"], "type": q["type"], "role": role}

        # Scores de décision (pour toutes les questions, utilisés en 8.4)
        meilleur = rag.retrieve_scored(texte, role, k=1)
        enr["score_vec"] = float(meilleur[0][1]) if meilleur else 0.0
        docs_r, scores_r = reranke(texte, role)
        enr["score_rerank"] = float(scores_r[0]) if scores_r else None

        if q["doc_attendu"] and not q["refus_attendu"]:
            test_passage = lambda d, q=q: passage_pertinent(d, q)
            test_doc = lambda d, q=q: d.metadata["doc_id"] == q["doc_attendu"]
            for nom, fonction in (("vec", vectoriel), ("hyb", hybride)):
                docs, ms = mesurer(fonction, texte, role)
                enr[f"rang_{nom}"] = rang(docs, test_passage)
                enr[f"rang_doc_{nom}"] = rang(docs, test_doc)
                enr[f"ms_{nom}"] = ms
            (docs_rr, _), ms = mesurer(reranke, texte, role)
            enr["rang_rr"] = rang(docs_rr, test_passage)
            enr["rang_doc_rr"] = rang(docs_rr, test_doc)
            enr["ms_rr"] = ms
        resultats.append(enr)
        print(f"  [{i}/{len(questions)}] {q['id']} {q['type']}", end="\r")
    print()

    OUT.write_text(json.dumps(resultats, ensure_ascii=False, indent=1), encoding="utf-8")
    mesures = [r for r in resultats if "rang_vec" in r]
    noms = (("Vectoriel", "vec"), ("Hybride", "hyb"), ("Hybride+reranker", "rr"))

    tableau(f"PASSAGE pertinent, toutes questions avec réponse ({len(mesures)})",
            [resume(n, [r[f"rang_{c}"] for r in mesures], [r[f"ms_{c}"] for r in mesures])
             for n, c in noms])
    tableau("DOCUMENT pertinent seul, mêmes questions",
            [resume(n, [r[f"rang_doc_{c}"] for r in mesures], [r[f"ms_{c}"] for r in mesures])
             for n, c in noms])
    for type_ in ("simple", "informelle", "version"):
        sous = [r for r in mesures if r["type"] == type_]
        if sous:
            tableau(f"PASSAGE pertinent, type « {type_} » ({len(sous)})",
                    [resume(n, [r[f"rang_{c}"] for r in sous], [r[f"ms_{c}"] for r in sous])
                     for n, c in noms])

    questions_par_id = {q["id"]: q for q in questions}
    ratees = [r for r in mesures if not r["rang_hyb"] or r["rang_hyb"] > 5]
    print(f"\nQuestions où l'hybride ne trouve pas le bon passage dans les 5 premiers ({len(ratees)}) :")
    for r in ratees[:15]:
        q = questions_par_id[r["id"]]
        print(f"  {r['id']} [{r['type']}] hybride={r['rang_hyb']} reranker={r['rang_rr']} | {q['question']}")
    print(f"\nRésultats enregistrés : {OUT}")


if __name__ == "__main__":
    main()