# pptx 输出规格（可移植渲染）

## 架构

内容与脚本分离：

- `deck.json`：UTF-8，装全部中文内容、坐标、配色、点击揭示标记。格式见 references/deck-schema.md。
- `tools/build-deck.ps1`：脚本正文全 ASCII，只读 JSON、只画形状。

这样做的三个好处：换机器不用改脚本（路径相对、Office 实现自动探测、字体名可覆盖）；换配色只改 theme.palette；改内容只改 JSON。

## 运行

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools\build-deck.ps1 -DeckPath deck.json -OutPath 课件.pptx
```

参数：`-DeckPath` 输入 JSON（默认取脚本同目录的 deck.json）；`-OutPath` 输出 pptx（默认取脚本同目录）；`-NoAnim` 渲染一份没有动画的版本，用来核对静态排版；`-SkipReveal` 渲染一份**跳过所有 click 块**的版本，就是"还没点之前"的画面，用来核对提问页在没点之前到底空不空。

环境变量 `DECK_SERIF` / `DECK_SANS` 覆盖 theme 里的字体名；`tools/sample-deck.json` 是 3 页可跑样例（封面／点击揭示页／圈字与支架框页），任何机器上先跑它验证渲染链路。

## 单位与坐标

- 画布 960 × 540 pt（13.33 × 7.5 英寸，任何 Office 同尺寸）。左右边距 72，内容宽 816，底边不超过 480，页脚区 498—520。
- 字号、位置、宽高、线宽在 COM 调用前**一律转 `[single]`**；PowerShell 会把双精度隐式转过去，但显式写出来能避免"整数坐标被当成数组索引"这类怪问题。
- 字号阶梯见 references/visual-system.md；正文不小于 28 pt。

## Office 兼容实现的接口差异

脚本按 PowerPoint.Application → KWPP.Application → WPP.Application 顺序探测。有些实现（WPS 演示某些版本）接口不全，遇到下列情况要绕开：

| 想做的事 | 别用 | 改用 |
|---|---|---|
| 组合形状 | Shapes.Range().Group()（抛 E_FAIL） | 单独画，不成组 |
| 改字体颜色 | ColorEffect / ColorEffect.To.RGB（不存在） | 直接设 Font.Color.RGB |
| 擦除方向 | Direction 只接受 1—4 | 用 1—4 之间的值，或不用擦除 |
| 形状动画 | 给形状设 AnimationSettings.EntryEffect（可能静默失效，不写进文件） | Slide.TimeLine.MainSequence.AddEffect，并回查 XML |

PowerShell 5.1 读 .ps1 按 GBK，脚本正文**不得含中文字面量**：中文、文件名、字体名一律走 UTF-8 JSON 或环境变量。

## 点击揭示（形状动画）

`AddEffect(shape, 10, 0, 1)`：效果 10 是淡入，level 0，trigger 1 表示点击触发。同一页多个效果按 `click` 序号排序后依次加入，每点一次进一组。时长设 0.5 s。

**回查**：PNG 导出呈现的是动画之后的状态，看不出"点击前"。核对动画要查 XML——每页 slideN.xml 里应出现 `presetClass="entr"` 的节点，数量与该页 click 块数一致。

## 圈字定位（按字宽，不按字数）

汉字是全宽，标点与拉丁字母不是，按字数估位置一定偏。做法：

1. 建一个临时文本框，装"目标字之前的那段文字"，同样字体与字号，边距归零；
2. 读 TextRange.BoundWidth，得到前缀实际宽度；
3. 再量一次目标字本身的宽度；
4. 按 x + 前缀宽 画描边框；
5. 删掉临时文本框。

量不到 BoundWidth 时退回估算（汉字 1.0 em、ASCII 0.56 em），并在交付时提醒老师复看一遍。

## 导出 PNG 自检

另起进程重新打开成品文件再逐页导出：

```powershell
$app.Presentations.Open($path); $slide.Export($png, "PNG", 1280, 720)
```

生成脚本不要顺手导出自检图——同一个进程里"边建边导"的字形渲染不可信。

## 排错表

| 现象 | 原因 | 处理 |
|---|---|---|
| `$app` 是空的 / Presentations 报 null | 函数里混了 Write-Output，返回值变成数组 | 函数只用 return 返回对象，别的输出改走脚本级变量 |
| 动画没写进文件 | 用了旧版 EntryEffect 接口 | 换 AddEffect，并回查 XML |
| 中文变成乱码 | 脚本按 GBK 读取，中文字面量被拆坏 | 中文移进 JSON；脚本正文全 ASCII |
| 生僻字部件错位 | 字体缺少该部件 | 换等义字（圈→标出／指出） |
| 文本框内容偏位 | 对齐设完没重新取 TextRange | 设完文字再取一次 TextRange 再设对齐 |
| COM 全部被拒 | 上次异常退出留下孤儿进程 | 结束该进程再重跑 |
