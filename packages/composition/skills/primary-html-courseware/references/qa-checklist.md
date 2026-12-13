# 质检清单（三关 + 目检）

顺序固定：**构建 → 结构 → 真浏览器 → 眼睛**。前两关是脚本，第三关是浏览器，第四关是你自己看图。前三关全绿也可能很丑，所以第四关不能省。

---

## 第 0 关 构建 `build_deck.py`

```powershell
py scripts\build_deck.py 片段.html --title "分数的初步认识" --subject 数学 --grade 三年级上册 `
   --preset candy --stage mid --names "张小明,李小红,王小雨,陈小满" --out 成品.html
```

构建期就会拦下的问题（不通过直接退出，不生成文件）：

| 报错关键字 | 含义 | 修法 |
| --- | --- | --- |
| `BOM` | 片段/样式带 UTF-8 BOM | 编辑器里"以 UTF-8 无 BOM 保存" |
| `缺少 data-title/duration/layout/notes` | 页属性没写全 | 补齐四个属性 |
| `data-notes 太短` | 讲稿 <30 字 | 写"做什么 + 追问什么 + 几分钟" |
| `data-layout 与 bd 类不一致` | `section` 写 `host`，页身写 `bd lr` | 两处改成同一个版式名 |
| `未知版式` | `data-layout` 不在十种里 | 用 `references/layouts-and-props.md` 里的名字 |
| `占位符` | 出现"此处填写/TODO/lorem" | 换成真实教学内容 |
| `font-size 必须用 var(--fs-*)` | 行内写死 px 字号 | 改 `var(--fs-h1)` 等 |
| `至少要有一页用 data-timeline` | 全篇只有按钮驱动的 `data-steps` | 挑最关键的一页改成 `.bd[data-timeline]` |
| `过程演示 … 至少 N 处` | 演示页太少（约为页数 ÷6） | 补时间轴/折纸演示 |

构建成功会打印：页数、总时长、版式种类数、过程演示处数、文件大小。

---

## 第 1 关 结构 `qa_deck.py`

```powershell
py scripts\qa_deck.py 成品.html --stage mid --kind lesson   # --kind 与构建时一致；--strict 把警告也算失败
```

检查项（19 项）：

- 单文件、无外链、`#stage` 1280×720、`--scale`、播放器节点（`#pageno`/`#progress-bar`/`#notes-panel`/`#overview`）齐备。
- 页数与总时长落在**该课型**的区间内（lesson 8–26 页 / 25–50 分钟；micro 3–12 页 / 3–20 分钟；card 1–4 页）；`data-duration` 1–9。
- `data-layout` 合法且与 `bd` 类一致；全篇 ≥4 种版式。
- 每页恰好一个 `h1/h2`；首末页必须 `c` 版式。
- 正文字数 ≤ 学段上限（34/60/80），超过 90% 给警告。
- `data-notes` ≥30 字（>220 警告）；`data-title` 齐备。
- 有 `data-timeline|data-steps` 的页必须有 `.tl-step`（否则老师看不到进度）。
- 行内 `font-size` 只用 `var(--fs-*)`；`<style id="deck-css">` 里不许 `!important`。
- 禁止占位符。

输出形如：`0 个 ERROR，1 个 WARN（第12页正文59字接近上限60），19 项通过`。

---

## 第 2 关 真浏览器 `qa_render.py`

```powershell
py scripts\qa_render.py 成品.html
```

用 Edge/Chrome 无头打开产物，用 `getBoundingClientRect` 量，**这是唯一能发现"看着挤/溢出/错位"的自动手段**：

| 探针 | 判据 |
| --- | --- |
| 舞台尺寸 | `#stage` 必须 1280×720，且 `--scale` 已写入 |
| 样式令牌体检 | 第一页 `.sl` 的 `padding-left` > 8px；`:root` 能读到 `--fs-body` 与 `--gap`（读不到 = BOM 或 kit 未注入） |
| 溢出 | `.hd/.bd/.ft` 三块高度之和 ≤ 页高；每页 `scrollHeight ≤ clientHeight`；舞台内无水平滚动条 |
| 字形裁切 | `h1/h2/p` 的 `scrollWidth ≤ clientWidth + 2` |
| 翻页 | 逐页 `go(i)`，`.sl.active` 数量恒为 1，进度条宽度递增；点 `.sl`（右侧）进下一页、点左侧回上一页；页面里不应存在 `#btn-prev/#btn-next` |
| 时间轴 | 对 `data-steps` 页点 `DECK.step(1)`，`--s1` 必须变 1 |
| 讲稿 | 开面板后 `#notes-text` 非空且等于该页 `data-notes` |
| 计时 | 点 `[data-timer-btn]` 后 `.timer` 文本会变 |
| 目录 | 打开 `#overview` 后条目数 = 页数 |
| 操作提示泄漏 | `qa_deck` 扫页面文本里的"按 →/按 N/点击下一页"，出现即 WARN——投影上不该有操作说明 |
| 道具空壳 | `.bar/.pie/.sq` 必须有 `.fill`/`.ticks` 子元素（`.diag` 除外）；只剩外框就报"道具空壳" |

---

## 第 3 关 眼睛 `shot.py`

```powershell
py scripts\shot.py 成品.html              # 自动挑 封面/过程演示页/卡片页/末页
py scripts\shot.py 成品.html --pages 1,6,12 --scale 2
```

看四件事（这是"差强人意"最常出问题的地方）：

1. **留白**：整页是否贴边？卡片下方是否空一大块？内容是否挤在上半页？
2. **重心**：主视觉是否占了一半以上版面？标题和图示有没有抢位置？
3. **字形**：标题有无被裁、行尾有无单个字掉下去（`text-wrap:pretty` 已处理大部分）、分数/数字是否对齐。
4. **可读**：投影距离下，最小字（`.note` 20px）能不能看清；对比度够不够。

发现问题 → 改**片段**（不是改产物）→ 重跑第 0–2 关 → 再拍图。

---

## 第 4 关 导出 `export_pptx.py`

```powershell
py scripts\export_pptx.py 成品.html --steps
```

脚本自己会复核页数、图片数、备注数、画布尺寸；人要看的只剩三件：

1. **对不对得上**：随便抽 3 张（封面、最难的一页、**一张答案页**）和 HTML 比，文字、图示、着色都要一致；答案页上答案要真的显示、揭示按钮要已隐去。
2. **有没有拆帧**：带 `data-timeline` 的页在 PPTX 里应该是多张；只留一帧就是漏了 `--steps`。
3. **备注在不在**：PPTX 放映"演讲者视图"里要能看到讲稿，答案页备注带"（答案）"。

⚠️ PPTX 里文字是像素，**不要在这份上改字**——改片段重导，否则下次重导就白改。

---

## 常见报错 → 修法速查

| 现象 | 根因 | 修法 |
| --- | --- | --- |
| `padding-left` 为 0px | 文件 BOM 导致 `:root` 整段失效 | 存成无 BOM，重建 |
| `--fs-body` 读不到 | kit.css 未内联或同样被 BOM 破坏 | 检查 shell 的 `{{KIT_CSS}}` 是否被替换 |
| 某页 `scrollHeight > clientHeight` | 正文超字数 | 拆页 / 删一句 / 换 `cards3` |
| `.bd` 高度只剩 0 | 页里没有 `.bd` 或写了 `display:none` | 检查页身结构 |
| 时间轴点了没反应 | 宿主不在 `.sl.active`，或 `data-steps` 与 `--sN` 不匹配 | 对齐步数与变量 |
| 讲稿面板空白 | 该页漏了 `data-notes` | 补讲稿（≥30 字） |
| 目录条目少一页 | 某页 `section` 没带 `class="sl"` | 补类名 |

---

## 交付前最后一遍（30 秒）

- [ ] 三关全绿，`shot.py` 看过 4 张图
- [ ] 每页都有一句结论 + 一个视觉锚点
- [ ] 至少 1 页过程演示（时间轴）、2 页互动、1 页练习、1 页小结
- [ ] 讲稿 40–120 字，写了"追问什么"
- [ ] 页数与时长落在课型区间（新授 14–18 页 / 40 分钟；微课 3–12 页；练习卡 1–4 页）
- [ ] 全篇无占位符、无"说出××的概念"式空话
- [ ] PPTX 已从定稿 HTML 导出，页数对得上，备注有讲稿
