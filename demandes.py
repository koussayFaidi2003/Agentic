"""
demandes.py — Préparation d'une demande d'acquisition depuis la conversation (BF11).

L'agent préremplit un brouillon ; rien n'est déposé sans la confirmation explicite
du promoteur (non-substitution). Les données du lot (zone, superficie, prix) sont
relues dans la base AFI, jamais reprises de la conversation.
"""
from __future__ import annotations

import json
from typing import Any, Optional

import database as db


def _ensure_table(conn) -> None:
    conn.execute(
        """CREATE TABLE IF NOT EXISTS demandes_acquisition (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT,
            statut TEXT NOT NULL DEFAULT 'brouillon',
            donnees TEXT NOT NULL,
            created_at TEXT DEFAULT (datetime('now')),
            confirmee_le TEXT
        )"""
    )


def prepare(session_id: str, code_zone: Optional[int] = None, lot_id: Optional[int] = None,
            superficie_m2: Optional[int] = None, activite: str = "", emplois: Optional[int] = None,
            investissement_dt: Optional[float] = None, nature_projet: str = "", raison_sociale: str = "") -> dict[str, Any]:
    zone = db.get_zone_details(int(code_zone)) if code_zone else None
    lot = None
    if lot_id:
        conn = db.get_conn()
        r = conn.execute("SELECT LOT_ID, LOT_NUM, LOT_SUP_LOTIS, ZONE_ID FROM lots WHERE LOT_ID = ? AND LOT_ETAT = 1 "
                         "AND (LOT_PROMOTEUR IS NULL OR LOT_PROMOTEUR = '')", (int(lot_id),)).fetchone()
        conn.close()
        if r:
            lot = dict(r)
            if not zone:
                zone = db.get_zone_details(int(r["ZONE_ID"]))
    prix = zone.get("prixunitaire") if zone else None
    sup = (lot or {}).get("LOT_SUP_LOTIS") or superficie_m2
    data = {
        "zone": {"code_zone": zone["code_zone"], "nom": zone["zone_libelle_francais"], "gouvernorat": zone["gouvernorat_fr"],
                 "developpement_regional": zone["is_dev_reg"]} if zone else None,
        "lot": {"lot_id": lot["LOT_ID"], "numero": lot["LOT_NUM"], "superficie_m2": lot["LOT_SUP_LOTIS"]} if lot else None,
        "superficie_souhaitee_m2": superficie_m2,
        "prix_dt_m2_base_afi": prix,
        "cout_indicatif_dt": round(prix * sup, 3) if prix and sup else None,
        "projet": {"activite": activite, "nature": nature_projet, "emplois": emplois, "investissement_dt": investissement_dt},
        "raison_sociale": raison_sociale,
        "pieces_a_joindre": [
            "Demande d'acquisition et confirmation d'acquisition",
            "Rapport motivé justifiant la superficie demandée",
            "Étude économique et technique du projet",
            "Attestation de dépôt du projet auprès de l'APII",
            "Documents juridiques de l'entreprise et copie de la CIN du représentant légal",
        ],
        "source_pieces": "Fiches 14 et 17 de la base de connaissances AFI",
        "avertissement": "Brouillon préparé par Dalila : il n'est PAS déposé. Vérifiez les informations et confirmez vous-même.",
    }
    conn = db.get_conn()
    _ensure_table(conn)
    cur = conn.execute("INSERT INTO demandes_acquisition (session_id, statut, donnees) VALUES (?, 'brouillon', ?)",
                       (session_id, json.dumps(data, ensure_ascii=False)))
    did = cur.lastrowid
    conn.commit()
    conn.close()
    return {"demande_id": did, "statut": "brouillon", "donnees": data, "balise": f"[[FORM:{did}]]"}


def get(demande_id: int) -> Optional[dict[str, Any]]:
    conn = db.get_conn()
    _ensure_table(conn)
    r = conn.execute("SELECT * FROM demandes_acquisition WHERE id = ?", (demande_id,)).fetchone()
    conn.close()
    if not r:
        return None
    d = dict(r)
    d["donnees"] = json.loads(d["donnees"])
    return d


def confirm(demande_id: int, updates: Optional[dict] = None, confirmation: bool = False) -> dict[str, Any]:
    """Seule une confirmation explicite du promoteur fait passer le brouillon à « confirmée »."""
    if not confirmation:
        return {"ok": False, "error": "Confirmation explicite du promoteur requise."}
    d = get(demande_id)
    if not d:
        return {"ok": False, "error": "Demande introuvable"}
    if d["statut"] != "brouillon":
        return {"ok": False, "error": f"Demande déjà {d['statut']}"}
    data = d["donnees"]
    for k in ("raison_sociale",):
        if updates and updates.get(k):
            data[k] = updates[k]
    if updates and isinstance(updates.get("projet"), dict):
        data["projet"].update({k: v for k, v in updates["projet"].items() if v not in (None, "")})
    conn = db.get_conn()
    conn.execute("UPDATE demandes_acquisition SET statut = 'confirmee', donnees = ?, confirmee_le = datetime('now') WHERE id = ?",
                 (json.dumps(data, ensure_ascii=False), demande_id))
    conn.commit()
    conn.close()
    return {"ok": True, "demande_id": demande_id, "statut": "confirmee",
            "suite": "Imprimez la demande et déposez-la avec les pièces au bureau d'ordre central de l'AFI ou dans une délégation régionale."}
