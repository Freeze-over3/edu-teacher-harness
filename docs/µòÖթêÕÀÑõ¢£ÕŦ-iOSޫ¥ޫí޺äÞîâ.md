# 教师工作台 iOS 视觉规范

参考的公开技能与资料：

- [al1h3n/apple-skills](https://github.com/al1h3n/apple-skills)：`ios`、`liquid-glass`，覆盖 HIG、动态字体、8pt 节奏、44pt 触控、连续圆角、Sheet 与 Liquid Glass。
- [tzzs/apple-design-skill](https://github.com/tzzs/apple-design-skill)：把 Apple HIG 整理成可供 Agent 直接查阅的参考。
- [AyushRajSinghParihar/apple-human-interface-skills](https://github.com/AyushRajSinghParihar/apple-human-interface-skills)：按 HIG 主题拆分的 13 个子技能。

## 设计令牌

| 类别 | 值 |
| --- | --- |
| 字体 | `-apple-system, BlinkMacSystemFont, "SF Pro Text", "PingFang SC"` |
| 正文 / 辅助 | 14px / 13px |
| 标题 | 卡片标题 17px / 600，弹层标题 17px / 600 |
| 触控高度 | 按钮、输入框不低于 40px；侧栏行 44px |
| 圆角 | 卡片 18px，输入 11px，按钮 12px，Sheet 24px |
| 间距 | 8pt 节奏：8 / 12 / 16 / 20 / 24 |
| 背景 | 浅色 `#f2f2f7`，深色 `#000` |
| 卡片 | 浅色 `#fff`，深色 `#1c1c1e` |
| 强调色 | 浅色近黑 `#1a1a1a`，深色近白 `#f5f5f7` |
| 状态色 | 仅错误保留暗红 `#b42318`，其余全部黑白灰 |
| 分隔线 | 浅色 `rgba(60,60,67,.16)`，深色 `rgba(84,84,88,.54)` |

## 组件

- 卡片：分组列表式白色卡片，细描边和极浅阴影，不做重投影。
- 表单：灰色填充、无边框输入，聚焦时白色底加近黑焦点环。
- 按钮：主按钮近黑填充；次按钮灰色填充、近黑文字；按压缩放到 0.96。
- 分段控件：灰色轨道 + 白色选中块，用于资料类型。
- 开关：44×27 的 iOS 开关，打开为近黑色轨道。
- 列表：行高 44px，行间发丝线；选中项浅灰底、近黑文字。
- 待办：iOS 提醒事项式行，左侧空心圆、标题 16px、日期 13.5px 灰色。
- 表格：去掉竖向网格，只保留横向分隔线，表头浅灰。
- 侧栏：208px 半透明材质，选中项浅灰胶囊；收起时只留 44px 图标。
- 品牌：无底色 MS 线标 + `meansfuture` + 黑底 `HARNESS` 小徽标。
- Sheet：底部弹出，顶部抓手，24px 圆角，底部贴边。

## 动效

- 页面切换：透明度 + 8px 上移，340ms，`cubic-bezier(.22,1,.36,1)`。
- Sheet：从底部 48px 弹入，480ms 弹簧曲线。
- 菜单：从上方 4px 淡入，240ms。
- 按钮按压：0.96，240ms。
- 侧栏选中：背景和颜色 220ms 过渡。
- `prefers-reduced-motion` 下关闭页面、Sheet、菜单动画。

## 实现约束

固定定位的 Sheet 不能被带 `transform`、`filter`、`backdrop-filter` 的祖先包住，否则会相对卡片定位。页面入场只使用透明度和外边距，卡片不使用 `transform`/`backdrop-filter`；侧栏和菜单才使用毛玻璃。

## 覆盖范围

登录页、通知中心、备课、作业、班级育人、资源库、会议记录、设置入口、侧栏、底部操作区、报告预览与会议纪要等弹层均使用同一套令牌与动效。
