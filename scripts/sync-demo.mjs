/** 源码仓库 ⇄ 演示包 双向同步。
 *
 * 规则（先互相同步，之后一律「源码为准 + 本脚本同步」）：
 *   1) 本轮我改过的文件（MANIFEST）：仓库 → 演示包；若演示包那一份反而更新，则以演示包为准回写仓库。
 *   2) 其它文件一律只报告、不自动搬运：演示包里的文件是「复制」过去的，mtime 比仓库新但内容可能是旧的，
 *      按 mtime 判方向会把仓库覆盖成旧副本（实测踩过）。需要反向同步时人工确认后加进 MANIFEST。
 *   3) 仓库里「有未提交改动」但不在 MANIFEST 的文件：只报告不动（那是别人在飞的重构，演示包保持原样）。
 *   4) 只在一边存在的文件：只报告。
 *   5) 插件 client.js 在演示包有两份（package 副本 + DSH profile 运行时副本），同步时两份都写。
 *
 * 用法：
 *   node scripts/sync-demo.mjs           # 执行同步
 *   node scripts/sync-demo.mjs --check   # 只打印决策，不写文件
 */
import { readFileSync, writeFileSync, existsSync, statSync, copyFileSync, mkdirSync, readdirSync } from 'node:fs'
import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { dirname, join, relative, sep } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const repo = join(here, '..')
const demo = process.env.EDU_DEMO_DIR || 'E:/MSfuture/edu-harness-src/教师工作台-演示版-20261210'
const checkOnly = process.argv.includes('--check')

/* 同步根：仓库路径 → 演示包路径 */
const ROOTS = [
  ['packages/client-education', 'app/packages/client-education'],
  ['packages/composition/skills', 'app/packages/composition/skills'],
  ['packages/composition/tools', 'app/packages/composition/tools'],
  ['packages/composition/bridge', 'app/packages/composition/bridge'],
  ['packages/composition/guard', 'app/packages/composition/guard'],
  ['services/workbench', 'app/services/workbench'],
  ['packages/composition', 'app/packages/composition'],
  ['题库', '题库'],
]

/* 本轮我改过的文件（相对仓库根） */
const MANIFEST = [
  'packages/client-education/lib/client.js',
  'packages/composition/skills/courseware-cocreate/SKILL.md',
  'packages/composition/skills/courseware-cocreate/README.md',
  'packages/composition/skills/courseware-cocreate/references/02-对话协议.md',
  'packages/composition/skills/courseware-cocreate/references/04-汇总与交付.md',
  'packages/composition/skills/courseware-cocreate/schemas/board.schema.json',
  'services/workbench/app/domain/audit.py',
  'services/workbench/app/domain/events.py',
  'services/workbench/app/domain/knowledge.py',
  'services/workbench/app/domain/knowledge_routes.py',
  'services/workbench/app/domain/lesson_prep/preview_pdf.py',
  'services/workbench/app/domain/meetings.py',
  'services/workbench/app/domain/meetings_routes.py',
  'services/workbench/app/migrations/0042_meeting_point_due.sql',
  'services/workbench/app/domain/teaching/homework_bank.py',
  'services/workbench/app/domain/teaching/homework_exam_imports.py',
  'services/workbench/app/domain/teaching/homework_generation.py',
  'services/workbench/app/domain/teaching/homework_set.py',
  'services/workbench/app/domain/teaching/permissions.py',
  'services/workbench/app/domain/teaching/routes.py',
  'services/workbench/app/domain/teaching/six_dimension.py',
  'services/workbench/app/domain/teaching/lesson_cocreate.py',
  'services/workbench/app/domain/teaching/lesson_cocreate_routes.py',
  'services/workbench/app/domain/teaching/six_dimension_report.py',
  'services/workbench/app/domain/teaching/score_diagnosis_report.py',
  'services/workbench/app/domain/teaching/workflow.py',
  'services/workbench/app/domain/teaching/homework_delivery_portal.py',
  'services/workbench/tests/test_analysis_guards.py',
  'services/workbench/tests/test_center_profile_cache.py',
  'services/workbench/tests/test_domain_guards.py',
  'services/workbench/tests/test_knowledge_vision.py',
  'services/workbench/tests/test_meetings_publish.py',
  'services/workbench/tests/test_lesson_cocreate_docx.py',
  'services/workbench/tests/test_lesson_cocreate_text_isolation.py',
  'services/workbench/tests/test_permissions_activity.py',
  'services/workbench/app/domain/homework_bank_queries.py',
  'services/workbench/app/registry.py',
  'services/workbench/app/domain/center.py',
  'services/workbench/app/domain/teaching/activity.py',
  'packages/composition/bridge/index.js',
  'packages/composition/tools/index.js',
  'packages/composition/launch.mjs',
  'packages/composition/relocate-workspace.mjs',
  'packages/composition/skills/score-diagnosis/SKILL.md',
  'packages/composition/skills/homework-review/SKILL.md',
]

/* 整套新增的目录用前缀匹配（逐个文件写进 MANIFEST 太脆） */
const MANIFEST_PREFIXES = [
  'packages/composition/skills/primary-html-courseware/',
  'packages/composition/skills/lesson-plan-coach/',
  'packages/composition/skills/courseware-coach/',
  'services/workbench/app/domain/teaching/homework',
  '题库/homework-design/',
]

const SKIP = new Set(['__pycache__', 'node_modules', '.venv', '.pytest_cache', 'data', '.DS_Store'])

function walk(root, base, out) {
  if (!existsSync(root)) return out
  for (const entry of readdirSync(root, { withFileTypes: true })) {
    if (SKIP.has(entry.name)) continue
    const full = join(root, entry.name)
    if (entry.isDirectory()) walk(full, base, out)
    else if (entry.isFile()) out.set(relative(base, full).split(sep).join('/'), full)
  }
  return out
}

function sha(file) { return createHash('sha256').update(readFileSync(file)).digest('hex') }
function mtime(file) { return statSync(file).mtimeMs }

/* 仓库中相对 HEAD 有未提交改动的文件（别人或我在飞的工作） */
const dirty = new Set()
try {
  const out = execFileSync('git', ['status', '--porcelain'], { cwd: repo, encoding: 'utf8' })
  for (const line of out.split(/\r?\n/)) {
    const rel = line.slice(3).trim().replace(/^"|"$/g, '').split(' -> ').pop()
    if (rel) dirty.add(rel.split(sep).join('/'))
  }
} catch { /* 无 git 时退化为只按清单处理 */ }

const manifest = new Set(MANIFEST)
const isMine = (key) => manifest.has(key) || MANIFEST_PREFIXES.some((prefix) => key.startsWith(prefix))
const plan = []
for (const [repoRel, demoRel] of ROOTS) {
  const repoBase = join(repo, repoRel)
  const demoBase = join(demo, demoRel)
  const repoFiles = walk(repoBase, repoBase, new Map())
  const demoFiles = walk(demoBase, demoBase, new Map())
  for (const [rel, repoFile] of repoFiles) {
    const repoKey = repoRel + '/' + rel
    const demoFile = demoFiles.get(rel)
    if (!demoFile) {
      if (repoKey.startsWith('services/workbench/tests/')) { plan.push({ action: '仅仓库有（测试文件，演示包不带测试）', file: repoKey, from: repoFile, to: '' }); continue; }
      if (isMine(repoKey)) plan.push({ action: '新增到演示包', file: repoKey, from: repoFile, to: join(demoBase, rel) });
      continue;
    }
    if (sha(repoFile) === sha(demoFile)) continue
    const mine = isMine(repoKey)
    if (mine) {
      plan.push({ action: '仓库→演示包（我改的）', file: repoKey, from: repoFile, to: demoFile, repoKey })
    } else {
      plan.push({ action: '仅报告（内容不同，方向需人工确认）', file: repoKey, from: repoFile, to: '' })
    }
  }
  for (const [rel, demoFile] of demoFiles) {
    const repoFile = repoFiles.get(rel)
    if (repoFile) continue
    const repoKey = repoRel + '/' + rel
    if (isMine(repoKey)) plan.push({ action: '从演示包取回仓库（我删掉的）', file: repoKey, from: demoFile, to: join(repoBase, rel), repoKey })
    else plan.push({ action: '仅演示包有（只报告）', file: repoKey, from: demoFile, to: '' })
  }
}

/* 插件在演示包有两份，client.js 同步时一并写入运行时副本 */
const PLUGIN_RUNTIME = join(demo, 'app/data/dsh-home/profiles/edu/node_modules/@edu-harness/plugin-education-ui/lib/client.js')

let written = 0
const skipped = []
for (const step of plan) {
  if (!step.to) { skipped.push(step); continue; }
  if (step.action.startsWith('跳过')) { skipped.push(step); continue; }
  if (!checkOnly) {
    mkdirSync(dirname(step.to), { recursive: true })
    copyFileSync(step.from, step.to)
    written += 1
    if (step.file === 'packages/client-education/lib/client.js' && existsSync(PLUGIN_RUNTIME)) copyFileSync(step.from, PLUGIN_RUNTIME)
  }
}
const counts = new Map()
for (const step of plan) counts.set(step.action, (counts.get(step.action) || 0) + 1)
console.log(checkOnly ? '【只检查，未写入】' : '【已写入】')
for (const [action, count] of counts) console.log('  ' + action + ' × ' + count)
console.log('--- 实际处理 ---')
for (const step of plan) { if (step.to && !step.action.startsWith('跳过')) console.log('  ' + step.action + '  ' + step.file) }
console.log('合计 ' + plan.length + ' 项，本次处理 ' + written + ' 项，仅报告 ' + skipped.length + ' 项')
