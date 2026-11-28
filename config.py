"""
config.py — Configuration centrale de Dalila (BNF9, BNF10, BF14).

Tous les réglages sont lus depuis l'environnement (.env) ou depuis config.json :
aucun chemin, aucune clé et aucun moteur n'est codé en dur dans les autres modules.
Changer de moteur d'IA ou de voix, activer une langue ou ajouter une URL source
se fait ici, sans modifier le code.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

BASE_DIR = Path(__file__).parent
load_dotenv(BASE_DIR / ".env", override=True)

CONFIG_FILE = BASE_DIR / "config.json"


def _load_json_config() -> dict[str, Any]:
    if CONFIG_FILE.exists():
        try:
            return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


_CFG = _load_json_config()


def get(key: str, default: Any = None) -> Any:
    """Variable d'environnement en priorité, puis config.json, puis valeur par défaut."""
    env_val = os.environ.get(key)
    if env_val not in (None, ""):
        return env_val
    return _CFG.get(key, default)


def reload() -> None:
    global _CFG
    load_dotenv(BASE_DIR / ".env", override=True)
    _CFG = _load_json_config()


# ── Chemins ───────────────────────────────────────────────────────────────────
DB_PATH = Path(get("AFI_DB_PATH", str(BASE_DIR / "afi.db")))
DATA_DIR = Path(get("AFI_DATA_DIR", str(BASE_DIR / "data")))
PDF_DIR = Path(get("AFI_PDF_DIR", str(DATA_DIR / "cahier_charges")))

# ── Langues actives (BF1, cas d'utilisation 16) ──────────────────────────────
ALL_LANGS = ["tn", "fr", "en", "ar", "dz", "ly", "de", "tr"]


def active_langs() -> list[str]:
    raw = get("DALILA_LANGS", ",".join(ALL_LANGS))
    langs = [l.strip() for l in str(raw).split(",") if l.strip()]
    return [l for l in langs if l in ALL_LANGS] or ALL_LANGS


# ── Moteurs (BNF10 : interchangeables par configuration) ──────────────────────
def llm_order() -> list[str]:
    """Ordre de priorité des moteurs de rédaction : groq, gemini, puis mode sans IA."""
    raw = get("DALILA_LLM_ORDER", "groq,gemini,ollama")
    return [p.strip() for p in str(raw).split(",") if p.strip()]


def groq_models() -> list[str]:
    raw = get("GROQ_MODELS", "openai/gpt-oss-120b,qwen/qwen3.8-27b,openai/gpt-oss-20b")
    return [m.strip() for m in str(raw).split(",") if m.strip()]


GEMINI_MODEL = get("GEMINI_MODEL", "models/gemini-3.5-flash-lite")
TTS_ENGINE = get("DALILA_TTS_ENGINE", "gtts")          # gtts | browser
STT_ENGINE = get("DALILA_STT_ENGINE", "browser")       # browser (Web Speech API) | groq (Whisper serveur)
GROQ_STT_MODEL = get("GROQ_STT_MODEL", "whisper-large-v3")


def groq_key() -> str:
    return (os.environ.get("GROQ_API_KEY") or "").strip()


def gemini_key() -> str:
    return (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()


# ── Apprentissage (BNF18) ─────────────────────────────────────────────────────
LEARNING_MIN_SESSIONS = int(get("LEARNING_MIN_SESSIONS", 2))

# ── Contact officiel AFI (fiche n°26 de la base de connaissances) ─────────────
AFI_CONTACT = {
    "adresse": "9 et 13 rue Chott Mariem, Montplaisir, 1002 Tunis Belvédère",
    "telephone": "+216 71 124 260",
    "site": "https://www.afi.nat.tn",
    "source": "Base de connaissances AFI, fiche n°26",
}
