"""班级育人分析：基于本机记录做确定性的跟进与沟通建议。

不调用云端模型、不生成能力标签、不做排名；输出只引用已记录的事实。
"""

from __future__ import annotations

from datetime import date, datetime

from app.core.db import Database
from app.core.errors import NotFound
from app.domain.teaching import class_edu

CONCERN_TERMS = ("走神", "不交", "未交", "情绪", "冲突", "迟到", "沉默", "缺勤", "消极", "抗拒")
POSITIVE_TERMS = ("进步", "主动", "帮助", "认真", "坚持", "改善", "合作")
KIND_LABELS = {"observation": "观察", "communication": "沟通", "evidence": "证据"}


def _days_since(value: str) -> int | None:
    text = str(value or "").strip()[:10]
    if not text:
        return None
    try:
        return (date.today() - datetime.strptime(text, "%Y-%m-%d").date()).days
    except ValueError:
        return None


def _hits(texts: list[str], terms: tuple[str, ...]) -> list[str]:
    found: list[str] = []
    for term in terms:
        if any(term in text for text in texts):
            found.append(term)
    return found


def analyze(db: Database, student_id: str) -> dict:
    student = class_edu.get_student(db, student_id)
    notes = class_edu.list_notes(db, student_id)
    cards = class_edu.list_cards(db, student_id=student_id)
    today = date.today().isoformat()

    details = [str(item.get("detail") or "") for item in notes]
    titles = [str(item.get("title") or "") for item in notes]
    concerns = _hits(details + titles, CONCERN_TERMS)
    positives = _hits(details + titles, POSITIVE_TERMS)
    open_cards = [item for item in cards if item.get("state") != "closed"]
    overdue = [
        item for item in open_cards
        if item.get("due_on") and str(item["due_on"]) < today
    ]
    note_days = [_days_since(item.get("occurred_on") or item.get("created_at") or "") for item in notes]
    known_days = [item for item in note_days if item is not None]
    last_note_days = min(known_days) if known_days else None
    counts = {kind: sum(1 for item in notes if item.get("kind") == kind) for kind in KIND_LABELS}

    signals: list[str] = []
    if last_note_days is None:
        signals.append("还没有任何观察或沟通记录")
    elif last_note_days >= 14:
        signals.append(f"最近一条记录在 {last_note_days} 天前")
    if open_cards:
        signals.append(f"有 {len(open_cards)} 张未关闭的跟进卡")
    if overdue:
        signals.append(f"其中 {len(overdue)} 张已过复查日期")
    if concerns:
        signals.append("记录中出现值得关注的事实：" + "、".join(concerns))
    if positives:
        signals.append("记录中也有积极表现：" + "、".join(positives))
    if counts["evidence"] == 0 and notes:
        signals.append("还没有单独记录证据，跟进卡的可信度会偏弱")

    followups: list[dict] = []
    for card in open_cards[:3]:
        followups.append({
            "priority": "high" if card in overdue else "medium",
            "action": str(card.get("next_step") or "按跟进卡推进一次复查"),
            "reason": "跟进卡《" + str(card.get("observe") or "")[:40] + "》尚未闭环",
        })
    if counts["observation"] == 0:
        followups.append({"priority": "high", "action": "本周先做一次课堂观察并记录具体事实", "reason": "没有观察记录，分析缺少依据"})
    if counts["evidence"] == 0:
        followups.append({"priority": "medium", "action": "补一条可核对的事实证据（时间、场景、原话）", "reason": "跟进与沟通都需要事实支撑"})
    if last_note_days is not None and last_note_days >= 14:
        followups.append({"priority": "medium", "action": "安排一次简短沟通，了解近期状态", "reason": "记录间隔较长"})
    if not followups:
        followups.append({"priority": "low", "action": "保持常规观察，有变化再记录", "reason": "目前记录连续、卡片已闭环"})

    communication_needed = bool(concerns or overdue or (last_note_days is not None and last_note_days >= 21))
    draft = ""
    if communication_needed:
        fact = "最近课堂上出现" + "、".join(concerns[:2]) if concerns else "近期状态需要多关注"
        draft = (
            f"家长您好，我是{student.get('class_name') or '班主任'}老师。"
            f"想和您同步一下{student['name']}最近的情况：{fact}。"
            "我们会在学校先做观察和支持，也想听听您在家里的观察，方便时回复我，谢谢。"
        )
    communication = {
        "needed": communication_needed,
        "reason": "；".join(
            item for item in [
                "记录中出现需要家校配合的事实" if concerns else "",
                "跟进卡超期未闭环" if overdue else "",
                "较长时间没有记录" if last_note_days is not None and last_note_days >= 21 else "",
            ] if item
        ),
        "timing": "建议在两天内、放学后联系" if concerns else "建议本周内",
        "draft": draft,
        "boundary": "只描述观察到的事实，不贴标签、不比较、不承诺结果",
    }

    risk = "low"
    if overdue or len(concerns) >= 2:
        risk = "high"
    elif concerns or last_note_days is None or (last_note_days is not None and last_note_days >= 14):
        risk = "medium"

    return {
        "student_id": student_id,
        "student_name": str(student.get("name") or ""),
        "class_id": str(student.get("class_id") or ""),
        "risk": risk,
        "signals": signals,
        "counts": counts,
        "open_cards": len(open_cards),
        "overdue_cards": len(overdue),
        "last_note_days": last_note_days,
        "followups": followups,
        "communication": communication,
        "basis": "基于本机记录（" + "、".join(f"{KIND_LABELS[k]} {v}" for k, v in counts.items()) + "）",
        "local_only": True,
    }


__all__ = ["analyze"]
