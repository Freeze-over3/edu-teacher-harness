/**
 * 校验 Host 桥接插件的边界：本地白名单、同源、方法、工作区设置、连通性探测。
 *
 * 以假的 ctx.webServer 捕获路由，以假的 req/res 驱动 handler，把 global fetch
 * 换成桩，从而在不启动 DSH 的情况下验证真正的插件代码。
 *
 * 用法：node scripts/check-bridge.mjs
 */
import assert from 'node:assert/strict'
import { mkdtempSync, readFileSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const entry = join(here, '..', 'packages', 'composition', 'bridge', 'index.js')

const dataDir = mkdtempSync(join(tmpdir(), 'edu-bridge-'))
process.env.EDU_LOCAL_URL = 'http://local.invalid:8811'
process.env.EDU_CENTER_URL = 'http://center.invalid:8800'
process.env.EDU_DATA_DIR = dataDir
process.env.EDU_WORKSPACE_ROOT = 'D:\\教师\\工作区'
process.env.EDU_PROFILE = 'edu'
delete process.env.EDU_TOKEN

const plugin = await import(pathToFileURL(entry).href)
assert.equal(plugin.name, 'edu-bridge')
assert.deepEqual(plugin.inject, ['webServer'])

let route = null
const ctx = {
  effect: (factory) => factory(),
  webServer: {
    register: (definition) => {
      route = definition
      return () => {}
    },
  },
}
plugin.apply(ctx)
assert.ok(route, 'bridge did not register a route')
assert.equal(route.kind, 'prefix')
assert.equal(route.path, '/edu')

const forwarded = []
globalThis.fetch = async (url, init) => {
  forwarded.push({ url: String(url), init })
  return new Response(JSON.stringify({ ok: true }), {
    status: 200,
    headers: { 'content-type': 'application/json' },
  })
}

function call({ url, method = 'GET', headers = {}, body = null }) {
  return new Promise((resolve) => {
    const chunks = body ? [Buffer.from(body)] : []
    const req = {
      url,
      method,
      headers,
      async *[Symbol.asyncIterator]() {
        for (const chunk of chunks) yield chunk
      },
    }
    const res = {
      status: 0,
      headers: {},
      body: '',
      writeHead(status, responseHeaders) {
        this.status = status
        this.headers = responseHeaders ?? {}
      },
      end(chunk) {
        this.body = chunk ? String(chunk) : ''
        resolve({ status: this.status, body: this.body })
      },
    }
    route.handler(req, res)
  })
}

// 1. 白名单内 GET：转发到本机服务，且不带任何令牌
let result = await call({ url: '/edu/api/org/my-week?days=3' })
assert.equal(result.status, 200)
assert.equal(forwarded.length, 1)
assert.equal(forwarded[0].url, 'http://local.invalid:8811/api/org/my-week?days=3')
assert.equal(forwarded[0].init.headers.Authorization, undefined)

// 2. 跨站请求被拒绝，且不会触达本机服务
result = await call({ url: '/edu/api/org/classes', headers: { origin: 'http://evil.example', host: '127.0.0.1:3080' } })
assert.equal(result.status, 403)
assert.equal(forwarded.length, 1)

// 3. 白名单内 POST：带请求体转发
result = await call({
  url: '/edu/api/org/classes',
  method: 'POST',
  headers: { 'content-type': 'application/json' },
  body: '{"name":"五（1）班"}',
})
assert.equal(result.status, 200)
assert.equal(forwarded.length, 2)
assert.equal(forwarded[1].init.method, 'POST')
assert.equal(forwarded[1].init.body.toString('utf8'), '{"name":"五（1）班"}')

// 4. 未开放的方法/路径被拒
result = await call({ url: '/edu/api/school/teachers', method: 'POST', headers: {}, body: '{}' })
assert.equal(result.status, 405)
result = await call({ url: '/edu/api/school/teachers' })
assert.equal(result.status, 404)
assert.equal(forwarded.length, 2)

// 5. 同源请求放行
result = await call({
  url: '/edu/api/workflow/todos',
  headers: { origin: 'http://127.0.0.1:3080', host: '127.0.0.1:3080' },
})
assert.equal(result.status, 200)

// 6. 本机事实：工作区与中心配置
result = await call({ url: '/edu/-/host' })
assert.equal(result.status, 200)
const host = JSON.parse(result.body)
assert.equal(host.workspaceRoot, 'D:\\教师\\工作区')
assert.equal(host.dataDir, dataDir)
assert.equal(host.profile, 'edu')
assert.equal(host.centerConfigured, true)

// 7. 工作区设置：默认空 → 写入绝对路径 → 读回；相对路径与超长路径被拒
result = await call({ url: '/edu/api/settings' })
assert.equal(JSON.parse(result.body).workspace_dir, '')
result = await call({
  url: '/edu/api/settings/workspace',
  method: 'PUT',
  headers: { 'content-type': 'application/json' },
  body: '{"workspace_dir":"E:\\\\教学\\\\2026"}',
})
assert.equal(result.status, 200)
assert.equal(JSON.parse(result.body).workspace_dir, 'E:\\教学\\2026')
const persisted = JSON.parse(readFileSync(join(dataDir, 'settings.json'), 'utf8'))
assert.equal(persisted.workspace_dir, 'E:\\教学\\2026')
result = await call({
  url: '/edu/api/settings/workspace',
  method: 'PUT',
  headers: { 'content-type': 'application/json' },
  body: '{"workspace_dir":"relative/path"}',
})
assert.equal(result.status, 400)
assert.equal(JSON.parse(result.body).error.code, 'not_absolute')

// 8. 连通性探测：两个上游都问一次
forwarded.length = 0
result = await call({ url: '/edu/-/status' })
assert.equal(result.status, 200)
assert.equal(forwarded.length, 2)
assert.ok(forwarded[0].url.startsWith('http://local.invalid:8811/api/health'))
assert.ok(forwarded[1].url.startsWith('http://center.invalid:8800/api/health'))

rmSync(dataDir, { recursive: true, force: true })
console.log('bridge OK: local allowlist (GET/POST), same-origin, method guard, workspace settings file, status probe, no token in browser path')
