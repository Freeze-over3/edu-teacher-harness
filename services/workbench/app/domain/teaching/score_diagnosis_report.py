"""成绩诊断报告：按 score-diagnosis 技能的 Prompt A/B/C/D 章节结构成文。

数字全部来自 `score_statistics` 的确定性统计量；本模块只负责组织措辞与版式，
不重新计算、不补数。输出 ODT 后交给 DSH 自带 LibreOffice 转成 .docx。
"""

from __future__ import annotations

from app.domain.teaching.six_dimension_report import _h, _odt, _p, _table, _to_docx

REVIEW_LINE = "本报告为 AI 辅助分析初稿，须经教师复核确认后方可用于教学决策。"
LAYER_LABELS = (("excellent", "优"), ("good", "良"), ("middle", "中"), ("improving", "待提升"))
CONFIRM_ROWS = [["概念性", "知识点得分率低且同知识点题目普遍失分", "同意 / 修正 / 推翻"],
                ["程序性", "步骤类题目过程性失分、结果正确率低于过程", "同意 / 修正 / 推翻"],
                ["习惯性失误（审题漏看 / 计算失误 / 抄写错 / 漏单位）", "满分题以外的小额失分集中出现", "同意 / 修正 / 推翻"],
                ["时间不足", "末段题目整题未作答或接近零分", "同意 / 修正 / 推翻"]]


def _v(value, suffix: str = "", none_text: str = "未采集") -> str:
    if value is None:
        return none_text
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return f"{value}{suffix}"


def _rate_rows(knowledge: list[dict], limit: int = 8) -> list[list[str]]:
    rows = [["知识点", "得分率", "得分 / 满分"]]
    for item in knowledge[:limit]:
        rate = item.get("score_rate")
        rows.append([str(item.get("kp") or "未标注知识点"), _v(rate, "%"), f"{_v(item.get('score'))} / {_v(item.get('full'))}"])
    return rows


def _layer_text(layers: dict) -> str:
    total = sum(int(layers.get(key) or 0) for key, _ in LAYER_LABELS)
    if not total:
        return "分层数据未采集"
    parts = []
    for key, label in LAYER_LABELS:
        count = int(layers.get(key) or 0)
        parts.append(f"{label} {count} 人（{round(count / total * 100, 1)}%）")
    return "；".join(parts)


def _critical_table(critical: list[dict], label_of) -> list[list[str]]:
    rows = [["学生（脱敏）", "得分率", "距线", "下一步"]]
    for item in critical[:12]:
        kind = "及格线" if item.get("kind") == "pass" else "优秀线"
        rows.append([label_of(item.get("student_id")), _v(item.get("rate"), "%"), kind, "个别辅导 + 3–5 题同类复测"])
    if len(rows) == 1:
        rows.append(["无", "—", "—", "保持观察"])
    return rows


def _gap_text(value) -> str:
    if value is None:
        return "未采集"
    if value > 0:
        return f"高于班级平均 {value} 个百分点"
    if value < 0:
        return f"低于班级平均 {abs(value)} 个百分点"
    return "与班级平均持平"


# ---------------------------------------------------------------------------
# 模块一：大考 / 段考
# ---------------------------------------------------------------------------

def _exam_class_content(stats: dict, *, class_name: str, month: str, label_of) -> str:
    paper = stats.get("paper") or {}
    overview = stats.get("overview") or {}
    quality = stats.get("quality") or {}
    layers = stats.get("layers") or {}
    knowledge = stats.get("knowledge") or []
    critical = stats.get("critical") or []
    distribution = stats.get("distribution") or []
    weakest = next((k for k in knowledge if k.get("score_rate") is not None), None)
    strong = sorted([k for k in knowledge if k.get("score_rate") is not None], key=lambda item: -(item.get("score_rate") or 0))[:3]
    weak = [k for k in knowledge if k.get("score_rate") is not None and float(k.get("score_rate")) < 60]
    improving = int(layers.get("improving") or 0)
    std = overview.get("std")
    focus_count = len(critical)

    findings = []
    findings.append(f"全班 {_v(overview.get('student_count'), ' 人')}，均分得分率 {_v(overview.get('mean'), '%')}，及格率 {_v(overview.get('pass_rate'), '%')}，优秀率 {_v(overview.get('excellent_rate'), '%')}。"
                    "下一步：先用 10 分钟讲评最低得分率的知识点，再做同类变式。")
    if weakest:
        findings.append(f"最薄弱知识点「{weakest.get('kp')}」得分率 {_v(weakest.get('score_rate'), '%')}，低于班级平均 {_v(round(float(overview.get('mean') or 0) - float(weakest.get('score_rate') or 0), 1), ' 个百分点')}。"
                        "下一步：安排一次最小示范 + 5 题即时练。")
    if weak:
        findings.append(f"得分率低于 60% 的知识点共 {len(weak)} 个，集中在：" + "、".join(str(item.get("kp")) for item in weak[:4]) + "。下一步：按薄弱顺序排入本周作业。")
    findings.append(f"分层结构：{_layer_text(layers)}；需重点关注（距及格/优秀线 ±3 分）{focus_count} 人。"
                    "下一步：对需重点关注学生做一对一错题面批，不公开名单。")
    if std is not None:
        findings.append(f"得分率标准差 {_v(std)}，反映班内差异；分化越大越需要分层任务。下一步：为薄弱组准备基础题单，为优势组准备一道拓展题。")
    if len(findings) > 5:
        findings = findings[:5]

    parts = [
        _h("班级成绩诊断报告", 1),
        _p(REVIEW_LINE),
        _p(f"班级：{class_name or '—'}    试卷：{paper.get('name') or '—'}    考试日期：{paper.get('exam_on') or '—'}"),
        _h("一、核心发现", 2),
    ]
    for index, line in enumerate(findings, 1):
        parts.append(_p(f"{index}. {line}"))

    parts.append(_h("二、成绩总览", 2))
    parts.append(_table([
        ["指标", "数值"],
        ["参考人数", _v(overview.get("student_count"))],
        ["均分得分率", _v(overview.get("mean"), "%")],
        ["中位数", _v(overview.get("median"), "%")],
        ["最高 / 最低", f"{_v(overview.get('max'), '%')} / {_v(overview.get('min'), '%')}"],
        ["标准差", _v(overview.get("std"))],
        ["及格率", _v(overview.get("pass_rate"), "%")],
        ["优秀率", _v(overview.get("excellent_rate"), "%")],
        ["低分率", _v(overview.get("low_rate"), "%")],
    ]))

    parts.append(_h("三、分数段分布", 2))
    parts.append(_table([["得分率区间", "人数"]] + [[str(item.get("range")), str(item.get("count"))] for item in distribution]))
    if distribution:
        top = max(distribution, key=lambda item: int(item.get("count") or 0))
        parts.append(_p(f"人数最多的一段是 {top.get('range')}（{top.get('count')} 人）。下一步：把讲评重心放在该段学生的共性错题上。"))

    parts.append(_h("四、知识点诊断", 2))
    parts.append(_table(_rate_rows(knowledge, 12)))
    if weak:
        for item in weak[:4]:
            parts.append(_p(f"· 「{item.get('kp')}」得分率 {_v(item.get('score_rate'), '%')}：" + _gap_text(round(float(item.get("score_rate")) - float(overview.get("mean") or 0), 1)) + "。下一步：概念复述 + 同类变式 3–5 题。"))
    else:
        parts.append(_p("本次没有得分率低于 60% 的知识点。下一步：保持现有讲练节奏，增加综合题迁移。"))
    if strong:
        parts.append(_p("优势与可迁移点（对称栏）：" + "、".join(f"{item.get('kp')}（{_v(item.get('score_rate'), '%')}）" for item in strong) + "。"
                        "下一步：把这些知识点的方法作为讲评的起点，用它们带动薄弱知识点的迁移。"))

    parts.append(_h("五、学生分层与需重点关注", 2))
    parts.append(_p(_layer_text(layers) + "。"))
    parts.append(_table(_critical_table(critical, label_of)))
    parts.append(_p("需重点关注名单只给学号脱敏信息与距线类别，供教师内部使用，不得公开张贴或进入家长/学生通道。"))

    parts.append(_h("六、试卷质量简评", 2))
    parts.append(_table([
        ["指标", "数值", "阅读方式"],
        ["难度系数 P", _v(quality.get("difficulty_P")), "0.5–0.7 为常规；过高或过低都要看区分度"],
        ["区分度 D", _v(quality.get("discrimination_D")), "≥0.3 区分良好；<0.2 需检查题目指向"],
        ["信度 α", _v(quality.get("reliability_alpha")), "≥0.7 可作单次诊断依据；否则只作参考"],
    ]))

    parts.append(_h("七、与年级 / 历次对比", 2))
    rank_distribution = stats.get("rank_distribution")
    if rank_distribution:
        bands = rank_distribution.get("bands") or {}
        parts.append(_p(f"年级人数 {rank_distribution.get('grade_count')}，已采集排名 {rank_distribution.get('ranked_students')} 人；"
                        f"年级前 25% {bands.get('top25', 0)} 人、25%–75% {bands.get('mid50', 0)} 人、后 25% {bands.get('low25', 0)} 人。"))
    else:
        parts.append(_p("无年级常模：本次未采集年级排名分布，结论仅作校内参考。"))
    trend = [item for item in (stats.get("trend") or []) if item.get("class_mean_rate") is not None]
    if len(trend) >= 2:
        first, last = trend[0], trend[-1]
        delta = round(float(last.get("class_mean_rate") or 0) - float(first.get("class_mean_rate") or 0), 1)
        direction = "上升" if delta > 0 else ("下降" if delta < 0 else "持平")
        parts.append(_p(f"历次考试班级均分得分率：{first.get('exam_name')} {_v(first.get('class_mean_rate'), '%')} → {last.get('exam_name')} {_v(last.get('class_mean_rate'), '%')}，"
                        f"{direction} {abs(delta)} 个百分点（n={len(trend)}，基本稳定）。下一步：对照两次试卷的共性薄弱知识点调整教学。"))
    else:
        parts.append(_p("只有 1 次可用考试数据，单次数据不出趋势定论（待观察）。"))

    parts.append(_h("八、给老师的三条教学调整建议", 2))
    suggestions = []
    if weakest:
        suggestions.append(f"围绕「{weakest.get('kp')}」做一次 15 分钟微专题：示范 1 题 → 变式 3 题 → 当堂订正，目标把得分率从 {_v(weakest.get('score_rate'), '%')} 提到 70% 以上。")
    if improving:
        suggestions.append(f"为待提升的 {improving} 人准备基础题单（只含本节课核心步骤），作业量控制在 5–8 题，2 周内复测。")
    if focus_count:
        suggestions.append(f"对需重点关注的 {focus_count} 人做错题面批，每人记录 1 条可改变的原因（方法 / 习惯 / 时间），下次考试前回看。")
    if len(suggestions) < 3:
        suggestions.append("把优势知识点的解题方法写成一张方法卡，贴在讲评区，用于带动薄弱知识点迁移。")
    for index, line in enumerate(suggestions[:3], 1):
        parts.append(_p(f"{index}. {line}"))

    parts.append(_p("（本报告数字来自本机统计层；归因与结论为疑似判断，教师可在班级育人页逐条确认。）"))
    return "".join(parts)


def build_exam_class(stats: dict, *, class_name: str, month: str, label_of) -> tuple[bytes, str]:
    body = _exam_class_content(stats, class_name=class_name, month=month, label_of=label_of)
    payload = _to_docx(_odt({}, student_name="", class_name=class_name, month=month, body_content=body))
    filename = "班级成绩诊断报告_{0}_{1}.docx".format(class_name or "班级", (month or "").replace("-", ""))
    return payload, filename


def _exam_student_content(stats: dict, *, label: str, month: str) -> str:
    paper = stats.get("paper") or {}
    position = stats.get("position") or {}
    knowledge = stats.get("knowledge") or []
    misses = stats.get("misses") or []
    trend = [item for item in (stats.get("trend") or []) if item.get("rate") is not None]
    strong = [item for item in knowledge if item.get("gap") is not None and float(item.get("gap")) > 0]
    weak = [item for item in knowledge if item.get("self_rate") is not None and float(item.get("self_rate")) < 60]

    parts = [
        _h("个体成绩诊断报告", 1),
        _p(REVIEW_LINE),
        _p(f"学生：该学生（学号 {label}）    试卷：{paper.get('name') or '—'}    考试日期：{paper.get('exam_on') or '—'}"),
        _h("一、个人定位", 2),
        _table([
            ["指标", "数值"],
            ["总分", f"{_v(position.get('total_score'))} / {_v(position.get('full_score'))}"],
            ["得分率", _v(position.get("score_rate"), "%")],
            ["班级排名", _v(position.get("class_rank"), none_text="未采集（教师端）")],
            ["年级排名", _v(position.get("grade_rank"), none_text="无年级常模")],
            ["与班级平均", _gap_text(round(float(position.get("score_rate") or 0) - float(position.get("class_mean_rate") or 0), 1) if position.get("score_rate") is not None and position.get("class_mean_rate") is not None else None)],
        ]),
        _h("二、知识点强弱（文字版雷达）", 2),
    ]
    if knowledge:
        parts.append(_table([["知识点", "本人得分率", "班级得分率", "差值"]] + [
            [str(item.get("kp")), _v(item.get("self_rate"), "%"), _v(item.get("class_rate"), "%"), _v(item.get("gap"))]
            for item in knowledge[:12]
        ]))
    else:
        parts.append(_p("该学生逐题得分明细未采集，无法判定知识点强弱。"))
    if strong:
        parts.append(_p("强项与可迁移点：" + "、".join(f"{item.get('kp')}（高 {_v(item.get('gap'))} 个百分点）" for item in strong[:3]) +
                        "。下一步：把这里的解题步骤写成方法卡，迁移到薄弱知识点。"))
    if weak:
        parts.append(_p("薄弱点：" + "、".join(f"{item.get('kp')}（{_v(item.get('self_rate'), '%')}）" for item in weak[:3]) +
                        "。下一步：先补概念复述，再做 3 道同类题。"))
    if not strong and not weak:
        parts.append(_p("当前没有可对比的强弱差异。下一步：保持观察，积累下一次作答记录。"))

    parts.append(_h("三、进退趋势", 2))
    if len(trend) >= 2:
        first, last = trend[0], trend[-1]
        delta = round(float(last.get("rate") or 0) - float(first.get("rate") or 0), 1)
        direction = "上升" if delta > 0 else ("下降" if delta < 0 else "持平")
        parts.append(_p(f"历次得分率：{first.get('exam_name')} {_v(first.get('rate'), '%')} → {last.get('exam_name')} {_v(last.get('rate'), '%')}，{direction} {abs(delta)} 个百分点"
                        f"（n={len(trend)}，{'基本稳定' if len(trend) > 5 else '低置信，继续观察'}）。"))
    else:
        parts.append(_p("只有 1 次考试数据，单次数据不出趋势定论（待观察）。"))

    parts.append(_h("四、失分归因", 2))
    if misses:
        parts.append(_table([["题号", "得分 / 满分", "失分", "知识点"]] + [
            [str(item.get("question_no")), f"{_v(item.get('score'))} / {_v(item.get('full_score'))}", _v(item.get("loss")), "、".join(item.get("kp_ids") or []) or "未标注"]
            for item in misses[:8]
        ]))
    else:
        parts.append(_p("本次没有失分题，或逐题得分明细未采集。"))
    parts.append(_p("错因判断（均为疑似，需教师确认）："))
    parts.append(_table([["疑似错因", "判断依据", "教师确认"]] + CONFIRM_ROWS))

    parts.append(_h("五、个性化建议", 2))
    advice = []
    if weak:
        target = min(70.0, round(float(weak[0].get("self_rate") or 0) + 12, 1))
        advice.append(f"最近发展区目标：把「{weak[0].get('kp')}」的得分率从 {_v(weak[0].get('self_rate'), '%')} 提到 {target}%；动作：每天 3 题同类变式 + 当天订正，预期 2 周见效。")
    if misses:
        advice.append(f"失分最多的第 {misses[0].get('question_no')} 题（失 {_v(misses[0].get('loss'))} 分）：重做 2 遍并口述思路，确认是步骤问题还是审题问题。")
    if len(trend) >= 2 and float(trend[-1].get("rate") or 0) < float(trend[0].get("rate") or 0):
        advice.append("近期走势回落：先把作业量减到每天 20 分钟内，优先保证完成与订正，再逐步加量。")
    if len(advice) < 2:
        advice.append("保持现有节奏，每周挑 1 个优势知识点做迁移练习，巩固可迁移的方法。")
    for index, line in enumerate(advice[:3], 1):
        parts.append(_p(f"{index}. {line}"))

    parts.append(_p("（学生姓名不出现在报告中；排名仅教师端可见，不进入家长/学生通道。）"))
    return "".join(parts)


def build_exam_student(stats: dict, *, label: str, month: str) -> tuple[bytes, str]:
    body = _exam_student_content(stats, label=label, month=month)
    payload = _to_docx(_odt({}, student_name="", class_name="", month=month, body_content=body))
    filename = "个体成绩诊断报告_{0}_{1}.docx".format(label or "学生", (month or "").replace("-", ""))
    return payload, filename


# ---------------------------------------------------------------------------
# 模块二：平时作业
# ---------------------------------------------------------------------------

def _homework_class_content(stats: dict, *, class_name: str, month: str, subject: str) -> str:
    submission = stats.get("submission") or {}
    accuracy = stats.get("accuracy") or {}
    knowledge = stats.get("knowledge") or []
    grades = stats.get("grades") or {}
    weak = [item for item in knowledge if item.get("score_rate") is not None and float(item.get("score_rate")) < 80]
    strong = sorted([item for item in knowledge if item.get("score_rate") is not None], key=lambda item: -(item.get("score_rate") or 0))[:3]
    total_grades = sum(int(grades.get(key) or 0) for key in ("A", "B", "C", "D"))

    parts = [
        _h("班级作业诊断报告", 1),
        _p(REVIEW_LINE),
        _p(f"班级：{class_name or '—'}    学科：{subject or '全部'}    周期：{month or '本期'}    作业套数：{_v(stats.get('set_count'))}"),
        _h("一、核心发现", 2),
    ]
    findings = [
        f"提交率 {_v(submission.get('submission_rate'), '%')}（已交 {_v(submission.get('submitted_students'), ' 人')} / {_v(submission.get('class_size'), ' 人')}），未交 {_v(submission.get('missed_students'), ' 人')}。下一步：对未交学生做一次面谈，确认是时间还是任务难度问题。",
        f"平均正确率 {_v(accuracy.get('mean'), '%')}，中位数 {_v(accuracy.get('median'), '%')}，标准差 {_v(accuracy.get('std'))}。下一步：按正确率把作业讲评分成基础组与拓展组。",
    ]
    if weak:
        findings.append("正确率偏低的知识点：" + "、".join(f"{item.get('kp')}（{_v(item.get('score_rate'), '%')}）" for item in weak[:3]) + "。下一步：每个知识点配 3 道变式做当堂订正。")
    findings.append(f"等级分布：A {grades.get('A', 0)} / B {grades.get('B', 0)} / C {grades.get('C', 0)} / D {grades.get('D', 0)}（共 {total_grades} 份）。下一步：D 档学生进入个别辅导清单。")
    for index, line in enumerate(findings[:5], 1):
        parts.append(_p(f"{index}. {line}"))

    parts.append(_h("二、提交情况", 2))
    parts.append(_table([["指标", "数值"],
                         ["应交", _v(submission.get("class_size"), " 人")],
                         ["已交", _v(submission.get("submitted_students"), " 人")],
                         ["提交率", _v(submission.get("submission_rate"), "%")],
                         ["迟交", _v(submission.get("late_count"), " 份")],
                         ["未交", _v(submission.get("missed_students"), " 人")]]))

    parts.append(_h("三、正确率分布", 2))
    parts.append(_table([["知识点", "正确率", "得分 / 满分"]] + [[str(item.get("kp")), _v(item.get("score_rate"), "%"), f"{_v(item.get('score'))} / {_v(item.get('full'))}"] for item in knowledge[:10]]))
    if weak:
        for item in weak[:3]:
            parts.append(_p(f"· 「{item.get('kp')}」正确率 {_v(item.get('score_rate'), '%')}。下一步：课堂补一个最小示范，再布置同类 3 题。"))
    else:
        parts.append(_p("没有正确率明显偏低的知识点。下一步：增加综合题，检查迁移。"))
    if strong:
        parts.append(_p("优势与保护因素：" + "、".join(f"{item.get('kp')}（{_v(item.get('score_rate'), '%')}）" for item in strong) + "；可作为讲评起点与正向反馈锚点。"))

    parts.append(_h("四、订正情况", 2))
    correction = submission.get("correction_rate")
    parts.append(_p("订正率 " + _v(correction, "%") + ("。" if correction is not None else "：该数据未采集。")));

    parts.append(_h("五、等级 / 评语分布", 2))
    parts.append(_table([["等级", "份数", "占比"]] + [[key, str(grades.get(key, 0)), (round(int(grades.get(key) or 0) / total_grades * 100, 1) if total_grades else "—")] for key in ("A", "B", "C", "D")]))

    parts.append(_h("六、给老师的三条教学调整建议", 2))
    advice = []
    if weak:
        advice.append(f"围绕「{weak[0].get('kp')}」安排 10 分钟微讲评 + 3 题当堂练，目标下次作业该知识点正确率达到 80%。")
    if submission.get("missed_students"):
        advice.append(f"未交 {submission.get('missed_students')} 人逐个确认原因，把作业量调整为每天 15–20 分钟可完成。")
    advice.append("把优势知识点的方法写成一张步骤卡，作为薄弱知识点的迁移支架。")
    for index, line in enumerate(advice[:3], 1):
        parts.append(_p(f"{index}. {line}"))
    parts.append(_p("（本报告只陈述数据事实；提交与订正问题归因到习惯、时间管理与家庭支持等可改变因素。）"))
    return "".join(parts)


def build_homework_class(stats: dict, *, class_name: str, month: str, subject: str) -> tuple[bytes, str]:
    body = _homework_class_content(stats, class_name=class_name, month=month, subject=subject)
    payload = _to_docx(_odt({}, student_name="", class_name=class_name, month=month, body_content=body))
    filename = "班级作业诊断报告_{0}_{1}.docx".format(class_name or "班级", (month or "").replace("-", ""))
    return payload, filename


def build_homework_student(stats: dict, *, label: str, month: str, subject: str) -> tuple[bytes, str]:
    submission = stats.get("submission") or {}
    trend = [item for item in (stats.get("trend") or []) if item.get("rate") is not None]
    weak = stats.get("weak_points") or []
    parts = [
        _h("个体作业诊断报告", 1),
        _p(REVIEW_LINE),
        _p(f"学生：该学生（学号 {label}）    学科：{subject or '全部'}    周期：{month or '本期'}"),
        _h("一、提交记录", 2),
        _table([["指标", "数值"],
                 ["应做作业", _v(submission.get("total"), " 次")],
                 ["已提交", _v(submission.get("submitted"), " 次")],
                 ["迟交", _v(submission.get("late"), " 次")],
                 ["未交", _v(submission.get("missed"), " 次")]]),
        _h("二、正确率趋势", 2),
    ]
    if trend:
        parts.append(_table([["作业", "得分率"]] + [[str(item.get("scope") or "—"), _v(item.get("rate"), "%")] for item in trend[:8]]))
        parts.append(_p(f"平均得分率 {_v(stats.get('mean_rate'), '%')}。"))
    else:
        parts.append(_p("暂无已确认的作业成绩。"))
    parts.append(_h("三、薄弱知识点", 2))
    if weak:
        parts.append(_table([["知识点", "出错次数"]] + [[str(item.get("kp")), str(item.get("count"))] for item in weak[:8]]))
        parts.append(_p("下一步：按出错次数从高到低，每个知识点做 3 道同类题并当天订正。"))
    else:
        parts.append(_p("没有反复出错的记录。下一步：保持订正习惯，增加综合题。"))
    parts.append(_h("四、订正习惯", 2))
    correction = stats.get("correction_rate")
    parts.append(_p("订正率 " + _v(correction, "%") + ("。" if correction is not None else "：该数据未采集。")))
    parts.append(_h("五、建议", 2))
    advice = []
    if weak:
        advice.append(f"知识线：本周集中补「{weak[0].get('kp')}」，每天 3 题，2 周内复测。")
    if submission.get("missed"):
        advice.append(f"习惯线：把作业拆成 15 分钟一段，先完成再检查，减少未交 {submission.get('missed')} 次的情况。")
    if not advice:
        advice.append("保持现有节奏，每周挑 1 个薄弱知识点做 3 题复测。")
    for index, line in enumerate(advice[:3], 1):
        parts.append(_p(f"{index}. {line}"))
    parts.append(_p("（目标落在最近发展区；措辞中性，不贴标签。）"))
    body = "".join(parts)
    payload = _to_docx(_odt({}, student_name="", class_name="", month=month, body_content=body))
    filename = "个体作业诊断报告_{0}_{1}.docx".format(label or "学生", (month or "").replace("-", ""))
    return payload, filename
