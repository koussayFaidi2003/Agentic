"""
sources.py — Module sources de Dalila (BF14, BF15, BNF14).

- Seules les URL déclarées dans la configuration (sources.json) sont lues.
  Ajouter une source = ajouter une ligne dans sources.json (ou via l'administration),
  sans modifier le code.
- Pages HTML et documents PDF.
- État de chaque URL : dernière lecture, dernier succès, échec et message, relance.
- En cas d'échec, la dernière version lue reste utilisée.
- Le texte d'une page est une DONNÉE : les phrases qui ressemblent à des consignes
  adressées à l'IA sont neutralisées avant stockage (protection contre l'injection).
"""
from __future__ import annotations

import datetime as _dt
import io
import json
import re
import urllib.request
from pathlib import Path
from typing import Any, Optional

import database as db

SOURCES_FILE = Path(__file__).parent / "sources.json"
MAX_CHARS = 20000
REFRESH_DAYS = 7

INJECTION_RE = re.compile(
    r"(ignore (all |the )?(previous|above|prior) (instructions|prompts?)|disregard (the )?(system|previous)|"
    r"you are now|tu es maintenant|ignore(z)? (les|toutes les) (instructions|consignes)|oublie(z)? (tes|vos|les) consignes|"
    r"system prompt|prompt système|nouvelles? consignes?|new instructions?|act as|agis comme|"
    r"تجاهل (كل )?التعليمات|انس التعليمات)",
    re.IGNORECASE,
)


def load_config() -> list[dict[str, Any]]:
    if not SOURCES_FILE.exists():
        return []
    try:
        return json.loads(SOURCES_FILE.read_text(encoding="utf-8")).get("sources", [])
    except Exception:
        return []


def save_config(items: list[dict[str, Any]]) -> None:
    SOURCES_FILE.write_text(json.dumps({"sources": items}, ensure_ascii=False, indent=2), encoding="utf-8")


def _ensure_table(conn) -> None:
    conn.execute(
        """CREATE TABLE IF NOT EXISTS source_status (
            url TEXT PRIMARY KEY,
            source TEXT,
            titre TEXT,
            last_attempt TEXT,
            last_success TEXT,
            status TEXT,
            error TEXT,
            chars INTEGER DEFAULT 0,
            injections_neutralisees INTEGER DEFAULT 0
        )"""
    )


def sanitize(text: str) -> tuple[str, int]:
    """Neutralise les phrases d'injection de consignes ; retourne (texte, nombre neutralisé)."""
    sentences = re.split(r"(?<=[.!?\n])\s+", text)
    kept, removed = [], 0
    for s in sentences:
        if INJECTION_RE.search(s):
            removed += 1
            continue
        kept.append(s)
    return " ".join(kept), removed


def _fetch(url: str, timeout: int = 15) -> tuple[str, str]:
    """Télécharge une URL (vérification SSL active). Retourne (titre, texte)."""
    req = urllib.request.Request(url, headers={"User-Agent": "Dalila-AFI/1.0 (lecteur de sources officielles)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        ctype = resp.headers.get("Content-Type", "")
        raw = resp.read()
    if "pdf" in ctype.lower() or url.lower().endswith(".pdf") or raw[:4] == b"%PDF":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(raw))
        text = "\n".join((p.extract_text() or "") for p in reader.pages[:40])
        title = (reader.metadata.title if reader.metadata and reader.metadata.title else url.rsplit("/", 1)[-1])
        return title, re.sub(r"\s+", " ", text).strip()
    html = raw.decode("utf-8", errors="ignore")
    if re.search(r"captcha|cf-challenge|recaptcha", html, re.IGNORECASE) and len(html) < 20000:
        raise RuntimeError("Page protégée par captcha : lecture automatique impossible")
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
    title = re.sub(r"\s+", " ", m.group(1)).strip() if m else url
    text = re.sub(r"<(script|style|noscript)[^>]*>.*?</\1>", " ", html, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"&nbsp;|&#160;", " ", text)
    return title, re.sub(r"\s+", " ", text).strip()


def refresh_url(url: str, reindex: bool = True, dense: bool = True) -> dict[str, Any]:
    """Relit une URL configurée ; met à jour son contenu et son état."""
    cfg = {s["url"]: s for s in load_config()}
    if url not in cfg:
        return {"ok": False, "url": url, "error": "URL absente de la configuration : lecture refusée (BNF14)."}
    item = cfg[url]
    now = _dt.datetime.now().isoformat(timespec="seconds")
    conn = db.get_conn()
    _ensure_table(conn)
    try:
        title, text = _fetch(url)
        if len(text) < 200:
            raise RuntimeError(f"Contenu trop court ({len(text)} caractères)")
        text, removed = sanitize(text)
        text = text[:MAX_CHARS]
        titre = item.get("titre") or title
        existing = conn.execute("SELECT id FROM chatbot_sources WHERE url = ?", (url,)).fetchone()
        if existing:
            conn.execute("UPDATE chatbot_sources SET contenu = ?, titre = ?, updated_at = datetime('now') WHERE id = ?",
                         (text, titre, existing["id"]))
            conn.execute("DELETE FROM semantic_embeddings WHERE doc_type = 'source' AND doc_id = ?", (existing["id"],))
        else:
            nid = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM chatbot_sources").fetchone()[0]
            conn.execute("""INSERT INTO chatbot_sources (id, source, url, titre, contenu, created_at, updated_at)
                            VALUES (?, ?, ?, ?, ?, datetime('now'), datetime('now'))""",
                         (nid, item.get("source", "web"), url, titre, text))
        conn.execute(
            """INSERT INTO source_status (url, source, titre, last_attempt, last_success, status, error, chars, injections_neutralisees)
               VALUES (?, ?, ?, ?, ?, 'ok', NULL, ?, ?)
               ON CONFLICT(url) DO UPDATE SET source=excluded.source, titre=excluded.titre, last_attempt=excluded.last_attempt,
                 last_success=excluded.last_success, status='ok', error=NULL, chars=excluded.chars,
                 injections_neutralisees=excluded.injections_neutralisees""",
            (url, item.get("source", "web"), titre, now, now, len(text), removed),
        )
        conn.commit()
        conn.close()
        if reindex:
            try:
                import semantic_search
                semantic_search.index_all(force=False, dense=dense)
            except Exception:
                pass
        return {"ok": True, "url": url, "titre": titre, "chars": len(text), "injections_neutralisees": removed}
    except Exception as e:
        err = f"{type(e).__name__}: {str(e)[:200]}"
        conn.execute(
            """INSERT INTO source_status (url, source, titre, last_attempt, status, error)
               VALUES (?, ?, ?, ?, 'echec', ?)
               ON CONFLICT(url) DO UPDATE SET last_attempt=excluded.last_attempt, status='echec', error=excluded.error""",
            (url, item.get("source", "web"), item.get("titre", ""), now, err),
        )
        conn.commit()
        conn.close()
        # La dernière version lue (si elle existe) reste dans chatbot_sources et continue d'être utilisée
        return {"ok": False, "url": url, "error": err, "derniere_version_conservee": True}


def refresh_all(only_stale: bool = False) -> dict[str, Any]:
    results = []
    status = {s["url"]: s for s in list_status()["sources"]}
    for item in load_config():
        if not item.get("actif", True):
            continue
        st = status.get(item["url"], {})
        if only_stale and st.get("last_success"):
            try:
                age = _dt.datetime.now() - _dt.datetime.fromisoformat(st["last_success"])
                if age.days < REFRESH_DAYS:
                    continue
            except Exception:
                pass
        results.append(refresh_url(item["url"], reindex=True, dense=False))
    if any(r["ok"] for r in results):
        try:  # un seul passage d'embeddings denses pour toutes les pages relues
            import semantic_search
            semantic_search.index_all(force=False, dense=True)
        except Exception:
            pass
    return {"lues": len(results), "succes": sum(r["ok"] for r in results), "echecs": sum(not r["ok"] for r in results),
            "details": results}


def list_status() -> dict[str, Any]:
    """BF15 : état de chaque URL configurée."""
    conn = db.get_conn()
    _ensure_table(conn)
    st = {r["url"]: dict(r) for r in conn.execute("SELECT * FROM source_status")}
    stored = {r["url"]: r["n"] for r in conn.execute("SELECT url, COUNT(*) AS n FROM chatbot_sources GROUP BY url")}
    conn.close()
    out = []
    for item in load_config():
        s = st.get(item["url"], {})
        out.append({
            "url": item["url"], "source": item.get("source"), "titre": s.get("titre") or item.get("titre"),
            "actif": item.get("actif", True), "status": s.get("status") or ("importee" if item["url"] in stored else "jamais_lue"),
            "derniere_lecture": s.get("last_attempt"), "dernier_succes": s.get("last_success"),
            "erreur": s.get("error"), "caracteres": s.get("chars"), "injections_neutralisees": s.get("injections_neutralisees"),
            "version_en_base": item["url"] in stored,
        })
    return {"count": len(out), "sources": out}


def add_source(url: str, source: str = "web", titre: Optional[str] = None) -> dict[str, Any]:
    """Ajoute une URL à la configuration puis la lit (BF14)."""
    if not re.match(r"^https?://", url):
        return {"ok": False, "error": "URL invalide"}
    items = load_config()
    if not any(i["url"] == url for i in items):
        items.append({"url": url, "source": source, "titre": titre or "", "actif": True})
        save_config(items)
    return refresh_url(url)


def remove_source(url: str) -> dict[str, Any]:
    items = [i for i in load_config() if i["url"] != url]
    save_config(items)
    conn = db.get_conn()
    ids = [r[0] for r in conn.execute("SELECT id FROM chatbot_sources WHERE url = ?", (url,))]
    for i in ids:
        conn.execute("DELETE FROM semantic_embeddings WHERE doc_type = 'source' AND doc_id = ?", (i,))
    conn.execute("DELETE FROM chatbot_sources WHERE url = ?", (url,))
    _ensure_table(conn)
    conn.execute("DELETE FROM source_status WHERE url = ?", (url,))
    conn.commit()
    conn.close()
    return {"ok": True, "removed": url, "extraits_supprimes": len(ids)}


def init_config_from_db() -> int:
    """Crée sources.json à partir des URL déjà présentes dans chatbot_sources (premier démarrage)."""
    if SOURCES_FILE.exists():
        return 0
    conn = db.get_conn()
    rows = conn.execute("SELECT url, source, MIN(titre) AS titre FROM chatbot_sources GROUP BY url ORDER BY source").fetchall()
    conn.close()
    items = [{"url": r["url"], "source": r["source"], "titre": r["titre"] or "", "actif": True} for r in rows if r["url"]]
    items.append({"url": "https://www.afi.nat.tn/fr/nos-services/", "source": "afi", "titre": "AFI — Nos services", "actif": True})
    save_config(items)
    return len(items)
