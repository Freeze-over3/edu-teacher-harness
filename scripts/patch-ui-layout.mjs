// DSH 布局补丁（钉版本依赖源码，逐条幂等，DSH 升级后必须重跑——见 docs/upgrade-checklist.md）：
// 1) dsh-client-ui-layout：侧栏展开默认 280px -> 208px，拖拽下限 264 -> 200。
// 背景：布局引擎把展开宽度钳制在 [200,420]，运行时改写 gridTemplateColumns 会与 React 渲染
// 互相覆盖导致侧栏跳动。收起态宽度、行距和开合动画全部交回 dsh-client-ui-sidebar 原生实现，
// 这里不再改侧栏 CSS，也不再用 !important 覆盖 sidebar 的 width。
import { readFileSync, writeFileSync, existsSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = join(dirname(fileURLToPath(import.meta.url)), '..')

// [原串, 新串, 期望出现次数]：上下文足够长，避免误替换无关数字
const TARGETS = [
  {
    path: join('packages', 'composition', 'node_modules', '@deepseek-ai', 'dsh-client-ui-layout', 'lib', 'client.js'),
    replacements: [
      ['clampWidth(sidebar, 264, 420)', 'clampWidth(sidebar, 200, 420)', 1],
      ['clampWidth(sidebar, 132, 420)', 'clampWidth(sidebar, 200, 420)', 1],
      ['clampWidth(px, 264, 420)', 'clampWidth(px, 200, 420)', 1],
      ['clampWidth(px, 132, 420)', 'clampWidth(px, 200, 420)', 1],
      ['layoutInfo.sidebar === 0 ? 280 : layoutInfo.sidebar', 'layoutInfo.sidebar === 0 ? 208 : layoutInfo.sidebar', 1],
      ['layoutInfo.sidebar === 0 ? 140 : layoutInfo.sidebar', 'layoutInfo.sidebar === 0 ? 208 : layoutInfo.sidebar', 1],
      ['Math.min(layoutInfo.sidebar || 280,', 'Math.min(layoutInfo.sidebar || 208,', 1],
      ['Math.min(layoutInfo.sidebar || 140,', 'Math.min(layoutInfo.sidebar || 208,', 1],
      ['sidebar: 280,', 'sidebar: 208,', 1],
      ['sidebar: 140,', 'sidebar: 208,', 1],
      ['d.layoutInfo.sidebar === 0 ? 280 : 0', 'd.layoutInfo.sidebar === 0 ? 208 : 0', 1],
      ['d.layoutInfo.sidebar === 0 ? 140 : 0', 'd.layoutInfo.sidebar === 0 ? 208 : 0', 1],
    ],
  },
]

let anyChanged = 0
for (const target of TARGETS) {
  const file = join(root, target.path)
  if (!existsSync(file)) {
    console.error('未找到：' + file + '（先在 packages/composition 执行 npm install）')
    process.exit(1)
  }
  let source = readFileSync(file, 'utf8')
  let changed = 0
  for (const [from, to, expected] of target.replacements) {
    const count = source.split(from).length - 1
    if (count === 0 && source.split(to).length - 1 === expected) continue // 已打过
    if (count !== expected) {
      console.error(`替换项出现次数不符（期望 ${expected} 实际 ${count}）：${from}——DSH 版本可能已变，请人工核对`)
      process.exit(1)
    }
    source = source.split(from).join(to)
    changed += 1
  }
  if (changed > 0) {
    writeFileSync(file, source)
    console.log(`补丁已应用（${changed} 项）：` + file)
    anyChanged += changed
  }
}
if (anyChanged === 0) console.log('已打过补丁，全部跳过')
