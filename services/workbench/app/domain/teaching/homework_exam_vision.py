"""Windows 文字识别后备。使用词坐标分题，表格以原图的格线确定行列。"""
import json
import os
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from PIL import Image, ImageOps

# 必须有编号分隔或紧随印刷分数。小题的括号编号保持在原题内。
QUESTION = re.compile(r"^\s*([1-9]\d{0,2})(?:[.．、·](?!\d)|[)）]|[^\d]{0,2}(?=\d{1,3}\s*分\s*[)）]))\s*")
SCORE = re.compile(r"^[（(]?\s*(\d{1,3}(?:[.．]\d+)?)\s*分\s*[)）]")


def _prepare_image(image, path, scale):
    factor = min(scale, 3000 / max(image.size))
    work = ImageOps.autocontrast(image.convert("L"))
    work = work.resize(tuple(max(1, round(n*factor)) for n in work.size), Image.Resampling.BICUBIC)
    work.save(path)
    return factor


def _read_layout(path, batch=False):
    exe = Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    if os.name != "nt" or not exe.is_file():
        return []
    result = subprocess.run([str(exe), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                             "-File", str(Path(__file__).with_name("homework_windows_ocr.ps1")),
                             str(path), "-Layout", "-Language", "zh-Hans", *(["-Batch"] if batch else [])],
                            capture_output=True, encoding="utf8", errors="replace", timeout=22,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode:
        return []
    return [json.loads(line) for line in result.stdout.splitlines()] if batch else json.loads(result.stdout)


def _words(rows, factor):
    return [[(str(text), x/factor, y/factor, w/factor, h/factor) for text,x,y,w,h in row["words"]]
            for row in rows if row.get("words")]


def _windows_words(image, directory, scale):
    if os.name != "nt":
        return []
    path = directory / "recognize.png"
    factor = _prepare_image(image,path,scale)
    return _words(_read_layout(path),factor)


def transcribe_many(images):
    if len(images) < 2:
        return [transcribe(image,single=True) for image in images]
    layouts = [None] * len(images)
    if os.name == "nt":
        try:
            with TemporaryDirectory(prefix="edu-exam-batch-") as temp:
                paths = [Path(temp) / f"{index}.png" for index in range(len(images))]
                factors = [_prepare_image(image,path,1.5) for image,path in zip(images,paths)]
                manifest = Path(temp) / "images.txt"
                manifest.write_text("\n".join(map(str,paths)),encoding="utf8")
                rows = _read_layout(manifest,batch=True)
                if len(rows) == len(images):
                    layouts = [_words(row,factor) or None for row,factor in zip(rows,factors)]
        except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.TimeoutExpired):
            pass  # 失败时用原逐题流程，保留可识别的题目。
    def read(image,lines):
        return transcribe(image,single=True,initial_lines=lines)
    with ThreadPoolExecutor(max_workers=2) as workers:
        return list(workers.map(read,images,layouts))


def _join(words):
    words = sorted(words, key=lambda w:w[1])
    text = ""
    prior = None
    for token,x,y,w,h in words:
        if prior and text and re.search(r"[A-Za-z0-9]$",text) and re.match(r"[A-Za-z0-9]",token) and x-prior[0]>prior[1]*0.3:
            text += " "
        text += token
        prior = x+w,h
    return text


def _runs(indices):
    spans = []
    for n in indices:
        if spans and n == spans[-1][1]+1:
            spans[-1][1] = n
        else:
            spans.append([n,n])
    return [(a+b)//2 for a,b in spans]


def _tables(image, page_height=None):
    # 在缩小的灰度图上找至少三条共享端点的横线，并用贯穿各行的竖线验证。
    scale = min(1,1000/image.width)
    grid = image.convert("L").resize((round(image.width*scale),max(1,round(image.height*scale)))).point(lambda p:int(p<175))
    width,height = grid.size
    raw = grid.tobytes()
    pattern = re.compile(b"\x01{%d,}" % max(45, width//5))
    stacks = []
    for y in range(height):
        for hit in pattern.finditer(raw,y*width,(y+1)*width):
            a,b = hit.start()-y*width,hit.end()-y*width
            stack = next((s for s in reversed(stacks) if abs(s[0]-a)<=3 and abs(s[1]-b)<=3 and y-s[2][-1]<(page_height*scale if page_height else height)*.2),None)
            if stack is None:
                stacks.append((a,b,[y]))
            else:
                stack[2].append(y)
    tables = []
    for l,r,ys in stacks:
        ys = _runs(ys)
        if not 3<=len(ys)<=35 or ys[-1]-ys[0]<12:
            continue
        xs = _runs(x for x in range(max(0,l-2),min(r+2,width))
                   if sum(raw[ys[0]*width+x:(ys[-1]+1)*width+x:width]) >= .82*(ys[-1]-ys[0]))
        if 3<=len(xs)<=25 and min(b-a for a,b in zip(xs,xs[1:]))>=6 and abs(xs[0]-l)<6 and abs(xs[-1]-r)<6:
            tables.append(([round(x/scale) for x in xs],[round(y/scale) for y in ys]))
    return tables


def _table_lines(image, xs, ys, words, recognize):
    rows = []
    for top,bottom in zip(ys,ys[1:]):
        textual = []
        patches = []
        ranges = []
        cursor = 6
        for left,right in zip(xs,xs[1:]):
            inside = [w for w in words if left<w[1]+w[3]/2<right and top<w[2]+w[4]/2<bottom]
            textual.append(_join(inside))
            pad = max(2,min(4,(bottom-top)//10,(right-left)//10))
            patch = image.crop((left+pad,top+pad,right-pad,bottom-pad)).convert("L")
            ink = patch.point(lambda p:255 if p<165 else 0).getbbox()
            if ink:
                patch = patch.crop((ink[0],0,ink[2],patch.height))
                patches.append((cursor,patch))
                ranges.append((cursor,cursor+patch.width))
                cursor += patch.width+max(5,patch.height//5)
            else:
                ranges.append(None)
        if any(span and not s for span,s in zip(ranges,textual)) and patches:
            # 短的单元格可能被整页 OCR 漏掉。将同一行去格线并排复读，用字符坐标重新填回原格。
            strip = Image.new("L",(cursor+6,bottom-top+12),255)
            for start,patch in patches:
                strip.paste(patch,(start,6))
            recovered = [w for row in recognize(strip,scale=3) for w in row]
            for i,span in enumerate(ranges):
                if span and not textual[i]:
                    textual[i] = _join([w for w in recovered if span[0]<=w[1]+w[3]/2<=span[1]]) or "〔待核对〕"
        textual = [re.sub(r"^一\s*(?=\d)", "−", t) for t in textual]
        rows.append((top, " | ".join(textual)))
    return rows


def transcribe(image, single=False, *, initial_lines=None):
    try:
        with TemporaryDirectory(prefix="edu-exam-ocr-") as temp:
            recognize = partial(_windows_words,directory=Path(temp))
            lines = initial_lines if initial_lines is not None else recognize(image,scale=1.5)
            if not lines:
                return []
            grids = _tables(image)
            words = [w for line in lines for w in line]
            rows = []
            for line in lines:
                w = [v for v in line if not any(xs[0]<v[1]+v[3]/2<xs[-1] and ys[0]<v[2]+v[4]/2<ys[-1] for xs,ys in grids)]
                if w:
                    rows.append((min(t[2] for t in w), min(t[1] for t in w), median(t[4] for t in w), _join(w)))
            for xs,ys in grids:
                rows.extend((y,xs[0],1,text) for y,text in _table_lines(image,xs,ys,words,recognize))
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
        return []
    rows.sort(key=lambda row:(row[0],row[1]))
    groups = []
    for y,x,height,text in rows:
        if groups and abs(y-groups[-1][0])<min(groups[-1][2],height)*.48:
            groups[-1][3].append((x,text))
        else:
            groups.append((y,x,height,[(x,text)]))
    records = [(y, "".join(t for _,t in sorted(parts))) for y,x,h,parts in groups]
    sections = []
    leading = []
    for y,text in records:
        match = QUESTION.match(text)
        if match and (not single or not sections):
            sections.append((y,match.group(1),[text[match.end():]]))
        elif sections:
            sections[-1][2].append(text)
        else:
            leading.append((y,text))
    if not sections and records:
        sections = [(records[0][0],"",[text for _,text in records])]
    elif not single and sum(len(text) for _,text in leading)>90:
        # 题号读漏或跨页时保留前段原文，交给教师确认，不凭后一题猜测其编号。
        sections.insert(0,(leading[0][0],"",[text for _,text in leading]))
    result = []
    for i,(top,no,body) in enumerate(sections):
        s = SCORE.match(body[0])
        if s:
            body[0] = body[0][s.end():].strip()
        stem = "\n".join(body).strip()
        stem = re.sub(r"[（(][lI][）)]", "（1）", stem)
        stem = re.sub(r"([“‘])一([”’])",r"\1−\2",stem)
        if not stem:
            continue
        kind = "选择题" if re.search(r"\bA[.．、].*\bB[.．、]",stem,re.S) else "填空题" if "____" in stem else "解答题"
        y1 = max(0,min(999,int(1000*top/image.height)))
        y2 = max(y1+1,min(1000,int(1000*sections[i+1][0]/image.height))) if i+1<len(sections) else 1000
        result.append(dict(source_no=no, stem=stem, answer="", type=kind, score=float(s.group(1).replace("．",".")) if s else 1,
                           recognition="windows_ocr", box=[0,y1,1000,y2]))
    return result
