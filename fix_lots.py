"""
fix_lots_and_chatbot.py
Fixes the lots table creation and chatbot inserts manually.
"""
import sqlite3, re, os

SQL_INPUT = r'C:\Users\21692\Pictures\agenticAI\Dalila use case 1\afi.sql'
DB_OUTPUT = r'C:\Users\21692\Pictures\agenticAI\dalila-app\afi.db'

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
