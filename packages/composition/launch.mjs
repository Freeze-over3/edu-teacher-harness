/**
 * 教师端 harness 启动器。
 *
 * 顺序：
 *   1. 选定 Harness home（默认仓库内 `.dsh-home`）；
 *   2. 取得教师令牌：`EDU_TOKEN`（自动化）→ `EDU_REMEMBER=1` 时复用令牌文件 → 交互式登录；
 *   3. 启动本机数据服务（services/workbench，127.0.0.1），把令牌与身份交给它缓存；
 *   4. 首次运行从 shipped `web` 模板派生 profile；
 *   5. 启动。产品组合来自已安装的 bundle；`EDU_DEV_PATCH=1` 时额外叠加同一份补丁。
 *
 * 登录是启动的前置条件：默认每次启动都要用学校账号登录，拿不到有效令牌就不会启动。
 * 登录走校内中心（EDU_CENTER_URL）；教师令牌不进页面、不进工具进程参数之外的地方。
 */
import { spawn, spawnSync } from 'node:child_process'
import http from 'node:http'
import { appendFileSync, existsSync, mkdirSync, readFileSync, renameSync, rmSync, statSync, writeFileSync } from 'node:fs'
import { basename, delimiter, dirname, isAbsolute, join, relative, resolve } from 'node:path'
import { once } from 'node:events'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
// 产品目录：harness home、教师工作区、本机数据都在 `<产品>/data` 下，
// 备份与卸载只面对一个目录；`EDU_DATA_DIR` 只给「装在别处」的场景留口子。
const productRoot = resolve(here, '..', '..')
const dataRoot = resolve(process.env.EDU_DATA_DIR || join(productRoot, 'data'))
const home = resolve(process.env.EDU_DSH_HOME || join(dataRoot, 'dsh-home'))
const profile = process.env.EDU_PROFILE || 'edu'
const devPatch = process.env.EDU_DEV_PATCH === '1'
const BUNDLE = '@edu-harness/bundle-education'
const patch = join(here, 'bundle', 'cordis.patch.yml')
// 产品技能目录（备课、作业讲评、班级育人、会议记录）：由 bundle 的 skill-filesystem 行
// 经 customSkillDirs 发现；这里用绝对路径交给它，教师机换目录也能跟上。
const skillsDir = join(here, 'skills')
const dshBin = join(here, 'node_modules', '@deepseek-ai', 'dsh', 'lib', 'bin.js')
const tokenFile = join(here, '.teacher-token')
const settingsFile = join(dataRoot, 'settings.json')
const centerUrl = (process.env.EDU_CENTER_URL || 'http://127.0.0.1:8800').replace(/\/+$/, '')
const localPort = Number(process.env.EDU_LOCAL_PORT || 8811)
const localUrl = `http://127.0.0.1:${localPort}`
const workbenchDir = resolve(productRoot, 'services', 'workbench')
const logsDir = join(dataRoot, 'logs')
const launcherLog = join(logsDir, 'launcher.log')
const LOG_LIMIT = 2 * 1024 * 1024
const bootedAt = Date.now()

function rotateLog(file) {
  try {
    if (!existsSync(file) || statSync(file).size < LOG_LIMIT) return
    for (let index = 2; index >= 1; index -= 1) {
      const previous = `${file}.${index}`
      if (existsSync(previous)) renameSync(previous, `${file}.${index + 1}`)
    }
    renameSync(file, `${file}.1`)
  } catch { /* 日志轮转失败不挡住启动 */ }
}

function log(event, detail = {}) {
  try {
    mkdirSync(logsDir, { recursive: true })
    rotateLog(launcherLog)
    const line = JSON.stringify({ at: new Date().toISOString(), ms: Date.now() - bootedAt, event, ...detail })
    appendFileSync(launcherLog, `${line}\n`, 'utf8')
  } catch { /* 日志目录不可写时只保留控制台输出 */ }
}

if (!existsSync(dshBin)) {
  console.error('未找到 DSH 运行时，请先在本目录执行 `npm install`。')
  process.exit(1)
}

// ---- 登录 ----

function readTokenFile() {
  try {
    return readFileSync(tokenFile, 'utf8').trim()
  } catch {
    return ''
  }
}

async function fetchMe(token) {
  if (!token) return null
  try {
    const response = await fetch(`${centerUrl}/api/auth/me`, { headers: { Authorization: `Bearer ${token}` }, signal: AbortSignal.timeout(8000) })
    if (!response.ok) return null
    return await response.json()
  } catch {
    return null
  }
}

async function tokenIsValid(token) {
  return (await fetchMe(token)) !== null
}

function ask(question) {
  return new Promise((resolveAnswer) => {
    process.stdout.write(question)
    process.stdin.resume()
    process.stdin.once('data', (chunk) => {
      process.stdin.pause()
      resolveAnswer(String(chunk).trim())
    })
  })
}

function askHidden(question) {
  return new Promise((resolveAnswer) => {
    process.stdout.write(question)
    const stdin = process.stdin
    stdin.resume()
    stdin.setRawMode?.(true)
    stdin.setEncoding('utf8')
    let value = ''
    const onData = (chunk) => {
      for (const ch of String(chunk)) {
        if (ch === '\r' || ch === '\n') {
          stdin.setRawMode?.(false)
          stdin.pause()
          stdin.removeListener('data', onData)
          process.stdout.write('\n')
          resolveAnswer(value)
          return
        }
        if (ch === '\u0003') process.exit(130)
        if (ch === '\u007f' || ch === '\b') value = value.slice(0, -1)
        else value += ch
      }
    }
    stdin.on('data', onData)
  })
}

async function signIn() {
  if (!process.stdin.isTTY) {
    console.error('没有可用的教师令牌，且当前不是交互终端。请设置 EDU_TOKEN 或先在终端里运行本命令。')
    process.exit(1)
  }
  console.log(`教师账号登录（${centerUrl}）`)
  for (let attempt = 1; attempt <= 3; attempt += 1) {
    const account = await ask('账号: ')
    const password = await askHidden('口令: ')
    let payload
    try {
      const response = await fetch(`${centerUrl}/api/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json; charset=utf-8' },
        body: JSON.stringify({ account, password, client: 'harness' }),
      })
      payload = await response.json().catch(() => ({}))
      if (!response.ok) {
        console.error(`登录失败：${payload?.error?.message || response.status}`)
        continue
      }
    } catch (error) {
      console.error(`无法连接校内中心：${error instanceof Error ? error.message : String(error)}`)
      process.exit(1)
    }
    return payload
  }
  console.error('连续登录失败，已退出。')
  process.exit(1)
}

const UI_PORT = Number(process.env.EDU_UI_PORT || 8812)
let uiServer = null
let workbench = null
let dshChild = null
let webUrl = ''
let loginError = ''

function loginPage(error = '') {
  const message = error ? `<p class="err">${error.replace(/[<>&]/g, (c) => ({ '<': '&lt;', '>': '&gt;', '&': '&amp;' }[c]))}</p>` : ''
  const clearLoginPrefs = process.env.EDU_LOGOUT === '1'
  return `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>meansfuture HARNESS · 登录</title>
<style>body{margin:0;font:15px/1.5 -apple-system,BlinkMacSystemFont,"SF Pro Text","PingFang SC","Microsoft YaHei",sans-serif;background:transparent;color:#111214;display:flex;align-items:center;justify-content:center;min-height:100vh;-webkit-font-smoothing:antialiased}
body::before{content:"";position:fixed;inset:0;border-radius:32px;background:linear-gradient(155deg,#f6f7f9 0%,#eaedf0 54%,#f2f4f6 100%);z-index:-1}
.card{background:linear-gradient(120deg,rgba(255,255,255,.52),rgba(255,255,255,.1) 46%,rgba(255,255,255,.34));border:1px solid rgba(255,255,255,.8);border-radius:32px;padding:34px 34px;width:340px;box-shadow:0 20px 48px -34px rgba(30,32,35,.26),inset 0 1px 0 rgba(255,255,255,.92),inset 0 -1px 0 rgba(255,255,255,.3);}
h1{font-size:26px;line-height:1.2;letter-spacing:-.03em;margin:0 0 4px;font-weight:700;display:flex;align-items:center;gap:6px}
h1 .tag{font-size:9px;letter-spacing:.08em;background:#D71019;color:#fff;padding:3px 5px;border-radius:32px}p.sub{margin:0 0 22px;color:rgba(60,60,67,.62);font-size:13px}
label{display:block;font-size:13px;font-weight:500;color:rgba(60,60,67,.62);margin:14px 0 6px}
input{width:100%;box-sizing:border-box;min-height:44px;padding:10px 13px;border:1px solid rgba(255,255,255,.8);border-radius:32px;background:rgba(255,255,255,.55);font:inherit;color:#111214;outline:none;transition:background .2s,box-shadow .2s}
input:focus{background:#fff;box-shadow:0 0 0 3.5px rgba(17,18,20,.08)}
button{margin-top:22px;width:100%;min-height:46px;padding:10px;border:0;border-radius:32px;background:#D71019;color:#fff;font:inherit;font-size:16px;font-weight:600;cursor:pointer;box-shadow:0 8px 20px rgba(0,0,0,.14);transition:transform .22s cubic-bezier(.22,1,.36,1),background .2s}
button:active{transform:scale(.97);background:#b80d15}
.prefs{display:flex;gap:16px;margin-top:14px;font-size:13px;color:rgba(60,60,67,.62)}.prefs label{display:flex;align-items:center;gap:6px;margin:0;font-size:13px;font-weight:400}.prefs input{width:auto;min-height:0;accent-color:#1a1a1a}
.err{color:#D71019;background:rgba(215,16,25,.08);border-radius:32px;padding:8px 10px;font-size:13px;margin:0 0 10px}
html.tauri body{padding-top:44px;box-sizing:border-box}
#ltb{display:none;position:fixed;top:0;left:0;right:0;height:44px;z-index:20;align-items:center;padding:0 4px 0 18px;box-sizing:border-box;background:transparent;border:0;font:13px -apple-system,BlinkMacSystemFont,"SF Pro Text","PingFang SC","Microsoft YaHei",sans-serif;color:#1c1c1e;user-select:none}
html.tauri #ltb{display:flex}
#ltb .b{display:flex;align-items:center;gap:6px;padding-right:8px}
#ltb .w{font-weight:700;letter-spacing:-.03em}
#ltb .g{font-size:7px;font-weight:800;letter-spacing:.06em;padding:2px 3px;border-radius:3px;background:#D71019;color:#fff}
#ltb .d{flex:1;height:100%}
#ltb button{width:46px;height:32px;border:0;border-radius:6px;background:transparent!important;box-shadow:none!important;color:inherit;display:grid;place-items:center;padding:0}
#ltb button:hover{background:rgba(118,118,128,.14)!important}
#ltb button[data-win=close]:hover{background:rgba(118,118,128,.14);color:inherit}</style></head>
<body><div id="ltb" data-tauri-drag-region><div class="b" data-tauri-drag-region><span class="w">meansfuture</span><span class="g">HARNESS</span></div><div class="d" data-tauri-drag-region></div><button type="button" data-win="minimize" aria-label="最小化"><svg width="12" height="12" viewBox="0 0 12 12"><path d="M2 6h8" stroke="currentColor" stroke-width="1.2"/></svg></button><button type="button" data-win="maximize" aria-label="最大化"><svg width="12" height="12" viewBox="0 0 12 12"><rect x="2" y="2" width="8" height="8" rx="1" fill="none" stroke="currentColor" stroke-width="1.1"/></svg></button><button type="button" data-win="close" aria-label="关闭"><svg width="12" height="12" viewBox="0 0 12 12"><path d="M2.5 2.5l7 7M9.5 2.5l-7 7" stroke="currentColor" stroke-width="1.2"/></svg></button></div><div class="card"><h1>meansfuture <span class="tag">HARNESS</span></h1><p class="sub">教师工作台 · 用学校账号登录</p>${message}
<form method="post" action="/login" id="login-form">
<label>账号</label><input name="account" autocomplete="username" required autofocus>
<label>口令</label><input name="password" type="password" autocomplete="current-password" required>
<div class="prefs"><label><input type="checkbox" id="remember"> 记住账号</label></div>
<button type="submit">登录</button></form></div>
<script>
(function(){
  var KEY='edu-login-prefs';
  if(location.search.indexOf('logout=1')>=0){try{localStorage.removeItem(KEY);}catch(e){}}
  if(${clearLoginPrefs ? 'true' : 'false'}){try{localStorage.removeItem(KEY);}catch(e){}}
  var form=document.getElementById('login-form');
  var account=form.account, remember=document.getElementById('remember');
  // 出于安全考虑不再把口令写入 localStorage，只记忆账号；不自动提交登录。
  function save(){ try{localStorage.setItem(KEY,JSON.stringify({account:account.value}));}catch(e){} }
  try{var saved=JSON.parse(localStorage.getItem(KEY)||'null'); if(saved&&saved.account){account.value=saved.account;}}catch(e){}
  form.addEventListener('submit',save);
  if(window.__TAURI__ && window.__TAURI__.window && window.__TAURI__.window.getCurrentWindow){
    document.documentElement.classList.add('tauri');
    var api=window.__TAURI__.window;
    var win=api.getCurrentWindow();
    document.getElementById('ltb').addEventListener('mousedown',function(ev){
      if(ev.button!==0 || ev.target.closest('button')) return;
      if(win && win.startDragging){ ev.preventDefault(); win.startDragging(); }
    });
    document.querySelectorAll('#ltb [data-win]').forEach(function(btn){
      btn.addEventListener('click',function(ev){
        ev.stopPropagation();
        var action=btn.getAttribute('data-win');
        var method=action==='maximize'?'toggleMaximize':action;
        if(win && typeof win[method]==='function'){ win[method](); }
      });
    });
    document.getElementById('ltb').addEventListener('dblclick',function(ev){
      if(ev.target.closest('button')) return;
      if(win && win.toggleMaximize) win.toggleMaximize();
    });
  }
})();
</script></body></html>`
}

function waitingPage() {
  return `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>meansfuture HARNESS · 启动中</title>
<style>body{margin:0;font:15px/1.6 -apple-system,BlinkMacSystemFont,"SF Pro Text","PingFang SC","Microsoft YaHei",sans-serif;background:transparent;color:#111214;display:flex;align-items:center;justify-content:center;min-height:100vh}
body::before{content:"";position:fixed;inset:0;border-radius:32px;background:linear-gradient(155deg,#f6f7f9 0%,#eaedf0 54%,#f2f4f6 100%);z-index:-1}
.card{background:linear-gradient(120deg,rgba(255,255,255,.52),rgba(255,255,255,.1) 46%,rgba(255,255,255,.34));border:1px solid rgba(255,255,255,.8);border-radius:32px;padding:34px 34px;width:320px;text-align:center;box-shadow:0 20px 48px -34px rgba(30,32,35,.26),inset 0 1px 0 rgba(255,255,255,.92),inset 0 -1px 0 rgba(255,255,255,.3);}
h1{font-size:22px;letter-spacing:-.02em;margin:0 0 6px}
html.tauri body{padding-top:44px;box-sizing:border-box}
#ltb{display:none;position:fixed;top:0;left:0;right:0;height:44px;z-index:20;align-items:center;padding:0 4px 0 18px;box-sizing:border-box;background:transparent;border:0;font:13px -apple-system,BlinkMacSystemFont,"SF Pro Text","PingFang SC","Microsoft YaHei",sans-serif;color:#111214;user-select:none}
html.tauri #ltb{display:flex}
#ltb .b{display:flex;align-items:center;gap:6px;padding-right:8px;font-weight:700;letter-spacing:-.03em}
#ltb .g{font-size:7px;font-weight:800;letter-spacing:.06em;padding:2px 3px;border-radius:3px;background:#D71019;color:#fff}
#ltb .d{flex:1;height:100%}
#ltb button{width:46px;height:32px;border:0;border-radius:6px;background:transparent!important;box-shadow:none!important;color:inherit;display:grid;place-items:center;padding:0}
#ltb button:hover{background:rgba(118,118,128,.14)!important}
#ltb button[data-win=close]:hover{background:rgba(118,118,128,.14);color:inherit}</style></head>
<body><div id="ltb" data-tauri-drag-region><div class="b" data-tauri-drag-region>meansfuture <span class="g">HARNESS</span></div><div class="d" data-tauri-drag-region></div><button type="button" data-win="minimize" aria-label="最小化"><svg width="12" height="12" viewBox="0 0 12 12"><path d="M2 6h8" stroke="currentColor" stroke-width="1.2"/></svg></button><button type="button" data-win="maximize" aria-label="最大化"><svg width="12" height="12" viewBox="0 0 12 12"><rect x="2" y="2" width="8" height="8" rx="1" fill="none" stroke="currentColor" stroke-width="1.1"/></svg></button><button type="button" data-win="close" aria-label="关闭"><svg width="12" height="12" viewBox="0 0 12 12"><path d="M2.5 2.5l7 7M9.5 2.5l-7 7" stroke="currentColor" stroke-width="1.2"/></svg></button></div><div class="card"><h1>meansfuture HARNESS</h1><p>正在启动工作台…</p><p id="hint" style="color:rgba(60,60,67,.62);font-size:13px">首次启动需要几秒</p></div>
<script>async function tick(){try{const r=await fetch('/status');const j=await r.json();if(j.loginRequired){location.replace('/login');return}if(j.url){location.replace(j.url);return}}catch(e){}setTimeout(tick,500)}tick();
if(window.__TAURI__ && window.__TAURI__.window && window.__TAURI__.window.getCurrentWindow){
  document.documentElement.classList.add('tauri');
  var win=window.__TAURI__.window.getCurrentWindow();
  document.getElementById('ltb').addEventListener('mousedown',function(ev){if(ev.button!==0||ev.target.closest('button'))return;if(win&&win.startDragging){ev.preventDefault();win.startDragging();}});
  document.querySelectorAll('#ltb [data-win]').forEach(function(btn){
    btn.addEventListener('click',function(ev){ev.stopPropagation();var a=btn.getAttribute('data-win');var m=a==='maximize'?'toggleMaximize':a;if(win&&win[m])win[m]();});
  });
  document.getElementById('ltb').addEventListener('dblclick',function(ev){if(ev.target.closest('button'))return;if(win&&win.toggleMaximize)win.toggleMaximize();});
}</script></body></html>`
}

async function centerLogin(account, password) {
  let response
  try {
    response = await fetch(`${centerUrl}/api/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ account, password, client: 'shell' }),
      signal: AbortSignal.timeout(15000),
    })
  } catch (error) {
    const reason = (error && error.cause && error.cause.code) || (error && error.message) || '网络错误'
    throw new Error(`校内中心不可达：${centerUrl}（${reason}）。请检查网络，或修改 start.cmd 里的 EDU_CENTER_URL。`)
  }
  const payload = await response.json().catch(() => ({}))
  if (!response.ok) {
    throw new Error(payload?.error?.message || `登录失败（${response.status}）`)
  }
  if (typeof payload.token !== 'string' || !payload.token.trim()) throw new Error('登录响应缺少有效令牌，请重新登录。')
  return payload
}

async function syncRuntimeSession(payload) {
  const response = await fetch(`${localUrl}/api/session`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ token: payload.token, expires_at: payload.expires_at || '',
      teacher: payload.teacher || {}, school: payload.school || {} }),
    signal: AbortSignal.timeout(4000),
  })
  const result = response.ok && await response.json()
  if (result?.ok !== true || result.valid !== true) throw new Error('本机服务未确认有效会话，请重新登录。')
}

// DSH 和 MCP 在启动时读取教师身份。新登录交给新的启动器，旧工作台退出后才开始新会话。
async function restartWithLogin(payload) {
  const child = spawn(process.execPath, [process.argv[1], ...process.argv.slice(2)], {
    detached: true, windowsHide: true, stdio: ['ignore', 'ignore', 'ignore', 'ipc'],
    env: { ...process.env, EDU_UI: '1', EDU_LOGIN_HANDOFF: '1', EDU_TOKEN: '', EDU_RESUME_CURRENT_SESSION: '0' },
  })
  await once(child, 'spawn')
  await new Promise((done, fail) => child.send(payload, (error) => error ? fail(error) : done()))
}

/** 浏览器内登录：起一个只监听 127.0.0.1 的页面，登录成功后才继续启动 DSH。 */
async function uiSignIn(resume = false) {
  let settle
  const result = new Promise((resolve) => {
    if (!resume) settle = resolve
  })
  let submitting = false
  const server = http.createServer(async (req, res) => {
    const route = new URL(req.url, 'http://127.0.0.1')
    if (req.method === 'GET' && ['/', '/login'].includes(route.pathname)) {
      const showForm = route.pathname === '/login' || route.searchParams.get('login') === '1' || route.searchParams.get('logout') === '1' || settle || loginError
      res.writeHead(200, { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store' })
      // A warm launcher may outlive the signed-in teacher session.
      let expired = false
      if (!showForm && webUrl && !submitting) {
        try {
          const response = await fetch(`${localUrl}/api/session`, { signal: AbortSignal.timeout(2500) })
          expired = response.ok && (await response.json()).valid === false
        } catch { /* Allow the workbench to offer a retry if the local service is unreachable. */ }
      }
      res.end(showForm || expired ? loginPage(loginError || (expired ? "教师登录已过期，请重新登录。" : "")) : waitingPage())
      return
    }
    if (req.method === 'GET' && req.url.startsWith('/status')) {
      res.writeHead(200, { 'content-type': 'application/json', 'cache-control': 'no-store' })
      res.end(JSON.stringify({ url: submitting ? '' : webUrl, loginRequired: Boolean(loginError) && !submitting }))
      return
    }
    if (req.method === 'POST' && req.url.startsWith('/logout')) {
      try { rmSync(tokenFile, { force: true }) } catch { /* token file is best-effort */ }
      const restart = new URL(req.url, 'http://127.0.0.1').searchParams.get('restart') !== '0'
      res.writeHead(204)
      res.end()
      setTimeout(() => {
        if (restart) relaunchAfterLogout()
        shutdown(0)
      }, 120)
      return
    }
    if (req.method === 'POST' && req.url === '/login') {
      if (submitting) {
        res.writeHead(409, { 'content-type': 'text/html; charset=utf-8' })
        res.end(loginPage('登录正在进行，请稍候。'))
        return
      }
      submitting = true
      const chunks = []
      try {
        for await (const chunk of req) chunks.push(chunk)
        const form = new URLSearchParams(Buffer.concat(chunks).toString('utf8'))
        const payload = await centerLogin(form.get('account') || '', form.get('password') || '')
        const restarting = !settle
        if (restarting) {
          await restartWithLogin(payload)
          res.once('finish', () => shutdown(0))
        } else {
          settle(payload)
          settle = null
          submitting = false
        }
        loginError = ''
        res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' })
        res.end(waitingPage())
      } catch (error) {
        submitting = false
        log('login.failed', { message: error instanceof Error ? error.message : String(error) })
        res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' })
        res.end(loginPage(String(error instanceof Error ? error.message : error)))
      }
      return
    }
    res.writeHead(404)
    res.end('not found')
  })
  await new Promise((resolve, reject) => {
    server.once('error', reject)
    server.listen(UI_PORT, '127.0.0.1', resolve)
  })
  uiServer = server
  console.log(`登录页：http://127.0.0.1:${UI_PORT}/`)
  return resume ? null : result
}

async function previousLogin() {
  try {
    const response = await fetch(`${localUrl}/api/session`, { signal: AbortSignal.timeout(1500) })
    if (response.ok) {
      if ((await response.json()).valid !== true) return { allowProvided: false }
      const identity = await fetch(`${localUrl}/api/whoami`, { signal: AbortSignal.timeout(1500) })
      if (identity.ok) return { allowProvided: true, teacherId: (await identity.json()).teacher?.id }
    }
  } catch { /* 维护重载会先关闭本机服务，下面只读上次的会话状态。 */ }

  const configured = process.env.EDU_LOCAL_DB_PATH || 'edu.db'
  const path = isAbsolute(configured) ? configured : join(dataRoot, 'local', basename(configured))
  if (!existsSync(path)) return { allowProvided: true }
  let db
  try {
    const { DatabaseSync } = await import('node:sqlite')
    db = new DatabaseSync(path, { readOnly: true })
    if (!db.prepare("SELECT 1 FROM sqlite_master WHERE type='table' AND name='local_meta'").get()) return { allowProvided: true }
    if (db.prepare("SELECT 1 FROM local_meta WHERE key='runtime_logout' AND value='1'").get()) return { allowProvided: false }
    const row = db.prepare(`SELECT json_extract(i.value,'$.id') AS teacherId
      FROM local_meta s, local_meta i WHERE s.key='session' AND i.key='identity'
      AND length(json_extract(s.value,'$.token')) > 0 AND (coalesce(json_extract(s.value,'$.expires_at'),'')=''
      OR julianday(json_extract(s.value,'$.expires_at')) > julianday('now'))`).get()
    return { allowProvided: true, teacherId: row?.teacherId }
  } catch {
    return { allowProvided: false }
  } finally { db?.close() }
}

async function resolveToken() {
  if (UI_MODE && process.env.EDU_LOGIN_HANDOFF === '1' && process.send) {
    delete process.env.EDU_LOGIN_HANDOFF
    const disconnected = once(process, 'disconnect')
    const [payload] = await once(process, 'message')
    await disconnected
    await uiSignIn(true)
    return { token: payload.token, payload }
  }
  const provided = process.env.EDU_TOKEN
  if (!UI_MODE && await tokenIsValid(provided)) return { token: provided, payload: null }

  if (UI_MODE && process.env.EDU_LOGOUT !== '1' && (provided || process.env.EDU_RESUME_CURRENT_SESSION === '1')) {
    delete process.env.EDU_RESUME_CURRENT_SESSION
    const previous = await previousLogin()
    if (previous.allowProvided && (provided || previous.teacherId)) {
      const candidate = provided || readTokenFile()
      const identity = await fetchMe(candidate)
      if (identity?.teacher?.id && (!previous.teacherId || String(identity.teacher.id) === String(previous.teacherId))) {
        await uiSignIn(true)
        return { token: candidate, payload: null, resumed: Boolean(previous.teacherId) }
      }
    }
  }

  // 默认每次启动都要登录；EDU_REMEMBER=1 时才复用上次的令牌文件（会话有效期 12 小时）。
  if (!UI_MODE && process.env.EDU_REMEMBER === '1') {
    const remembered = readTokenFile()
    if (await tokenIsValid(remembered)) return { token: remembered, payload: null }
  }

  const payload = UI_MODE ? await uiSignIn() : await signIn()
  log('login.ok', { mode: UI_MODE ? 'ui' : 'tty' })
  return { token: payload.token, payload }
}

const rawArgs = process.argv.slice(2)
// 诊断/展示类参数不需要登录：`--dump-config` 等在 CI 与本地核对组合时常用。
const diagnostic = rawArgs.some((arg) =>
  ['--dump-config', '--dump-config-schema', '--dump-default-config', '--help', '-h', '--version', '-V'].includes(arg),
)
const UI_MODE = !diagnostic && (rawArgs.includes('--ui') || process.env.EDU_UI === '1')
log('boot.start', { ui: UI_MODE, diagnostic })
log('python.ensure.start')
const servicePythonProbe = [
  'import fastapi, uvicorn, httpx, docx, pptx, fitz, pymupdf, openpyxl',
  'from PIL import Image',
  'try:',
  '    from qrcode import make',
  'except ImportError:',
  '    from cv2 import QRCodeEncoder_create',
].join('\n')
const pythonEnvPromise = diagnostic ? Promise.resolve({ python: '', scriptDir: '' }) : ensurePythonEnv()
const session = diagnostic ? { token: process.env.EDU_TOKEN || '', payload: null } : await resolveToken()
log('session.ready', { source: session.payload ? 'login' : 'token' })
const token = session.token

// ---- 产品目录 ----

function safeSegment(value) {
  const cleaned = String(value || '').replace(/[\\/:*?"<>|\s]+/g, '-').replace(/^-+|-+$/g, '')
  return cleaned || 'local'
}

function readWorkspaceSetting() {
  try {
    const parsed = JSON.parse(readFileSync(settingsFile, 'utf8'))
    return typeof parsed?.workspace_dir === 'string' ? parsed.workspace_dir : ''
  } catch {
    return ''
  }
}

const me = diagnostic ? null : (session.payload?.teacher?.id || session.payload?.teacher?.account ? session.payload : await fetchMe(token))
const teacherKey = safeSegment(me?.teacher?.account || me?.teacher?.id || 'local')
const customWorkspace = diagnostic ? '' : readWorkspaceSetting()
// 默认工作区在产品的数据目录里；设置页选了绝对路径时以设置为准（换机也跟随）。
const defaultWorkspace = join(dataRoot, 'workspaces', teacherKey)
let workspaceRoot = customWorkspace && isAbsolute(customWorkspace)
  ? resolve(customWorkspace)
  : defaultWorkspace

/**
 * 本机服务要 FastAPI/uvicorn/httpx，Office 技能要 python-docx/python-pptx。
 * 产品目录里准备一个 venv，一次装齐；准备不了就报清楚缺什么，不静默降级。
 * @returns {{ python: string, scriptDir: string }}
 */
function ensurePythonEnv() {
  const root = join(dataRoot, 'python')
  const isWindows = process.platform === 'win32'
  const scriptDir = join(root, isWindows ? 'Scripts' : 'bin')
  const python = join(scriptDir, isWindows ? 'python.exe' : 'python')
  if (process.env.EDU_NO_PYTHON === '1') return Promise.resolve({ python: '', scriptDir: '' })
  const packages = [
    'fastapi>=0.115',
    'uvicorn>=0.30',
    'httpx>=0.27',
    'tzdata>=2024.1',
    'python-docx>=1.1',
    'python-pptx>=0.6.23',
    'pymupdf>=1.24',
    'openpyxl>=3.1',
    'Pillow>=10.1',
    'qrcode[pil]>=7.4',
  ]
  const run = (command, args) => new Promise((resolve) => {
    const child = spawn(command, args, { stdio: 'ignore', windowsHide: true })
    child.once('error', () => resolve(-1))
    child.once('exit', (code) => resolve(code ?? -1))
  })
  return (async () => {
    if (!existsSync(python)) {
      const base = process.env.EDU_BASE_PYTHON || (isWindows ? 'python' : 'python3')
      if (await run(base, ['-m', 'venv', root]) !== 0) return { python: '', scriptDir: '' }
    }
    if (await run(python, ['-c', servicePythonProbe]) !== 0) {
      if (await run(python, ['-m', 'pip', 'install', '--disable-pip-version-check', '-q', ...packages]) !== 0) return { python: '', scriptDir: '' }
      if (await run(python, ['-c', servicePythonProbe]) !== 0) return { python: '', scriptDir: '' }
    }
    const ready = join(root, '.ready')
    if (!existsSync(ready)) {
      try { writeFileSync(ready, new Date().toISOString()) } catch { /* 下次仍会直接验证依赖 */ }
    }
    return { python, scriptDir }
  })()
}

/** 本机能跑服务的 Python：产品 venv 优先，其次系统 Python，按依赖是否导入成功判定。 */
function resolveServicePython() {
  const candidates = [process.env.EDU_LOCAL_PYTHON, pythonEnv.python, process.platform === 'win32' ? 'python' : 'python3']
  for (const candidate of candidates.filter(Boolean)) {
    if (candidate === pythonEnv.python) return candidate // ensurePythonEnv 已验证
    const probe = spawnSync(candidate, ['-c', servicePythonProbe], { stdio: 'ignore', windowsHide: true })
    if (probe.status === 0) return candidate
  }
  return ''
}

const pythonEnv = await pythonEnvPromise
log('python.ensure.done', { ms: Date.now() - bootedAt, available: Boolean(pythonEnv.python) })
if (!diagnostic && pythonEnv.python) console.log(`Python（本机服务与 Office）：${pythonEnv.python}`)

try {
  mkdirSync(home, { recursive: true })
} catch (error) {
  console.error(`无法创建 harness home：${error instanceof Error ? error.message : String(error)}`)
  process.exit(1)
}

try {
  mkdirSync(workspaceRoot, { recursive: true })
} catch (error) {
  // 设置跟着账号走：另一台机器上不一定存在同样的绝对路径。
  // 这时退回产品默认位置并告警，而不是让教师面对一次启动失败。
  if (workspaceRoot === defaultWorkspace) {
    console.error(`无法创建工作区：${error instanceof Error ? error.message : String(error)}`)
    process.exit(1)
  }
  console.warn(`工作区不可用（${workspaceRoot}）：${error instanceof Error ? error.message : String(error)}；改用产品默认位置。`)
  workspaceRoot = defaultWorkspace
  mkdirSync(workspaceRoot, { recursive: true })
}

if (!diagnostic) {
  console.log(`工作区：${workspaceRoot}`)
}

const env = {
  ...process.env,
  DSH_HOME: home,
  EDU_CENTER_URL: centerUrl,
  EDU_LOCAL_URL: localUrl,
  EDU_TOKEN: token,
  EDU_DATA_DIR: dataRoot,
  EDU_WORKSPACE_ROOT: workspaceRoot,
  EDU_DOCUMENTS_DIR: join(dataRoot, 'documents'),
  EDU_SKILLS_DIR: skillsDir,
  EDU_PROFILE: profile,
  EDU_PYTHON: pythonEnv.python,
  PATH: pythonEnv.scriptDir ? `${pythonEnv.scriptDir}${delimiter}${process.env.PATH || ''}` : process.env.PATH,
}

// ---- 本机服务 ----

async function probeLocal() {
  try {
    const response = await fetch(`${localUrl}/api/health`, { signal: AbortSignal.timeout(1200) })
    if (!response.ok) return null
    return await response.json()
  } catch {
    return null
  }
}

async function waitLocal(timeoutMs) {
  const deadline = Date.now() + timeoutMs
  while (Date.now() < deadline) {
    const health = await probeLocal()
    if (health?.ok) return health
    await new Promise((done) => setTimeout(done, 250))
  }
  return null
}

let reusedWorkbench = false

async function startWorkbench() {
  if (diagnostic) return
  const startedAt = Date.now()
  log('workbench.start')
  const existing = await probeLocal()
  if (existing?.ok) {
    if (!existing.workspace_root || relative(workspaceRoot, existing.workspace_root) !== '') {
      throw new Error('本机服务正在使用其他工作区。请关闭原工作台后重新登录。')
    }
    // 同一台电脑二次启动（例如新开一个窗口）复用已在跑的本机服务。
    reusedWorkbench = true
    console.log(`本机服务已在运行：${localUrl}`)
    log('workbench.reused', { ms: Date.now() - startedAt })
    return
  }
  const python = resolveServicePython()
  if (!python) {
    throw new Error(
      '本机 Python 依赖检查未通过。请在有网络的环境运行安装脚本补齐服务、Office、图像和二维码依赖，或设置 EDU_LOCAL_PYTHON 指向依赖完整的 Python。',
    )
  }
  workbench = spawn(
    python,
    ['-m', 'uvicorn', 'app.asgi:app', '--host', '127.0.0.1', '--port', String(localPort), '--log-level', 'warning'],
    { cwd: workbenchDir, env, stdio: ['ignore', 'inherit', 'inherit'] },
  )
  workbench.on('exit', (code) => {
    if (code && code !== 0) console.error(`本机服务已退出（${code}）；备课、知识库与下载将不可用。`)
    workbench = null
  })
  const health = await waitLocal(20_000)
  if (!health) {
    throw new Error(`本机服务未能启动（${localUrl}）。请检查 Python 服务后重新登录。`)
  }
  console.log(`本机服务：${localUrl}`)
  log('workbench.ready', { ms: Date.now() - startedAt })
}

try {
  await startWorkbench()
  if (!diagnostic && !session.resumed) {
    const syncStarted = Date.now()
    log('session.sync.start', { hasPayload: Boolean(session.payload) })
    await syncRuntimeSession({ ...me, token, expires_at: session.payload?.expires_at })
    if (session.payload) {
      try { writeFileSync(tokenFile, token, { mode: 0o600 }) } catch { /* 仅影响下次维护重载 */ }
    }
    log('session.sync.done', { ms: Date.now() - syncStarted })
    // 首次同步：拉能力配置、待读事件，并补报本机审计；失败不影响启动。
    // 不阻塞登录后的工作台启动，避免中心慢时让教师一直停在“正在启动”。
    void fetch(`${localUrl}/api/center/sync`, { method: 'POST', signal: AbortSignal.timeout(8000) }).catch(() => {})
  }
} catch (error) {
  if (!uiServer) throw error
  loginError = error instanceof Error ? error.message : '本机工作台未能启动，请重新登录。'
  console.warn(loginError)
  // 保留登录页供重试，禁止启动未同步身份的 DSH。
  await new Promise(() => {})
}

function run(args, options = {}) {
  const child = spawn(process.execPath, [dshBin, ...args], {
    env,
    stdio: ['inherit', 'pipe', 'pipe'],
    cwd: workspaceRoot,
    ...options,
  })
  // 把 DSH 的输出照常转发到终端，同时截取它打印的 Web 地址写进约定文件：
  // 桌面壳不解析 stdout，只读这个文件；两边的契约就是「文件里有一行 URL」。
  const urlFile = join(dataRoot, 'web-url.txt')
  let buffered = ''
  let urlLogged = false
  const capture = (chunk) => {
    const text = chunk.toString('utf8')
    try { appendFileSync(join(dataRoot, 'logs', 'dsh.log'), text) } catch { /* 落盘失败不影响启动 */ }
    buffered = (buffered + text).slice(-8000)
    const match = /dsh web:\s*(http:\/\/\S+)/.exec(buffered)
    if (match) {
      webUrl = match[1]
      if (!urlLogged) {
        urlLogged = true
        log('dsh.ready', { ms: Date.now() - bootedAt })
      }
      try {
        writeFileSync(urlFile, match[1] + '\n', 'utf8')
      } catch {
        // 写不了文件只影响桌面壳自动导航，命令行输出照常
      }
    }
  }
  child.stdout.on('data', (chunk) => {
    process.stdout.write(chunk)
    capture(chunk)
  })
  child.stderr.on('data', (chunk) => {
    process.stderr.write(chunk)
    capture(chunk)
  })
  return child
}

const profileManifest = join(home, 'profiles', profile, 'package.json')
if (!existsSync(profileManifest)) {
  // `--from-default-profile` 会先建立 profile，然后照常启动应用；追加 `--dump-config`
  // 让它打印完就退出，否则这一步会真的把服务跑起来并占住端口。
  console.log(`创建 profile「${profile}」（来源模板 web）…`)
  log('profile.create.start')
  const created = spawnSync(
    process.execPath,
    [dshBin, '--profile', profile, '--from-default-profile', 'web', '--dump-config'],
    { env, stdio: 'ignore', cwd: workspaceRoot },
  )
  if (created.status !== 0) {
    console.error('创建 profile 失败；请手动运行并查看错误输出。')
    process.exit(created.status ?? 1)
  }
  log('profile.create.done')
}
log('profile.ready')

const args = ['--profile', profile]
if (devPatch) {
  // 同一份补丁既经 bundle、又经 --patch 时会重复插入 mcp-education 行，
  // 所以 bundle 已在 profile 里时忽略开发覆盖层（改 bundle 文件本身即刻生效，无需重装）。
  let installed = false
  try {
    const manifest = JSON.parse(readFileSync(profileManifest, 'utf8'))
    installed = (manifest?.dsh?.profile?.bundles ?? []).includes(BUNDLE)
  } catch {
    installed = false
  }
  if (installed) {
    console.warn(`EDU_DEV_PATCH=1 已忽略：${BUNDLE} 已在 profile 中，直接改 bundle 的补丁文件即可。`)
  } else {
    args.push('--patch', patch)
  }
}
if (UI_MODE && !rawArgs.includes('--no-open')) args.push('--no-open')
args.push(...rawArgs.filter((arg) => arg !== '--ui'))

try { const stale = join(dataRoot, 'web-url.txt'); if (existsSync(stale)) rmSync(stale, { force: true }) } catch { /* 清不掉就覆盖写 */ }

log('dsh.start')
dshChild = run(args)

function relaunchAfterLogout() {
  try {
    // 登出后由独立的 node 延迟重启自身：不再经过 cmd/start.cmd，避免弹出命令行窗口；
    // 延迟 1.6 秒等旧进程释放 3280/8922 端口，再拉起登录页。
    const code = [
      "setTimeout(function () {",
      "  var cp = require('child_process');",
      "  cp.spawn(process.env.EDU_LAUNCH_NODE, JSON.parse(process.env.EDU_LAUNCH_ARGS), { detached: true, stdio: 'ignore', windowsHide: true, env: process.env });",
      "}, 1600);",
    ].join("\n")
    const helper = spawn(process.execPath, ['-e', code], {
      detached: true,
      stdio: 'ignore',
      windowsHide: true,
      env: {
        ...process.env,
        EDU_UI: '1',
        EDU_REMEMBER: '0',
        EDU_LOGOUT: '1',
        EDU_LAUNCH_NODE: process.execPath,
        EDU_LAUNCH_ARGS: JSON.stringify([process.argv[1], ...process.argv.slice(2)]),
      },
    })
    helper.unref()
  } catch { /* 重启失败时仍然结束当前会话 */ }
}

function shutdown(code) {
  log('shutdown', { code })
  if (uiServer) { try { uiServer.close() } catch { /* 已关闭 */ } }
  if (workbench && !reusedWorkbench) {
    try {
      if (process.platform === 'win32') {
        spawnSync('taskkill', ['/PID', String(workbench.pid), '/T', '/F'], { stdio: 'ignore', windowsHide: true })
      } else {
        workbench.kill()
      }
    } catch { /* 已经退出就不用再杀 */ }
  }
  if (dshChild && dshChild.exitCode === null) {
    try {
      if (process.platform === 'win32') {
        spawnSync('taskkill', ['/PID', String(dshChild.pid), '/T', '/F'], { stdio: 'ignore' })
      } else {
        dshChild.kill('SIGTERM')
      }
    } catch { /* DSH 可能已经退出 */ }
  }
  process.exit(code)
}

dshChild.on('exit', (code) => shutdown(code ?? 0))
process.on('SIGINT', () => shutdown(130))
process.on('SIGTERM', () => shutdown(143))
