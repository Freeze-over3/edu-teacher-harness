"""本机只读通用库。题源、授权信息独立于发给工作台的题目字段。"""
import hashlib
import json
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from app.core.errors import BadRequest
from app.domain.homework_bank_queries import browse_item, browse_page, browse_query
from .homework_design_skill import _grade, ALIASES

PATH = Path(__file__).resolve().parents[5] / "题库" / "通用题库.sqlite"


@contextmanager
def connect():
    if not PATH.is_file():
        raise BadRequest("请先安装通用题库。")
    try:
        with closing(sqlite3.connect(PATH.as_uri() + "?mode=ro&immutable=1", uri=True)) as conn:
            conn.row_factory = sqlite3.Row
            yield conn
    except (sqlite3.DatabaseError, json.JSONDecodeError) as exc:
        raise BadRequest("通用题库无法读取，请核对数据库版本或重新安装。") from exc


def grade_label(value):
    return "一二三四五六七八九"[_grade(value) - 1] + "年级" if value else ""


def _public_item(item, subject):
    item["pool"] = "general"
    item.pop("source", None)
    if subject:
        item["subject"] = subject
    return item


def candidates(subject, grade):
    name = ALIASES.get(subject, subject)
    label = grade_label(grade)
    sql = "SELECT grade,question FROM questions WHERE subject=?"
    values = [name]
    if label:
        sql += " AND grade=?"
        values.append(label)
    with connect() as db:
        for row in db.execute(sql + " ORDER BY random()", values):
            yield _public_item({**json.loads(row["question"]), "grade": grade or row["grade"]}, subject)


class Reader:
    """供现有题库分页查询复用的只读连接。"""
    def __init__(self, conn):
        self.conn = conn

    def query(self, sql, params):
        return self.conn.execute(sql, params).fetchall()

    def scalar(self, sql, params):
        return self.conn.execute(sql, params).fetchone()[0]

    def transaction(self):
        return self.conn


def browse(query):
    subject = query["subject"].strip()
    params = {**query, "grade":grade_label(query["grade"]), "subject":ALIASES.get(subject,subject)}
    with connect() as conn:
        page = browse_page(Reader(conn), "questions", "1=1", (), **params)
    page["grades"].sort(key=_grade)
    page["items"] = [_public_item(q, subject) for q in page["items"]]
    return page


def combined_rows(query, seen, size):
    """一次筛选通用库。只存匹配键和行号，目标页最多解析 size 道题。"""
    subject = query["subject"].strip()
    filters = {**query, "grade": grade_label(query["grade"]), "subject": ALIASES.get(subject, subject)}
    target = filters.pop("page")
    with connect() as conn:
        subjects, grades, base, params = browse_query(Reader(conn), "questions", "1=1", (), **filters)
        conn.execute("CREATE TEMP TABLE matches(subject TEXT,stem TEXT,qid INTEGER,UNIQUE(subject,stem))")
        conn.executemany("INSERT INTO matches(subject,stem) VALUES(?,?)", seen.execute("SELECT subject,stem FROM seen"))
        conn.execute("INSERT OR IGNORE INTO matches SELECT COALESCE(NULLIF(?,''),subject),trim(stem),rowid" +
                     base + " ORDER BY subject,grade,stem,answer,rowid", [subject, *params])
        total = conn.execute("SELECT COUNT(*) FROM matches").fetchone()[0]
        page = max(1, min(target, (total + size - 1) // size))
        rows = conn.execute("SELECT q.subject,q.grade,q.question FROM matches m JOIN questions q ON q.rowid=m.qid "
                            "WHERE m.rowid BETWEEN ? AND ? ORDER BY m.rowid", ((page-1)*size+1, page*size))
        items = [_public_item(browse_item(r, query["question_type"], query.get("target_type")), subject) for r in rows]
    return total, subjects, grades, items


def figure(key):
    if not PATH.is_file():
        return None
    try:
        with connect() as conn:
            row = conn.execute("SELECT png FROM figures WHERE id=?", (key,)).fetchone()
    except BadRequest:
        # 可选数据包损坏时仍允许取用校级题图。
        return None
    if row and isinstance(row[0], bytes) and hashlib.sha256(row[0]).hexdigest() == key:
        return row[0]
    return None
