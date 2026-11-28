"""
fix_lots_and_chatbot.py
Fixes the lots table creation and chatbot inserts manually.
"""
import sqlite3, re, os

SQL_INPUT = os.environ.get('AFI_SQL_PATH', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'afi.sql'))
DB_OUTPUT = os.environ.get('AFI_DB_PATH', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'afi.db'))

with open(SQL_INPUT, 'r', encoding='utf-8', errors='ignore') as f:
    raw = f.read()

con = sqlite3.connect(DB_OUTPUT)
cur = con.cursor()
cur.execute("PRAGMA foreign_keys=OFF;")

# ── 1. Fix `lots` table ───────────────────────────────────────────────────────
# Find the lots CREATE TABLE block
m = re.search(r'CREATE TABLE `lots`(.*?)ENGINE', raw, re.DOTALL | re.IGNORECASE)
if m:
    block = m.group(1)
    print("RAW lots block:")
    # Print line by line to find the problematic one
    for i, line in enumerate(block.split('\n')[:30]):
        print(f"  {i:2d}: {repr(line[:100])}")

con.close()
