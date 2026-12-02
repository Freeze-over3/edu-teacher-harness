/**
 * 契约检查：页面调用的每个 `api(方法, 路径)` 都必须在桥接白名单里，且方法一致。
 *
 * 这两处是手写的同一份事实——页面写错路径、桥接漏开一条规则，都会让教师在界面上
 * 看到"未开放该操作"。用脚本把两边对起来，比上线后逐个点页面便宜。
 *
 * 用法：node scripts/check-contract.mjs
 */
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const clientSource = readFileSync(join(here, '..', 'packages', 'client-education', 'lib', 'client.js'), 'utf8')

process.env.EDU_DATA_DIR = here
const bridge = await import(pathToFileURL(join(here, '..', 'packages', 'composition', 'bridge', 'index.js')).href)

// 桥接在 Host 侧直接处理的两条：工作区设置写在 settings.json，不转发给本机服务。
const DIRECT = [
  { method: 'GET', path: '/api/settings' },
  { method: 'PUT', path: '/api/settings/workspace' },
]

/**
 * 取出每个 `api(方法, 路径, ...)` 的第二个参数表达式。
 * 只按括号与引号扫描，不靠正则跨参数匹配——路径常量后面还有请求体，容易误吞。
 */
function secondArguments(source) {
  const found = []
  let index = source.indexOf('api("')
  while (index !== -1) {
    const rest = source.slice(index)
    const head = /^api\("([A-Z]+)",\s*/.exec(rest)
    if (!head) {
      index = source.indexOf('api("', index + 4)
      continue
    }
    const start = index + head[0].length
    let depth = 0
    let inString = false
    let quote = ''
    let cursor = start
    let end = start
    for (; cursor < source.length; cursor += 1) {
      const ch = source[cursor]
      if (inString) {
        if (ch === '\\') cursor += 1
        else if (ch === quote) inString = false
        continue
      }
      if (ch === '"' || ch === "'" || ch === '`') {
        inString = true
        quote = ch
        continue
      }
      if (ch === '(' || ch === '[' || ch === '{') depth += 1
      if (ch === ']' || ch === '}') depth -= 1
      if (ch === ')') {
        if (depth === 0) {
          end = cursor
          break
        }
        depth -= 1
      }
      if (ch === ',' && depth === 0) {
        end = cursor
        break
      }
    }
    found.push({ method: head[1], expression: source.slice(start, end) })
    index = source.indexOf('api("', end)
  }
  return found
}

/** 把 `"/x/" + id + "/y"` 这类表达式展开成可能的路径。 */
function expand(expression) {
  let variants = ['']
  for (const rawPart of expression.split('+')) {
    const part = rawPart.trim()
    const literals = [...part.matchAll(/"([^"]*)"/g)].map((item) => item[1])
    const options = literals.length ? literals : ['plan-1']
    variants = variants.flatMap((prefix) => options.map((option) => prefix + option))
  }
  return variants.map((path) => path.split('?')[0])
}

const calls = []
for (const call of secondArguments(clientSource)) {
  if (!call.expression.includes('/edu/')) continue
  for (const path of expand(call.expression)) {
    if (!path.startsWith('/edu/api/')) continue
    calls.push({ method: call.method, path: path.slice('/edu'.length) })
  }
}

assert.ok(calls.length > 10, `没有提取到页面调用（拿到 ${calls.length} 条）`)

const missing = []
for (const call of calls) {
  if (DIRECT.some((item) => item.method === call.method && item.path === call.path)) continue
  const ok = bridge.LOCAL_RULES.some((rule) => rule.method === call.method && rule.pattern.test(call.path))
  if (!ok) missing.push(`${call.method} ${call.path}`)
}

assert.deepEqual(missing, [], `桥接白名单缺少页面用到的调用：\n  ${missing.join('\n  ')}`)

console.log(
  `contract OK: ${new Set(calls.map((call) => `${call.method} ${call.path}`)).size} 条页面调用都在桥接白名单内` +
    `（${bridge.LOCAL_RULES.length} 条规则 + ${DIRECT.length} 条 Host 直连）`,
)
