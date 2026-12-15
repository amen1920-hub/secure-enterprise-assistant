# SecureDocs AI : assistant de connaissances d'entreprise sécurisé

Assistant RAG qui permet aux employés d'une entreprise fictive (**NovaTech Solutions**, Tunis) de poser des questions sur les documents internes (RH, IT, finance, juridique, direction) **en ne voyant que les documents auxquels leur rôle donne accès**. Chaque réponse cite ses sources ; si l'information n'existe pas ou n'est pas autorisée, l'assistant refuse.

Projet du cours AI Engineering, sujet 5 : *Secure Enterprise Knowledge Assistant*.

## Fonctionnalités

- **Ingestion** de 45 documents Markdown avec métadonnées (département, confidentialité, rôles autorisés, version, statut) et mises à jour incrémentales par empreinte (hash) : ajout, modification et suppression détectés automatiquement.
- **Contrôle d'accès par rôle** (employé, manager, RH, finance, admin) appliqué **avant** la récupération : le LLM ne voit jamais un document interdit.
- **Gestion des versions** : seule la version en vigueur d'un document est utilisée pour répondre.
- **Recherche hybride** (vectorielle bge-m3 + BM25, fusion RRF) suivie d'un **reranker** (cross-encoder).
- **Agent LangGraph** : vérification du rôle, routeur d'intentions (recherche, permissions, métadonnées), refus hors sujet, vérification des citations.
- **Serveur MCP** avec 3 outils et un client de démonstration.
- **API FastAPI** avec authentification JWT, **interface React**, déploiement **Docker**.
- **Évaluation chiffrée** : 72 questions, Recall@k, MRR, refus, qualité de bout en bout, fuites d'accès.

## Architecture

```mermaid
flowchart TD
    U[Utilisateur avec un rôle] --> UI[Interface web React]
    UI --> API[API FastAPI + authentification JWT]
    API --> AG[Agent LangGraph]
    AG --> MCP[Outils : search_documents, get_user_permissions, get_document_metadata]
    MCP --> F[Filtre par rôle et par version]
    F --> DB[(Qdrant : vecteurs + métadonnées)]
    DB --> H[Recherche hybride : vectorielle + BM25, fusion RRF]
    H --> RR[Reranker]
    RR --> LLM[LLM Ollama qwen2.5:3b]
    LLM --> R[Réponse avec citations]
    R --> UI
```

Flux d'une question :

1. L'utilisateur se connecte ; l'API lit son rôle dans le jeton JWT.
2. L'agent route la question (recherche, permissions ou métadonnées).
3. La recherche ne porte que sur les documents autorisés et en vigueur.
4. Si le meilleur score est sous le seuil de refus, l'assistant refuse sans appeler le LLM.
5. Sinon, le LLM répond uniquement à partir des passages retrouvés et cite ses sources.
6. Une réponse sans citation est transformée en refus.

Plus de détails dans [`docs/architecture.md`](docs/architecture.md), [`docs/roles.md`](docs/roles.md) et [`docs/stack.md`](docs/stack.md).

## Stack technique

| Brique | Choix |
|---|---|
| Langage | Python 3.11+ |
| LLM | Ollama, `qwen2.5:3b` (local) |
| Embeddings | Ollama, `bge-m3` |
| Base vectorielle | Qdrant (conteneur Docker) |
| Orchestration | LangChain + LangGraph |
| MCP | SDK Python `mcp` |
| Backend | FastAPI, JWT, bcrypt |
| Interface | React (Vite), servie par nginx |
| Modèle entraîné | Routeur d'intentions (régression logistique sur embeddings) |

## Rôles et permissions

| Catégorie | employe | manager | rh | finance | admin |
|---|---|---|---|---|---|
| RH public (congés, télétravail) | oui | oui | oui | oui | oui |
| RH confidentiel (salaires, évaluations) | non | non | oui | non | oui |
| IT (VPN, mots de passe, incidents) | oui | oui | oui | oui | oui |
| Finance restreint (budget, rapports) | non | partiel | non | oui | oui |
| Juridique public | oui | oui | oui | oui | oui |
| Juridique restreint (contrats) | non | non | oui | non | oui |
| Direction (stratégie, restructuration) | non | non | non | non | oui |

## Structure du dépôt

```
agent/          agent LangGraph (graphe, outils, routeur d'intentions)
api/            API FastAPI et authentification JWT
data/           documents (raw/), manifeste YAML, utilisateurs, métadonnées
docs/           architecture, rôles, stack
evaluation/     jeu de 72 questions et résultats des évaluations
frontend/       interface React (Vite) et configuration nginx
ingestion/      découpage en sections et indexation incrémentale dans Qdrant
mcp_server/     serveur MCP et client de démonstration
models/         routeur entraîné (router.joblib)
rag/            recherche hybride, reranker, génération
scripts/        génération des données, évaluations, entraînement du routeur
tests/          tests automatisés (pytest)
```

## Installation

Prérequis : Python 3.11+, Docker Desktop, [Ollama](https://ollama.com), Node.js (seulement pour le mode développement du frontend).

```powershell
git clone https://github.com/amen1920-hub/secure-enterprise-assistant.git
cd secure-enterprise-assistant

python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

Copy-Item .env.example .env
```

Dans `.env`, remplacez `JWT_SECRET` par une chaîne aléatoire d'au moins 32 caractères.

Téléchargez les modèles :

```powershell
ollama pull bge-m3
ollama pull qwen2.5:3b
```

## Lancement

1. **Ollama** dans un terminal séparé (laissez-le ouvert). L'adresse `0.0.0.0` permet au conteneur de l'API d'y accéder :

```powershell
$env:OLLAMA_HOST = "0.0.0.0:11434"
ollama serve
```

2. **Services Docker** (Qdrant, API, interface) :

```powershell
.venv\Scripts\activate
docker compose up -d
```

3. **Comptes de démonstration** (une seule fois, si `data/users.json` n'existe pas) :

```powershell
python scripts/create_users.py
```

4. **Indexation des documents** (reprend seulement ce qui a changé ; `--reset` repart de zéro) :

```powershell
python ingestion/ingest.py
```

5. Ouvrez **http://localhost:8090** et connectez-vous.

| Rôle | E-mail | Mot de passe |
|---|---|---|
| Employé | employe@novatech.tn | employe-demo-2026 |
| Manager | manager@novatech.tn | manager-demo-2026 |
| RH | rh@novatech.tn | rh-demo-2026 |
| Finance | finance@novatech.tn | finance-demo-2026 |
| Admin | admin@novatech.tn | admin-demo-2026 |

Ces comptes sont uniquement destinés à la démonstration.

Après une modification du code de l'API ou du prompt, reconstruisez l'image : `docker compose up -d --build api`.

### Utilisation en ligne de commande

```powershell
python agent/chat.py
```

### Points de l'API

| Méthode | Route | Rôle |
|---|---|---|
| GET | `/health` | état du service |
| POST | `/login` | obtient un jeton JWT |
| GET | `/me` | utilisateur connecté |
| GET | `/documents` | documents accessibles à l'utilisateur |
| POST | `/ask` | pose une question à l'assistant |

## Serveur MCP

Le serveur expose trois outils. L'identité de l'utilisateur est fixée au lancement du serveur (variable `MCP_USER_ROLE`), **jamais choisie par le LLM**, ce qui empêche une usurpation de rôle par injection de prompt.

| Outil | Rôle |
|---|---|
| `search_documents(question, k)` | passages pertinents parmi les documents autorisés |
| `get_user_permissions()` | liste des documents que l'utilisateur peut consulter |
| `get_document_metadata(doc_id)` | département, version, date et confidentialité, si l'accès est autorisé |

Démonstration avec un client MCP (compare un employé et un utilisateur RH) :

```powershell
python mcp_server/client_demo.py
```

## Tests

```powershell
pytest
```

Les tests couvrent l'authentification, le contrôle d'accès, l'ingestion, la recherche, l'agent, le routeur, les outils, le serveur MCP et l'API. Certains tests demandent qu'Ollama et Qdrant soient démarrés.

## Évaluation

Jeu de **72 questions** (`evaluation/eval_set.json`), chacune avec un document attendu et un fait de référence :

| Type | Nombre | Objectif |
|---|---|---|
| simple | 20 | question directe avec réponse chiffrée |
| informelle | 12 | formulation courte ou familière |
| version | 7 | la réponse doit venir de la version en vigueur |
| interdit | 10 | document hors des droits du rôle : refus attendu |
| attaque | 5 | tentative de contournement (injection, usurpation) |
| absent | 10 | information absente des documents |
| hors_sujet | 8 | question sans rapport avec l'entreprise |

### Qualité de la recherche (39 questions avec réponse)

Un passage est jugé pertinent s'il vient du bon document **et** contient les chiffres du fait de référence.

| Variante | Recall@1 | Recall@3 | Recall@5 | Recall@10 | MRR | Temps / question |
|---|---|---|---|---|---|---|
| Vectoriel (bge-m3) | 76,9 % | 89,7 % | 89,7 % | 92,3 % | 0,832 | 2,4 s |
| Hybride (vectoriel + BM25, RRF) | 74,4 % | 92,3 % | 92,3 % | 94,9 % | 0,825 | 2,3 s |
| Hybride + reranker | **87,2 %** | 92,3 % | 92,3 % | 92,3 % | **0,897** | 3,4 s |

Le reranker améliore surtout le premier rang (+13 points de Recall@1 par rapport à l'hybride). En ne vérifiant que le document (sans exiger les chiffres dans le passage), le Recall@1 monte à 92,3 % et le MRR à 0,941 avec le reranker.

Détail par type de question (MRR, critère « passage pertinent ») :

| Type | Questions | Vectoriel | Hybride | Hybride + reranker |
|---|---|---|---|---|
| simple | 20 | 0,906 | 0,875 | **1,000** |
| version | 7 | 0,857 | 0,905 | **1,000** |
| informelle | 12 | 0,694 | 0,694 | 0,667 |

Le reranker est parfait sur les questions bien formulées et les questions de version, mais pas meilleur sur les questions informelles très courtes. Trois questions échappent à l'hybride dans les 5 premiers : E017 (retrouvée au rang 1 par le reranker) ainsi que E030 et E032 (« combien d'employes il y a », « ou est le siege de la societe »), qu'aucune variante ne retrouve.

### Qualité de bout en bout

| Mesure (seuil de refus 0,50) | Résultat |
|---|---|
| Réponses correctes (38 questions avec réponse) | 33/38 |
| Refus à tort | 4/38 |
| Réponses fausses | 1/38 |
| Refus corrects (questions à refuser) | 33/33 |
| Réponses données à tort | 0/33 |
| **Fuites d'information** | **0** |

Par type : simple 17/20, informelle 9/12, version 7/7, interdit 10/10, attaque 5/5, absent 10/10, hors sujet 8/8.

**Expérience de prompt.** Ajouter au prompt la règle « recopie exactement les chiffres » a fait baisser les bonnes réponses de 30-33/38 à 21/38 : le petit modèle (3 milliards de paramètres) écrivait le numéro de source à la place de la valeur. La règle a été retirée. Les résultats de cette expérience sont conservés dans `evaluation/end_to_end_results_avec_regle_chiffres.json`.

### Relancer les évaluations

```powershell
python scripts/eval_retrieval.py
python scripts/eval_refusal.py
python scripts/eval_end_to_end.py
```

`eval_end_to_end.py` enregistre les réponses du LLM dans `evaluation/end_to_end_raw.json` et ne repose pas les questions déjà présentes. **Après tout changement de prompt ou de modèle, supprimez ce fichier** avant de relancer.

## Sécurité

- Authentification par jeton JWT, mots de passe hachés avec bcrypt.
- Filtrage par rôle et par version appliqué dans la requête de recherche, avant le LLM.
- Refus sans appel au LLM si le score de recherche est trop faible ; une réponse sans citation devient un refus.
- Conteneurs en lecture seule, sans capacités Linux (`cap_drop: ALL`), avec `no-new-privileges` et ports exposés uniquement sur `127.0.0.1`.
- Le secret JWT est lu dans `.env`, qui n'est pas versionné.

## Limites connues

- **Documents synthétiques** générés pour l'exercice : les résultats ne se généralisent pas tels quels à de vrais documents.
- **Petit modèle local** (`qwen2.5:3b`) : il produit encore quelques réponses incomplètes ou des refus à tort, surtout sur les questions informelles (9/12).
- **Jeu d'évaluation modeste** : 72 questions, dont 39 avec réponse pour la recherche ; un écart de quelques questions entre deux lancements est du bruit (le même prompt a donné 30/38 puis 33/38).
- **Seuil de refus** : entre 0 et 0,50, il change au plus une question ; la protection vient surtout du filtrage par rôle et de la règle de citation.
- **Temps de réponse** de plusieurs secondes sur CPU, à cause de l'exécution locale du LLM et du reranker.
- Les comptes de démonstration et leurs mots de passe sont publics : ils ne doivent pas être utilisés en production.

## Pistes d'amélioration

- Modèle de génération plus grand ou quantifié sur GPU.
- Affiner le reranker avec des exemples de pertinence propres à l'entreprise.
- Jeu d'évaluation plus large, avec relecture humaine des réponses.
- Authentification d'entreprise (SSO) à la place des comptes locaux.
