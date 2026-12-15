"""Fine-tune le reranker (cross-encoder) sur les données de build_finetune_data.py.

Perte : entropie croisée sur chaque groupe (1 passage positif + 3 négatifs) :
le modèle apprend à donner le meilleur score au bon passage.

Usage :
    python scripts/train_reranker.py
    python scripts/train_reranker.py --epochs 3 --lr 2e-5 --batch 4

Le meilleur modèle (selon le MRR sur la validation) est enregistré dans
models/reranker-finetuned. Le modèle de base n'est jamais modifié.
"""
import argparse
import json
import random
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "evaluation" / "finetune_data.json"
LOG = ROOT / "evaluation" / "finetune_log.json"
BASE = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"


def scores_groupes(model, tok, exemples, max_len, device):
    """Score de chaque (question, passage) ; tableau [n_exemples, taille_groupe]."""
    import torch
    taille = 1 + len(exemples[0]["negatives"])
    questions, passages = [], []
    for ex in exemples:
        for p in [ex["positive"]] + ex["negatives"]:
            questions.append(ex["question"])
            passages.append(p)
    enc = tok(questions, passages, padding=True, truncation="only_second",
              max_length=max_len, return_tensors="pt").to(device)
    logits = model(**enc).logits
    logits = logits.squeeze(-1) if logits.shape[-1] == 1 else logits[:, -1]
    return logits.view(len(exemples), taille)


def evaluer(model, tok, exemples, max_len, device, batch=4):
    """Précision@1 et MRR du passage positif au sein de son groupe."""
    import torch
    model.eval()
    justes, rr = 0, 0.0
    with torch.no_grad():
        for i in range(0, len(exemples), batch):
            lot = exemples[i:i + batch]
            s = scores_groupes(model, tok, lot, max_len, device)
            for ligne in s:
                rang = int((ligne > ligne[0]).sum().item()) + 1
                justes += rang == 1
                rr += 1 / rang
    model.train()
    n = len(exemples)
    return {"precision_1": justes / n, "mrr": rr / n}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default=BASE)
    parser.add_argument("--out", default=str(ROOT / "models" / "reranker-finetuned"))
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--lr", type=float, default=2e-5)
    parser.add_argument("--batch", type=int, default=4, help="groupes par lot (x4 paires)")
    parser.add_argument("--max-len", type=int, default=320)
    parser.add_argument("--graine", type=int, default=7)
    args = parser.parse_args()

    import torch
    import torch.nn.functional as F
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    random.seed(args.graine)
    torch.manual_seed(args.graine)
    donnees = json.loads(DATA.read_text(encoding="utf-8"))["exemples"]
    train = [e for e in donnees if e["split"] == "train"]
    val = [e for e in donnees if e["split"] == "val"]
    print(f"Entraînement : {len(train)} questions | Validation : {len(val)} questions")

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Matériel : {device}")
    tok = AutoTokenizer.from_pretrained(args.base)
    model = AutoModelForSequenceClassification.from_pretrained(args.base).to(device)
    model.train()

    avant = evaluer(model, tok, val, args.max_len, device)
    print(f"Validation AVANT entraînement : précision@1 {avant['precision_1']:.1%} | MRR {avant['mrr']:.3f}")

    etapes = args.epochs * ((len(train) + args.batch - 1) // args.batch)
    chauffe = max(1, int(0.1 * etapes))
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.01)
    sched = torch.optim.lr_scheduler.LambdaLR(
        opt, lambda s: (s + 1) / chauffe if s < chauffe else max(0.0, (etapes - s) / max(1, etapes - chauffe)))

    journal = {"config": vars(args), "avant": avant, "epoques": []}
    meilleur, debut = -1.0, time.perf_counter()
    for epoque in range(1, args.epochs + 1):
        random.shuffle(train)
        perte_totale, n_lots = 0.0, 0
        for i in range(0, len(train), args.batch):
            lot = train[i:i + args.batch]
            logits = scores_groupes(model, tok, lot, args.max_len, device)
            perte = F.cross_entropy(logits, torch.zeros(len(lot), dtype=torch.long, device=device))
            perte.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            sched.step()
            opt.zero_grad()
            perte_totale += perte.item()
            n_lots += 1
            ecoule = time.perf_counter() - debut
            fait = (epoque - 1) * ((len(train) + args.batch - 1) // args.batch) + n_lots
            print(f"  époque {epoque}/{args.epochs} lot {n_lots} perte {perte.item():.3f} "
                  f"(reste environ {ecoule / fait * (etapes - fait) / 60:.0f} min)", end="\r")
        mesure = evaluer(model, tok, val, args.max_len, device)
        mesure.update(epoque=epoque, perte_moyenne=perte_totale / n_lots)
        journal["epoques"].append(mesure)
        print(f"\nÉpoque {epoque} : perte {mesure['perte_moyenne']:.3f} | validation "
              f"précision@1 {mesure['precision_1']:.1%} | MRR {mesure['mrr']:.3f}")
        if mesure["mrr"] > meilleur:
            meilleur = mesure["mrr"]
            Path(args.out).mkdir(parents=True, exist_ok=True)
            model.save_pretrained(args.out)
            tok.save_pretrained(args.out)
            journal["meilleure_epoque"] = epoque
            print(f"  -> meilleur modèle enregistré dans {args.out}")

    journal["duree_minutes"] = (time.perf_counter() - debut) / 60
    LOG.write_text(json.dumps(journal, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nTerminé en {journal['duree_minutes']:.1f} min. Journal : {LOG}")
    print("Étape suivante : python scripts/compare_reranker.py")


if __name__ == "__main__":
    main()
