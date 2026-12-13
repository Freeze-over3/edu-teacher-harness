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
  Component: class {},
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
assert.deepEqual(exportsObject.inject, ['slots', 'layout', 'sessions', 'workspaces', 'uiWorkspace', 'remote', 'remote.commands', 'fileActions', 'contextMenus', 'remote.session', 'remote.officeToPdf'])

const registrations = []
const fakeCtx = {
  sessions: { create: async () => 'session-1', binding: () => undefined },
  workspaces: { archiveSession: async () => {}, unarchiveSession: async () => {} },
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
for (const key of ['edu-todo', 'edu-cocreate', 'edu-homework', 'edu-student', 'edu-knowledge', 'edu-meeting']) {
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
  ['通知中心', '备课中心', '作业中心', '班级育人', '资料中心', '会议记录'],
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

// 通知中心 / 我的待办：单三角展开、旧场景卡左右布局（学校事务/班级事务）、拖拽排序；通知保留高亮。
assert.match(source, /edu-tri-toggle/, 'notification center has no single caret toggle')
assert.match(source, /onPointerDown: \(event\) => \{/, 'todos cannot be reordered by dragging')
assert.match(source, /startPointerDrag/, 'pointer drag helper is missing')
assert.match(source, /localStorage\.setItem\("edu:todo:order"/, 'todo order is not persisted')
assert.match(source, /edu-notice-dot/, 'notification unread highlight was not restored')
assert.match(source, /edu-block-notice/, 'notification highlight card was not restored')
assert.match(source, /\.edu-todo-groups\{[^}]*grid-template-columns:repeat\(2/, 'todo cards are not two side-by-side cards')
assert.match(source, /edu-scene-card/, 'todo cards do not reuse the old scene card layout')
assert.match(source, /\.edu-scene-card\{[^}]*border-left:1px solid/, 'todo card still has the colored left stripe override')
assert.match(source, /todoGroupOf/, 'todo grouping helper is missing')
assert.match(source, /\["school", "学校事务"\]/, 'school todo card is missing')
assert.match(source, /\["class", "班级事务"\]/, 'class todo card is missing')
assert.doesNotMatch(source, /日常待办|无日期待办/, 'old daily/undated grouping should be gone')
assert.match(source, /\.edu-memo-calendar\{[^}]*height:288px/, 'memo card should have a fixed, compact height')
assert.match(source, /\.edu-memo-due\{[^}]*24px \* 4/, 'memo due list should show at most four rows')
assert.match(source, /\.edu-scene-list\{[^}]*4 \* 72px/, 'todo cards should show at most four rows')
assert.match(source, /\.edu-memo-due\{[^}]*background:transparent/, 'memo due list should have no background fill')
assert.match(source, /edu-memo-text/, 'memo due item has no done styling hook')
assert.match(source, /\.edu-memo-editor textarea\{[^}]*height:50%/, 'memo textarea default height is not halved')
assert.match(source, /sortByOrder/, 'memo todos should be reorderable')
assert.match(source, /is-notify/, 'notification center has no no-scrollbar marker')
assert.match(source, /\.edu-page\.is-notify \.edu-body::-webkit-scrollbar\{display:none/, 'notification center scrollbar is still visible')
assert.doesNotMatch(source, /共性短板|数据门禁|结构分布/, 'class analysis still shows the removed cards')
assert.doesNotMatch(source, /hoverStudent|const hoverCard|onStageMove|setHover/, 'student hover popup is still wired')
assert.doesNotMatch(source, /\+ 新建待办/, 'global new-todo button is still rendered')
assert.doesNotMatch(source, /className: "edu-radar-risk"/, 'student analysis detail cards are still rendered')
assert.match(source, /k12-student-analysis/, 'class analysis does not load the k12-student-analysis skill')
assert.match(source, /async function runPrompt\(lines, options\)/, 'silent generation helper is missing')
assert.doesNotMatch(source, /ui\.startSession\(undefined, \{ prompt, whenDraftExists/, 'report generation still opens a chat draft')
assert.match(source, /score-diagnosis/, 'score diagnosis skill is missing')
assert.match(source, /present 交付该文件/, 'report prompts do not require native file delivery')
assert.match(source, /archiveSession\(created\)/, 'silent generation sessions are not archived out of the session list')
assert.match(source, /REPORT_TASKS = new Map\(\)/, 'report progress is not kept across page switches')
assert.match(source, /useReportTask\(/, 'report progress hook is missing')
assert.match(source, /function ReportDocCard\(/, 'report file card is missing')
assert.doesNotMatch(source, /unarchiveSession\(created\)/, 'silent generation still unarchives the session')
assert.doesNotMatch(source, /openSession\(created\)/, 'silent generation still opens a session view')
assert.doesNotMatch(source, /h\(ReportFileCard, \{ file:/, 'plugin still draws its own report file card')
assert.match(source, /h\(ReportDocCard,/, 'shared report doc card is not used')
assert.match(source, /报告已生成/, 'report completion message is missing')
assert.ok((source.match(/runPrompt\([^)]*\{ taskKey:/g) || []).length >= 1, 'progress bar is not wired to report flow')
assert.match(source, /\.edu-iframe-analysis \.edu-radar-label\{font-size:13\.5px\}/, 'overview radar labels are not enlarged')
assert.match(source, /\["cocreate", "备课中心", LessonCocreateTab\]/, 'sidebar still says 备课共创')
assert.match(source, /"将勾选加入待办"/, 'meeting merged todo dropdown missing')
assert.match(source, /className: "edu-point-due"/, 'meeting point due date input missing')
assert.match(source, /point_due/, 'meeting point due field is not persisted')
assert.match(source, /\[\["school", "学校事务"\], \["class", "班级事务"\], \["memo", "个人备忘录"\]\]/, 'meeting todo targets are not school/class/memo')
assert.match(source, /addPickedPoints\(key\)/, 'meeting todo dropdown handler missing')
assert.match(source, /edu:memo:" \+ todayIso/, 'meeting memo target is not written to the local memo store')
assert.match(source, /\.edu-template-element\{[^}]*font-size:13px/, 'template element chips are not prominent')
assert.match(source, /hHd-Xa_collapsed \.hHd-Xa_panelRow\.hHd-Xa_panelActive\{background:rgba\(215,16,25/, 'collapsed active sidebar box is not deepened')
assert.match(source, /\[data-slot="sidebar"\] \.hHd-Xa_panelRow\.hHd-Xa_panelActive::before\{display:none!important\}/, 'active sidebar item still shows the left vertical bar')
assert.match(source, /hHd-Xa_collapsed \.hHd-Xa_panelRow\.hHd-Xa_panelActive\{background:rgba\(215,16,25,\.06\)/, 'collapsed active frame is not subtle')
assert.match(source, /\.cubgiG_seat\{display:none!important\}/, 'conversation hero preset dropdown is still visible')
// 卡片倾斜效果已按 2026-12-12 的意见整体移除，这里反向锁住，避免又被加回来
assert.doesNotMatch(source, /perspective\(900px\) rotateX/, 'global card tilt effect came back')
assert.doesNotMatch(source, /--edu-rx/, 'card tilt variables came back')
assert.match(source, /onClick: \(\) => \{ if \(onOpenAnalysis\) onOpenAnalysis\(\); \} \}, "班级学情"/, 'class analysis entry should stay enabled')
assert.doesNotMatch(source, /edu-report-generate", onClick: \(\) => \{\}/, 'student analysis report button is still a no-op')
assert.doesNotMatch(source, /btn-dark", onClick: \(\) => \{\} \}, "个体成绩诊断"/, 'individual diagnosis button is still a no-op')
assert.match(source, /edu-cocreate-chat-avatar", style: \{ background: "#000" \}, "aria-hidden": "true"/, 'chat header avatar should be a plain black square')
assert.doesNotMatch(source, /edu-cocreate-chat-avatar" \}, "AI"/, 'chat header avatar still shows AI text')
assert.doesNotMatch(source, /onClick: \(\) => \{\} \}, "生成详细学情报告"/, 'detailed report button is still a no-op')
assert.match(source, /disabled: busy \|\| !setup\.topic\.trim\(\) \|\| !setup\.class_id, onClick: create/, 'cocreate start button should be restored')
assert.match(source, /disabled: busy \|\| isPending\("generate"\) \|\| \(blockingChecks\.length > 0 && !override\), onClick: generate/, 'cocreate export button should be restored')
assert.match(source, /edu-cocreate-chat-avatar/, 'AI badge in chat was not restored')
assert.doesNotMatch(source, /只记录 AI 提问与教师回答|记录中|AI 先问再写|忽略并记录/, 'removed chat copies/buttons came back')
assert.doesNotMatch(source, /查看全部 →|去处理 →/, 'notification center still shows the removed extra entrances')

// 备课共创：课型按学科自适应、文体自动识别、7 节流程、文件类型筛选与右键菜单。
assert.match(source, /CO_CREATE_LESSON_TYPES_BY_SUBJECT/, 'lesson types are not subject-aware')
assert.match(source, /"语文": \["新授", "复习", "习题", "写作", "阅读"\]/, 'chinese subject still offers experiment lesson type')
assert.match(source, /lessonTypesForSubject/, 'lesson type options are not derived from subject')
assert.match(source, /classDisplay/, 'class selector does not show subject with class')
assert.doesNotMatch(source, /"co-course-type"/, 'course type is still a teacher parameter')
assert.doesNotMatch(source, /"co-textbook"/, 'textbook still appears in the cocreate setup')
assert.match(source, /CO_CREATE_FILE_FILTERS/, 'recent lessons have no file type filter')
assert.match(source, /co-file-type/, 'cocreate setup has no file type dropdown')
assert.match(source, /aspect-ratio:1\/1/, 'add-section button is not sized like a square')
assert.match(source, /edu-template-remove/, 'inline template element entrance is missing')
assert.match(source, /edu-item-elements/, 'inline template element area is missing')
assert.doesNotMatch(source, /edu-lesson-menu/, 'template element actions should stay inline, not in a context menu')
assert.match(source, /\[1, 2, 10, 11\]/, 'auto sections still show in the teacher flow')
assert.match(source, /·问答/, 'section header does not read like 教学目标·问答')
assert.match(source, /（AI生成）/, 'draft header does not repeat the section name')
assert.match(source, /cleanGeneratedText/, 'generated content is not cleaned of warning markers')
assert.doesNotMatch(source, /初稿 v|长按环节可拖动排序/, 'cocreate still shows the removed draft label or microcopy')
assert.match(source, /pickDirectory\(\)/, 'settings tab does not call the DSH directory picker')
assert.match(source, /"基础"/, 'settings tab does not explain required capability packs')

// 检索合并：个人（本机）+ 公共/校本（校内中心），并在中心不可用时明说。
assert.match(source, /\/edu\/api\/knowledge\/search/, 'knowledge tab does not search through the merged endpoint')
assert.match(source, /校内中心暂不可用/, 'knowledge tab hides that the center is unreachable')
assert.match(source, /hit\.scope === "own" \|\| hit\.corpus === "private" \? "个人"/, 'knowledge hits no longer label their source')

// 确认中心：单点审批、风险分档、批量拒绝高风险。
assert.match(source, /batch-confirm/, 'confirm panel has no batch confirmation')
assert.match(source, /acknowledge_risk/, 'confirm panel does not ask for risk acknowledgement')
assert.match(source, /30 秒内可撤销/, 'confirm panel does not explain the undo window')

// 会议记录：纪要存在本机，页面要能直接读本机会议的增删改查端点，并显示待办。
assert.match(source, /\/api\/meetings/, 'meeting page does not call the local meetings endpoint')
assert.match(source, /待办/, 'meeting page does not show action items')

console.log(
  'client bundle OK: teaching panels with sidebar entries; cocreate 7-section flow; notification center and todos; merged knowledge search; meeting minutes',
)
