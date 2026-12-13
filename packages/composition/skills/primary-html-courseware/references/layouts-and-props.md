# 版式与道具清单

这一份是"能直接抄"的清单。写片段时**只准用这里出现的类名**，不要临时发明 grid、不要手写 `<div style="display:grid;grid-template-columns:...">`——qa_deck 会把行内 `font-size` 判错，而临时布局会让整套课件失去统一的留白节奏。

---

## 一、页的骨架（每页都一样）

```html
<section class="sl" data-layout="host" data-duration="4" data-title="对折得到一半"
         data-notes="讲稿 40–120 字，只给老师看。">
  <header class="hd"><h2>对折一次，就得到一半</h2></header>
  <div class="bd host" data-timeline="3">
    <div class="fold-demo">…</div>
    <div class="stack">…</div>
  </div>
  <footer class="ft"><span class="note">按 → 走一步，按 ← 退一步</span></footer>
</section>
```

- `data-layout` 是页的版式名（下面十条之一），**必须**同时写在 `<section>` 和页身 `<div class="bd …">` 上，两处要一致（build 会校验）。
- `data-duration` 1–9 的整数，全篇相加 ≈ 课时分钟数。
- `data-title` 给目录用；`data-notes` 是讲稿（≥30 字，40–120 最佳）。
- `<header class="hd">` 里只放一个 `h2`；**封面/结束页不放 `h2`**，改放 `.kicker` + 页身里的 `h1`。`.hd .grow` 把右侧小标签推到最右。
- `<footer class="ft">` 选填，放一句提示、一个按钮组或 `.timer`。多数页有，页面才有统一的收脚。
- 过程演示：`data-timeline="n"` 写在**页身 `.bd`** 上（详见 `interactions.md`）。

---

## 二、十种版式（`bd` 后面的词）

| 版式 | 版面 | 什么时候用 |
| --- | --- | --- |
| `c` | 单列居中，`place-items:center` | 封面、结论、口号、结束页 |
| `lr` | 左右各 50% | 左图右文 / 左题右答，最常用的讲解页 |
| `host` | 左 60% 主视觉 + 右 40% 文字 | **过程演示、实物图、大图示**（默认首选） |
| `rhost` | 左 40% 文字 + 右 60% 主视觉 | 先说话再看图（定义页） |
| `tb` | 上主区 + 下说明条 | 主视觉要占满，底下挂一句结论 |
| `bt` | 上提示条 + 下主区 | 顶部一句任务/规则，下面铺练习或图示 |
| `rows2` | 上下两行等分 | 两组对比、两组练习；行内 `card` 自动垂直居中 |
| `cards3` | 三列等宽 | 三条目标、三个例子、三道题 |
| `cards4` | 四列等宽 | 四个词卡、四道口算、四个选项 |
| `quad` | 2×2 | 四格分类、四步流程、四个判断 |

选型口诀：**一页只讲一件事**。一件事需要一个"看的东西"→ `host`；需要两个东西比 → `rows2`/`lr`；需要并列三条以上 → `cards3/4`；只是把一句话砸出来 → `c`。

版式节奏要求（qa_deck 会统计）：全篇 ≥4 种版式，且**不要连续三页同一个版式**。

---

## 三、容器与文字原子

```html
<div class="card">…</div>                 <!-- 白卡片，默认内边距 -->
<div class="card tint">…</div>            <!-- 浅底色卡片：放"结论/提示" -->
<div class="card quote">…</div>           <!-- 左侧粗色条：放教材原句、定义 -->
<div class="card center-all">…</div>      <!-- 卡片内部居中：图示 + 一行字 -->
<div class="stack">…</div>                <!-- 竖排，间距 12px -->
<div class="inline">…</div>               <!-- 横排不换行 -->
<div class="wrap">…</div>                 <!-- 横排可换行 -->
<div class="goals"><div class="goal">会说 1/2 的意思</div>…</div>   <!-- 打勾的目标项 -->
<div class="checks"><p>…</p><p>…</p></div>                          <!-- 打勾的回顾项 -->
<dl class="kv"><dt>分子</dt><dd>取了几份</dd>…</dl>                  <!-- 术语对照 -->
<table class="mini">…</table>                                        <!-- 小表格 -->
```

文字：`<p>` 正文、`<h3>` 卡片标题（红色）、`.lead` 稍大正文、`.note` 小灰字、`.kicker` 字距小标、`.mark` 红色强调、`<span class="hi">` 黄色荧光笔、`.dim` 压暗、`.tight` 去掉段间距。

> 正文上限：低年级 34 字 / 中年级 60 字 / 高年级 80 字（去按钮、去隐藏元素后统计）。超了就拆页，别缩字号。

---

## 四、道具（视觉锚点）

### 1. 分数记法 `.frac`
```html
<span class="frac mid"><span class="n">1</span><span class="l"></span><span class="d">4</span></span>
```
结构固定：**分子 `.n` → 分数线 `.l` → 分母 `.d`**（顺序不可改，kit.js 的自检会读它核对 `--den/--num`）。
尺寸用 `.frac.mid`（48px）、`.frac.big`（88px）；要更大就 `style="font-size:var(--fs-h1)"`，不要写死 px。

### 2. 等分条 `.bar`（分数的最强视觉）
```html
<div class="bar" style="--den:4;--num:1"><div class="fill"></div><div class="ticks"></div></div>
```
- **两个子元素缺一不可**：`.fill` 是涂色块，`.ticks` 是等分刻度线；少了 `.ticks` 学生数不出几份，少了 `.fill` 就是个空框（投影上很刺眼，`qa_render.py` 会报"道具空壳"）。
- `--den` 分成几份，`--num` 涂几份；`.fill.cool` 换成蓝色（对比时用）。
- `.bar.tall` 更高；`.bar.uneven` 表现"没平均分"的反例（这是难点页的杀手锏）。
- 多条比较用 `.bars` 容器：`.bar.a`（上）、`.bar.b`（下）、`.drop`（虚线落差标）、`.tag`（条旁边的标注）。

### 3. 圆饼 `.pie` / 方格 `.sq`
```html
<div class="pie" style="--den:4;--num:1"></div>              <!-- 自成一体，无需子元素 -->
<div class="pie uneven" style="--den:3;--num:1"></div>       <!-- 不平均的反例 -->
<div class="sq" style="--den:4;--num:1"><div class="fill"></div><div class="ticks"></div></div>
<div class="sq grid2"><div class="fill"></div><div class="ticks"></div></div>    <!-- 2×2 四格 -->
<div class="sq strips"><div class="fill"></div><div class="ticks"></div></div>   <!-- 四条 -->
<div class="sq diag" style="width:84px;height:84px"></div>                       <!-- 对角折痕，纯 CSS -->
```
`--num` 只决定涂色格的个数/顺序，用 `.sq .fill` 时按格子填。**`.sq` 同样要 `.fill` + `.ticks`**（`.diag` 除外），否则只有外框没有格线。

### 4. 时间轴 `.tl`（难点必须分解）
```html
<div class="bd host" data-timeline="4">     <!-- 键盘 →/← 逐步驱动 -->
  <div class="tl">
    <div class="n1">两边正好对上</div>
    <div class="n2">涂满其中一半</div>
    <div class="n3">展开，中间一道折痕</div>
    <div class="n4">涂色部分就是 1/2</div>
  </div>
  <p class="tl-step">0 / 4</p>
</div>
```
四/五个节点用 `.n1`…`.n5`，逐个点亮（底值 0.45，点亮 1）。用按钮驱动时改成在元素上写 `data-steps="4"` + `data-step-next="id"` 按钮（见 `interactions.md`）。**任何"过程类"难点（折、剪、量、算、写笔顺）都应该做成时间轴，而不是一段说明文字。**

### 5. 折纸演示 `.fold-demo`
```html
<div class="fold-demo"><div class="pane l"></div><div class="pane r"></div>
  <div class="mid"></div><div class="paint"></div></div>
```
配合 `--s1/--s2/--s3` 三个变量做"对折 → 涂色 → 展开"，页码级 `data-steps="3"` 时点一下走一步。

### 6. 实物拟态 `.obj`
```html
<span class="obj" style="--sz:150px;background:radial-gradient(circle at 40% 35%,#F6C87A,#D8912F)"></span>
<span class="obj sheet"></span>          <!-- 纸片 -->
<span class="obj plate"></span>          <!-- 盘子 -->
<span class="obj half"></span>           <!-- 左半圆 -->
<span class="obj half r"></span>         <!-- 右半圆 -->
<span class="obj cut"></span>            <!-- 右半裁掉 -->
<span class="obj sm"></span> / <span class="obj xs"></span>
```
用渐变 + 圆角做出"月饼、苹果、纸片、盘子"，比扁平色块有质感。

### 7. 其他
```html
<div class="ribbon" style="--seg:5"><span class="seg on"></span><span class="seg"></span>…</div>  <!-- 彩带分段 -->
<div class="ruler" style="--seg:5"><span class="seg"></span>…</div>                               <!-- 尺子 -->
<div class="numline"><div class="axis"></div><div class="marks" style="--seg:10"></div>
  <div class="pt" style="left:25%"></div></div>                                                   <!-- 数轴 -->
<div class="tiles" style="--cols:4"><span class="tile on"></span>…</div>                          <!-- 格子图 -->
<div class="chart"><div class="col"><div class="v" style="--v:62"></div><span>三班</span></div>…</div>
<div class="flow"><div class="step">先分</div><div class="arrow"></div><div class="step">再取</div></div>
<div class="wordcard"><b>half</b><span class="ipa">/hɑːf/</span><span class="cn">一半</span></div>
<div class="tzg"><span class="ch">木</span></div>                                                <!-- 田字格 -->
<div class="hanzi">春</div>                                                                      <!-- 大字 -->
<div class="deco blob"></div>  <!-- 也可 chalk / corner / tape / sticker -->
```

**反例红线**：不要用一整块 `<div style="width:200px;height:120px;background:#f99">` 当"图示"。抽象概念必须有可数的分格、可看的文字、可点的按钮。

---

## 五、常见组合（照抄即可）

```html
<!-- A. 讲一个概念：左大图右要点 -->
<div class="bd host">
  <div class="center-all"><div class="bar" style="--den:4;--num:1"><span class="fill"></span></div>
    <p class="note">把一张纸平均分成 4 份，涂 1 份</p></div>
  <div class="stack"><h3>四分之一</h3><p>平均分成 4 份，取其中 1 份。</p>
    <p><span class="frac mid"><span class="n">1</span><span class="l"></span><span class="d">4</span></span> 读作四分之一</p></div>
</div>

<!-- B. 三道并列练习 + 揭晓 -->
<div class="bd cards3">
  <div class="card center-all"><div class="pie" style="--den:2;--num:1"></div>
    <button class="btn sm" data-toggle="a1">对答案</button><p id="a1" hidden>二分之一</p></div>
  …
</div>

<!-- C. 比一比：上条 + 下条 + 落差点 -->
<div class="bd tb">
  <div class="bars"><div class="bar a" style="--den:2;--num:1"><span class="fill"></span></div>
    <div class="bar b" style="--den:4;--num:1"><span class="fill"></span></div>
    <div class="drop" style="left:50%"></div></div>
  <p class="note">分的份数越多，每份越短。</p>
</div>
```
