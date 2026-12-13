#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把构建好的课件 HTML 导成 PPTX。

做法：每页截图铺满一张 16:9 幻灯片——排版 1:1 还原，能放映、能打印、能调页序。
题目页会多拍一张"答案态"（答案显形、揭示按钮隐去），有 data-timeline 的页可用 --steps 拆帧。

用法：
  py scripts\\export_pptx.py 成品.html
  py scripts\\export_pptx.py 成品.html --out 课件.pptx --steps
  py scripts\\export_pptx.py 成品.html --keep-png _pptx_png

依赖：python-pptx（`py -m pip install python-pptx`）。没有它时仍会把每页 PNG 输出到
`--keep-png` 目录，老师可以直接拖进 PowerPoint。
"""
import argparse
import os
import re
from html.parser import HTMLParser
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SLIDE_W_IN = 13.333
SLIDE_H_IN = 7.5
STAGE_W, STAGE_H = 1280, 720

EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]

EXPORT_CSS = """
html, body { width: %dpx; height: %dpx; overflow: hidden; margin: 0; background: #fff; }
#stage { position: absolute !important; left: 0 !important; top: 0 !important;
         transform: none !important; margin: 0 !important; }
""" % (STAGE_W, STAGE_H)

SET_PAGE = """
<script>
window.addEventListener('load', function () {
  setTimeout(function () {
    try {
      window.DECK.go(%(page)d);
      for (var k = 0; k < %(step)d; k++) { window.DECK.step(1); }
      %(reveal)s
    } catch (e) {}
    document.documentElement.setAttribute('data-ready', '1');
  }, 120);
});
</script>
"""

# 答案态：把"下一步"点到头、把揭示按钮全点开、选项点一个再提交
REVEAL_JS = """
      var act = document.querySelector('.sl.active') || document;
      var host = act.querySelector('[data-steps]');
      var nb = act.querySelector('[data-step-next]');
      if (host && nb) {
        var max = Number(host.dataset.steps) || 0;
        for (var q = 0; q < max; q++) { nb.click(); }   // 点到底，不能点多（会循环回开头）
      }
      act.querySelectorAll('[data-toggle]').forEach(function (b) {
        if (b.getAttribute('aria-pressed') !== 'true' && !b.classList.contains('on')) { b.click(); }
        b.style.display = 'none';          // 答案页上不留死按钮
      });
      var picks = act.querySelectorAll('[data-pick]');
      if (picks.length) { picks[0].click(); }
      act.querySelectorAll('[data-submit]').forEach(function (b, i) { if (i === 0) b.click(); });
"""


def find_browser():
    for p in EDGE_CANDIDATES:
        if os.path.exists(p):
            return p
    raise SystemExit("[pptx] 找不到 Edge/Chrome，无法截图。可用 --browser 指定路径。")


def parse_slides(html):
    """粗解析出每页：标题、正文段落、讲稿。够用即可（不做 DOM 解析）。"""
    slides = []
    for m in re.finditer(r'<section\b([^>]*\bclass="sl[^"]*"[^>]*)>(.*?)</section>', html, re.S):
        attrs, body = m.group(1), m.group(2)

        def attr(name):
            mm = re.search(name + r'\s*=\s*"([^"]*)"', attrs)
            return mm.group(1) if mm else ""

        title = ""
        tm = re.search(r'<h1[^>]*>(.*?)</h1>|<h2[^>]*>(.*?)</h2>', body, re.S)
        if tm:
            title = tm.group(1) or tm.group(2) or ""
        title = strip_tags(title)

        texts = collect_texts(body)
        if title:
            texts = [t for t in texts if t != title]
        texts = texts[:8]

        slides.append({
            "title": title,
            "texts": texts,
            "notes": strip_tags(attr("data-notes")).strip(),
            "layout": attr("data-layout"),
            "steps": read_steps(body),
            "has_reveal": bool(re.search(r"data-(?:toggle|pick|submit)\s*[=>]", body)),
        })
    return slides


SKIP_CLASSES = {"tl-step", "kicker", "frac", "chip", "tag", "badge", "hint"}


class _TextCollector(HTMLParser):
    """把一页正文里的文字块按文档顺序抽出来（p/li/div.nX），跳过装饰元素"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items = []
        self.buf = None
        self.depth = 0
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("br", "img", "hr", "input", "meta", "link"):
            if tag == "br" and self.buf is not None:
                self.buf.append(" ")
            return
        cls = (dict(attrs).get("class") or "").split()
        if self.skip:
            self.skip += 1
            return
        if any(c in SKIP_CLASSES for c in cls):
            self.skip = 1
            return
        is_target = tag in ("p", "li") or (tag == "div" and cls and re.fullmatch(r"n\d", cls[0]))
        if is_target and self.buf is None:
            self.buf = []
            self.depth = 1
        elif self.buf is not None:
            self.depth += 1

    def handle_endtag(self, tag):
        if self.skip:
            self.skip -= 1
            return
        if self.buf is None:
            return
        self.depth -= 1
        if self.depth <= 0:
            t = re.sub(r"\s+", " ", "".join(self.buf)).strip()
            if t and re.fullmatch(r"\d+\s*/\s*\d+", t) is None and t not in self.items:
                self.items.append(t)
            self.buf = None

    def handle_data(self, data):
        if self.buf is not None and not self.skip:
            self.buf.append(data)


def collect_texts(body):
    c = _TextCollector()
    try:
        c.feed(body)
        c.close()
    except Exception:
        return []
    return c.items


def read_steps(body):
    """这页有几段过程演示（data-timeline / data-steps）"""
    m = re.search(r'data-(?:steps|timeline)\s*=\s*"(\d+)"', body)
    return int(m.group(1)) if m else 0


def strip_tags(s):
    import html as _html
    s = s or ""
    s = re.sub(r"<br\s*/?>", " ", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = _html.unescape(s)
    s = s.replace("\u00a0", " ")
    return re.sub(r"\s+", " ", s).strip()


def shoot(browser, deck_html, page, out_png, scale, step=0, reveal=False, extra_wait=0.0):
    inject = "<style>%s</style>%s" % (
        EXPORT_CSS,
        SET_PAGE % {"page": page, "step": step, "reveal": REVEAL_JS if reveal else ""})
    html = deck_html.replace("</body>", inject + "</body>")
    tmpdir = tempfile.mkdtemp(prefix="pptxexp_")
    try:
        f = Path(tmpdir) / "p.html"
        f.write_text(html, encoding="utf-8")
        prof = Path(tmpdir) / "profile"
        cmd = [browser, "--headless=new", "--disable-gpu", "--hide-scrollbars",
               "--no-first-run", "--no-default-browser-check",
               "--force-device-scale-factor=%d" % scale,
               "--window-size=%d,%d" % (STAGE_W, STAGE_H),
               "--virtual-time-budget=%d" % int(2200 + extra_wait * 1000),
               "--user-data-dir=%s" % prof,
               "--screenshot=%s" % out_png,
               f.as_uri()]
        subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if not os.path.exists(out_png):
            raise SystemExit("[pptx] 第 %d 页截图失败" % (page + 1))
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("html")
    ap.add_argument("--out", help="输出 pptx 路径（默认与 html 同名）")
    ap.add_argument("--scale", type=int, default=2, help="截图倍率，2=2560×1440")
    ap.add_argument("--keep-png", help="把每页 PNG 留在这个目录")
    ap.add_argument("--steps", action="store_true",
                    help="把过程演示拆成多张，折纸这类分步页在 PPTX 里也能逐步讲")
    ap.add_argument("--no-reveals", dest="reveals", action="store_false",
                    help="不生成答案页（默认每题会多出一张点开答案的幻灯片）")
    ap.add_argument("--browser", help="Edge/Chrome 可执行文件路径")
    args = ap.parse_args()

    src = Path(args.html).resolve()
    if not src.exists():
        raise SystemExit("[pptx] 找不到 %s" % src)
    deck = src.read_text(encoding="utf-8")
    slides = parse_slides(deck)
    if not slides:
        raise SystemExit("[pptx] 这个 HTML 里没解析到 <section class=\"sl\">")

    out = Path(args.out) if args.out else src.with_suffix(".pptx")
    out = out.resolve()
    png_dir = Path(args.keep_png).resolve() if args.keep_png else None
    work = png_dir or Path(tempfile.mkdtemp(prefix="pptxpng_"))
    work.mkdir(parents=True, exist_ok=True)

    browser = args.browser or find_browser()

    try:
        from pptx import Presentation
        from pptx.util import Inches, Pt
    except ImportError:
        print("[pptx] 缺 python-pptx，先把 PNG 全导出来（可直接拖进 PowerPoint）：")
        for i in range(len(slides)):
            png = work / ("p%02d.png" % (i + 1))
            shoot(browser, deck, i, str(png), args.scale)
            print("[pptx]   %s" % png)
        print("[pptx] 装一次依赖再跑，就能直接出 .pptx：  py -m pip install python-pptx")
        return 2

    # ---------- 1) 截图：每题 → 题干帧 (+ 分步帧) + 答案帧 ----------
    frames = []
    for i, sl in enumerate(slides):
        frames.append((i, 0, False))
        if args.steps:
            for k in range(1, sl["steps"] + 1):
                frames.append((i, k, False))
        if args.reveals and sl["has_reveal"]:
            frames.append((i, sl["steps"], True))

    pngs = []
    for i, k, rev in frames:
        tag = "%d%s" % (k, "_ans" if rev else "")
        png = work / ("p%02d_%s.png" % (i + 1, tag))
        shoot(browser, deck, i, str(png), args.scale, step=k, reveal=rev)
        pngs.append(png)
    n_ans = sum(1 for f in frames if f[2])
    print("[pptx] 截图 %d 张（%d×%d%s%s）"
          % (len(pngs), STAGE_W * args.scale, STAGE_H * args.scale,
             "，含过程演示拆帧" if args.steps else "",
             "，含答案页 %d 张" % n_ans if n_ans else ""))

    # ---------- 2) 拼成 16:9 幻灯片 ----------
    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W_IN)
    prs.slide_height = Inches(SLIDE_H_IN)
    blank = prs.slide_layouts[6]
    for (i, k, rev), png in zip(frames, pngs):
        s = prs.slides.add_slide(blank)
        s.shapes.add_picture(str(png), 0, 0,
                             width=prs.slide_width, height=prs.slide_height)
        note = slides[i]["notes"]
        if rev:
            note = "（答案）" + (note or "")
        elif k:
            note = ("（第 %d 步）" % k) + (note or "")
        if note:
            s.notes_slide.notes_text_frame.text = note
    prs.save(str(out))
    made = [(out, len(frames))]

    # ---------- 3) 复核 ----------
    for f, expect in made:
        check = Presentation(str(f))
        n = len(check.slides)
        pics = sum(1 for s in check.slides for sh in s.shapes if sh.shape_type == 13)
        notes = sum(1 for s in check.slides if s.has_notes_slide and s.notes_slide.notes_text_frame.text.strip())
        print("[pptx] %s：%d 页（源 %d 页）｜图片 %d 张｜讲稿 %d 页｜%.2f×%.2f in｜%.1f MB"
              % (f.name, n, expect, pics, notes,
                 check.slide_width / 914400, check.slide_height / 914400,
                 f.stat().st_size / 1048576.0))
        if n != expect:
            raise SystemExit("[pptx] 页数对不上（%d != %d），导出失败" % (n, expect))

    if not args.keep_png and work.exists():
        pass  # 保留 PNG 也无害，交给系统临时目录回收
    return 0


if __name__ == "__main__":
    sys.exit(main())
