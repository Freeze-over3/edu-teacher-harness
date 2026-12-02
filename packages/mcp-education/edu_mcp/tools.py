"""工具定义与调用。

工具描述是写给模型看的：说清“什么时候用它、参数是什么、返回什么”，
不出现 UI、传输或实现词汇。返回统一是 JSON 文本，模型不需要理解 envelope。
"""

from __future__ import annotations

import base64
import hashlib
import json

from .client import CloudClient, CloudError

MAX_TEXT = 20_000

TOOLS: list[dict] = [
    {
        "name": "edu_whoami",
        "description": "返回当前登录教师与所属学校，用于确认身份与租户。",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "edu_lesson_plan_spec",
        "description": "返回课程包的结构规范：允许的内容块类型、字段、最小值与校验规则。写课程包前先调用它。",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "edu_list_lesson_plans",
        "description": "列出当前教师已提交的课程包（最新版本在前），返回资产 id、标题与版本号。",
        "inputSchema": {
            "type": "object",
            "properties": {"limit": {"type": "integer", "minimum": 1, "maximum": 200, "default": 20}},
            "additionalProperties": False,
        },
    },
    {
        "name": "edu_get_lesson_plan",
        "description": "按资产 id 读取课程包，可指定历史版本。返回规范化后的文档、校验提示与完整度。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "asset_id": {"type": "string", "description": "课程包资产 id"},
                "version": {"type": "integer", "minimum": 1, "description": "版本号；省略读取最新版"},
            },
            "required": ["asset_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "edu_save_lesson_plan",
        "description": "提交一份新的课程包。文档会被规范化并校验，未通过必填项或最小块要求时返回错误原因。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "document": {"type": "object", "description": "课程包文档：{meta:{...}, blocks:[...]}"},
                "title": {"type": "string", "description": "自定义标题；省略时由年级/学科/课题拼出"},
            },
            "required": ["document"],
            "additionalProperties": False,
        },
    },
    {
        "name": "edu_add_lesson_plan_version",
        "description": "在已有课程包上提交新版本，旧版本保持不变。用于按教研意见修订。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "asset_id": {"type": "string", "description": "课程包资产 id"},
                "document": {"type": "object", "description": "修订后的完整课程包文档"},
                "note": {"type": "string", "description": "本次修订说明"},
            },
            "required": ["asset_id", "document"],
            "additionalProperties": False,
        },
    },
    {
        "name": "edu_confirm_lesson_plan",
        "description": "确认课程包的当前版本：服务端校验三项人工强审是否齐备，记录确认留痕并关闭对应待办。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "asset_id": {"type": "string", "description": "课程包资产 id"},
                "manual_checks": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "已核对的人工项，取值如 objective_match / answer_correct / activity_feasible",
                },
                "auto_checks": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "key": {"type": "string"},
                            "label": {"type": "string"},
                            "ok": {"type": "boolean"},
                        },
                        "required": ["key", "ok"],
                    },
                    "description": "机器可判的校验结果；任何一项 ok=false 都会拒绝确认",
                },
                "note": {"type": "string", "description": "确认说明"},
            },
            "required": ["asset_id", "manual_checks"],
            "additionalProperties": False,
        },
    },
    {
        "name": "edu_list_classes",
        "description": "列出本校班级，并标注当前教师在这些班的任课数与课表格数。",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "edu_create_class",
        "description": "在本校登记一个班级。名称会归一化判重（「五（2）班」与「五(2)班」视为同一班）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "班级名称，如「五（2）班」"},
                "grade": {"type": "string", "description": "年级"},
                "student_count": {"type": "integer", "minimum": 0, "maximum": 200},
                "head_teacher": {"type": "string", "description": "班主任姓名"},
            },
            "required": ["name"],
            "additionalProperties": False,
        },
    },
    {
        "name": "edu_my_week",
        "description": "返回当前教师未来几天的课表（跳过周末），用于排课与备课安排。",
        "inputSchema": {
            "type": "object",
            "properties": {"days": {"type": "integer", "minimum": 1, "maximum": 10, "default": 3}},
            "additionalProperties": False,
        },
    },
    {
        "name": "edu_list_todos",
        "description": "列出当前教师的待办（按截止时间排序，默认不含积压与已完成）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "minimum": 1, "maximum": 100, "default": 20},
                "include_backlog": {"type": "boolean", "default": False},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "edu_complete_todo",
        "description": "把一条待办标记为完成。",
        "inputSchema": {
            "type": "object",
            "properties": {"todo_id": {"type": "string", "description": "待办 id"}},
            "required": ["todo_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "edu_list_homework",
        "description": "列出当前教师的作业（含样本口径与讲评状态）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "status": {"type": "string", "description": "可选：draft / reviewing / done"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 200, "default": 20},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "edu_create_homework",
        "description": "登记一次作业。sample_total 是全班份数，sample_count 是实际翻看的份数，两者都会进入讲评稿的样本标注。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "作业标题，如「第三单元练习」"},
                "subject": {"type": "string", "description": "学科"},
                "class_id": {"type": "string", "description": "班级 id；省略表示不关联班级"},
                "sample_total": {"type": "integer", "minimum": 0, "description": "全班份数"},
                "sample_count": {"type": "integer", "minimum": 0, "description": "实际翻看的份数"},
            },
            "required": ["title", "sample_total", "sample_count"],
            "additionalProperties": False,
        },
    },
    {
        "name": "edu_record_error",
        "description": "登记一条共性错因：某题有多少份错在同一类原因上。只记聚合，不记任何个体成绩。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "assignment_id": {"type": "string"},
                "no": {"type": "string", "description": "题号，如「3」「3(2)」"},
                "knowledge_point": {"type": "string", "description": "涉及的知识点"},
                "error_type": {"type": "string", "description": "错因类型，如概念混淆 / 漏写单位"},
                "count": {"type": "integer", "minimum": 0, "description": "有此错因的份数"},
                "note": {"type": "string", "description": "教师补充说明"},
            },
            "required": ["assignment_id", "no", "knowledge_point", "error_type", "count"],
            "additionalProperties": False,
        },
    },
    {
        "name": "edu_generate_review",
        "description": "按共性错因生成讲评稿草稿：按错误份数排序，补练建议按知识点归并。不生成题目。",
        "inputSchema": {
            "type": "object",
            "properties": {"assignment_id": {"type": "string"}},
            "required": ["assignment_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "edu_confirm_review",
        "description": "确认讲评稿：需要核对错因记录与补练难度两项，确认后作业标记完成并关闭待办。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "assignment_id": {"type": "string"},
                "manual_checks": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "已核对的项：error_cause_accurate / practice_fit",
                },
                "note": {"type": "string"},
            },
            "required": ["assignment_id", "manual_checks"],
            "additionalProperties": False,
        },
    },
    {
        "name": "edu_list_students",
        "description": "列出指定班级里当前教师记录的学生（只含姓名、学号、座位号）。",
        "inputSchema": {
            "type": "object",
            "properties": {"class_id": {"type": "string", "description": "班级 id"}},
            "required": ["class_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "edu_add_student",
        "description": "在班级里登记一名学生。只接受班级、姓名、学号、座位号；不要传联系方式、成绩、标签或排名。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "class_id": {"type": "string"},
                "name": {"type": "string"},
                "student_no": {"type": "string"},
                "seat_no": {"type": "string"},
            },
            "required": ["class_id", "name"],
            "additionalProperties": False,
        },
    },
    {
        "name": "edu_add_observation",
        "description": "记录一条学生观察。kind 取 observation / communication / evidence；写具体事实，不要写等级评价或排名。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "student_id": {"type": "string"},
                "kind": {"type": "string", "enum": ["observation", "communication", "evidence"]},
                "detail": {"type": "string", "description": "具体发生了什么，不写标签"},
                "title": {"type": "string"},
                "occurred_on": {"type": "string", "description": "发生日期，可省略"},
            },
            "required": ["student_id", "kind", "detail"],
            "additionalProperties": False,
        },
    },
    {
        "name": "edu_create_followup_card",
        "description": "建立跟进卡：观察、证据、下一步三段都要写，缺一段会被拒绝；证据必须是具体事实。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "student_id": {"type": "string"},
                "observe": {"type": "string"},
                "evidence": {"type": "string"},
                "next_step": {"type": "string"},
                "due_on": {"type": "string"},
            },
            "required": ["student_id", "observe", "evidence", "next_step"],
            "additionalProperties": False,
        },
    },
    {
        "name": "edu_review_followup_card",
        "description": "推进跟进卡状态：watching → acted → closed，每次都要写复查结论。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "card_id": {"type": "string"},
                "state": {"type": "string", "enum": ["acted", "closed"]},
                "note": {"type": "string", "description": "这次复查看到了什么"},
                "next_due_on": {"type": "string"},
            },
            "required": ["card_id", "state", "note"],
            "additionalProperties": False,
        },
    },
    {
        "name": "edu_search_knowledge",
        "description": "检索学校共享资料与自己上传的资料，用于备课引用。返回标题、片段与来源（shared/own）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "检索词，至少 2 个字"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 20, "default": 8},
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    },
    {
        "name": "edu_list_shared_resources",
        "description": "列出学校共享的只读资源（制度、模板、公开材料）。教师不能修改这些资源。",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "edu_read_shared_resource",
        "description": "读取一项学校共享资源的文本内容；资源是文件且非文本时返回说明而不是乱码。",
        "inputSchema": {
            "type": "object",
            "properties": {"resource_id": {"type": "string", "description": "共享资源 id"}},
            "required": ["resource_id"],
            "additionalProperties": False,
        },
    },
]


def call_tool(name: str, arguments: dict, client: CloudClient) -> str:
    handler = _HANDLERS.get(name)
    if handler is None:
        raise CloudError(0, "unknown_tool", f"没有名为 {name} 的工具")
    result = handler(arguments or {}, client)
    return _encode(result)


def _whoami(_args: dict, client: CloudClient) -> dict:
    return client.get("/api/auth/me")


def _spec(_args: dict, client: CloudClient) -> dict:
    return client.get("/api/lesson-plans/spec")


def _list_plans(args: dict, client: CloudClient) -> dict:
    return client.get("/api/lesson-plans", {"limit": args.get("limit", 20)})


def _get_plan(args: dict, client: CloudClient) -> dict:
    asset_id = _required(args, "asset_id")
    return client.get(f"/api/lesson-plans/{asset_id}", {"version": args.get("version")})


def _save_plan(args: dict, client: CloudClient) -> dict:
    document = args.get("document")
    if not isinstance(document, dict):
        raise CloudError(0, "invalid_arguments", "document 必须是对象")
    return client.post(
        "/api/lesson-plans",
        {"document": document, "title": args.get("title"), "idempotency_key": _idempotency_key(document)},
    )


def _add_version(args: dict, client: CloudClient) -> dict:
    asset_id = _required(args, "asset_id")
    document = args.get("document")
    if not isinstance(document, dict):
        raise CloudError(0, "invalid_arguments", "document 必须是对象")
    return client.post(
        f"/api/lesson-plans/{asset_id}/versions",
        {"document": document, "note": args.get("note", ""), "idempotency_key": _idempotency_key(document)},
    )


def _list_students(args: dict, client: CloudClient) -> dict:
    class_id = _required(args, "class_id")
    return client.get(f"/api/class-edu/classes/{class_id}/students")


def _add_student(args: dict, client: CloudClient) -> dict:
    return client.post(
        "/api/class-edu/students",
        {
            "class_id": _required(args, "class_id"),
            "name": _required(args, "name"),
            "student_no": str(args.get("student_no") or ""),
            "seat_no": str(args.get("seat_no") or ""),
        },
    )


def _add_observation(args: dict, client: CloudClient) -> dict:
    student_id = _required(args, "student_id")
    return client.post(
        f"/api/class-edu/students/{student_id}/notes",
        {
            "kind": _required(args, "kind"),
            "detail": _required(args, "detail"),
            "title": str(args.get("title") or ""),
            "occurred_on": str(args.get("occurred_on") or ""),
        },
    )


def _create_card(args: dict, client: CloudClient) -> dict:
    student_id = _required(args, "student_id")
    return client.post(
        f"/api/class-edu/students/{student_id}/cards",
        {
            "observe": _required(args, "observe"),
            "evidence": _required(args, "evidence"),
            "next_step": _required(args, "next_step"),
            "due_on": str(args.get("due_on") or ""),
        },
    )


def _review_card(args: dict, client: CloudClient) -> dict:
    card_id = _required(args, "card_id")
    return client.post(
        f"/api/class-edu/cards/{card_id}/review",
        {
            "state": _required(args, "state"),
            "note": _required(args, "note"),
            "next_due_on": str(args.get("next_due_on") or ""),
        },
    )


def _search_knowledge(args: dict, client: CloudClient) -> dict:
    return client.get(
        "/api/knowledge/search",
        {"q": _required(args, "query"), "limit": args.get("limit", 8)},
    )


def _list_shared(_args: dict, client: CloudClient) -> dict:
    return client.get("/api/shared-resources")


def _confirm_plan(args: dict, client: CloudClient) -> dict:
    asset_id = _required(args, "asset_id")
    manual = args.get("manual_checks")
    if not isinstance(manual, list) or not all(isinstance(item, str) for item in manual):
        raise CloudError(0, "invalid_arguments", "manual_checks 必须是字符串数组")
    checks = {"manual": manual, "auto": args.get("auto_checks") or []}
    return client.post(
        f"/api/lesson-plans/{asset_id}/confirm",
        {"checks": checks, "note": str(args.get("note") or "")},
    )


def _list_classes(_args: dict, client: CloudClient) -> dict:
    return client.get("/api/org/classes")


def _create_class(args: dict, client: CloudClient) -> dict:
    return client.post(
        "/api/org/classes",
        {
            "name": _required(args, "name"),
            "grade": str(args.get("grade") or ""),
            "student_count": _as_int(args.get("student_count")),
            "head_teacher": str(args.get("head_teacher") or ""),
        },
    )


def _my_week(args: dict, client: CloudClient) -> dict:
    return client.get("/api/org/my-week", {"days": args.get("days", 3)})


def _list_todos(args: dict, client: CloudClient) -> dict:
    return client.get(
        "/api/workflow/todos",
        {
            "limit": args.get("limit", 20),
            "include_backlog": "true" if args.get("include_backlog") else "false",
        },
    )


def _complete_todo(args: dict, client: CloudClient) -> dict:
    todo_id = _required(args, "todo_id")
    return client.post(f"/api/workflow/todos/{todo_id}/complete", {})


def _list_homework(args: dict, client: CloudClient) -> dict:
    return client.get("/api/homework/assignments", {"status": args.get("status") or "", "limit": args.get("limit", 20)})


def _create_homework(args: dict, client: CloudClient) -> dict:
    sample_total = _as_int(args.get("sample_total"))
    sample_count = _as_int(args.get("sample_count"))
    if sample_count > sample_total:
        raise CloudError(0, "invalid_arguments", f"翻看了 {sample_count} 份，超过全班的 {sample_total} 份")
    return client.post(
        "/api/homework/assignments",
        {
            "title": _required(args, "title"),
            "subject": str(args.get("subject") or ""),
            "class_id": str(args.get("class_id") or ""),
            "sample_total": sample_total,
            "sample_count": sample_count,
        },
    )


def _record_error(args: dict, client: CloudClient) -> dict:
    assignment_id = _required(args, "assignment_id")
    return client.post(
        f"/api/homework/assignments/{assignment_id}/errors",
        {
            "no": _required(args, "no"),
            "knowledge_point": _required(args, "knowledge_point"),
            "error_type": str(args.get("error_type") or ""),
            "count": _as_int(args.get("count")),
            "note": str(args.get("note") or ""),
        },
    )


def _generate_review(args: dict, client: CloudClient) -> dict:
    assignment_id = _required(args, "assignment_id")
    return client.post(f"/api/homework/assignments/{assignment_id}/review", {})


def _confirm_review(args: dict, client: CloudClient) -> dict:
    assignment_id = _required(args, "assignment_id")
    manual = args.get("manual_checks")
    if not isinstance(manual, list) or not all(isinstance(item, str) for item in manual):
        raise CloudError(0, "invalid_arguments", "manual_checks 必须是字符串数组")
    return client.post(
        f"/api/homework/assignments/{assignment_id}/review/confirm",
        {"manual": manual, "note": str(args.get("note") or "")},
    )


def _read_shared(args: dict, client: CloudClient) -> dict:
    resource_id = _required(args, "resource_id")
    data = client.get_bytes(f"/api/shared-resources/{resource_id}/content")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return {
            "resource_id": resource_id,
            "binary": True,
            "size": len(data),
            "preview_base64": base64.b64encode(data[:512]).decode("ascii"),
            "note": "该共享资源不是文本文件，仅返回前 512 字节的 base64 预览。",
        }
    return {"resource_id": resource_id, "binary": False, "text": _truncate(text)}


_HANDLERS = {
    "edu_whoami": _whoami,
    "edu_lesson_plan_spec": _spec,
    "edu_list_lesson_plans": _list_plans,
    "edu_get_lesson_plan": _get_plan,
    "edu_save_lesson_plan": _save_plan,
    "edu_add_lesson_plan_version": _add_version,
    "edu_confirm_lesson_plan": _confirm_plan,
    "edu_list_classes": _list_classes,
    "edu_create_class": _create_class,
    "edu_my_week": _my_week,
    "edu_list_todos": _list_todos,
    "edu_complete_todo": _complete_todo,
    "edu_list_homework": _list_homework,
    "edu_create_homework": _create_homework,
    "edu_record_error": _record_error,
    "edu_generate_review": _generate_review,
    "edu_confirm_review": _confirm_review,
    "edu_list_students": _list_students,
    "edu_add_student": _add_student,
    "edu_add_observation": _add_observation,
    "edu_create_followup_card": _create_card,
    "edu_review_followup_card": _review_card,
    "edu_search_knowledge": _search_knowledge,
    "edu_list_shared_resources": _list_shared,
    "edu_read_shared_resource": _read_shared,
}


def _required(args: dict, key: str) -> str:
    value = args.get(key)
    if not isinstance(value, str) or not value.strip():
        raise CloudError(0, "invalid_arguments", f"缺少参数 {key}")
    return value.strip()


def _as_int(value, default: int = 0) -> int:
    if value is None or value == "":
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        raise CloudError(0, "invalid_arguments", "数值参数格式不正确") from None


def _idempotency_key(document: dict) -> str:
    """由课程包内容生成稳定幂等键：同一份内容重复提交去重，不同内容互不影响。"""
    canonical = json.dumps(document, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _encode(value) -> str:
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return _truncate(text)


def _truncate(text: str) -> str:
    if len(text) <= MAX_TEXT:
        return text
    return text[:MAX_TEXT] + f"\n…（已截断，原长 {len(text)} 字符）"


__all__ = ["TOOLS", "call_tool"]
