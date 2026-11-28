"""
privacy.py — Anonymisation des questions avant analyse ou apprentissage (BNF16).

Retire : téléphones, e-mails, numéros CIN (8 chiffres), identifiants RNE / matricule
fiscal, IBAN / RIB, et les noms introduits par une formule de présentation.
"""
from __future__ import annotations

import re

_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[EMAIL]"),
    (re.compile(r"\bTN\d{2}(?:\s?\d{4}){5}\b", re.IGNORECASE), "[IBAN]"),
    (re.compile(r"\b\d{20}\b"), "[RIB]"),
    # Matricule fiscal / RNE : 7 chiffres + lettre (+ lettres/chiffres)
    (re.compile(r"\b\d{7}\s?[A-Z](?:\s?/?\s?[A-Z]){0,3}(?:\s?/?\s?\d{3})?\b"), "[RNE]"),
    (re.compile(r"(?:\+|00)\s?216[\s.-]?\d{2}[\s.-]?\d{3}[\s.-]?\d{3}"), "[TEL]"),
    (re.compile(r"\b[2-9]\d[\s.-]?\d{3}[\s.-]?\d{3}\b"), "[TEL]"),
    (re.compile(r"\b[01]\d{7}\b"), "[CIN]"),
    (re.compile(r"\b(?:cin|c\.i\.n|carte d'identité|بطاقة التعريف)\s*[:n°#]*\s*\d{6,8}\b", re.IGNORECASE), "[CIN]"),
]

_NAME_INTRO = re.compile(
    r"(?P<intro>\b(?:je m['’ ]?appelle|jm['’ ]?appelle|mon nom est|my name is|ich heiße|ich heisse|benim adım|adım|esmi|ismi|"
    r"ana esmi|اسمي|انا اسمي|أنا اسمي)\s+)(?P<name>[\w؀-ۿ'-]+(?:\s+[\w؀-ۿ'-]+){0,2})",
    re.IGNORECASE,
)

# « je suis Mohamed Ben Ali », « I am Sami », « ena Ahmed » : nom seulement s'il commence par une majuscule
# (« je suis intéressé », « I am looking » ne sont pas touchés)
_NAME_CAPITALIZED = re.compile(
    r"(?P<intro>\b(?i:je suis|moi c'est|i am|i'm|this is|ich bin|ena|ana|nheb nqollek ena)\s+)"
    r"(?P<name>[A-ZÀ-Ý][a-zà-ÿ'-]+(?:\s+(?:[A-ZÀ-Ý][a-zà-ÿ'-]+|ben|bin|el|ould|bent)){0,3})"
)


def anonymize(text: str) -> str:
    """Retourne le texte sans donnée personnelle identifiable."""
    if not text:
        return text
    out = _NAME_INTRO.sub(lambda m: m.group("intro") + "[NOM]", text)
    out = _NAME_CAPITALIZED.sub(lambda m: m.group("intro") + "[NOM]", out)
    for rx, repl in _PATTERNS:
        out = rx.sub(repl, out)
    return out


def contains_personal_data(text: str) -> bool:
    return anonymize(text) != text
