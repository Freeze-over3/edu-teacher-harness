// 教师端品牌：把上游首页大标题替换为产品名。
// 上游 locale 文本打包在 ui-conversation 的 client bundle 中，逐条幂等替换。
import { existsSync, readFileSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = join(dirname(fileURLToPath(import.meta.url)), '..')
const file = join(root, 'packages', 'composition', 'node_modules', '@deepseek-ai', 'dsh-client-ui-conversation', 'lib', 'client.js')
if (!existsSync(file)) {
  console.error('未找到教师端会话 bundle：' + file)
  process.exit(1)
}
const source = readFileSync(file, 'utf8')
const next = source.replaceAll('探索未至之境', 'meansfuture').replaceAll('明思未来', 'meansfuture')
if (next !== source) writeFileSync(file, next)
