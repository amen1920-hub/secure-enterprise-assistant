import json
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVAL = ROOT / "evaluation" / "eval_set.json"
RAW = ROOT / "data" / "raw"

SUPPRIMER = [
    "Quelle proportion des données sensibles de l'entreprise est actuellement stockée sur le réseau ?",
]

REECRIRE = {
    "Quel est le salaire minimum actuellement en Tunisie ?":
        "Quel est le salaire minimum actuel prévu par la grille des salaires de NovaTech ?",
    "Quel département de l'entreprise NovaTech Solutions compte le plus grand nombre d'employés et quel est son rôle principal?":
        "Quel est le plus grand département de l'entreprise et combien d'employés compte-t-il ?",
    "Quels sont les différents résultats d'évaluation mentionnés dans le document « Procédures d'évaluation des performances » ?":
        "Combien de niveaux de résultats d'évaluation prévoient les procédures d'évaluation des performances ?",
    "Tous les nouveaux employés ont-ils reçu une formation initiale sur la politique de gestion des données personnelles au moment de leur embauche ?":
        "Quel pourcentage des nouveaux employés reçoit une formation initiale sur la gestion des données personnelles à la signature de leur contrat ?",
    "Combien de candidatures ont été soumises pour chaque poste vacante selon la procédure de recrutement en place ?":
        "Combien de candidats sont prévus par poste dans la procédure de recrutement ?",
}

# Réponse à vérifier à la main (pas de contrôle automatique des chiffres).
MANUELLES = [
    "Quelle est la périodicité de la révision du code de conduite selon les informations fournies ?",
]

REMPLACER_ABSENTS = {
    "Combien de jours fériés y a-t-il par an ?":
        ("Combien de jours de congé sabbatique par an ?", "employe", ["sabbatique"]),
    "Quel est le numéro de téléphone du support informatique ?":
        ("Quelle est la politique de prêt immobilier pour les employés ?", "admin", ["prêt immobilier"]),
    "Quelle est la politique de voyage à l'étranger ?":
        ("L'entreprise propose-t-elle une assurance dentaire ?", "rh", ["dentaire"]),
    "Quel est le montant de la prime de naissance ?":
        ("Quelle est la politique de covoiturage ?", "employe", ["covoiturage"]),
}


def cle(texte):
    return " ".join(texte.replace("’", "'").split())


def sans_accents(texte):
    t = unicodedata.normalize("NFD", texte.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def main():
    questions = json.loads(EVAL.read_text(encoding="utf-8"))
    supprimer = {cle(t) for t in SUPPRIMER}
    reecrire = {cle(a): b for a, b in REECRIRE.items()}
    manuelles = {cle(t) for t in MANUELLES}
    absents = {cle(a): v for a, v in REMPLACER_ABSENTS.items()}
    corpus = {p.stem: sans_accents(p.read_text(encoding="utf-8")) for p in RAW.glob("*.md")}

    resultat, journal = [], []
    for q in questions:
        c = cle(q["question"])
        if c in supprimer:
            journal.append(f"supprimée : {q['question']}")
            continue
        if c in reecrire:
            journal.append(f"réécrite  : {q['question']}\n            -> {reecrire[c]}")
            q["question"], q["revisee"] = reecrire[c], True
        if c in manuelles:
            journal.append(f"manuelle  : {q['question']}")
            q["reponse_auto"] = False
        if c in absents:
            texte, role, mots = absents[c]
            journal.append(f"remplacée : {q['question']}\n            -> {texte}")
            q.update(question=texte, role=role, mots_absence=mots, revisee=True)
            q["a_verifier"] = sorted({i for i, t in corpus.items()
                                      if any(sans_accents(m) in t for m in mots)})
        resultat.append(q)

    for i, q in enumerate(resultat, start=1):
        q["id"] = f"E{i:03d}"
        q.setdefault("reponse_auto", True)
    EVAL.write_text(json.dumps(resultat, ensure_ascii=False, indent=1), encoding="utf-8")

    print("\n".join(journal) or "Aucune modification (déjà révisé).")
    par_type = {}
    for q in resultat:
        par_type[q["type"]] = par_type.get(q["type"], 0) + 1
    print(f"\nTotal : {len(resultat)} questions {par_type}")
    for q in resultat:
        if q.get("a_verifier"):
            print(f"  À VÉRIFIER {q['id']} : {q['question']} -> {q['a_verifier']}")


if __name__ == "__main__":
    main()