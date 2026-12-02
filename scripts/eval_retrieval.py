"""检索质量对比：同一组查询，在切换 embedding 前后各跑一次。"""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

DB = "/home/admin/edu-center/data/center.db"
CMD = "/home/admin/deeptutor-env/bin/deeptutor"
KB = "edu-public"


def queries() -> list[tuple[str, str]]:
    con = sqlite3.connect(DB)
    rows = con.execute(
        """SELECT id, title FROM kb_documents
            WHERE status = 'active' AND zone = 'public' AND title LIKE '%知识点%'
            ORDER BY title LIMIT 20"""
    ).fetchall()
    con.close()
    picked = []
    for doc_id, title in rows:
        # 标题形如 “数学·知识点 MATH-5-... 分数的意义”；取知识点文字作为查询
        text = str(title).split(" ", 1)[-1] if " " in str(title) else str(title)
        picked.append((text, doc_id))
    return picked


def search(query: str) -> list[dict]:
    env = dict(os.environ)
    env.setdefault("EMBED_KEY", "dummy")
    completed = subprocess.run(
        [CMD, "kb", "search", KB, query, "--format", "json"],
        capture_output=True,
        text=True,
        env=env,
        cwd="/home/admin",
    )
    raw = completed.stdout
    start = raw.find("{")
    if start < 0:
        return []
    return json.loads(raw[start:]).get("sources", []) or []


def main() -> None:
    cases = queries()
    hit1 = hit3 = 0
    rr = 0.0
    details = []
    for text, expected in cases:
        sources = search(text)
        ids = [Path(str(item.get("source", ""))).stem for item in sources[:3]]
        rank = ids.index(expected) + 1 if expected in ids else 0
        hit1 += 1 if rank == 1 else 0
        hit3 += 1 if rank else 0
        rr += (1.0 / rank) if rank else 0.0
        details.append({"query": text, "expected": expected, "top3": ids, "rank": rank})
    total = max(1, len(cases))
    result = {
        "queries": len(cases),
        "hit@1": round(hit1 / total, 3),
        "hit@3": round(hit3 / total, 3),
        "mrr": round(rr / total, 3),
    }
    Path(sys.argv[1] if len(sys.argv) > 1 else "/home/admin/eval.json").write_text(
        json.dumps({"metrics": result, "details": details}, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
