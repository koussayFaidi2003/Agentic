"""
language.py — Module langue de Dalila (BF1, BF2, BF3, BF8).

- Détecte la langue parmi les 8 langues du cahier des charges :
  tn (tunisien), fr, en, ar (arabe standard), dz (algérien), ly (libyen), de, tr.
- Détecte l'écriture : lettres arabes, lettres latines ou arabizi (3=ع, 7=ح, 9=ق...).
- Distingue tunisien, algérien, libyen et arabe standard par des marqueurs lexicaux.
- Convertit l'arabizi en lettres arabes (pour la compréhension et la synthèse vocale).

Fonctionne sans aucune API : une panne d'un moteur externe ne bloque jamais la détection.
"""
from __future__ import annotations

import re
from typing import Any

ARABIC_RE = re.compile(r"[؀-ۿ]")
# Un chiffre arabizi collé à des lettres : n7eb, 3andi, 9at3a, ma3mel
ARABIZI_TOKEN_RE = re.compile(r"\b(?=[a-z0-9']*[a-z])(?=[a-z0-9']*[2356789])[a-z0-9']{2,}\b", re.IGNORECASE)

LANG_NAMES = {
    "tn": {"fr": "Tunisien (derja)", "native": "تونسي / Derja"},
    "fr": {"fr": "Français", "native": "Français"},
    "en": {"fr": "Anglais", "native": "English"},
    "ar": {"fr": "Arabe standard", "native": "العربية"},
    "dz": {"fr": "Algérien", "native": "دزيري / Dziri"},
    "ly": {"fr": "Libyen", "native": "ليبي / Libi"},
    "de": {"fr": "Allemand", "native": "Deutsch"},
    "tr": {"fr": "Turc", "native": "Türkçe"},
}

# Codes régionaux pour la reconnaissance et la synthèse vocales (section IV.3)
VOICE_CODES = {
    "tn": "ar-TN", "fr": "fr-FR", "en": "en-US", "ar": "ar-SA",
    "dz": "ar-DZ", "ly": "ar-LY", "de": "de-DE", "tr": "tr-TR",
}

# Langue gTTS utilisée pour lire la réponse ; les dialectes sans voix dédiée
# sont lus en arabe et l'interface le signale (BF8).
TTS_LANG = {"tn": "ar", "dz": "ar", "ly": "ar", "ar": "ar", "fr": "fr", "en": "en", "de": "de", "tr": "tr"}
TTS_FALLBACK_NOTICE = {
    "tn": "Voix tunisienne indisponible : lecture en arabe.",
    "dz": "Voix algérienne indisponible : lecture en arabe.",
    "ly": "Voix libyenne indisponible : lecture en arabe.",
}

# ── Marqueurs lexicaux ───────────────────────────────────────────────────────
MARKERS: dict[str, dict[str, set[str]]] = {
    "tn": {
        "latin": {
            "n7eb", "nheb", "n7ebb", "7ajti", "3andi", "andi", "bech", "bch", "chnowa", "chnoua", "chnouma",
            "chniya", "chnia", "barcha", "barsha", "tawa", "taw", "famma", "fama", "mte3", "mta3", "kifech",
            "kifeh", "9adech", "qadech", "behi", "bahi", "yezzi", "brabi", "3aychek", "ya3tik", "sa7a",
            "ma3neha", "fi", "f", "wa9tech", "lechnouwa", "nesta7a9", "9a3ed", "ena", "enti", "inti",
            "mouch", "mich", "ken", "chkoun", "win", "wa9t", "ma3mel", "machrou3", "9at3a", "flous",
            "soum", "nchri", "nekri", "w", "m3a", "3la", "3ala", "lel", "lil", "7aja", "ya5i", "yekhi",
        },
        "arab": {
            "نحب", "حاجتي", "باش", "شنوة", "شنية", "برشا", "توا", "فما", "متاع", "كيفاش", "قداش", "باهي",
            "يزي", "عيشك", "يعطيك", "موش", "ماهوش", "شكون", "وقتاش", "علاش", "نشري", "نكري", "حوت", "معمل",
            "قطعة", "برشة", "توة", "آش", "ياخي", "زادة", "بالحق", "نجم", "نجموا", "متاعي", "عندي",
            "سردين", "ورقة", "البنكة", "كريدي", "تحب", "نعمل",
        },
    },
    "dz": {
        "latin": {
            "wach", "wesh", "bezzaf", "bzaf", "rani", "rak", "rah", "kach", "ntaa", "nta3", "dork", "drouk",
            "chhal", "ch7al", "kifach", "mlih", "khoya", "sahbi", "hadi", "hadak", "3lach", "bghit", "nheb",
            "kayen", "makach", "kayn", "gaa", "ga3", "baghi", "habit", "7ab", "hab",
        },
        "arab": {
            "واش", "بزاف", "راني", "راك", "راه", "كاش", "نتاع", "دروك", "شحال", "كيفاش", "مليح", "خويا",
            "بغيت", "كاين", "ماكاش", "قاع", "حاب", "هادي", "واقيلا", "ديالي",
        },
    },
    "ly": {
        "latin": {
            "shen", "shnu", "shinu", "hal7een", "halba", "nebbi", "nebi", "nabi", "tawwa", "tawa", "zaama",
            "imta3", "mta3i", "bahy", "gaddesh", "ween", "wein", "ngdar", "nigdar", "hagga", "baahi", "hni",
        },
        "arab": {
            "شن", "شنو", "هلبا", "نبي", "نبو", "نبّي", "توه", "زعما", "امتاع", "قدّاش", "وين", "نقدر",
            "هكي", "هني", "باهي", "حتى", "يا راجل",
        },
    },
    "ar": {
        "latin": set(),
        "arab": {
            "أريد", "اريد", "أرغب", "هل", "ما", "ماهي", "هي", "كيف", "يمكنني", "يمكن", "التي", "الذي", "أود",
            "لدي", "لدينا", "نرغب", "ماذا", "الحصول", "الشروط", "الوثائق", "المطلوبة", "قطعة", "أرض",
        },
    },
    "fr": {
        "latin": {
            "je", "j", "le", "la", "les", "un", "une", "des", "du", "pour", "avec", "est", "sont", "dans",
            "terrain", "lot", "zone", "cherche", "veux", "voudrais", "quel", "quelle", "quels", "comment",
            "combien", "prix", "mon", "ma", "mes", "projet", "usine", "pas", "pres", "près", "proche",
            "demande", "papier", "banque", "prêt", "pret", "bonjour", "merci", "et", "ou", "qui", "que",
        },
        "arab": set(),
    },
    "en": {
        "latin": {
            "the", "i", "a", "an", "want", "need", "looking", "for", "land", "plot", "is", "are", "what",
            "how", "much", "which", "my", "near", "price", "with", "in", "of", "to", "factory", "project",
            "bank", "loan", "hello", "please", "can", "you", "do", "does", "where", "industrial",
        },
        "arab": set(),
    },
    "de": {
        "latin": {
            "ich", "und", "der", "die", "das", "nicht", "ein", "eine", "einen", "grundstück", "grundstuck",
            "möchte", "mochte", "suche", "für", "fur", "mit", "wie", "viel", "kostet", "welche", "bank",
            "kredit", "darlehen", "fabrik", "projekt", "hallo", "bitte", "nahe", "hafen", "in", "ist",
            "gewerbegebiet", "brauche", "unterlagen", "kann",
        },
        "arab": set(),
    },
    "tr": {
        "latin": {
            "bir", "ve", "için", "icin", "arsa", "istiyorum", "arıyorum", "ariyorum", "nedir", "nasıl",
            "nasil", "ne", "kadar", "fiyat", "fabrika", "proje", "banka", "kredi", "liman", "yakın", "yakin",
            "merhaba", "lütfen", "lutfen", "bu", "mı", "mi", "var", "sanayi", "bölgesi", "bolgesi", "belge",
            "gerekli", "hangi", "metrekare",
        },
        "arab": set(),
    },
}

SHARED_MAGHREBI = {"fi", "f", "w", "ena", "enti", "inti", "win", "ken", "3la", "3ala", "m3a", "lel", "lil", "hab", "nheb",
                   "في", "على", "مع", "وين", "باهي", "كيفاش", "قطعة", "عندي"}

SPECIAL_CHARS = {
    "de": re.compile(r"[äöüß]", re.IGNORECASE),
    "tr": re.compile(r"[ğışİŞĞ]"),
    "fr": re.compile(r"[éèêàùçœ]", re.IGNORECASE),
}


def _tokens(text: str) -> list[str]:
    return [t for t in re.split(r"[^\w؀-ۿ']+", text.lower()) if t]


def detect_script(text: str) -> str:
    """Retourne 'arab', 'arabizi' ou 'latin'."""
    if ARABIC_RE.search(text or ""):
        arabic_chars = len(ARABIC_RE.findall(text))
        latin_chars = len(re.findall(r"[a-zA-Z]", text))
        if arabic_chars >= latin_chars * 0.5:
            return "arab"
    toks = _tokens(text)
    # Un vrai mot arabizi a au moins 2 lettres ; « 2x », « 3000m », « 50km », « m2 » sont des nombres ou des unités
    arabizi_hits = len([t for t in ARABIZI_TOKEN_RE.findall(text or "")
                        if len(re.findall(r"[a-z]", t, re.IGNORECASE)) >= 2
                        and not re.fullmatch(r"\d+(?:[.,]\d+)?(?:m2|m²|m|km|dt|ha|x|kg|mt|cm|h|mn|min|ans?)?", t, re.IGNORECASE)
                        and not re.fullmatch(r"(?:m2|km2|co2|h2o|4g|5g|3d|2d|b2b|mp3|mp4|a[1-4]|gp\d+|rn\d+)", t, re.IGNORECASE)])
    tn_dz_ly_latin = MARKERS["tn"]["latin"] | MARKERS["dz"]["latin"] | MARKERS["ly"]["latin"]
    # Mots ambigus courts (f, w, fi...) : ne comptent pas seuls comme arabizi
    strong = {t for t in toks if t in tn_dz_ly_latin and len(t) > 2}
    if arabizi_hits or len(strong) >= 2:
        return "arabizi"
    return "latin"


def detect_language(text: str, fallback: str = "fr") -> dict[str, Any]:
    """
    Détecte la langue d'un message (BF1).
    Retourne {lang, script, confidence, scores, markers}.
    """
    text = (text or "").strip()
    if not text:
        return {"lang": fallback, "script": "latin", "confidence": 0.0, "scores": {}, "markers": []}

    script = detect_script(text)
    toks = _tokens(text)
    tokset = set(toks)
    scores: dict[str, float] = {}
    found: dict[str, list[str]] = {}

    key = "arab" if script == "arab" else "latin"
    candidates = ["tn", "dz", "ly", "ar"] if script == "arab" else (
        ["tn", "dz", "ly"] if script == "arabizi" else ["fr", "en", "de", "tr", "tn", "dz", "ly"]
    )
    for lang in candidates:
        markers = MARKERS[lang][key]
        hits = [t for t in toks if t in markers]
        if script == "arab":
            # Marqueurs arabes multi-mots
            hits += [m for m in markers if " " in m and m in text]
        weight = 1.0
        if lang in ("tn", "dz", "ly") and script in ("arab", "arabizi"):
            weight = 1.3
        # Mots communs à tous les dialectes maghrébins (« fi », « w », « 3la »…) : indice faible
        score = sum(0.25 if t in SHARED_MAGHREBI else 1.0 for t in hits)
        scores[lang] = score * weight
        found[lang] = hits

    if script == "arabizi":
        # Chiffres arabizi typiquement tunisiens : 9 (ق) et 3 (ع) avec mots tunisiens
        if re.search(r"\b(n7eb|3andi|bech|barcha|chnowa|famma|mte3|9adech)\b", text, re.IGNORECASE):
            scores["tn"] = scores.get("tn", 0) + 2
    if script == "latin":
        for lang, rx in SPECIAL_CHARS.items():
            n = len(rx.findall(text))
            if n:
                scores[lang] = scores.get(lang, 0) + 1.5 * min(n, 3)

    # Arabe standard : bonus si aucun marqueur dialectal
    if script == "arab" and max(scores.get(d, 0) for d in ("tn", "dz", "ly")) == 0:
        scores["ar"] = scores.get("ar", 0) + 1

    best = max(scores.items(), key=lambda kv: kv[1]) if scores else (fallback, 0)
    lang, top = best
    if top == 0:
        if script == "arab":
            lang = "ar"
        elif script == "arabizi":
            lang = "tn"  # tunisien = langue prioritaire du cahier des charges
        else:
            lang = fallback if fallback in ("fr", "en", "de", "tr") else "fr"
    total = sum(scores.values()) or 1.0
    confidence = round(min(1.0, (top / total) if top else 0.3), 2)

    # Arabizi : l'écriture de la réponse doit suivre celle du visiteur (BF3)
    return {
        "lang": lang,
        "script": script,
        "confidence": confidence,
        "scores": {k: round(v, 2) for k, v in scores.items() if v},
        "markers": found.get(lang, [])[:8],
    }


# ── Arabizi → lettres arabes ─────────────────────────────────────────────────
ARABIZI_LEXICON = {
    "n7eb": "نحب", "nheb": "نحب", "3andi": "عندي", "andi": "عندي", "bech": "باش", "bch": "باش",
    "chnouma": "شنوما", "chnowa": "شنوة", "chnoua": "شنوة", "chnia": "شنية", "kifech": "كيفاش",
    "9at3a": "قطعة", "kat3a": "قطعة", "ardh": "أرض", "wra9": "وراق", "war9a": "ورقة", "min7a": "منحة",
    "flous": "فلوس", "soum": "سوم", "manta9a": "منطقة", "sina3iya": "صناعية", "machrou3": "مشروع",
    "ma3mel": "معمل", "f": "في", "fi": "في", "w": "و", "barcha": "برشا", "tawa": "توا", "famma": "فما",
    "mte3": "متاع", "mta3": "متاع", "9adech": "قداش", "behi": "باهي", "bank": "بنك", "banka": "بنكة",
    "kredi": "كريدي", "9ardh": "قرض", "9ard": "قرض", "projet": "مشروع", "terrain": "أرض",
    "sardine": "سردين", "7out": "حوت", "port": "بور", "lel": "للـ", "m3a": "مع", "3la": "على",
    "sfax": "صفاقس", "tunis": "تونس", "sousse": "سوسة", "bizerte": "بنزرت", "nabeul": "نابل",
    "monastir": "المنستير", "gabes": "قابس", "kairouan": "القيروان", "wach": "واش", "bezzaf": "بزاف",
    "nebbi": "نبي", "halba": "هلبا", "shen": "شن",
}

_DIGRAPHS = [("ch", "ش"), ("sh", "ش"), ("kh", "خ"), ("gh", "غ"), ("th", "ث"), ("dh", "ذ"), ("ou", "و")]
_TRANS = str.maketrans({
    "7": "ح", "3": "ع", "9": "ق", "5": "خ", "8": "غ", "2": "ء", "6": "ط",
    "a": "ا", "b": "ب", "t": "ت", "j": "ج", "d": "د", "r": "ر", "z": "ز", "s": "س", "f": "ف",
    "k": "ك", "l": "ل", "m": "م", "n": "ن", "h": "ه", "w": "و", "y": "ي", "i": "ي", "e": "", "o": "و",
    "u": "و", "p": "ب", "g": "ق", "q": "ق", "v": "ف", "c": "ك", "x": "كس",
})


def arabizi_to_arabic(text: str, only_arabizi_words: bool = False) -> str:
    """Translittère l'arabizi en lettres arabes (avant synthèse vocale ou recherche sémantique)."""

    def _conv(m: re.Match) -> str:
        w = m.group(0)
        low = w.lower()
        if low in ARABIZI_LEXICON:
            return ARABIZI_LEXICON[low]
        if low.isdigit():
            return w
        is_arabizi = bool(re.search(r"[a-z][2356789]|[2356789][a-z]", low))
        if only_arabizi_words and not is_arabizi:
            return w
        out = low
        for dg, ar in _DIGRAPHS:
            out = out.replace(dg, ar)
        out = out.translate(_TRANS)
        return out or w

    return re.sub(r"\b[a-zA-Z0-9']+\b", _conv, text)


def normalize_for_understanding(text: str) -> str:
    """
    Ramène un message à une forme que les modules de recherche comprennent (BF2) :
    texte original + version arabe des mots arabizi, afin que « 3andi projet sardine »
    et « عندي مشروع سردين » mènent aux mêmes concepts.
    """
    if detect_script(text) == "arabizi":
        return f"{text} {arabizi_to_arabic(text, only_arabizi_words=False)}"
    return text


def tts_plan(text: str, lang: str) -> dict[str, Any]:
    """Prépare la lecture vocale : texte à lire, langue gTTS et éventuel avis de repli (BF8)."""
    detected = detect_language(text, fallback=lang)
    use_lang = lang if lang in TTS_LANG else detected["lang"]
    speak_text = text
    if detect_script(text) == "arabizi" or (use_lang in ("tn", "dz", "ly") and not ARABIC_RE.search(text)):
        speak_text = arabizi_to_arabic(text)
    if ARABIC_RE.search(speak_text) and use_lang not in ("tn", "dz", "ly", "ar"):
        use_lang = "ar"
    return {
        "text": speak_text,
        "tts_lang": TTS_LANG.get(use_lang, "fr"),
        "voice_code": VOICE_CODES.get(use_lang, "fr-FR"),
        "notice": TTS_FALLBACK_NOTICE.get(use_lang),
    }
