#!/usr/bin/env node
/**
 * 校验一份看板状态（board.json）。
 *
 * 支持 board.schema.json 用到的 JSON Schema 子集：$ref、type、required、
 * properties、additionalProperties、enum、const、minimum/maximum、minItems/maxItems、
 * items、pattern、minLength/maxLength。不引入依赖；产品侧要完整校验时换 ajv。
 *
 * 除结构外还检查业务不变量：决策/生成/确认三态、进度口径、页面与卡片对应、
 * 页面时长合计、成品与 revision 的一致性、教学判断的可追溯性。
 *
 * 用法：node check-board.mjs <board.json>
 * 通过输出 PASS 与三项进度；失败逐条列出并以 1 退出。
 */
import { readFile } from 'node:fs/promises'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const schemaPath = join(here, '..', 'schemas', 'board.schema.json')

function typeOk(value, type) {
  switch (type) {
    case 'object': return value !== null && typeof value === 'object' && !Array.isArray(value)
    case 'array': return Array.isArray(value)
    case 'string': return typeof value === 'string'
    case 'integer': return Number.isInteger(value)
    case 'number': return typeof value === 'number' && Number.isFinite(value)
    case 'boolean': return typeof value === 'boolean'
    case 'null': return value === null
    default: return true
  }
}

function resolveRef(ref, root) {
  if (!ref.startsWith('#/')) throw new Error(`不支持的 $ref：${ref}`)
  let node = root
  for (const part of ref.slice(2).split('/')) {
    node = node?.[part]
    if (node === undefined) throw new Error(`$ref 找不到：${ref}`)
  }
  return node
}

function validate(schema, value, root, path, errors) {
  if (schema.$ref) {
    validate(resolveRef(schema.$ref, root), value, root, path, errors)
    return
  }

  const types = schema.type === undefined ? null : [].concat(schema.type)
  if (types && !types.some((type) => typeOk(value, type))) {
    errors.push(`${path || '$'} 应为 ${types.join(' | ')}，实际是 ${JSON.stringify(value)}`)
    return
  }

  if (schema.const !== undefined && value !== schema.const) {
    errors.push(`${path} 应为常量 ${JSON.stringify(schema.const)}`)
  }
  if (schema.enum && !schema.enum.includes(value)) {
    errors.push(`${path} 取值 ${JSON.stringify(value)} 不在 ${schema.enum.join(' / ')} 中`)
  }

  if (typeof value === 'string') {
    if (schema.minLength !== undefined && value.length < schema.minLength) errors.push(`${path} 长度小于 ${schema.minLength}`)
    if (schema.maxLength !== undefined && value.length > schema.maxLength) errors.push(`${path} 长度 ${value.length} 超过 ${schema.maxLength}：「${value}」`)
    if (schema.pattern && !new RegExp(schema.pattern).test(value)) errors.push(`${path} 不符合 ${schema.pattern}：${value}`)
  }
  if (typeof value === 'number') {
    if (schema.minimum !== undefined && value < schema.minimum) errors.push(`${path} 小于最小值 ${schema.minimum}`)
    if (schema.maximum !== undefined && value > schema.maximum) errors.push(`${path} 大于最大值 ${schema.maximum}`)
  }

  if (Array.isArray(value)) {
    if (schema.minItems !== undefined && value.length < schema.minItems) errors.push(`${path} 少于 ${schema.minItems} 项`)
    if (schema.maxItems !== undefined && value.length > schema.maxItems) errors.push(`${path} 多于 ${schema.maxItems} 项（${value.length}）`)
    for (let index = 0; index < value.length; index += 1) {
      if (schema.items) validate(schema.items, value[index], root, `${path}[${index}]`, errors)
    }
  }

  if (value !== null && typeof value === 'object' && !Array.isArray(value)) {
    for (const key of schema.required ?? []) {
      if (!(key in value)) errors.push(`${path} 缺少必填字段 ${key}`)
    }
    for (const [key, child] of Object.entries(schema.properties ?? {})) {
      if (key in value) validate(child, value[key], root, `${path}.${key}`, errors)
    }
    if (schema.additionalProperties === false) {
      const known = new Set(Object.keys(schema.properties ?? {}))
      for (const key of Object.keys(value)) {
        if (!known.has(key)) errors.push(`${path} 出现未定义字段 ${key}`)
      }
    }
  }
}

function sum(items, pick) {
  return items.reduce((total, item) => total + (pick(item) ?? 0), 0)
}

function closeEnough(actual, expected) {
  return expected > 0 && Math.abs(actual - expected) / expected <= 0.1
}

function domainCheck(board, errors, warnings) {
  const cards = board.cards ?? []
  const cardIds = cards.map((card) => card.id)
  const ids = new Set(cardIds)
  if (ids.size !== cardIds.length) errors.push('卡片 id 有重复')

  const orders = cards.map((card) => card.order).sort((a, b) => a - b)
  orders.forEach((order, index) => {
    if (order !== index + 1) errors.push(`卡片 order 应为连续 1..N，实际为 ${orders.join(',')}`)
  })

  const skipped = cards.filter((card) => card.teacher_source === 'skipped')
  if (skipped.length > 2) errors.push(`跳过（skipped）${skipped.length} 张，超过 2 张上限`)

  for (const card of cards) {
    if (card.decision_status === 'answered' && !card.last_answer) {
      errors.push(`卡片 ${card.id} 已答但没有 last_answer`)
    }
    if (card.decision_status === 'answered' && card.teacher_source === 'skipped') {
      errors.push(`卡片 ${card.id} 标了跳过却算作已答`)
    }
    if (card.confirmation_status === 'confirmed' && card.generation_status !== 'ready') {
      errors.push(`卡片 ${card.id} 已确认，但正文还没生成（generation_status=${card.generation_status}）`)
    }
    if (card.confirmation_status === 'confirmed' && card.decision_status !== 'answered' && card.teacher_source !== 'ai_default') {
      errors.push(`卡片 ${card.id} 已确认但没有决策来源`)
    }
    for (const dep of card.depends_on ?? []) {
      if (!ids.has(dep)) errors.push(`卡片 ${card.id} 依赖不存在的 ${dep}`)
    }
  }

  const answered = cards.filter((card) => card.decision_status === 'answered').length
  const generated = cards.filter((card) => card.generation_status === 'ready').length
  const needsReview = cards.filter(
    (card) => card.generation_status === 'failed' || card.confirmation_status === 'stale',
  ).length
  const aiDefaults = cards.filter((card) => card.teacher_source === 'ai_default').length
  if (cards.length && board.round > cards.length + 3) {
    warnings.push(`round=${board.round} 超过卡数 + 3（${cards.length + 3}）`)
  }

  const duration = sum(cards, (card) => card.duration_min)
  if (board.lesson?.duration_min && duration > 0 && !closeEnough(duration, board.lesson.duration_min)) {
    errors.push(`卡片用时合计 ${duration} 分钟，与课时 ${board.lesson.duration_min} 分钟相差超过 10%`)
  }

  const slides = board.slide_plan ?? []
  if (slides.length) {
    const slideIds = slides.map((slide) => slide.slide_id)
    if (new Set(slideIds).size !== slideIds.length) errors.push('slide_id 有重复')
    for (const slide of slides) {
      for (const cardId of slide.source_card_ids) {
        if (!ids.has(cardId)) errors.push(`页面 ${slide.slide_id} 引用了不存在的卡片 ${cardId}`)
      }
      if (slide.status === 'confirmed') {
        const sources = slide.source_card_ids.map((id) => cards.find((card) => card.id === id))
        if (sources.some((card) => card?.confirmation_status !== 'confirmed')) {
          warnings.push(`页面 ${slide.slide_id} 已确认，但来源卡片未全部确认`)
        }
      }
    }
    const slideMinutes = sum(slides, (slide) => slide.minutes)
    if (board.lesson?.duration_min && !closeEnough(slideMinutes, board.lesson.duration_min)) {
      errors.push(`页面用时合计 ${slideMinutes} 分钟，与课时 ${board.lesson.duration_min} 分钟相差超过 10%`)
    }
  }

  const artifacts = board.artifacts ?? []
  for (const artifact of artifacts) {
    if (artifact.board_revision > board.board_revision) {
      errors.push(`成品 ${artifact.id} 的 revision ${artifact.board_revision} 大于看板 revision ${board.board_revision}`)
    }
    if (artifact.status === 'succeeded' && !artifact.uri) {
      errors.push(`成品 ${artifact.id} 状态 succeeded 但没有 uri`)
    }
  }
  if (board.status === 'done') {
    const current = artifacts.filter(
      (artifact) => artifact.status === 'succeeded' && artifact.board_revision === board.board_revision,
    )
    if (!current.length) errors.push('status=done 但没有与当前 revision 一致的成功成品')
  }
  if (board.status === 'generating') {
    const inflight = artifacts.some((artifact) => ['queued', 'running'].includes(artifact.status))
    if (!inflight) warnings.push('status=generating 但没有 queued/running 的成品')
  }

  const answerIds = new Set(cards.filter((card) => card.last_answer).map((card) => card.last_answer.answer_id))
  for (const inference of board.teaching_inferences ?? []) {
    if (inference.basis_answer_id && !answerIds.has(inference.basis_answer_id)) {
      errors.push(`教学判断 ${inference.id} 的依据答案 ${inference.basis_answer_id} 不存在`)
    }
    if (inference.source_type === 'teacher_fact' && !inference.basis_answer_id) {
      errors.push(`教学判断 ${inference.id} 标为教师事实但没有依据答案`)
    }
  }

  const question = board.current_question
  if (question) {
    for (const cardId of question.card_ids) {
      if (!ids.has(cardId)) errors.push(`current_question 引用了不存在的卡片 ${cardId}`)
    }
    const recommended = question.options.filter((option) => option.recommended)
    if (recommended.length > 1) warnings.push('本轮有多个推荐项')
    if (question.kind === 'fact' && recommended.length) warnings.push('事实型问题不应标推荐项')
    const unanswered = question.card_ids.filter((cardId) => {
      const card = cards.find((item) => item.id === cardId)
      return card?.decision_status === 'unanswered'
    })
    if (!unanswered.length) warnings.push('current_question 指向的卡片都已答')
  }

  return { answered, generated, needsReview, aiDefaults, total: cards.length }
}

const boardArg = process.argv[2]
if (!boardArg) {
  console.error('用法：node check-board.mjs <board.json>')
  process.exit(1)
}

const board = JSON.parse(await readFile(resolve(boardArg), 'utf8'))
const schema = JSON.parse(await readFile(schemaPath, 'utf8'))
const errors = []
const warnings = []

validate(schema, board, schema, '$', errors)
const progress = domainCheck(board, errors, warnings)

for (const warning of warnings) console.warn(`WARN  ${warning}`)
if (errors.length) {
  for (const error of errors) console.error(`FAIL  ${error}`)
  console.error(`\n${errors.length} 处不通过`)
  process.exit(1)
}

console.log(
  `PASS  ${board.lesson?.title ?? '(未命名)'} · ${progress.total} 张卡 · ${board.status} · `
  + `已答 ${progress.answered}/${progress.total} · 已生成 ${progress.generated} · 待复查 ${progress.needsReview}`
  + (progress.aiDefaults ? ` · AI 代定 ${progress.aiDefaults}` : ''),
)
