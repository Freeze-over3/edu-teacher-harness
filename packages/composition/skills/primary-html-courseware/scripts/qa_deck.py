#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""qa_deck.py —— 结构体检（不渲染）

qa_render.py 用真浏览器看"画得对不对"；本脚本只读 HTML 源码，看"结构写得对不对"：
页数、版式、时长、讲稿、字数、外部依赖、占位符残留、道具与互动的配套。

用法：
    py qa_deck.py 课件.html              # 报告
    py qa_deck.py 课件.html --stage low  # 换学段上限
    py qa_deck.py 课件.html --strict     # WARN 也算失败

判定口径：
    ERROR  产物本身有硬伤：外部依赖、缺节点、版式类与 data-layout 不一致、讲稿缺失、字数超标
    WARN   能放映但会影响课堂：没有道具、没有互动、时长偏差、字号用了行内写死的 px
"""

import argparse
import html as html_mod
import re
import sys
from pathlib import Path

try:  # 课型表只在 build_deck.py 里维护一份，避免两边漂移
    from build_deck import KINDS
except Exception:  # 单独拷走本脚本时也能跑
    KINDS = {
        "lesson":   dict(label="新授课", pages=(8, 26), total=(25, 50), layouts=4, cover=True),
        "exercise": dict(label="习题讲评", pages=(5, 24), total=(15, 50), layouts=3, cover=True),
        "review":   dict(label="复习课", pages=(5, 22), total=(15, 45), layouts=3, cover=True),
        "micro":    dict(label="微课模块", pages=(3, 12), total=(3, 20), layouts=2, cover=False),
        "card":     dict(label="单页练习", pages=(1, 4), total=(1, 15), layouts=1, cover=False),
    }

LIMITS = {
    "low": {"title": 12, "body": 34, "total": 50},
    "mid": {"title": 16, "body": 60, "total": 80},
    "high": {"title": 18, "body": 80, "total": 110},
}

LAYOUTS = {
    "c": "居中：一句话、核心结论",
    "lr": "左右分栏：左讲右看",
    "rhost": "右主栏：左窄右大",
    "host": "宿主版式：整页一张大图",
    "tb": "主区在上、底部说明在下",
    "bt": "顶部提示条在上、主区在下",
    "rows2": "两行并列",
    "cards3": "三张并列卡",
    "cards4": "四张并列卡",
    "quad": "四宫格",
}

FIGURE_HINTS = (
    "obj", "frac", "bar", "pie", "sq", "fold-demo", "bars", "tiles", "chart",
    "numline", "ruler", "ribbon", "tzg", "wordcard", "flow", "mini", "strips",
    "<svg", "<img", "plate", "hanzi",
)
INTERACT_HINTS = ("data-toggle", "data-pick", "data-timeline", "data-steps", "data-timer")
PLACEHOLDER = re.compile(r"TODO|待补充|示例文本|lorem ipsum|replace-me|\{\{[^}]+\}\}", re.I)
# 投影上不该出现"操作说明"：那是教师端的事（帮助层 / 讲稿 / 说明书）
OPS_HINT = re.compile(
    r"按\s*(?:→|←|↑|↓|空格|Esc)|按左|按右|点击(?:左|右)侧|点击下一页|翻页键|"
    r"\bN\s*键|\bR\s*键|\bO\s*键|讲稿面板|按空格", re.I)


def attr(open_tag, name):
    m = re.search(r"\b%s\s*=\s*['\"]([^'\"]*)['\"]" % name, open_tag, re.I)
    return m.group(1).strip() if m else ""


def visible_text(fragment):
    for pattern in (r"<script\b.*?</script>", r"<style\b.*?</style>",
                    r"<nav\b.*?</nav>", r"<aside\b.*?</aside>",
                    r"<button\b.*?</button>"):
        fragment = re.sub(pattern, " ", fragment, flags=re.S | re.I)
    fragment = re.sub(r"<[^>]+>", " ", fragment)
    return re.sub(r"\s+", "", html_mod.unescape(fragment))


def body_text(section):
    """只算正文：页眉、页脚、按钮、隐藏答案都不算字数。"""
    m = re.search(r'<div class="[^"]*\bbd\b[^"]*"[^>]*>(.*?)</div>\s*<footer', section, re.S | re.I)
    frag = m.group(1) if m else section
    frag = re.sub(r'<(\w+)[^>]*\bhidden\b[^>]*>.*?</\1>', " ", frag, flags=re.S | re.I)
    return visible_text(frag)


def main():
    ap = argparse.ArgumentParser(description="结构体检：页数、版式、讲稿、字数、依赖")
    ap.add_argument("deck", type=Path)
    ap.add_argument("--stage", choices=sorted(LIMITS), default="mid")
    ap.add_argument("--kind", choices=list(KINDS), default="lesson", help="课型，决定页数与时长区间")
    ap.add_argument("--strict", action="store_true", help="WARN 也让退出码为 1")
    args = ap.parse_args()

    errors, warnings = [], []
    ok_count = [0]

    def err(msg):
        errors.append(msg)

    def warn(msg):
        warnings.append(msg)

    def ok(msg=""):
        ok_count[0] += 1

    path = args.deck
    if not path.is_file() or path.suffix.lower() not in (".html", ".htm"):
        print("ERROR: 文件不存在或不是 .html：%s" % path)
        return 1

    raw = path.read_text(encoding="utf-8", errors="replace")
    limit = LIMITS[args.stage]
    kind = KINDS[args.kind]
    if raw.lstrip().startswith("\ufeff"):
        err("文件带 BOM：:root 令牌会失效，版面会塌")

    # 1) 离线自足
    ext = []
    for m in re.finditer(r"\b(?:src|href)\s*=\s*['\"](?!data:|#|javascript:)([^'\"]+)['\"]", raw, re.I):
        ext.append(m.group(1))
    for m in re.finditer(r"@import|url\(\s*['\"]?(?!data:|#)([^)'\"]+)", raw, re.I):
        ext.append(m.group(1) or "@import")
    if ext:
        err("存在外部资源引用，离线放映会缺图：%s" % sorted(set(ext))[:5])
    else:
        ok("无外部依赖")

    # 2) 舞台与导航节点
    if not re.search(r"#stage\s*\{[^}]*width\s*:\s*1280px[^}]*height\s*:\s*720px", raw, re.S):
        err("缺少 1280×720 固定舞台")
    if "--scale" not in raw:
        err("缺少 --scale 整体缩放")
    for node in ("pageno", "progress-bar", "notes-panel", "overview"):
        if 'id="%s"' % node not in raw:
            err("缺少节点 #%s" % node)
    if 'id="lite-flag"' not in raw:
        warn("缺少 #lite-flag：老机器降级提示没有了")
    ok("舞台与播放器")

    # 3) 占位符
    hit = PLACEHOLDER.search(raw)
    if hit:
        err("占位符残留：%s" % hit.group(0))
    else:
        ok("无占位符")

    # 4) 逐页
    slides = [m for m in re.finditer(
        r'<section\b([^>]*\bclass\s*=\s*"[^"]*\bsl\b[^"]*"[^>]*)>(.*?)</section>', raw, re.S | re.I)]
    lo, hi = kind["pages"]
    if not lo <= len(slides) <= hi:
        err("页数 %d：%s应为 %d–%d 页（课型不对就换 --kind）"
            % (len(slides), kind["label"], lo, hi))

    layouts, total_min, timeline_pages, interact_pages = [], 0, 0, 0
    for idx, m in enumerate(slides, 1):
        tag, body = m.group(1), m.group(2)
        title = attr(tag, "data-title")
        layout = attr(tag, "data-layout")
        notes = attr(tag, "data-notes")
        where = "第 %d 页（%s）" % (idx, title or "无标题")

        if not title:
            err("%s 缺少 data-title（目录与讲稿面板要靠它）" % where)
        elif len(title) > limit["title"]:
            warn("%s 标题 %d 字，超过 %s 学段上限 %d"
                 % (where, len(title), args.stage, limit["title"]))

        if layout not in LAYOUTS:
            err("%s data-layout=%r 不在白名单：%s" % (where, layout, "/".join(LAYOUTS)))
        else:
            bd = re.search(r'<div class="([^"]*\bbd\b[^"]*)"', body)
            if not bd:
                err("%s 缺少 <div class=\"bd\">" % where)
            else:
                got = [c for c in bd.group(1).split() if c != "bd"]
                if layout not in got:
                    err("%s data-layout=\"%s\" 与正文 class=\"%s\" 不一致"
                        % (where, layout, " ".join(got)))
            layouts.append(layout)

        dur = attr(tag, "data-duration")
        if not dur.isdigit() or not 1 <= int(dur) <= 9:
            err("%s data-duration=%r 必须是 1–9 的整数" % (where, dur))
        else:
            total_min += int(dur)

        if not notes:
            err("%s 缺少 data-notes（老师照着念的讲稿）" % where)
        elif len(notes) < 30:
            err("%s 讲稿只有 %d 字，太短" % (where, len(notes)))
        elif len(notes) > 220:
            warn("%s 讲稿 %d 字，超过 220 字" % (where, len(notes)))

        heads = re.findall(r"<h[12]\b", body, re.I)
        if len(heads) != 1:
            err("%s 有 %d 个 h1/h2，一页只能有一个标题" % (where, len(heads)))
        if '<footer class="ft"' not in body and "<footer class='ft'" not in body:
            warn("%s 没有 <footer class=\"ft\"> 页脚（一句收束/提醒，可选）" % where)

        chars = len(body_text(body))
        if chars > limit["body"]:
            err("%s 正文 %d 字，超过 %s 学段单页上限 %d"
                % (where, chars, args.stage, limit["body"]))
        elif chars > limit["body"] * 0.9:
            warn("%s 正文 %d 字，接近上限 %d" % (where, chars, limit["body"]))

        if any(h in body.lower() for h in FIGURE_HINTS):
            ok()
        else:
            warn("%s 没有图示/道具，纯文字页" % where)

        # 操作说明出现在投影上，学生会看懵：它只该待在帮助层（?）和讲稿里
        leak = OPS_HINT.search(visible_text(body))
        if leak:
            warn("%s 出现操作提示“%s”：投影上别写按键说明，"
                 "翻页与快捷键交给帮助层（?）和讲稿" % (where, leak.group(0)))

        if "data-timeline" in body or "data-steps" in body:
            timeline_pages += 1
            if "tl-step" not in body:
                err("%s 有过程演示但缺少 .tl-step 步数标签" % where)
        if any(h in body for h in INTERACT_HINTS):
            interact_pages += 1

        # 揭示按钮必须真的能揭示：data-toggle="x" 得找得到 id="x"
        for tid in re.findall(r'data-toggle\s*=\s*["\']([^"\']+)["\']', body):
            if not re.search(r'\bid\s*=\s*["\']%s["\']' % re.escape(tid), body):
                err("%s data-toggle=\"%s\" 找不到 id=\"%s\" 的答案元素（点了没反应）"
                    % (where, tid, tid))

        # 限时练习页必须能给出答案，否则讲评时只能口头念
        if attr(tag, "data-timer") and "data-toggle" not in body and "hidden" not in body:
            warn("%s 是限时练习页，却没有一处可揭示的答案（data-toggle + hidden）" % where)

    tlo, thi = kind["total"]
    if total_min and not tlo <= total_min <= thi:
        warn("%s总时长 %d 分钟，建议 %d–%d 分钟"
             % (kind["label"], total_min, tlo, thi))

    if len(set(layouts)) < kind["layouts"]:
        err("只用了 %d 种版式（%s），页面会看起来一样；%s至少 %d 种"
            % (len(set(layouts)), "、".join(sorted(set(layouts))),
               kind["label"], kind["layouts"]))
    for i in range(1, len(layouts)):
        if layouts[i] == layouts[i - 1]:
            warn("第 %d、%d 页版式相同（%s），连排会闷" % (i, i + 1, layouts[i]))
    if kind["cover"] and layouts and layouts[0] != "c":
        warn("第 1 页不是 c（封面）")
    if kind["cover"] and layouts and layouts[-1] != "c":
        warn("最后一页不是 c（收尾）")


    if kind.get("timeline", True) and timeline_pages < 1:
        warn("整节课没有过程演示（data-timeline / data-steps），难点只能靠嘴说")
    need_interact = 2 if args.kind in ("lesson", "exercise", "review") else 1
    if interact_pages < need_interact:
        warn("只有 %d 页有互动（揭示/选择/计时），学生没有动起来" % interact_pages)

    # 5) 行内样式收敛
    inline_fs = re.findall(r'style="[^"]*font-size\s*:\s*(?!var\()[^"]*"', raw)
    if inline_fs:
        err("有 %d 处行内写死 font-size，请改用 --fs-* 令牌（%s）"
            % (len(inline_fs), inline_fs[0][:40]))
    if re.search(r"<section\b[^>]*>.*?<style", raw, re.S):
        pass
    deck_css = re.search(r'<style id="deck-css">(.*?)</style>', raw, re.S)
    if deck_css and "!important" in deck_css.group(1):
        warn("本课样式里用了 !important，说明在跟 kit.css 抢，先想想是不是组件选错了")

    # 6) 报告
    for e in errors:
        print("ERROR: " + e)
    for w in warnings:
        print("WARN : " + w)
    print("结果：%d 个 ERROR，%d 个 WARN，%d 项通过（%d 页 / %d 分钟 / %d 种版式）"
          % (len(errors), len(warnings), ok_count[0], len(slides), total_min, len(set(layouts))))
    if errors:
        return 1
    if warnings and args.strict:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
