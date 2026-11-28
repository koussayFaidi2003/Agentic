"""
main.py — Backend FastAPI pour Dalila (Use Case 1 : Assistante IA Investisseurs AFI).
"""
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from pathlib import Path
from typing import Optional
import uuid

import database as db
import agent as dalila_agent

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
