"""扫描试卷从原页定位连续的外层题号，保留每道题文字、公式和图的完整区域。"""
import re
from subprocess import TimeoutExpired
from pathlib import Path
from tempfile import TemporaryDirectory

from . import homework_exam_vision


NUMBER = re.compile(r"^([1-9]\d{0,2})[.．、·，,）)](?!\d)")
SECTION = re.compile(r"^(?:第[一二三四五六七八九十]+部分|[一二三四五六七八九十]+[、.．·，,].{0,8}题[（(])")
TYPE_HEADER = re.compile(r"^(?:第[一二三四五六七八九十\d]+部分|[一二三四五六七八九十\d]*[、.．·，,]?)\s*(单项选择题|多项选择题|选择题|填空题|解答题|非选择题|选做题|附加题)(?:[（(:：]|$)")
POINTS = r"(\d+(?:[.．]\d+)?)\s*分"


def section_rule(text, label):
    rule={"bonus":label in ("选做题","附加题")}
    total=re.search(r"共\s*"+POINTS,text)
    group=r"(?:第\s*)?(\d+(?:\s*[、,，~～至到—－-]\s*(?:第\s*)?\d+)*)\s*题[，,、：:]?\s*(?:每(?:小)?题)?\s*"+POINTS
    scores={}
    for match in re.finditer(group,text):
        raw,value=match.groups()
        ids=[int(n) for n in re.findall(r"\d+",raw)]
        if not all(1<=n<=100 for n in ids):
            continue
        if re.search("[~～至到—－-]",raw) and len(ids)==2:
            ids=range(ids[0],ids[-1]+1)
        scores.update({str(n):float(value.replace("．",".")) for n in ids})
    if scores:
        if not total or abs(sum(scores.values())-float(total[1].replace("．",".")))<.001:
            rule["scores"]=scores
    else:
        uniform=re.search(r"每(?:小)?题\s*"+POINTS,text)
        if uniform:
            rule["each"]=float(uniform[1].replace("．","."))
    return rule


def regions(image, previous, previous_section="", previous_rule=None):
    try:
        with TemporaryDirectory() as temp:
            lines = homework_exam_vision._windows_words(image, Path(temp), 1.5)
    except (OSError, ValueError, KeyError, TimeoutExpired):
        return []
    rows = sorted((words[0][2], words[0][1], "".join(w[0] for w in words).strip()) for words in lines if words)
    start = 0
    if not previous and any("本试卷" in text and "题" in text for _,_,text in rows):
        start = next((y for y,_,text in rows if "第一部分" in text or re.match(r"^[一、]*选择题[（(]",text)),0)
    result = []
    expected = int(previous) + 1 if str(previous).isdigit() else 1
    section=previous_section
    rule=previous_rule or {}
    compact="".join(text for _,_,text in rows if "分" in text or "超" in text)
    cap=re.search(r"(?:卷面|试卷)?总分(?:不超过|不超|上限为|最高为)\s*"+POINTS,compact)
    if not cap:
        cap=re.search(r"(?:卷面满分|全卷满分|本试卷满分)[为：:]?\s*"+POINTS,compact)
    for index,(y,x,text) in enumerate(rows):
        if y < start:
            continue
        header=TYPE_HEADER.match(text)
        if header:
            label=header[1]
            section="选择题" if label in ("选择题","单项选择题","多项选择题") else label if label in ("填空题","解答题") else ""
            body=text
            if re.search("[（(]",body) and not re.search("[）)]",body):
                for next_y,_,line in rows[index+1:index+7]:
                    if next_y-y>image.height*.07 or NUMBER.match(line): break
                    body+=line
                    if re.search("[）)]",line): break
            rule=section_rule(body,label)
            if result: result[-1][3]=min(result[-1][3],y-3)
        if x > image.width * .4:
            continue
        number = NUMBER.match(text)
        if result and SECTION.match(text):
            result[-1][3] = min(result[-1][3], y-3)
        if result and abs(x - result[-1][1]) > image.width * .035:
            if number and int(number[1]) == expected:
                return []  # 多列页面沿用整页识别。
            continue
        exact = number and int(number[1]) == expected
        # OCR 偶尔把二位题号的个位和标点一起粘成汉字。要求题首位置、前缀、顺序均吻合，再让视觉模型读原号。
        uncertain = (not number and result and expected>=10 and len(text)>=12
                     and re.match(r"^" + str(expected)[:-1] + r"[\u4e00-\u9fff]{2}", text))
        if not (exact or uncertain):
            continue
        if result:
            result[-1][3] = min(result[-1][3],y-3)
        individual=re.search(r"^[\d.．、·，,\s]+[（(]\s*"+POINTS+r"\s*[）)]",text)
        value=float(individual[1].replace("．",".")) if individual else rule.get("scores",{}).get(str(expected),rule.get("each"))
        result.append([str(expected) if exact else "",x,y,image.height,section,rule,value])
        expected += 1
    if not result:
        return []
    footer = min((y for y,_,text in rows if y > .88*image.height and re.search(r"第\s*\d+\s*页.{0,7}共\s*\d+\s*页",text)), default=image.height)
    result[-1][3] = min(result[-1][3],footer-3)
    return [(no,[max(0,round(1000*x/image.width)-9),max(0,round(1000*y/image.height)-4),
                 1000,min(1000,round(1000*end/image.height))],kind,score_rule,score,
                float(cap[1].replace("．",".")) if cap else None) for no,x,y,end,kind,score_rule,score in result if end>y+8]
