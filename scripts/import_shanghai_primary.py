import csv
import json
import os
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

BASE = "http://47.103.32.230:8800"
CSV_PATH = r"D:\WeChat\xwechat_files\wxid_ers9qff4vf6g22_d77f\msg\file\2026-11\上海市小学全学科_DeepTutor导入_v1.csv"
TYPE_MAP = {
    "book_meta": "metadata",
    "curriculum_entry": "standard",
    "knowledge_node": "knowledge",
    "jump_pointer": "pointer",
    "knowledge_curriculum_map": "knowledge",
}


def call(method, path, token="", body=None, timeout=60):
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(
        BASE + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json", **({"Authorization": "Bearer " + token} if token else {})},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read() or b"{}")


_account = os.environ.get("EDU_IMPORT_ADMIN_ACCOUNT", "").strip()
_password = os.environ.get("EDU_IMPORT_ADMIN_PASSWORD", "")
if not _account or not _password:
    raise SystemExit("缺少管理员凭据：请设置 EDU_IMPORT_ADMIN_ACCOUNT 与 EDU_IMPORT_ADMIN_PASSWORD")
_login_status, _login_body = call("POST", "/api/auth/login", body={"account": _account, "password": _password})
if _login_status != 200 or "token" not in _login_body:
    raise SystemExit(f"登录失败 {_login_status}: {_login_body}")
admin = _login_body["token"]
existing = call("GET", "/api/kb/documents?limit=500", admin)[1].get("items", [])
_backup = Path(f"kb-before-shanghai-import-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json")
_backup.write_text(json.dumps(existing, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"已备份现有 {len(existing)} 条到 {_backup}")
removed = 0
for item in existing:
    status, _ = call("DELETE", f"/api/kb/documents/{item['id']}", admin)
    removed += 1 if status == 200 else 0
print("cleared:", removed, "of", len(existing))

with open(CSV_PATH, encoding="utf-8-sig", newline="") as handle:
    rows = list(csv.DictReader(handle))
print("rows:", len(rows))

ok = failed = 0
for row in rows:
    content_type = TYPE_MAP.get(row["记录类型"], "material")
    source = "上海内容包V1.0|来源层%s|%s|%s" % (
        row["来源层"],
        row["许可凭证"],
        row["权利确认书"] or "（事实性元数据，无需确认书）",
    )
    status, body = call(
        "POST",
        "/api/kb/documents",
        admin,
        {
            "corpus": "public",
            "title": row["标题"],
            "body": row["正文"],
            "source": source,
            "access_level": "public",
            "status": "active",
            "content_type": content_type,
            "scene": row["学科"],
            "license": "open",
            "review_status": "approved",
        },
    )
    if status == 200:
        ok += 1
    else:
        failed += 1
        if failed <= 3:
            print("FAILED:", row["标题"], status, body)
print("imported:", ok, "failed:", failed)

status, body = call("GET", "/api/kb/documents?limit=500", admin)
items = body.get("items", [])
print("total docs:", len(items))
from collections import Counter

print("types:", Counter(item["content_type"] for item in items))
print("zones:", Counter(item["zone"] for item in items))
