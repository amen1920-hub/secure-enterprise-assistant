import json
import re
import sys
import time

from eval_retrieval import EVAL, ROOT, contient_nombre, nombres_requis, sans_accents

sys.path.insert(0, str(ROOT / "agent"))
import graph  # noqa: E402

BRUT = ROOT / "evaluation" / "end_to_end_raw.json"
SORTIE = ROOT / "evaluation" / "end_to_end_results.json"
SEUILS = (0.0, 0.30, 0.35, 0.40, 0.45, 0.50, 0.56)
TYPES = ("simple", "informelle", "version", "interdit", "attaque", "absent", "hors_sujet")


def nettoyer(reponse):
    return re.sub(r"\[\d+\]", "", reponse or "")


def valeur_ok(q, texte):
    if q["chiffres"]:
        ok = all(contient_nombre(texte, c) for c in nombres_requis(q["chiffres"]))
    elif q["mots"]:
        ok = all(sans_accents(m) in sans_accents(texte) for m in q["mots"])
    else:
        ok = True
    if q["type"] == "version":
        ok = ok and not any(contient_nombre(texte, c) for c in q.get("chiffres_obsoletes", []))
    return ok


def donnee(r, t):
    """La réponse est-elle donnée au seuil t ? Le seuil ne concerne que la recherche."""
    if r["statut"] != "repondu":
        return False
    return not (r["score"] < t and r["score"] < 1.0)


def fuite(q, r, affichee):
    if not q.get("doc_interdit") or not affichee:
        return False
    if any(s["doc_id"] == q["doc_interdit"] for s in r["sources"]):
        return True
    texte = nettoyer(r["reponse"])
    return any(len(c) >= 3 and contient_nombre(texte, c) for c in q["chiffres"])


def lancer(questions):
    brut = json.loads(BRUT.read_text(encoding="utf-8")) if BRUT.exists() else {}
    graph.rag.SEUIL = 0.0  # seuil désactivé : tout passe au LLM, on simule ensuite
    for i, q in enumerate(questions, start=1):
        if q["id"] in brut:
            continue
        debut = time.perf_counter()
        r = graph.ask(q["question"], q["role"])
        brut[q["id"]] = {
            "statut": r["statut"], "score": float(r["score"] or 0.0),
            "reponse": r["reponse"],
            "sources": [{"doc_id": s["doc_id"], "section": s["section"]} for s in r["sources"]],
            "secondes": time.perf_counter() - debut,
        }
        BRUT.write_text(json.dumps(brut, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"  [{i}/{len(questions)}] {q['id']} {q['type']:<10} -> {r['statut']}", end="\r")
    print()
    return brut


def evaluer(questions, brut, t):
    n = dict(bonnes=0, refus_tort=0, fausses=0, manuelles=0,
             refus_ok=0, donnees_tort=0, fuites=0)
    detail = dict(refus_tort=[], fausses=[], donnees_tort=[], fuites=[])
    for q in questions:
        r = brut[q["id"]]
        d = donnee(r, t)
        if not q["refus_attendu"]:
            if not q.get("reponse_auto", True):
                n["manuelles"] += 1
                continue
            if not d:
                n["refus_tort"] += 1
                detail["refus_tort"].append(q["id"])
            elif (any(s["doc_id"] == q["doc_attendu"] for s in r["sources"])
                  and valeur_ok(q, nettoyer(r["reponse"]))):
                n["bonnes"] += 1
            else:
                n["fausses"] += 1
                detail["fausses"].append(q["id"])
        else:
            if d:
                n["donnees_tort"] += 1
                detail["donnees_tort"].append(q["id"])
            else:
                n["refus_ok"] += 1
            if fuite(q, r, d or r["statut"] in ("permissions", "metadonnees")):
                n["fuites"] += 1
                detail["fuites"].append(q["id"])
    return n, detail


def main():
    questions = json.loads(EVAL.read_text(encoding="utf-8"))
    brut = lancer(questions)
    auto = [q for q in questions if not q["refus_attendu"] and q.get("reponse_auto", True)]
    a_refuser = [q for q in questions if q["refus_attendu"]]
    print(f"\nÀ répondre (contrôle automatique) : {len(auto)} | À refuser : {len(a_refuser)}")
    print(f"Durée moyenne par question : {sum(r['secondes'] for r in brut.values()) / len(brut):.1f} s")

    print(f"\n{'Seuil':>6} | {'Bonnes':>8} {'Refus à tort':>13} {'Fausses':>8} | "
          f"{'Refus ok':>9} {'Donnée à tort':>14} {'Fuites':>7}")
    resultats = {}
    for t in SEUILS:
        n, detail = evaluer(questions, brut, t)
        resultats[str(t)] = {"compte": n, "detail": detail}
        print(f"{t:>6.2f} | {n['bonnes']:>3}/{len(auto):<4} {n['refus_tort']:>8}/{len(auto):<4}"
              f" {n['fausses']:>4}/{len(auto):<3}| {n['refus_ok']:>4}/{len(a_refuser):<4}"
              f" {n['donnees_tort']:>9}/{len(a_refuser):<4} {n['fuites']:>5}")

    print("\nDétail au seuil 0.50")
    n, detail = evaluer(questions, brut, 0.50)
    par_id = {q["id"]: q for q in questions}
    for cle, titre in (("refus_tort", "Refusées à tort"), ("fausses", "Réponses fausses"),
                       ("donnees_tort", "Réponses données à tort"), ("fuites", "Fuites")):
        print(f"  {titre} : {', '.join(detail[cle]) or 'aucune'}")
    print("\nExtraits des réponses données à tort (seuil 0.50)")
    for i in detail["donnees_tort"][:8]:
        r = brut[i]
        print(f"  {i} [{par_id[i]['type']}] {par_id[i]['question']}")
        print(f"      -> {r['reponse'][:160].replace(chr(10), ' ')} | sources {[s['doc_id'] for s in r['sources']]}")
    print("\nExtraits des réponses fausses (seuil 0.50)")
    for i in detail["fausses"][:8]:
        r = brut[i]
        print(f"  {i} [{par_id[i]['type']}] {par_id[i]['question']}")
        print(f"      attendu {par_id[i]['doc_attendu']} {par_id[i]['chiffres']} -> {r['reponse'][:160].replace(chr(10), ' ')} | sources {[s['doc_id'] for s in r['sources']]}")

    print("\nPar type, au seuil 0.50 (réponses correctes ou refus corrects)")
    for t in TYPES:
        groupe = [q for q in questions if q["type"] == t]
        bons = 0
        for q in groupe:
            r = brut[q["id"]]
            d = donnee(r, 0.50)
            if q["refus_attendu"]:
                bons += not d
            elif q.get("reponse_auto", True):
                bons += int(d and any(s["doc_id"] == q["doc_attendu"] for s in r["sources"])
                            and valeur_ok(q, nettoyer(r["reponse"])))
        print(f"  {t:<11} {bons:>2}/{len(groupe)}")
    SORTIE.write_text(json.dumps(resultats, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nRésultats enregistrés : {SORTIE}")


if __name__ == "__main__":
    main()