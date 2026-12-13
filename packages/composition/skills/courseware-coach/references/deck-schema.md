# deck.json 数据格式

内容与脚本分离：deck.json 装全部中文内容与坐标，渲染脚本 build-deck.ps1 只读数据。好处是换机器、换字体、换配色都不动脚本，改数据就行。

## 顶层

```json
{
  "theme": {
    "width": 960, "height": 540,
    "serifFont": "宋体", "sansFont": "微软雅黑",
    "footerText": "《课题》 · 年级",
    "visual": "ink-paper",
    "palette": { "paper": "FAF6EE", "navy": "1F3A5F", "cinnabar": "A63A2B", "ink": "26282B", "grey": "8C877A", "line": "D9D2C4", "white": "FFFFFF" }
  },
  "meta": { "filename": "课件.pptx", "title": "《课题》", "total": 22 },
  "pages": [ { "no": 1, "blocks": [] } ]
}
```

- `theme.palette` 的键是语义色名：`paper` 底色、`navy` 主色、`cinnabar` 强调、`ink` 正文、`grey` 页脚、`line` 细线、`white` 白底、`navyDeep` 深主色、`navySoft` 浅主色、`cinnabarSoft` 浅强调。三档基调只换这一张表。
- 字体名可由环境变量 `DECK_SERIF` / `DECK_SANS` 覆盖，脚本读不到就用 JSON 里的。

## 块（blocks）

| type | 字段 | 说明 |
|---|---|---|
| text | t, x, y, w, h, font, size, color, bold, align | 一个文本框。font 取 serif / sans；align 取 l / c / r |
| rect | x, y, w, h, color | 实心色块，用来画朱砂短线、竖线标记 |
| line | x, y, w, color, weight, dash | 水平细线（分隔线、书写线）；weight 控制粗细，dash:true 走虚线 |
| box | x, y, w, h, fill, line, weight | 描边框（支架句框、圈字框），fill 可为 none 或 white |
| oval | x, y, w, h, line, weight | 空心圆 |
| image | art, x, y, w, h | 插图，取 art/ready 下的同名文件 |
| arrow | x, y, w, h, color, dir, angle | 实心箭头，dir 取 right / down / left / up（up/down 用旋转实现）；angle 给任意角度（0—360），用于斜向指示 |
| panel | x, y, w, h, fill, line, weight | 圆角面板，fill 可取 white / navySoft / cinnabarSoft 或任一语义色；双栏、范答卡、图示底板用它 |
| poly | points, color, weight | 折线。points 写成 [[x,y],[x,y],…]，脚本按段画直线（不依赖实现是否支持自由曲线，跨机器更稳） |
| dot | x, y, w, h, color | 实心小圆点，曲线节点、标记点 |
| mark | t, mark, x, y, w, h, font, size, color, markColor, weight | 整句原文 + 按实测字宽定位的描边框（圈字用） |

每个块都可加 `click: n`（n 从 1 起）：这个块做成**第 n 次点击才出现**的淡入动画。做点击揭示时，把要揭示的答案、标注、框都标上 click，页面上其余块不带 click。

## 一页的典型写法

```json
{ "no": 4, "blocks": [
  { "type": "rect", "x": 72, "y": 108, "w": 64, "h": 4, "color": "cinnabar" },
  { "type": "text", "t": "父利其然也　日扳仲永环谒于邑人　不使学。", "x": 72, "y": 148, "w": 816, "h": 58, "font": "serif", "size": 34, "color": "ink" },
  { "type": "text", "t": "父利其然也／日扳仲永环谒于邑人／不使学。", "x": 72, "y": 208, "w": 816, "h": 48, "font": "serif", "size": 28, "color": "cinnabar", "click": 1 }
] }
```

## 写数据时的规矩

- 坐标单位是 pt（1 pt = 1/72 英寸），画布 960 × 540，左右边距 72，内容宽 816，底边不超过 480。
- 字号、正文不小于 28；页码页脚 12。
- 一页最多两个字号层级（字号差至少 8 pt 才算一级）。
- 一行文字别超过 30 个汉字，超过了先拆句再考虑缩字号。
- 段落之间靠留白拉开，不要靠加小字说明。

## 跑起来（任何一台装了 PowerPoint 或 WPS 演示的机器）

```
powershell -NoProfile -ExecutionPolicy Bypass -File tools/build-deck.ps1 -DeckPath tools/sample-deck.json -OutPath sample.pptx
```

- `tools/sample-deck.json` 是 3 页样例（封面／提问页带点击揭示／圈字与支架框页），复制它改成自己的内容，是最快的起步方式。
- `-NoAnim`：出无动画版本，用来核对静态排版。
- `-SkipReveal`：出"点击之前"的状态，用来核对提问页在没点之前到底空不空。
- 环境变量 `DECK_SERIF` / `DECK_SANS` 覆盖字体名；换机器缺字体时用它指到本机有的字体。
- 插图块从脚本同级目录的 `art/ready/` 取同名 `.jpg`/`.png`；没有这个目录就只用文字页型。
- 宣纸肌理底：跑 `tools/make-paper.ps1` 生成 `art/ready/paper.jpg`，然后在每页第一个块放 `{ "type": "image", "art": "paper", "x": 0, "y": 0, "w": 960, "h": 540 }`——它会铺在最底层，质感统一又不压内容。
