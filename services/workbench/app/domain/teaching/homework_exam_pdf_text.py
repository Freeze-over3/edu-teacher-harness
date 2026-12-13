"""读取语文大题和简单的数学填空题。扫描卷或不明确的版式继续走视觉识别。"""
import re

import pymupdf


SECTION = re.compile(r"^第[一二三四五六七八九十\d]+部分\s*[:：]?\s*(.*)")
GROUP = re.compile(r"^([一二三四五六七八九十]+)\s*[、．.]\s*(.+)")
BONUS = re.compile(r"^附加题(?:[。:：（(\s]|$)")
POINTS = re.compile(r"[（(]\s*(\d+(?:\.\d+)?)\s*分\s*[)）]")
KEY = re.compile(r"^(?:.{0,32}(?:考试|试卷|测试|检测|练习))?\s*(?:参考答案|答案及解析|参考答案及评分标准)\s*$")
GRAPHIC = re.compile(r"看[下右左]?图|如[下右左]?[图表]|下[面列]?[图表]|图中所示|观察.{0,4}[图表]|根据.{0,4}[图表]|见[图表]")


def _lines(page):
    width, height = page.rect.width, page.rect.height
    rows = []
    for block in page.get_text("dict", flags=pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES)["blocks"]:
        for line in block.get("lines", []):
            text = "".join(span["text"] for span in line["spans"]).strip()
            left, top, right, bottom = line["bbox"]
            if not text or abs(line["dir"][1]) > .15:
                continue
            if ((right < .12 * width or left > .84 * width) and
                    (text.isdigit() or text in "学校班级姓名考号学号")):
                continue
            if (top > height * .90 or bottom < height * .08) and (
                    re.search(r"(?:https?://|www\.|提供下载|第\s*\d+\s*页)", text, re.I)
                    or text.isdigit()):
                continue
            rows.append((top, left, bottom, text))
    return sorted(rows, key=lambda r: (round(r[0], 1), r[1]))


def math_page_items(page, previous):
    """只接受单栏、逐行、题号连续且有明确填空线的整页文字，作为视觉失败时的后备。"""
    # get_text 会静默省略整行越界的末题，先检查原始绘制区域。
    if page.rotation or page.first_annot or any(
            kind!="fill-text" or not page.rect.contains(pymupdf.Rect(box)) for kind,box in page.get_bboxlog()):
        return None
    prior = previous[-1].get("source_no","") if previous else "0"
    if not re.fullmatch(r"[0-9]{1,3}", prior):
        return None
    result = []
    totals = []
    lines = [line for block in page.get_text("dict")["blocks"] for line in block.get("lines",[])]
    last_bottom = 0
    for index,line in enumerate(sorted(lines,key=lambda row:row["bbox"][1])):
        left,top,right,bottom = line["bbox"]
        if (line["dir"]!=(1,0) or len(line["spans"])!=1 or top<last_bottom
                or not page.rect.contains(pymupdf.Rect(line["bbox"]))):
            return None
        last_bottom = bottom
        span = line["spans"][0]
        text = span["text"].strip()
        if (span.get("alpha",255)!=255 or span["color"]==0xffffff or GRAPHIC.search(text)
                or re.search(r"答案|解析|附加题|\ufffd",text)):
            return None
        match = re.fullmatch(r"([1-9]\d{0,2})(?:[.．]\s+|、\s*)([^_＿]+[_＿]{2,}[。.]?)",text)
        if not match:
            # 只允许开头的短标题和说明，不能跳过残缺题目或续行。
            if result or previous or index>=3 or len(text)>60 or re.search(r"^\d+[.．、)]|[=＝+−×÷_＿]",text):
                return None
            if page.parent.page_count==1:
                totals.extend(re.findall(r"(?<![第\d])(\d{1,3})\s*(?:道[\u4e00-\u9fff]{0,8}题|小?题|questions?\b)",text,re.I))
            continue
        if not result:
            margin = left
        if (abs(left-margin)>4 or int(match[1])!=int(prior)+len(result)+1 or len(match[2])>2000
                or not re.search(r"\d",match[2]) or re.search(r"\d+[.．、]\s+",match[2])):
            return None
        points = POINTS.match(match[2])
        score = float(points[1]) if points else 1
        if not 0<score<=10000 or round(score,3)!=score:
            return None
        result.append({"source_no":match[1],"stem":match[2],"type":"填空题","score":score,
                       "recognition":"pdf_text","box":[0,1000*top/page.rect.height,1000,1000*bottom/page.rect.height]})
    if any(int(total)!=len(result) for total in totals):
        return None
    return result or None


def page_items(data, page, previous):
    """Return recognized groups for this 1-based page, [] for an answer page, or None for OCR."""
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        first = doc[0].get_text()[:2500]
        if "语文" not in first or not re.search(r"第[一1]部分", first) or not re.search(r"一\s*[、．.]", first):
            return None
        current = doc[page-1]
        rows = _lines(current)
        height = current.rect.height
        if any(KEY.fullmatch(row[3]) for row in rows[:4]) or any(
                KEY.fullmatch(line.strip()) for index in range(page-2,-1,-1)
                for line in doc[index].get_text().splitlines()[:4]):
            return []
        # 未确认的新空白页、图片页、带图的大题或复杂栏版均交回现有页面识别。
        if not rows or current.get_image_info() or any(GRAPHIC.search(r[3]) for r in rows):
            return None
        # 并排的两道大题若在同一高度，不能按单栏合并。
        heads = [r for r in rows if GROUP.match(r[3])]
        if any(abs(a[0]-b[0])<3 and abs(a[1]-b[1])>current.rect.width*.25 for a,b in zip(heads,heads[1:])):
            return None
    result = []
    active = None
    carry = page > 1 and bool(previous) and previous[-1].get("recognition")=="pdf_text"
    for top, left, bottom, text in rows:
        section = SECTION.match(text)
        group = GROUP.match(text)
        composition = bool(section and re.search(r"习作|作文|写作",section[1]))
        if section and not composition:
            active = None
            carry = False
            continue
        if group or composition or BONUS.match(text):
            score = POINTS.search(text)
            active = {"source_no":"","stem":text,"type":"解答题","score":float(score[1]) if score else None,
                      "recognition":"pdf_text","box":[0, max(0, int(1000*top/height)),1000,1000]}
            result.append(active)
            carry = False
        elif active is None and carry:
            active = {"source_no":"","stem":text,"continuation":True,"type":previous[-1]["type"],
                      "score":previous[-1]["score"],"recognition":"pdf_text",
                      "box":[0,max(0,int(1000*top/height)),1000,1000]}
            result.append(active)
            carry = False
        elif active is None and not result and page>1 and previous and previous[-1].get("recognition")!="pdf_text":
            return None
        elif active is not None:
            active["stem"] += "\n"+text
            if active["score"] is None and active["stem"].count("\n")==1 and not re.match(r"^\d+[、.．]",text):
                score = POINTS.search(active["stem"])
                if score:
                    active["score"] = float(score[1])
        if active is not None:
            active["box"][3] = min(1000,max(active["box"][1]+1,round(1000*bottom/height)))
    if not result or any(len(q["stem"])+(len(previous[-1]["stem"])+1 if q.get("continuation") else 0)>2000 for q in result):
        return None
    for q in result:
        if q["score"] is None:
            q["score"] = 1
    return result
