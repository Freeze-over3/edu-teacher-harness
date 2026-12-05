/**
 * 校验手写的客户端插件产物：模块格式、导出、slot 注册。
 *
 * DSH 的客户端包不是普通 ESM，而是 `window.__ModuleLoader__.load({ id, factory })`
 * 的工厂函数；没有浏览器时无法直接加载，但可以喂一个最小加载器与桩 React，
 * 真正执行 factory，验证它导出 apply/inject 并注册到预期 slot。
 *
 * 用法：node scripts/check-client-bundle.mjs
 */
import { readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import assert from 'node:assert/strict'

const here = dirname(fileURLToPath(import.meta.url))
const bundle = join(here, '..', 'packages', 'client-education', 'lib', 'client.js')
const source = readFileSync(bundle, 'utf8')

let loaded = null
const fakeReact = {
  createElement: (type, props, ...children) => ({ type, props: props ?? {}, children }),
  useState: (initial) => [initial, () => {}],
  useEffect: () => {},
  useRef: () => ({ current: null }),
}
const styles = []
const fakeDocument = {
  getElementById: () => null,
  createElement: () => ({ id: '', textContent: '' }),
  head: { appendChild: (node) => styles.push(node) },
}

globalThis.window = {
  __ModuleLoader__: {
    load: (definition) => {
      loaded = definition
    },
  },
  addEventListener: () => {},
  removeEventListener: () => {},
  innerHeight: 800,
}
globalThis.document = fakeDocument

new Function('window', 'document', source)(globalThis.window, globalThis.document)

assert.ok(loaded, 'bundle did not call window.__ModuleLoader__.load')
assert.equal(loaded.id, '@edu-harness/plugin-education-ui')

const fakeReactDom = { createPortal: (element) => element }
const exportsObject = loaded.factory((specifier) => {
  if (specifier === 'react') return fakeReact
  if (specifier === 'react-dom') return fakeReactDom
  if (specifier === '@deepseek-ai/dsh-client-ui-primitives') {
    return { FileTypeIcon: () => null, fileSizeText: (bytes) => String(bytes ?? '') }
  }
  return assert.fail(`unexpected module: ${specifier}`)
})
assert.equal(typeof exportsObject.apply, 'function')
assert.deepEqual(exportsObject.inject, ['slots', 'layout', 'sessions', 'uiWorkspace', 'remote', 'remote.commands', 'fileActions', 'contextMenus', 'remote.session', 'remote.officeToPdf'])

const registrations = []
const fakeCtx = {
  sessions: { create: async () => 'session-1', binding: () => undefined },
  remote: { commands: { execute: async () => ({ ok: true }) } },
  fileActions: { canSaveAs: false, save: async () => ({ status: 'requested' }) },
  uiWorkspace: {
    openSession: () => {},
    startSession: () => {},
    pickDirectory: async () => null,
  },
  slots: {
    inject: (name, factory) => {
      assert.ok(
        ['main', 'sidebar.panellist', 'sidebar.footer.action', 'sidebar.brand.mark', 'sidebar.brand.name', 'conversation.hero.brand.mark'].includes(name),
        `unexpected slot: ${name}`,
      )
      factory()
    },
    register: (options, Component) => {
      registrations.push({ options, Component })
      return () => {}
    },
  },
}

exportsObject.apply(fakeCtx)

const byName = Object.fromEntries(registrations.map((entry) => [entry.options.name, entry]))
assert.ok(byName.main, 'missing main panel registration')
const panels = registrations.filter((entry) => entry.options.name === 'main')
const panelKeys = panels.map((entry) => entry.options.key)
for (const key of ['edu-todo', 'edu-lesson', 'edu-cocreate', 'edu-homework', 'edu-student', 'edu-knowledge', 'edu-meeting']) {
  assert.ok(panelKeys.includes(key), `missing main panel: ${key}`)
  assert.equal(typeof panels.find((entry) => entry.options.key === key).Component, 'function')
}

const sidebarPanels = registrations.filter((entry) => entry.options.name === 'sidebar.panellist')
assert.deepEqual(
  sidebarPanels.map((entry) => entry.options.id).sort(),
  [...panelKeys].sort(),
  'every teaching page needs one sidebar entry',
)
assert.deepEqual(
  sidebarPanels.map((entry) => entry.options.label()),
  ['通知中心', '备课中心', '备课共创', '作业中心', '班级育人', '资料中心', '会议记录'],
)

const footerActions = registrations.filter((entry) => entry.options.name === 'sidebar.footer.action')
assert.ok(footerActions.some((entry) => entry.options.id === 'edu-cloud'), 'missing sidebar footer registration')
assert.ok(footerActions.some((entry) => entry.options.id === 'edu-notify'), 'missing notification footer registration')
assert.match(source, /function ensureAiSection/, 'missing 问 AI session section')
assert.match(source, /function LessonCocreateTab/, 'missing lesson co-create panel')
assert.match(source, /function ScoreTab/, 'missing embedded score diagnosis panel')
assert.match(source, /function ScoreDiagnosisOverlay/, 'missing score diagnosis overlay')
assert.match(source, /成绩诊断/, 'missing score diagnosis entry')
assert.match(source, /edu-new-chat/, 'missing new-session button')

assert.ok(styles.length >= 1, 'panel styles were not injected')

// 渲染每个教学页，确认组件函数没有立即抛错（hooks 由桩 React 提供）。
for (const panel of panels) {
  const tree = panel.Component({})
  assert.ok(tree && tree.type === 'div', `${panel.options.key} did not render a root element`)
}
for (const panel of sidebarPanels) {
  assert.ok(panel.Component({ size: 20 }), `${panel.options.id} icon did not render`)
}

// 备课页必须能下载成品，且生成过程留在本页显示进度。
assert.match(source, /教案与课件/, 'lesson page has no deliverable section')
assert.match(source, /\/files\//, 'lesson page does not link lesson files')
assert.match(source, /lessonSteps/, 'lesson page has no step progress')
assert.match(source, /edu-progress/, 'lesson page has no progress UI')
assert.match(source, /后台生成中/, 'lesson generation should stay on the page')
assert.match(source, /提交中…/, 'lesson generation gives no immediate feedback')
assert.match(source, /sessions\.retain|sessions\.using|retain\(created/, 'background session is not retained, so its binding is unavailable')
assert.match(source, /cwd: cwd|\{ cwd \}/, 'lesson session is not created in the teacher workspace')
assert.match(source, /lessonJobListeners/, 'lesson progress is component-local, so switching pages loses it')
assert.match(source, /collapsed/, 'collapsing progress loses the job instead of hiding it')
assert.match(source, /pickDirectory\(\)/, 'settings tab does not call the DSH directory picker')
assert.match(source, /"基础"/, 'settings tab does not explain required capability packs')
assert.doesNotMatch(source, /\/export\.docx/, 'lesson panel still links a cloud-side format conversion')

// 检索合并：个人（本机）+ 公共/校本（校内中心），并在中心不可用时明说。
assert.match(source, /\/edu\/api\/knowledge\/search/, 'knowledge tab does not search through the merged endpoint')
assert.match(source, /校内中心暂不可用/, 'knowledge tab hides that the center is unreachable')
assert.match(source, /hit\.scope === "own" \|\| hit\.corpus === "private" \? "个人"/, 'knowledge hits no longer label their source')

// 确认中心：单点审批、风险分档、批量拒绝高风险。
assert.match(source, /batch-confirm/, 'confirm panel has no batch confirmation')
assert.match(source, /acknowledge_risk/, 'confirm panel does not ask for risk acknowledgement')
assert.match(source, /30 秒内可撤销/, 'confirm panel does not explain the undo window')

// 课程文件分别确认后才能下载。
assert.match(source, /确认此文件/, 'lesson page has no per-file confirmation')
assert.match(source, /confirmed_at/, 'lesson page does not show file confirmation state')

// 会议记录：纪要存在本机，页面要能直接读本机会议的增删改查端点，并显示待办。
assert.match(source, /\/api\/meetings/, 'meeting page does not call the local meetings endpoint')
assert.match(source, /待办/, 'meeting page does not show action items')

console.log(
  'client bundle OK: teaching panels with sidebar entries; per-file lesson confirmation; merged knowledge search; meeting minutes',
)
