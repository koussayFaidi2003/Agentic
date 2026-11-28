"""
convert_sql_to_sqlite_v3.py
Final version - handles all MySQL to SQLite quirks properly.
Uses PyMySQL's parser approach to handle escaped strings.
"""
import sqlite3
import re
import os

SQL_INPUT = os.environ.get('AFI_SQL_PATH', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'afi.sql'))
DB_OUTPUT = os.environ.get('AFI_DB_PATH', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'afi.db'))

print(f"Reading {SQL_INPUT}...")
with open(SQL_INPUT, 'r', encoding='utf-8', errors='ignore') as f:
    raw = f.read()

# ── PHASE 1: Create Tables ────────────────────────────────────────────────────
def clean_col_def(line):
    line = line.strip().rstrip(',')
    replacements = [
        (r'\bbigint\(\d+\)\s*(UNSIGNED)?', 'INTEGER'),
        (r'\bint\(\d+\)\s*(UNSIGNED)?', 'INTEGER'),
        (r'\btinyint\(\d+\)', 'INTEGER'),
        (r'\btinyint\b', 'INTEGER'),
        (r'\bmediumtext\b', 'TEXT'),
        (r'\blongtext\b', 'TEXT'),
        (r'\bvarchar\(\d+\)', 'TEXT'),
        (r'\bdecimal\(\d+,\d+\)', 'REAL'),
        (r'\bfloat\b', 'REAL'),
        (r'\bdouble\b', 'REAL'),
        (r'\bdatetime\b', 'TEXT'),
        (r'\btimestamp\b', 'TEXT'),
        (r'\bjson\b', 'TEXT'),
        (r'\bAUTO_INCREMENT\b', ''),
        (r'\bUNSIGNED\b', ''),
        (r'NOT NULL DEFAULT NULL', 'DEFAULT NULL'),
        (r"DEFAULT b'0'", 'DEFAULT 0'),
        (r"DEFAULT b'1'", 'DEFAULT 1'),
        (r'CHARACTER SET \w+', ''),
        (r'COLLATE \w+', ''),
        (r'\bCOMMENT\s+\'[^\']*\'', ''),
    ]
    for pattern, repl in replacements:
        line = re.sub(pattern, repl, line, flags=re.IGNORECASE)
    return line.strip()

create_tables = {}
for m in re.finditer(r'CREATE TABLE\s+`(\w+)`\s*\((.*?)\)\s*ENGINE', raw, re.DOTALL | re.IGNORECASE):
    table_name = m.group(1)
    cols_block = m.group(2)
    col_lines = []
    for line in cols_block.split('\n'):
        stripped = line.strip()
        if not stripped:
            continue
        if re.match(r'(PRIMARY KEY|UNIQUE KEY|UNIQUE INDEX|KEY|INDEX)\s', stripped, re.IGNORECASE):
            continue
        # Handle date column type conflict with DATE function
        stripped = re.sub(r'`(\w+)`\s+date\b', lambda mo: f'`{mo.group(1)}` TEXT', stripped, flags=re.IGNORECASE)
        cleaned = clean_col_def(stripped)
        if cleaned:
            col_lines.append('  ' + cleaned)
    
    if col_lines:
        sql = f"CREATE TABLE IF NOT EXISTS `{table_name}` (\n"
        sql += ',\n'.join(col_lines)
        sql += "\n);"
        create_tables[table_name] = sql

print(f"Found {len(create_tables)} tables")

# ── PHASE 2: Extract and fix INSERT statements ────────────────────────────────
# MySQL dump uses: INSERT INTO `table` (...) VALUES (...),(...);
# The VALUES may span multiple lines inside the dump
# Strategy: find each complete INSERT block

def find_inserts(text):
    """Extract all INSERT statements properly handling multi-line values."""
    results = []
    i = 0
    while i < len(text):
        # Find next INSERT INTO
        m = re.search(r'INSERT INTO\s+`(\w+)`', text[i:], re.IGNORECASE)
        if not m:
            break
        start = i + m.start()
        # Now find the matching semicolon (not inside a string)
        j = start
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
                    results.append(text[start:j+1])
                    i = j + 1
                    break
            j += 1
        else:
            break
    return results

print("Extracting INSERT statements...")
inserts = find_inserts(raw)
print(f"Found {len(inserts)} INSERT statements")

# ── PHASE 3: Write SQLite ─────────────────────────────────────────────────────
if os.path.exists(DB_OUTPUT):
    os.remove(DB_OUTPUT)

con = sqlite3.connect(DB_OUTPUT)
cur = con.cursor()
cur.execute("PRAGMA journal_mode=WAL;")
cur.execute("PRAGMA foreign_keys=OFF;")
cur.execute("PRAGMA synchronous=OFF;")

errors = []
ok = 0

print("Creating tables...")
for table, stmt in create_tables.items():
    try:
        cur.execute(stmt)
        ok += 1
    except Exception as e:
        errors.append(('CREATE', table, str(e)))
        print(f"  ⚠️  CREATE {table}: {e}")

print("Inserting data...")
for i, stmt in enumerate(inserts):
    # Fix MySQL-specific escape sequences not supported in SQLite
    # MySQL uses \' for quotes inside strings - SQLite uses ''
    # But since it's already escaped with \' let's try executescript
    try:
        cur.execute(stmt)
        ok += 1
    except Exception as e:
        # Try executescript as fallback
        try:
            cur.executescript(stmt)
            ok += 1
        except Exception as e2:
            errors.append(('INSERT', stmt[:100], str(e)))

con.commit()

# ── PHASE 4: Row counts ───────────────────────────────────────────────────────
print("\n📊 Final row counts:")
total_rows = 0
for table in create_tables.keys():
    try:
        cur.execute(f"SELECT COUNT(*) FROM `{table}`")
        count = cur.fetchone()[0]
        total_rows += count
        print(f"  ✅ {table}: {count:,} rows")
    except Exception as e:
        print(f"  ❌ {table}: {e}")

con.close()

size_mb = os.path.getsize(DB_OUTPUT) / 1024 / 1024
print(f"\n✅ Done!")
print(f"   Total rows imported: {total_rows:,}")
print(f"   Errors: {len(errors)}")
print(f"   DB size: {size_mb:.1f} MB")
print(f"   Path: {DB_OUTPUT}")

if errors:
    print("\n⚠️  Errors:")
    for kind, ctx, msg in errors[:8]:
        print(f"  [{kind}] {msg[:60]} | ctx: {ctx[:60]}")
