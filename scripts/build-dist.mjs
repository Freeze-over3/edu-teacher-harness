/** 构建教师工作台的静态预览站（dist/）：真实 React 组件 + 插件自身注入的真实 CSS + mock 接口。
 *
 * 用法：
 *   node scripts/build-dist.mjs                  # 含后端测试证据页（约 45 秒）
 *   node scripts/build-dist.mjs --skip-tests     # 跳过后端测试，只出界面
 *
 * 产物：dist/index.html（逐页界面）、dist/backend-checks.html（后端修复验证）、
 *       dist/harness.js、dist/mock.js、dist/client.js、dist/vendor/react*.js
 * 打开 dist/index.html（或 node dist/serve.mjs dist）即可核对，不需要后端与学校账号登录。
 */
import { readFileSync, writeFileSync, mkdirSync, copyFileSync, existsSync } from 'node:fs'
import { spawnSync } from 'node:child_process'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const repo = join(here, '..')
const source = join(here, 'dist-preview')
const dist = join(repo, 'dist')
const clientSrc = join(repo, 'packages', 'client-education', 'lib', 'client.js')
const workbench = join(repo, 'services', 'workbench')
const python = join(workbench, '.venv', 'Scripts', 'python.exe')
const REACT = '18.3.1'
const skipTests = process.argv.includes('--skip-tests')

mkdirSync(join(dist, 'vendor'), { recursive: true })

/* 1) React 运行时：只在缺失时下载一次，之后离线可用 */
for (const [name, url] of [
  ['react.production.min.js', 'https://unpkg.com/react@' + REACT + '/umd/react.production.min.js'],
  ['react-dom.production.min.js', 'https://unpkg.com/react-dom@' + REACT + '/umd/react-dom.production.min.js']
]) {
  const target = join(dist, 'vendor', name)
  if (existsSync(target)) continue
  const response = await fetch(url)
  if (!response.ok) throw new Error('下载失败：' + url)
  writeFileSync(target, await response.text(), 'utf8')
  console.log('已下载 vendor/' + name)
}

/* 2) 插件源码 + 预览页源文件 */
copyFileSync(clientSrc, join(dist, 'client.js'))
for (const name of ['index.html', 'harness.js', 'mock.js']) copyFileSync(join(source, name), join(dist, name))

/* 3) 后端修复验证页：构建时跑一遍后端全量测试，把结果写进静态页 */
const FIXES = [
  ['P0 图片读取', '/kb/vision 只能读教师工作区 / 资料目录 / 本机文件目录内的图片，越界 400 且不外传', 'test_knowledge_vision.py'],
  ['P1 会议批量共享', '批量提交会议纪要改为回读完整记录，submitted 不再恒为 0', 'test_meetings_publish.py'],
  ['P1 教师画像缓存', '中心画像加 60s 缓存；坏 JSON、JSON 数组不再变 500', 'test_center_profile_cache.py'],
  ['P1 班主任权限', '学科判定改用 SUBJECT_ROLES，班主任不再被 403', 'test_permissions_activity.py'],
  ['P1 死代码清理', '删除无调用方的作业预览预热与全局集合', 'test_center_profile_cache.py'],
  ['数值解析', 'target_score 等：0 不再被当默认值，非法值报 400', 'test_analysis_guards.py'],
  ['待办与审计', 'snooze 累计、GET 不写库、审计双写进事务、事件时间戳排序', 'test_workflow_policy.py、test_domain_guards.py'],
  ['作业图片上限', '3 MiB 超限照片在重复判定之前就返回 400', 'test_homework_publication.py'],
  ['门户进程泄漏', '本地学生门户进程退出时释放 8847 端口，测试不再互相干扰', 'test_homework_publication.py'],
  ['名册校验', '作业提交人必须在班级名册内（产品既有规则，测试已补建名册）', 'test_homework_grading.py、test_homework_desk.py']
]

function runBackendTests() {
  if (skipTests) return { ok: null, summary: '本次构建跳过（--skip-tests）', failed: [], raw: '' }
  if (!existsSync(python)) return { ok: null, summary: '未找到 services/workbench/.venv，未运行后端测试', failed: [], raw: '' }
  // 项目 addopts 已含 -q，这里不再加 -q（否则变成 -qq 会吞掉汇总行），改用 junit-xml 取准确计数
  const report = join(repo, 'tmp', '.pytest-report.xml')
  mkdirSync(dirname(report), { recursive: true })
  const res = spawnSync(python, ['-m', 'pytest', 'tests', '-p', 'no:warnings', '--tb=no', '--junit-xml=' + report], {
    cwd: workbench, timeout: 300000, maxBuffer: 64 * 1024 * 1024
  })
  const raw = (res.stdout ? res.stdout.toString('utf8') : '') + (res.stderr ? res.stderr.toString('utf8') : '')
  const parsed = readJunit(report)
  if (parsed) return { ...parsed, raw: raw.slice(-4000) }
  return { ok: null, summary: '未取到测试报告（pytest 未正常结束）', failed: [], raw: raw.slice(-4000) }
}

function readJunit(file) {
  if (!existsSync(file)) return null
  const xml = readFileSync(file, 'utf8')
  const suite = xml.match(/<testsuite\b[^>]*>/)
  if (!suite) return null
  const attr = (name) => {
    const found = suite[0].match(new RegExp(name + '="(\\d+)"'))
    return found ? Number(found[1]) : 0
  }
  const total = attr('tests')
  const failures = attr('failures')
  const errors = attr('errors')
  const skipped = attr('skipped')
  const failed = [...xml.matchAll(/<testcase\b[^>]*name="([^"]*)"[^>]*>\s*<(failure|error)/g)]
    .map((m) => m[1])
  const bad = failures + errors
  return {
    ok: bad === 0 && total > 0,
    summary: total + ' 条用例：' + (total - bad - skipped) + ' 通过' + (bad ? '，' + bad + ' 失败' : '，无失败') + (skipped ? '，' + skipped + ' 跳过' : ''),
    failed,
    raw: ''
  }
}

const result = runBackendTests()
const stamp = new Date().toISOString().replace('T', ' ').slice(0, 19)
const escape = (text) => String(text).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
const badge = result.ok === true
  ? '<span class="ok">全部通过</span>'
  : result.ok === false
    ? '<span class="bad">存在失败</span>'
    : '<span class="skip">未运行</span>'

const reportHtml = `<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>后端修复验证 · 教师工作台</title>
<style>
  body { margin: 0; padding: 28px 32px 60px; background: #f5f5f4; color: #18181b;
    font: 14px/1.7 "PingFang SC", "Microsoft YaHei", sans-serif; }
  .wrap { max-width: 1080px; margin: 0 auto; }
  h1 { font-size: 22px; margin: 0 0 4px; }
  .meta { color: #71717a; font-size: 12.5px; margin-bottom: 18px; }
  a { color: #18181b; }
  .banner { display: flex; align-items: center; gap: 14px; background: #fff; border: 1px solid #e4e4e7;
    border-radius: 16px; padding: 16px 18px; margin-bottom: 18px; }
  .banner b { font-size: 16px; }
  .ok { color: #16794a; background: #e8f5ee; border: 1px solid #bfe3d0; border-radius: 999px; padding: 3px 10px; font-size: 12.5px; }
  .bad { color: #b42318; background: #fdecea; border: 1px solid #f3c2bd; border-radius: 999px; padding: 3px 10px; font-size: 12.5px; }
  .skip { color: #71717a; background: #f4f4f5; border: 1px solid #e4e4e7; border-radius: 999px; padding: 3px 10px; font-size: 12.5px; }
  table { width: 100%; border-collapse: collapse; background: #fff; border: 1px solid #e4e4e7; border-radius: 14px; overflow: hidden; }
  th, td { text-align: left; padding: 11px 14px; border-bottom: 1px solid #eeeef0; vertical-align: top; font-size: 13px; }
  th { background: #fafafa; font-weight: 600; color: #52525b; font-size: 12px; letter-spacing: .04em; }
  tr:last-child td { border-bottom: 0; }
  code { font: 12.5px/1.5 ui-monospace, Consolas, monospace; background: #f4f4f5; border-radius: 5px; padding: 1px 5px; }
  pre { background: #1c1c1e; color: #e4e4e7; padding: 14px 16px; border-radius: 12px; overflow: auto; font-size: 12px; line-height: 1.6; }
  .note { color: #71717a; font-size: 12.5px; margin: 14px 0 0; }
</style></head><body><div class="wrap">
<h1>后端修复验证</h1>
<div class="meta">构建快照：${stamp} ｜ <a href="./index.html">← 回到界面预览</a></div>
<div class="banner"><b>${escape(result.summary || '未运行')}</b>${badge}</div>
${result.failed.length ? '<h3>失败用例</h3><pre>' + escape(result.failed.join('\n')) + '</pre>' : ''}
<h3>本轮修复点与对应测试</h3>
<table><thead><tr><th style="width:150px">修复类别</th><th>修复内容</th><th style="width:280px">对应测试文件</th></tr></thead><tbody>
${FIXES.map(([name, detail, tests]) => '<tr><td><b>' + escape(name) + '</b></td><td>' + escape(detail) + '</td><td><code>' + escape(tests) + '</code></td></tr>').join('')}
</tbody></table>
<p class="note">说明：本页是构建时跑一次后端测试留下的静态快照，dist 本身不连接后端；<code>--skip-tests</code> 构建会显示「未运行」。</p>
${result.raw ? '<h3>pytest 输出（尾部）</h3><pre>' + escape(result.raw) + '</pre>' : ''}
</div></body></html>`
writeFileSync(join(dist, 'backend-checks.html'), reportHtml, 'utf8')

console.log('dist 已构建：' + dist)
console.log('  界面预览：dist/index.html')
console.log('  后端验证：dist/backend-checks.html（' + (result.summary || '未运行') + '）')
