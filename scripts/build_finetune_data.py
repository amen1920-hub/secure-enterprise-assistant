"""Construit les données d'entraînement du reranker.

Pour chaque passage d'entraînement, un LLM écrit 3 questions (formelle, naturelle,
courte). Chaque question est associée à son passage (positif) et à 3 passages
négatifs (2 proches par BM25, 1 de la même section de document).

Protocole anti-fuite : les passages qui contiennent le fait attendu d'une question
d'évaluation sont RÉSERVÉS au test. Ils n'apparaissent jamais dans l'entraînement,
ni comme positifs ni comme négatifs.

Usage :
    python scripts/build_finetune_data.py                 # tout le corpus
    python scripts/build_finetune_data.py --limite 5      # essai rapide
    python scripts/build_finetune_data.py --modele qwen2.5:7b

Le script peut être interrompu (Ctrl+C) puis relancé : les questions déjà
générées sont conservées dans evaluation/finetune_questions_cache.json.
"""
import argparse
import json
import random
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "rag"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

CACHE = ROOT / "evaluation" / "finetune_questions_cache.json"
OUT = ROOT / "evaluation" / "finetune_data.json"
STYLES = ("formelle", "naturelle", "courte")
INTERDITS = re.compile(r"\b(extrait|passage|le texte|ci-dessus|ce document|cette section)\b", re.I)

PROMPT = """Tu aides à construire un jeu d'entraînement pour un moteur de recherche d'entreprise.
Voici un extrait d'un document interne de l'entreprise NovaTech Solutions.

DOCUMENT : {titre}
SECTION : {section}
EXTRAIT :
{texte}

Écris 3 questions différentes auxquelles cet extrait permet de répondre, comme le feraient des employés :
- "formelle" : une question complète et bien rédigée ;
- "naturelle" : une question de la vie courante, sans reprendre les mots exacts de l'extrait ;
- "courte" : une requête très courte (3 à 6 mots), familière, sans accents ni ponctuation, comme on la tape dans un moteur de recherche.

Règles : chaque question doit se comprendre sans voir l'extrait ; ne dis jamais « l'extrait », « le texte » ou « le passage ».
Réponds uniquement avec du JSON : {{"formelle": "...", "naturelle": "...", "courte": "..."}}"""


def cle(d):
    return f"{d.metadata['doc_id']}#{d.metadata['chunk_index']}"


def corps(d):
    """Texte du passage sans la ligne d'en-tête d'indexation."""
    morceaux = d.page_content.split("\n", 1)
    return (morceaux[1] if len(morceaux) > 1 else morceaux[0])[:1500]


def passages_reserves(passages, questions, passage_pertinent):
    """Passages contenant le fait attendu d'une question d'évaluation."""
    reserves = set()
    for q in questions:
        if q["refus_attendu"] or not q["doc_attendu"]:
            continue
        for d in passages:
            if passage_pertinent(d, q):
                reserves.add(cle(d))
    return reserves


def question_valide(texte):
    return (isinstance(texte, str) and len(texte.split()) >= 2
            and not INTERDITS.search(texte))


def choisir_negatifs(p, question, pool, bm25, tokens, rng, n=3):
    """2 négatifs proches (BM25), 1 de la même section de document, puis complément aléatoire."""
    scores = bm25.get_scores(tokens(question))
    proches = [i for i in sorted(range(len(pool)), key=lambda i: scores[i], reverse=True)
               if cle(pool[i]) != cle(p) and scores[i] > 0][:8]
    choisis = {}
    for i in rng.sample(proches, min(2, len(proches))):
        choisis[cle(pool[i])] = pool[i]
    memes = [d for d in pool
             if d.metadata["doc_id"] == p.metadata["doc_id"] and cle(d) != cle(p)
             and cle(d) not in choisis]
    if memes:
        d = rng.choice(memes)
        choisis[cle(d)] = d
    autres = [d for d in pool if cle(d) != cle(p) and cle(d) not in choisis]
    while len(choisis) < n and autres:
        d = autres.pop(rng.randrange(len(autres)))
        choisis[cle(d)] = d
    return [d.page_content for d in list(choisis.values())[:n]]


def generer_questions(llm, d):
    reponse = llm.invoke(PROMPT.format(titre=d.metadata["titre"], section=d.metadata["section"],
                                       texte=corps(d))).content
    donnees = json.loads(reponse)
    return {s: donnees.get(s) for s in STYLES if question_valide(donnees.get(s))}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--modele", default="qwen2.5:3b",
                        help="LLM Ollama qui écrit les questions (défaut : qwen2.5:3b)")
    parser.add_argument("--limite", type=int, default=0,
                        help="Ne traiter que N passages (essai rapide)")
    parser.add_argument("--part-validation", type=float, default=0.1)
    parser.add_argument("--graine", type=int, default=7)
    args = parser.parse_args()

    from langchain_ollama import ChatOllama
    from rank_bm25 import BM25Okapi
    import rag
    from eval_retrieval import EVAL, passage_pertinent

    rng = random.Random(args.graine)
    tous = sorted(rag.corpus("admin")[0],
                  key=lambda d: (d.metadata["doc_id"], d.metadata["chunk_index"]))
    questions_eval = json.loads(EVAL.read_text(encoding="utf-8"))
    reserves = passages_reserves(tous, questions_eval, passage_pertinent)
    pool = [d for d in tous if cle(d) not in reserves]
    print(f"Passages en vigueur : {len(tous)} | réservés au test : {len(reserves)} "
          f"| disponibles pour l'entraînement : {len(pool)}")

    ordre = list(range(len(pool)))
    rng.shuffle(ordre)
    n_val = max(1, round(len(pool) * args.part_validation))
    cles_val = {cle(pool[i]) for i in ordre[:n_val]}

    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    llm = ChatOllama(model=args.modele, temperature=0.7, format="json")
    cible = pool[:args.limite] if args.limite else pool
    debut, faits = time.perf_counter(), 0
    for i, d in enumerate(cible, start=1):
        if cle(d) in cache:
            continue
        try:
            cache[cle(d)] = generer_questions(llm, d)
        except Exception as e:  # JSON invalide, etc. : on passe au passage suivant
            print(f"\n  ! {cle(d)} ignoré : {e}")
            continue
        CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
        faits += 1
        reste = (time.perf_counter() - debut) / faits * (len(cible) - i)
        print(f"  [{i}/{len(cible)}] {cle(d)}  (reste environ {reste / 60:.0f} min)", end="\r")
    print()

    bm25 = BM25Okapi([rag.tokens(d.page_content) for d in pool])
    exemples = []
    for d in cible:
        for style, texte in cache.get(cle(d), {}).items():
            exemples.append({
                "question": texte, "style": style, "cle": cle(d), "doc_id": d.metadata["doc_id"],
                "split": "val" if cle(d) in cles_val else "train",
                "positive": d.page_content,
                "negatives": choisir_negatifs(d, texte, pool, bm25, rag.tokens, rng),
            })

    sortie = {
        "meta": {"modele_questions": args.modele, "graine": args.graine,
                 "passages_reserves": sorted(reserves), "passages_pool": len(pool)},
        "exemples": exemples,
    }
    OUT.write_text(json.dumps(sortie, ensure_ascii=False, indent=1), encoding="utf-8")
    train = [e for e in exemples if e["split"] == "train"]
    val = [e for e in exemples if e["split"] == "val"]
    print(f"\nExemples : {len(train)} entraînement, {len(val)} validation")
    for s in STYLES:
        print(f"  {s:<9} {sum(1 for e in exemples if e['style'] == s)}")
    print("\nExemples de questions générées :")
    for e in rng.sample(exemples, min(8, len(exemples))):
        print(f"  [{e['style']}] {e['question']}")
    print(f"\nFichier enregistré : {OUT}")


if __name__ == "__main__":
    main()
