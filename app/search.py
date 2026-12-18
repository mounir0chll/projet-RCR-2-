"""Classement hybride à l'échelle des sections."""
import math
import re
import unicodedata
from collections import Counter

from .index import similarities

STOP = set("""
a au aux apres avant avec ce ces cet cette ceux chez combien comment concernant dans de des
du elle en est et etre faire faut il ils je la le les leur lui ma me mes mon ne nos nous on ou
par pas peut peuvent plus pour puis qu quand que quel quelle quels quelles qui quoi sa sans se
si son sont sur tu un une votre vous y avoir doit ai est ce information donne expliquer
universite etudiant etudiante universitaire possible obtenir demande demander peux veux
""".split())
ALIASES = {
    "inscrire": "inscription", "inscrit": "inscription", "inscris": "inscription",
    "emprunter": "emprunt", "livre": "document", "ouvrage": "document",
    "perdu": "perte", "perdre": "perte", "ouvert": "horaire", "ouverte": "horaire",
    "ferme": "horaire", "fermee": "horaire", "absent": "absence",
    "minimale": "minimum", "dure": "duree", "wifi": "wi-fi", "papier": "justificatif",
    "piece": "justificatif", "email": "courriel", "mail": "courriel",
    "salariee": "salarie", "cout": "tarif", "prix": "tarif", "coute": "tarif",
    "bu": "bibliotheque", "repas": "restaurant", "cantine": "restaurant",
    "manger": "restaurant", "deuxieme": "seconde", "td": "dirige",
    "pret": "emprunt", "mdp": "passe", "rattraper": "rattrapage",
}


def normalize(text):
    text = unicodedata.normalize("NFD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"wi[ -]?fi\b", "wifi", text)


def terms(text):
    words = re.findall("[a-z]{2,}", normalize(text))
    roots = [w.removesuffix("s") if len(w) > 3 and not w.endswith(("is", "us")) else w
             for w in words if w not in STOP]
    return {ALIASES.get(w, w) for w in roots if w not in STOP}


def rank(question, rows):
    query = terms(question)
    sections = [terms(p["section"] + " " + p["text"]) for p, _, _ in rows]
    freq = Counter(word for words in sections for word in words)
    weights = {w: math.log(1 + len(rows)/(1+freq[w])) for w in query}
    total = sum(weights.values()) or 1
    results = []
    for (p, focus, window), words in zip(rows, sections):
        shared = query & words
        lexical = sum(weights[w] for w in shared) / total
        score = 0.67 * focus + 0.13 * window + 0.2 * lexical
        results.append(dict(p, score=round(score, 4), cosine=round(focus, 4),
                            shared=sorted(shared)))
    return sorted(results, key=lambda p: -p["score"])


def search(question):
    return rank(question, similarities(question))
