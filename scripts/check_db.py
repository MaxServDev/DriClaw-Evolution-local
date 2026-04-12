import sqlite3
import os

db_path = "./data/driclaw.db"

if not os.path.exists(db_path):
    print(f"Banco não encontrado em {db_path}")
    exit(1)

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

print("--- Auditoria de Contexto (Últimas 20 mensagens) ---")
cursor.execute("SELECT id, role, length(content), created_at FROM messages ORDER BY created_at DESC LIMIT 20")
rows = cursor.fetchall()
total_chars = 0
for row in rows:
    size = row[2]
    total_chars += size
    print(f"ID: {row[0][:8]}... | {row[1]:10} | {size:7} chars | {row[3]}")

print("-" * 50)
print(f"TOTAL DE CARACTERES NO CONTEXTO: {total_chars}")
print(f"ESTIMATIVA DE TOKENS (approx 1 token/4 chars): {total_chars // 4}")

if total_chars > 800000:
    print("\n[ALERTA] Contexto muito pesado! Isso pode causar erro 429 ou 400 no Gemini.")

conn.close()
