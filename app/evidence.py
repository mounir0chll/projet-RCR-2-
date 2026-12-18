"""Contrôles factuels et attribution de la réponse aux passages retenus."""
import re

from .policy import MONTHS, DAYS, calendar_day, heading, matches_date
from .search import normalize, terms

REFUSAL = "Information non disponible dans les documents fournis."
NUMERALS = "zero un deux trois quatre cinq six sept huit neuf dix onze douze".split()
UNITS = re.compile(r"\b(\d+)\s*(heures?|h|semaines?|mois|jours?|minutes?|dinars?|"
                   r"appareils?|documents?|livres?|caracteres?|pour cent|/ ?20)\b")


def numeric(text):
    text = re.sub(r"(?<=\d)\s+(?=\d{3}\b)", "", normalize(text))
    for i, word in enumerate(NUMERALS):
        if i != 1:
            text = re.sub(rf"\b{word}\b", str(i), text)
    return text.replace("%", " pour cent").replace("sur 20", "/20")


def numbers(text):
    return set(re.findall(r"\d+", numeric(text)))


def measures(text):
    pairs = set()
    for n, unit in UNITS.findall(numeric(text)):
        unit = unit.rstrip("s").replace(" ", "")
        pairs.add((n, {"h": "heure", "livre": "document"}.get(unit, unit)))
    return pairs


def grounded(reply, evidence, question):
    """Comparer les unités et les valeurs ensemble. Une question n'est pas une preuve."""
    if len(reply) < 12 or re.search(r"\[\d|source \d|article \d|https?://|@|selon (?:le|la) (?:texte|source)", reply, re.I):
        return False
    missing = numbers(reply) - numbers(evidence)
    # La valeur de l'étudiant peut être rappelée dans une réponse négative.
    if missing and not (reply.lower().startswith("non") and missing <= numbers(question)):
        return False
    if measures(reply) - measures(evidence):
        return False
    if (terms(reply) & set(MONTHS+DAYS)) - terms(evidence):
        return False
    # Ne pas transférer un prix, une gratuité ou un délai à un autre service.
    for sentence in re.split(r"(?<=[.!?])\s+", reply):
        for fact in ("gratuit", "obligatoire", "interdit", "automatique", "garanti"):
            if fact in normalize(sentence) and not any(
                fact in normalize(proof) and (terms(proof) & terms(sentence)) - {fact, "service", "gratuit"}
                for proof in re.split(r"(?<=[.!?])\s+", evidence)
            ):
                return False
    keys = terms(reply)
    if len(keys & terms(evidence)) / max(len(keys), 1) < .53:
        return False
    # Ne pas retirer une restriction au cours d'une reformulation.
    for condition, required in [
        ("sous reserve", r"reserve|fournir|condition"),
        ("interruption de parcours", r"interruption.*sante|sante.*interruption"),
        ("sauf si", r"sauf|reserve|exception"),
        ("ne garantit pas", r"ne garantit pas|pas garanti|aucune garantie"),
        ("jamais", r"jamais"),
        ("incomplete", r"incomplet"),
        ("heures ouvrees", r"heures ouvrees|h ouvrees"),
    ]:
        if condition in normalize(evidence) and not re.search(required, normalize(reply)):
            return False
    return True


def registration(q, candidates):
    """Lire les dates du texte plutôt que de recopier un calendrier dans le code."""
    rules = [p for p in candidates if heading(p) == "inscription administrative"]
    exception = next((p for p in candidates if heading(p) == "derogation"), None)
    if not rules or not exception:
        return None
    rule = next((p for p in rules if "sans dérogation" in p["text"]), None)
    procedure = next((p for p in rules if "plateforme" in p["text"]), None)
    if not rule or not procedure:
        return None
    cutoff = calendar_day(exception["text"])
    day = calendar_day(q)
    months = [i for i, month in enumerate(MONTHS, 1) if month in q]
    late = bool(cutoff and ((day and (day[1], day[0]) > (cutoff[1], cutoff[0]))
                            or (len(months) == 1 and months[0] > cutoff[1])))
    if not re.search(r"apres|retard|tard|date limite|jusqu|hors delai", q) and not late:
        return None
    if "derogation" in q and not (terms(q) & {"inscription"}):
        return None
    prefix = "Non. " if late and re.search(r"puis|peux|est.ce|possible|peut", q) else ""
    refs = [procedure, rule, exception]
    answer = (prefix + procedure["text"].split(". ")[0] + ". "
              + rule["text"].split(". ")[-1] + " " + exception["text"])
    return answer, refs, "extraits"


def check_bounds(q, evidence):
    """Une borne s'applique au sujet de sa phrase, jamais à un autre cursus."""
    text = numeric(evidence)
    courses = terms(q) & {"master", "licence"}
    if len(courses) == 1 and "semaines minimum" in text:
        course = next(iter(courses))
        sentence = next((s for s in evidence.split(". ") if course in normalize(s)), "")
        minimum = re.search(r"(\d+) semaines minimum", sentence)
        duration = re.search(r"(\d+) semaines?", numeric(q))
        if minimum and duration and int(duration[1]) < int(minimum[1]):
            return "Non. " + sentence.rstrip(".") + "."
        if minimum:
            return sentence.rstrip(".") + "."
    if "bourse sociale" in text:
        for criterion in ("moyenne", "assiduite"):
            threshold = re.search(criterion + r" est superieure ou egale a (\d+)", text)
            value = re.search(criterion + r"(?: de| est de| est| :)?\s+(\d+(?:[,.]\d+)?)", q)
            if not value:
                value = re.search(r"(\d+(?:[,.]\d+)?)(?:\s*(?:/|sur)\s*20)?\s+(?:de |d')" + criterion, q)
            if threshold and value and float(value[1].replace(",", ".")) < int(threshold[1]):
                return "Non. " + evidence
    for bound, requested in [
        (r"emprunter jusqu'a (\d+)", r"(\d+)\s+(?:livres?|ouvrages?|documents?)"),
        (r"limitee a (\d+) appareils", r"(\d+) appareils?"),
    ]:
        limit = re.search(bound, text)
        quantity = re.search(requested, numeric(q))
        if limit and quantity and int(quantity[1]) > int(limit[1]):
            return "Non. " + evidence
    return None


def validate(question, reply, sources, candidates):
    if not sources or not reply or "non disponible" in reply.lower():
        return REFUSAL, [], "refus"
    if any(p not in candidates for p in sources):
        return REFUSAL, [], "refus"
    q = normalize(question)
    by_title = {heading(p): p for p in candidates}
    combined = registration(q, candidates)
    if combined:
        return combined
    usual = by_title.get("horaires")
    note = by_title.get("modification temporaire des horaires")
    if usual and note:
        if matches_date(q, note):
            return (note["text"] + " En temps normal, " + usual["text"][0].lower()
                    + usual["text"][1:], [note, usual], "extraits")
        if not calendar_day(q):
            return usual["text"] + " " + note["text"], [usual, note], "extraits"
    if usual and calendar_day(q):
        return "Selon les horaires habituels, " + usual["text"][0].lower() + usual["text"][1:], [usual], "extraits"

    # Ne pas perdre la deuxième partie d'une question composée.
    if " et " in q:
        for p in candidates:
            if p not in sources and p.get("shared") and set(p["shared"]) - terms(
                    " ".join(x["section"]+" "+x["text"] for x in sources)):
                if len(p["shared"]) >= 2 or heading(p) in {
                    "bourse sociale", "justificatif de revenu", "session de rattrapage", "session principale"
                }:
                    sources = sources + [p]
                    return " ".join(x["text"] for x in sources), sources, "extraits"

    evidence = " ".join(p["text"] for p in sources)
    if "familial" in q and "mensuel" in evidence and "familial" not in evidence:
        return ("Le texte parle de revenu mensuel sans préciser qu’il s’agit du revenu familial. "
                + evidence, sources, "extraits")
    if "wifi" in normalize(evidence) and "campus" in q and "campus" not in normalize(evidence):
        return "Le nom indiqué dans la question n’est pas confirmé. " + evidence, sources, "extraits"
    checked = check_bounds(q, evidence)
    if checked and (numbers(reply) != numbers(checked) or checked.startswith("Non.")
                    or measures(reply) != measures(checked)
                    or not re.search("minim|au moins", normalize(reply))):
        return checked, sources, "extraits"
    reply = re.sub(r"\bjointer\b", "joindre", reply)
    for p in sources:
        for sentence in re.split(r"(?<=[.!?])\s+", p["text"]):
            if ("sans ce justificatif" in normalize(sentence) and "justificatif" in q
                    and re.search("manqu|sans |absen|pas de", q) and "revenu" in p["text"]):
                return sentence.replace("ce justificatif", "le justificatif de revenu"), [p], "extraits"
            if ("absence non justifiee" in normalize(sentence)
                    and re.search(r"sans justificatif|non justifie|sans excuse", q)):
                return sentence, [p], "extraits"
    if (not grounded(reply, evidence, question) or "du accès" in reply
            or ("heures ouvrées" in evidence and not measures(evidence) <= measures(reply))):
        return evidence, sources, "extraits"
    return reply, sources, "synthèse"


def citations(answer, sources):
    """Attribuer chaque phrase à un extrait si elle y figure, sinon à la synthèse."""
    groups = []
    all_ids = [p["id"] for p in sources]
    sentences = re.split(r"(?<=[.!?])\s+", answer)
    # Une conclusion brève s'appuie sur les phrases justificatives qui la suivent.
    intro = ""
    if len(sentences)>1 and normalize(sentences[0]) in {"oui.", "non."}:
        intro = sentences.pop(0) + " "
    for sentence in sentences:
        fragment = re.sub(r"^(?:en temps normal|selon les horaires habituels), ", "", normalize(sentence))
        matching = [p["id"] for p in sources if fragment in normalize(p["text"])]
        if not matching and len(sources)>1 and len(terms(fragment))>=2:
            words = terms(fragment)
            matches = [len(words & terms(p["text"])) / len(words) for p in sources]
            if max(matches) >= .75 and sum(m >= .5 for m in matches)==1:
                matching = [sources[matches.index(max(matches))]["id"]]
        ids = matching or all_ids
        sentence, intro = intro + sentence, ""
        if groups and groups[-1]["ids"] == ids:
            groups[-1]["text"] += " " + sentence
        else:
            groups.append({"text": sentence, "ids": ids})
    return groups
