"""家长沟通：按 parent-communication 技能调用学校模型网关生成话术。"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from pathlib import Path

from fastapi import Depends

from app.api.deps import get_db, get_settings
from app.core.config import Settings
from app.core.db import Database
from app.core.errors import AppError, BadRequest
from app.domain.teaching import class_edu, six_dimension


def _skill_text() -> str:
    skill = Path(__file__).resolve().parents[5] / "packages" / "composition" / "skills" / "parent-communication" / "SKILL.md"
    try:
        return skill.read_text(encoding="utf-8")[:8000]
    except OSError:
        raise AppError(500, "skill_missing", "家长沟通技能未安装")


def draft(db: Database, settings: Settings, student_id: str, prompt: str = "") -> dict:
    student = class_edu.get_student(db, student_id)
    class_id = str(student["class_id"])
    report = six_dimension.report(db, class_id, student_id)
    weakest = report.get("weakest") or {}
    dimensions = [item["name"] for item in report.get("dimensions", []) if item["value"] is not None]
    context = (
        f"学生：{student.get('name') or '学生'}\n"
        f"班级：{student.get('class_name') or ''}\n"
        f"教师补充方向：{prompt.strip() or '无'}\n"
        f"可用的六维观察：{'、'.join(dimensions) or '数据还在积累'}\n"
        f"当前更需关注：{weakest.get('name') or '学习习惯'}\n"
        "注意：上述六维只用于你内部判断，绝对不能在话术里出现分数、等级、排名。"
    )
    name = str(student.get("name") or "孩子")
    instruction = (
        "\n只输出最终家长话术，从「" + name + "家长您好：」开始；"
        "不要任何解释、标题、Markdown 或“以下是”之类的前置提示。"
        "必须完整写出模板中的 4 条内容和结尾「如有疑问，欢迎随时联系我。」，不要截断。"
    )
    body = json.dumps({
        "max_tokens": 2400,
        "stream": False,
        "system": _skill_text(),
        "messages": [{"role": "user", "content": context + instruction}],
    }, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        (settings.center_url or "").rstrip("/") + "/api/llm/v1/messages",
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "x-api-key": settings.token or "",
            "anthropic-version": "2023-06-01",
            "x-edu-data-class": "private",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            payload = json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")
        raise AppError(502, "llm_failed", "模型生成失败：" + detail[:200]) from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise AppError(502, "llm_unreachable", f"模型网关不可达：{type(exc).__name__}") from exc
    blocks = payload.get("content") or []
    text = "".join(str(block.get("text") or "") for block in blocks if isinstance(block, dict)).strip()
    text = re.sub(r"(?m)^#{1,6}\s*", "", text)
    text = text.replace("**", "").replace("__", "").replace("`", "").replace("```", "")
    lines = text.splitlines()
    start = next((index for index, line in enumerate(lines) if "家长您好" in line), 0)
    text = "\n".join(lines[start:]).strip()
    if text and "家长您好" not in text:
        text = name + "家长您好：\n" + text
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if not text:
        raise BadRequest("模型没有返回话术", code="empty_draft")
    if payload.get("stop_reason") == "max_tokens" and "如有疑问" not in text:
        raise AppError(502, "draft_truncated", "模型输出被截断，请重试")
    if "老师" in text and "家庭" in text and "如有疑问" not in text:
        text += "\n如有疑问，欢迎随时联系我。"
    if "家庭" not in text or "老师" not in text:
        raise AppError(502, "draft_incomplete", "模型生成不完整，请重试")
    return {"draft": text, "student_id": student_id, "model": payload.get("model") or ""}
