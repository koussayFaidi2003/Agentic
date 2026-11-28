"""
convert_sql_to_sqlite.py
Converts the MariaDB afi.sql dump to a clean SQLite database.
"""
import sqlite3
import re
import os

SQL_INPUT = os.environ.get('AFI_SQL_PATH', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'afi.sql'))
DB_OUTPUT = os.environ.get('AFI_DB_PATH', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'afi.db'))

print(f"Reading {SQL_INPUT}...")
with open(SQL_INPUT, 'r', encoding='utf-8', errors='ignore') as f:
    sql = f.read()

# ── 1. Remove MySQL-specific header / transaction / charset lines
sql = re.sub(r'SET SQL_MODE.*?;', '', sql, flags=re.IGNORECASE)
sql = re.sub(r'START TRANSACTION;', '', sql, flags=re.IGNORECASE)
sql = re.sub(r'COMMIT;', '', sql, flags=re.IGNORECASE)
sql = re.sub(r'SET time_zone.*?;', '', sql, flags=re.IGNORECASE)
sql = re.sub(r'/\*!.*?\*/;?', '', sql, flags=re.DOTALL)
sql = re.sub(r'--.*?\n', '\n', sql)   # strip comments

# ── 2. Remove MySQL-only CREATE TABLE options
sql = re.sub(r'ENGINE\s*=\s*\w+', '', sql, flags=re.IGNORECASE)
sql = re.sub(r'DEFAULT CHARSET\s*=\s*\w+', '', sql, flags=re.IGNORECASE)
sql = re.sub(r'COLLATE\s*=?\s*\w+', '', sql, flags=re.IGNORECASE)
sql = re.sub(r'AUTO_INCREMENT\s*=\s*\d+', '', sql, flags=re.IGNORECASE)
sql = re.sub(r'ROW_FORMAT\s*=\s*\w+', '', sql, flags=re.IGNORECASE)

# ── 3. Replace MySQL column types with SQLite equivalents
sql = re.sub(r'\bbigint\(\d+\)\s*(UNSIGNED)?', 'INTEGER', sql, flags=re.IGNORECASE)
sql = re.sub(r'\bint\(\d+\)\s*(UNSIGNED)?', 'INTEGER', sql, flags=re.IGNORECASE)
sql = re.sub(r'\btinyint\(\d+\)', 'INTEGER', sql, flags=re.IGNORECASE)
sql = re.sub(r'\btinyint\b', 'INTEGER', sql, flags=re.IGNORECASE)
sql = re.sub(r'\bmediumtext\b', 'TEXT', sql, flags=re.IGNORECASE)
sql = re.sub(r'\blongtext\b', 'TEXT', sql, flags=re.IGNORECASE)
sql = re.sub(r'\bvarchar\(\d+\)', 'TEXT', sql, flags=re.IGNORECASE)
sql = re.sub(r'\bdecimal\(\d+,\d+\)', 'REAL', sql, flags=re.IGNORECASE)
sql = re.sub(r'\bfloat\b', 'REAL', sql, flags=re.IGNORECASE)
sql = re.sub(r'\bdouble\b', 'REAL', sql, flags=re.IGNORECASE)
sql = re.sub(r'\bdatetime\b', 'TEXT', sql, flags=re.IGNORECASE)
sql = re.sub(r'\btimestamp\b', 'TEXT', sql, flags=re.IGNORECASE)
sql = re.sub(r'\bdate\b(?!\s+DEFAULT)', 'TEXT', sql, flags=re.IGNORECASE)
sql = re.sub(r'\bjson\b', 'TEXT', sql, flags=re.IGNORECASE)

# ── 4. Remove MySQL-specific INDEX / KEY declarations inside CREATE TABLE
# Split and process each CREATE TABLE block individually
def fix_create_table(block):
    lines = block.split('\n')
    cleaned = []
    for line in lines:
        stripped = line.strip().lstrip(',').strip()
        if re.match(r'(PRIMARY KEY|UNIQUE KEY|UNIQUE INDEX|KEY|INDEX)\s', stripped, re.IGNORECASE):
            continue
        cleaned.append(line)
    # Remove trailing comma before closing paren
    result = '\n'.join(cleaned)
    result = re.sub(r',\s*\n(\s*\))', r'\n\1', result)
    return result

# Process each CREATE TABLE block
def process_create_tables(sql_text):
    parts = re.split(r'(CREATE TABLE\s+`\w+`\s*\(.*?\)\s*;)', sql_text, flags=re.DOTALL | re.IGNORECASE)
    out = []
    for part in parts:
        if re.match(r'CREATE TABLE', part.strip(), re.IGNORECASE):
            out.append(fix_create_table(part))
        else:
            out.append(part)
    return ''.join(out)

sql = process_create_tables(sql)

# ── 5. Remove ADD PRIMARY KEY / ADD UNIQUE / ADD KEY ALTER statements
sql = re.sub(r'ALTER TABLE.*?ADD (PRIMARY KEY|UNIQUE|KEY|INDEX).*?;', '', sql, flags=re.DOTALL | re.IGNORECASE)
sql = re.sub(r'ALTER TABLE.*?ADD CONSTRAINT.*?;', '', sql, flags=re.DOTALL | re.IGNORECASE)
sql = re.sub(r'ALTER TABLE.*?MODIFY.*?;', '', sql, flags=re.DOTALL | re.IGNORECASE)

# ── 6. Remove AUTO_INCREMENT column attribute
sql = re.sub(r'\bAUTO_INCREMENT\b', '', sql, flags=re.IGNORECASE)

# ── 7. Remove NOT NULL after DEFAULT clauses (SQLite quirk)
# keep NOT NULL but remove some problematic combos
# Remove 'NOT NULL DEFAULT NULL'  -> just remove the NOT NULL part
sql = re.sub(r'NOT NULL DEFAULT NULL', 'DEFAULT NULL', sql, flags=re.IGNORECASE)

# ── 8. Replace backtick identifiers - SQLite supports them but let's keep
# SQLite accepts backtick so we keep them

# ── 9. Remove empty lines / clean up
sql = re.sub(r'\n{3,}', '\n\n', sql)

# ── 10. Write to SQLite — smarter statement splitting
# We read the ORIGINAL SQL for inserts (before regex mangling) to handle multi-line inserts properly
print("Building SQLite DB...")

if os.path.exists(DB_OUTPUT):
    os.remove(DB_OUTPUT)

con = sqlite3.connect(DB_OUTPUT)
cur = con.cursor()
cur.execute("PRAGMA journal_mode=WAL;")
cur.execute("PRAGMA foreign_keys=OFF;")

# Parse statements by splitting on lines starting with known SQL keywords
# This avoids splitting inside INSERT values that contain semicolons in strings

def iter_statements(text):
    """Yield SQL statements split on standalone semicolons (not inside strings)."""
    buf = []
    in_string = False
    string_char = None
    i = 0
    while i < len(text):
        c = text[i]
        if in_string:
            if c == '\\':
                buf.append(c)
                i += 1
                if i < len(text):
                    buf.append(text[i])
            elif c == string_char:
                in_string = False
                buf.append(c)
            else:
                buf.append(c)
        else:
            if c in ("'", '"', '`'):
                in_string = True
                string_char = c
                buf.append(c)
            elif c == ';':
                stmt = ''.join(buf).strip()
                if stmt:
                    yield stmt
                buf = []
            else:
                buf.append(c)
        i += 1
    # last statement without trailing semicolon
    stmt = ''.join(buf).strip()
    if stmt:
        yield stmt

errors = []
ok = 0
skipped = 0

for stmt in iter_statements(sql):
    if not stmt:
        continue
    lower = stmt.lower().lstrip()
    if any(lower.startswith(x) for x in ['set ', 'use ', 'lock ', 'unlock ']):
        skipped += 1
        continue
    try:
        cur.execute(stmt)
        ok += 1
    except sqlite3.OperationalError as e:
        err_str = str(e)
        if 'already exists' in err_str:
            skipped += 1
        else:
            errors.append((err_str, stmt[:100]))
    except Exception as e:
        errors.append((str(e), stmt[:100]))

con.commit()
con.close()

print(f"✅ Done! OK={ok}, Skipped={skipped}, Errors={len(errors)}")
print(f"📁 Database saved to: {DB_OUTPUT}")
print(f"   Size: {os.path.getsize(DB_OUTPUT) / 1024 / 1024:.1f} MB")

if errors:
    print(f"\n⚠️  First 10 errors:")
    for e, s in errors[:10]:
        print(f"  - {e} | stmt: {s}")
