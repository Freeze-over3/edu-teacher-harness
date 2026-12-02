import json
import shutil
from app.core.db import Database
from app.core.paths import MIGRATIONS_DIR
from app.domain.teaching import homework_set, homework_grading


def test_existing_homework_database_upgrades_twice(tmp_path):
    before=tmp_path/"before"
    before.mkdir()
    for f in MIGRATIONS_DIR.glob("*.sql"):
        if f.name[:4]<="0020":
            shutil.copy2(f,before/f.name)
    filename=tmp_path/"legacy.sqlite"
    db=Database(filename)
    try:
        db.migrate(before)
        q='[{"no":1,"stem":"旧题","answer":"4","kind":"objective"}]'
        db.execute("INSERT INTO homework_sets(id,class_id,subject,scope,question_count,questions,status,created_at,updated_at) VALUES(?,?,?,?,?,?,'confirmed','2020-01-01','2020-01-01')",
                   ("legacy","old-class","数学","旧套题",1,q))
        g=[{"no":1,"kind":"objective","verdict":"correct","score":1,"max":1,"rationale":""}]
        db.execute("""INSERT INTO homework_submissions(id,set_id,student_id,answers,submitted_at,grade_status,total_score,max_score,grade)
                   VALUES('old-sub','legacy','old-student','[]','2020-01-01','confirmed',1,1,?)""",(json.dumps(g),))
        applied=db.migrate(MIGRATIONS_DIR)
        assert any(p.startswith("0024_") for p in applied)
        assert db.migrate(MIGRATIONS_DIR)==[]
        paper=homework_set.get_set(db,"legacy")
        assert paper["questions"][0]["stem"]=="旧题" and paper["questions"][0].get("score",1)==1
        assert homework_grading.list_submissions(db,"legacy")["items"][0]["total_score"]==1
        assert db.scalar("SELECT grade_published_at FROM homework_submissions WHERE id='old-sub'")==""
        assert db.scalar("PRAGMA integrity_check")=="ok"
    finally:
        db.close()


def test_failed_homework_upgrade_rolls_back(tmp_path):
    import sqlite3
    import pytest
    scripts=tmp_path/"scripts"
    scripts.mkdir()
    migration=scripts/"0099_homework_acceptance.sql"
    migration.write_text("CREATE TABLE hw_probe(id INTEGER); invalid SQL;",encoding="utf8")
    db=Database(tmp_path/"repair.sqlite")
    try:
        with pytest.raises(sqlite3.OperationalError):
            db.migrate(scripts)
        assert not db.scalar("SELECT 1 FROM sqlite_master WHERE name='hw_probe'")
        assert not db.scalar("SELECT 1 FROM schema_migrations WHERE filename=?",(migration.name,))
        migration.write_text("CREATE TABLE hw_probe(id INTEGER);",encoding="utf8")
        assert db.migrate(scripts)==[migration.name]
    finally:
        db.close()
