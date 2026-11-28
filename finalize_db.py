"""
finalize_db.py
Creates missing tables and imports chatbot/lots data directly via Python.
"""
import sqlite3, re, json, os

SQL_INPUT = os.environ.get('AFI_SQL_PATH', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'afi.sql'))
DB_OUTPUT = os.environ.get('AFI_DB_PATH', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'afi.db'))

with open(SQL_INPUT, 'r', encoding='utf-8', errors='ignore') as f:
    raw = f.read()

con = sqlite3.connect(DB_OUTPUT)
cur = con.cursor()
cur.execute("PRAGMA foreign_keys=OFF;")
cur.execute("PRAGMA synchronous=OFF;")

# ── 1. Create `lots` table manually (clean definition) ───────────────────────
cur.executescript("""
DROP TABLE IF EXISTS lots;
CREATE TABLE lots (
  LOT_ID INTEGER NOT NULL,
  ZONE_ID TEXT NOT NULL,
  LOT_NUM TEXT DEFAULT NULL,
  LOT_NBR INTEGER DEFAULT NULL,
  LOT_DOSSIER TEXT DEFAULT '',
  LOT_SUP_LOTIS INTEGER DEFAULT 0,
  LOT_SUP_PIQ INTEGER DEFAULT 0,
  LOT_SUP_VENDU INTEGER DEFAULT 0,
  LOT_NATURE INTEGER DEFAULT 0,
  LOT_ETAT_INIT INTEGER DEFAULT 0,
  LOT_ETAT INTEGER DEFAULT 0,
  LOT_CONTRAT_DATE TEXT DEFAULT NULL,
  LOT_CONTRAT_REF TEXT DEFAULT '',
  LOT_PROMOTEUR TEXT DEFAULT '',
  LOT_INV_ID INTEGER DEFAULT NULL,
  LOT_PROJET TEXT DEFAULT '',
  MAIN_LEVEE INTEGER DEFAULT 0,
  MAIN_LEVEE_DATE TEXT DEFAULT NULL,
  LOT_VALID INTEGER DEFAULT 0,
  LOT_ETAPE INTEGER DEFAULT 0,
  LOT_NUM_OTC TEXT DEFAULT NULL,
  LOT_SUP_OTC INTEGER DEFAULT NULL
);
""")
print("✅ Table lots created")

# ── 2. Find and execute INSERT INTO lots ──────────────────────────────────────
# Find INSERT blocks for lots
def find_inserts_for(text, table_name):
    results = []
    search_str = f'INSERT INTO `{table_name}`'
    i = 0
    while True:
        pos = text.find(search_str, i)
        if pos == -1:
            break
        # Find matching semicolon
        j = pos
        in_str = False
        str_char = None
        while j < len(text):
            c = text[j]
            if in_str:
                if c == '\\':
                    j += 2
                    continue
                elif c == str_char:
                    in_str = False
            else:
                if c in ("'", '"'):
                    in_str = True
                    str_char = c
                elif c == ';':
                    results.append(text[pos:j+1])
                    i = j + 1
                    break
            j += 1
        else:
            break
    return results

lots_inserts = find_inserts_for(raw, 'lots')
print(f"Found {len(lots_inserts)} INSERT statements for lots")
lots_ok = 0
lots_err = []
for stmt in lots_inserts:
    try:
        cur.execute(stmt)
        lots_ok += 1
    except Exception as e:
        lots_err.append(str(e)[:80])

con.commit()
cur.execute("SELECT COUNT(*) FROM lots")
print(f"  → {cur.fetchone()[0]:,} lots imported (errors: {len(lots_err)})")
if lots_err:
    print("  First error:", lots_err[0])

# ── 3. Import chatbot data using Python values extraction ─────────────────────
# The chatbot INSERTs have values with embedded newlines (actual \n in text)
# We use a different approach: find the INSERT header + VALUES block and parse
def import_chatbot_table(table_name):
    """Import chatbot table by finding its INSERT and parsing with Python."""
    inserts = find_inserts_for(raw, table_name)
    if not inserts:
        print(f"  No inserts found for {table_name}")
        return 0
    
    total = 0
    for stmt in inserts:
        try:
            cur.execute(stmt)
            total += 1
        except sqlite3.OperationalError as e:
            # The issue is MySQL \' escaping: SQLite uses ''
            # Try replacing \' with '' inside the statement
            fixed = re.sub(r"\\'", "''", stmt)
            # Also fix \n, \r, \t inside strings
            fixed = re.sub(r'\\n', ' ', fixed)
            fixed = re.sub(r'\\r', '', fixed)
            fixed = re.sub(r'\\t', '\t', fixed)
            try:
                cur.execute(fixed)
                total += 1
            except Exception as e2:
                pass  # skip problematic rows
    con.commit()
    cur.execute(f"SELECT COUNT(*) FROM `{table_name}`")
    count = cur.fetchone()[0]
    print(f"  {table_name}: {count:,} rows")
    return count

print("\nImporting chatbot tables...")
for t in ['chatbot_connaissances', 'chatbot_logs', 'chatbot_besoins', 'chatbot_rapports', 'chatbot_sources']:
    import_chatbot_table(t)

# ── 4. Final summary ─────────────────────────────────────────────────────────
print("\n📊 FINAL DATABASE SUMMARY:")
all_tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()]
total = 0
for t in all_tables:
    count = cur.execute(f"SELECT COUNT(*) FROM `{t}`").fetchone()[0]
    total += count
    print(f"  {'✅' if count > 0 else '⚠️ '} {t}: {count:,} rows")

con.close()
print(f"\n✅ Total: {total:,} rows | DB size: {os.path.getsize(DB_OUTPUT)/1024/1024:.1f} MB")
print(f"📁 {DB_OUTPUT}")
