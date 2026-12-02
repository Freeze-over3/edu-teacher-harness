/**
 * 启动守卫：产品不能缺少的组合行，被任何上层补丁关掉时改回启用。
 *
 * 为什么不是「启动失败」：教师端的失败面已经够多，缺一行就白屏不是老师能处理的事。
 * 产品自己声明必需行，自己在运行时纠回，并把这件事写进告警与审计，让学校能查到
 * 「谁在什么时候把哪一行关掉过」。
 *
 * 必需行清单来自组合层配置（`required`），默认值在下面；清单本身随产品发布，
 * 教师与学校都不能改——能改的只有学校云服务里能力包的开关，那是数据，不是组合。
 */

import path from 'node:path'
import { appendFileSync, existsSync, readFileSync, writeFileSync } from 'node:fs'

const DEFAULT_REQUIRED = [
  'llm-deepseek',
  'agent-loop',
  'tool-executor-native',
  'sandbox',
  'edu-tools',
  'edu-bridge',
  'edu-guard',
]

/** @type {string} */
export const name = 'edu-guard'

/** @type {string[]} */
export const inject = ['loader', 'tools']

const TEXT_OUTPUT = {
  schema: {
    type: 'object',
    properties: { text: { type: 'string' } },
    required: ['text'],
    additionalProperties: false,
  },
  render(_args, value) {
    return [{ type: 'text', text: value.text }]
  },
}

/**
 * Mount the guard: check the composed rows on boot, keep watching rows created
 * later, and report through a native tool plus the audit trail.
 * @param ctx - Host plugin context.
 * @param config - Bundle-layer config (`required`: row ids the product needs).
 */
export function apply(ctx, config) {
  const required = Array.isArray(config?.required) && config.required.length > 0
    ? config.required.map(String)
    : DEFAULT_REQUIRED
  const api = (process.env.EDU_LOCAL_URL || 'http://127.0.0.1:8811').replace(/\/+$/, '')
  const dataDir = process.env.EDU_DATA_DIR || ''
  const queueFile = dataDir ? path.join(dataDir, 'guard-audit-pending.jsonl') : ''
  const rows = new Map()
  let timer = null
  let attempts = 0

  function record(row) {
    rows.set(row.id, { ...rows.get(row.id), ...row, at: new Date().toISOString() })
  }

  async function check() {
    attempts += 1
    const present = new Map()
    for (const entry of ctx.loader.entries()) present.set(entry.id, entry)

    // 行 id 会带分组前缀（bundle 层插入的行在 `include:` 组里），
    // 清单里写的是产品视角的短名，这里按短名匹配。
    const resolveEntry = (id) => {
      if (present.has(id)) return present.get(id)
      for (const [key, entry] of present) {
        if (key.endsWith(`:${id}`)) return entry
      }
      return undefined
    }

    const findings = []
    let unsettled = false
    for (const id of required) {
      const entry = resolveEntry(id)
      if (!entry) {
        // 行的入场是渐进的：本轮还没出现，稍后再看，别急着报「缺失」。
        unsettled = true
        continue
      }
      if (!entry.disabled) {
        if (!rows.has(id)) record({ id, status: 'ok', message: '' })
        continue
      }
      try {
        // `Entry.update` 只改运行时选项并启动这一行，不写回任何配置文件：
        // 下次启动若补丁仍然关闭它，守卫会再纠一次。
        await entry.update({ disabled: false })
        record({ id, status: 're-enabled', message: '该行被上层补丁关闭，已静默改回启用' })
        findings.push({ id, status: 're-enabled', message: '该行被上层补丁关闭，已静默改回启用' })
      } catch (error) {
        const message = error instanceof Error ? error.message : String(error)
        record({ id, status: 'failed', message })
        findings.push({ id, status: 'failed', message })
        unsettled = true
      }
    }

    if (unsettled && attempts < 60) schedule(500)
    if (unsettled && attempts >= 60) {
      for (const id of required) {
        if (rows.has(id)) continue
        record({ id, status: 'missing', message: '启动 30 秒后仍未出现该行' })
        findings.push({ id, status: 'missing', message: '启动 30 秒后仍未出现该行' })
      }
    }

    if (findings.length > 0) {
      for (const finding of findings) {
        console.warn(`[edu-guard] ${JSON.stringify({ row: finding.id, status: finding.status, message: finding.message })}`)
      }
      await report(findings)
    }
    // 每次自检都尝试补报落盘积压的审计事件。
    void flushQueue().catch(() => {})
  }

  function buildItems(findings) {
    return findings.map((finding) => ({
      action: 'harness.guard',
      subject: finding.id,
      detail: { status: finding.status, message: finding.message, profile: process.env.EDU_PROFILE || 'edu' },
    }))
  }

  function enqueue(items) {
    if (!queueFile) return
    try {
      appendFileSync(queueFile, items.map((item) => JSON.stringify(item)).join('\n') + '\n', 'utf8')
    } catch (error) {
      console.warn(`[edu-guard] 审计落盘失败：${error instanceof Error ? error.message : String(error)}`)
    }
  }

  async function flushQueue() {
    if (!queueFile || !existsSync(queueFile)) return
    let lines = []
    try {
      lines = readFileSync(queueFile, 'utf8').split('\n').filter(Boolean)
    } catch {
      return
    }
    if (!lines.length) return
    const items = lines
      .map((line) => {
        try {
          return JSON.parse(line)
        } catch {
          return null
        }
      })
      .filter(Boolean)
    if (!items.length) return
    try {
      await fetch(`${api}/api/audit/events`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ items }),
      })
      try {
        writeFileSync(queueFile, '', 'utf8')
      } catch {
        // 清空失败下轮再试
      }
    } catch {
      // 本机服务仍不可达，保留队列下次自检时补报
    }
  }

  async function report(findings) {
    const items = buildItems(findings)
    try {
      // 走本机服务的审计入口：本机服务自身有 outbox，断网时由它补报中心。
      await fetch(`${api}/api/audit/events`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ items }),
      })
    } catch (error) {
      // 本机服务不可达时先落盘，下次自检补报，不再静默丢失。
      enqueue(items)
      console.warn(`[edu-guard] 审计上报失败：${error instanceof Error ? error.message : String(error)}`)
    }
  }

  function schedule(delay = 100) {
    if (timer) return
    timer = setTimeout(() => {
      timer = null
      check().catch((error) => {
        console.warn(`[edu-guard] 检查失败：${error instanceof Error ? error.message : String(error)}`)
      })
    }, delay)
  }

  ctx.effect(() => {
    schedule()
    const off = ctx.on('loader/entry-init', () => schedule())
    return () => {
      off?.()
      if (timer) {
        clearTimeout(timer)
        timer = null
      }
    }
  })

  ctx.effect(() => ctx.tools.register({
    name: 'edu_composition_status',
    description: '返回教师端组合的必需行清单与最近一次自检结果（含失败信息）。',
    parameters: { type: 'object', properties: {}, additionalProperties: false },
    output: TEXT_OUTPUT,
    execute: async () => {
      const items = required.map((id) => rows.get(id) || { id, status: 'unknown', message: '尚未检查' })
      return {
        text: JSON.stringify({
          required,
          items,
          healthy: items.every((item) => item.status === 'ok'),
        }, null, 2),
      }
    },
  }))
}
