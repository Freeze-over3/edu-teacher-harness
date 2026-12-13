"""离线练习库。仅使用 Python 3.11 标准库。

python -B bank.py stats
python -B bank.py search --grade 7 --subject 数学 --topic 绝对值 --limit 3
python -B bank.py validate 教师题目.json
python -B bank.py import 教师题目.json --source "校本练习·已授权" --authorized
python -B bank.py import 教师题目.json --source "校本练习·已授权" --authorized --dry-run

输入为 JSON 数组（或含 questions 数组的对象），每题必填 grade, subject,
type, topic, stem, answer, explanation, difficulty；可带 source。id 根据年级、
学科和题干重新计算。授权批次单独保存在 assets/授权增量/，不会改写内置题目。
移除某一批时可将对应文件移出该目录。授权声明由导入者确认，程序不核验版权。
"""
import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import unicodedata
from collections import Counter
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "assets"
BASE = ASSETS / "免费小题库.json"
EXTRA = ASSETS / "授权增量"
ALIAS = {
    "生物学":"科学", "生物":"科学", "思想政治":"政治", "道法":"道德与法治", "体育与健康":"体育",
    "劳动教育":"劳动", "信息技术":"信息科技", "物理学":"物理", "小学科学":"科学",
}
LEGACY = json.loads((ASSETS/"原题标识.json").read_text(encoding="utf8"))
FIELDS = ("subject", "type", "topic", "stem", "answer", "explanation", "difficulty", "source")
DEGREES = ("基础", "提高", "拓展")


def clean(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", s)).strip()


def subject_name(s):
    s = clean(s)
    return ALIAS.get(s, s)


def identity(grade, subject, stem):
    # 避免把大小写不同的变量、x² 与 x2 或不同的单词分隔视为同题。
    content = f"{grade}\n{subject_name(subject)}\n{clean(stem)}"
    key = "q-" + hashlib.sha256(content.encode("utf-8")).hexdigest()[:20]
    return LEGACY.get(key,key)


def validate(row, source=""):
    if not isinstance(row, dict):
        raise ValueError("需要题目对象")
    grade = row.get("grade")
    if isinstance(grade, str) and grade.strip().isdecimal():
        grade = int(grade)
    if type(grade) is not int or not 1 <= grade <= 7:
        raise ValueError("grade 应为 1 至 7 的整数")
    q = {"grade": grade}
    for key in FIELDS:
        val = source if key == "source" and source else row.get(key)
        if not isinstance(val, str) or not val.strip():
            raise ValueError(f"{key} 必须是非空文本")
        q[key] = val.strip()
    q["subject"] = subject_name(q["subject"])
    if q["subject"]=="信息科技" and grade<3:
        raise ValueError("信息科技限三至七年级")
    if q["difficulty"] not in DEGREES:
        raise ValueError("difficulty 应取基础、提高或拓展")
    qid = identity(grade, q["subject"], q["stem"])
    return {"id": qid, **q}


def read(path, source=""):
    path = Path(path)
    rows = json.loads(path.read_text(encoding="utf-8-sig"))
    if isinstance(rows, dict):
        rows = rows.get("questions")
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"{path.name} 必须包含非空题目数组")
    for idx, row in enumerate(rows, 1):
        try:
            yield validate(row, source)
        except ValueError as exc:
            raise ValueError(f"{path.name} 第 {idx} 题：{exc}") from exc


def catalog():
    by_id = {}
    for path in [BASE, *sorted(EXTRA.glob("*.json"))]:
        for q in read(path):
            by_id.setdefault(q["id"], q)
    return by_id


def search(grade: int, subject: str, topic: str = "", limit: int = 10) -> list[dict]:
    """按年级、学科检索；空学科代表不限，主题可用空格分隔多个词（同时匹配）。"""
    if type(grade) is not int or not 1 <= grade <= 7:
        raise ValueError("年级为 1 至 7 的整数")
    if type(limit) is not int or limit < 0:
        raise ValueError("limit 应为非负整数")
    if not isinstance(subject, str) or not isinstance(topic, str):
        raise ValueError("学科和主题应为文本")
    if not limit:
        return []
    sub = subject_name(subject)
    terms = clean(topic).casefold().split()
    ranked = []
    for q in catalog().values():
        if q["grade"] != grade or (sub and sub != q["subject"]):
            continue
        name = clean(q["topic"]).casefold()
        text = clean(" ".join([name, q["type"], q["stem"]])).casefold()
        if all(term in text for term in terms):
            score = 2 * int(name == " ".join(terms)) + sum(term in name for term in terms)
            ranked.append((score, q))
    ranked.sort(key=lambda item: -item[0])
    return [q for _, q in ranked[:limit]]


def import_authorized(path, source, *, authorized=False, dry_run=False):
    """整批校验完成后原子写入独立文件。重复题不覆盖旧答案。"""
    if authorized is not True or not isinstance(source,str) or not source.strip():
        raise ValueError("导入前须明确确认授权并标明来源")
    known = catalog()
    additions = []
    duplicate = 0
    conflicts = []
    for q in read(path, source.strip()):
        key = q["id"]
        if key in known:
            duplicate += 1
            if clean(known[key]["answer"]) != clean(q["answer"]):
                conflicts.append(key)
            continue
        known[key] = q
        additions.append(q)
    result = {"added": len(additions), "duplicates": duplicate, "answer_conflicts": conflicts,
              "dry_run": bool(dry_run), "file": None}
    if additions and not dry_run:
        payload = json.dumps(additions, ensure_ascii=False, indent=2).encode("utf-8")
        filename = hashlib.sha256(payload).hexdigest()[:24] + ".json"
        EXTRA.mkdir(parents=True, exist_ok=True)
        dest = EXTRA / filename
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(dir=EXTRA, suffix=".tmp", delete=False) as out:
                tmp = Path(out.name)
                out.write(payload)
                out.flush()
                os.fsync(out.fileno())
            os.replace(tmp, dest)
        finally:
            if tmp is not None:
                tmp.unlink(missing_ok=True)
        result["file"] = str(dest)
    return result


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="免费小题库 · 本地检索与授权增量管理")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("stats", help="查看内置与授权题总计")
    q = sub.add_parser("search", help="按年级、学科、主题检索")
    q.add_argument("--grade", type=int, required=True)
    q.add_argument("--subject", default="")
    q.add_argument("--topic", default="")
    q.add_argument("--limit", type=int, default=10)
    for op in ("validate", "import"):
        p = sub.add_parser(op, help="校验文件" if op=="validate" else "导入已授权文件")
        p.add_argument("file", type=Path)
        p.add_argument("--source", default="", required=op=="import")
        if op=="import":
            p.add_argument("--authorized", action="store_true")
            p.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        if args.action == "search":
            result = search(args.grade, args.subject, args.topic, args.limit)
        elif args.action == "stats":
            rows = list(catalog().values())
            result = {"total": len(rows), "subjects": Counter(x["subject"] for x in rows),
                      "grades": dict(sorted(Counter(x["grade"] for x in rows).items()))}
        elif args.action == "validate":
            rows = list(read(args.file, args.source))
            unique = {x["id"] for x in rows}
            result = {"total":len(rows), "unique":len(unique), "duplicates":len(rows)-len(unique),
                      "already_present":len(unique.intersection(catalog()))}
        else:
            result = import_authorized(args.file,args.source,authorized=args.authorized,dry_run=args.dry_run)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

