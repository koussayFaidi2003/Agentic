"""
semantic_search.py — Moteur de recherche sémantique par embeddings (BF17).
Relie les embeddings vectoriels (L2-normalisés) à l'ontologie OWL/RDF (BF16)
pour supporter les requêtes multilingues (FR, AR, EN, Derja/Arabizi)
sur chatbot_connaissances et chatbot_sources.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import unicodedata
from typing import Any, Optional

import numpy as np

import database as db
import ontology

EMBED_DIM = 512
CONCEPT_NAMES = [c["id"] for c in ontology.CONCEPT_DEFINITIONS]
TOTAL_DIM = EMBED_DIM + len(CONCEPT_NAMES)

_INDEX_CACHE: Optional[dict[str, Any]] = None


def _normalize(text: str) -> str:
    text = text.lower().strip()
    # Normalisation des accents latins tout en préservant l'arabe
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def _tokenize(text: str) -> list[str]:
    norm = _normalize(text)
    words = re.findall(r"[a-z0-9\u0600-\u06FF]{2,}", norm)
    tokens = list(words)
    # Bigrammes de mots
    for i in range(len(words) - 1):
        tokens.append(f"{words[i]}_{words[i + 1]}")
    # N-grammes de caractères (robustesse morphologique AR/FR/Arabizi)
    for w in words:
        if len(w) >= 4:
            for i in range(len(w) - 2):
                tokens.append(f"#{w[i:i+3]}#")
    return tokens


def _concept_vector(text: str) -> tuple[np.ndarray, list[str]]:
    """Projette le texte sur les concepts de l'ontologie OWL/RDF."""
    vec = np.zeros(len(CONCEPT_NAMES), dtype=np.float32)
    matched_concepts: list[str] = []
    words = re.findall(r"[a-z0-9\u0600-\u06FF]{2,}", text.lower())
    candidates = [text] + words[:12]

    seen: set[str] = set()
    for cand in candidates:
        for m in ontology.resolve_concept(cand):
            if m["kind"] == "class":
                cname = m["concept"].split(":")[-1]
                if cname not in seen:
                    seen.add(cname)
                    matched_concepts.append(m["concept"])
                if cname in CONCEPT_NAMES:
                    idx = CONCEPT_NAMES.index(cname)
                    vec[idx] += 2.5  # poids fort pour l'alignement ontologique

    norm = np.linalg.norm(vec)
    if norm > 0:
        vec /= norm
    return vec, matched_concepts


def embed_text(text: str) -> tuple[np.ndarray, list[str]]:
    """
    Génère un vecteur d'embedding L2-normalisé combinant :
    - Projection dense par hachage sémantique (mots, bigrammes, sous-mots)
    - Alignement sur les concepts de l'ontologie AFI (pont multilingue FR/AR/EN/Derja)
    """
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip() or os.environ.get("GOOGLE_API_KEY", "").strip()
    concept_vec, matched_concepts = _concept_vector(text)

    if gemini_key:
        try:
            import google.generativeai as genai
            genai.configure(api_key=gemini_key)
            res = genai.embed_content(model="models/text-embedding-004", content=text[:4000])
            emb = np.array(res["embedding"], dtype=np.float32)
            n = np.linalg.norm(emb)
            if n > 0:
                emb /= n
            return emb, matched_concepts
        except Exception:
            pass

    lex_vec = np.zeros(EMBED_DIM, dtype=np.float32)
    for tok in _tokenize(text):
        h = int(hashlib.blake2b(tok.encode("utf-8"), digest_size=8).hexdigest(), 16)
        idx = h % EMBED_DIM
        sign = 1.0 if ((h >> 63) & 1) == 0 else -1.0
        weight = 0.5 if tok.startswith("#") else 1.2
        lex_vec[idx] += sign * weight

    n = np.linalg.norm(lex_vec)
    if n > 0:
        lex_vec /= n

    # Fusion pondérée (70% lexical/morphologique, 30% conceptuel ontologique)
    combined = np.concatenate([lex_vec * 0.75, concept_vec * 0.65]).astype(np.float32)
    cn = np.linalg.norm(combined)
    if cn > 0:
        combined /= cn
    return combined, matched_concepts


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


def index_all(force: bool = False) -> dict[str, int]:
    """Indexe toutes les connaissances et sources dans semantic_embeddings."""
    global _INDEX_CACHE
    conn = db.get_conn()
    _ensure_table(conn)

    if force:
        conn.execute("DELETE FROM semantic_embeddings")

    conn_count = 0
    src_count = 0

    # 1. chatbot_connaissances
    rows = conn.execute(
        "SELECT id, question, reponse, mots_cles, lang FROM chatbot_connaissances WHERE actif = 1"
    ).fetchall()
    for r in rows:
        exists = conn.execute(
            "SELECT 1 FROM semantic_embeddings WHERE doc_type='connaissance' AND doc_id=? AND chunk_idx=0",
            (r["id"],),
        ).fetchone()
        if exists and not force:
            continue
        full_text = f"{r['question'] or ''} {r['mots_cles'] or ''} {r['reponse'] or ''}"
        vec, concepts = embed_text(full_text)
        conn.execute(
            """
            INSERT OR REPLACE INTO semantic_embeddings
            (doc_type, doc_id, chunk_idx, title, content, lang, url, concepts, vector_json)
            VALUES (?, ?, 0, ?, ?, ?, NULL, ?, ?)
            """,
            (
                "connaissance",
                r["id"],
                r["question"],
                r["reponse"],
                r["lang"] or "fr",
                json.dumps(concepts, ensure_ascii=False),
                json.dumps(vec.tolist()),
            ),
        )
        conn_count += 1

    # 2. chatbot_sources (découpage en passages de ~900 caractères)
    srows = conn.execute("SELECT id, source, url, titre, contenu FROM chatbot_sources").fetchall()
    for s in srows:
        content = (s["contenu"] or "").strip()
        if not content:
            continue
        chunks = [content[i : i + 900] for i in range(0, min(len(content), 4500), 800)]
        for idx, chunk in enumerate(chunks):
            exists = conn.execute(
                "SELECT 1 FROM semantic_embeddings WHERE doc_type='source' AND doc_id=? AND chunk_idx=?",
                (s["id"], idx),
            ).fetchone()
            if exists and not force:
                continue
            full_text = f"{s['titre'] or ''} {chunk}"
            vec, concepts = embed_text(full_text)
            conn.execute(
                """
                INSERT OR REPLACE INTO semantic_embeddings
                (doc_type, doc_id, chunk_idx, title, content, lang, url, concepts, vector_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "source",
                    s["id"],
                    idx,
                    s["titre"],
                    chunk,
                    "fr",
                    s["url"],
                    json.dumps(concepts, ensure_ascii=False),
                    json.dumps(vec.tolist()),
                ),
            )
            src_count += 1

    conn.commit()
    total = conn.execute("SELECT COUNT(*) FROM semantic_embeddings").fetchone()[0]
    conn.close()
    _INDEX_CACHE = None
    return {"indexed_connaissances": conn_count, "indexed_source_chunks": src_count, "total_vectors": total}


def _load_index() -> dict[str, Any]:
    global _INDEX_CACHE
    if _INDEX_CACHE is not None:
        return _INDEX_CACHE

    conn = db.get_conn()
    _ensure_table(conn)
    rows = conn.execute(
        "SELECT doc_type, doc_id, title, content, lang, url, concepts, vector_json FROM semantic_embeddings"
    ).fetchall()
    conn.close()

    if not rows:
        index_all(force=False)
        conn = db.get_conn()
        rows = conn.execute(
            "SELECT doc_type, doc_id, title, content, lang, url, concepts, vector_json FROM semantic_embeddings"
        ).fetchall()
        conn.close()

    meta = []
    vecs = []
    for r in rows:
        v = json.loads(r["vector_json"])
        vecs.append(v)
        meta.append({
            "doc_type": r["doc_type"],
            "doc_id": r["doc_id"],
            "title": r["title"],
            "content": r["content"],
            "lang": r["lang"],
            "url": r["url"],
            "concepts": json.loads(r["concepts"] or "[]"),
        })

    matrix = np.array(vecs, dtype=np.float32) if vecs else np.zeros((0, TOTAL_DIM), dtype=np.float32)
    _INDEX_CACHE = {"meta": meta, "matrix": matrix}
    return _INDEX_CACHE


def invalidate_cache() -> None:
    global _INDEX_CACHE
    _INDEX_CACHE = None


def search(query: str, limit: int = 5, min_score: float = 0.12) -> dict[str, Any]:
    """
    Recherche sémantique par similarité cosinus sur les embeddings
    avec enrichissement par l'ontologie OWL/RDF.
    """
    idx = _load_index()
    matrix = idx["matrix"]
    meta = idx["meta"]

    q_vec, q_concepts = embed_text(query)
    if matrix.shape[0] == 0 or q_vec.shape[0] != matrix.shape[1]:
        return {"connaissances": [], "sources": [], "matched_concepts": q_concepts}

    scores = matrix @ q_vec
    top_indices = np.argsort(scores)[::-1]

    connaissances: list[dict] = []
    sources: list[dict] = []
    seen_src_ids: set[int] = set()

    for i in top_indices:
        sc = float(scores[i])
        if sc < min_score:
            break
        m = meta[i]
        if m["doc_type"] == "connaissance" and len(connaissances) < limit:
            connaissances.append({
                "id": m["doc_id"],
                "question": m["title"],
                "reponse": m["content"],
                "lang": m["lang"],
                "score": round(sc, 4),
                "concepts": m["concepts"],
            })
        elif m["doc_type"] == "source" and len(sources) < limit and m["doc_id"] not in seen_src_ids:
            seen_src_ids.add(m["doc_id"])
            sources.append({
                "id": m["doc_id"],
                "source": "web_url" if (m["url"] or "").startswith("http") else "kb",
                "titre": m["title"],
                "url": m["url"],
                "extrait": (m["content"] or "")[:1200],
                "score": round(sc, 4),
                "concepts": m["concepts"],
            })
        if len(connaissances) >= limit and len(sources) >= limit:
            break

    return {
        "connaissances": connaissances,
        "sources": sources,
        "matched_concepts": q_concepts,
    }
