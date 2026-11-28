"""
rag.py — Indexation et recherche RAG sur les cahiers des charges des zones (PDFs)
Utilise SQLite FTS5 pour une recherche rapide, locale et sans dépendance lourde.
"""
import sqlite3
import re
from pathlib import Path
from pypdf import PdfReader

PDF_DIR = Path(r"C:\Users\21692\Pictures\agenticAI\Dalila use case 1\cahier_charges")
RAG_DB = Path(__file__).parent / "rag_index.db"


def get_rag_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(RAG_DB))
    conn.row_factory = sqlite3.Row
    return conn


def build_index(force: bool = False) -> dict:
    if RAG_DB.exists() and not force:
        conn = get_rag_conn()
        cnt = conn.execute("SELECT COUNT(*) FROM pdf_chunks").fetchone()[0]
        conn.close()
        if cnt > 0:
            return {"status": "already_indexed", "chunks": cnt}

    if RAG_DB.exists():
        RAG_DB.unlink()

    conn = get_rag_conn()
    conn.execute("""
        CREATE TABLE pdf_chunks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code_zone TEXT,
            filename TEXT,
            zone_slug TEXT,
            page INTEGER,
            content TEXT
        )
    """)
    conn.execute("""
        CREATE VIRTUAL TABLE pdf_fts USING fts5(
            code_zone, zone_slug, content,
            content='pdf_chunks',
            content_rowid='id'
        )
    """)

    pdfs = sorted(PDF_DIR.glob("*.pdf"))
    total_chunks = 0
    errors = []

    for pdf_path in pdfs:
        # Filename pattern: 930207__cc-mghira-01-1999.pdf
        m = re.match(r"^(\d+)__(.+)\.pdf$", pdf_path.name)
        code_zone = m.group(1) if m else ""
        zone_slug = m.group(2).replace("-compressed", "").replace("-", " ") if m else pdf_path.stem

        try:
            reader = PdfReader(str(pdf_path))
            for page_idx, page in enumerate(reader.pages, start=1):
                text = (page.extract_text() or "").strip()
                if len(text) < 30:
                    continue
                # Split large pages into ~900-char chunks with overlap
                step = 800
                for start in range(0, len(text), step):
                    chunk = text[start : start + 1000].strip()
                    if len(chunk) < 30:
                        continue
                    cur = conn.execute(
                        "INSERT INTO pdf_chunks (code_zone, filename, zone_slug, page, content) VALUES (?, ?, ?, ?, ?)",
                        (code_zone, pdf_path.name, zone_slug, page_idx, chunk),
                    )
                    conn.execute(
                        "INSERT INTO pdf_fts (rowid, code_zone, zone_slug, content) VALUES (?, ?, ?, ?)",
                        (cur.lastrowid, code_zone, zone_slug, chunk),
                    )
                    total_chunks += 1
        except Exception as e:
            errors.append(f"{pdf_path.name}: {e}")

    conn.commit()
    conn.close()
    return {"status": "indexed", "pdfs": len(pdfs), "chunks": total_chunks, "errors": errors}


def search_cahiers(query: str, code_zone: str | None = None, limit: int = 5) -> list[dict]:
    if not RAG_DB.exists():
        build_index()

    conn = get_rag_conn()
    # Clean query for FTS5
    tokens = [re.sub(r"[^\w]", "", w) for w in query.split() if len(w.strip()) >= 3]
    if not tokens:
        conn.close()
        return []

    fts_query = " OR ".join(tokens[:6])
    sql = """
        SELECT c.code_zone, c.filename, c.zone_slug, c.page, c.content,
               bm25(pdf_fts) AS score
        FROM pdf_fts
        JOIN pdf_chunks c ON pdf_fts.rowid = c.id
        WHERE pdf_fts MATCH ?
    """
    params: list = [fts_query]
    if code_zone:
        sql += " AND c.code_zone = ?"
        params.append(str(code_zone))

    sql += " ORDER BY score LIMIT ?"
    params.append(limit)

    try:
        rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
    except Exception:
        rows = []
    conn.close()
    return rows


if __name__ == "__main__":
    res = build_index(force=True)
    print("Index result:", res)
