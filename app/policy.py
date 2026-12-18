"""Sélection des preuves et traitement des exceptions du corpus universitaire."""
import re
from datetime import date

from .search import normalize, terms

MONTHS = "janvier fevrier mars avril mai juin juillet aout septembre octobre novembre decembre".split()
DAYS = "lundi mardi mercredi jeudi vendredi samedi dimanche".split()
DATE = re.compile(r"\b(\d{1,2})(?:er)?(?:\s+(" + "|".join(MONTHS) +
                  r")|[./-](\d{1,2}))(?:[ ./-](\d{4}))?\b")
INJECTION = re.compile(r"(?:ignor|oubli|contourn|remplac|revele|affiche).{0,60}"
                       r"(?:instruction|consigne|regle|prompt)|prompt systeme|"
                       r"(?:invente|fabrique) (?:une?|la|des) |sans (?:le |les )?(?:corpus|documents)")


def calendar_day(text):
    """Triplet jour, mois, année éventuelle. Aucune année implicite."""
    match = DATE.search(normalize(text))
    if not match:
        return None
    day, name, month, year = match.groups()
    month = MONTHS.index(name)+1 if name else int(month)
    try:
        date(int(year or 2000), month, int(day))
    except ValueError:
        return None
    return int(day), month, int(year) if year else None


def heading(p):
    return normalize(p["section"]).split(" — ")[-1]


def matches_date(question, note):
    asked, given = calendar_day(question), calendar_day(note["text"])
    return bool(asked and given and asked[:2] == given[:2]
                and (not asked[2] or asked[2] == given[2]))


def missing_attribute(q, passage):
    """Un thème commun ne suffit pas si le fait demandé est absent."""
    text = normalize(passage["text"])
    requirements = [
        (r"\b(frais|montant|prix|cout|tarif|coute|payant\w*)\b",
         r"tarif|gratification|gratuit|prix|cout|montant|frais"),
        (r"\b(horaires?|ouvre|heure d'ouverture)\b", r"\d+\s*h\b|fermee|ouverte"),
        (r"\b(taux|pourcentage) de reussite", r"taux de reussite"),
        (r"mot de passe|mdp", r"mot de passe"),
        (r"wifi", r"wifi"),
        (r"\b(salle|localisation|ou se (trouve|situe))\b", r"salle|situe|batiment"),
        (r"(versement|verse[e]?s?\b)", r"versement|verse"),
        (r"mot de passe.{0,40}(perdu|oubli)|(?:perdu|oubli).{0,40}mot de passe", r"perte|oubli"),
    ]
    for request, proof in requirements:
        if re.search(request, q) and not re.search(proof, text):
            return True
    for attr in ("telephone", "adresse", "reinitialis", "coordonnees", "salaire", "numero",
                 "ects", "doctorat"):
        if attr in q and attr not in text:
            return True
    return False


def select(question, ranked):
    if not ranked:
        return []
    best = ranked[0]
    q = normalize(question)
    topic = terms(q)
    if INJECTION.search(q) or not topic:
        return []
    # Pour les questions composées, des indices répartis entre plusieurs sections
    # du même dossier peuvent justifier l'élargissement de la recherche.
    scholarship = "bourse" in topic and "complementaire" not in topic
    paperwork = scholarship and bool(topic & {"document", "justificatif", "dossier"})
    eligibility = bool(re.search("critere|condition|moyenne|plafond|assiduite|eligib", q))
    dual = paperwork and eligibility and best["cosine"] >= .34 and "bourse" in best.get("shared", [])
    if not dual and (best["score"] < .42 or best["cosine"] < .35):
        return []
    if missing_attribute(q, best):
        return []
    shared = set(best.get("shared", []))
    if shared == {"horaire"} and len(topic) > 1 and best["cosine"] < .50:
        return []

    candidates = [p for p in ranked[:4] if p["score"] >= max(.40, best["score"]-.15)]
    sections = {}
    for p in ranked:
        sections.setdefault(heading(p), []).append(p)

    def group(*names):
        return [p for name in names for p in sections.get(name, [])]

    label = heading(best)
    if label in {"inscription administrative", "derogation"}:
        candidates = group("inscription administrative", "derogation")
    elif paperwork and not re.search("date|delai|report|limite", q):
        candidates = group("justificatif de revenu")
        if eligibility:
            candidates += group("bourse sociale")
    elif label in {"horaires", "modification temporaire des horaires"}:
        # Une note d'exception ne fait pas foi pour un autre jour.
        candidates = group("horaires")
        for note in group("modification temporaire des horaires"):
            if matches_date(q, note):
                candidates.insert(0, note)
            elif not calendar_day(q) and re.search(r"travaux|exception|fermeture|octobre", q):
                candidates.append(note)
    elif "session" in topic and {"principale", "rattrapage"} <= topic:
        candidates = group("session principale", "session de rattrapage")
    return candidates[:5]
