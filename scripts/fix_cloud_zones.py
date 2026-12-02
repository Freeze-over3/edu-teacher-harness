import sqlite3

con = sqlite3.connect("/home/admin/edu-center/data/center.db")
cur = con.cursor()
cols = [r[1] for r in cur.execute("PRAGMA table_info(kb_documents)")]
needed = {
    "zone": "TEXT NOT NULL DEFAULT ''",
    "access_level": "TEXT NOT NULL DEFAULT 'public'",
    "status": "TEXT NOT NULL DEFAULT 'active'",
    "content_type": "TEXT NOT NULL DEFAULT 'material'",
    "scene": "TEXT NOT NULL DEFAULT ''",
    "owner_teacher_id": "TEXT NOT NULL DEFAULT ''",
    "review_status": "TEXT NOT NULL DEFAULT 'approved'",
    "reviewed_by": "TEXT NOT NULL DEFAULT ''",
    "effective_from": "TEXT NOT NULL DEFAULT ''",
    "effective_to": "TEXT NOT NULL DEFAULT ''",
    "expires_at": "TEXT NOT NULL DEFAULT ''",
    "version": "INTEGER NOT NULL DEFAULT 1",
}
for name, ddl in needed.items():
    if name not in cols:
        cur.execute(f"ALTER TABLE kb_documents ADD COLUMN {name} {ddl}")
cur.execute("UPDATE kb_documents SET zone = corpus WHERE zone = ''")
cur.execute(
    "UPDATE kb_documents SET access_level = CASE corpus WHEN 'public' THEN 'public' WHEN 'school' THEN 'school' ELSE 'controlled' END "
    "WHERE access_level = 'public' AND corpus <> 'public'"
)
for filename in ("0009_textbook_license.sql", "0010_copyright_scopes.sql", "0011_kb_zones.sql"):
    cur.execute(
        "INSERT OR IGNORE INTO schema_migrations(filename, applied_at) VALUES (?, datetime('now'))",
        (filename,),
    )
con.commit()
print("COLS:", [r[1] for r in cur.execute("PRAGMA table_info(kb_documents)")])
print("MIG:", [r[0] for r in cur.execute("SELECT filename FROM schema_migrations")])
print("ZONES:", cur.execute("SELECT corpus, count(*) FROM kb_documents GROUP BY corpus").fetchall())
con.close()
