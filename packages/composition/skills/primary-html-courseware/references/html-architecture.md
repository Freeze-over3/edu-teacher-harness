# 产物结构与构建方式

产物是**一个自包含的 HTML**。理解它的三个层次，出问题就知道该改哪儿：外壳（shell）→ 组件库（kit）→ 片段（你写的页）。

---

## 一、三层拼装

```
shell.html            外壳：<html data-preset data-stage> + #stage + 导航/讲稿/目录/帮助
   ├── {{KIT_CSS}}    kit.css 全量内联（令牌、版式、道具）
   ├── {{DECK_CSS}}   片段里的 <style id="deck-css">（本课特有样式）
   ├── {{SLIDES}}     片段里的 <section class="sl"> 若干
   └── {{KIT_JS}}     kit.js 全量内联（放映引擎）
```

`build_deck.py` 做的事：读片段 → 校验 → 把三块内容塞进 shell 模板 → 替换 `{{TITLE}}`、`{{PRESET}}`、`{{STAGE}}`、`{{NAMES}}` → 写盘并自检（BOM、外链、尺寸）。

片段里**不允许**出现 `<html>`、`<head>`、`<script>`、`<body>`；只允许 `<style id="deck-css">` 和 `<section class="sl">`。

---

## 二、舞台与缩放

```html
<div id="stage">            <!-- 1280×720，绝对定位，居中 -->
  <div id="progress-bar"></div>
  <section class="sl active">…</section>
  <section class="sl">…</section>
  <div class="hotzone l"></div><div class="hotzone r"></div>
  <div id="pageno">1 / 16</div>    ← 页码浮标（半透明，不可点）
  <aside id="notes-panel" hidden>…</aside>
  <section id="overview" hidden>…</section>
</div>
```

- `#stage` 固定 1280×720，`kit.js` 的 `fit()` 把 `--scale = min(w/1280, h/720)` 写到 `:root`，整块缩放——所以**页内永远不滚动**，字号永远是"设计像素"。
- 页是绝对定位铺满舞台；`.sl` 默认 `display:none`，`.sl.active` 才 `flex`。
- 页面骨架三段：`.hd`（页眉 h2 + 可选 kicker/chip）、`.bd`（页身，栅格）、`.ft`（页脚提示/按钮/计时）。

---

## 三、kit.js 负责什么（片段不用管）

| 模块 | 行为 |
| --- | --- |
| `fit()` | 窗口变化时重算 `--scale` |
| `go(i)` | 切页、更新进度条与页码、重置该页状态（隐藏项、选中项、时间轴、计时） |
| `advance/retreat` | 先让当前页的时间轴走一步，走完才翻页；点画面右/左与 `→/←` 共用一个入口 |
| `paintNotes/toggleNotes` | 讲稿面板（含本页时长、累计时长、下一页标题） |
| `toggleTimer` | 页 `data-timer` 秒倒计时 |
| `rollCall` | 从 `body[data-names]` 随机抽人写入 `.roll` |
| `overlay` | 目录 / 帮助浮层（目录按 `data-title` 自动生成） |
| `toggleLite` | `B` 键静态模式：关掉全部动画与过渡（投屏卡顿时的救命键） |
| `selfCheck` | 同页分数记法 `.frac` 的分子分母与 `--num/--den` 是否自洽，控制台报警 |

`DECK` 对外只暴露 `index / slides / timelines / go / step / reset / timer / roll / lite`——qa_render 就是靠它逐页翻页测试的。

---

## 四、令牌从哪来

`:root` 里三层叠加，后者覆盖前者：

1. `:root` 基础令牌（颜色、字号、页边距、字体栈）。
2. `html[data-stage="low|mid|high"]` 学段字号阶梯。
3. `html[data-preset="candy|chalk|nature|paper|picturebook|craft"]` 配色、圆角、投影、底纹。

所以：**换风格只改 `--preset`，换年级只改 `--stage`**，页面里一个 `#hex` 都不该出现。

---

## 五、字体与离线

- 只用系统字体栈：`PingFang SC / Microsoft YaHei / Noto Sans CJK SC`；标题在 `chalk`、`paper`、`picturebook` 下换楷体或宋体。
- 不引 @font-face、不引 CDN，保证断网可用、机房可用、U 盘拷走能用。
- 图形一律 CSS（渐变、`conic-gradient`、`clip-path`、伪元素）；需要精确数学图时才用内联 SVG。

---

## 六、为什么坚持单文件

- 教室电脑常常没网、装不了软件、播放器版本乱七八糟；一个 `.html` + 浏览器就是最稳的方案。
- 单文件便于微信/钉钉直接发、便于放进网盘、便于当附件交教研组。
- 代价是文件变大（16 页约 65–80 KB），这完全可以接受。

---

## 七、出问题先看哪

| 症状 | 先看 |
| --- | --- |
| 整页贴边、字号全乱 | 源文件是否有 BOM（`:root` 失效）→ `qa_render.py` 的令牌体检 |
| 某页版式怪 | 该页 `section` 的 `data-layout` 与 `div.bd` 的类是否一致 |
| 按钮/图示变形 | 是否用了清单外的类，或被父级 `.stack/.inline` 拉伸 |
| 交互点了没反应 | id 是否唯一、宿主是否在当前页、`data-steps` 与 `--sN` 是否配套 |
| 目录少了某页 | 那页 `section` 是否漏了 `class="sl"` |
