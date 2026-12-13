"""预览阶段的单张题图识别。图片仅在调用期间保留于内存。"""

import base64
import binascii
import re
import os
import subprocess
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from statistics import median

from app.core.errors import AppError, BadRequest
from app.domain.center import Center


MAX_IMAGE_BYTES = 3 * 1024 * 1024
MAX_PIXELS = 20_000_000
PROMPT = (
    "请只转写图片中的题干和选项，保留题号、换行、符号和数学公式。"
    "不要解题或补充答案。看不清的字或公式写为[待核对]，不要猜测。"
)


def windows_text(raw, suffix):
    """中心离线或未给出文本时，在本机已安装的 Windows OCR 语言包上重试。"""
    if os.name != "nt":
        return ""
    powershell = Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    script = Path(__file__).with_name("homework_windows_ocr.ps1")
    if not powershell.is_file() or not script.is_file():
        return ""
    try:
        with TemporaryDirectory(prefix="edu-hw-ocr-") as tmp:
            path = Path(tmp) / ("page" + suffix)
            path.write_bytes(raw)
            result = subprocess.run([str(powershell), "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                                     "Bypass", "-File", str(script), str(path)], stdin=subprocess.DEVNULL,
                                    capture_output=True, timeout=20, encoding="utf-8", errors="replace",
                                    creationflags=subprocess.CREATE_NO_WINDOW)
            return result.stdout.strip() if result.returncode==0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _ink_boxes(gray):
    ink = gray.point(lambda v: 255 if v < 150 else 0)
    boxes = []
    start = None
    for x, occupied in enumerate([*ink.getprojection()[0], 0]):
        if occupied and start is None:
            start = x
        elif not occupied and start is not None:
            bounds = ink.crop((start, 0, x, ink.height)).getbbox()
            boxes.append((start, bounds[1], x, bounds[3]))
            start = None
    return boxes


def _short_formula(raw):
    from PIL import Image, ImageDraw, ImageFont, ImageOps
    # WinRT 有时无法给短算式划出文本行。提供对齐的行首锚点再试，
    # 仅接收与原图字形数量一致的算式，并完全移除锚点。
    if os.name != "nt":
        return ""
    with Image.open(BytesIO(raw)) as original:
        gray = ImageOps.grayscale(ImageOps.exif_transpose(original))
    if gray.width > 1100 or gray.height > 320:
        return ""
    boxes = _ink_boxes(gray)
    if not 3 <= len(boxes) <= 32:
        return ""
    top, bottom = min(b[1] for b in boxes), max(b[3] for b in boxes)
    height = bottom-top
    if not 15 <= height <= 110:
        return ""
    font = ImageFont.load_default(size=height)
    width = int(font.getlength("ABC:"))+25
    line = Image.new("L",(gray.width+width,gray.height),"white")
    line.paste(gray,(width,0))
    ImageDraw.Draw(line).text((8,bottom),"ABC:",anchor="ls",font=font,fill=0)
    output = BytesIO()
    line.save(output,format="PNG")
    retry = windows_text(output.getvalue(),".png")
    match = re.fullmatch(r"\s*A\s*B\s*C\s*[:：]\s*([\w\s()+*/=−×÷^\-]+)",retry,re.ASCII|re.I)
    if not match:
        return ""
    value = match[1].strip()
    compact = re.sub(r"\s","",value)
    if len(compact)==len(boxes) and re.search(r"[=+*/×÷^-]",compact):
        return value
    return ""


def missing_answer_lines(raw, missing):
    """从缺号的印刷答案页重新读取短文本行。只补入图像中实际识别出的题号。"""
    if not missing or os.name!="nt":
        return []
    from PIL import Image, ImageDraw, ImageFont, ImageOps
    with Image.open(BytesIO(raw)) as image:
        gray=ImageOps.grayscale(image)
    mask=gray.point(lambda value:255 if value<150 else 0)
    occupied=[*mask.getprojection()[1],0]
    bands=[]
    start=None
    for y,on in enumerate(occupied):
        if on and start is None:
            start=y
        elif not on and start is not None:
            if bands and start-bands[-1][1]<4:
                bands[-1]=(bands[-1][0],y)
            else:
                bands.append((start,y))
            start=None
    found=[]
    for top,bottom in bands[:32]:
        height=bottom-top
        if not 12<=height<=140: continue
        left,_,right,_=mask.crop((0,top,gray.width,bottom)).getbbox()
        if right-left>height*15: continue
        strip=gray.crop((left,top,right,bottom))
        if height>36:
            strip=strip.resize((round(strip.width*28/height),28),Image.Resampling.LANCZOS)
            height=strip.height
        font=ImageFont.load_default(size=height)
        slot=int(font.getlength("ABC:"))+10
        line=Image.new("L",(slot+strip.width+10,height+20),"white")
        line.paste(strip,(slot,10))
        ImageDraw.Draw(line).text((4,10+height),"ABC:",font=font,anchor="ls",fill=0)
        output=BytesIO();line.save(output,format="PNG")
        value=windows_text(output.getvalue(),".png")
        match=re.fullmatch(r"\s*A\s*B\s*C\s*[:：]\s*(\d{1,2})\s*[.．·、)）:：]\s*(.+?)\s*",value,re.I)
        if not match:
            # 两端都有印刷文本时，Windows OCR 较少丢掉单个数字组成的短答。输出需同时匹配两端锚点。
            tail=Image.new("L",(line.width+round(font.getlength("END"))+10,line.height),255)
            tail.paste(line,(0,0))
            ImageDraw.Draw(tail).text((line.width,10+height),"END",font=font,anchor="ls",fill=0)
            output=BytesIO();tail.save(output,format="PNG")
            value=windows_text(output.getvalue(),".png")
            match=re.fullmatch(r"\s*A\s*B\s*C\s*[:：]\s*(\d{1,2})\s*[.．·、)）:：]\s*(.+?)\s*E\s*N\s*D\s*",value,re.I)
        if match and int(match[1]) in missing:
            answer=match[2]
            boxes=_ink_boxes(strip)
            content=match[1]+"."+answer
            if len(boxes)==len(re.sub(r"\s","",content)) and re.search(r"[A-Za-z]\s+[A-Za-z]",answer):
                # 汉语识别器会在一个印刷英文词中插空格。仅当两侧实际字符几乎相接时合并。
                fixed=[]
                offset=len(match[1])+1
                for token in re.split(r"(\s+)",answer):
                    if token.isspace() and 0<offset<len(boxes):
                        gap=boxes[offset][0]-boxes[offset-1][2]
                        if gap<=max(2,height*0.16):
                            continue
                    fixed.append(token)
                    if not token.isspace(): offset+=len(token)
                answer="".join(fixed)
            found.append({"no":int(match[1]),"answer":answer})
            if {x["no"] for x in found}==missing: break
    return found


def review_text(raw, data, text):
    """在单行公式的字符与图像列一一对应时，恢复明显上移的小号数字。"""
    from PIL import Image, ImageOps
    confidence = data.get("confidence")
    confidence = confidence if type(confidence) in (int, float) and 0 <= confidence <= 1 else None
    concerns = []
    if confidence is None or confidence < 0.9:
        concerns.append("缺少高置信度识别依据，请逐字对照原图")
    compact = re.sub(r"\s+", "", text)
    formula = bool(re.fullmatch(r"[0-9A-Za-z()+*/=−×÷^一\-]+",compact) and re.search(r"[=+*/×÷^一-]",text))
    if formula or re.search(r"[=+*/×÷^²³√]", text):
        concerns.append("请核对数学符号、分数和上下标")
    if data.get("handwritten") or "[待核对]" in text:
        concerns.append("手写或模糊内容需要人工核对")
    mixed_positions = {i for match in re.finditer(r"\b[A-Za-z]*[a-z][A-Z][A-Za-z]*\b",text)
                       for i in range(match.start(),match.end())}
    if "\n" not in text and len(compact)>2 and (formula or mixed_positions):
        with Image.open(BytesIO(raw)) as original:
            gray = ImageOps.grayscale(ImageOps.exif_transpose(original))
            gray.thumbnail((1200, 300))
        boxes = _ink_boxes(gray)
        if len(boxes) == len(compact):
            chars = list(text)
            indices = [i for i,c in enumerate(chars) if not c.isspace()]
            heights = [b[3]-b[1] for c,b in zip(compact,boxes) if c in "acemnorsuvwxz"]
            caps = [b[3]-b[1] for c,b in zip(compact,boxes) if c in "bdfhkl"]
            for i in range(1, len(boxes)):
                x,y,right,end = boxes[i]
                if formula and compact[i]=="一" and 0<i<len(boxes)-1 and right-x>=3.5*(end-y):
                    chars[indices[i]]="-"
                if (indices[i] in mixed_positions and compact[i] in "ACEMNORSUVWXZ" and indices[i]>0 and text[indices[i]-1].isalpha()
                        and len(heights)>=3 and caps and median(caps)>median(heights)*1.22
                        and abs(end-y-median(heights))<=max(1,median(heights)*0.08)):
                    chars[indices[i]]=compact[i].lower()
                if not compact[i].isdigit() or not re.fullmatch(r"[A-Za-z0-9)]", compact[i-1]):
                    continue
                left, top, right, bottom = boxes[i-1]
                x, y, _, end = boxes[i]
                height = bottom-top
                if (height >= 10 and y < top and end < bottom-height*0.32
                        and end-y < height*0.92 and x-right < max(3, (right-left)*0.55)):
                    chars[indices[i]] = chars[indices[i]].translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹"))
            text = "".join(chars)
    return {"text": text.strip(), "engine": str(data.get("engine") or ""),
            "confidence": confidence, "requires_review": bool(concerns), "review_reasons": concerns}


def recognize_photo(settings, filename: str, content_base64: str) -> dict:
    from PIL import Image, UnidentifiedImageError
    extension = Path(filename).suffix.lower() if isinstance(filename, str) else ""
    expected = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG"}.get(extension)
    if not expected:
        raise BadRequest("请选择 JPG 或 PNG 图片")
    if not isinstance(content_base64, str) or not content_base64:
        raise BadRequest("没有可识别的图片")
    if len(content_base64) > (MAX_IMAGE_BYTES + 2) // 3 * 4:
        raise BadRequest("图片不能超过 3 MB")
    try:
        image_bytes = base64.b64decode(content_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise BadRequest("图片编码无效") from exc
    try:
        with Image.open(BytesIO(image_bytes), formats=["JPEG", "PNG"]) as image:
            if image.format != expected:
                raise BadRequest("图片实际格式与扩展名不一致")
            if image.width * image.height > MAX_PIXELS:
                raise BadRequest("图片最多支持 2000 万像素，请裁剪题目区域后重试")
            if getattr(image, "n_frames", 1) > 1:
                raise BadRequest("请选择单帧题目图片")
            image.verify()
        with Image.open(BytesIO(image_bytes), formats=[expected]) as image:
            image.load()
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise BadRequest("无法读取图像内容，请重新选择有效的 JPG 或 PNG 图片") from exc

    result = Center(settings).post("/api/vision/ocr", settings.token,
                                   json={"image_base64": content_base64, "prompt": PROMPT}, timeout=125)
    data = result.data or {}
    text = data.get("text")
    if not result.ok or not isinstance(text, str) or not text.strip():
        text = windows_text(image_bytes, extension) or _short_formula(image_bytes)
        if not text:
            if not result.ok:
                raise AppError(502, "vision_unavailable", (result.error or "视觉服务不可用")+"。请参照原图手动录题")
            raise AppError(502, "vision_empty", "没有识别出文字，可参照原图手动录题")
        data = {"engine": "Windows 本机 OCR"}
    return review_text(image_bytes, data, text.strip())
