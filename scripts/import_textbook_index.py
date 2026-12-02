"""用《小学教材电子版官方入口索引》重建公共知识库。

只导入官方入口索引（元数据 + 链接），不导入教材正文。
运行前会先列出并删除现有知识库文档，并保存一份元数据备份。
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook

BASE = "http://47.103.32.230:8800"
XLSX = Path(r"D:\WeChat\xwechat_files\wxid_ers9qff4vf6g22_d77f\msg\file\2026-11\小学教材电子版官方入口索引_全国各版本.xlsx")
BACKUP_DIR = Path(r"E:\MSfuture\edu-harness\data\kb-backups")


def call(method: str, path: str, token: str = "", payload: dict | None = None):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(
        BASE + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json", **({"Authorization": "Bearer " + token} if token else {})},
    )
    last_error = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                body = response.read()
                return response.status, json.loads(body or b"{}")
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read() or b"{}")
        except (urllib.error.URLError, ConnectionResetError, TimeoutError) as error:
            last_error = error
            time.sleep(1.5 * (attempt + 1))
    raise SystemExit(f"请求失败 {method} {path}: {last_error}")


def login(account: str, password: str) -> str:
    status, data = call("POST", "/api/auth/login", payload={"account": account, "password": password})
    if status != 200:
        raise SystemExit(f"登录失败 {status}: {data}")
    return data["token"]


def read_rows():
    workbook = load_workbook(XLSX, data_only=True)
    sheets = workbook.sheetnames
    national = workbook["小学·全国各版本入口"]
    shanghai = workbook["上海本地教材版本"] if "上海本地教材版本" in sheets else None
    notes = workbook["使用说明与合规提示"] if "使用说明与合规提示" in sheets else None

    records = []
    for row in national.iter_rows(min_row=4, values_only=True):
        if not row or not row[0]:
            continue
        subject, stage, grade, publisher, url, note = [str(value).strip() if value is not None else "" for value in row[1:7]]
        title = f"教材电子版入口｜{subject}｜{publisher}｜{grade}".replace("｜｜", "｜")
        body = "\n".join([
            f"学科：{subject}",
            f"学制：{stage}",
            f"适用年级：{grade}",
            f"版本/出版社：{publisher}",
            f"官方电子版入口：{url}",
            f"备注：{note or '无'}",
            "说明：本条只登记官方入口与版本信息，不包含教材正文。",
        ])
        records.append({"title": title[:200], "body": body, "source": url, "row": dict(zip(["序号", "学科", "学制", "适用年级", "版本/出版社", "官方电子版入口", "备注"], row))})

    if shanghai is not None:
        for row in shanghai.iter_rows(min_row=4, values_only=True):
            if not row or not row[0]:
                continue
            stage, version, note, url = [str(value).strip() if value is not None else "" for value in row[:4]]
            title = f"教材电子版入口｜上海｜{stage}".replace("｜｜", "｜")
            body = "\n".join([
                f"学段：{stage}",
                f"上海常用版本：{version}",
                f"说明：{note or '无'}",
                f"官方电子版入口：{url}",
                "说明：本条只登记官方入口与版本信息，不包含教材正文。",
            ])
            records.append({"title": title[:200], "body": body, "source": url, "row": dict(zip(["学段", "上海常用版本", "说明", "官方电子版入口"], row))})

    if notes is not None:
        lines = []
        for row in notes.iter_rows(values_only=True):
            values = [str(value).strip() for value in row if value is not None and str(value).strip()]
            if values:
                lines.append(" ".join(values))
        if lines:
            records.append({"title": "小学教材电子版官方入口索引·使用说明与合规提示", "body": "\n".join(lines)[:20000], "source": "索引使用说明", "row": {}})
    return records


def _import_credentials() -> tuple[str, str]:
    account = os.environ.get("EDU_IMPORT_ADMIN_ACCOUNT", "").strip()
    password = os.environ.get("EDU_IMPORT_ADMIN_PASSWORD", "")
    if not account or not password:
        raise SystemExit(
            "缺少管理员凭据：请通过环境变量 EDU_IMPORT_ADMIN_ACCOUNT 与 "
            "EDU_IMPORT_ADMIN_PASSWORD 提供（不再接受硬编码口令）。"
        )
    return account, password


def main() -> None:
    admin = login(*_import_credentials())
    status, listing = call("GET", "/api/kb/documents?limit=500", admin)
    if status != 200:
        raise SystemExit(f"读取知识库失败 {status}: {listing}")
    existing = listing.get("items", [])
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    backup = BACKUP_DIR / f"kb-before-textbook-index-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
    backup.write_text(json.dumps(existing, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"现有文档 {len(existing)} 条，已备份到 {backup}")

    deleted = 0
    for item in existing:
        code, _ = call("DELETE", f"/api/kb/documents/{item['id']}", admin)
        if code in (200, 204):
            deleted += 1
        time.sleep(0.05)
    print(f"已删除 {deleted}/{len(existing)} 条")

    records = read_rows()
    imported = 0
    failed = 0
    for record in records:
        payload = {
            "corpus": "public",
            "zone": "public",
            "title": record["title"],
            "body": record["body"],
            "source": record["source"],
            "license": "open",
            "content_type": "material",
            "status": "active",
            "review_status": "approved",
        }
        code, data = call("POST", "/api/kb/documents", admin, payload)
        if code == 200:
            imported += 1
        else:
            failed += 1
            print("失败", record["title"], code, str(data)[:200])
        if (imported + failed) % 20 == 0:
            print(f"进度 {imported + failed}/{len(records)}")
        time.sleep(0.05)
    print(f"导入完成：成功 {imported}，失败 {failed}，总记录 {len(records)}")


if __name__ == "__main__":
    sys.exit(main())
