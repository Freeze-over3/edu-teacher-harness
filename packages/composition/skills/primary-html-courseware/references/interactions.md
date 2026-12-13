# 课堂互动与放映控制

课件是"老师手里的东西"，不是网页。互动只有五件套，够用、稳定、离线可用。**每一件都靠 `data-*` 属性驱动，不需要写 JS。**

---

## 一、五件套

### 1. 逐步揭示（点一下亮一步）
```html
<div class="stack">
  <p>第一步：把纸对折</p>
  <p id="s2" hidden>第二步：涂满其中一半</p>
  <p id="s3" hidden>第三步：展开，中间有一道折痕</p>
</div>
<button class="btn" data-toggle="s2">看第二步</button>
<button class="btn ghost" data-toggle="s3">看第三步</button>
```
- `data-toggle="元素id"`：点一下切换该元素显隐，按钮自己会加 `.on`（按下态）。
- 用途：答案、结论、分步推理、易错点。
- 禁忌：一页放超过 3 个"隐藏点"，学生会找不到；隐藏后的结论不要影响版面高度（用 `hidden` 时内容区最好留得住）。

### 2. 猜想 + 反馈（先猜再讲）
```html
<p>你猜哪个大？</p>
<div class="inline">
  <button class="btn sm pick" data-pick data-fb="对，1/2 大。" data-ok>1/2 大</button>
  <button class="btn sm pick" data-pick data-fb="再看一眼：分母越大，每份越小。">1/4 大</button>
  <button class="btn sm pick" data-pick data-fb="一样大？把两条纸条叠一叠就清楚了。">一样大</button>
</div>
<button class="btn" data-submit disabled>提交</button>
<p data-feedback></p>
```
- 选中项加 `.on`；`data-submit` 未选前是灰的；点了把选中项的 `data-fb` 写进 `[data-feedback]`。
- `data-ok` 表示这一项是对的 → 反馈文字变绿（`.ok`），否则变红（`.no`）。
- 用途：导入、易错判断、投票式提问。**错选项的反馈要写成"引导"而不是"错"**。

### 3. 倒计时
```html
<span class="timer">2:00</span>
<button class="btn sm" data-timer-btn>开始计时</button>
```
页 `section` 上写 `data-timer="120"`（秒）。点按钮开始/停止，归零停住。按 `T` 也能开关。
用途：口算、随堂练、小组讨论——**限时让练习变成课堂活动**。

### 4. 随机点名
```html
<span class="roll">点"点名"随机抽一位</span>
<button class="btn sm" data-roll-call>点名</button>
```
名字来自 `body data-names="张小明,李小红,…"`（build 时用 `--names` 传入）。按 `R` 也能触发。
用途：检查预习、请人复述。

### 5. 过程演示（时间轴）——两种驱动方式

**(a) 键盘逐步（首选，必备至少一页）**：把 `data-timeline="n"` 写在**页身 `.bd`** 上。放映时按 `→` 先走步（不翻页），走完再按才翻页；`←` 逐步回退。

```html
<div class="bd host" data-timeline="4">
  <div class="fold-demo"><div class="pane l"></div><div class="pane r"></div>
    <div class="mid"></div><div class="paint"></div></div>
  <div class="stack">
    <div class="tl" id="fold">
      <div class="n1">两边正好对上</div>
      <div class="n2">涂满其中一半</div>
      <div class="n3">展开，中间一道折痕</div>
      <div class="n4">涂色部分就是 1/2</div>
    </div>
    <p class="tl-step">0 / 4</p>
  </div>
</div>
```

**(b) 按钮驱动**：把 `data-steps="n"` 写在被操作的元素上，用按钮点：
```html
<div class="bd rhost" id="p6" data-steps="3">…</div>
<button class="btn sm" data-step-next="p6">下一步</button>
<button class="btn sm ghost" data-step-reset="p6">重来</button>
```
两种方式的 `--s1…--sN` 都写在**宿主元素**上（`data-timeline` → `.bd` 上；`data-steps` → 该元素上），在片段 CSS 里这样用：
```css
#p4 .fold-demo .pane.r { transform: rotateY(calc(var(--s1,0) * -180deg)); }
#p4 .fold-demo .paint  { opacity: var(--s2,0); }
#p4 .tl .n1 { opacity: calc(.45 + .55 * var(--s1,0)); }
```
- `.tl-step` 是"0 / 4"计数器，会自动更新；**没有它就看不到进度**，qa_deck 会报错。
- 同一个宿主不要同时用两种驱动，会互相覆盖 `--sN`。

---

## 二、放映控制（老师按键）

**屏幕上没有任何翻页按钮**——点画面就是翻页：右侧 82% 点一下 → 下一页，左侧 18% 点一下 → 上一页；点到按钮/选项/分步控件时不会翻页，交给控件自己处理。鼠标移到左右边缘会出现一个很淡的 `‹ ›` 提示。

| 键 | 作用 | 键 | 作用 |
| --- | --- | --- | --- |
| `→` `↓` `空格` | 前进一步 / 翻页 | `←` `↑` | 后退一步 / 上一页 |
| `Home` / `End` | 首页 / 末页 | `PageUp/Down` | 整页翻 |
| `N` | 讲稿面板（含"本页约几分钟、累计几分钟、下一页标题"） | `O` | 目录（点标题直接跳） |
| `R` | 随机点名 | `T` | 倒计时开关 |
| `B` | 静态模式（关掉所有动画，投屏卡顿时用） | `F` | 全屏 |
| `?` `/` | 帮助（所有快捷键都写在这里） | `Esc` | 关闭浮层 |

**操作方式只写在帮助层和讲稿里，不写在幻灯片上。** 页脚写"按 → 翻页"这类句子，学生会看懵、老师投影时会尴尬；`qa_deck.py` 会扫出这类文案并警告。

---

## 三、讲稿（`data-notes`）

- 只给老师看，投影上永远不出现。
- 写法：**先说要做什么（30 字内），再写要追问什么，最后写时间**。
  > 例："请学生先猜，别急着评判。追问：你是怎么比的？留 40 秒给同桌说。此页约 3 分钟。"
- 长度 40–120 字最佳；>220 字 qa_deck 会警告（讲稿不是逐字稿）。
- `data-duration` 与讲稿里的时长要一致，否则老师按面板计时会乱。

---

## 四、易踩的坑

1. **隐藏元素也要占位**：`hidden` 的元素不占高，揭示时版面会跳。要么把它放在 `.card` 底部预留空间里，要么用 `.dim` 先淡显（`opacity:.55`）再"点亮"。
2. **`data-toggle` 的 id 必须在本页唯一**，跨页重名会导致点了没反应。
3. **时间轴宿主必须在当前页**（`.sl.active` 内），否则 `stepTimeline` 找不到它，按 `→` 直接翻页。
4. **`data-timeline` 写在 `.bd` 上，不是 `<section>` 上**；写成 section 属性不会报错，但按 `→` 会直接翻页——这是最常见的"演示不走"。
5. **`data-steps`/`data-timeline` 的数量要与 `.n1..nN` 和 CSS 里用到的 `--s1..--sN` 一致**，多一个少一个都会出现"按了没变化"。
6. **不要自己写 `<script>`**——索引、缩放、讲稿、目录都由 `kit.js` 管；片段里只允许 `<style id="deck-css">` 和纯 HTML。
