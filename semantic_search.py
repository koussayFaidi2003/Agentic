"""
semantic_search.py — Recherche par le sens (BF17), reliée à l'ontologie (BF16).

Score hybride pour chaque connaissance ou extrait de source :
  - similarité d'embeddings denses multilingues (Gemini gemini-embedding-001) quand le
    moteur est disponible : « terrain », « plot », « أرض » se rapprochent par le sens ;
  - similarité lexicale (mots, bigrammes, n-grammes de caractères) robuste à l'arabizi ;
  - recouvrement des concepts de l'ontologie OWL (pont entre les 8 langues).
Si le moteur d'embeddings est en panne, la recherche continue sans lui (BNF4).
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from typing import Any, Optional

import numpy as np

import config
import database as db
import language
import ontology

EMBED_DIM = 512
DENSE_DIM = 768
DENSE_MODEL = config.get("GEMINI_EMBED_MODEL", "models/gemini-embedding-001")
CONCEPT_NAMES = [c["id"] for c in ontology.CONCEPT_DEFINITIONS]
TOTAL_DIM = EMBED_DIM + len(CONCEPT_NAMES)

_INDEX_CACHE: Optional[dict[str, Any]] = None
_DENSE_DISABLED = False


def _normalize(text: str) -> str:
    text = text.lower().strip()
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def _tokenize(text: str) -> list[str]:
    norm = _normalize(text)
    words = re.findall(r"[a-z0-9؀-ۿ]{2,}", norm)
    tokens = list(words)
    for i in range(len(words) - 1):
        tokens.append(f"{words[i]}_{words[i + 1]}")
    for w in words:
        if len(w) >= 4:
            for i in range(len(w) - 2):
                tokens.append(f"#{w[i:i+3]}#")
    return tokens


def _concept_vector(text: str) -> tuple[np.ndarray, list[str]]:
    """Projette le texte sur les familles de concepts de l'ontologie."""
    vec = np.zeros(len(CONCEPT_NAMES), dtype=np.float32)
    matched: list[str] = []
    for m in ontology.resolve_concept(text):
        if m["kind"] != "class":
            continue
        cname = m["concept"].split(":")[-1]
        if m["concept"] not in matched:
            matched.append(m["concept"])
        if cname in CONCEPT_NAMES:
            vec[CONCEPT_NAMES.index(cname)] += 1.0
    n = np.linalg.norm(vec)
    return (vec / n if n > 0 else vec), matched


def _lexical_vector(text: str) -> np.ndarray:
    vec = np.zeros(EMBED_DIM, dtype=np.float32)
    for tok in _tokenize(text):
        h = int(hashlib.blake2b(tok.encode("utf-8"), digest_size=8).hexdigest(), 16)
        vec[h % EMBED_DIM] += (1.0 if ((h >> 63) & 1) == 0 else -1.0) * (0.5 if tok.startswith("#") else 1.2)
    n = np.linalg.norm(vec)
    return vec / n if n > 0 else vec


def embed_text(text: str) -> tuple[np.ndarray, list[str]]:
    """Vecteur lexical + conceptuel (toujours disponible, sans API)."""
    text = language.normalize_for_understanding(text)
    concept_vec, matched = _concept_vector(text)
    combined = np.concatenate([_lexical_vector(text) * 0.75, concept_vec * 0.65]).astype(np.float32)
    n = np.linalg.norm(combined)
    return (combined / n if n > 0 else combined), matched


def dense_embed(texts: list[str], task: str = "retrieval_document", patient: bool = False) -> Optional[list[np.ndarray]]:
    """
    Embeddings denses multilingues Gemini (par lots). None si indisponible.
    patient=True (indexation) : petits lots + attente en cas de quota (429).
    patient=False (requête en direct) : un seul essai, pour ne jamais ralentir la réponse.
    """
    global _DENSE_DISABLED
    import time

    key = config.gemini_key()
    if not key or not texts or (_DENSE_DISABLED and not patient):
        return None
    try:
        import warnings
        warnings.filterwarnings("ignore")
        import google.generativeai as genai

        genai.configure(api_key=key)
    except Exception:
        return None
    out: list[np.ndarray] = []
    step = 20 if patient else 90
    for i in range(0, len(texts), step):
        batch = [t[:3000] for t in texts[i:i + step]]
        for attempt in range(3 if patient else 1):
            try:
                res = genai.embed_content(model=DENSE_MODEL, content=batch, task_type=task, output_dimensionality=DENSE_DIM,
                                         request_options={"timeout": 30 if patient else 8})
                break
            except Exception as e:
                quota = "429" in str(e) or "quota" in str(e).lower()
                if patient and quota and attempt < 2:
                    print(f"[Dalila embeddings] quota Gemini atteint, nouvel essai dans {15 * (attempt + 1)} s…")
                    time.sleep(15 * (attempt + 1))
                    continue
                print(f"[Dalila embeddings] moteur dense indisponible : {type(e).__name__}: {str(e)[:100]}")
                if not patient:
                    _DENSE_DISABLED = True  # repli lexical + ontologie pour la session
                return None
        embs = res["embedding"]
        if batch and embs and not isinstance(embs[0], list):
            embs = [embs]
        for e in embs:
            v = np.array(e, dtype=np.float32)
            n = np.linalg.norm(v)
            out.append(v / n if n > 0 else v)
        if patient:
            time.sleep(4)
    _DENSE_DISABLED = False
    return out


def _ensure_table(conn) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS semantic_embeddings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            doc_type TEXT NOT NULL,
            doc_id INTEGER NOT NULL,
            chunk_idx INTEGER DEFAULT 0,
            title TEXT,
            content TEXT,
            lang TEXT,
            url TEXT,
            concepts TEXT,
            vector_json TEXT NOT NULL,
            UNIQUE(doc_type, doc_id, chunk_idx)
        )
        """
    )
    cols = [r[1] for r in conn.execute("PRAGMA table_info(semantic_embeddings)")]
    if "dense_json" not in cols:
        conn.execute("ALTER TABLE semantic_embeddings ADD COLUMN dense_json TEXT")


def index_all(force: bool = False, dense: bool = True) -> dict[str, int]:
    """Indexe les connaissances actives et les extraits de sources."""
    global _INDEX_CACHE
    conn = db.get_conn()
    _ensure_table(conn)
    if force:
        conn.execute("DELETE FROM semantic_embeddings")

    docs: list[tuple] = []  # (doc_type, doc_id, idx, title, content, lang, url, full_text)
    for r in conn.execute("SELECT id, question, reponse, mots_cles, lang FROM chatbot_connaissances WHERE actif = 1"):
        docs.append(("connaissance", r["id"], 0, r["question"], r["reponse"], r["lang"] or "fr", None,
                     f"{r['question'] or ''} {r['mots_cles'] or ''} {r['reponse'] or ''}"))
    for s in conn.execute("SELECT id, source, url, titre, contenu FROM chatbot_sources"):
        content = (s["contenu"] or "").strip()
        for idx, i in enumerate(range(0, min(len(content), 4500), 800)):
            chunk = content[i:i + 900]
            docs.append(("source", s["id"], idx, s["titre"], chunk, "fr", s["url"], f"{s['titre'] or ''} {chunk}"))

    existing = {(r[0], r[1], r[2]): r[3] for r in conn.execute(
        "SELECT doc_type, doc_id, chunk_idx, dense_json FROM semantic_embeddings")}
    todo = [d for d in docs if (d[0], d[1], d[2]) not in existing]
    missing_dense = [d for d in docs if (d[0], d[1], d[2]) in existing and not existing[(d[0], d[1], d[2])]]

    dense_vecs = dense_embed([d[7] for d in todo], patient=True) if (todo and dense) else None
    for i, d in enumerate(todo):
        vec, concepts = embed_text(d[7])
        conn.execute(
            """INSERT OR REPLACE INTO semantic_embeddings
               (doc_type, doc_id, chunk_idx, title, content, lang, url, concepts, vector_json, dense_json)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (d[0], d[1], d[2], d[3], d[4], d[5], d[6], json.dumps(concepts, ensure_ascii=False),
             json.dumps([round(float(x), 5) for x in vec]),
             json.dumps([round(float(x), 5) for x in dense_vecs[i]]) if dense_vecs else None),
        )
    # Compléter les vecteurs denses manquants (ex : index créé sans clé Gemini)
    if missing_dense and dense:
        dense2 = dense_embed([d[7] for d in missing_dense], patient=True)
        if dense2:
            for d, v in zip(missing_dense, dense2):
                conn.execute("UPDATE semantic_embeddings SET dense_json = ? WHERE doc_type = ? AND doc_id = ? AND chunk_idx = ?",
                             (json.dumps([round(float(x), 5) for x in v]), d[0], d[1], d[2]))

    conn.commit()
    total = conn.execute("SELECT COUNT(*) FROM semantic_embeddings").fetchone()[0]
    n_dense = conn.execute("SELECT COUNT(*) FROM semantic_embeddings WHERE dense_json IS NOT NULL").fetchone()[0]
    conn.close()
    _INDEX_CACHE = None
    return {"indexed_new": len(todo), "total_vectors": total, "dense_vectors": n_dense}


def _load_index() -> dict[str, Any]:
    global _INDEX_CACHE
    if _INDEX_CACHE is not None:
        return _INDEX_CACHE
    conn = db.get_conn()
    _ensure_table(conn)
    if conn.execute("SELECT COUNT(*) FROM semantic_embeddings").fetchone()[0] == 0:
        conn.close()
        index_all(force=False)
        conn = db.get_conn()
    rows = conn.execute(
        """SELECT e.doc_type, e.doc_id, e.title, e.content, e.lang, e.url, e.concepts, e.vector_json, e.dense_json
           FROM semantic_embeddings e
           LEFT JOIN chatbot_connaissances k ON e.doc_type = 'connaissance' AND k.id = e.doc_id
           WHERE e.doc_type != 'connaissance' OR k.actif = 1"""
    ).fetchall()
    conn.close()

    meta, lex, dense, has_dense = [], [], [], []
    for r in rows:
        meta.append({"doc_type": r["doc_type"], "doc_id": r["doc_id"], "title": r["title"], "content": r["content"],
                     "lang": r["lang"], "url": r["url"], "concepts": json.loads(r["concepts"] or "[]")})
        lex.append(json.loads(r["vector_json"]))
        if r["dense_json"]:
            dense.append(json.loads(r["dense_json"]))
            has_dense.append(True)
        else:
            dense.append([0.0] * DENSE_DIM)
            has_dense.append(False)
    _INDEX_CACHE = {
        "meta": meta,
        "lex": np.array(lex, dtype=np.float32) if lex else np.zeros((0, TOTAL_DIM), dtype=np.float32),
        "dense": np.array(dense, dtype=np.float32) if dense else np.zeros((0, DENSE_DIM), dtype=np.float32),
        "has_dense": np.array(has_dense, dtype=bool),
    }
    return _INDEX_CACHE


def invalidate_cache() -> None:
    global _INDEX_CACHE
    _INDEX_CACHE = None


def search(query: str, limit: int = 5, min_score: float = 0.12) -> dict[str, Any]:
    """Recherche hybride (dense + lexicale + concepts)."""
    idx = _load_index()
    meta = idx["meta"]
    if not meta:
        return {"connaissances": [], "sources": [], "matched_concepts": [], "engine": "empty"}

    q_lex, q_concepts = embed_text(query)
    lex_scores = idx["lex"] @ q_lex if idx["lex"].shape[1] == q_lex.shape[0] else np.zeros(len(meta))
    engine = "lexical+ontologie"
    scores = lex_scores
    if idx["has_dense"].any():
        qd = dense_embed([language.normalize_for_understanding(query)], task="retrieval_query")
        if qd:
            dense_scores = idx["dense"] @ qd[0]
            # Les embeddings denses portent le sens ; le lexical garde la précision sur les noms propres
            scores = np.where(idx["has_dense"], 0.7 * dense_scores + 0.3 * lex_scores, lex_scores)
            engine = f"dense({DENSE_MODEL})+lexical+ontologie"
            min_score = max(min_score, 0.35)

    connaissances: list[dict] = []
    sources: list[dict] = []
    seen_src: set[int] = set()
    for i in np.argsort(scores)[::-1]:
        sc = float(scores[i])
        if sc < min_score:
            break
        m = meta[i]
        if m["doc_type"] == "connaissance" and len(connaissances) < limit:
            connaissances.append({"id": m["doc_id"], "question": m["title"], "reponse": m["content"], "lang": m["lang"],
                                  "score": round(sc, 4), "concepts": m["concepts"]})
        elif m["doc_type"] == "source" and len(sources) < limit and m["doc_id"] not in seen_src:
            seen_src.add(m["doc_id"])
            sources.append({"id": m["doc_id"], "source": "source_officielle", "titre": m["title"], "url": m["url"],
                            "extrait": (m["content"] or "")[:1200], "score": round(sc, 4), "concepts": m["concepts"]})
        if len(connaissances) >= limit and len(sources) >= limit:
            break
    return {"connaissances": connaissances, "sources": sources, "matched_concepts": q_concepts, "engine": engine}
