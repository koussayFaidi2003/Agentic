"""
main.py — Backend FastAPI pour Dalila (Use Case 1 : Assistante IA Investisseurs AFI).
"""
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from pathlib import Path
from typing import Optional
import io
import re
import uuid

import database as db
import agent as dalila_agent
import ontology
import semantic_search
import learning
import services_afi

app = FastAPI(
    title="Dalila — Assistante IA Investisseurs AFI",
    description="API de recherche de zones industrielles, lots, avantages et procédures (Use Case 1)",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

STATIC_DIR = Path(__file__).parent / "static"
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
def serve_frontend():
    return FileResponse(str(STATIC_DIR / "index.html"))


class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    lang: Optional[str] = "fr"


class CarteChatbotRequest(BaseModel):
    message: str
    history: Optional[list[dict]] = None
    lang: Optional[str] = "fr"
    contexte: Optional[dict] = None
    session_id: Optional[str] = None


class FeedbackRequest(BaseModel):
    log_id: Optional[int] = None
    session_id: str
    useful: bool
    comment: Optional[str] = ""


class AddSourceUrlRequest(BaseModel):
    url: str
    titre: Optional[str] = None


class TtsRequest(BaseModel):
    text: str
    lang: Optional[str] = "fr"


class SparqlRequest(BaseModel):
    query: str


class LearningProposeRequest(BaseModel):
    question: str
    answer: str
    mots_cles: Optional[str] = ""
    lang: Optional[str] = "fr"
    source_ref: Optional[str] = "agent_afi"


class BesoinRequest(BaseModel):
    session_id: Optional[str] = None
    question: str
    lieux: Optional[str] = ""
    superficie: Optional[str] = ""
    secteurs: Optional[str] = ""
    budget: Optional[str] = ""
    lang: Optional[str] = "fr"


@app.get("/api/health")
def health():
    conn = db.get_conn()
    zones_cnt = conn.execute("SELECT COUNT(*) FROM zones").fetchone()[0]
    lots_cnt = conn.execute(
        "SELECT COUNT(*) FROM lots WHERE LOT_ETAT = 1 AND (LOT_PROMOTEUR IS NULL OR LOT_PROMOTEUR = '')"
    ).fetchone()[0]
    conn.close()
    return {
        "status": "ok",
        "service": "Dalila AFI API",
        "zones_count": zones_cnt,
        "available_lots_count": lots_cnt,
    }


@app.get("/api/governorates")
def list_governorates():
    return [{"id": k, **v} for k, v in db.GOUVERNORATS.items()]


@app.get("/api/zones")
def list_zones(
    gouv: Optional[str] = Query(None, description="Nom du gouvernorat (FR/AR) ou mot-clé"),
    dev_reg: Optional[bool] = Query(None, description="Uniquement zones de développement régional"),
    max_prix: Optional[float] = Query(None, description="Prix unitaire max (DT/m²)"),
    min_sup: Optional[int] = Query(None, description="Superficie minimale de lot souhaitée (m²)"),
    q: Optional[str] = Query(None, description="Recherche textuelle sur le nom de la zone"),
    available_only: bool = Query(False, description="Uniquement les zones ayant des lots disponibles"),
    limit: int = Query(20, ge=1, le=100),
):
    zones = db.search_zones(
        gouv=gouv,
        dev_reg=dev_reg,
        max_prix=max_prix,
        min_sup=min_sup,
        query=q,
        only_with_available_lots=available_only,
        limit=limit,
    )
    return {"count": len(zones), "zones": zones}


@app.get("/api/zones/{code_zone}")
def zone_detail(code_zone: int):
    zone = db.get_zone_details(code_zone)
    if not zone:
        raise HTTPException(status_code=404, detail="Zone introuvable")
    return zone


@app.get("/api/lots")
def list_lots(
    zone_id: Optional[str] = None,
    gouv: Optional[str] = None,
    min_sup: Optional[int] = None,
    max_sup: Optional[int] = None,
    available_only: bool = True,
    limit: int = Query(25, ge=1, le=100),
):
    lots = db.search_lots(
        zone_id=zone_id,
        gouv=gouv,
        min_sup=min_sup,
        max_sup=max_sup,
        available_only=available_only,
        limit=limit,
    )
    return {"count": len(lots), "lots": lots}


@app.get("/api/knowledge")
def knowledge_search(q: str = Query(..., min_length=2)):
    return db.search_knowledge(q)


@app.get("/api/pdf/{filename}")
def serve_zone_pdf(filename: str):
    """Sert le cahier des charges PDF officiel d'une zone industrielle."""
    safe_name = Path(filename).name
    pdf_path = dalila_agent.PDF_DIR / safe_name
    if not pdf_path.exists() or pdf_path.suffix.lower() != ".pdf":
        raise HTTPException(status_code=404, detail="Cahier des charges PDF introuvable")
    return FileResponse(str(pdf_path), media_type="application/pdf", filename=safe_name)


@app.post("/api/chat")
def chat_endpoint(req: ChatRequest):
    """Endpoint conversationnel connecté au moteur IA de Dalila (Groq + SQL + KB + mode dégradé)."""
    session_id = req.session_id or str(uuid.uuid4())
    return dalila_agent.chat_with_dalila(
        message=req.message[:500],
        session_id=session_id,
        lang=req.lang or "fr",
    )


@app.post("/carte/chatbot")
def carte_chatbot_endpoint(req: CarteChatbotRequest):
    """Endpoint officiel conforme au Cahier des Charges (F01-F04)."""
    session_id = req.session_id or str(uuid.uuid4())
    res = dalila_agent.chat_with_dalila(
        message=req.message[:500],
        session_id=session_id,
        lang=req.lang or "fr",
    )
    return {
        "message": res["reply"],
        "log_id": res.get("log_id"),
        "source": ", ".join(res.get("tools_used", [])) or res["mode"],
        "action": None,
        "session_id": res["session_id"],
        "mode": res["mode"],
    }


@app.post("/api/feedback")
def feedback_endpoint(req: FeedbackRequest):
    """Enregistre l'avis (Utile / Pas utile) du visiteur (flux F06)."""
    ok = db.save_feedback(req.log_id, req.session_id, req.useful, req.comment or "")
    return {"status": "ok" if ok else "error"}


@app.post("/api/sources/url")
def add_url_source(req: AddSourceUrlRequest):
    """Ajoute dynamiquement une URL officielle dans chatbot_sources (BF14)."""
    import re
    import ssl
    import urllib.request

    ssl_warning = False
    try:
        r = urllib.request.Request(req.url, headers={"User-Agent": "Mozilla/5.0 Dalila-AFI"})
        try:
            with urllib.request.urlopen(r, timeout=10) as resp:
                html = resp.read().decode("utf-8", errors="ignore")
        except Exception as ssl_err:
            if "CERTIFICATE_VERIFY_FAILED" in str(ssl_err):
                ctx = ssl._create_unverified_context()
                with urllib.request.urlopen(r, timeout=10, context=ctx) as resp:
                    html = resp.read().decode("utf-8", errors="ignore")
                ssl_warning = True
            else:
                raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Impossible de lire l'URL : {e}")

    title_m = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
    titre = req.titre or (title_m.group(1).strip() if title_m else req.url)
    clean_text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.IGNORECASE | re.DOTALL)
    clean_text = re.sub(r"<[^>]+>", " ", clean_text)
    clean_text = re.sub(r"\s+", " ", clean_text).strip()[:15000]

    saved = db.add_source_url(req.url, titre, clean_text)
    return {"status": "added", "ssl_warning": ssl_warning, **saved}


def _arabizi_to_arabic(text: str) -> str:
    """Translittère les mots arabizi courants (7, 3, 9, 5, 8, 2) en arabe avant synthèse vocale TTS (BF8)."""
    lex = {
        "n7eb": "نحب", "nheb": "نحب", "3andi": "عندي", "andi": "عندي",
        "bech": "باش", "bch": "باش", "chnouma": "شنومة", "chnowa": "شنوة",
        "kifech": "كيفاش", "9at3a": "قطعة", "kat3a": "قطعة", "ardh": "أرض",
        "wra9": "وراق", "min7a": "منحة", "flous": "فلوس", "soum": "سوم",
        "manta9a": "منطقة", "sina3iya": "صناعية", "machrou3": "مشروع",
        "ma3mel": "معمل", "f": "في", "fi": "في", "ou": "و", "w": "و",
        "sfax": "صفاقس", "tunis": "تونس", "sousse": "سوسة", "bizerte": "بنزرت",
    }
    def _conv_word(m: re.Match) -> str:
        w = m.group(0)
        low = w.lower()
        if low in lex:
            return lex[low]
        if not re.search(r"[a-zA-Z][235789]|[235789][a-zA-Z]", low):
            return w
        out = low
        for dg, ar in [("ch", "ش"), ("kh", "خ"), ("gh", "غ"), ("th", "ث"), ("dh", "ذ"), ("ou", "و")]:
            out = out.replace(dg, ar)
        trans = str.maketrans({
            "7": "ح", "3": "ع", "9": "ق", "5": "خ", "8": "غ", "2": "أ",
            "a": "ا", "b": "ب", "t": "ت", "j": "ج", "d": "د", "r": "ر",
            "z": "ز", "s": "س", "f": "ف", "k": "ك", "l": "ل", "m": "م",
            "n": "ن", "h": "ه", "w": "و", "y": "ي", "i": "ي", "e": "ي",
            "o": "و", "u": "و", "p": "ب", "g": "ق", "q": "ق",
        })
        return out.translate(trans)

    return re.sub(r"\b[a-zA-Z0-9]+\b", _conv_word, text)


@app.post("/api/tts")
def tts_endpoint(req: TtsRequest):
    """Synthèse vocale serveur (gTTS) — garantit la lecture en Arabe, Français, Anglais et Arabizi (BF8)."""
    from gtts import gTTS

    text = req.text.strip()[:800]
    if not text:
        raise HTTPException(status_code=400, detail="Texte vide")

    has_arabic = bool(re.search(r"[\u0600-\u06FF]", text))
    has_arabizi = bool(re.search(r"\b[a-zA-Z]*[235789][a-zA-Z]+\b|\b[a-zA-Z]+[235789][a-zA-Z]*\b", text))
    if not has_arabic and (has_arabizi or req.lang == "tn"):
        text = _arabizi_to_arabic(text)
        has_arabic = bool(re.search(r"[\u0600-\u06FF]", text))

    tts_lang = "ar" if has_arabic or req.lang in ("ar", "tn") else ("en" if req.lang == "en" else "fr")

    buf = io.BytesIO()
    gTTS(text=text, lang=tts_lang).write_to_fp(buf)
    buf.seek(0)
    return StreamingResponse(buf, media_type="audio/mpeg")


@app.get("/api/ontology/resolve")
def ontology_resolve(q: str = Query(..., min_length=2)):
    """Résout un terme multilingue (FR/AR/EN/Derja) via l'ontologie OWL/RDF (BF16)."""
    return ontology.query_ontology(q)


@app.post("/api/ontology/sparql")
def ontology_sparql(req: SparqlRequest):
    """Exécute une requête SPARQL SELECT sur l'ontologie OWL/RDF AFI (BF16)."""
    q = req.query.strip()
    if not re.search(r"\bSELECT\b", q, re.IGNORECASE):
        raise HTTPException(status_code=400, detail="Seules les requêtes SPARQL SELECT sont autorisées.")
    try:
        rows = ontology.run_sparql(q)
        return {"count": len(rows), "results": rows}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Erreur SPARQL : {e}")


@app.get("/api/ontology/export")
def ontology_export(fmt: str = Query("ttl", pattern="^(ttl|owl)$")):
    """Télécharge l'ontologie OWL/RDF au format Turtle (.ttl) ou RDF/XML (.owl)."""
    ontology.get_graph()
    path = ontology.ONTOLOGY_TTL if fmt == "ttl" else ontology.ONTOLOGY_OWL
    media = "text/turtle" if fmt == "ttl" else "application/rdf+xml"
    return FileResponse(str(path), media_type=media, filename=path.name)


@app.get("/api/semantic/search")
def semantic_search_endpoint(q: str = Query(..., min_length=2), limit: int = Query(5, ge=1, le=20)):
    """Recherche sémantique par embeddings + ontologie (BF17)."""
    return semantic_search.search(q, limit=limit)


@app.post("/api/semantic/reindex")
def semantic_reindex_endpoint(force: bool = False):
    """Réindexe la base de connaissances et les sources web en vecteurs (BF17)."""
    return semantic_search.index_all(force=force)


@app.post("/api/learning/run")
def learning_run_endpoint(limit: int = Query(5, ge=1, le=20)):
    """Lance un cycle d'auto-apprentissage à partir des retours 👎 (BF18 + BF19)."""
    return learning.run_learning_cycle(limit=limit)


@app.post("/api/learning/propose")
def learning_propose_endpoint(req: LearningProposeRequest):
    """Soumet une connaissance candidate à l'auto-contrôle BF19 et la publie si conforme."""
    return learning.propose_and_publish(
        question=req.question,
        answer=req.answer,
        mots_cles=req.mots_cles or "",
        lang=req.lang or "fr",
        source_ref=req.source_ref or "",
    )


@app.get("/api/learning/journal")
def learning_journal_endpoint(limit: int = Query(50, ge=1, le=200)):
    """Consulte le journal d'auto-apprentissage (BF21)."""
    return learning.get_journal(limit=limit)


@app.delete("/api/learning/{journal_id}")
def learning_rollback_endpoint(journal_id: int):
    """Annule (rollback) une entrée publiée par l'auto-apprentissage (BF21)."""
    res = learning.rollback_entry(journal_id)
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error", "Introuvable"))
    return res


@app.get("/api/services")
def list_afi_services():
    """Liste les 8 Services officiels de l'AFI (BF22)."""
    return {"count": len(services_afi.AFI_SERVICES), "services": services_afi.list_services()}


@app.get("/api/services/{service_id}")
def get_afi_service(service_id: str):
    """Détails complets (conditions, pièces, frais, lieu de dépôt) d'un service AFI (BF22)."""
    res = services_afi.get_service_details(service_id)
    if not res.get("found"):
        raise HTTPException(status_code=404, detail="Service AFI introuvable")
    return res["service"]


@app.post("/api/besoins")
def register_besoin(req: BesoinRequest):
    """Enregistre un besoin non couvert ou hors périmètre dans chatbot_besoins (BF24)."""
    sid = req.session_id or str(uuid.uuid4())
    return services_afi.register_unmet_need(
        session_id=sid,
        question=req.question,
        lieux=req.lieux or "",
        superficie=req.superficie or "",
        secteurs=req.secteurs or "",
        budget=req.budget or "",
        lang=req.lang or "fr",
    )


@app.get("/api/besoins")
def list_besoins(limit: int = Query(25, ge=1, le=100)):
    """Consulte les besoins enregistrés dans chatbot_besoins (BF24)."""
    conn = db.get_conn()
    rows = [
        dict(r)
        for r in conn.execute(
            "SELECT id, session_id, lieux, superficie, secteurs, budget, questions, langue, created_at FROM chatbot_besoins ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    ]
    conn.close()
    return {"count": len(rows), "besoins": rows}
