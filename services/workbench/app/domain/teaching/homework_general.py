"""本机只读通用库。题源、授权信息独立于发给工作台的题目字段。"""
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from app.core.errors import BadRequest
from app.domain.homework_bank_queries import browse_page
from .homework_design_skill import _grade, ALIASES

PATH = Path(__file__).resolve().parents[5] / "题库" / "通用题库.sqlite"


def connect():
    if not PATH.is_file():
        raise BadRequest("请先安装通用题库。")
    conn = sqlite3.connect(PATH.as_uri() + "?mode=ro&immutable=1", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def grade_label(value):
    return "一二三四五六七八九"[_grade(value) - 1] + "年级" if value else ""


def candidates(subject, grade):
    name = ALIASES.get(subject, subject)
    label = grade_label(grade)
    sql = "SELECT grade,question FROM questions WHERE subject=?"
    values = [name]
    if label:
        sql += " AND grade=?"
        values.append(label)
    with closing(connect()) as db:
        for row in db.execute(sql + " ORDER BY random()", values):
            yield {**json.loads(row["question"]), "subject":subject, "grade":grade or row["grade"]}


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
    with closing(connect()) as conn:
        page = browse_page(Reader(conn), "questions", "1=1", (), **params)
    page["grades"].sort(key=_grade)
    if subject:
        for item in page["items"]:
            item["subject"] = subject
    return page


def figure(key):
    if not PATH.is_file():
        return None
    with closing(connect()) as conn:
        row = conn.execute("SELECT png FROM figures WHERE id=?", (key,)).fetchone()
        return row[0] if row else None
