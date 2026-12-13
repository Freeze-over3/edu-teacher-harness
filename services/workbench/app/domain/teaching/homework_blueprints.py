"""教师个人试卷结构和学校本地只读配置。仅保存组卷参数，不复制试题或原件。"""
from collections import OrderedDict
import json
import math
from pathlib import Path
import re
from subprocess import TimeoutExpired
from tempfile import TemporaryDirectory
from threading import Lock
import unicodedata

import pymupdf

from app.core.clock import now_iso
from app.core.errors import BadRequest, Conflict
from . import homework_exam_vision

_TABLE = """CREATE TABLE IF NOT EXISTS homework_exam_blueprints (
 school TEXT NOT NULL, owner TEXT NOT NULL, title TEXT NOT NULL,
 subject TEXT NOT NULL, grade TEXT NOT NULL, version INTEGER NOT NULL,
 body TEXT NOT NULL, created_at TEXT NOT NULL,
 PRIMARY KEY (school,owner,title,subject,grade,version))"""


def _text(value, name, size=32, required=True):
    if not isinstance(value, str) or (required and not value.strip()) or len(value.strip()) > size:
        raise BadRequest(f"请核对{name}，最多 {size} 字")
    return value.strip()


def _number(value, name, limit=10000, integer=False, minimum=0.001):
    if (type(value) not in (int, float) or not minimum <= value <= limit
            or (integer and int(value) != value) or round(value, 3) != value):
        raise BadRequest(f"请核对{name}，范围 {minimum} 至 {limit}" + ("，请填写整数" if integer else "，最多三位小数"))
    return int(value) if integer else value


def _boolean(value, name):
    if not isinstance(value, bool):
        raise BadRequest("请核对" + name)
    return value


def _clean(data):
    if not isinstance(data, dict):
        raise BadRequest("模板格式不正确")
    template = {"title": _text(data.get("title"), "模板名称", 120),
                "subject": _text(data.get("subject"), "学科"),
                "grade": _text(data.get("grade", ""), "年级", required=False),
                "duration": _number(data.get("duration"), "考试时长", 600, True, 1)}
    sections = data.get("sections")
    if not isinstance(sections, list) or not 1 <= len(sections) <= 60:
        raise BadRequest("模板需包含 1 至 60 个题组")
    clean, total, count = [], 0, 0
    for s in sections:
        if not isinstance(s, dict) or s.get("type") not in ("choice", "fill", "solution", "true_false"):
            raise BadRequest("请核对题组类型")
        n = _number(s.get("count"), "题数", 60, True, 1)
        count += n
        if count > 60:
            raise BadRequest("试卷最多 60 题")
        scores = s.get("scores")
        if scores is not None and (not isinstance(scores, list) or len(scores) != n):
            raise BadRequest("逐题分值个数与题量不一致")
        section = {"label": _text(s.get("label"), "题组名称", 120), "type": s["type"],
                   "count": n, "optional": _boolean(s.get("optional", False), "选做标记"),
                   "points": _number(s.get("points", scores[0] if scores else None), "每题分值")}
        if scores:
            section["scores"] = [_number(x, "逐题分值") for x in scores]
        total += sum(scores) if scores else n * section["points"]
        clean.append(section)
    total = round(total, 3)
    stated = data.get("total", total)
    if type(stated) not in (int, float) or abs(stated) > 600000 or not math.isclose(stated, total, abs_tol=.00001):
        raise BadRequest("模板总分与各题分值之和不一致")
    layout = data.get("layout", {})
    if not isinstance(layout, dict) or layout.get("paper_size", "A4") != "A4":
        raise BadRequest("请核对模板版式")
    template.update(total=total, sections=clean, layout={
        "cap": _number(layout.get("cap", total), "卷面满分", total),
        "columns": _number(layout.get("columns", 1), "栏数", 2, True, 1),
        "name_line": _boolean(layout.get("name_line", True), "姓名栏"),
        "seal": _boolean(layout.get("seal", False), "密封线"),
        "answer_space": _number(layout.get("answer_space", 0), "答题行数", 12, True, 0),
        "paper_size": "A4"})
    return template


def save(db, account, payload):
    template = _clean(payload)
    expected = payload.get("expected_version", 0)
    if type(expected) is not int or expected < 0 or payload.get("pool") == "school":
        raise BadRequest("校级模板为只读，请另存为个人模板并核对版本")
    db.execute(_TABLE)
    key = (*account, template["title"], template["subject"], template["grade"])
    with db.transaction() as conn:
        if payload.get("source_id"):
            iid = _text(payload["source_id"], "原卷编号", 120)
            if not conn.execute("SELECT 1 FROM homework_exam_imports WHERE school=? AND owner=? AND id=?",
                                (*account, iid)).fetchone():
                raise BadRequest("找不到本账号的原卷，请重新选择")
            template["source_id"] = iid
        version = conn.execute("""SELECT COALESCE(MAX(version),0) FROM homework_exam_blueprints
            WHERE school=? AND owner=? AND title=? AND subject=? AND grade=?""", key).fetchone()[0]
        if expected != version:
            raise Conflict("同名模板已有新版本，请刷新后核对或换一个名称")
        saved = dict(template, version=version + 1, pool="private", created_at=now_iso())
        conn.execute("""INSERT INTO homework_exam_blueprints
            (school,owner,title,subject,grade,version,body,created_at) VALUES(?,?,?,?,?,?,?,?)""",
            (*key, version + 1, json.dumps(saved, ensure_ascii=False), saved["created_at"]))
    return saved


def listing(db, account, settings):
    db.execute(_TABLE)
    rows = db.query("""SELECT b.body FROM homework_exam_blueprints b
        WHERE b.school=? AND b.owner=? AND b.version=(
          SELECT MAX(v.version) FROM homework_exam_blueprints v WHERE v.school=b.school
          AND v.owner=b.owner AND v.title=b.title AND v.subject=b.subject AND v.grade=b.grade)
        ORDER BY b.created_at DESC,b.title""", account)
    items = [json.loads(row["body"]) for row in rows]
    # 分学校目录，禁止跟随链接或跨目录读取。只接受结构数据，不执行任意配置。
    school = account[0]
    root = Path(settings.data_dir).resolve() / "school-templates"
    folder = root / school if re.fullmatch(r"[\w-][\w.-]{0,99}", school) and not school.endswith(".") else None
    invalid, seen = 0, set()
    if folder and folder.is_dir() and folder.resolve() == folder:
        for path in sorted(folder.glob("*.json"))[:200]:
            try:
                if path.resolve() != path or not path.is_file() or path.stat().st_size > 128 * 1024:
                    invalid += 1
                    continue
                data = json.loads(path.read_text(encoding="utf-8-sig"))
                entry = _clean(data)
                key = (entry["title"], entry["subject"], entry["grade"])
                if key in seen:
                    invalid += 1
                    continue
                seen.add(key)
                items.append(dict(entry, pool="school", version=1))
            except (BadRequest, OSError, ValueError, RecursionError, OverflowError):
                invalid += 1
    return {"items": items, "school_available": bool(seen), "school_source": "local",
            "school_dir": str(folder) if folder else "", "school_invalid": invalid}


# 只缓存不可变源文件的页眉提取结果。不得缓存本次校对的题目、分值或原件二进制。
_headers = OrderedDict()
_lock = Lock()


def _read_header(row, render, scan):
    layout, text = {}, ""
    if Path(row["name"]).suffix.lower() in (".pdf", ".docx"):
        with pymupdf.open(stream=row["source"], filetype="pdf") as doc:
            first = doc[0]
            width, height = first.rect.width, first.rect.height
            layout.update(orientation="landscape" if width > height else "portrait")
            if 1.38 < max(width, height) / min(width, height) < 1.45:
                layout["paper_size"] = "A4"
            words = first.get_text("blocks", flags=pymupdf.TEXTFLAGS_BLOCKS & ~pymupdf.TEXT_PRESERVE_IMAGES)
            body = [x for x in words if x[1] > height*.17 and len(x[4].strip()) > 6]
            left = sum(x[2] <= width*.51 for x in body)
            right = sum(x[0] >= width*.49 for x in body)
            if len(body) >= 5:
                layout["columns"] = 2 if min(left, right) >= 2 and left + right >= .8 * len(body) else 1
            text = "\n".join(x[4] for x in words if x[1] < height*.45)
    if len(text.strip()) < 25 and scan:
        image = render(row["source"], row["name"], 1)
        with TemporaryDirectory(prefix="edu-paper-header-") as temp:
            lines = homework_exam_vision._windows_words(
                image.crop((0, 0, image.width, int(image.height*.45))), Path(temp), 1.5)
        text = "\n".join("".join(w[0] for w in line) for line in lines)
    lines = [re.sub(r"\s+", "", s) for s in unicodedata.normalize("NFKC", text[:4000]).splitlines()]
    top = "".join(lines)[:1200]
    meta = {"layout": layout}
    title = next((x for x in lines[:12] if 4 <= len(x) <= 64 and
                  re.search(r"(?:测试卷|试卷|测验|考试|检测卷|练习卷|试题)(?:[（(].{1,10}[）)])?$", x)
                  and not re.match(r"^\d+[、.]", x)), "")
    if title:
        meta["title"] = re.sub(r"(?<=\d)一(?=\d{4}学年)", "—", title)
    duration = re.search(r"(?:考试时间|考试时长|答题时间|限时|用时|时间)[为:共约]*([1-9]\d{0,2})(?:分钟|分[，。)])", top)
    if duration and int(duration[1]) <= 600:
        meta["duration"] = int(duration[1])
    cap = re.search(r"(?:卷面|试卷)?总分(?:不超过|不超|上限为|最高为)(\d+(?:\.\d+)?)分(?!钟)", top)
    cap = cap or re.search(r"(?:满分|总分)[为:]?(\d+(?:\.\d+)?)分(?!钟)", top)
    if cap and 0 < float(cap[1]) <= 10000:
        layout["cap"] = float(cap[1])
    if re.search("密封线|装订线|密封区", top):
        layout["seal"] = True
    if re.search(r"姓名(?:[:_＿]|学号|考号|班级|座号|学籍号|和学号)", top):
        layout["name_line"] = True
    if "答题卡" in top and re.search("试卷上作答无效|答案.*答题卡",top):
        layout["answer_space"] = 0
    return meta


def metadata(db, account, detail, render, scan=False):
    pdf = Path(detail["name"]).suffix.lower() in (".pdf", ".docx")
    key = (*account, detail["id"], scan)
    with _lock:
        header = _headers.get((*account, detail["id"], True)) or _headers.get(key)
    if header is None and (pdf or scan):
        try:
            row = db.query_one("SELECT name,source FROM homework_exam_imports WHERE school=? AND owner=? AND id=?",
                               (*account, detail["id"]))
            if row:
                header = _read_header(row, render, scan)
                with _lock:
                    _headers[key] = header
                    if len(_headers) > 96:
                        _headers.popitem(last=False)
        except (ValueError, OSError, RuntimeError, TimeoutExpired, KeyError, ZeroDivisionError, TypeError, IndexError):
            header = None
    meta = {"title": Path(detail["name"]).stem[:120], **(header or {})}
    layout = dict(meta.get("layout", {}))
    scores = detail.get("score_summary", {})
    if scores.get("cap"):
        layout["cap"] = scores["cap"]
    if detail["processed_pages"] == detail["page_count"] and detail["questions"]:
        meta["total"] = round(sum(q.get("score", 0) for q in detail["questions"]), 3)
    return {**meta, "layout": layout}

