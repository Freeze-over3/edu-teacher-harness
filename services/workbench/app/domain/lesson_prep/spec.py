"""课程包的块模型、规范化与校验。

从既有教师端项目迁移，保留三条设计判断（它们决定模型产出的可用性）：

1. **块类型是闭集**：只有 8 种，模型不能自创类型，否则渲染与导出都不认识；
2. **字段是白名单**：白名单外的键在规范化时丢弃，不留“来历不明的字段”；
3. **校验文案与规则写在一起**：失败时直接把这句话给教师看。

本模块是纯函数，不碰数据库、不调模型。
"""

from __future__ import annotations

from typing import Any

BLOCK_FIELDS: dict[str, tuple[str, ...]] = {
    "objective": ("text",),
    "activity": ("name", "duration_min", "teacher_prompt", "student_task", "figure"),
    "example": ("stem", "answer", "explanation", "knowledge_points", "tier", "figure"),
    "practice": ("stem", "answer", "explanation", "knowledge_points", "tier", "count", "figure"),
    "material": ("resource_ref", "license_status", "offline_available"),
    "check": ("method", "criteria"),
    "fallback": ("scenario", "description"),
    "note": ("kind", "text"),
}

BLOCK_LABELS: dict[str, str] = {
    "objective": "教学目标",
    "activity": "活动",
    "example": "例题",
    "practice": "练习",
    "material": "素材",
    "check": "检查",
    "fallback": "离线方案",
    "note": "备注",
}

NOTE_KINDS = {"prior", "tip", "board"}
FIGURE_KINDS = {"grid", "compare", "flow"}
LICENSE_STATUSES = {"cleared", "unknown", "restricted"}

META_FIELDS = (
    "grade",
    "subject",
    "lesson_title",
    "duration_total",
)

MINIMUM = {"objective": 1, "activity": 1, "check": 1}


def normalize_block(raw: Any) -> dict | None:
    """按白名单清洗一个块；类型不认识则丢弃。"""
    if not isinstance(raw, dict):
        return None
    block_type = _text(raw.get("type")).lower()
    fields = BLOCK_FIELDS.get(block_type)
    if fields is None:
        return None
    block: dict[str, Any] = {"type": block_type}
    for field in fields:
        value = raw.get(field)
        if field == "figure":
            value = clean_figure(value)
        elif field in {"duration_min", "count"}:
            value = _int(value)
        elif field == "knowledge_points":
            value = _text_list(value)
        elif field == "offline_available":
            value = bool(value)
        else:
            value = _text(value)
        if value in (None, "", [], False) and field not in {"offline_available"}:
            continue
        block[field] = value
    return block


def clean_figure(value: Any) -> dict | None:
    """图示参数非法就返回 None——页面退化成纯文字，而不是让导出失败。"""
    if not isinstance(value, dict):
        return None
    kind = _text(value.get("kind")).lower()
    if kind not in FIGURE_KINDS:
        return None
    if kind == "grid":
        rows, cols = _int(value.get("rows")) or 0, _int(value.get("cols")) or 0
        if not (1 < rows <= 12 and 1 < cols <= 14):
            return None
        return {"kind": "grid", "rows": rows, "cols": cols}
    if kind == "compare":
        left, right = _text(value.get("left"), 40), _text(value.get("right"), 40)
        if not left or not right:
            return None
        return {"kind": "compare", "left": left, "right": right}
    steps = _text_list(value.get("steps"))[:8]
    if not steps:
        return None
    return {"kind": "flow", "steps": steps}


def normalize_package(raw: Any) -> dict:
    """把任意输入收敛成课程包文档；缺字段补空，多余字段丢弃。"""
    source = raw if isinstance(raw, dict) else {}
    meta = source.get("meta") if isinstance(source.get("meta"), dict) else source
    document: dict[str, Any] = {
        "schema": "edu.lesson_plan/v1",
        "meta": {field: _value_for(field, meta.get(field)) for field in META_FIELDS},
        "blocks": [],
    }
    duration = _int(meta.get("duration_total"))
    if duration is not None:
        document["meta"]["duration_total"] = duration
    for option in ("unit", "lesson_no", "prior_knowledge", "accessibility", "textbook_version"):
        text = _text(meta.get(option), 500)
        if text:
            document["meta"][option] = text
    blocks = source.get("blocks")
    if isinstance(blocks, list):
        for item in blocks:
            block = normalize_block(item)
            if block is not None:
                document["blocks"].append(block)
    return document


def validate(document: dict) -> list[dict]:
    """返回问题清单；``level=error`` 阻止提交，``level=warn`` 只提示。"""
    issues: list[dict] = []
    meta = document.get("meta") or {}
    for field in ("grade", "subject", "lesson_title"):
        if not _text(meta.get(field)):
            issues.append({"level": "error", "code": "meta_missing", "message": f"缺少必填信息：{_label(field)}"})
    duration = _int(meta.get("duration_total"))
    if not duration or duration <= 0:
        issues.append({"level": "error", "code": "duration_missing", "message": "缺少课时总时长（分钟）"})

    blocks = document.get("blocks") or []
    if not blocks:
        issues.append({"level": "error", "code": "blocks_empty", "message": "课程包还没有任何内容块"})

    counts: dict[str, int] = {}
    for block in blocks:
        counts[str(block.get("type"))] = counts.get(str(block.get("type")), 0) + 1
    for block_type, minimum in MINIMUM.items():
        if counts.get(block_type, 0) < minimum:
            issues.append(
                {
                    "level": "error",
                    "code": "minimum_missing",
                    "message": f"至少需要 {minimum} 个「{BLOCK_LABELS[block_type]}」块",
                }
            )

    activity_total = sum(_int(block.get("duration_min")) or 0 for block in blocks if block.get("type") == "activity")
    if duration and activity_total and abs(activity_total - duration) > max(5, duration // 10):
        issues.append(
            {
                "level": "warn",
                "code": "duration_mismatch",
                "message": f"活动时长合计 {activity_total} 分钟，与课时总时长 {duration} 分钟不一致",
            }
        )

    for index, block in enumerate(blocks):
        if block.get("type") == "material":
            if not _text(block.get("license_status")):
                issues.append(
                    {
                        "level": "warn",
                        "code": "material_license_missing",
                        "message": f"第 {index + 1} 个素材块没有标注版权状态",
                    }
                )
            elif block["license_status"] not in LICENSE_STATUSES:
                issues.append(
                    {
                        "level": "error",
                        "code": "material_license_invalid",
                        "message": f"第 {index + 1} 个素材块的版权状态不在允许取值内",
                    }
                )
        if block.get("type") == "note" and block.get("kind") and block["kind"] not in NOTE_KINDS:
            issues.append(
                {
                    "level": "warn",
                    "code": "note_kind_invalid",
                    "message": f"第 {index + 1} 个备注块的类型不在允许取值内",
                }
            )
    return issues


def completeness(document: dict) -> float:
    """0~1 的完整度：最小集 + 建议块（例题/练习/离线方案）。"""
    blocks = document.get("blocks") or []
    counts = {str(block.get("type")): 1 for block in blocks}
    required = [*MINIMUM.keys()]
    suggested = ["example", "practice", "fallback"]
    hit = sum(1 for key in required if key in counts) + sum(1 for key in suggested if key in counts)
    return round(hit / (len(required) + len(suggested)), 2)


def spec_payload() -> dict:
    """给模型看的块清单与校验规则；MCP 工具直接返回这份内容。"""
    return {
        "schema": "edu.lesson_plan/v1",
        "meta_required": list(META_FIELDS),
        "blocks": {
            block_type: {
                "label": BLOCK_LABELS[block_type],
                "fields": list(fields),
            }
            for block_type, fields in BLOCK_FIELDS.items()
        },
        "minimum": {BLOCK_LABELS[key]: value for key, value in MINIMUM.items()},
        "figure_kinds": sorted(FIGURE_KINDS),
        "note_kinds": sorted(NOTE_KINDS),
        "license_statuses": sorted(LICENSE_STATUSES),
        "rules": [
            "只使用上面列出的块类型与字段，其他字段会被丢弃",
            "activity 的 duration_min 之和应接近 duration_total（±10%）",
            "material.license_status 必须从 license_statuses 中选一个",
            "例题与练习的 figure 只给参数（grid/compare/flow），不要给图片或坐标",
        ],
    }


def _value_for(field: str, raw: Any) -> Any:
    if field == "duration_total":
        return _int(raw)
    return _text(raw, 200)


def _label(field: str) -> str:
    return {
        "grade": "年级",
        "subject": "学科",
        "lesson_title": "课题",
        "duration_total": "课时总时长",
    }.get(field, field)


def _text(value: Any, limit: int = 2000) -> str:
    if value is None:
        return ""
    return str(value).strip()[:limit]


def _text_list(value: Any, limit: int = 12) -> list[str]:
    if not isinstance(value, list):
        return []
    return [text for text in (_text(item, 100) for item in value[:limit]) if text]


def _int(value: Any) -> int | None:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number


__all__ = [
    "BLOCK_FIELDS",
    "BLOCK_LABELS",
    "FIGURE_KINDS",
    "LICENSE_STATUSES",
    "MINIMUM",
    "NOTE_KINDS",
    "clean_figure",
    "completeness",
    "normalize_block",
    "normalize_package",
    "spec_payload",
    "validate",
]
