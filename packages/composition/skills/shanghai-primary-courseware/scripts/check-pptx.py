"""Check an exported course against its manuscript and optional Office-rendered PDF."""
import argparse
import json
import re
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

parser = argparse.ArgumentParser(description="逐页核对可编辑文本、图片数量、教师备注、用时和实际投影文字。")
parser.add_argument("manuscript", type=Path)
parser.add_argument("pptx", type=Path)
parser.add_argument("--pdf", type=Path, help="使用 PowerPoint 或 LibreOffice 从同一份 PPTX 导出的 PDF")
parser.add_argument("--full-lesson", action="store_true", help="核对完整课的封面年级、学科、课题及学生目标")
args = parser.parse_args()
lesson = json.loads(args.manuscript.read_text("utf-8-sig"))
slides = lesson["slides"]

def normalize(text):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text))

def check(ok, page, issue):
    if not ok:
        raise SystemExit(f"第{page}页 {issue}" if page else issue)

rendered = None
if args.pdf:
    import pymupdf
    with pymupdf.open(args.pdf) as doc:
        check(len(doc) == len(slides), 0, "PDF与内容稿页数不同")
        rendered = [normalize(page.get_text()) for page in doc]

with ZipFile(args.pptx) as deck:
    check(deck.testzip() is None, 0, "PPTX文件损坏")
    members = deck.namelist()
    count = sum(bool(re.fullmatch(r"ppt/slides/slide\d+\.xml", n)) for n in members)
    check(count == len(slides), 0, "PPTX与内容稿页数不同")
    minutes = 0
    for i, slide in enumerate(slides, 1):
        xml = ET.fromstring(deck.read(f"ppt/slides/slide{i}.xml"))
        note = ET.fromstring(deck.read(f"ppt/notesSlides/notesSlide{i}.xml"))
        native = normalize("".join(n.text or "" for n in xml.findall(".//{*}t")))
        if args.full_lesson and i == 1:
            for key, label in (("grade", "年级"), ("subject", "学科"), ("title", "课题"), ("coverGoal", "学生目标")):
                value = normalize(lesson.get(key, "")).replace("’", "'")
                check(value and value in native.replace("’", "'"), i, f"封面未显示{label}")
                if rendered is not None:
                    check(value in rendered[0].replace("’", "'"), i, f"实际投影缺少{label}")
        notes = normalize("".join(n.text or "" for n in note.findall(".//{*}t")))
        elements = slide["scene"]
        images = sum(el["type"] == "image" for el in elements)
        check(len(xml.findall(".//{*}pic")) == images, i, "图片数量不同")
        for el in elements:
            if el["type"] == "text":
                for line in el["text"].splitlines():
                    check(normalize(line) in native, i, f"PPT可编辑文本缺少 {line}")
                    if rendered is not None:
                        check(normalize(line) in rendered[i-1], i, f"PDF投影文本缺少 {line}")
        for field in ("notes", "answer"):
            if slide.get(field):
                check(normalize(slide[field]) in notes, i, f"教师区内容与稿件不同 {field}")
        if slide.get("minutes") is not None:
            duration = slide["minutes"]
            minutes += duration
            note_lines = [line for n in note.findall(".//{*}t") for line in (n.text or "").splitlines()]
            check(any(v.strip() == f"{duration:g} 分钟" for v in note_lines), i, "教师备注用时不符")
    if lesson.get("minutes") is not None:
        check(abs(minutes - lesson["minutes"]) < .0001, 0, "逐页用时之和与总课时不符")
print(f"{lesson['title']} · {len(slides)}页 · {minutes:g}分钟 · PPTX检查通过" + ("，PDF投影文字已核对" if rendered is not None else ""))
