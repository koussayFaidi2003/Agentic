"""
main.py — Service HTTP de Dalila (FastAPI) : module communication + administration.

Service Python séparé exposant une API HTTP, comme le permet le cahier des charges
(section VI.1) ; l'application Laravel peut appeler POST /carte/chatbot.
"""
from __future__ import annotations

import io
import re
import threading
import uuid
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import agent as dalila_agent
import config
import database as db
import demandes
import language
import learning
import ontology
import semantic_search
import services_afi
import sources

app = FastAPI(
    title="Dalila — Agent IA AFI",
    description="Agent IA multilingue (8 langues, voix) de l'Agence Foncière Industrielle : zones, lots, services AFI, "
                "ontologie OWL, apprentissage contrôlé.",
    version="2.0.0",
)
app.add_middleware(CORSMiddleware, allow_origins=str(config.get("CORS_ORIGINS", "*")).split(","),
                   allow_methods=["*"], allow_headers=["*"])

STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def require_admin(x_admin_token: Optional[str] = Header(default=None)) -> None:
    """Contrôle d'accès des fonctions d'administration (agent de l'AFI, administrateur)."""
    expected = str(config.get("ADMIN_TOKEN", "") or "")
    if expected and x_admin_token != expected:
        raise HTTPException(status_code=401, detail="Jeton d'administration requis (en-tête X-Admin-Token).")


@app.on_event("startup")
def _startup() -> None:
    sources.init_config_from_db()

    def warm():
        try:
            ontology.get_graph()
            semantic_search._load_index()
        except Exception as e:
            print(f"[Dalila startup] {e}")

    def weekly_sources():
        """BNF14 : chaque URL configurée est relue au moins une fois par semaine (vérification toutes les 6 h)."""
        import time as _t
        _t.sleep(60)
        while str(config.get("SOURCES_AUTO_REFRESH", "1")) == "1":
            try:
                r = sources.refresh_all(only_stale=True)
                if r["lues"]:
                    print(f"[Dalila sources] relecture hebdomadaire : {r['succes']} succès, {r['echecs']} échecs")
            except Exception as e:
                print(f"[Dalila sources] {e}")
            _t.sleep(6 * 3600)

    threading.Thread(target=warm, daemon=True).start()
    threading.Thread(target=weekly_sources, daemon=True).start()


# ── Pages ────────────────────────────────────────────────────────────────────
@app.get("/", include_in_schema=False)
def serve_frontend():
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/admin", include_in_schema=False)
def serve_admin():
    return FileResponse(str(STATIC_DIR / "admin.html"))


# ── Modèles ──────────────────────────────────────────────────────────────────
class ChatRequest(BaseModel):
    message: str = Field(..., max_length=2000)
    session_id: Optional[str] = None
    lang: Optional[str] = "fr"
    history: Optional[list[dict]] = None
    contexte: Optional[dict] = None


class CarteChatbotRequest(BaseModel):
    message: str = Field(..., max_length=2000)
    history: Optional[list[dict]] = None
    lang: Optional[str] = "fr"
    contexte: Optional[dict] = None
    session_id: Optional[str] = None


class FeedbackRequest(BaseModel):
    log_id: Optional[int] = None
    session_id: str
    useful: bool
    comment: Optional[str] = ""


class TtsRequest(BaseModel):
    text: str
    lang: Optional[str] = "fr"


class SparqlRequest(BaseModel):
    query: str


class SourceRequest(BaseModel):
    url: str
    source: Optional[str] = "web"
    titre: Optional[str] = None


class LearningProposeRequest(BaseModel):
    question: str
    answer: str
    source_ref: str
    source_text: Optional[str] = ""
    lang: Optional[str] = "fr"


class BesoinRequest(BaseModel):
    session_id: Optional[str] = None
    question: str
    lieux: Optional[str] = ""
    superficie: Optional[str] = ""
    secteurs: Optional[str] = ""
    budget: Optional[str] = ""
    lang: Optional[str] = "fr"


class ConfirmRequest(BaseModel):
    confirmation: bool = False
    raison_sociale: Optional[str] = None
    projet: Optional[dict] = None


# ── Santé et configuration ───────────────────────────────────────────────────
@app.get("/api/health")
def health():
    conn = db.get_conn()
    zones_cnt = conn.execute("SELECT COUNT(*) FROM zones").fetchone()[0]
    lots_cnt = conn.execute("SELECT COUNT(*) FROM lots WHERE LOT_ETAT = 1 AND (LOT_PROMOTEUR IS NULL OR LOT_PROMOTEUR = '')").fetchone()[0]
    conn.close()
    return {
        "status": "ok", "service": "Dalila AFI API", "version": app.version,
        "zones_count": zones_cnt, "available_lots_count": lots_cnt,
        "moteurs": {"llm_order": config.llm_order(), "groq": bool(config.groq_key()), "gemini": bool(config.gemini_key()),
                    "tts": config.TTS_ENGINE, "stt": config.STT_ENGINE},
        "langues_actives": config.active_langs(),
    }


@app.get("/api/config")
def public_config():
    """Réglages lus par la page : langues actives, codes voix, moteur de dictée."""
    return {
        "langues": [{"code": l, "nom": language.LANG_NAMES[l]["native"], "voix": language.VOICE_CODES[l],
                     "rtl": l in ("ar", "dz", "ly")} for l in config.active_langs()],
        "stt_engine": config.STT_ENGINE, "stt_serveur_disponible": bool(config.groq_key()),
        "tts_engine": config.TTS_ENGINE,
    }


# ── Données AFI ──────────────────────────────────────────────────────────────
@app.get("/api/governorates")
def list_governorates():
    return [{"id": k, **v} for k, v in db.GOUVERNORATS.items()]


@app.get("/api/zones")
def list_zones(gouv: Optional[str] = None, dev_reg: Optional[bool] = None, max_prix: Optional[float] = None,
               min_sup: Optional[int] = None, q: Optional[str] = None, available_only: bool = False,
               limit: int = Query(20, ge=1, le=200)):
    zones = db.search_zones(gouv=gouv, dev_reg=dev_reg, max_prix=max_prix, min_sup=min_sup, query=q,
                            only_with_available_lots=available_only, limit=limit)
    return {"count": len(zones), "zones": zones}


@app.get("/api/zones/{code_zone}")
def zone_detail(code_zone: int):
    zone = db.get_zone_details(code_zone)
    if not zone:
        raise HTTPException(status_code=404, detail="Zone introuvable")
    zone["cahier_charges_pdf"] = dalila_agent._find_zone_pdf(code_zone)
    return zone


@app.get("/api/lots")
def list_lots(zone_id: Optional[str] = None, gouv: Optional[str] = None, min_sup: Optional[int] = None,
              max_sup: Optional[int] = None, available_only: bool = True, limit: int = Query(25, ge=1, le=100)):
    lots = db.search_lots(zone_id=zone_id, gouv=gouv, min_sup=min_sup, max_sup=max_sup, available_only=available_only, limit=limit)
    return {"count": len(lots), "lots": lots}


@app.get("/api/lots/best")
def best_lots(min_sup: Optional[int] = None, max_sup: Optional[int] = None, near: Optional[str] = None,
              max_km: Optional[float] = None, gouv: Optional[str] = None, sort: str = "prix"):
    """Recherche + proximité + comparaison (BF10)."""
    return db.find_best_lots(min_sup=min_sup, max_sup=max_sup, near=near, max_km=max_km, gouv=gouv, sort=sort)


# ── Carte (zones, lots, proximité) ───────────────────────────────────────────
@app.get("/api/map/zones")
def map_zones():
    """Zones de la carte publique : position, prix, lots disponibles."""
    zones = db.map_zones()
    return {"count": len(zones), "zones": [{
        "code_zone": z["code_zone"], "nom": z["zone_libelle_francais"], "nom_ar": z["zone_libelle_arabe"],
        "gouvernorat": z["gouvernorat_fr"], "gouvernorat_ar": z["gouvernorat_ar"], "lat": z["lat"], "lng": z["lng"],
        "prix_dt_m2": z["prixunitaire"] or None, "dev_regional": z["is_dev_reg"],
        "lots_disponibles": z["lots_disponibles"], "a_des_polygones": z["nb_polygones"] > 0,
    } for z in zones]}


@app.get("/api/map/zones/{code_zone}/lots")
def map_zone_lots(code_zone: int):
    """Polygones des lots d'une zone avec leur statut (disponible / occupé), superficie et prix."""
    res = db.zone_lots_geo(code_zone)
    if not res["zone"]:
        raise HTTPException(status_code=404, detail="Zone introuvable")
    res["zone"]["cahier_charges_pdf"] = dalila_agent._find_zone_pdf(code_zone)
    return res


@app.get("/api/map/near")
def map_near(lat: float = Query(..., ge=30, le=38), lng: float = Query(..., ge=7, le=12),
             radius_km: float = Query(30, gt=0, le=200), limit: int = Query(10, ge=1, le=50)):
    """Zones avec lots disponibles autour d'un point cliqué sur la carte."""
    return {"centre": {"lat": lat, "lng": lng}, "radius_km": radius_km, "zones": db.zones_near(lat, lng, radius_km, limit=limit)}


@app.get("/api/knowledge")
def knowledge_search(q: str = Query(..., min_length=2)):
    return db.search_knowledge(q)


@app.get("/api/pdf/{filename}")
def serve_zone_pdf(filename: str):
    safe_name = Path(filename).name
    pdf_path = config.PDF_DIR / safe_name
    if not pdf_path.exists() or pdf_path.suffix.lower() != ".pdf":
        raise HTTPException(status_code=404, detail="Cahier des charges PDF introuvable")
    return FileResponse(str(pdf_path), media_type="application/pdf", filename=safe_name)


# ── Conversation (F01-F06) ───────────────────────────────────────────────────
@app.post("/api/chat")
def chat_endpoint(req: ChatRequest):
    session_id = req.session_id or str(uuid.uuid4())
    return dalila_agent.chat_with_dalila(message=req.message[:500], session_id=session_id, lang=req.lang or "fr",
                                         history=req.history, contexte=req.contexte)


@app.post("/carte/chatbot")
def carte_chatbot_endpoint(req: CarteChatbotRequest):
    """Flux officiel du cahier des charges (section IV.2) : message, history, lang, contexte -> message, log_id, source, action."""
    session_id = req.session_id or str(uuid.uuid4())
    res = dalila_agent.chat_with_dalila(message=req.message[:500], session_id=session_id, lang=req.lang or "fr",
                                        history=req.history, contexte=req.contexte)
    return {
        "message": res["reply"], "log_id": res.get("log_id"),
        "source": ", ".join(res.get("tools_used", [])) or res["mode"], "action": res.get("action"),
        "session_id": res["session_id"], "mode": res["mode"], "lang": res["lang"], "voice_code": res["voice_code"],
    }


@app.post("/api/feedback")
def feedback_endpoint(req: FeedbackRequest):
    """Avis utile / pas utile (F06) ; un avis négatif alimente l'apprentissage."""
    conn = db.get_conn()
    learning._ensure_tables(conn)
    conn.close()
    ok = db.save_feedback(req.log_id, req.session_id, req.useful, req.comment or "")
    return {"status": "ok" if ok else "error"}


@app.get("/api/language/detect")
def detect_language(q: str = Query(..., min_length=1)):
    """Module langue (BF1) : langue, écriture, confiance."""
    return language.detect_language(q)


# ── Voix (BF7, BF8) ──────────────────────────────────────────────────────────
# Extraits audio déjà synthétisés (texte lu -> mp3), pour ne pas refaire attendre le visiteur
_TTS_CACHE: dict[tuple[str, str], bytes] = {}


@app.post("/api/tts")
def tts_endpoint(req: TtsRequest):
    """Lecture vocale serveur (gTTS). Dialecte sans voix dédiée : lu en arabe, avec un avis (en-tête X-TTS-Notice)."""
    from gtts import gTTS
    from urllib.parse import quote

    text = re.sub(r"\[\[(?:ZONE|LOT|PDF):[^:\]]*:([^\]]+)\]\]", r"\1", req.text or "")
    text = re.sub(r"\[\[CHOIX:([^\]]+)\]\]", r"\1.", text)
    text = re.sub(r"\[\[FORM:[^\]]*\]\]|[#*_`|>]", " ", text).strip()[:1500]
    if not text:
        raise HTTPException(status_code=400, detail="Texte vide")
    plan = language.tts_plan(text, req.lang or "fr")
    key = (plan["tts_lang"], plan["text"])
    audio = _TTS_CACHE.get(key)
    if audio is None:
        buf = io.BytesIO()
        try:
            gTTS(text=plan["text"], lang=plan["tts_lang"]).write_to_fp(buf)
        except Exception as e:
            # BNF4 : la réponse reste disponible en texte ; la page passe à la voix du navigateur
            raise HTTPException(status_code=503, detail=f"Synthèse vocale indisponible : {type(e).__name__}")
        audio = buf.getvalue()
        if len(_TTS_CACHE) >= 300:   # mémoire bornée : on retire l'extrait le plus ancien
            _TTS_CACHE.pop(next(iter(_TTS_CACHE)), None)
        _TTS_CACHE[key] = audio
    headers = {"X-TTS-Lang": plan["tts_lang"]}
    if plan["notice"]:
        headers["X-TTS-Notice"] = quote(plan["notice"])
    return StreamingResponse(io.BytesIO(audio), media_type="audio/mpeg", headers=headers)


@app.post("/api/stt")
async def stt_endpoint(audio: UploadFile = File(...), lang: str = Form("tn")):
    """
    Reconnaissance vocale serveur (Whisper sur Groq) pour les langues mal couvertes par le navigateur.
    L'audio est traité en mémoire et n'est jamais conservé (BNF8).
    """
    if not config.groq_key():
        raise HTTPException(status_code=503, detail="Reconnaissance vocale serveur non configurée")
    data = await audio.read()
    if len(data) > 15 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Audio trop long")
    try:
        from groq import Groq

        client = Groq(api_key=config.groq_key(), timeout=20)
        whisper_lang = {"tn": "ar", "dz": "ar", "ly": "ar", "ar": "ar", "fr": "fr", "en": "en", "de": "de", "tr": "tr"}.get(lang)
        res = client.audio.transcriptions.create(
            file=(audio.filename or "audio.webm", data), model=config.GROQ_STT_MODEL,
            language=whisper_lang, temperature=0.0,
            prompt="Agence Foncière Industrielle, AFI, zone industrielle, terrain, lot, m², Sfax, Sousse, Bizerte, Gabès"
                   if lang not in ("tn", "dz", "ly", "ar") else "الوكالة العقارية الصناعية، منطقة صناعية، أرض، مقسم، صفاقس، سوسة",
        )
        text = (res.text or "").strip()
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Reconnaissance vocale indisponible : {type(e).__name__}")
    finally:
        del data
    return {"text": text, "lang": lang, "detected": language.detect_language(text, fallback=lang)}


# ── Services AFI (BF22-BF24) ─────────────────────────────────────────────────
@app.get("/api/services")
def list_afi_services(lang: str = "fr"):
    return {"count": len(services_afi.AFI_SERVICES), "services": services_afi.list_services(lang)}


@app.get("/api/services/route")
def route_service(q: str = Query(..., min_length=2), lang: Optional[str] = None):
    return services_afi.route_need(q, lang)


@app.get("/api/services/{service_id}")
def get_afi_service(service_id: str, lang: str = "fr"):
    s = services_afi._service_by_id(service_id)
    if not s:
        raise HTTPException(status_code=404, detail="Service AFI introuvable")
    return services_afi.build_sheet(s, lang)


@app.post("/api/besoins")
def register_besoin(req: BesoinRequest):
    return services_afi.register_unmet_need(session_id=req.session_id or str(uuid.uuid4()), question=req.question,
                                            lieux=req.lieux or "", superficie=req.superficie or "", secteurs=req.secteurs or "",
                                            budget=req.budget or "", lang=req.lang or "fr")


@app.get("/api/besoins", dependencies=[Depends(require_admin)])
def list_besoins(limit: int = Query(50, ge=1, le=200)):
    conn = db.get_conn()
    rows = [dict(r) for r in conn.execute(
        "SELECT id, session_id, lieux, superficie, secteurs, budget, questions, langue, created_at FROM chatbot_besoins "
        "ORDER BY id DESC LIMIT ?", (limit,)).fetchall()]
    conn.close()
    return {"count": len(rows), "besoins": rows}


# ── Demande d'acquisition (BF11) ─────────────────────────────────────────────
@app.get("/api/demandes/{demande_id}")
def get_demande(demande_id: int):
    d = demandes.get(demande_id)
    if not d:
        raise HTTPException(status_code=404, detail="Demande introuvable")
    return d


@app.post("/api/demandes/{demande_id}/confirm")
def confirm_demande(demande_id: int, req: ConfirmRequest):
    res = demandes.confirm(demande_id, {"raison_sociale": req.raison_sociale, "projet": req.projet}, req.confirmation)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error"))
    return res


# ── Ontologie (BF16, BF17, BF20, BNF19) ──────────────────────────────────────
@app.get("/api/ontology/resolve")
def ontology_resolve(q: str = Query(..., min_length=2)):
    return ontology.query_ontology(q)


@app.get("/api/ontology/advise")
def ontology_advise(q: str = Query(..., min_length=2)):
    return ontology.advise_for_project(q) or {"found": False}


@app.post("/api/ontology/sparql")
def ontology_sparql(req: SparqlRequest):
    q = req.query.strip()
    if not re.match(r"^\s*(PREFIX[^\n]*\n\s*)*SELECT\b", q, re.IGNORECASE) or re.search(r"\b(INSERT|DELETE|LOAD|CLEAR|DROP)\b", q, re.IGNORECASE):
        raise HTTPException(status_code=400, detail="Seules les requêtes SPARQL SELECT sont autorisées.")
    try:
        rows = ontology.run_sparql(q)
        return {"count": len(rows), "results": rows[:500]}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Erreur SPARQL : {e}")


@app.get("/api/ontology/export")
def ontology_export(fmt: str = Query("ttl", pattern="^(ttl|owl)$")):
    ontology.get_graph()
    path = ontology.ONTOLOGY_TTL if fmt == "ttl" else ontology.ONTOLOGY_OWL
    return FileResponse(str(path), media_type="text/turtle" if fmt == "ttl" else "application/rdf+xml", filename=path.name)


@app.get("/api/ontology/check")
def ontology_check():
    return ontology.check_consistency()


@app.post("/api/ontology/rebuild", dependencies=[Depends(require_admin)])
def ontology_rebuild():
    g = ontology.build_ontology(export=True)
    ontology.invalidate()
    return {"triples": len(g), **ontology.check_consistency()}


# ── Recherche sémantique (BF17) ──────────────────────────────────────────────
@app.get("/api/semantic/search")
def semantic_search_endpoint(q: str = Query(..., min_length=2), limit: int = Query(5, ge=1, le=20)):
    return semantic_search.search(q, limit=limit)


@app.post("/api/semantic/reindex", dependencies=[Depends(require_admin)])
def semantic_reindex_endpoint(force: bool = False):
    return semantic_search.index_all(force=force)


# ── Sources (BF14, BF15) ─────────────────────────────────────────────────────
@app.get("/api/sources", dependencies=[Depends(require_admin)])
def sources_status():
    return sources.list_status()


@app.post("/api/sources", dependencies=[Depends(require_admin)])
def sources_add(req: SourceRequest):
    return sources.add_source(req.url, req.source or "web", req.titre)


@app.post("/api/sources/url", dependencies=[Depends(require_admin)])
def sources_add_legacy(req: SourceRequest):
    return sources.add_source(req.url, req.source or "web", req.titre)


@app.post("/api/sources/refresh", dependencies=[Depends(require_admin)])
def sources_refresh(url: Optional[str] = None, only_stale: bool = False):
    return sources.refresh_url(url) if url else sources.refresh_all(only_stale=only_stale)


@app.delete("/api/sources", dependencies=[Depends(require_admin)])
def sources_remove(url: str):
    return sources.remove_source(url)


# ── Apprentissage (BF12, BF18, BF19, BF21, BNF17) ────────────────────────────
@app.post("/api/learning/run", dependencies=[Depends(require_admin)])
def learning_run_endpoint(limit: int = Query(5, ge=1, le=20), dry_run: bool = False):
    return learning.run_learning_cycle(limit=limit, dry_run=dry_run)


@app.post("/api/learning/propose", dependencies=[Depends(require_admin)])
def learning_propose_endpoint(req: LearningProposeRequest):
    return learning.propose_and_publish(question=req.question, answer=req.answer, lang=req.lang or "fr",
                                        source_ref=req.source_ref, source_text=req.source_text or "")


@app.get("/api/learning/journal", dependencies=[Depends(require_admin)])
def learning_journal_endpoint(limit: int = Query(50, ge=1, le=200)):
    return learning.get_journal(limit=limit)


@app.delete("/api/learning/{journal_id}", dependencies=[Depends(require_admin)])
def learning_rollback_endpoint(journal_id: int):
    res = learning.rollback_entry(journal_id)
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error", "Introuvable"))
    return res


@app.get("/api/learning/dialect-misunderstood", dependencies=[Depends(require_admin)])
def learning_dialect(limit: int = Query(100, ge=1, le=500)):
    return learning.dialect_misunderstood(limit=limit)


@app.get("/api/learning/problems", dependencies=[Depends(require_admin)])
def learning_problems(limit: int = Query(100, ge=1, le=500)):
    items = learning.find_problem_questions(limit=limit)
    return {"count": len(items), "questions": items}


@app.get("/api/learning/gain", dependencies=[Depends(require_admin)])
def learning_gain():
    return learning.measure_learning_gain()


@app.exception_handler(Exception)
async def _generic_error(_, exc: Exception):
    # BNF4 : jamais de message d'erreur brut côté visiteur
    print(f"[Dalila] erreur : {type(exc).__name__}: {exc}")
    return JSONResponse(status_code=500, content={
        "message": "Désolée, une erreur technique est survenue. Vous pouvez réessayer ou contacter l'AFI au +216 71 124 260.",
        "error": type(exc).__name__})
