import sqlite3
from pathlib import Path

DB = "/home/admin/edu-center/data/center.db"
OUT = Path("/home/admin/kb-backfill")
con = sqlite3.connect(DB)
rows = con.execute(
    "SELECT id, zone, corpus, title, body FROM kb_documents WHERE deleted_at IS NULL AND status = 'active'"
).fetchall()
counts = {}
for doc_id, zone, corpus, title, body in rows:
    real = zone or corpus
    target = OUT / real
    target.mkdir(parents=True, exist_ok=True)
    (target / f"{doc_id}.md").write_text(f"# {title}\n\n{body}\n", encoding="utf-8")
    counts[real] = counts.get(real, 0) + 1
con.close()
print("exported", counts)
