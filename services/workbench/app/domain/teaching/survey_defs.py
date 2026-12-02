"""学生自陈情意量表：题目库（全学段）、学段解析、Cronbach α 与计分。

设计要点（资深教师 + 教育心理学 + 落地）：
- D5 的四个构念（自我效能/适应性归因/成长型思维/情绪焦虑）是学生内心状态，
  学生自陈（self-report）才是测量金标准；教师只能观察行为投影，故教师观察降级为异常兜底。
- 每个构念 4 题（含反向题），凑够算 Cronbach α 的最少题量，反向题同时抵销社会赞许偏差。
- 学段分档：小学低段（1-3 年级）用图形 5 档 + 极简句；其余用文字 5 档（完全不同意→完全同意）。
- 统一 5 点计分（1-5），反向题计分为 6-x。
"""

from __future__ import annotations

import re

# 四个构念 × 4 题。low = 低段极简句，high = 高段完整句，reverse = 反向题。
SURVEY_SCALES: dict[str, dict] = {
    "efficacy": {
        "label": "自我效能",
        "items": [
            {"low": "遇到不会的题，我会想办法", "high": "遇到难题，我有信心想办法解决", "reverse": False},
            {"low": "我觉得自己能学好", "high": "我相信只要努力就能学好", "reverse": False},
            {"low": "我觉得自己学不好", "high": "这门课太难，我觉得自己学不好", "reverse": True},
            {"low": "考试我能考好", "high": "考试前，我通常相信自己能考好", "reverse": False},
        ],
    },
    "attribution": {
        "label": "适应性归因",
        "items": [
            {"low": "考差了，我会找原因改进", "high": "考差了我会找原因，下次改进", "reverse": False},
            {"low": "成绩好不好主要靠自己", "high": "成绩变化主要靠自己的努力和方法", "reverse": False},
            {"low": "考不好是运气差、题太难", "high": "考不好主要是运气差或题太难", "reverse": True},
            {"low": "努力了就会有进步", "high": "只要方法对、肯努力，就会有进步", "reverse": False},
        ],
    },
    "mindset": {
        "label": "成长型思维",
        "items": [
            {"low": "多练习，我就能进步", "high": "我的能力可以通过练习不断提高", "reverse": False},
            {"low": "做错题能让我学到东西", "high": "做错题能让我学到东西", "reverse": False},
            {"low": "能力天生的，练也没用", "high": "能力是天生的，练也没用", "reverse": True},
            {"low": "我愿意试有难度的题", "high": "我愿意尝试有挑战的题目", "reverse": False},
        ],
    },
    "anxiety": {
        "label": "学业焦虑",
        "items": [
            {"low": "考试前我会紧张", "high": "考试前我会紧张得睡不好", "reverse": False},
            {"low": "考差了，我会难受很久", "high": "考差了我会很久缓不过来", "reverse": False},
            {"low": "我担心跟不上大家", "high": "我担心跟不上大家的进度", "reverse": False},
            {"low": "遇到挫折我很快能调整", "high": "遇到挫折我很快能调整过来", "reverse": True},
        ],
    },
}

SCALE_ORDER = ["efficacy", "attribution", "mindset", "anxiety"]

# 五点选项（高段文字 / 低段图形）
HIGH_OPTIONS = ["完全不同意", "比较不同意", "不确定", "比较同意", "完全同意"]
LOW_OPTIONS = ["很不像我", "不太像我", "有一点像我", "比较像我", "很像我"]


def grade_level(grade_text: str) -> int | None:
    """从班级 grade 文本解析年级数字（小学 1-6 / 初中 7-9 / 高中 10-12），解析不了返回 None。"""
    text = str(grade_text or "").strip()
    if not text:
        return None
    match = re.search(r"(\d+)", text)
    if match:
        number = int(match.group(1))
        if 1 <= number <= 12:
            return number
    for index, name in enumerate(("一", "二", "三", "四", "五", "六"), start=1):
        if name + "年" in text:
            return index
    for key, value in (("初一", 7), ("初二", 8), ("初三", 9), ("初四", 9),
                       ("高一", 10), ("高二", 11), ("高三", 12)):
        if key in text:
            return value
    return None


def is_junior(grade_text: str) -> bool:
    """小学低段（1-3 年级）用图形版；解析不了默认按高段处理（文字更通用）。"""
    level = grade_level(grade_text)
    return level is not None and level <= 3


def cronbach_alpha(matrix: list[list[float]]) -> float | None:
    """Cronbach's α：matrix 为「被试 × 题」的得分矩阵。少于 2 被试或 2 题、总分无方差时返回 None。"""
    rows = [row for row in matrix if row]
    n = len(rows)
    if n < 2:
        return None
    k = min(len(row) for row in rows)
    if k < 2:
        return None
    rows = [row[:k] for row in rows]
    item_vars = []
    for col in range(k):
        mean = sum(row[col] for row in rows) / n
        item_vars.append(sum((row[col] - mean) ** 2 for row in rows) / n)
    totals = [sum(row) for row in rows]
    total_mean = sum(totals) / n
    total_var = sum((value - total_mean) ** 2 for value in totals) / n
    if total_var <= 0:
        return None
    alpha = (k / (k - 1)) * (1 - sum(item_vars) / total_var)
    return max(-0.1, min(1.0, alpha))


def score_scale(item_scores: list[float], scale_key: str) -> list[float]:
    """按构念的反向题掩码计分：正向题保持，反向题 6-x。"""
    items = SURVEY_SCALES[scale_key]["items"]
    return [round(6.0 - score, 1) if items[index]["reverse"] else round(score, 1)
            for index, score in enumerate(item_scores[: len(items)])]


def scale_mean(item_scores: list[float], scale_key: str) -> float | None:
    """该构念的 0-100 分：反向计分后取均值，映射到 0-100（1→0，5→100）。"""
    scored = score_scale(item_scores, scale_key)
    if not scored:
        return None
    mean = sum(scored) / len(scored)
    return round(max(0.0, min(100.0, (mean - 1) / 4 * 100)), 1)


def survey_page_html(title: str, grade: str) -> str:
    """学生自陈量表页 HTML：低段图形+简句、高段文字；学生核对姓名学号后填写。

    提交到当前路径（POST），token 由路由参数携带，前端无需单独回传。
    """
    junior = is_junior(grade)
    options = LOW_OPTIONS if junior else HIGH_OPTIONS
    faces = ["😟", "😕", "😐", "🙂", "😊"] if junior else []
    sections = []
    for scale in SCALE_ORDER:
        definition = SURVEY_SCALES[scale]
        rows = []
        for index, item in enumerate(definition["items"]):
            stem = item["low"] if junior else item["high"]
            opts = []
            for value in range(1, 6):
                face = '<span class="face">' + faces[value - 1] + '</span>' if faces else ""
                opts.append(
                    '<label class="opt"><input type="radio" name="%s_%d" value="%d" required>%s<span>%s</span></label>'
                    % (scale, index, value, face, options[value - 1]))
            rows.append('<div class="q"><div class="stem">%d. %s</div><div class="opts">%s</div></div>'
                        % (index + 1, stem, "".join(opts)))
        sections.append('<section class="scale"><h2>%s</h2>%s</section>' % (definition["label"], "".join(rows)))
    total = sum(len(SURVEY_SCALES[key]["items"]) for key in SCALE_ORDER)
    page = """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>学情自评</title><style>
body{font:16px/1.6 system-ui,sans-serif;color:#243246;background:#f5f7fb;margin:0}
main{max-width:640px;margin:0 auto;padding:24px}
h1{font-size:20px;font-weight:600}h2{font-size:16px;font-weight:600;margin:18px 0 8px}
.card{background:#fff;border:1px solid #dae0e8;border-radius:14px;padding:18px;margin:14px 0}
.q{margin:12px 0}.stem{font-weight:500;margin-bottom:6px}
.opts{display:flex;flex-wrap:wrap;gap:10px}
.opt{display:flex;align-items:center;gap:4px;font-size:14px;cursor:pointer}.opt input{margin:0}
.face{font-size:22px}
.ident{display:flex;gap:10px}.ident label{flex:1;font-size:13px}
.ident input{width:100%;padding:8px;border:1px solid #bfcad8;border-radius:8px;margin-top:4px;box-sizing:border-box}
button{font:inherit;padding:10px 18px;border-radius:8px;border:0;background:#185FA5;color:#fff;cursor:pointer}button:disabled{opacity:.5}
#msg{min-height:20px;margin:8px 0}
</style><main>
<h1>学情自评</h1><p>请按自己的真实感受选择，没有对错。低年级同学可在老师或家长陪同下完成。</p>
<div class="card"><div class="ident">
<label>姓名<input name="name" required autocomplete="off"></label>
<label>学号<input name="student_no" required autocomplete="off"></label>
</div></div>
__SECTIONS__
<div class="card"><p id="msg"></p><button id="submit">提交</button></div>
</main><script>
var token=location.pathname.split('/').pop();
document.getElementById('submit').onclick=async function(){
 var name=document.querySelector('input[name=name]').value.trim();
 var student_no=document.querySelector('input[name=student_no]').value.trim();
 var msg=document.getElementById('msg');msg.style.color='#a32d2d';
 if(!name||!student_no){msg.textContent='请填写姓名和学号';return;}
 var checked=document.querySelectorAll('input[type=radio]:checked');
 if(checked.length<__TOTAL__){msg.textContent='还有题没选，请全部答完';return;}
 var answers={};checked.forEach(function(r){var p=r.name.split('_');(answers[p[0]]=answers[p[0]]||[])[+p[1]]=+r.value;});
 var btn=document.getElementById('submit');btn.disabled=true;
 try{
  var res=await fetch(location.pathname,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:name,student_no:student_no,answers:answers})});
  var data=await res.json().catch(function(){return {};});
  if(!res.ok) throw Error((data.error&&data.error.message)||data.detail||'提交失败');
  msg.style.color='#1d9e75';msg.textContent='已提交，谢谢！';
 }catch(e){msg.textContent=e.message;btn.disabled=false;}
};
</script></main></html>"""
    return page.replace("__SECTIONS__", "".join(sections)).replace("__TOTAL__", str(total))
