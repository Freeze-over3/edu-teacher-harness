import sqlite3

p = "/home/admin/edu-center/data/center.db"
con = sqlite3.connect(p)
cur = con.cursor()
cur.execute(
    """CREATE TABLE IF NOT EXISTS textbook_points (
       id TEXT PRIMARY KEY, code TEXT NOT NULL UNIQUE, subject TEXT NOT NULL, grade TEXT NOT NULL,
       unit TEXT NOT NULL DEFAULT '', lesson TEXT NOT NULL DEFAULT '', knowledge_point TEXT NOT NULL,
       standard_ref TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL)"""
)
cols = [r[1] for r in cur.execute("PRAGMA table_info(kb_documents)")]
if "license" not in cols:
    cur.execute("ALTER TABLE kb_documents ADD COLUMN license TEXT NOT NULL DEFAULT 'open'")
if "source_url" in cols:
    cur.execute("ALTER TABLE kb_documents DROP COLUMN source_url")
seed = [
    ("tp-001", "M8-U1-L1-KP1", "数学", "八年级", "第一单元 勾股定理", "第 1 课时 勾股定理的发现", "勾股定理的发现与拼图验证", "课标 2022 · 图形与几何 · 勾股定理", ""),
    ("tp-002", "M8-U1-L2-KP1", "数学", "八年级", "第一单元 勾股定理", "第 2 课时 勾股定理的证明", "面积法证明与符号表达", "课标 2022 · 图形与几何 · 推理能力", ""),
    ("tp-003", "M8-U1-L3-KP1", "数学", "八年级", "第一单元 勾股定理", "第 3 课时 勾股定理的应用", "直角三角形边长的实际计算", "课标 2022 · 图形与几何 · 应用意识", ""),
]
for code in ("tp-001", "tp-002", "tp-003"):
    cur.execute("DELETE FROM textbook_points WHERE code = ?", (code,))
for row in seed:
    cur.execute(
        """INSERT INTO textbook_points
           (id, code, subject, grade, unit, lesson, knowledge_point, standard_ref, note, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))""",
        row,
    )

tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'")]
if "schema_migrations" in tables:
    for name in ("0009_textbook_license.sql", "0010_copyright_scopes.sql"):
        try:
            cur.execute("INSERT OR IGNORE INTO schema_migrations (name) VALUES (?)", (name,))
        except sqlite3.Error:
            pass
con.commit()
print("TABLES:", [t for t in tables if "migration" in t])
print("POINTS:", cur.execute("SELECT count(*) FROM textbook_points").fetchone()[0])
print("DOC_COLS:", [r[1] for r in cur.execute("PRAGMA table_info(kb_documents)")])
if "schema_migrations" in tables:
    print("MIG:", [r for r in cur.execute("SELECT * FROM schema_migrations")])
con.close()
