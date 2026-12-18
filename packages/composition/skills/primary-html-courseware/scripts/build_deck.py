#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_deck.py —— 把课件片段拼成单文件 HTML（引擎由本脚本注入，模型不碰）

为什么要有这一步：
    课件的翻页、讲稿、时间轴、互动这些"引擎"代码是固定的，交给模型每次手写
    必然出现三种事故：引擎被改坏、动画写一半、样式和引擎互相打架。
    所以模型只写"每页是什么"，引擎由本脚本从 assets/ 内联进来。
    产物仍然是**一个 .html 文件**，双击即用，可以拷到 U 盘带去教室。

用法：
    py build_deck.py slides/分数.html --title "分数的初步认识" \
        --preset candy --stage mid --out "分数的初步认识-课件.html"

    py build_deck.py slides/分数.html --title "..." --names "张小明,李小红,王小雨"

片段文件的写法：
    <style> 只写这一课特有的东西（比如月饼切块），公共组件在 kit.css 里 </style>
    <section class="sl" data-title="..." data-duration="2" data-layout="lr" data-notes="..."> ... </section>
    <script> 只写只属于这一课的代码 </script>
    <style>/<script> 放哪都行，会被抽出来分别塞进 <head> 和文末。
"""

import argparse
import base64
import re
import sys
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"

# 风格包：一个包 = 一套完整气质（颜色/字体/圆角/阴影/标题政策/卡片性格）。
# 名字必须与 kit.css 里 html[data-preset="..."] 的选择器一致。
PRESETS = {
    "candy": "糖果·暖橙奶油 —— 低中年级通用，亲和",
    "chalk": "黑板·墨绿粉笔 —— 中高年级，久看不累",
    "nature": "草木·自然绿 —— 科学、自然、劳动",
    "paper": "宣纸·宋体墨色 —— 语文、古诗词",
    "picturebook": "绘本·奶油楷体 —— 低年级语文、绘本",
    "craft": "手作·粗边硬影 —— 美术、劳动、活动课",
    "editorial": "报纸·编辑风 —— 高年级语文、道法、历史",
    "studio": "极简·专注白 —— 数学、信息、复习课",
    "noir": "深色·技术感 —— 科学、信息、专题课",
    "bloom": "渐变·柔彩 —— 美术、音乐、班会",
}

# 主题背景插画（assets/motifs/*.svg，离线矢量，按主题选一张作底图，不替代页内图示）
MOTIFS = {
    "none": "无主题背景（保持纯风格包底纹）",
    "autumn": "秋叶与风——写秋、思念、丰收",
    "rain": "细雨与涟漪——写雨、江南、自然观察",
    "blossom": "花瓣与花枝——春天、花草、艺术",
    "moon": "月夜与云——古诗词、夜晚、思乡",
    "ink": "水墨远山与竹叶——古诗文、历史、传统文化",
    "grid": "方格纸与几何图形——数学、信息科技、复习",
    "forest": "枝叶与林线——科学、生物、自然、劳动",
    "books": "书页与文具——英语、阅读、名著、语文常规课",
    "waves": "水波与气泡——地理、海洋、体育、活动课",
    "stars": "星点与轨道——科学、天文、信息科技、拓展课",
}

SEC_RE = re.compile(r"<section\b", re.I)
SEC_END_RE = re.compile(r"</section\s*>", re.I)
ATTR_RE = re.compile(r'([\w:-]+)\s*=\s*"([^"]*)"')

LAYOUTS = {
    "c": "居中：一句话、核心结论、公式",
    "lr": "左右分栏：左边讲、右边看（最常用）",
    "rhost": "右主栏：左边窄栏放步骤/题面，右边大图",
    "host": "宿主版式：全页就是一张可交互/可演示的大图",
    "tb": "上下：主区在上、底部说明在下（1fr auto）",
    "bt": "上下：顶部提示条在上、主区在下（auto 1fr）",
    "rows2": "两行：两个并列观点",
    "cards3": "三张并列卡",
    "cards4": "四张并列卡",
    "quad": "四宫格：四象限/四种情况",
}

STAGE_LIMITS = {  # 与 qa_deck.py 保持一致；body 只算 .bd 里的字，页眉页脚不算
    "low": dict(title=12, body=34, total=50),
    "mid": dict(title=14, body=60, total=80),
    "high": dict(title=16, body=90, total=110),
}

# 课型：输入不一定是"一节课的教案"。习题讲评、复习、微课模块、单页练习卡，
# 页数与时长都不同，硬套 40 分钟教案的规矩会把微课逼成注水课。
KINDS = {
    "lesson":   dict(label="新授课", pages=(8, 26), total=(25, 50), layouts=4,
                     demos=6, timeline=True, cover=True),
    "exercise": dict(label="习题讲评", pages=(5, 24), total=(15, 50), layouts=3,
                     demos=8, timeline=True, cover=True),
    "review":   dict(label="复习课", pages=(5, 22), total=(15, 45), layouts=3,
                     demos=8, timeline=True, cover=True),
    "micro":    dict(label="微课模块", pages=(3, 12), total=(3, 20), layouts=2,
                     demos=4, timeline=False, cover=False),
    "card":     dict(label="单页练习", pages=(1, 4), total=(1, 15), layouts=1,
                     demos=0, timeline=False, cover=False),
}

BANNED = [
    (r"https?://", "外链资源（课件必须离线可用）"),
    (r"<link\b", "外部样式表"),
    (r"<img\b", "图片文件（改用 CSS/SVG 画）"),
    (r"<iframe\b", "iframe"),
    (r"@import", "CSS @import"),
    (r"cdn\.", "CDN"),
    (r"\bclamp\(", "clamp()（老投影仪不支持）"),
    (r"overflow-y\s*:\s*auto", "overflow-y:auto（投影上滚动条会毁版面）"),
]


def die(msg):
    print("[build] 错误：" + msg, file=sys.stderr)
    sys.exit(2)


def read(path):
    p = Path(path)
    if not p.is_file():
        die("找不到片段文件：%s" % p)
    return p.read_text(encoding="utf-8-sig")


def strip_blocks(src):
    """抽出 <style>/<script>，并把外壳标签剥掉，只留 section 列表。"""
    styles = re.findall(r"<style[^>]*>(.*?)</style\s*>", src, re.S | re.I)
    scripts = re.findall(r"<script[^>]*>(.*?)</script\s*>", src, re.S | re.I)
    body = re.sub(r"<style[^>]*>.*?</style\s*>", "", src, flags=re.S | re.I)
    body = re.sub(r"<script[^>]*>.*?</script\s*>", "", body, flags=re.S | re.I)
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    body = re.sub(r"(?is)<!DOCTYPE[^>]*>", "", body)
    body = re.sub(r"(?is)<(html|head|body)\b[^>]*>", "", body)
    body = re.sub(r"(?is)</(html|head|body)\s*>", "", body)
    return [s.strip() for s in styles], [s.strip() for s in scripts], body


def split_sections(body):
    """按 <section 深度切分；不依赖非贪婪正则，避免嵌套 section 时切错。"""
    out, depth, start = [], 0, None
    pos = 0
    while True:
        m_open = SEC_RE.search(body, pos)
        m_close = SEC_END_RE.search(body, pos)
        if not m_open and not m_close:
            break
        if m_open and (not m_close or m_open.start() < m_close.start()):
            if depth == 0:
                start = m_open.start()
            depth += 1
            pos = m_open.end()
        else:
            depth -= 1
            pos = m_close.end()
            if depth == 0 and start is not None:
                out.append(body[start:pos])
                start = None
    return out


def attrs_of(tag_text):
    head = tag_text[: tag_text.find(">") + 1]
    return dict(ATTR_RE.findall(head))


def check_slide(i, sec):
    head = sec[: sec.find(">") + 1]
    a = attrs_of(head)
    n = i + 1
    for key in ("data-title", "data-duration", "data-layout", "data-notes"):
        if not a.get(key):
            die("第 %d 页缺少 %s" % (n, key))
    if "sl" not in a.get("class", "").split():
        die('第 %d 页的 class 里必须有 "sl"' % n)
    if a["data-layout"] not in LAYOUTS:
        die("第 %d 页 data-layout=%r 不在白名单：%s"
            % (n, a["data-layout"], "/".join(LAYOUTS)))
    try:
        dur = int(a["data-duration"])
    except ValueError:
        die("第 %d 页 data-duration 必须是整数" % n)
    if not 1 <= dur <= 9:
        die("第 %d 页 data-duration 应为 1–9 分钟，实际 %s" % (n, a["data-duration"]))
    if len(a["data-notes"].strip()) < 30:
        die("第 %d 页 data-notes 太短（%d 字），老师照着念不了（≥30 字）"
            % (n, len(a["data-notes"])))
    for cls in ("hd", "bd"):
        if not re.search(r'class="[^"]*\b%s\b' % cls, sec):
            die('第 %d 页缺少 <div class="%s"> 结构（每页必须有页眉 .hd 和页身 .bd，'
                '页脚 .ft 可选）' % (n, cls))
    m = re.search(r'<div class="([^"]*\bbd\b[^"]*)"', sec)
    if m:
        got = [c for c in m.group(1).split() if c != "bd"]
        if a["data-layout"] not in got:
            die('第 %d 页 data-layout="%s" 与正文 <div class="%s"> 不一致；'
                '版式类只能有一个，且要和 data-layout 相同'
                % (n, a["data-layout"], " ".join(m.group(1).split())))
    return a, dur


def main():
    ap = argparse.ArgumentParser(description="把课件片段拼成单文件 HTML")
    ap.add_argument("fragment", help="片段文件（若干 <section class='sl'>）")
    ap.add_argument("--title", required=True, help="课件名，写进 <title>")
    ap.add_argument("--subject", default="", help="学科，如 数学")
    ap.add_argument("--grade", default="", help="学段，如 三年级")
    ap.add_argument("--preset", default="candy", choices=list(PRESETS),
                    help="风格包：" + "；".join(f"{k}={v}" for k, v in PRESETS.items()))
    ap.add_argument("--stage", default="mid", choices=["low", "mid", "high"])
    ap.add_argument("--motif", default="none", choices=list(MOTIFS),
                    help="主题背景插画：" + "；".join(f"{k}={v}" for k, v in MOTIFS.items()))
    ap.add_argument("--kind", default="lesson", choices=list(KINDS),
                    help="课型：lesson 新授 / exercise 习题讲评 / review 复习 / micro 微课 / card 单页练习")
    ap.add_argument("--names", default="", help="点名名单，逗号分隔")
    ap.add_argument("--out", required=True, help="输出文件名")
    ap.add_argument("--assets", default=str(ASSETS), help="kit 资源目录")
    ap.add_argument("--report", action="store_true", help="只打印页面清单与字数，不生成文件")
    args = ap.parse_args()

    assets = Path(args.assets)
    for name in ("kit.css", "kit.js", "shell.html"):
        if not (assets / name).is_file():
            die("资源缺失：%s" % (assets / name))

    src = read(args.fragment)
    styles, scripts, body = strip_blocks(src)

    sections = split_sections(body)
    if not sections:
        die("片段里没有 <section class='sl'>")
    kind = KINDS[args.kind]
    lo, hi = kind["pages"]
    if not lo <= len(sections) <= hi:
        die("%s应有 %d–%d 页，实际 %d 页（课型不对就换 --kind）"
            % (kind["label"], lo, hi, len(sections)))

    pages, total, layouts = [], 0, []
    for i, sec in enumerate(sections):
        a, dur = check_slide(i, sec)
        body_only = re.sub(r"(?is)<header\b.*?</header\s*>", "", sec)
        body_only = re.sub(r"(?is)<footer\b.*?</footer\s*>", "", body_only)
        # 学生要读的字：去掉按钮文字和默认藏起来的内容（那是点击后才出现的）
        body_only = re.sub(r"(?is)<button\b.*?</button\s*>", "", body_only)
        body_only = re.sub(r'(?is)<(\w+)\b[^>]*\bhidden\b[^>]*>.*?</\1\s*>', "", body_only)
        plain = re.sub(r"<[^>]+>", "", body_only)
        plain = re.sub(r"\s+", "", plain)
        pages.append((i + 1, a["data-title"], dur, a["data-layout"], len(plain)))
        total += dur
        layouts.append(a["data-layout"])

    bad = [b for b, why in BANNED if re.search(b, src, re.I)]
    if bad:
        why = [w for b, w in BANNED if re.search(b, src, re.I)]
        die("片段里有不允许的东西：" + "；".join(why))

    # 版式节奏：相邻不重复、全课至少 N 种、过程演示按页数配比
    if kind["layouts"] > 1:
        for i in range(1, len(layouts)):
            if layouts[i] == layouts[i - 1]:
                die("第 %d、%d 页版式都是 %s，连续同版式会显得呆板"
                    % (i, i + 1, layouts[i]))
    if len(set(layouts)) < kind["layouts"]:
        die("%s只用了 %d 种版式（至少 %d 种）：%s"
            % (kind["label"], len(set(layouts)), kind["layouts"],
               "、".join(sorted(set(layouts)))))
    if kind["cover"] and layouts[0] != "c":
        die("第 1 页应当是 c（封面）：第一页就把课题亮出来")
    timeline_pages = len(re.findall(r'data-(?:timeline|steps)="\d+"', body))
    min_demos = max(1, round(len(pages) / kind["demos"])) if kind["demos"] else 0
    tl_key = len(re.findall(r'data-timeline="\d+"', body))
    if kind["timeline"] and tl_key < 1:
        die("至少要有一页用 data-timeline（键盘 →/← 逐步），data-steps 只能按钮驱动")
    if min_demos and timeline_pages < min_demos:
        die("%s只有 %d 处过程演示（data-timeline / data-steps），%d 页至少 %d 处"
            % (kind["label"], timeline_pages, len(pages), min_demos))

    lim = STAGE_LIMITS[args.stage]
    for n, title, dur, layout, chars in pages:
        if len(title) > lim["title"]:
            die("第 %d 页标题 %d 字，%s 学段上限 %d 字：%s"
                % (n, len(title), args.stage, lim["title"], title))
        if chars > lim["body"]:
            die("第 %d 页正文 %d 字，%s 学段上限 %d 字（学生读不完）"
                % (n, chars, args.stage, lim["body"]))
    if total > lim["total"] + 5:
        die("总时长 %d 分钟，%s 学段建议 ≤ %d 分钟" % (total, args.stage, lim["total"]))
    tlo, thi = kind["total"]
    if not tlo <= total <= thi:
        die("%s总时长应在 %d–%d 分钟，实际 %d 分钟（按页数×每页分钟核一下）"
            % (kind["label"], tlo, thi, total))

    print("[build] %s · %s · %s%s · %s 学段 · %s"
          % (args.title, kind["label"], args.subject, args.grade, args.stage, args.preset))
    print("[build] %-4s %-22s %-4s %-7s %s" % ("页", "标题", "分钟", "版式", "正文字数"))
    for n, title, dur, layout, chars in pages:
        print("[build] %-4d %-22s %-4d %-7s %d" % (n, title, dur, layout, chars))
    print("[build] 共 %d 页 / %d 分钟 / 版式 %d 种 / 过程演示 %d 处"
          % (len(pages), total, len(set(layouts)), timeline_pages))
    if args.report:
        return

    shell = read(assets / "shell.html")
    kit_css = read(assets / "kit.css")
    kit_js = read(assets / "kit.js")

    deck_css = "\n".join(styles).strip() or "/* 本课没有额外样式 */"
    deck_js = "\n".join(scripts).strip() or "/* 本课没有额外脚本 */"

    if "{{" in deck_css or "{{" in deck_js:
        die("片段里出现了 {{ }}，会被当成占位符")

    motif_css = "/* 无主题背景 */"
    if args.motif != "none":
        motif_file = assets / "motifs" / (args.motif + ".svg")
        if not motif_file.is_file():
            die("缺少主题背景素材：%s" % motif_file.name)
        motif_b64 = base64.b64encode(motif_file.read_text(encoding="utf-8").strip().encode("utf-8")).decode("ascii")
        motif_css = ':root { --bg-motif: url("data:image/svg+xml;base64,%s"); --motif-opacity: .10; }' % motif_b64

    html_text = (shell
                 .replace("{{TITLE}}", args.title)
                 .replace("{{PRESET}}", args.preset)
                 .replace("{{STAGE}}", args.stage)
                 .replace("{{MOTIF}}", args.motif)
                 .replace("{{MOTIF_CSS}}", motif_css)
                 .replace("{{NAMES}}", args.names)
                 .replace("{{KIT_CSS}}", kit_css.rstrip())
                 .replace("{{DECK_CSS}}", deck_css)
                 .replace("{{SLIDES}}", "\n\n".join(sections))
                 .replace("{{KIT_JS}}", kit_js.rstrip())
                 .replace("{{DECK_JS}}", deck_js))

    left = re.findall(r"\{\{[A-Z_]+\}\}", html_text)
    if left:
        die("还有占位符没替换：%s" % ", ".join(sorted(set(left))))

    if "\ufeff" in html_text:
        bad = [p.name for p in (assets / "kit.css", assets / "kit.js", assets / "shell.html")
               if p.read_bytes().startswith(b"\xef\xbb\xbf")]
        die("产物里混进了 BOM 字符，:root 里的变量会整段失效（页面会没有边距、字号乱）。"
            "请把以下文件另存为无 BOM 的 UTF-8：%s" % ("、".join(bad) or "片段文件"))

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html_text, encoding="utf-8")
    print("[build] 已生成 %s（%.1f KB）" % (out, out.stat().st_size / 1024))


if __name__ == "__main__":
    main()
