"""
build_db.py — Construit tout l'environnement de données de Dalila en une commande.

    python build_db.py            # construit ce qui manque (base, ontologie, index, sources), garde l'existant
    python build_db.py --rebuild  # repart de zéro (efface afi.db et l'index sémantique)
    python build_db.py --no-embed # sans embeddings denses Gemini (index lexical + ontologie seulement)

Prérequis : data/afi.sql (export MariaDB de l'AFI) ; data/cahier_charges/*.pdf (facultatif).
"""
from __future__ import annotations

import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).parent


def _db_ready(path: Path) -> bool:
    if not path.exists():
        return False
    import sqlite3
    try:
        conn = sqlite3.connect(str(path))
        n = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("zones", "lots", "chatbot_connaissances")}
        conn.close()
        return all(n.values())
    except Exception:
        return False


def main() -> None:
    sql = ROOT / "data" / "afi.sql"
    if not sql.exists():
        sys.exit(f"Fichier manquant : {sql} (copier l'export afi.sql de l'AFI dans data/)")
    rebuild = "--rebuild" in sys.argv
    db_file = ROOT / "afi.db"
    if rebuild or not _db_ready(db_file):
        print("1/5 Conversion MariaDB -> SQLite…")
        for script in ("convert_sql_to_sqlite_v3.py", "finalize_db.py", "fix_lots.py"):
            runpy.run_path(str(ROOT / script), run_name="__main__")
    else:
        print("1/5 Base afi.db déjà prête : conservée (utiliser --rebuild pour la reconstruire)")

    import warnings
    warnings.filterwarnings("ignore")
    sys.path.insert(0, str(ROOT))
    import learning
    import database as db

    conn = db.get_conn()
    learning._ensure_tables(conn)
    conn.commit()
    conn.close()

    print("2/5 Configuration des sources (sources.json)…")
    import sources
    print("   URL configurées :", sources.init_config_from_db() or "déjà présentes")

    print("3/5 Ontologie OWL/RDF…")
    import ontology
    g = ontology.build_ontology(export=True)
    print(f"   {len(g)} triplets ;", ontology.check_consistency(g)["consistent"] and "cohérente" or "INCOHÉRENTE")

    print("4/5 Index sémantique…")
    import semantic_search
    if "--no-embed" in sys.argv:
        semantic_search._DENSE_DISABLED = True
        import config
        config.gemini_key = lambda: ""  # noqa: E731
    # force=False : seuls les passages manquants sont indexés (les vecteurs déjà calculés sont gardés)
    print("  ", semantic_search.index_all(force=rebuild))

    print("5/5 Jeu de test hors ligne…")
    import evaluation
    r = evaluation.evaluate()
    print(f"   score {r['score'] * 100:.0f} % ({r['ok']}/{r['total']})")
    print("Terminé. Lancer : python -m uvicorn main:app --port 8000")


if __name__ == "__main__":
    main()
