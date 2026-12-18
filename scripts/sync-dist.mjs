#!/usr/bin/env node
/**
 * 将仓库运行时源码同步到 dist\teacher（不触碰 data、node_modules、.venv 与题库数据）。
 *
 * 用法：
 *   node scripts/sync-dist.mjs           同步
 *   node scripts/sync-dist.mjs --check   只检查一致性，有差异时退出码 1
 */
import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { copyFileSync, existsSync, mkdirSync, readdirSync, readFileSync, rmSync, statSync } from 'node:fs'
import { dirname, join, relative, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const dist = join(root, 'dist', 'teacher')
const checkOnly = process.argv.includes('--check')
const ignoredNames = new Set(['__pycache__', '.pytest_cache', '.DS_Store'])
const ignoredExt = ['.pyc', '.pyo']

function ignored(name) {
  return ignoredNames.has(name) || ignoredExt.some((ext) => name.endsWith(ext))
}

function walk(dir, base = dir) {
  const out = new Map()
  let entries = []
  try { entries = readdirSync(dir, { withFileTypes: true }) } catch { return out }
  for (const entry of entries) {
    if (ignored(entry.name)) continue
    const full = join(dir, entry.name)
    if (entry.isDirectory()) {
      for (const [k, v] of walk(full, base)) out.set(k, v)
    } else if (entry.isFile()) {
      out.set(relative(base, full).split('\\').join('/'), full)
    }
  }
  return out
}

function hashFile(file) {
  return createHash('sha256').update(readFileSync(file)).digest('hex')
}

const missing = []
const extra = []
const changed = []
const rootMissing = []
const rootChanged = []
const plan = []

function planMirror(srcRel, dstRel) {
  const srcRoot = join(root, srcRel)
  const dstRoot = join(dist, dstRel)
  if (!existsSync(srcRoot)) return
  const srcFiles = walk(srcRoot)
  const dstFiles = walk(dstRoot)
  for (const [rel, srcPath] of srcFiles) {
    const dstPath = join(dstRoot, rel)
    if (!dstFiles.has(rel)) {
      missing.push(dstRel + '/' + rel)
      plan.push({ type: 'copy', src: srcPath, dst: dstPath })
    } else if (hashFile(srcPath) !== hashFile(dstPath)) {
      changed.push(dstRel + '/' + rel)
      plan.push({ type: 'copy', src: srcPath, dst: dstPath })
    }
  }
  for (const rel of dstFiles.keys()) {
    if (!srcFiles.has(rel)) {
      extra.push(dstRel + '/' + rel)
      plan.push({ type: 'delete', dst: join(dstRoot, rel) })
    }
  }
}

function planRootFiles(srcRel, dstRel, skip = () => false) {
  const srcRoot = join(root, srcRel)
  const dstRoot = join(dist, dstRel)
  let entries = []
  try { entries = readdirSync(srcRoot, { withFileTypes: true }) } catch { return }
  for (const entry of entries) {
    if (!entry.isFile() || ignored(entry.name) || skip(entry.name)) continue
    const srcPath = join(srcRoot, entry.name)
    const dstPath = join(dstRoot, entry.name)
    if (!existsSync(dstPath)) {
      rootMissing.push(dstRel + '/' + entry.name)
      plan.push({ type: 'copy', src: srcPath, dst: dstPath })
    } else if (hashFile(srcPath) !== hashFile(dstPath)) {
      rootChanged.push(dstRel + '/' + entry.name)
      plan.push({ type: 'copy', src: srcPath, dst: dstPath })
    }
  }
}

/** 按目录同步包内所有运行时目录（排除 node_modules 等），并复制顶层文件。 */
function planPackage(srcRel, dstRel, excludedDirs = new Set(['node_modules']), rootSkip = () => false) {
  const srcRoot = join(root, srcRel)
  let entries = []
  try { entries = readdirSync(srcRoot, { withFileTypes: true }) } catch { return }
  for (const entry of entries) {
    if (entry.isDirectory() && !excludedDirs.has(entry.name) && !ignored(entry.name)) {
      planMirror(srcRel + '/' + entry.name, dstRel + '/' + entry.name)
    }
  }
  planRootFiles(srcRel, dstRel, rootSkip)
}

planPackage('packages/composition', 'packages/composition')
planPackage('packages/client-education', 'packages/client-education')
// services/workbench：只同步运行时 app/scripts 与配置文件，不触碰 .venv/data/tests
planMirror('services/workbench/app', 'services/workbench/app')
planMirror('services/workbench/scripts', 'services/workbench/scripts')
planRootFiles('services/workbench', 'services/workbench', (name) => name.startsWith('tmp_'))
// 题库设计规则与本地小题库（通用题库 sqlite 单独安装，不同步）
planMirror('题库/homework-design', '题库/homework-design')

const summary = {
  missing: missing.length,
  changed: changed.length,
  extra: extra.length,
  rootMissing: rootMissing.length,
  rootChanged: rootChanged.length,
  ops: plan.length,
}

if (checkOnly) {
  if (plan.length === 0) {
    console.log('sync-dist check OK: dist/teacher 与源码一致')
    process.exit(0)
  }
  console.error('sync-dist check FAILED: dist/teacher 与源码不一致（先运行 node scripts/sync-dist.mjs 或打包脚本 -SyncOnly）')
  for (const item of [...missing, ...changed, ...extra, ...rootMissing, ...rootChanged].slice(0, 80)) console.error('  ' + item)
  console.error(JSON.stringify(summary))
  process.exit(1)
}

if (!existsSync(dist)) {
  console.error('dist/teacher 不存在，请先执行完整打包：powershell -NoProfile -File teacher/packaging/build-teacher.ps1')
  process.exit(1)
}

let copied = 0
let deleted = 0
for (const op of plan) {
  if (op.type === 'delete') {
    rmSync(op.dst, { force: true })
    deleted++
    continue
  }
  mkdirSync(dirname(op.dst), { recursive: true })
  copyFileSync(op.src, op.dst)
  copied++
}

// 同步随包启动动画插件（若 profile 已存在）
const profileDir = join(dist, 'data', 'dsh-home', 'profiles', 'edu')
if (existsSync(profileDir)) {
  execFileSync(process.execPath, [join(root, 'scripts', 'install-startup-plugin.mjs'), profileDir], { stdio: 'inherit' })
}

console.log('sync-dist OK: copied=' + copied + ' deleted=' + deleted + ' ' + JSON.stringify(summary))
