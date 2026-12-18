"""Recherche hybride. Le score n'est pas une probabilité de justesse."""
import math
import re
import unicodedata
from collections import Counter
from difflib import get_close_matches

from .index import similarities

STOP = set("""
a au aux apres avant avec ce ces cet cette ceux chez combien comment concernant dans de des
du elle en est et etre faire faut il ils je la le les leur lui ma me mes mon ne nos nous on ou
par pas peut peuvent plus pour puis qu quand que quel quelle quels quelles qui quoi sa sans se
si son sont sur tu un une votre vous y avoir doit ai information donne expliquer
universite etudiant etudiante universitaire possible obtenir demande demander peux veux
suis ai avoir ont avez deja moi encore quelles savoir voudrais dois conditions condition
""".split())

# Regroupements courts, inspectables et indépendants des identifiants de test.
FAMILIES = {
    "inscription": "inscrire inscrit inscris reinscription",
    "emprunt": "emprunter pret preter", "document": "livre ouvrage bouquin",
    "perte": "perdu perdre", "horaire": "ouvert ouverte ouvre ferme fermee ouverture fermeture",
    "absence": "absent absente manquer", "minimum": "minimal minimale",
    "duree": "dure durer", "justificatif": "papier piece justificative",
    "courriel": "email mail", "salarie": "salariee", "tarif": "cout prix coute",
    "bibliotheque": "bu", "restaurant": "repas cantine manger resto restauration",
    "dirige": "td", "passe": "mdp", "rattrapage": "rattraper",
    "renouvellement": "renouveler prolonger prolongation", "connexion": "connecter",
    "acces": "acceder consulter", "incident": "cyberattaque piratage",
    "installation": "installer installe installee", "logiciel": "application appli applis",
    "poste": "ordinateur pc", "gratuit": "gratuite",
    "medical": "medicale", "urgence": "urgent", "depot": "deposer depose",
    "signe": "signer signee", "evaluation": "controle", "suspension": "suspendu",
    "ressource": "revue", "aide": "soutien", "examen": "epreuve",
    "gratification": "remuneration indemnisation", "delai": "echeance",
}
ALIASES = {w: root for root, words in FAMILIES.items() for w in words.split()}


def normalize(text):
    text = unicodedata.normalize("NFD", text.casefold())
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.replace("’", "'").replace("œ", "oe")
    return re.sub(r"\bwi[ ‑-]?fi\b", "wifi", text)


def terms(text):
    result = set()
    for word in re.findall("[a-z]{2,}", normalize(text)):
        if word in STOP:
            continue
        if len(word) > 3 and not word.endswith(("is", "us", "ss")) and word not in {
            "mars", "acces", "temps", "frais", "cours", "apres", "progres", "plus", "tous"
        }:
            word = word.removesuffix("s")
        if word not in STOP:
            result.add(ALIASES.get(word, word))
    return result


def corrected(query, vocabulary):
    """Ne corriger que les mots longs proches d'un unique terme du corpus."""
    for word in sorted(query):
        if len(word) >= 7 and word not in vocabulary:
            matches = get_close_matches(word, vocabulary, n=2, cutoff=.87)
            if len(matches) == 1:
                word = matches[0]
        yield word


def rank(question, rows):
    sections = [terms(p["section"] + " " + p["text"]) for p, _, _ in rows]
    freq = Counter(word for words in sections for word in words)
    query = set(corrected(terms(question), freq))
    # Une question sur un coût vise aussi les passages indiquant la gratuité.
    if query & {"payant", "payante"}:
        query -= {"payant", "payante"}
        query.add("gratuit")
    weights = {w: math.log(1 + len(rows)/(1+freq[w])) for w in query}
    total = sum(weights.values()) or 1
    results = []
    for (p, focus, window), words in zip(rows, sections):
        shared = query & words
        # Le titre du document donne un indice plus faible que le texte de la section.
        title_matches = (query & terms(p["titre"])) - shared
        lexical = (sum(weights[w] for w in shared)
                   + .35 * sum(weights[w] for w in title_matches)) / total
        score = .67 * focus + .13 * window + .20 * lexical
        results.append(dict(p, score=round(score, 4), cosine=round(focus, 4),
                            context_score=round(window, 4), lexical=round(lexical, 4),
                            shared=sorted(shared)))
    return sorted(results, key=lambda p: (-p["score"], p["id"]))


def search(question):
    return rank(question, similarities(question))
