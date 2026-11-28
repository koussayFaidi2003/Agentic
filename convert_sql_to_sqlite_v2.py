"""
convert_sql_to_sqlite_v2.py
Properly converts MariaDB dump to SQLite using line-by-line reconstruction.
Handles multi-line INSERT statements with text containing newlines.
"""
import sqlite3
import re
import os

SQL_INPUT = os.environ.get('AFI_SQL_PATH', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'afi.sql'))
DB_OUTPUT = os.environ.get('AFI_DB_PATH', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'afi.db'))

print(f"Reading {SQL_INPUT}...")
with open(SQL_INPUT, 'r', encoding='utf-8', errors='ignore') as f:
    raw = f.read()

# ── PHASE 1: Extract CREATE TABLE statements cleanly ──────────────────────────
print("Extracting CREATE TABLE statements...")

create_tables = {}
for m in re.finditer(r'CREATE TABLE\s+`(\w+)`\s*\((.*?)\)\s*ENGINE', raw, re.DOTALL | re.IGNORECASE):
    table_name = m.group(1)
    cols_block = m.group(2)
    
    col_lines = []
    for line in cols_block.split('\n'):
        line = line.strip().rstrip(',')
        if not line:
            continue
        # Skip KEY / INDEX / PRIMARY KEY lines
        if re.match(r'(PRIMARY KEY|UNIQUE KEY|UNIQUE INDEX|KEY|INDEX)\s', line, re.IGNORECASE):
            continue
        # Clean up MySQL-specific column type tokens
        # Replace MySQL types
        line = re.sub(r'\bbigint\(\d+\)\s*(UNSIGNED)?', 'INTEGER', line, flags=re.IGNORECASE)
        line = re.sub(r'\bint\(\d+\)\s*(UNSIGNED)?', 'INTEGER', line, flags=re.IGNORECASE)
        line = re.sub(r'\btinyint\(\d+\)', 'INTEGER', line, flags=re.IGNORECASE)
        line = re.sub(r'\btinyint\b', 'INTEGER', line, flags=re.IGNORECASE)
        line = re.sub(r'\bmediumtext\b', 'TEXT', line, flags=re.IGNORECASE)
        line = re.sub(r'\blongtext\b', 'TEXT', line, flags=re.IGNORECASE)
        line = re.sub(r'\bvarchar\(\d+\)', 'TEXT', line, flags=re.IGNORECASE)
        line = re.sub(r'\bdecimal\(\d+,\d+\)', 'REAL', line, flags=re.IGNORECASE)
        line = re.sub(r'\bfloat\b', 'REAL', line, flags=re.IGNORECASE)
        line = re.sub(r'\bdouble\b', 'REAL', line, flags=re.IGNORECASE)
        line = re.sub(r'\bdatetime\b', 'TEXT', line, flags=re.IGNORECASE)
        line = re.sub(r'\btimestamp\b', 'TEXT', line, flags=re.IGNORECASE)
        line = re.sub(r"\bdate\b(?!\s+DEFAULT\s+NULL)", 'TEXT', line, flags=re.IGNORECASE)
        line = re.sub(r'\bjson\b', 'TEXT', line, flags=re.IGNORECASE)
        line = re.sub(r'\bAUTO_INCREMENT\b', '', line, flags=re.IGNORECASE)
        line = re.sub(r'\bUNSIGNED\b', '', line, flags=re.IGNORECASE)
        line = re.sub(r'NOT NULL DEFAULT NULL', 'DEFAULT NULL', line, flags=re.IGNORECASE)
        line = re.sub(r"DEFAULT b'0'", 'DEFAULT 0', line, flags=re.IGNORECASE)
        line = re.sub(r"DEFAULT b'1'", 'DEFAULT 1', line, flags=re.IGNORECASE)
        # Remove CHARACTER SET / COLLATE inline
        line = re.sub(r'CHARACTER SET \w+', '', line, flags=re.IGNORECASE)
        line = re.sub(r'COLLATE \w+', '', line, flags=re.IGNORECASE)
        line = line.strip()
        if line:
            col_lines.append('  ' + line)
    
    if col_lines:
        create_sql = f"CREATE TABLE IF NOT EXISTS `{table_name}` (\n"
        create_sql += ',\n'.join(col_lines)
        create_sql += "\n);"
        create_tables[table_name] = create_sql

print(f"  Found {len(create_tables)} tables: {list(create_tables.keys())}")

# ── PHASE 2: Extract INSERT statements ───────────────────────────────────────
print("Extracting INSERT statements...")

# Find all INSERT INTO blocks - they are on consecutive lines starting with INSERT INTO
# In MySQL dumps, each INSERT is a single (possibly very long) line

insert_stmts = []
# Match INSERT INTO ... VALUES (...), (...), ...; spanning multiple lines
for m in re.finditer(
    r"(INSERT INTO `\w+`[^;]+;)",
    raw,
    re.DOTALL
):
    insert_stmts.append(m.group(1))

print(f"  Found {len(insert_stmts)} INSERT statements")

# ── PHASE 3: Import into SQLite ───────────────────────────────────────────────
print(f"Writing to {DB_OUTPUT}...")
if os.path.exists(DB_OUTPUT):
    os.remove(DB_OUTPUT)

con = sqlite3.connect(DB_OUTPUT)
cur = con.cursor()
cur.execute("PRAGMA journal_mode=WAL;")
cur.execute("PRAGMA foreign_keys=OFF;")
cur.execute("PRAGMA synchronous=OFF;")

errors = []
ok = 0

# Execute CREATE TABLEs
for table, stmt in create_tables.items():
    try:
        cur.execute(stmt)
        ok += 1
    except Exception as e:
        errors.append(('CREATE', table, str(e)))

# Execute INSERTs
for i, stmt in enumerate(insert_stmts):
    try:
        cur.execute(stmt)
        ok += 1
    except Exception as e:
        # Some INSERTs may have MySQL-specific syntax, try executemany approach
        errors.append(('INSERT', stmt[:80], str(e)))

con.commit()

# ── PHASE 4: Check row counts ─────────────────────────────────────────────────
print("\n📊 Row counts:")
for table in create_tables.keys():
    try:
        cur.execute(f"SELECT COUNT(*) FROM `{table}`")
        count = cur.fetchone()[0]
        print(f"  {table}: {count} rows")
    except:
        print(f"  {table}: ERROR")

con.close()

print(f"\n✅ Done! OK statements={ok}, Errors={len(errors)}")
print(f"📁 Database: {DB_OUTPUT} ({os.path.getsize(DB_OUTPUT)/1024/1024:.1f} MB)")

if errors:
    print(f"\n⚠️  First 5 errors:")
    for kind, ctx, msg in errors[:5]:
        print(f"  [{kind}] {msg} | {ctx}")
