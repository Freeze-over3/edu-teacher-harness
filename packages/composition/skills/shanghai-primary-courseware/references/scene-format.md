# 一份画布稿，两种放映文件

教师工作台可以把同一份画布稿交给现有导出器。随包脚本使用 Node.js、PptxGenJS 4.x 及其自带的 image-size 依赖。

```sh
node scripts/render.cjs lesson.json 输出目录
```

普通项目可使用已有的 `node_modules/pptxgenjs`。Codex 工作区可使用捆绑的 Node.js。若模块另有安装位置，将环境变量 `PPTXGENJS_MODULE` 设为其入口的绝对路径。产物为 `课件.pptx` 和 `课件.html`，图片均嵌入文件。

```json
{
  "title": "两条路线怎样比较",
  "grade": "五年级",
  "subject": "数学",
  "minutes": 3,
  "slides": [{
    "title": "哪段路更长",
    "minutes": 3,
    "background": "#FFF9E8",
    "scene": [
      {"type":"text","x":60,"y":46,"w":1160,"h":86,"text":"哪段路更长？","size":60,"bold":true,"color":"#0C4050"},
      {"type":"line","x":170,"y":250,"x2":920,"y2":250,"stroke":"#126F80","strokeWidth":12},
      {"type":"line","x":170,"y":400,"x2":710,"y2":400,"stroke":"#925038","strokeWidth":12},
      {"type":"text","x":60,"y":540,"w":1160,"h":90,"text":"先找起点，再比较两段路的终点。","size":38}
    ],
    "notes": "让学生在投影上指给同伴看，再说比较的依据。"
  }]
}
```

画布固定 1280 × 720。原点在左上角。长度和字号的输入单位均为像素，PPTX 按 96 px = 1 英寸、1 px = 0.75 磅换算。数组后面的元素覆盖前面的元素。每页的 `scene` 包含全部学生屏内容，页标题 `title` 用于识别这一页。需要显示的标题、题目、材料、单位、图例和操作指令都要写进画布。教师区可填 `notes`、`answer` 及 `minutes`。若给出总用时，逐页用时须与之相符。

| 元素 | 必需字段与可选设置 |
|---|---|
| `text` | `x,y,w,h,text`。可设 `size,color,bold,align,lineHeight,font`。对齐取 `left/center/right`。字号默认 32 px，行距默认字号的 1.25 倍。文字从框顶开始，在每个行距内垂直居中。用 JSON 换行符 `\n` 在语意完整的位置断行。每行在 PPTX 中可独立编辑。 |
| `rect`、`ellipse` | `x,y,w,h`。可设 `fill,stroke,strokeWidth`；缺省填色与边线透明。`rect` 的 `radius` 指圆角半径，最多为短边的一半。 |
| `line` | `x,y,x2,y2` 为两端坐标。可设 `stroke,strokeWidth`。排布坐标轴、引线时可与其他原生部件叠放。 |
| `image` | `x,y,w,h,path,alt`。PNG 或 JPG 的路径相对于稿件，按原比例居中完整放入框内；需要满版时，准备与画框比例一致的原图。 |

颜色采用六位十六进制，例如 `#174F67`。每种元素都可用 `opacity` 调整不透明度，范围 0–1。默认正文使用 Microsoft YaHei；若选择其他字体，请确认教师端已安装。PPTX 用原生文字、形状和图片保存，HTML 用相同坐标缩放显示。教师提示默认收起，翻页后自动收起。离线 HTML 可以使用左右方向键。

投影前逐页在 HTML 和 PPTX 放映或渲染结果中查验换行、单位、文字与示意对象的对应位置。文字按作者给定的行边界输出；不同设备的替代字体有字宽差异，同一行末尾留出余量。单页材料在窄屏上整体缩放，课堂可横屏查看。

当字形本身是教学材料，先用实际字号、实际字体试排本课会教的整组字符。拼音要同时看带不同声调的同一韵母，检查单层字形和调号位置是否一致。分别放大查看 PPTX 导出的页面和离线 HTML；两者均能显示文字也可能混入了形状不同的替代字。选用覆盖整组字符的字体后再排整课。

如本机装有 Playwright，可用 `node scripts/check-html.cjs lesson.json 输出目录/课件.html 截图目录` 自动翻完每页，检查两种投影视口、可编辑文字对应关系、越界或相交、离线图片与教师备注。Windows 默认使用 Edge，其他环境可用已安装的 Chromium 或指定 `COURSEWARE_BROWSER_CHANNEL`。检查结果需要结合实际截图判断，尤其是图形的比例、引线末端、答案出现时机及图片细节。

完整课在 JSON 顶层填写 `grade`、`subject`、`title` 和 `coverGoal`。第一页的可编辑文字实际呈现这四项，允许在词组之间换行。`coverGoal` 写一个儿童可理解、课末可观察的动作。上面的三分钟示例是一段活动。

PowerPoint 可用 `python scripts/check-pptx.py lesson.json 输出目录/课件.pptx` 核对原生文字、插图数量、备注和课时。完整课加 `--full-lesson` 检查封面四项。从同一份 PPTX 用 Office 或 LibreOffice 导出 PDF 后，装有 PyMuPDF 的环境可追加 `--pdf 输出目录/课件.pdf`，逐页核对投影文字。用实际渲染出的页图再检查剪线、折痕、图例和角色台词的位置。
