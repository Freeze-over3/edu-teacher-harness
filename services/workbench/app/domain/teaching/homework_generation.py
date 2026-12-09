"""通过学校模型生成待预览的题目。教师发布前不保存作业记录。"""
import json
import re
import time

import httpx

from app.core.errors import AppError, BadRequest
from app.domain.teaching.homework_set import MAX_QUESTIONS, score_fields

DIFFICULTY = {"easy": "简单", "medium": "中等", "hard": "困难", "mixed": "难度混合"}
QUESTION_TYPES = {"mixed": "混合题型", "choice": "选择题（题干中列出选项）", "fill": "填空题（标出填空处）", "short": "简答题", "true_false": "判断题（给出一个可判断真假的陈述，请学生判断正误）"}
TYPE_LABELS = {"choice": "选择题", "fill": "填空题", "short": "解答题", "true_false": "判断题"}
FIELD_LIMITS = {"stem": 2000, "answer": 1000, "knowledge_point": 120}
INSTRUCTION = (
    "你是中小学出题教师，按给定年级、学科、范围、难度和题量编写可独立作答的作业。"
    "请尊重所选学科，只返回 JSON 数组，每题包含 stem（完整题干，含选项，不加题号）、"
    "answer（客观题只给最终答案，主观题写给分要点）、knowledge_point（知识点）、"
    "kind（答案唯一且可直接核对时为 objective，其他为 subjective）、"
    "type（选择题、填空题、判断题或解答题）、difficulty（easy、medium 或 hard）、estimated_minutes（预计完成分钟数，1 至 120 的整数）。"
    "判断题陈述一个完整的命题，不列选项、不留填空；kind 为 objective，answer 只填正确或错误。"
    "返回前先独立解答并核算，每道选择题逐项核对，确保答案字母与正确选项、解析一致。"
    "若指定混合题型或混合难度，按每道题的实际内容分别标注。"
    "题干和参考答案使用纯文本数学写法，例如 |-6|、x²、(2x+1)/3，填空用 ____。"
    "不要使用 LaTeX 定界符、反斜杠命令或 Markdown 标记。"
    "当知识点适合数轴或统计图，给出一题真正使用图中信息的题。"
    "用 figure 对象描述题图。数轴格式为 {kind:number_line,min:整数,max:整数,marks:[{at:数值,label:点名}]}，"
    "两端相差1至16，标记不超过6个。条形图格式为 {kind:bar,unit:计量单位,bars:[{label:不超过5字,value:非负数}]}，含2至6项。"
    "只把学生解题所需的数据写进图里，参考答案单独返回。无法用这两种图表达时用完整的文字题。"
    "不要重复任何题目；单题替换时针对指定旧题的知识点重新命题，保留难度，给出不同的问题。"
)


def generate_questions(settings, token, grade, payload):
    scope, count, difficulty = (payload.get(key) for key in ("scope", "count", "difficulty"))
    if not isinstance(scope, str) or not 1 <= len(scope.strip()) <= 500:
        raise BadRequest("请填写作业范围，最多 500 字。")
    if type(count) is not int or not 1 <= count <= MAX_QUESTIONS:
        raise BadRequest(f"题量应是 1 到 {MAX_QUESTIONS} 的整数。")
    if not isinstance(difficulty, str) or difficulty not in DIFFICULTY:
        raise BadRequest("请选择作业难度。")

    spec = {"年级": grade, "学科": payload["subject"], "范围": scope.strip(), "难度": DIFFICULTY[difficulty], "题量": count}
    question_type = payload.get("question_type", "mixed")
    instructions = payload.get("instructions", "")
    if not isinstance(question_type, str) or question_type not in QUESTION_TYPES:
        raise BadRequest("请选择有效的题型。")
    if not isinstance(instructions, str) or len(instructions.strip()) > 300:
        raise BadRequest("补充要求最多 300 字。")
    spec["题型"] = QUESTION_TYPES[question_type]
    if instructions.strip():
        spec["补充要求"] = instructions.strip()
    scores = payload.get("template_scores")
    if scores is not None:
        if not isinstance(scores,list) or len(scores)!=count:
            raise BadRequest("模板逐题满分与本次生成题量不符。")
        spec["本次生成逐题满分"] = [score_fields({"score":v})["score"] for v in scores]
    stems = payload.get("existing_stems", [])
    if "replace_index" in payload or "existing_stems" in payload:
        index = payload.get("replace_index")
        if (count != 1 or not isinstance(stems, list) or not 1 <= len(stems) <= MAX_QUESTIONS
                or type(index) is not int or not 0 <= index < len(stems)
                or any(not isinstance(s, str) or not 1 <= len(s.strip()) <= FIELD_LIMITS["stem"] for s in stems)):
            raise BadRequest("请指定需要重新生成的题目。")
        spec.update({"当前所有题干": stems, "替换题号（从1起）": index + 1})

    excluded = payload.get("exclude_stems", [])
    if not isinstance(excluded,list) or len(excluded)>MAX_QUESTIONS or any(not isinstance(s,str) or not 1<=len(s.strip())<=2000 for s in excluded):
        raise BadRequest("已选题目信息有误。")
    if excluded:
        spec["已选题干，请避免重复"] = excluded

    if payload.get("homework_skill") is True:
        from .homework_design_skill import design, _key
        return design(settings, token, grade, payload, _model_json, {_key(s) for s in stems + excluded})

    seen = {"".join(stem.split()) for stem in stems+excluded}
    questions = []
    for item in _question_batches(settings, token, spec, excluded, count):
        if (not isinstance(item, dict) or item.get("kind") not in ("objective", "subjective")
                or any(not isinstance(item.get(k), str) or not 1 <= len(item[k].strip()) <= n for k, n in FIELD_LIMITS.items())):
            raise AppError(502, "invalid_question", "模型题目字段缺失或超长，请重新生成。")
        row = {key: item[key].strip() for key in FIELD_LIMITS}
        identity = "".join(row["stem"].split())
        if identity in seen:
            raise AppError(502, "duplicate_question", "模型返回了重复题目，请重新生成。")
        seen.add(identity)
        expected_type = TYPE_LABELS.get(question_type)
        if ((expected_type and item.get("type") in TYPE_LABELS.values() and item["type"] != expected_type)
                or (difficulty != "mixed" and item.get("difficulty") in ("easy", "medium", "hard")
                    and item["difficulty"] != difficulty)):
            raise AppError(502, "generation_mismatch", "模型返回的题型或难度与所选条件不符，请重新生成。")
        label = expected_type or item.get("type")
        if label in TYPE_LABELS.values():
            row["type"] = label
        if label == "判断题":
            answer = row["answer"].strip(" \t。.!！").lower()
            true_tokens = {"正确", "对", "是", "真", "√", "✓", "true"}
            false_tokens = {"错误", "错", "否", "假", "×", "✗", "false"}
            if (item["kind"] != "objective" or answer not in true_tokens | false_tokens
                    or re.search(r"_{3,}|A[.．、].*?B[.．、]", row["stem"], re.S)):
                raise AppError(502, "generation_mismatch", "模型返回的判断题缺少明确命题或正误答案，请重新生成。")
            row["answer"] = "正确" if answer in true_tokens else "错误"
        level = difficulty if difficulty != "mixed" else item.get("difficulty")
        if level in ("easy", "medium", "hard"):
            row["difficulty"] = level
        minutes = item.get("estimated_minutes")
        if type(minutes) is int and 1 <= minutes <= 120:
            row["estimated_minutes"] = minutes
        if item.get("figure"):
            row["figure"] = item["figure"]
        elif re.search(r"如[下右左]?图|根据.{0,3}图中|观察下图", row["stem"]):
            raise AppError(502, "missing_figure", "模型返回了看图题，但没有提供题图，请重新生成。")
        questions.append({**row, "kind": item["kind"]})
    return {"questions": questions}


def _question_batches(settings, token, spec, excluded, count):
    # 学校网关会限制单次输出。控住每批题量，并用同一时限覆盖整个生成请求。
    deadline = time.monotonic() + 240
    previous = []
    batch_limit = 6
    while len(previous) < count:
        size = min(batch_limit, count - len(previous))
        part = {**spec, "题量": size}
        if previous:
            part["已选题干，请避免重复"] = excluded + previous
        budget = min(8192, 3072 + 1024 * size)
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise AppError(504, "generation_timeout", "学校模型未能在时限内完成全部题目，请稍后重试。")
            if "本次生成逐题满分" in spec:
                # 截断重试可能缩小 size，每次请求前都按已完成数量重算本批分值。
                start = len(previous)
                part.pop("本次生成逐题满分",None)
                part["本批生成序号（从1起）"] = list(range(start+1,start+size+1))
                part["本批逐题满分"] = spec["本次生成逐题满分"][start:start+size]
            body = {"max_tokens": budget, "stream": False, "system": INSTRUCTION,
                    "messages": [{"role": "user", "content": json.dumps(part, ensure_ascii=False)}]}
            try:
                items = _model_json(settings, token, body, timeout=remaining)
            except AppError as exc:
                if exc.code != "generation_truncated":
                    raise
                if size > 1:
                    size = batch_limit = max(1, size // 2)
                    part["题量"] = size
                elif budget == 8192:
                    raise
                budget = 8192
                continue
            if not isinstance(items, list) or len(items) != size:
                raise AppError(502, "wrong_question_count", f"学校模型未返回要求的 {size} 题，请重新生成。")
            for item in items:
                yield item
                previous.append(item["stem"].strip())
            break


def _model_json(settings, token, body, *, timeout=240):
    try:
        response = httpx.post(settings.center_url.rstrip("/") + "/api/llm/v1/messages", json=body,
                              headers={"x-api-key": token, "anthropic-version": "2023-06-01", "x-edu-data-class": "private"},
                              timeout=httpx.Timeout(timeout, connect=min(10, timeout)))
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        if status == 401:
            raise AppError(401, "unauthorized", "教师登录已过期，请重新登录后生成。") from exc
        raise AppError(502, "model_failed", f"学校模型服务返回 {status}，请稍后重试或检查模型配置。") from exc
    except httpx.RequestError as exc:
        raise AppError(502, "model_unreachable", "学校模型服务未响应，请稍后重试。") from exc
    try:
        message = response.json()
        if message.get("stop_reason") == "max_tokens":
            raise AppError(502, "generation_truncated", "学校模型输出达到上限，未能完整返回。请稍后重试。")
        text = "".join(b["text"] for b in message["content"] if b["type"] == "text").strip()
        fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, re.S | re.I)
        return json.loads(fenced.group(1) if fenced else text)
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise AppError(502, "invalid_generation", "学校模型未返回可读取的题目，请重新生成。") from exc


def complete_reference_answers(settings, token, subject, questions):
    from .homework_submission_mode import upload_questions
    missing = [q for q in upload_questions(questions) if not q["answer"].strip()]
    if not missing:
        return questions
    if not settings.center_url or not token:
        raise AppError(503, "reference_model_unavailable", "生成参考答案需要连接学校模型。可补全参考答案后再次发布。")
    results = {}
    deadline = time.monotonic() + 240
    for start in range(0, len(missing), 8):
        group = missing[start:start + 8]
        expected = {q["no"] for q in group}
        body = {
            "max_tokens": 1200 * len(group), "stream": False,
            "system": (
                "根据老师提供的每一条原作业内容，逐题独立求解。不得改题或重新出题。"
                "客观题给出完整正确答案，应用题给出必要过程、单位和结论，逐项回答所有小问。"
                "开放题给出具体的示例答案及评分要点，实践、朗读、背诵等任务给可核查的完成标准。"
                "如果缺少解题必需的原文、图或数据，answer 返回 null，不猜测。"
                "只返回 JSON 数组，每项为含原题号 no、answer（最多 1000 字）、kind 的对象。"
                "只有可直接比对的唯一短答案用 objective，含步骤、开放题及完成标准用 subjective。"
            ),
            "messages": [{"role": "user", "content": json.dumps({
                "学科": subject, "作业内容": [{"no": q["no"], "stem": q["stem"]} for q in group],
            }, ensure_ascii=False)}],
        }
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise AppError(504, "reference_timeout", "生成参考答案超时，请重试。")
        items = _model_json(settings, token, body, timeout=remaining)
        if not isinstance(items, list) or len(items) != len(group):
            raise AppError(502, "incomplete_reference", "模型未返回全部参考答案，请重试。")
        for item in items:
            if not isinstance(item, dict) or type(item.get("no")) is not int or item["no"] not in expected:
                raise AppError(502, "invalid_reference", "模型返回的答案题号不一致，请重试。")
            no, answer = item["no"], item.get("answer")
            if not isinstance(answer, str) or not 1 <= len(answer.strip()) <= FIELD_LIMITS["answer"]:
                raise AppError(422, "missing_reference", f"第 {no} 题未能获得完整答案，请补充题干或参考答案后发布。")
            if item.get("kind") not in ("objective", "subjective"):
                raise AppError(502, "invalid_reference", f"第 {no} 题返回的评分方式无效，请重试。")
            expected.remove(no)
            results[no] = {"answer": answer.strip(), "kind": item["kind"]}
    return [{**q, **results[q["no"]]} if q["no"] in results else q for q in questions]
