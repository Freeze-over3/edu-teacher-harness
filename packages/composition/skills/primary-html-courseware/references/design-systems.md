# 风格包（design pack）：一个课件一种气质，不是一种模板

## 0. 为什么不做"一套令牌"

参考 [awesome-design-md](https://github.com/VoltAgent/awesome-design-md)（MIT，84 份 `DESIGN.md`）：它给的不是"最好的设计"，而是**84 套彼此完全不同的系统**——Claude 是奶油底 + 衬线 + 珊瑚色，Stripe 是渐变与冷紫，Notion 是黑白 + 插画，SpaceX 是近黑与极小的字距。

每份 `DESIGN.md` 的结构都一样：**令牌（YAML）+ 规则（散文）+ 为什么（Principles）**。也就是说，可复用的是**结构**，不可复用的是**气质**。

所以本课件库的做法：
- **结构层**（版式、间距节奏、道具形状、翻页引擎）只有一套，写死在 `kit.css` / `kit.js`。
- **气质层**（颜色、字体栈、圆角尺度、阴影体系、标题政策、卡片性格、装饰）做成 10 个**风格包**，`data-preset` 一切换，同一份片段就是另一种长相。

一条硬规矩：**页面里不写颜色、不写字体、不写阴影**，只写 `var(--*)`；要新的感觉就换包，不要在页面上打补丁。

---

## 1. 十个包

| `--preset` | 气质 | 适合 | 一眼特征 |
| --- | --- | --- | --- |
| `candy` | 暖橙奶油，亲和 | 低中年级通用 | 奶油底、珊瑚按钮、大圆角、白卡片带柔影 |
| `chalk` | 墨绿黑板 + 楷体 | 中高年级常态课 | 深绿底 + 细网格、暖白字、琥珀强调 |
| `nature` | 草木青，干净 | 科学、自然、劳动 | 浅绿底、纯白卡片、赭石点缀 |
| `paper` | 宣纸 + 宋体 | 语文、古诗词、整本书 | 米白底、细竖线、深蓝主色、小圆角 |
| `picturebook` | 奶油 + 楷体 | 低年级语文、绘本、写话 | 暖白底、柔彩光斑、赭红标题 |
| `craft` | 手作纸板 | 美术、劳动、活动课 | 粗黑描边 + 硬投影（无模糊） |
| `editorial` | 报纸编辑 | 高年级语文、道法、历史 | 无卡片框、宋体大标题、暗红点色、2px 直角 |
| `studio` | 极简专注 | 数学、信息、复习课 | 纯白、1px 灰线、无阴影、只有一个蓝 |
| `noir` | 深色技术 | 科学、信息、专题课 | 近黑底、薄荷绿强调、卡片微光 |
| `bloom` | 渐变柔彩 | 美术、音乐、班会 | 粉紫渐变底、紫主色、超大圆角 |

**投影条件也要算进去**：教室投影偏灰、对比度差时，`studio`（纯白）与 `noir`（深底浅字）比 `candy` 更稳；教室光线很亮时，`noir` 会变灰，改 `chalk`。

---

## 2. 怎么选（三步，不超过 30 秒）

1. **看内容的气质**，不是学科名字：讲故事 → `picturebook`；讲结构 → `studio`；讲现象 → `nature` / `noir`；讲文本 → `paper` / `editorial`；做东西 → `craft`。
2. **看学段**：低年级别用 `editorial` / `noir`（信息密度与对比度都偏高）；高年级别用 `bloom`（显得轻）。
3. **看场合**：公开课可以用气质更强的包（`chalk` `editorial` `noir`）；随堂常态课优先 `candy` `studio` `nature`。

判据只有一句：**同一份教案，换包之后像另一节课，但内容一个字没变。**

---

## 3. 一个包能改什么

| 变量 | 作用 | 例子 |
| --- | --- | --- |
| `--bg` `--bg2` `--bg-img` | 底色与装饰图案 | `noir` 近黑 + 细网格 |
| `--ink` `--ink2` `--line` `--hairline` | 字色与线色 | `editorial` 用近黑 hairline |
| `--pri` `--pri2` `--on-pri` `--sec` `--acc` | 强调色与配对前景色 | `chalk` 的 `--on-pri:#23302B`（深字压亮底） |
| `--title` `--h3-color` `--rule` | 标题政策：中性 or 强调色；标题下短线的颜色 | `candy` 中性墨色；`chalk` 琥珀标题 |
| `--font-head` `--head-weight` `--head-track` | 标题字体、字重、字距 | `paper` 宋体 800；`editorial` 宋体 700 + `-.02em` |
| `--radius` `--radius-s` `--btn-radius` | 圆角尺度 | `craft` 4–8px；`bloom` 18–28px |
| `--shadow` `--shadow-s` `--card-shadow` | 阴影体系 | `studio` 无影只留线；`craft` 硬投影 |
| `--card-bg` `--card-bd` | 卡片性格：白卡、透明、粗框 | `editorial` 透明无框；`craft` 3px 黑框 |
| `--obj1..3` | 图示道具的三档色（月饼、方块、条带） | 各包按主色推导 |

---

## 4. 新增一个风格包（15 行）

1. 在 `assets/kit.css` 的"风格包"区复制一段，改名字与 12 个变量。
2. 在 `scripts/build_deck.py` 的 `PRESETS` 里加一行（名字必须与选择器一致）。
3. 构建两次、截图对比：**同一页在两个包里要像两节课**，否则只是换色。

```css
/* 示例：借 Stripe 的"渐变 + 冷紫"，做一版高年级信息课 */
html[data-preset="aurora"] {
  --bg: #F7F8FC; --bg2: #EDEFFA; --ink: #131629; --ink2: #5A5F7A;
  --line: #E1E4F2; --hairline: #E1E4F2; --card: #FFFFFF;
  --pri: #635BFF; --pri2: #4B44D6; --on-pri: #FFFFFF;
  --sec: #0EA5E9; --acc: #F5B93B;
  --radius: 16px; --radius-s: 10px;
  --card-bd: 1px solid #E1E4F2; --card-shadow: 0 8px 24px -16px rgba(19, 22, 41, .4);
  --bg-img: linear-gradient(160deg, #EEF1FF 0%, #F9F7FF 45%, #FFFFFF 100%);
  --obj1: #C7C4FF; --obj2: #8B84F5; --obj3: #4B44D6;
}
```

---

## 5. 三条别做

1. **别在一页里混两个包**：一个课件只允许一个 `data-preset`；要"某页特殊"，改的是版式不是配色。
2. **别在页面上写 `#hex`**：要新颜色就加包或改包，页面里只有 `var(--pri)` 这种引用。
3. **别用包来补内容缺陷**：一页字太多，换 `noir` 也压不住——那是该拆页。
