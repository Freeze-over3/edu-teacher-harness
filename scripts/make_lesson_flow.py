"""备课流程图（当前实现）。"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1500, 2150
BG = (247, 249, 252)
INK = (30, 41, 59)
MUTED = (100, 116, 139)
LINE = (203, 213, 225)
WHITE = (255, 255, 255)

FONT = "C:/Windows/Fonts/msyh.ttc"
FONT_BOLD = "C:/Windows/Fonts/msyhbd.ttc"

LANES = [
    ("教师", (37, 99, 235), (239, 246, 255)),
    ("DSH Agent", (124, 58, 237), (245, 243, 255)),
    ("本机服务", (5, 150, 105), (236, 253, 245)),
    ("校内中心 / DeepTutor", (234, 88, 12), (255, 247, 237)),
    ("成品与确认", (219, 39, 119), (253, 242, 248)),
]
LANE_X = 60
LANE_W = 1380
STEP_X = 330
STEP_W = 820


def font(size, bold=False):
    return ImageFont.truetype(FONT_BOLD if bold else FONT, size)


def box(d, xy, *, fill=WHITE, outline=LINE, radius=14, width=2):
    d.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def text(d, xy, value, *, size=22, bold=False, color=INK, anchor="la"):
    d.text(xy, value, font=font(size, bold), fill=color, anchor=anchor)


def wrap(d, value, width, size=19):
    lines, line = [], ""
    for ch in value:
        if ch == "\n" or d.textlength(line + ch, font=font(size)) > width:
            lines.append(line)
            line = "" if ch == "\n" else ch
        else:
            line += ch
    if line:
        lines.append(line)
    return lines


def para(d, xy, value, width, *, size=19, color=MUTED, gap=4):
    y = xy[1]
    for line in wrap(d, value, width, size):
        d.text((xy[0], y), line, font=font(size), fill=color)
        y += size + gap
    return y


def arrow(d, start, end, color=(148, 163, 184)):
    d.line([start, end], fill=color, width=3)
    x, y = end
    d.polygon([(x, y), (x - 12, y - 6), (x - 12, y + 6)], fill=color)


def render(path: Path) -> Path:
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    text(d, (W // 2, 40), "备课流程（当前实现）", size=48, bold=True, anchor="ma")
    text(d, (W // 2, 104), "选参数 → 后台生成 → 检索依据 → 课程包 → 成品 → 三项确认 → 可选共享", size=22, color=MUTED, anchor="ma")

    # 泳道标题
    for i, (name, color, bg) in enumerate(LANES):
        x = LANE_X + i * (LANE_W // len(LANES))
        box(d, (x, 150, x + LANE_W // len(LANES) - 10, 196), fill=bg, outline=color, radius=12)
        text(d, (x + (LANE_W // len(LANES) - 10) // 2, 173), name, size=20, bold=True, color=color, anchor="mm")

    steps = [
        ("教师", "① 选参数并点「生成课程包」", "年级 / 学科 / 课时 / 教材版本 / 课型 / 课题；不跳转会话，本页显示进度"),
        ("本机服务", "② 创建后台任务（job）", "状态：starting → running → done；切页/收起后回来仍能接上"),
        ("DSH Agent", "③ 检索依据", "edu_search_knowledge(module=lesson, purpose=generation)"),
        ("本机服务", "④ 合并检索结果", "个人库 FTS（本机） + 中心结果；中心不可用时降级为仅个人资料"),
        ("校内中心 / DeepTutor", "⑤ 权限过滤 + 向量召回", "只查有正式资料的归属区；public/school 参与生成；class 需授权且不出云；textbook/controlled 不进入生成上下文"),
        ("DSH Agent", "⑥ 取课程包规范", "edu_lesson_plan_spec，按返回结构与校验规则写内容"),
        ("DSH Agent", "⑦ 生成课程包内容", "教学评一致性；课标/制度为约束、案例为参考、学情为适配；引用只指向知识库文档"),
        ("本机服务", "⑧ 保存课程包", "edu_save_lesson_plan → 本地课程包（版本 / 校验 / 状态）"),
        ("DSH Agent", "⑨ 生成成品", "office-docx 写 .docx 教案，office-pptx 写 .pptx 课件，放在教师工作区"),
        ("本机服务", "⑩ 登记成品", "edu_attach_lesson_file 绑定到课程包；页面出现可下载文件"),
        ("教师", "11 下载与检查", "下载 .docx/.pptx；逐项核对目标、例题答案、活动可行性"),
        ("成品与确认", "12 三项确认", "edu_confirm_lesson_plan；缺成品时 readiness 拦截，必须修订后再确认"),
        ("校内中心 / DeepTutor", "13 可选：共享到校本", "edu_publish_to_school → 投稿待审 → 管理员通过 → 自动推送 DeepTutor 入库"),
    ]

    y = 230
    prev = None
    for lane, title, desc in steps:
        lane_index = [name for name, _, _ in LANES].index(lane)
        color, bg = LANES[lane_index][1], LANES[lane_index][2]
        box(d, (STEP_X, y, STEP_X + STEP_W, y + 104), fill=WHITE, outline=color, radius=14, width=2)
        d.rounded_rectangle((STEP_X, y, STEP_X + 8, y + 104), radius=3, fill=color, outline=color)
        text(d, (STEP_X + 24, y + 14), title, size=24, bold=True, color=color)
        para(d, (STEP_X + 24, y + 54), desc, STEP_W - 48, size=18)
        if prev is not None:
            arrow(d, (STEP_X + STEP_W // 2, prev + 104), (STEP_X + STEP_W // 2, y - 4))
        prev = y
        y += 132

    # 失败与边界
    by = y + 10
    box(d, (STEP_X, by, STEP_X + STEP_W, by + 150), fill=(254, 242, 242), outline=(220, 38, 38), radius=14)
    text(d, (STEP_X + 24, by + 14), "失败与边界", size=24, bold=True, color=(220, 38, 38))
    para(
        d,
        (STEP_X + 24, by + 56),
        "中心不可用 → 只检索个人资料；成品缺失 → 不能确认；共享只是提交审核，不直接进校本库；教材/班级/受控内容不进入云端生成。",
        STEP_W - 48,
        size=18,
        color=(127, 29, 29),
    )

    text(d, (W - 60, H - 34), "v1 · 与当前代码一致", size=17, color=MUTED, anchor="ra")
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)
    return path


if __name__ == "__main__":
    out = render(Path("docs/lesson-prep-flow.png"))
    print("saved:", out, out.stat().st_size // 1024, "KB")
