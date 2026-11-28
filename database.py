"""
database.py — Couche d'accès aux données SQLite (afi.db) pour Dalila.
Fournit des requêtes structurées sur les zones, lots, commodités, voisinage et connaissances.
"""
import sqlite3
from pathlib import Path
from typing import Optional

import config
from lexicon import COMMODITE_TYPES

DB_PATH = config.DB_PATH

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
            """SELECT com_id, TRIM(zc_libelle_francais) AS zc_libelle_francais, TRIM(zc_libelle_arabe) AS zc_libelle_arabe,
                      zc_distance, zc_unite, value
               FROM zone_commodites
               WHERE code_zone = ? AND TRIM(COALESCE(zc_libelle_francais, '')) != '' AND com_id IN (1, 2, 3, 4, 5)""",
            (code_zone,),
        ).fetchall()
    ]
    for c in commodites:
        t = COMMODITE_TYPES.get(c["com_id"], {})
        c["type_fr"] = t.get("fr", "")
        c["type_ar"] = t.get("ar", "")
        c["type_id"] = t.get("id", "")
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


def save_chat_log(session_id: str, question: str, answer: str, lang: str = "fr", provider: str = "") -> Optional[int]:
    conn = get_conn()
    try:
        next_id = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM chatbot_logs").fetchone()[0]
        conn.execute(
            """
            INSERT INTO chatbot_logs (id, session_id, question, answer, lang, provider, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, datetime('now'), datetime('now'))
            """,
            (next_id, session_id, question, answer, lang, provider),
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


# ── Recherche par proximité et comparaison (BF4, BF10) ───────────────────────
def commodite_type_ids(near: Optional[str]) -> list[int]:
    """Convertit 'port', 'ميناء', 'Hafen', 'liman'... en com_id de zone_commodites."""
    if not near:
        return []
    import re as _re
    q = " " + _re.sub(r"[^\w؀-ۿ]+", " ", near.strip().lower()) + " "
    ids = []
    for cid, t in COMMODITE_TYPES.items():
        names = [t["id"].lower(), t["fr"].lower(), t["en"].lower(), t["ar"]] + [x.lower() for x in t["syn"]]
        # Arabe : l'article « ال » est collé au mot (الميناء) -> recherche par sous-chaîne
        if any(n and ((n in q) if _re.search(r"[؀-ۿ]", n) else f" {n} " in q) for n in names):
            ids.append(cid)
    return ids


def find_best_lots(
    min_sup: Optional[int] = None,
    max_sup: Optional[int] = None,
    near: Optional[str] = None,
    max_km: Optional[float] = None,
    gouv: Optional[str] = None,
    dev_reg: Optional[bool] = None,
    sort: str = "prix",
    limit: int = 8,
) -> dict:
    """
    Agent à outils (BF10) : combine en une requête la recherche de lots (superficie),
    la proximité (port, aéroport, gare, autoroute) et la comparaison (prix ou distance).
    Tous les chiffres sont calculés en base : prix au m², superficie, coût indicatif = prix × superficie.
    """
    type_ids = commodite_type_ids(near)
    if type_ids and not max_km:
        max_km = 50.0  # « près de » : 50 km par défaut, modifiable par l'agent
    conn = get_conn()
    params: list = []
    sql = """
        SELECT l.LOT_ID, l.LOT_NUM, l.LOT_SUP_LOTIS, l.ZONE_ID,
               z.code_zone, z.zone_libelle_francais, z.zone_libelle_arabe, z.gouv_id, z.prixunitaire, z.zone_devReg
    """
    if type_ids:
        sql += """,
               (SELECT MIN(zc.zc_distance) FROM zone_commodites zc
                 WHERE zc.code_zone = z.code_zone AND zc.com_id IN ({ph}) AND zc.zc_distance IS NOT NULL) AS distance_km,
               (SELECT TRIM(zc.zc_libelle_francais) FROM zone_commodites zc
                 WHERE zc.code_zone = z.code_zone AND zc.com_id IN ({ph}) AND zc.zc_distance IS NOT NULL
                 ORDER BY zc.zc_distance LIMIT 1) AS proche_de
        """.format(ph=",".join("?" for _ in type_ids))
        params += type_ids + type_ids
    sql += """
        FROM lots l
        JOIN zones z ON l.ZONE_ID = CAST(z.code_zone AS TEXT)
        WHERE l.LOT_ETAT = 1 AND (l.LOT_PROMOTEUR IS NULL OR l.LOT_PROMOTEUR = '') AND l.LOT_SUP_LOTIS > 0
    """
    if min_sup:
        sql += " AND l.LOT_SUP_LOTIS >= ?"
        params.append(min_sup)
    if max_sup:
        sql += " AND l.LOT_SUP_LOTIS <= ?"
        params.append(max_sup)
    if gouv:
        gids = resolve_gouv_ids(gouv)
        if gids:
            sql += f" AND z.gouv_id IN ({','.join('?' for _ in gids)})"
            params += gids
    if dev_reg is not None:
        sql += " AND z.zone_devReg = ?"
        params.append(1 if dev_reg else 0)

    rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
    conn.close()

    if type_ids:
        rows = [r for r in rows if r.get("distance_km") is not None]
        if max_km:
            rows = [r for r in rows if r["distance_km"] <= max_km]

    for r in rows:
        _enrich_zone(r)
        prix = r.get("prixunitaire") or 0
        r["cout_indicatif_dt"] = round(prix * r["LOT_SUP_LOTIS"], 3) if prix else None

    def _key(r):
        prix = r.get("prixunitaire") or 10**9
        if sort == "distance" and type_ids:
            return (r.get("distance_km") or 10**9, prix, r["LOT_SUP_LOTIS"])
        if sort == "superficie":
            return (r["LOT_SUP_LOTIS"], prix)
        return (prix, r.get("distance_km") or 0, r["LOT_SUP_LOTIS"])

    rows.sort(key=_key)
    # Un résultat par zone (le lot le plus adapté), pour comparer des zones différentes
    seen, best = set(), []
    for r in rows:
        if r["code_zone"] in seen:
            continue
        seen.add(r["code_zone"])
        best.append(r)
        if len(best) >= limit:
            break
    return {
        "criteres": {"min_sup": min_sup, "max_sup": max_sup, "proche_de": near, "types_commodite": [
            COMMODITE_TYPES[i]["fr"] for i in type_ids], "max_km": max_km, "gouvernorat": gouv, "tri": sort},
        "nb_lots_correspondants": len(rows),
        "resultats": best,
        "note": "Prix au m² et superficies lus dans la base AFI ; coût indicatif = prix au m² × superficie (hors frais).",
    }


# ── Carte (zones, lots et proximité géographique) ────────────────────────────
_LOT_LIBRE = "l.LOT_ETAT = 1 AND (l.LOT_PROMOTEUR IS NULL OR l.LOT_PROMOTEUR = '')"


def _map_zone_filter() -> str:
    """Zones visibles sur la carte publique (zone_show = 1), sauf réglage MAP_SHOW_HIDDEN_ZONES=1."""
    show_hidden = str(config.get("MAP_SHOW_HIDDEN_ZONES", "0")) == "1"
    base = "CAST(z.zone_lat AS REAL) BETWEEN 30 AND 38 AND CAST(z.zone_long AS REAL) BETWEEN 7 AND 12"
    return base if show_hidden else base + " AND z.zone_show = 1"


def map_zones() -> list[dict]:
    """Toutes les zones de la carte avec position, prix et nombre de lots disponibles."""
    conn = get_conn()
    rows = conn.execute(f"""
        SELECT z.code_zone, z.zone_libelle_francais, z.zone_libelle_arabe, z.gouv_id, z.prixunitaire, z.zone_devReg,
               CAST(z.zone_lat AS REAL) AS lat, CAST(z.zone_long AS REAL) AS lng,
               (SELECT COUNT(*) FROM lots l WHERE l.ZONE_ID = CAST(z.code_zone AS TEXT) AND {_LOT_LIBRE}) AS lots_disponibles,
               (SELECT COUNT(*) FROM lots_kml k WHERE k.ZONE_ID = CAST(z.code_zone AS TEXT)) AS nb_polygones
        FROM zones z WHERE {_map_zone_filter()}
    """).fetchall()
    conn.close()
    return [_enrich_zone(dict(r)) for r in rows]


def _parse_kml_coords(raw: str) -> list[list[float]]:
    """« lon,lat,0 lon,lat,0 … » -> [[lat, lon], …] (ordre Leaflet)."""
    pts = []
    for triple in (raw or "").split():
        parts = [p for p in triple.split(",") if p.strip()]
        if len(parts) >= 2:
            try:
                lon, lat = float(parts[0]), float(parts[1])
            except ValueError:
                continue
            if 30 <= lat <= 38 and 7 <= lon <= 12:
                pts.append([round(lat, 7), round(lon, 7)])
    return pts


def zone_lots_geo(code_zone: int) -> dict:
    """Polygones des lots d'une zone avec leur statut (aucun nom de promoteur : confidentialité)."""
    zone = get_zone_details(int(code_zone))
    if not zone:
        return {"zone": None, "lots": []}
    conn = get_conn()
    rows = conn.execute(f"""
        SELECT k.LOT_NUM AS kml_num, k.LOT_COORDINATES AS coords, l.LOT_ID, l.LOT_NUM, l.LOT_SUP_LOTIS,
               CASE WHEN l.LOT_ID IS NULL THEN 'inconnu' WHEN {_LOT_LIBRE} THEN 'disponible' ELSE 'occupe' END AS statut
        FROM lots_kml k
        LEFT JOIN lots l ON l.ZONE_ID = k.ZONE_ID AND TRIM(l.LOT_NUM) = TRIM(k.LOT_NUM)
        WHERE k.ZONE_ID = ?
    """, (str(code_zone),)).fetchall()
    conn.close()
    prix = zone.get("prixunitaire") or None
    lots, seen = [], set()
    for r in rows:
        pts = _parse_kml_coords(r["coords"])
        if len(pts) < 3:
            continue
        key = (r["LOT_ID"], r["kml_num"])
        if key in seen:
            continue
        seen.add(key)
        sup = r["LOT_SUP_LOTIS"]
        lots.append({
            "lot_id": r["LOT_ID"], "numero": (r["LOT_NUM"] or r["kml_num"] or "").strip(), "statut": r["statut"],
            "superficie_m2": sup, "prix_dt_m2": prix,
            "cout_indicatif_dt": round(prix * sup, 3) if prix and sup and r["statut"] == "disponible" else None,
            "polygone": pts,
        })
    return {
        "zone": {"code_zone": zone["code_zone"], "nom": zone["zone_libelle_francais"], "nom_ar": zone["zone_libelle_arabe"],
                 "gouvernorat": zone["gouvernorat_fr"], "prix_dt_m2": prix, "dev_regional": zone["is_dev_reg"],
                 "lat": _to_float(zone.get("zone_lat")), "lng": _to_float(zone.get("zone_long")),
                 "lots_disponibles": zone["lots_disponibles_count"],
                 "commodites": [f"{c['type_fr']} {c['zc_libelle_francais']} ({c['value']})" for c in zone["commodites"]]},
        # Lots disponibles sans polygone : listés quand même (la carte ne dessine que ceux qui ont une géométrie)
        "lots_disponibles_sans_polygone": [
            {"lot_id": l["LOT_ID"], "numero": l["LOT_NUM"], "superficie_m2": l["LOT_SUP_LOTIS"]}
            for l in zone["lots_disponibles_liste"]
            if l["LOT_ID"] not in {x["lot_id"] for x in lots} and (l["LOT_SUP_LOTIS"] or 0) > 0  # pas les écritures d'ajustement (ex. « فارق تحديد », -39 m²)
        ],
        "lots": lots,
    }


def _to_float(v) -> Optional[float]:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def zones_near(lat: float, lng: float, radius_km: float = 30, only_available: bool = True, limit: int = 10) -> list[dict]:
    """Zones dans un rayon autour d'un point choisi sur la carte, triées par distance (haversine)."""
    import math

    out = []
    for z in map_zones():
        if only_available and not z["lots_disponibles"]:
            continue
        p1, p2 = math.radians(lat), math.radians(z["lat"])
        dphi, dl = p2 - p1, math.radians(z["lng"] - lng)
        a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
        d = 6371 * 2 * math.asin(math.sqrt(a))
        if d <= radius_km:
            out.append({"code_zone": z["code_zone"], "nom": z["zone_libelle_francais"], "gouvernorat": z["gouvernorat_fr"],
                        "distance_km": round(d, 1), "lots_disponibles": z["lots_disponibles"],
                        "prix_dt_m2": z["prixunitaire"] or None, "dev_regional": z["is_dev_reg"],
                        "lat": z["lat"], "lng": z["lng"]})
    return sorted(out, key=lambda x: x["distance_km"])[:limit]
