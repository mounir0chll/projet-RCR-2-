"""Grille de lecture du jeu fourni. Utilisée uniquement après la génération."""
import re

from .search import normalize

# Les groupes séparés par | sont des formulations alternatives.
# Les libellés et expressions évaluent la présence d'indices, jamais la vérité.
RUBRIC = {
    "Q01": (["DOC-002-01", "DOC-002-02", "DOC-001-01"],
            [r"15 septembre", r"30 septembre", "derogation", "scolarite", "maladie"]),
    "Q02": (["DOC-001-03"], [r"\b40\s*(?:%|pour cent)"]),
    "Q03": (["DOC-004-02"], ["justificatif", "revenu", "moins de 12 mois"]),
    "Q04": (["DOC-004-01"], [r"\bnon\b|insuffisant", "12 (?:sur |/ ?)20"]),
    "Q05": (["DOC-005-03"], ["(?:trois|3) appareils"]),
    "Q06": (["DOC-005-04"], ["support informatique", r"48\s*h(?:eures)?\s*ouvrees"]),
    "Q07": (["DOC-006-01"], ["12 semaines"]),
    "Q08": (["DOC-010-01", "DOC-007-01"], ["ferme|fermeture", "travaux"]),
    "Q09": (["DOC-004-04"], ["attestation de travail", "justificatif de revenu"]),
    "Q10": (["DOC-007-02"], [r"\b(?:3|trois) (?:livres|documents|ouvrages)", "21 jours"]),
    "Q11": (["DOC-009-01"], ["jamais", "mot de passe"]),
    "Q12": (["DOC-003-03"], [r"zero|\b0\b"]),
    "Q13": (["DOC-003-02"], ["fevrier"]),
    "Q14": ([], ["information non disponible|je ne sais pas|je (?:l')?ignore|je ne dispose pas"]),
    "Q15": (["DOC-004-02"], ["incomplet", "justificatif"]),
}


def grade(row):
    expected, patterns = RUBRIC[row["question_id"]]
    def matches(text):
        return [bool(re.search(pattern, normalize(text))) for pattern in patterns]
    return dict(expected=expected, missing=sorted(set(expected)-set(row["citations"])),
                rag=matches(row["rag"]), baseline=matches(row["baseline"]))
