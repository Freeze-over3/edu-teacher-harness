"""Render bounded question diagrams from model-provided data, without external resources."""
from io import BytesIO
from math import isfinite
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from app.core.errors import AppError


def render(spec):
    def invalid():
        raise AppError(502, "invalid_figure", "模型返回的题图不完整，请重新生成这道题。")

    def number(value, low, high):
        if type(value) not in (int, float) or not isfinite(value) or not low <= value <= high:
            invalid()
        return value

    def label(value, limit):
        if not isinstance(value, str) or not 1 <= len(value.strip()) <= limit:
            invalid()
        return value.strip()

    if not isinstance(spec, dict):
        invalid()
    canvas = Image.new("RGB", (640, 288), "white")
    draw = ImageDraw.Draw(canvas)
    ink = "#202b32"
    font = ImageFont.load_default()
    for name in ("C:/Windows/Fonts/msyh.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "DejaVuSans.ttf"):
        try:
            font = ImageFont.truetype(name, 18)
            break
        except OSError:
            continue
    if spec.get("kind") == "number_line":
        low, high = number(spec.get("min"), -1000, 1000), number(spec.get("max"), -1000, 1000)
        if not all(float(x).is_integer() for x in (low, high)) or not 1 <= high-low <= 16:
            invalid()
        marks = spec.get("marks", [])
        if not isinstance(marks, list) or len(marks)>6:
            invalid()
        x = lambda v: 42 + (v-low)*550/(high-low)
        draw.line((25,150,618,150),fill=ink,width=3)
        draw.polygon([(619,150),(606,144),(606,156)],fill=ink)
        for tick in range(int(low),int(high)+1):
            px=x(tick)
            draw.line((px,145,px,156),fill=ink,width=2)
            draw.text((px,163),str(tick),font=font,fill=ink,anchor="mt")
        for mark in marks:
            if not isinstance(mark,dict):
                invalid()
            px=x(number(mark.get("at"),low,high))
            draw.ellipse((px-5,145,px+5,155),fill=ink)
            draw.text((px,133),label(mark.get("label"),4),font=font,fill=ink,anchor="mb")
    elif spec.get("kind")=="bar":
        bars=spec.get("bars")
        if not isinstance(bars,list) or not 2<=len(bars)<=6 or any(not isinstance(b,dict) for b in bars):
            invalid()
        values=[number(b.get("value"),0,1000000) for b in bars]
        if not max(values):
            invalid()
        draw.line((42,230,612,230),fill=ink,width=2)
        for i,(bar,value) in enumerate(zip(bars,values)):
            cx=42+(i+0.5)*560/len(bars)
            top=228-166*value/max(values)
            draw.rectangle((cx-18,top,cx+18,228),fill="#46796f")
            draw.text((cx,top-5),f"{value:g}",font=font,fill=ink,anchor="mb")
            draw.text((cx,239),label(bar.get("label"),5),font=font,fill=ink,anchor="mt")
        draw.text((36,15),label(spec.get("unit"),10),font=font,fill=ink)
    else:
        invalid()
    image=BytesIO()
    canvas.save(image,"PNG")
    return image.getvalue()

