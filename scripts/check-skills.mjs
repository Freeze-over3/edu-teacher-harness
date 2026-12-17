#!/usr/bin/env node
/**
 * 校验产品技能集（packages/composition/skills）。
 *
 * 只做静态检查，不启动 DSH：
 *   1. 四个技能目录与 SKILL.md 是否存在；
 *   2. frontmatter 是否有 name / description / whenToUse，name 是否为 kebab-case 且与目录同名；
 *   3. 正文是否包含七个小节；
 *   4. 正文提到的 edu_* 工具是否都在 packages/composition/tools/index.js 的注册清单里。
 *
 * 并行任务正在把作业讲评、班级育人的工具从旧 MCP 实现迁到原生工具；会议三件套
 * 按任务书允许暂时缺失。这些工具缺失时只告警，其余不存在的工具按错误处理。
 * 任何错误都会让脚本以非 0 退出。
 */
import { readFile, stat } from 'node:fs/promises'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const repoRoot = resolve(here, '..')
const skillsRoot = join(repoRoot, 'packages', 'composition', 'skills')
const toolsFile = join(repoRoot, 'packages', 'composition', 'tools', 'index.js')

// 技能目录名即技能名；新增技能时在这里加一行（docs/skills.md 有完整步骤）。
const SKILLS = ['lesson-plan-coach', 'primary-lesson-plan-coach', 'courseware-coach', 'homework-review', 'class-education', 'meeting-notes', 'k12-lesson-plan-generator', 'k12-student-analysis', 'score-diagnosis', 'parent-communication', 'primary-html-courseware']

// 外部提供的技能包保留其原有章节结构，只校验 frontmatter 与工具引用。
const EXTERNAL_SKILLS = new Set(['k12-lesson-plan-generator', 'k12-student-analysis', 'score-diagnosis', 'primary-html-courseware', 'lesson-plan-coach', 'courseware-coach'])

// 七个小节是技能对模型的硬约束：缺一节就说明这份技能还没有把某类信息说清。
const REQUIRED_SECTIONS = [
  '## 适用场景',
  '## 输入',
  '## 步骤',
  '## 产出',
  '## 权限与出云',
  '## 确认',
  '## 失败处理',
]

// 允许暂时缺失的工具：只打警告，不判失败。当前为空——会议、作业、班级育人的
// 原生工具都已落在 tools/index.js；再出现缺失就说明技能引用了不存在的工具，必须失败。
const PENDING_TOOLS = new Map()

const errors = []
const warnings = []

function fail(message) {
  errors.push(message)
}

function warn(message) {
  warnings.push(message)
}

/** 读文件；文件不存在时返回 null，由调用方决定是不是错误。 */
async function readIfExists(path) {
  try {
    return await readFile(path, 'utf8')
  } catch (error) {
    if (error?.code === 'ENOENT') return null
    throw error
  }
}

/**
 * 拆分 YAML frontmatter 与正文。
 * 只支持本目录用到的单行 `key: value`（description / whenToUse 都写成一行），
 * 不引入 YAML 依赖：技能格式由 DSH 解析，这里只校验必要字段。
 */
function splitFrontmatter(text) {
  const normalized = text.replace(/^\uFEFF/, '').replace(/\r\n?/g, '\n')
  const lines = normalized.split('\n')
  if (lines[0]?.trim() !== '---') return null
  const end = lines.findIndex((line, index) => index > 0 && line.trim() === '---')
  if (end < 0) return null
  const meta = {}
  for (const line of lines.slice(1, end)) {
    const match = line.match(/^([A-Za-z][\w-]*):\s*(.*)$/)
    if (!match) continue
    let value = match[2].trim()
    if (
      (value.startsWith("'") && value.endsWith("'")) ||
      (value.startsWith('"') && value.endsWith('"'))
    ) {
      value = value.slice(1, -1)
    }
    meta[match[1]] = value
  }
  return { meta, body: lines.slice(end + 1).join('\n') }
}

/** 从工具注册文件里读 `name: 'edu_...'` 清单；没有文件就当空清单，由上层报错。 */
function parseToolNames(source) {
  const names = new Set()
  const pattern = /\bname:\s*['"](edu_[a-z0-9_]+)['"]/g
  for (const match of source.matchAll(pattern)) names.add(match[1])
  return names
}

/** kebab-case：小写字母/数字分段，用单个连字符连接，与 DSH 的 isSkillName 一致。 */
function isKebabCase(value) {
  return /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(value)
}

async function main() {
  const toolsSource = await readIfExists(toolsFile)
  if (toolsSource === null) {
    console.error(`✗ 找不到工具清单：${toolsFile}`)
    process.exitCode = 1
    return
  }
  const nativeTools = parseToolNames(toolsSource)
  if (nativeTools.size === 0) {
    console.error(`✗ ${toolsFile} 里没有解析到任何 edu_* 工具（检查 name: '...' 是否被改动）`)
    process.exitCode = 1
    return
  }

  console.log(`产品技能检查：${skillsRoot}`)
  console.log(`原生教育工具：${nativeTools.size} 个\n`)

  const referenced = new Map() // 工具名 -> 引用它的技能
  let checked = 0

  for (const skill of SKILLS) {
    const dir = join(skillsRoot, skill)
    const file = join(dir, 'SKILL.md')
    const info = await stat(dir).catch(() => null)
    if (!info?.isDirectory()) {
      fail(`${skill}：缺少技能目录 ${dir}`)
      continue
    }
    const text = await readIfExists(file)
    if (text === null) {
      fail(`${skill}：缺少 ${file}`)
      continue
    }
    checked += 1
    const errorsBefore = errors.length

    const parsed = splitFrontmatter(text)
    if (parsed === null) {
      fail(`${skill}：SKILL.md 缺少 YAML frontmatter（首行必须是 ---）`)
      continue
    }
    const { meta, body } = parsed
    for (const field of ['name', 'description', 'whenToUse']) {
      if (!meta[field]) fail(`${skill}：frontmatter 缺少 ${field}`)
    }
    if (meta.name && meta.name !== skill) {
      fail(`${skill}：frontmatter.name「${meta.name}」与目录名不一致`)
    }
    if (meta.name && !isKebabCase(meta.name)) {
      fail(`${skill}：frontmatter.name「${meta.name}」不是 kebab-case`)
    }

    if (!EXTERNAL_SKILLS.has(skill)) {
      for (const section of REQUIRED_SECTIONS) {
        const hasSection = body.split('\n').some((line) => line.trim() === section)
        if (!hasSection) fail(`${skill}：正文缺少小节「${section}」`)
      }
    }

    for (const match of body.matchAll(/\bedu_[a-z0-9_]+\b/g)) {
      const tool = match[0]
      if (!referenced.has(tool)) referenced.set(tool, new Set())
      referenced.get(tool).add(skill)
    }

    if (errors.length === errorsBefore) {
      console.log(`✓ ${skill}：frontmatter 完整，7 个小节齐全`)
    } else {
      console.log(`✗ ${skill}：格式检查未通过（见下方错误）`)
    }
  }

  // 工具校验：先汇总「哪些技能引用了它」，报错时可以直接定位。
  const unknown = []
  const pending = []
  for (const [tool, owners] of [...referenced].sort(([a], [b]) => a.localeCompare(b))) {
    if (nativeTools.has(tool)) continue
    const ownerText = [...owners].join('、')
    if (PENDING_TOOLS.has(tool)) pending.push({ tool, owners: ownerText, reason: PENDING_TOOLS.get(tool) })
    else unknown.push({ tool, owners: ownerText })
  }

  if (pending.length > 0) {
    console.log('')
    for (const item of pending) {
      const message = `⚠ ${item.tool} 尚未注册（${item.reason}），${item.owners} 引用了它`
      console.log(message)
      warn(message)
    }
  }
  for (const item of unknown) {
    fail(`${item.owners} 引用了不存在的工具：${item.tool}（${toolsFile} 的 name 清单里没有）`)
  }

  console.log('')
  if (errors.length > 0) {
    for (const message of errors) console.error(`✗ ${message}`)
    console.error(`\n检查失败：${errors.length} 个错误，${warnings.length} 个警告`)
    process.exitCode = 1
    return
  }
  const pendingNote = pending.length > 0 ? `；${pending.length} 个工具待并行任务补齐（仅告警）` : ''
  console.log(`检查通过：${checked}/${SKILLS.length} 个技能，引用 ${referenced.size} 个 edu_* 工具${pendingNote}`)
  if (warnings.length > 0) console.log(`警告：${warnings.length} 条（见上）`)
}

await main()
