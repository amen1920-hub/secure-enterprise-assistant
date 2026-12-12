import rag

PROMPT = """Tu reformules des questions d'employés pour un moteur de recherche dans les documents internes de l'entreprise NovaTech Solutions.

Réécris la question ci-dessous en UNE question claire, en français correct, sans faute de frappe, avec le vocabulaire habituel des documents d'entreprise (entreprise, effectif, siège, politique, procédure, délai, montant...).
Conserve le sens exact, n'ajoute aucune information, et ne réponds pas à la question.
Réponds uniquement par la question reformulée, sur une seule ligne.

Question : {question}
Question reformulée :"""


def reformuler(question):
    """Réécrit la question pour la recherche ; repli sur la question d'origine."""
    try:
        sortie = rag.llm.invoke(PROMPT.replace("{question}", question)).content.strip()
    except Exception:
        return question
    lignes = sortie.splitlines()
    texte = lignes[0].strip().strip('"«» ') if lignes else ""
    if not 8 <= len(texte) <= 250:
        return question
    return texte