#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""shot.py —— 把指定页拍成 PNG，自己睁眼看一遍

qa_deck 管结构、qa_render 管量尺寸，但"这页好不好看"只有眼睛能判。
本脚本用 Edge/Chrome 无头模式逐页截图，默认拍封面 + 过程演示页 + 一张卡片页。

用法：
    py shot.py 课件.html                      # 自动挑 4 页，输出到 ./_shots
    py shot.py 课件.html --pages 1,6,12       # 指定页（1 起）
    py shot.py 课件.html --all                # 全拍
    py shot.py 课件.html --scale 2            # 2 倍图，看细节
"""

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
]


def find_browser():
    for c in EDGE_CANDIDATES:
        if Path(c).is_file():
            return c
    raise SystemExit("找不到 Edge/Chrome，无法截图")


def auto_pages(raw):
    """默认挑：封面、第一张过程演示页、第一张卡页、最后一页。"""
    secs = list(re.finditer(r'<section\b([^>]*\bclass\s*=\s*"[^"]*\bsl\b[^"]*"[^>]*)>(.*?)</section>',
                            raw, re.S | re.I))
    if not secs:
        return [1]
    picks = [1]
    for i, m in enumerate(secs, 1):
        if i != 1 and ("data-timeline" in m.group(2) or "data-steps" in m.group(2)):
            picks.append(i)
            break
    for i, m in enumerate(secs, 1):
        if re.search(r'class="[^"]*\bcards[34]\b', m.group(2)):
            picks.append(i)
            break
    if len(secs) > 1:
        picks.append(len(secs))
    out = []
    for p in picks:
        if p not in out:
            out.append(p)
    return out


def main():
    ap = argparse.ArgumentParser(description="把课件指定页截成 PNG")
    ap.add_argument("deck", type=Path)
    ap.add_argument("--pages", default="", help="页码，逗号分隔，从 1 开始")
    ap.add_argument("--all", action="store_true", help="全部页都拍")
    ap.add_argument("--out", default="_shots", help="输出目录")
    ap.add_argument("--scale", type=int, default=1, help="像素倍率（1 或 2）")
    ap.add_argument("--width", type=int, default=1320)
    ap.add_argument("--height", type=int, default=780)
    args = ap.parse_args()

    if not args.deck.is_file():
        raise SystemExit("文件不存在：%s" % args.deck)
    raw = args.deck.read_text(encoding="utf-8", errors="replace")
    n = len(re.findall(r'<section\b[^>]*\bclass\s*=\s*"[^"]*\bsl\b', raw, re.I))

    if args.all:
        pages = list(range(1, n + 1))
    elif args.pages:
        pages = [int(x) for x in re.split(r"[,\s]+", args.pages.strip()) if x]
    else:
        pages = auto_pages(raw)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    browser = find_browser()
    tmp = Path(tempfile.mkdtemp(prefix="shot-"))

    for p in pages:
        if not 1 <= p <= n:
            print("跳过第 %s 页（共 %d 页）" % (p, n))
            continue
        inject = ("<script>window.addEventListener('load',function(){"
                  "setTimeout(function(){window.DECK&&window.DECK.go(%d);},60);});</script>" % (p - 1))
        one = tmp / ("p%d.html" % p)
        one.write_text(raw.replace("</body>", inject + "</body>"), encoding="utf-8")
        png = out / ("p%02d.png" % p)
        cmd = [browser, "--headless=new", "--disable-gpu", "--hide-scrollbars",
               "--no-first-run", "--force-device-scale-factor=%d" % args.scale,
               "--window-size=%d,%d" % (args.width, args.height),
               "--virtual-time-budget=2000",
               "--user-data-dir=" + str(tmp / ("prof%d" % p)),
               "--screenshot=" + str(png.resolve()), one.resolve().as_uri()]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if png.is_file():
            print("已截图 %s（%.0f KB）" % (png, png.stat().st_size / 1024))
        else:
            print("第 %d 页截图失败：%s" % (p, (r.stderr or "")[-200:]))
    print("输出目录：%s" % out.resolve())
    return 0


if __name__ == "__main__":
    sys.exit(main())
