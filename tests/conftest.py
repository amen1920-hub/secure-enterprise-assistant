import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "ingestion"))
sys.path.insert(0, str(ROOT / "rag"))
sys.path.insert(0, str(ROOT / "agent"))
sys.path.insert(0, str(ROOT / "api"))


# Secret JWT de test : permet de lancer pytest sans fichier .env.
# Un vrai .env (ou une variable d'environnement) garde la priorité.
import os

os.environ.setdefault("JWT_SECRET", "secret-de-test-uniquement-pour-pytest-0123456789")