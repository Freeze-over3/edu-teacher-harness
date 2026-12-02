"""生成《知识库模块结构》示意图（归属区 × 访问级别 × 生命周期）。"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1800, 2500
BG = (247, 249, 252)
INK = (30, 41, 59)
MUTED = (100, 116, 139)
LINE = (203, 213, 225)
WHITE = (255, 255, 255)

FONT = "C:/Windows/Fonts/msyh.ttc"
FONT_BOLD = "C:/Windows/Fonts/msyhbd.ttc"

BLUE = (59, 130, 246)
BLUE_BG = (239, 246, 255)
GREEN = (16, 185, 129)
GREEN_BG = (236, 253, 245)
ORANGE = (249, 115, 22)
ORANGE_BG = (255, 247, 237)
PURPLE = (139, 92, 246)
PURPLE_BG = (245, 243, 255)
RED = (220, 38, 38)
RED_BG = (254, 242, 242)
GRAY = (100, 116, 139)
GRAY_BG = (248, 250, 252)

_cache: dict = {}


def font(size, bold=False):
    key = (size, bold)
    if key not in _cache:
        _cache[key] = ImageFont.truetype(FONT_BOLD if bold else FONT, size)
    return _cache[key]


def rbox(d, xy, *, fill=WHITE, outline=LINE, width=2, radius=16):
    d.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def text(d, xy, value, *, size=22, bold=False, color=INK, anchor="la"):
    d.text(xy, value, font=font(size, bold), fill=color, anchor=anchor)


def para(d, xy, value, width, *, size=20, color=MUTED, gap=5):
    y = xy[1]
    line = ""
    for ch in value:
        if ch == "\n" or d.textlength(line + ch, font=font(size)) > width:
            d.text((xy[0], y), line, font=font(size), fill=color)
            y += size + gap
            line = "" if ch == "\n" else ch
        else:
            line += ch
    if line:
        d.text((xy[0], y), line, font=font(size), fill=color)
        y += size + gap
    return y


def arrow(d, start, end, color=GRAY, width=3):
    d.line([start, end], fill=color, width=width)
    x, y = end
    d.polygon([(x, y), (x - 12, y - 6), (x - 12, y + 6)], fill=color)


def chip(d, xy, label, color, bg):
    x, y = xy
    w = d.textlength(label, font=font(18)) + 26
    rbox(d, (x, y, x + w, y + 34), fill=bg, outline=color, radius=17, width=2)
    text(d, (x + 13, y + 6), label, size=18, color=color)
    return x + w + 8


def section(d, y, title, subtitle, color, height):
    rbox(d, (60, y, W - 60, y + height), fill=WHITE, outline=LINE)
    d.rounded_rectangle((60, y, 68, y + height), radius=3, fill=color, outline=color)
    text(d, (90, y + 18), title, size=30, bold=True)
    text(d, (90, y + 60), subtitle, size=19, color=MUTED)


def render(path: Path) -> Path:
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    text(d, (W // 2, 44), "知识库模块结构", size=52, bold=True, anchor="ma")
    text(d, (W // 2, 112), "归属区 × 访问级别 × 生命周期 × 检索管线", size=24, color=MUTED, anchor="ma")
    x = 220
    for label, color, bg in [
        ("归属区=资料属于谁", BLUE, BLUE_BG),
        ("访问级别=谁能看", ORANGE, ORANGE_BG),
        ("生命周期=是否可检索", GREEN, GREEN_BG),
        ("许可=能否出云", RED, RED_BG),
    ]:
        x = chip(d, (x, 150), label, color, bg)

    # ① 写入
    y = 210
    section(d, y, "① 资料怎么进来", "只有管理员能直接写；教师走投稿审核；模型只能申请临时授权", BLUE, 300)
    boxes = [
        ("管理员直写", "控制台建/改/删\n可选归属区、访问级别、类型", BLUE, BLUE_BG),
        ("教师投稿", "投稿 → 待审（不入检索）\n管理员通过 → 入库 + 索引", GREEN, GREEN_BG),
        ("教材/内容包导入", "仅元数据与坐标系\n不含教材正文、页码、外链", ORANGE, ORANGE_BG),
        ("模型申请临时授权", "只发申请，不产生权限\n教师批准后才可检索", PURPLE, PURPLE_BG),
    ]
    for i, (title, desc, color, bg) in enumerate(boxes):
        bx = 90 + i * 410
        rbox(d, (bx, y + 100, bx + 380, y + 250), fill=bg, outline=color, width=2)
        text(d, (bx + 18, y + 114), title, size=23, bold=True, color=color)
        para(d, (bx + 18, y + 156), desc, 345, size=18)

    # ② 归属区
    y = 550
    section(d, y, "② 内容归属区（zone）：资料存在哪、由谁负责", "四个归属区 + 一个“过程暂存”生命周期；教师个人库在本机，不进中心", BLUE, 430)
    zones = [
        ("通用知识 public", "课标、教学法、公开案例、教材元数据\n全校可读，导入即共享", BLUE, BLUE_BG),
        ("校本知识 school", "学校制度、校本课程、共享教案、审定纪要\n全校可读，管理员维护", GREEN, GREEN_BG),
        ("班级/学生 class", "学情、作业、家校沟通、育人记录\n按人授权，强制本地（不出云）", ORANGE, ORANGE_BG),
        ("受控 controlled", "试卷、评审材料、敏感校务\n按人短期授权，检索前过滤", RED, RED_BG),
    ]
    for i, (title, desc, color, bg) in enumerate(zones):
        bx = 90 + i * 410
        rbox(d, (bx, y + 100, bx + 380, y + 290), fill=bg, outline=color, width=2)
        text(d, (bx + 18, y + 116), title, size=23, bold=True, color=color)
        para(d, (bx + 18, y + 162), desc, 345, size=18)
        text(d, (bx + 18, y + 252), "许可：" + ("可出云（教材正文除外）" if i < 2 else "不出云（强制本地）"), size=16, color=MUTED)
    rbox(d, (90, y + 320, W - 90, y + 400), fill=PURPLE_BG, outline=PURPLE, width=2)
    text(d, (108, y + 332), "过程暂存 staging", size=21, bold=True, color=PURPLE)
    text(d, (330, y + 336), "原始上传 / 录音转写 / AI 草稿 → 默认不参与检索、到期清理；确认后才转入正式归属区", size=19)
    text(d, (108, y + 368), "教师个人库（本机 FTS5）：教案、反思、风格；永不出本机，也不进中心检索", size=19, color=GREEN)

    # ③ 访问级别
    y = 1030
    section(d, y, "③ 访问级别（access_level）：谁能看", "与归属区正交；服务端在检索前过滤，不靠提示词约束模型", ORANGE, 430)
    levels = [
        ("公开 public", "全校教师", "无需授权；可出云", GREEN, GREEN_BG),
        ("校内 school", "本校教师", "无需授权；可出云", BLUE, BLUE_BG),
        ("私有 private", "仅本人", "本机个人库；不出机", PURPLE, PURPLE_BG),
        ("受控 controlled", "按人临时授权", "授权前不可见；不出云", ORANGE, ORANGE_BG),
        ("restricted 最高档", "仅管理员", "教师永久不可见，授权也不放行\n人事/心理/家长个案等预留档", RED, RED_BG),
    ]
    widths = [300, 300, 300, 330, 430]
    bx = 90
    for (title, who, note, color, bg), width in zip(levels, widths):
        rbox(d, (bx, y + 100, bx + width - 12, y + 330), fill=bg, outline=color, width=2)
        text(d, (bx + 16, y + 114), title, size=22, bold=True, color=color)
        text(d, (bx + 16, y + 158), "可见：" + who, size=19)
        para(d, (bx + 16, y + 196), note, width - 44, size=17)
        bx += width
    text(d, (90, y + 352), "谁操作：管理员=建/改/删/授权/审稿；教师=投稿、申请临时授权、写回确认；模型=只能发起申请", size=19, color=MUTED)

    # ④ 检索管线
    y = 1510
    section(d, y, "④ 检索管线：每次检索都先过权限", "不允许把四个库混在一起取一个 Top-K", GREEN, 470)
    steps = [
        ("任务请求", "query + module"),
        ("身份与授权", "教师/管理员 + kb_grants"),
        ("归属区过滤", "module 画像：备授课/作业/班级/会议"),
        ("状态与时效", "仅 active；未过期、在有效期内"),
        ("混合召回", "向量 + FTS5 → RRF"),
        ("证据角色", "constraint / reference / adaptation"),
        ("出云检查", "cloud_allowed=false 一律剔除"),
    ]
    step_w = 230
    for i, (title, desc) in enumerate(steps):
        bx = 80 + i * (step_w + 8)
        rbox(d, (bx, y + 110, bx + step_w, y + 260), fill=GREEN_BG if i < 4 else WHITE, outline=GREEN if i < 4 else LINE, width=2)
        text(d, (bx + 12, y + 124), title, size=19, bold=True, color=GREEN if i < 4 else INK)
        para(d, (bx + 12, y + 160), desc, step_w - 24, size=16)
        if i < len(steps) - 1:
            arrow(d, (bx + step_w + 2, y + 185), (bx + step_w + 8, y + 185))
    text(d, (90, y + 300), "返回：片段 + 文档标题 + zone + access_level + evidence_role + cloud_allowed；检索写审计（谁、何时、命中哪些 chunk）", size=19, color=MUTED)
    text(d, (90, y + 350), "读不到就是读不到：无授权时连标题都不返回；restricted 对教师永久关闭；staging 不参与检索。", size=19, color=RED)
    text(d, (90, y + 396), "生成时：教材正文、班级/学生、受控一律 cloud_allowed=false，purpose=generation 直接过滤，不进云端 prompt。", size=19)

    # ⑤ 生命周期
    y = 2020
    section(d, y, "⑤ 一份资料的生命周期", "从进入到退出，每一步都有状态和审计", PURPLE, 330)
    stages = [
        ("staging 暂存", "上传/转写/草稿\n不检索、到期清理"),
        ("active 正式", "审核通过/管理员确认\n参与检索"),
        ("archived 归档", "失效/换版\n保留可查、默认不召回"),
        ("deleted 软删", "deleted_at\n审计留痕"),
    ]
    for i, (title, desc) in enumerate(stages):
        bx = 110 + i * 400
        rbox(d, (bx, y + 100, bx + 350, y + 240), fill=PURPLE_BG if i == 0 else WHITE, outline=PURPLE if i == 0 else LINE, width=2)
        text(d, (bx + 16, y + 114), title, size=21, bold=True, color=PURPLE)
        para(d, (bx + 16, y + 152), desc, 320, size=17)
    text(d, (90, y + 270), "元数据：归属区、访问级别、类型、场景、所有者、学科学段、审核状态、来源、版本、有效期、审核人", size=18, color=MUTED)

    text(d, (W - 60, H - 34), "v1 · 2026-11-14 · 与 ADR-0016 一致", size=17, color=MUTED, anchor="ra")
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)
    return path


if __name__ == "__main__":
    out = render(Path("docs/knowledge-architecture.png"))
    print("saved:", out, out.stat().st_size // 1024, "KB")
