/**
 * Host 侧桥接：给浏览器一个同源入口，把页面调用分流到「本机服务」或「校内中心」。
 *
 * 为什么需要它：页面运行在 DSH 的 Web 工作区里，不该知道本机服务的端口，
 * 也不该拿任何令牌。桥接把 `/edu/api/...` 转给本机服务（127.0.0.1），
 * 中心调用由本机服务持令牌完成，浏览器始终接触不到令牌。
 *
 * 边界：
 * - 方法与路径白名单（页面只需要这些能力），不在名单上的直接 404/405；
 * - 只允许同源请求（有 Origin 头时必须与 Host 一致）；
 * - 不缓存响应；本机服务不可达返回 502，页面据此显示"本机服务未启动"。
 */

import { readFileSync, writeFileSync } from 'node:fs'
import path from 'node:path'
import { Readable } from 'node:stream'
import { pipeline } from 'node:stream/promises'

const PREFIX = '/edu'
const TIMEOUT_MS = 30_000
const ID = '[A-Za-z0-9_-]+'

const ABSOLUTE_PATH = /^(?:[A-Za-z]:[\\/]|\\\\|\/)/

export const LOCAL_RULES = [
  { method: 'GET', pattern: /^\/api\/classroom$/ },
  { method: 'POST', pattern: /^\/api\/classroom\/grades\/import$/ },
  { method: 'GET', pattern: /^\/api\/health$/ },
  { method: 'GET', pattern: /^\/api\/whoami$/ },
  { method: 'GET', pattern: /^\/api\/auth\/me$/ },
  { method: 'GET', pattern: /^\/api\/bootstrap$/ },
  { method: 'GET', pattern: /^\/api\/session$/ },
  { method: 'GET', pattern: /^\/api\/capabilities$/ },
  { method: 'POST', pattern: /^\/api\/center\/sync$/ },
  { method: 'POST', pattern: /^\/api\/auth\/(login|logout)$/ },
  { method: 'POST', pattern: /^\/api\/kb\/submit$/ },
  { method: 'GET', pattern: /^\/api\/kb\/submissions\/mine$/ },

  { method: 'GET', pattern: /^\/api\/knowledge$/ },
  { method: 'POST', pattern: /^\/api\/knowledge\/import-file$/ },
  { method: 'POST', pattern: /^\/api\/knowledge$/ },
  { method: 'GET', pattern: /^\/api\/knowledge\/path$/ },
  { method: 'GET', pattern: /^\/api\/knowledge\/files$/ },
  { method: 'GET', pattern: /^\/api\/knowledge\/files\/content$/ },
  { method: 'GET', pattern: new RegExp(`^/api/knowledge/search$`) },
  { method: 'GET', pattern: new RegExp(`^/api/knowledge/${ID}$`) },
  { method: 'DELETE', pattern: new RegExp(`^/api/knowledge/${ID}$`) },

  { method: 'GET', pattern: /^\/api\/confirmations$/ },
  { method: 'POST', pattern: /^\/api\/confirmations$/ },
  { method: 'POST', pattern: /^\/api\/confirmations\/batch-confirm$/ },
  { method: 'POST', pattern: new RegExp(`^/api/confirmations/${ID}/(confirm|reject|undo)$`) },

  { method: 'GET', pattern: /^\/api\/events$/ },
  { method: 'POST', pattern: /^\/api\/events\/sync$/ },
  { method: 'POST', pattern: new RegExp(`^/api/events/${ID}/read$`) },

  { method: 'GET', pattern: /^\/api\/audit$/ },
  { method: 'POST', pattern: /^\/api\/audit\/flush$/ },
  // 默认打开方式：告诉页面这台电脑上用哪个程序打开、图标长什么样
  { method: 'GET', pattern: /^\/api\/default-apps$/ },
  // 报告/文件卡的「用默认应用打开」「在文件夹中显示」：本机服务负责拉起系统程序
  { method: 'POST', pattern: /^\/api\/files\/(open-default|reveal)$/ },

  { method: 'GET', pattern: /^\/api\/lesson-cocreate$/ },
  { method: 'GET', pattern: /^\/api\/lesson-cocreate\/(stats|style|monthly)$/ },
  { method: 'GET', pattern: /^\/api\/lesson-cocreate\/archived-options$/ },
  { method: 'GET', pattern: /^\/api\/lesson-cocreate\/settings$/ },
  { method: 'PATCH', pattern: /^\/api\/lesson-cocreate\/settings$/ },
  { method: 'GET', pattern: /^\/api\/lesson-cocreate\/templates$/ },
  { method: 'POST', pattern: /^\/api\/lesson-cocreate\/templates$/ },
  { method: 'GET', pattern: new RegExp(`^/api/lesson-cocreate/templates/${ID}/structure$`) },
  { method: 'PATCH', pattern: new RegExp(`^/api/lesson-cocreate/templates/${ID}$`) },
  { method: 'PATCH', pattern: new RegExp(`^/api/lesson-cocreate/${ID}/sections/order$`) },
  { method: 'DELETE', pattern: new RegExp(`^/api/lesson-cocreate/${ID}/sections/[^/]+$`) },
  { method: 'DELETE', pattern: new RegExp(`^/api/lesson-cocreate/${ID}$`) },
  { method: 'POST', pattern: /^\/api\/lesson-cocreate$/ },
  { method: 'GET', pattern: new RegExp(`^/api/lesson-cocreate/${ID}$`) },
  { method: 'PATCH', pattern: new RegExp(`^/api/lesson-cocreate/${ID}/presets$`) },
  { method: 'POST', pattern: new RegExp(`^/api/lesson-cocreate/${ID}/(answers|advance|reflection|reflection/polish|check|generate|archive|custom-sections|chat-actions)$`) },
  { method: 'POST', pattern: new RegExp(`^/api/lesson-cocreate/${ID}/sections/\\d+/(draft|feedback|confirm|skip)$`) },
  { method: 'POST', pattern: new RegExp(`^/api/lesson-cocreate/${ID}/sections/\\d+/draft/polish$`) },
  { method: 'PATCH', pattern: new RegExp(`^/api/lesson-cocreate/${ID}/sections/\\d+/draft$`) },
  { method: 'PATCH', pattern: new RegExp(`^/api/lesson-cocreate/${ID}/sections/\\d+/edit$`) },
  { method: 'PATCH', pattern: new RegExp(`^/api/lesson-cocreate/${ID}/archive-scope$`) },
  { method: 'GET', pattern: new RegExp(`^/api/lesson-cocreate/${ID}/file$`) },
  { method: 'GET', pattern: new RegExp(`^/api/lesson-cocreate/${ID}/preview$`) },

  { method: 'GET', pattern: /^\/api\/org\/classes$/ },
  { method: 'POST', pattern: /^\/api\/org\/classes$/ },
  { method: 'GET', pattern: new RegExp(`^/api/org/classes/${ID}/timetable$`) },
  { method: 'POST', pattern: new RegExp(`^/api/org/classes/${ID}/timetable$`) },
  { method: 'GET', pattern: /^\/api\/org\/my-week$/ },

  { method: 'GET', pattern: /^\/api\/workflow\/todos$/ },
  { method: 'POST', pattern: /^\/api\/workflow\/todos$/ },
  { method: 'POST', pattern: new RegExp(`^/api/workflow/todos/${ID}/(complete|archive|snooze|reopen)$`) },

  { method: 'GET', pattern: /^\/api\/homework\/assignments$/ },
  { method: 'GET', pattern: /^\/api\/homework\/desk$/ },
  { method: 'GET', pattern: new RegExp(`^/api/homework/profile$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/school-report$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/school-report/sync$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/school-report/lead$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/uploads$`) },
  { method: 'PUT', pattern: new RegExp(`^/api/homework/uploads/${ID}/chunks/[0-9]+$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/uploads/${ID}/import-table$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/sets/${ID}/grade-job$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/sets/${ID}/grade-job$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/sets/${ID}/students/${ID}/history$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/sets/${ID}/class-patterns$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/sets/${ID}/submissions/${ID}/grade-document$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/bank$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/bank$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/bank/completed-sets$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/bank/completed-sets/${ID}$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/templates$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/templates$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/sets/${ID}/receipts/scanner$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/sets/${ID}/receipts/scanner$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/sets/${ID}/receipts/split$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/sets/${ID}/receipts$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/sets/${ID}/receipts$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/sets/${ID}/receipts/read$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/sets/${ID}/receipts/accept$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/sets/${ID}/receipts/discard$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/sets/${ID}/receipts/${ID}/image$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/sets/${ID}/delivery-status$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/sets/${ID}/publish-selection$`) },
  { method: 'PATCH', pattern: new RegExp(`^/api/homework/sets/${ID}/deadline$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/sets/${ID}/deliveries/${ID}/reconcile$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/sets/${ID}/grades/publish$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/sets/${ID}/student-ticket$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/sets/${ID}/class-ticket$`) },
  { method: 'DELETE', pattern: new RegExp(`^/api/homework/sets/${ID}/class-ticket$`) },
  { method: 'DELETE', pattern: new RegExp(`^/api/homework/sets/${ID}/student-ticket/${ID}$`) },
  { method: 'POST', pattern: /^\/api\/homework\/import-table$/ },
  { method: 'POST', pattern: /^\/api\/homework\/read-photo$/ },
  { method: 'POST', pattern: /^\/api\/homework\/reference-answers\/prepare$/ },
  { method: 'GET', pattern: /^\/api\/homework\/figures\/[0-9a-f]{64}$/ },
  { method: 'POST', pattern: /^\/api\/homework\/generate-questions$/ },
  { method: 'POST', pattern: /^\/api\/homework\/estimate-minutes$/ },
  { method: 'POST', pattern: new RegExp(`^/api/homework/sets/${ID}/cancel$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/sets/${ID}/review-insights$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/sets/${ID}/review-slides$`) },
  { method: 'GET', pattern: /^\/api\/homework\/sets$/ },
  { method: 'POST', pattern: /^\/api\/homework\/sets$/ },
  { method: 'GET', pattern: new RegExp(`^/api/homework/sets/${ID}$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/sets/${ID}/preview-pages$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/sets/${ID}/export$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/sets/${ID}/preview-pages/\\d+$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/sets/${ID}/confirm$`) },
  { method: 'PATCH', pattern: new RegExp(`^/api/homework/sets/${ID}/questions/${ID}$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/sets/${ID}/publish$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/sets/${ID}/submissions$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/sets/${ID}/submissions$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/sets/${ID}/grade$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/sets/${ID}/grades/confirm$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/sets/${ID}/stats$`) },
  { method: 'GET', pattern: /^\/api\/homework\/weak-points$/ },
  { method: 'PATCH', pattern: new RegExp(`^/api/homework/sets/${ID}/submissions/${ID}/scores$`) },
  { method: 'POST', pattern: /^\/api\/homework\/assignments$/ },
  { method: 'GET', pattern: new RegExp(`^/api/homework/assignments/${ID}$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/assignments/${ID}/(errors|items|review|review/confirm)$`) },

  { method: 'GET', pattern: /^\/api\/class-edu\/classes$/ },
  { method: 'POST', pattern: /^\/api\/class-edu\/classes$/ },
  { method: 'GET', pattern: new RegExp(`^/api/class-edu/classes/${ID}/students$`) },
  { method: 'POST', pattern: new RegExp(`^/api/class-edu/classes/${ID}/students$`) },
  { method: 'GET', pattern: /^\/api\/class-edu\/students$/ },
  { method: 'POST', pattern: /^\/api\/class-edu\/students$/ },
  { method: 'GET', pattern: new RegExp(`^/api/class-edu/students/${ID}/(notes|cards)$`) },
  { method: 'PATCH', pattern: new RegExp(`^/api/class-edu/students/${ID}$`) },
  { method: 'GET', pattern: /^\/api\/class-edu\/activity$/ },
  { method: 'POST', pattern: new RegExp(`^/api/class-edu/activity/${ID}/read$`) },
  { method: 'POST', pattern: new RegExp(`^/api/class-edu/students/${ID}/(notes|cards)$`) },
  { method: 'GET', pattern: new RegExp(`^/api/class-edu/cards/${ID}$`) },
  { method: 'POST', pattern: new RegExp(`^/api/class-edu/cards/${ID}/review$`) },
  { method: 'GET', pattern: /^\/api\/class-edu\/overview$/ },
  { method: 'GET', pattern: new RegExp(`^/api/class-edu/students/${ID}/analysis$`) },
  { method: 'GET', pattern: /^\/api\/profile$/ },
  { method: 'GET', pattern: /^\/api\/settings\/parent-channel$/ },
  { method: 'PUT', pattern: /^\/api\/settings\/parent-channel$/ },
  { method: 'POST', pattern: /^\/api\/wecom\/mapping\/sync$/ },
  { method: 'GET', pattern: new RegExp(`^/api/analysis/classes/${ID}/status$`) },
  { method: 'GET', pattern: new RegExp(`^/api/analysis/classes/${ID}/six-dimension$`) },
  { method: 'POST', pattern: new RegExp(`^/api/analysis/classes/${ID}/report$`) },
  { method: 'GET', pattern: new RegExp(`^/api/analysis/classes/${ID}/report/file$`) },
  { method: 'GET', pattern: new RegExp(`^/api/analysis/classes/${ID}/report/pages$`) },
  { method: 'GET', pattern: new RegExp(`^/api/analysis/classes/${ID}/report/pages/\\d+$`) },
  { method: 'GET', pattern: new RegExp(`^/api/analysis/students/${ID}/six-dimension$`) },
  { method: 'GET', pattern: new RegExp(`^/api/analysis/students/${ID}/target$`) },
  { method: 'POST', pattern: new RegExp(`^/api/analysis/students/${ID}/target$`) },
  { method: 'POST', pattern: new RegExp(`^/api/analysis/students/${ID}/manual$`) },
  { method: 'POST', pattern: new RegExp(`^/api/analysis/students/${ID}/upload$`) },
  { method: 'POST', pattern: new RegExp(`^/api/analysis/students/${ID}/report$`) },
  { method: 'GET', pattern: new RegExp(`^/api/analysis/students/${ID}/report/file$`) },
  { method: 'GET', pattern: new RegExp(`^/api/analysis/students/${ID}/report/pages$`) },
  { method: 'GET', pattern: new RegExp(`^/api/analysis/students/${ID}/report/pages/\\d+$`) },
  { method: 'POST', pattern: /^\/api\/analysis\/(attempts|exams|behaviors|surveys|kp-graph|snapshots)$/ },
  { method: 'POST', pattern: /^\/api\/analysis\/exam-papers$/ },
  { method: 'POST', pattern: /^\/api\/analysis\/exam-papers\/parse-file$/ },
  { method: 'GET', pattern: /^\/api\/analysis\/exam-papers$/ },
  { method: 'GET', pattern: new RegExp(`^/api/analysis/exam-papers/${ID}/stats$`) },
  { method: 'GET', pattern: new RegExp(`^/api/analysis/exam-papers/${ID}/students/${ID}/stats$`) },
  { method: 'POST', pattern: new RegExp(`^/api/analysis/exam-papers/${ID}/report$`) },
  { method: 'GET', pattern: new RegExp(`^/api/analysis/exam-papers/${ID}/report/file$`) },
  { method: 'GET', pattern: new RegExp(`^/api/analysis/exam-papers/${ID}/report/pages$`) },
  { method: 'GET', pattern: new RegExp(`^/api/analysis/exam-papers/${ID}/report/pages/\\d+$`) },
  { method: 'POST', pattern: new RegExp(`^/api/analysis/exam-papers/${ID}/students/${ID}/report$`) },
  { method: 'GET', pattern: new RegExp(`^/api/analysis/exam-papers/${ID}/students/${ID}/report/file$`) },
  { method: 'GET', pattern: new RegExp(`^/api/analysis/exam-papers/${ID}/students/${ID}/report/pages$`) },
  { method: 'GET', pattern: new RegExp(`^/api/analysis/exam-papers/${ID}/students/${ID}/report/pages/\\d+$`) },
  { method: 'POST', pattern: /^\/api\/analysis\/homework-reports$/ },
  { method: 'GET', pattern: /^\/api\/analysis\/homework-reports\/(file|pages)$/ },
  { method: 'GET', pattern: /^\/api\/analysis\/homework-reports\/pages\/\d+$/ },
  { method: 'POST', pattern: /^\/api\/analysis\/survey-rounds$/ },
  { method: 'GET', pattern: /^\/api\/analysis\/survey-rounds$/ },
  { method: 'GET', pattern: /^\/api\/analysis\/homework-stats$/ },
  { method: 'GET', pattern: new RegExp(`^/api/analysis/homework-stats/students/${ID}$`) },
  { method: 'GET', pattern: new RegExp(`^/api/analysis/classes/${ID}/target$`) },
  { method: 'POST', pattern: new RegExp(`^/api/analysis/classes/${ID}/target$`) },
  { method: 'GET', pattern: new RegExp(`^/api/class-edu/students/${ID}/parent-messages$`) },
  { method: 'POST', pattern: new RegExp(`^/api/class-edu/students/${ID}/parent-messages$`) },
  { method: 'POST', pattern: new RegExp(`^/api/class-edu/students/${ID}/communication-draft$`) },
  { method: 'POST', pattern: /^\/api\/writing\/polish$/ },

  { method: 'GET', pattern: /^\/api\/kb\/textbook\/points$/ },
  { method: 'POST', pattern: /^\/api\/kb\/access-requests$/ },
  { method: 'GET', pattern: /^\/api\/kb\/zones\/class\/summary$/ },
  { method: 'POST', pattern: /^\/api\/kb\/publish$/ },
  { method: 'POST', pattern: /^\/api\/kb\/vision$/ },
  { method: 'GET', pattern: new RegExp(`^/api/kb/documents/${ID}/read$`) },
  { method: 'GET', pattern: /^\/api\/kb\/vision-jobs$/ },
  { method: 'POST', pattern: new RegExp(`^/api/kb/vision-jobs/${ID}/(approve|reject)$`) },
  { method: 'POST', pattern: /^\/api\/kb\/publish-case$/ },
  { method: 'POST', pattern: /^\/api\/kb\/publish-meetings$/ },
  { method: 'GET', pattern: /^\/api\/kb\/access-requests\/mine$/ },
  { method: 'POST', pattern: new RegExp(`^/api/kb/access-requests/${ID}/(approve|reject)$`) },
  { method: 'GET', pattern: /^\/api\/meetings$/ },
  { method: 'POST', pattern: /^\/api\/meetings\/retitle$/ },
  { method: 'GET', pattern: /^\/api\/meetings\/recordings$/ },
  { method: 'GET', pattern: new RegExp(`^/api/meetings/recordings/${ID}$`) },
  { method: 'POST', pattern: new RegExp(`^/api/meetings/recordings/${ID}/import$`) },
  { method: 'POST', pattern: /^\/api\/meetings\/recordings\/sync$/ },
  { method: 'POST', pattern: /^\/api\/meetings$/ },
  { method: 'GET', pattern: new RegExp(`^/api/meetings/${ID}$`) },
  { method: 'PATCH', pattern: new RegExp(`^/api/meetings/${ID}$`) },
  { method: 'DELETE', pattern: new RegExp(`^/api/meetings/${ID}$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/exam-bank/draw$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/exam-bank/blueprint-draw$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/exam-imports/blueprints$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/exam-imports/blueprints$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/sets/test-publish$`) },
  { method: 'PATCH', pattern: new RegExp(`^/api/homework/sets/${ID}/reference-answers$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/sets/${ID}/reference-answers/complete$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/exam-imports$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/exam-imports$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/exam-imports/${ID}$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/exam-imports/${ID}/recognize$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/exam-imports/${ID}/questions/${ID}/source$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/exam-imports/${ID}/thumbnail$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/exam-imports/${ID}/original$`) },
  { method: 'DELETE', pattern: new RegExp(`^/api/homework/exam-imports/${ID}/recent$`) },
  { method: 'PUT', pattern: new RegExp(`^/api/homework/exam-imports/${ID}/questions/${ID}$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/exam-imports/${ID}/questions/${ID}/recognize$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/exam-imports/${ID}/answer-drafts$`) },
  { method: 'PUT', pattern: new RegExp(`^/api/homework/exam-imports/${ID}/answers$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/exam-imports/${ID}/save$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/exam-bank/browse$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/exam-imports/history$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/exam-imports/history/${ID}/save$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/default-title$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/sets/${ID}/roster$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/sets/${ID}/roster/${ID}/(?:remind|extend)$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/sets/${ID}/submissions/${ID}/detail$`) },
  { method: 'PATCH', pattern: new RegExp(`^/api/homework/sets/${ID}/submissions/${ID}/questions/[0-9]+$`) },
  { method: 'GET', pattern: new RegExp(`^/api/homework/sets/${ID}/submissions/${ID}/questions/[0-9]+/images/${ID}$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/sets/${ID}/submissions/${ID}/return$`) },
  { method: 'POST', pattern: new RegExp(`^/api/homework/sets/${ID}/receipts/pregrade$`) },
]

/** @type {string} */
export const name = 'edu-bridge'

/** @type {string[]} */
export const inject = ['webServer']

/**
 * Mount the bridge route.
 * @param ctx - Host plugin context.
 */
export function apply(ctx) {
  const local = (process.env.EDU_LOCAL_URL || 'http://127.0.0.1:8811').replace(/\/+$/, '')
  const center = (process.env.EDU_CENTER_URL || '').replace(/\/+$/, '')
  const dataDir = process.env.EDU_DATA_DIR || ''
  const settingsFile = dataDir ? path.join(dataDir, 'settings.json') : ''

  ctx.effect(() =>
    ctx.webServer.register({
      kind: 'prefix',
      path: PREFIX,
      handler: async (req, res) => {
        const url = new URL(req.url || '/', 'http://localhost')

        // Host 白名单：只接受本机访问，挡住 DNS-rebinding 与以本机服务为目标的跨站请求。
        if (!isLocalHost(req.headers.host || '')) {
          return send(res, 403, { error: { code: 'bad_host', message: '仅接受本机访问' } })
        }

        const requestOrigin = req.headers.origin
        if (requestOrigin && safeHost(requestOrigin) !== req.headers.host) {
          return send(res, 403, { error: { code: 'cross_origin', message: '跨站请求已被拒绝' } })
        }

        const method = (req.method || 'GET').toUpperCase()
        const path = url.pathname.startsWith(PREFIX) ? url.pathname.slice(PREFIX.length) : url.pathname

        // 本机事实：页面要知道实际使用的工作区，但环境变量不出 Host。
        if (method === 'GET' && path === '/-/host') {
          return send(res, 200, {
            workspaceRoot: process.env.EDU_WORKSPACE_ROOT || '',
            dataDir,
            profile: process.env.EDU_PROFILE || 'edu',
            centerConfigured: Boolean(center),
          })
        }

        // 工作区位置存在产品数据目录里，由启动器与本插件共读同一份文件；
        // 它不属于教师业务数据，因此不进本机数据库。
        if (path === '/api/settings' || path === '/api/settings/workspace') {
          if (method === 'GET' && path === '/api/settings') {
            return send(res, 200, { workspace_dir: readWorkspace(settingsFile) })
          }
          if (method === 'PUT') return writeWorkspace(req, res, settingsFile)
          return send(res, 405, { error: { code: 'not_allowed', message: `未开放该操作：${method} ${path}` } })
        }

        // 连通性探测：页面用它显示"本机服务未启动 / 公共库不可用"。
        if (method === 'GET' && path === '/-/status') {
          const localHealth = await probe(`${local}/api/health`)
          return send(res, 200, {
            local: { url: local, ...localHealth },
            center: { url: center, configured: Boolean(center), ...(await probe(center ? `${center}/api/health` : '')) },
          })
        }

        if (!LOCAL_RULES.some((rule) => rule.method === method && rule.pattern.test(path))) {
          return send(res, method === 'GET' ? 404 : 405, {
            error: { code: 'not_allowed', message: `未开放该操作：${method} ${path}` },
          })
        }

        const headers = { Accept: 'application/json' }
        if (req.headers['content-type']) headers['Content-Type'] = req.headers['content-type']

        const controller = new AbortController()
        const cancellable = method === 'POST' && (path === '/api/homework/generate-questions' ||
          new RegExp(`^/api/homework/exam-imports/${ID}(?:/questions/${ID})?/recognize$`).test(path))
        const onClose = () => {
          if (!res.writableEnded) controller.abort()
        }
        if (cancellable) res.once('close', onClose)
        const photo = path === '/api/homework/read-photo'
        const chunk = /^\/api\/homework\/uploads\/[A-Za-z0-9_-]+\/chunks\/\d+$/.test(path)
        const limit = chunk ? 360 * 1024 : photo || path === '/api/homework/import-table' ? 4 * 1024 * 1024 + 4096 : Infinity
        const preparesAnswers = method === 'POST' && (path === '/api/homework/reference-answers/prepare' ||
          path === '/api/homework/sets/test-publish' || /^\/api\/homework\/sets\/[A-Za-z0-9_-]+\/(?:publish(?:-selection)?|reference-answers\/complete|grade)$/.test(path))
        // 备课共创的所有写操作都可能跑模型或导出文件：统一按长任务处理，避免被默认 30s 掐断
        const lessonLong = method === 'POST' && path.startsWith('/api/lesson-cocreate/')
        // 课件生成 = 多轮模型 + Edge 截整页图导出 PPTX，脚本内部可跑到 420s，
        // 270s 会把正常生成掐断成「本机服务未响应」。生成类统一放到 15 分钟。
        const timeout = (lessonLong || preparesAnswers || path === '/api/homework/exam-bank/blueprint-draw' || path.startsWith('/api/homework/exam-imports/') || path === '/api/homework/generate-questions' || path === '/api/homework/estimate-minutes' || (method === 'POST' && path.startsWith('/api/homework/exam-imports'))) ? 900_000 : photo ? 135_000 : TIMEOUT_MS
        const timer = setTimeout(() => controller.abort(), timeout)
        try {
          const upstream = await fetch(`${local}${path}${url.search}`, {
            method,
            headers,
            body: method === 'GET' || method === 'HEAD' ? undefined : await readBody(req, limit),
            signal: controller.signal,
          })
          if (method === 'GET' && path.startsWith('/api/homework/exam-imports/') && path.endsWith('/original') && upstream.ok) {
            const originalHeaders = { 'cache-control': 'private, no-store', 'x-content-type-options': 'nosniff' }
            for (const key of ['content-disposition', 'content-type', 'content-length']) {
              const value = upstream.headers.get(key)
              if (value) originalHeaders[key] = value
            }
            res.writeHead(upstream.status, originalHeaders)
            await pipeline(Readable.fromWeb(upstream.body), res)
            return
          }
          const body = Buffer.from(await upstream.arrayBuffer())
          const responseHeaders = {
            'content-type': upstream.headers.get('content-type') || 'application/json; charset=utf-8',
            'cache-control': 'no-store',
            'content-length': String(body.length),
          }
          // 下载（教案 .docx / 课件 .pptx）要保留文件名，页面才能存成「勾股定理-课件.pptx」。
          const disposition = upstream.headers.get('content-disposition')
          if (disposition) responseHeaders['content-disposition'] = disposition
          const source = upstream.headers.get('x-homework-image')
          if (source === 'crop' || source === 'page') responseHeaders['x-homework-image'] = source
          res.writeHead(upstream.status, responseHeaders)
          res.end(body)
        } catch (error) {
          if (cancellable && res.destroyed) return
          if (res.headersSent) return res.destroy()
          if (error.code === 'homework_import_too_large') {
            return send(res, 413, { error: { code: error.code, message: '作业导入文件请控制在 3 MiB 以内' } })
          }
          send(res, 502, {
            error: {
              code: 'local_unreachable',
              message: `本机服务未响应（${method} ${path}，${Math.round(timeout / 1000)}s）：${error instanceof Error ? error.message : String(error)}`,
            },
          })
        } finally {
          clearTimeout(timer)
          if (cancellable) res.off('close', onClose)
        }
      },
    }),
  )
}

async function probe(url) {
  if (!url) return { ok: false, error: '未配置' }
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), 1500)
  try {
    const response = await fetch(url, { signal: controller.signal })
    const body = await response.json()
    return { ok: response.ok, status: response.status, detail: body }
  } catch (error) {
    return { ok: false, error: error instanceof Error ? error.message : String(error) }
  } finally {
    clearTimeout(timer)
  }
}

async function readBody(req, maxBytes = Infinity) {
  const chunks = []
  let bytes = 0
  for await (const chunk of req) {
    bytes += chunk.length
    if (bytes > maxBytes) throw Object.assign(new Error('作业导入文件太大'), { code: 'homework_import_too_large' })
    chunks.push(chunk)
  }
  return Buffer.concat(chunks)
}

/**
 * 读教师设置的工作区位置。
 * @param file - 设置文件路径；空字符串表示产品数据目录不可用。
 * @returns 绝对路径，未设置时为空字符串。
 */
function readWorkspace(file) {
  if (!file) return ''
  try {
    const parsed = JSON.parse(readFileSync(file, 'utf8'))
    return typeof parsed?.workspace_dir === 'string' ? parsed.workspace_dir : ''
  } catch {
    return ''
  }
}

/**
 * 写工作区位置：空字符串表示回到产品默认位置。
 * @param req - 页面请求，body 为 `{ workspace_dir }`。
 * @param res - 响应。
 * @param file - 设置文件路径。
 */
async function writeWorkspace(req, res, file) {
  if (!file) return send(res, 500, { error: { code: 'no_data_dir', message: '产品数据目录未配置' } })
  let payload
  try {
    payload = JSON.parse((await readBody(req)).toString('utf8') || '{}')
  } catch {
    return send(res, 400, { error: { code: 'bad_json', message: '请求不是合法的 JSON' } })
  }
  const value = typeof payload?.workspace_dir === 'string' ? payload.workspace_dir.trim() : ''
  if (value.length > 512) return send(res, 400, { error: { code: 'too_long', message: '工作区路径太长' } })
  if (value && !ABSOLUTE_PATH.test(value)) {
    return send(res, 400, { error: { code: 'not_absolute', message: '工作区必须是一个绝对路径' } })
  }
  try {
    writeFileSync(file, JSON.stringify({ workspace_dir: value }, null, 2), 'utf8')
  } catch (error) {
    return send(res, 500, {
      error: { code: 'write_failed', message: `保存失败：${error instanceof Error ? error.message : String(error)}` },
    })
  }
  return send(res, 200, { workspace_dir: value })
}

function safeHost(value) {
  try {
    return new URL(value).host
  } catch {
    return ''
  }
}

function isLocalHost(value) {
  try {
    const name = new URL(`http://${value}`).hostname.replace(/^\[|\]$/g, '')
    return name === '127.0.0.1' || name === 'localhost' || name === '::1'
  } catch {
    return false
  }
}

function send(res, status, payload) {
  const body = Buffer.from(JSON.stringify(payload), 'utf8')
  res.writeHead(status, {
    'content-type': 'application/json; charset=utf-8',
    'cache-control': 'no-store',
    'content-length': String(body.length),
  })
  res.end(body)
}
