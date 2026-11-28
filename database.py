"""
database.py — Couche d'accès aux données SQLite (afi.db) pour Dalila.
Fournit des requêtes structurées sur les zones, lots, commodités, voisinage et connaissances.
"""
import sqlite3
from pathlib import Path
from typing import Optional

DB_PATH = Path(__file__).parent / "afi.db"

GOUVERNORATS = {
    1: {"fr": "Tunis", "ar": "تونس"},
    2: {"fr": "Ariana", "ar": "أريانة"},
    3: {"fr": "Ben Arous", "ar": "بن عروس"},
    4: {"fr": "Manouba", "ar": "منوبة"},
    5: {"fr": "Béja", "ar": "باجة"},
    6: {"fr": "Bizerte", "ar": "بنزرت"},
    7: {"fr": "Gabès", "ar": "قابس"},
    8: {"fr": "Gafsa", "ar": "قفصة"},
    9: {"fr": "Jendouba", "ar": "جندوبة"},
    10: {"fr": "Kairouan", "ar": "القيروان"},
    11: {"fr": "Kasserine", "ar": "القصرين"},
    12: {"fr": "Kébili", "ar": "قبلي"},
    13: {"fr": "Le Kef", "ar": "الكاف"},
    14: {"fr": "Mahdia", "ar": "المهدية"},
    15: {"fr": "Médenine", "ar": "مدنين"},
    16: {"fr": "Monastir", "ar": "المنستير"},
    17: {"fr": "Nabeul", "ar": "نابل"},
    18: {"fr": "Sidi Bouzid", "ar": "سيدي بوزيد"},
    19: {"fr": "Siliana", "ar": "سليانة"},
    20: {"fr": "Sfax", "ar": "صفاقس"},
    21: {"fr": "Sousse", "ar": "سوسة"},
    22: {"fr": "Tataouine", "ar": "تطاوين"},
    23: {"fr": "Tozeur", "ar": "توزر"},
    24: {"fr": "Zaghouan", "ar": "زغوان"},
}


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def resolve_gouv_ids(gouv_query: str) -> list[int]:
    """Retourne les gouv_id correspondant à un nom (FR/AR/partiel)."""
    q = gouv_query.strip().lower()
    matches = []
    for gid, names in GOUVERNORATS.items():
        if q in names["fr"].lower() or q in names["ar"]:
            matches.append(gid)
    return matches


def _enrich_zone(row: dict) -> dict:
    gid = row.get("gouv_id")
    gouv = GOUVERNORATS.get(gid, {"fr": "Inconnu", "ar": "غير معروف"})
    row["gouvernorat_fr"] = gouv["fr"]
    row["gouvernorat_ar"] = gouv["ar"]
    row["is_dev_reg"] = bool(row.get("zone_devReg"))
    return row


def search_zones(
    gouv: Optional[str] = None,
    dev_reg: Optional[bool] = None,
    max_prix: Optional[float] = None,
    min_sup: Optional[int] = None,
    query: Optional[str] = None,
    only_with_available_lots: bool = False,
    limit: int = 20,
) -> list[dict]:
    conn = get_conn()
    cur = conn.cursor()

    sql = """
        SELECT
            z.*,
            COUNT(CASE WHEN l.LOT_ETAT = 1 AND (l.LOT_PROMOTEUR IS NULL OR l.LOT_PROMOTEUR = '') THEN 1 END) AS lots_disponibles,
            COUNT(l.LOT_ID) AS lots_total,
            MIN(CASE WHEN l.LOT_ETAT = 1 AND (l.LOT_PROMOTEUR IS NULL OR l.LOT_PROMOTEUR = '') AND l.LOT_SUP_LOTIS > 0 THEN l.LOT_SUP_LOTIS END) AS min_lot_sup,
            MAX(CASE WHEN l.LOT_ETAT = 1 AND (l.LOT_PROMOTEUR IS NULL OR l.LOT_PROMOTEUR = '') THEN l.LOT_SUP_LOTIS END) AS max_lot_sup
        FROM zones z
        LEFT JOIN lots l ON CAST(z.code_zone AS TEXT) = l.ZONE_ID
        WHERE 1=1
    """
    params: list = []

    if gouv:
        gids = resolve_gouv_ids(gouv)
        if gids:
            placeholders = ",".join("?" for _ in gids)
            sql += f" AND z.gouv_id IN ({placeholders})"
            params.extend(gids)
        else:
            sql += " AND (LOWER(z.zone_libelle_francais) LIKE ? OR z.zone_libelle_arabe LIKE ?)"
            params.extend([f"%{gouv.lower()}%", f"%{gouv}%"])

    if dev_reg is not None:
        sql += " AND z.zone_devReg = ?"
        params.append(1 if dev_reg else 0)

    if max_prix is not None:
        sql += " AND z.prixunitaire > 0 AND z.prixunitaire <= ?"
        params.append(max_prix)

    if query:
        q = f"%{query.lower()}%"
        sql += " AND (LOWER(z.zone_libelle_francais) LIKE ? OR z.zone_libelle_arabe LIKE ?)"
        params.extend([q, f"%{query}%"])

    sql += " GROUP BY z.code_zone"

    having_clauses = []
    if only_with_available_lots:
        having_clauses.append("lots_disponibles > 0")
    if min_sup is not None:
        having_clauses.append("max_lot_sup >= ?")
        params.append(min_sup)

    if having_clauses:
        sql += " HAVING " + " AND ".join(having_clauses)

    sql += " ORDER BY lots_disponibles DESC, z.zone_libelle_francais ASC LIMIT ?"
    params.append(limit)

    rows = [_enrich_zone(dict(r)) for r in cur.execute(sql, params).fetchall()]
    conn.close()
    return rows


def get_zone_details(code_zone: int) -> Optional[dict]:
    conn = get_conn()
    cur = conn.cursor()

    row = cur.execute("SELECT * FROM zones WHERE code_zone = ?", (code_zone,)).fetchone()
    if not row:
        conn.close()
        return None

    zone = _enrich_zone(dict(row))

    # Available lots
    lots = [
        dict(r)
        for r in cur.execute(
            """
            SELECT LOT_ID, LOT_NUM, LOT_SUP_LOTIS, LOT_ETAT, LOT_NATURE
            FROM lots
            WHERE ZONE_ID = ? AND LOT_ETAT = 1 AND (LOT_PROMOTEUR IS NULL OR LOT_PROMOTEUR = '')
            ORDER BY LOT_SUP_LOTIS ASC
            LIMIT 50
            """,
            (str(code_zone),),
        ).fetchall()
    ]
    zone["lots_disponibles_liste"] = lots
    zone["lots_disponibles_count"] = len(lots)

    # Commodités
    commodites = [
        dict(r)
        for r in cur.execute(
            "SELECT zc_libelle_francais, zc_libelle_arabe, zc_distance, zc_unite, value FROM zone_commodites WHERE code_zone = ?",
            (code_zone,),
        ).fetchall()
    ]
    zone["commodites"] = commodites

    # Neighboring activities (project sectors ONLY, no personal promoter names for privacy!)
    neighbors = [
        r[0]
        for r in cur.execute(
            """
            SELECT DISTINCT LOT_PROJET
            FROM lots
            WHERE ZONE_ID = ? AND LOT_PROJET IS NOT NULL AND TRIM(LOT_PROJET) != ''
            LIMIT 25
            """,
            (str(code_zone),),
        ).fetchall()
    ]
    zone["activites_voisines"] = neighbors

    conn.close()
    return zone


def search_lots(
    zone_id: Optional[str] = None,
    gouv: Optional[str] = None,
    min_sup: Optional[int] = None,
    max_sup: Optional[int] = None,
    available_only: bool = True,
    limit: int = 25,
) -> list[dict]:
    conn = get_conn()
    cur = conn.cursor()

    sql = """
        SELECT l.LOT_ID, l.ZONE_ID, l.LOT_NUM, l.LOT_SUP_LOTIS, l.LOT_ETAT,
               z.zone_libelle_francais, z.zone_libelle_arabe, z.gouv_id,
               z.prixunitaire, z.zone_devReg
        FROM lots l
        LEFT JOIN zones z ON l.ZONE_ID = CAST(z.code_zone AS TEXT)
        WHERE 1=1
    """
    params: list = []

    if available_only:
        sql += " AND l.LOT_ETAT = 1 AND (l.LOT_PROMOTEUR IS NULL OR l.LOT_PROMOTEUR = '')"

    if zone_id:
        sql += " AND l.ZONE_ID = ?"
        params.append(str(zone_id))

    if gouv:
        gids = resolve_gouv_ids(gouv)
        if gids:
            placeholders = ",".join("?" for _ in gids)
            sql += f" AND z.gouv_id IN ({placeholders})"
            params.extend(gids)

    if min_sup is not None:
        sql += " AND l.LOT_SUP_LOTIS >= ?"
        params.append(min_sup)

    if max_sup is not None:
        sql += " AND l.LOT_SUP_LOTIS <= ?"
        params.append(max_sup)

    sql += " ORDER BY l.LOT_SUP_LOTIS ASC LIMIT ?"
    params.append(limit)

    rows = [_enrich_zone(dict(r)) for r in cur.execute(sql, params).fetchall()]
    conn.close()
    return rows


def search_knowledge(query: str, limit: int = 5) -> dict:
    # BF17 : Recherche sémantique par embeddings reliée à l'ontologie OWL/RDF
    try:
        import semantic_search
        sem = semantic_search.search(query, limit=limit)
        if sem.get("connaissances") or sem.get("sources"):
            return sem
    except Exception:
        pass

    conn = get_conn()
    cur = conn.cursor()
    words = [w.strip() for w in query.lower().split() if len(w.strip()) >= 3][:6]

    connaissances = []
    sources = []

    if words:
        like_clauses = " OR ".join(
            "(LOWER(question) LIKE ? OR LOWER(reponse) LIKE ? OR LOWER(COALESCE(mots_cles, '')) LIKE ?)"
            for _ in words
        )
        params = []
        for w in words:
            p = f"%{w}%"
            params.extend([p, p, p])
        params.append(limit)
        connaissances = [
            dict(r)
            for r in cur.execute(
                f"SELECT id, question, reponse, lang FROM chatbot_connaissances WHERE actif = 1 AND ({like_clauses}) LIMIT ?",
                params,
            ).fetchall()
        ]

        src_clauses = " OR ".join("(LOWER(titre) LIKE ? OR LOWER(contenu) LIKE ?)" for _ in words)
        src_params = []
        for w in words:
            p = f"%{w}%"
            src_params.extend([p, p])
        src_params.append(limit)
        sources = [
            {
                "id": r["id"],
                "source": r["source"],
                "titre": r["titre"],
                "url": r["url"],
                "extrait": (r["contenu"] or "")[:1200],
            }
            for r in cur.execute(
                f"SELECT id, source, url, titre, contenu FROM chatbot_sources WHERE {src_clauses} LIMIT ?",
                src_params,
            ).fetchall()
        ]

    conn.close()
    return {"connaissances": connaissances, "sources": sources}


def save_chat_log(session_id: str, question: str, answer: str, lang: str = "fr") -> Optional[int]:
    conn = get_conn()
    try:
        next_id = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM chatbot_logs").fetchone()[0]
        conn.execute(
            """
            INSERT INTO chatbot_logs (id, session_id, question, answer, lang, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, datetime('now'), datetime('now'))
            """,
            (next_id, session_id, question, answer, lang),
        )
        conn.commit()
        return next_id
    except Exception:
        return None
    finally:
        conn.close()


def save_feedback(log_id: Optional[int], session_id: str, useful: bool, comment: str = "") -> bool:
    conn = get_conn()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS chatbot_feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                log_id INTEGER,
                session_id TEXT,
                useful INTEGER NOT NULL,
                comment TEXT,
                created_at TEXT DEFAULT (datetime('now'))
            )
            """
        )
        conn.execute(
            "INSERT INTO chatbot_feedback (log_id, session_id, useful, comment) VALUES (?, ?, ?, ?)",
            (log_id, session_id, 1 if useful else 0, comment),
        )
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        conn.close()


def add_source_url(url: str, titre: str, contenu: str) -> dict:
    conn = get_conn()
    try:
        next_id = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM chatbot_sources").fetchone()[0]
        conn.execute(
            """
            INSERT INTO chatbot_sources (id, source, url, titre, contenu, created_at, updated_at)
            VALUES (?, 'web_url', ?, ?, ?, datetime('now'), datetime('now'))
            """,
            (next_id, url, titre, contenu),
        )
        conn.commit()
        try:
            import semantic_search
            semantic_search.index_all(force=False)
        except Exception:
            pass
        return {"id": next_id, "url": url, "titre": titre, "chars": len(contenu)}
    finally:
        conn.close()
