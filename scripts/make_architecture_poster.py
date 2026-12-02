"""生成《教师工作台 · 系统架构 v5》海报（仿 v4 版式，按当前实现重画）。

用法：python scripts/make_architecture_poster.py
产物：docs/architecture-v5.png（2400x3600，可直接打印/贴文档）
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 2400, 3600
BG = (247, 249, 252)
INK = (30, 41, 59)
MUTED = (100, 116, 139)
LINE = (203, 213, 225)

FONT_DIR = Path("C:/Windows/Fonts")
FONT = str(FONT_DIR / "msyh.ttc")
FONT_BOLD = str(FONT_DIR / "msyhbd.ttc")
MONO = str(FONT_DIR / "consola.ttf")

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
GRAY_BG = (248, 250, 252)

F = {}


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    key = (size, bold)
    if key not in F:
        F[key] = ImageFont.truetype(FONT_BOLD if bold else FONT, size)
    return F[key]


def box(d: ImageDraw.ImageDraw, xy, *, fill, outline, radius=18, width=3):
    d.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def text(d, xy, value, *, size=26, bold=False, color=INK, anchor="la", mono=False):
    d.text(xy, value, font=ImageFont.truetype(MONO, size) if mono else font(size, bold), fill=color, anchor=anchor)


def wrap(d, value: str, width_px: int, fnt) -> list[str]:
    lines, current = [], ""
    for ch in value:
        if ch == "\n":
            lines.append(current)
            current = ""
            continue
        if d.textlength(current + ch, font=fnt) > width_px:
            lines.append(current)
            current = ch
        else:
            current += ch
    if current:
        lines.append(current)
    return lines


def para(d, xy, value, width_px, *, size=23, color=MUTED, gap=6):
    fnt = font(size)
    y = xy[1]
    for line in wrap(d, value, width_px, fnt):
        d.text((xy[0], y), line, font=fnt, fill=color)
        y += size + gap
    return y


def chip(d, xy, label, *, color=BLUE, bg=BLUE_BG, size=20):
    x, y = xy
    w = d.textlength(label, font=font(size)) + 34
    box(d, (x, y, x + w, y + 40), fill=bg, outline=color, radius=20, width=2)
    text(d, (x + 17, y + 8), label, size=size, color=color)
    return x + w + 10


def arrow(d, start, end, color=LINE, width=4):
    d.line([start, end], fill=color, width=width)
    x, y = end
    d.polygon([(x, y), (x - 14, y - 7), (x - 14, y + 7)], fill=color)


def section(d, y, number, title, subtitle, *, color, height):
    box(d, (70, y, W - 70, y + height), fill=(255, 255, 255), outline=LINE, radius=22, width=2)
    box(d, (70, y, 76, y + height), fill=color, outline=color, radius=3)
    d.ellipse((100, y + 22, 148, y + 70), fill=color)
    text(d, (124, y + 46), str(number), size=28, bold=True, color=(255, 255, 255), anchor="mm")
    text(d, (170, y + 24), title, size=34, bold=True, color=INK)
    text(d, (170, y + 74), subtitle, size=21, color=MUTED)


def render(path: Path) -> Path:
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    # 标题
    text(d, (W // 2, 56), "教师工作台 · 系统架构 v5", size=64, bold=True, anchor="ma")
    text(
        d,
        (W // 2, 138),
        "DSH Agent 内核（唯一循环） + 本机数据服务 + 校内中心 + 四库知识 + 单一审批点",
        size=28,
        color=MUTED,
        anchor="ma",
    )
    y = 186
    x = 260
    for label, col, bg in [
        ("v5 相对 v4：取消本地模型与每机向量库", PURPLE, PURPLE_BG),
        ("取消置信度轴，改可观测信号", ORANGE, ORANGE_BG),
        ("执行栈=1（只有 DSH 循环）", BLUE, BLUE_BG),
        ("四库 + 受控按人授权", GREEN, GREEN_BG),
        ("投稿审核 · 录音卡导入 · Tauri 壳", RED, RED_BG),
    ]:
        x = chip(d, (x, y), label, color=col, bg=bg, size=19)
    text(d, (W - 90, y + 8), "当前实现", size=20, color=MUTED, anchor="ra")

    # ① 教师入口层
    y = 260
    section(d, y, 1, "教师入口层", "Tauri 壳只做窗口；登录、页面、会话都在 DSH 里", color=BLUE, height=420)
    box(d, (110, y + 120, 640, y + 360), fill=BLUE_BG, outline=BLUE, width=3)
    text(d, (135, y + 140), "Tauri 壳（桌面）", size=28, bold=True, color=BLUE)
    para(d, (135, y + 188), "窗口 / 单实例 / 托盘（规划）\n登录页：账号口令（浏览器内）\n读 data/web-url.txt 自动导航", 470, size=22)
    box(d, (690, y + 120, 1260, y + 360), fill=(255, 255, 255), outline=LINE)
    text(d, (715, y + 140), "DSH Web 工作区（9 页）", size=28, bold=True)
    para(d, (715, y + 188), "备课 · 作业 · 班级 · 育人 · 资源库\n确认中心 · 会议记录 · 设置 · 待办\n会话、工具、审批由 DSH 渲染", 520, size=22)
    box(d, (1310, y + 120, 1880, y + 360), fill=(255, 255, 255), outline=LINE)
    text(d, (1335, y + 140), "启动器 launch.mjs", size=28, bold=True)
    para(d, (1335, y + 188), "登录中心 → 拉起本机服务\n缓存令牌/身份 → 启动 DSH\n捕获 dsh web URL 写入文件", 520, size=22)
    box(d, (1930, y + 120, W - 110, y + 360), fill=GRAY_BG, outline=LINE)
    text(d, (1955, y + 140), "会话日志（本机）", size=28, bold=True)
    para(d, (1955, y + 188), "可回放、可导出\n不上传中心；按需归档", 380, size=22)

    # ② 执行层
    y = 720
    section(d, y, 2, "执行层：DSH Agent 内核（唯一循环）", "没有第二个编排器；任务状态是会话事件的投影", color=PURPLE, height=470)
    box(d, (110, y + 120, 1460, y + 430), fill=PURPLE_BG, outline=PURPLE, width=3)
    text(d, (135, y + 138), "agent-loop（唯一真相）", size=30, bold=True, color=PURPLE)
    cols = [
        ("推理循环", "计划 → 调工具 → 观察"),
        ("工具执行", "25 个原生工具，进程内"),
        ("审批管线", "工具前审；内容后审在确认中心"),
        ("会话事件", "每次调用可回溯"),
    ]
    for i, (title, desc) in enumerate(cols):
        bx = 135 + i * 330
        box(d, (bx, y + 195, bx + 300, y + 330), fill=(255, 255, 255), outline=LINE, radius=14)
        text(d, (bx + 18, y + 212), title, size=24, bold=True, color=PURPLE)
        para(d, (bx + 18, y + 252), desc, 265, size=19)
    text(d, (135, y + 355), " Skill 集（指令包，不执行）：lesson-prep · homework-review · class-education · meeting-notes", size=21, color=MUTED)
    box(d, (1500, y + 120, W - 110, y + 430), fill=(255, 255, 255), outline=LINE)
    text(d, (1525, y + 138), "能力包（学校可开关）", size=26, bold=True)
    para(d, (1525, y + 186), "required：账号/班级/备课/作业/知识\n可选：班级育人/共享/待办\n配置来自中心，本机缓存，断网可用", 690, size=21)

    # ③ 本机服务
    y = 1230
    section(d, y, 3, "本机数据服务（workbench，127.0.0.1）", "教师业务数据不出本机；断网仍可用", color=GREEN, height=470)
    cells = [
        ("课程包 + 成品", "版本 / 校验 / 回检\n.docx .pptx 本地副本"),
        ("作业与讲评", "样本口径 / 共性错因\n规则生成讲评草稿"),
        ("班级与育人", "班级、课表、名册\n观察记录、三段式跟进卡"),
        ("个人知识库", "FTS5 关键词检索\n永不出本机"),
        ("会议记录", "录音导入 / 纪要 / 待办\n纪要不进审计正文"),
        ("确认中心", "风险分档 / 二次确认\n低风险 30s 撤销"),
        ("本机审计", "全量记录 + outbox\n联网补报中心"),
        ("设置 / 会话缓存", "工作区位置、令牌缓存\n断网 12 小时可用"),
    ]
    for i, (title, desc) in enumerate(cells):
        col, row = i % 4, i // 4
        bx, by = 110 + col * 555, y + 120 + row * 160
        box(d, (bx, by, bx + 525, by + 140), fill=GREEN_BG, outline=GREEN, radius=14, width=2)
        text(d, (bx + 18, by + 14), title, size=24, bold=True, color=(6, 95, 70))
        para(d, (bx + 18, by + 56), desc, 490, size=19)
    text(d, (110, y + 440), "SQLite：data/local/edu.db    文件：data/local/files    工作区：data/workspaces/<账号>", size=20, color=MUTED)

    # ④ 校内中心
    y = 1740
    section(d, y, 4, "校内中心（学校服务器 / NAS）", "账号、公共与校本知识、模型网关、审计与事件", color=ORANGE, height=560)
    cells = [
        ("账号与令牌", "学校建号 / 停用即失效\n12h 令牌 + 离线缓存"),
        ("四库知识", "公共 / 校本 / 受控 / 教师自有\n（自有在本机）"),
        ("检索", "向量 + FTS5 融合\nRRF 排序，返回 chunk_id"),
        ("受控授权", "kb_grants 按人授权\n可过期、撤销即时生效"),
        ("模型网关", "学校密钥、模型固定\n受控数据拒绝出云"),
        ("投稿审核", "教师只读公共库\n投稿 → 审核 → 入库"),
        ("审计 / 事件 / 能力包", "账号、检索、调用元数据\n事件排队，打开时拉取"),
        ("管理控制台", "/admin 账号、知识、授权\n投稿、事件、审计"),
    ]
    for i, (title, desc) in enumerate(cells):
        col, row = i % 4, i // 4
        bx, by = 110 + col * 555, y + 120 + row * 170
        box(d, (bx, by, bx + 525, by + 150), fill=ORANGE_BG, outline=ORANGE, radius=14, width=2)
        text(d, (bx + 18, by + 14), title, size=24, bold=True, color=(154, 52, 18))
        para(d, (bx + 18, by + 56), desc, 490, size=19)
    para(
        d,
        (110, y + 470),
        "本机 → 中心：检索 / 配置 / 事件 / 审计补报（教师令牌）　中心 → 本机：不主动连入；教师打开工作台时拉取",
        2100,
        size=20,
    )

    # ⑤ 外部服务
    y = 2340
    section(d, y, 5, "外部与校内服务", "模型、向量、录音卡、DeepTutor（按部署接入）", color=RED, height=380)
    boxes = [
        ("DeepSeek 云模型", "经中心网关调用\n教师端零密钥", RED, RED_BG),
        ("embedding 服务", "哈希 / 句向量\n换模型须重建索引", PURPLE, PURPLE_BG),
        ("录音卡 lvdou-server", "账号登录 → 录音列表\n转写 / 摘要 / 待办", GREEN, GREEN_BG),
        ("DeepTutor（待部署）", "索引出站队列已就绪\n检索 backend 预留", BLUE, BLUE_BG),
    ]
    for i, (title, desc, color, bg) in enumerate(boxes):
        bx = 110 + i * 555
        box(d, (bx, y + 120, bx + 525, y + 300), fill=bg, outline=color, radius=14, width=2)
        text(d, (bx + 18, y + 136), title, size=25, bold=True, color=color)
        para(d, (bx + 18, y + 182), desc, 490, size=20)

    # ⑥ 四条主链路
    y = 2760
    section(d, y, 6, "主链路", "登录 / 备课 / 投稿 / 录音导入", color=BLUE, height=420)
    lanes = [
        ("登录启动", "登录页 → 中心换令牌 → 启动本机服务 → DSH → 写 URL → 壳导航"),
        ("备课", "检索（公共/校本/个人）→ spec → 课程包 → .docx/.pptx → 登记 → 回检 → 教师三项核对确认"),
        ("投稿审核", "教师投稿（待审不入检索）→ 管理员通过/驳回 → 入库 + 索引入队 → 教师可检索"),
        ("录音导入", "录音卡账号 → 录音列表 → 转写 + 摘要 → 导入会议纪要（待办人工确认）"),
    ]
    for i, (name, flow) in enumerate(lanes):
        ly = y + 120 + i * 72
        d.ellipse((110, ly + 8, 138, ly + 36), fill=BLUE)
        text(d, (156, ly + 6), name, size=24, bold=True, color=BLUE)
        para(d, (360, ly + 8), flow, 1850, size=21)

    # ⑦ 不变式与版本
    y = 3230
    section(d, y, 7, "不变式与版本", "违反其中任何一条，架构就不成立", color=PURPLE, height=320)
    rules = [
        "只有一个循环：重试、取消、完成判定归 DSH",
        "只有一个审批策略点：工具、页面、外发共用；高风险不批量",
        "密钥只在校内中心：教师端零模型密钥",
        "数据三类落位：公共→中心，私有与业务→本机，生成结果→本机",
        "检索片段进模型前必须过出云检查（受控库不出云）",
        "每次生成可追溯：谁、何时、哪个模型、引用了哪些片段、谁确认",
    ]
    for i, rule in enumerate(rules):
        ry = y + 120 + i * 30
        text(d, (110, ry), "•", size=22, color=PURPLE)
        text(d, (140, ry), rule, size=21, color=INK)
    text(d, (W - 90, H - 60), "v5 · 2026-11-13 · 与仓库 ADR-0013/0014/0015 一致", size=20, color=MUTED, anchor="ra")

    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)
    return path


if __name__ == "__main__":
    out = render(Path("docs/architecture-v5.png"))
    print(f"saved: {out} ({out.stat().st_size // 1024} KB)")
