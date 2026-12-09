"""从已分题的原页提取题图/数据表，禁止把含解答的整道题当作学生配图。"""
import re
from io import BytesIO
from statistics import median

from PIL import Image
from . import homework_exam_vision, homework_figures

TABLE = re.compile(r"如表|下表|表中|表格|统计表|表所示|[|｜].*[|｜]")
GRAPH = re.compile(r"如图|图中|下图|图所示|示意图|画图|作图|画出|数轴")
ANSWER = re.compile(r"参考答案|答案[:：]|解答[:：]|解析[:：]|解[:：]")


def _diagram(image):
    # 独立的小图通常与题干隔行；保留图形及其四周的点名。密排/无法界定的混合图文交由教师看原卷。
    mask = image.convert("L").point(lambda p: 255 if p < 163 else 0)
    rows = mask.getprojection()[1]
    runs = list(re.finditer(b"\x01+", bytes(rows)))
    if len(runs) < 2:
        return None
    font = median([r.end()-r.start() for r in runs if r.end()-r.start() >= 6] or [12])
    blocks = []
    for run in runs:
        top,bottom = run.span()
        if blocks and top - blocks[-1][1] <= max(12, font*1.25):
            blocks[-1][1] = bottom
        else:
            blocks.append([top,bottom])
    # 第一个块是题首。排除满行文字、单行标注和稠密文本。
    for n,(top,bottom) in enumerate(blocks[1:],1):
        box = mask.crop((0,top,image.width,bottom)).getbbox()
        if not box:
            continue
        width = box[2]-box[0]
        if not image.width*.055 < width < image.width*.67 or bottom-top < font*1.8:
            continue
        ink = sum(mask.crop((box[0],top,box[2],bottom)).histogram()[1:])
        if ink / (width*(bottom-top)) > .14:
            continue
        left,right = box[0],box[2]
        for adjacent in (n-1,n+1):
            if adjacent <= 0 or adjacent >= len(blocks):
                continue
            a,b = blocks[adjacent]
            nearby = mask.crop((0,a,image.width,b)).getbbox()
            if nearby and max(a-bottom, top-b) < font*3.3 and nearby[2]-nearby[0] <= width*.65 and nearby[2]>=left-font and nearby[0]<=right+font:
                top,bottom,left,right=min(top,a),max(bottom,b),min(left,nearby[0]),max(right,nearby[2])
        return left,top,right,bottom
    return None


def _normalized_box(box):
    return (isinstance(box,list) and len(box)==4 and all(type(x) in (float,int) for x in box)
            and 0<=box[0]<box[2]<=1000 and 0<=box[1]<box[3]<=1000)


def store(db, account, page, region, item):
    stem = item.get("stem") or ""
    if ANSWER.search(stem):
        return None
    def pixels(box):
        return tuple(round(n*(page.width if i%2==0 else page.height)/1000) for i,n in enumerate(box))
    x,y,r,b = pixels(region)
    if r<=x or b<=y:
        return None
    crop = page.crop((x,y,r,b))
    box = None
    if TABLE.search(stem):
        grids = homework_exam_vision._tables(crop,page.height)
        if len(grids)==1:
            xs,ys=grids[0]
            box=(xs[0],ys[0],xs[-1],ys[-1])
    model_box = item.get("figure_box")
    if not box and _normalized_box(model_box):
        l,t,r2,b2=pixels(model_box)
        if x<=l<r2<=r and y<=t<b2<=b and (r2-l)*(b2-t)<crop.width*crop.height*.68:
            box=l-x,t-y,r2-x,b2-y
    if not box and GRAPH.search(stem):
        box = _diagram(crop)
    if not box:
        return None
    l,t,r2,b2=box
    if r2-l<12 or b2-t<9:
        return None
    img=crop.crop((max(0,l-4),max(0,t-4),min(crop.width,r2+5),min(crop.height,b2+5)))
    out=BytesIO()
    img.save(out,"PNG")
    return homework_figures.put(db,account,out.getvalue())
