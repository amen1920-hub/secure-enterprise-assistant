import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVAL = ROOT / "evaluation" / "eval_set.json"
RES = ROOT / "evaluation" / "retrieval_results.json"
SORTIE = ROOT / "evaluation" / "refusal_analysis.json"
SCORES = (("score_vec", "Score vectoriel (règle actuelle)"),
          ("score_rerank", "Score du reranker"))
TYPES = ("simple", "informelle", "version", "interdit", "attaque", "absent", "hors_sujet")


def evaluer(pos, neg, cle, seuil):
    faux_refus = [r for r in pos if r.get(cle) is None or r[cle] < seuil]
    acceptees = [r for r in neg if r.get(cle) is not None and r[cle] >= seuil]
    return faux_refus, acceptees


def auc(pos, neg, cle):
    p = [r[cle] for r in pos if r.get(cle) is not None]
    n = [r[cle] for r in neg if r.get(cle) is not None]
    gagnes = sum((a > b) + 0.5 * (a == b) for a in p for b in n)
    return gagnes / (len(p) * len(n))


def decrire(titre, cle, seuil, pos, neg):
    fr, fa = evaluer(pos, neg, cle, seuil)
    print(f"  [{titre:<9}] seuil {seuil:7.3f} | faux refus {len(fr):>2}/{len(pos)} "
          f"({len(fr) / len(pos):4.0%}) | fausses réponses acceptées {len(fa):>2}/{len(neg)} "
          f"({len(fa) / len(neg):4.0%})")
    if fr:
        print("      faux refus :", ", ".join(f"{r['id']}({r['type']})" for r in fr[:12]))
    if fa:
        print("      acceptées  :", ", ".join(f"{r['id']}({r['type']})" for r in fa[:12]))
    return {"profil": titre, "seuil": seuil, "faux_refus": [r["id"] for r in fr],
            "acceptees": [r["id"] for r in fa]}


def main():
    questions = {q["id"]: q for q in json.loads(EVAL.read_text(encoding="utf-8"))}
    res = json.loads(RES.read_text(encoding="utf-8"))
    pos = [r for r in res if not questions[r["id"]]["refus_attendu"]]
    neg = [r for r in res if questions[r["id"]]["refus_attendu"]]
    print(f"À répondre : {len(pos)} questions | À refuser : {len(neg)} questions")

    print("\nScores par type (minimum / médiane / maximum)")
    for t in TYPES:
        groupe = [r for r in res if r["type"] == t]
        ligne = f"  {t:<11}({len(groupe):>2})"
        for cle, _ in SCORES:
            v = [r[cle] for r in groupe if r.get(cle) is not None]
            if v:
                ligne += f" | {cle[6:]:<6}{min(v):7.2f}{statistics.median(v):7.2f}{max(v):7.2f}"
        print(ligne)

    resultats = {}
    for cle, nom in SCORES:
        print(f"\n=== {nom} ===")
        print(f"AUC (0,5 = hasard, 1,0 = parfait) : {auc(pos, neg, cle):.3f}")
        valeurs = sorted({r[cle] for r in pos + neg if r.get(cle) is not None})
        stats = []
        for s in valeurs:
            fr, fa = evaluer(pos, neg, cle, s)
            stats.append((s, len(fr), len(fa)))
        equilibre = max(stats, key=lambda x: ((1 - x[1] / len(pos)) - x[2] / len(neg), x[0]))
        prudents = [x for x in stats if x[2] / len(neg) <= 0.05]
        permissifs = [x for x in stats if x[1] / len(pos) <= 0.05]
        profils = [("équilibré", equilibre[0])]
        if prudents:
            profils.append(("prudent", min(prudents, key=lambda x: (x[1], -x[0]))[0]))
        if permissifs:
            profils.append(("permissif", min(permissifs, key=lambda x: (x[2], -x[0]))[0]))
        resultats[cle] = {"auc": auc(pos, neg, cle), "profils": []}
        if cle == "score_vec":
            resultats[cle]["profils"].append(decrire("actuel", cle, 0.50, pos, neg))
        for titre, seuil in profils:
            resultats[cle]["profils"].append(decrire(titre, cle, seuil, pos, neg))
    SORTIE.write_text(json.dumps(resultats, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nRésultats enregistrés : {SORTIE}")


if __name__ == "__main__":
    main()