import sqlite3

con = sqlite3.connect("/home/admin/edu-center/data/center.db")
cur = con.cursor()
cols = [r[1] for r in cur.execute("PRAGMA table_info(schema_migrations)")]
print("MIG_COLS:", cols)
for name in ("0009_textbook_license.sql", "0010_copyright_scopes.sql"):
    if "name" in cols:
        cur.execute("INSERT OR IGNORE INTO schema_migrations (name) VALUES (?)", (name,))
    elif "version" in cols:
        cur.execute("INSERT OR IGNORE INTO schema_migrations (version) VALUES (?)", (name,))
    elif "filename" in cols:
        cur.execute("INSERT OR IGNORE INTO schema_migrations (filename) VALUES (?)", (name,))
    else:
        print("unknown columns", cols)
        break
con.commit()
print("MIG:", [r for r in cur.execute("SELECT * FROM schema_migrations")])
con.close()
