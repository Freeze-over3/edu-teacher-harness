/** 登录页与启动页 HTML 生成（本地 8812 登录服务使用）。 */
import { readFileSync } from 'node:fs'
import { join } from 'node:path'

function esc(value) {
  return String(value == null ? '' : value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

function scriptJson(value) {
  return JSON.stringify(value).replace(/</g, String.fromCharCode(92) + 'u003c')
}

export function readStartupSplashConfig(home) {
  let saved = {}
  try {
    const parsed = JSON.parse(readFileSync(join(home, 'dsh-startup.json'), 'utf8'))
    if (parsed && typeof parsed === 'object') saved = parsed
  } catch (e) { /* 未保存过配置时按默认播放 */ }
  return Object.assign({}, saved, {
    enabled: true,
    mode: 'always',
    requireInteraction: false,
    speed: 1,
    accent: '#18181b',
    glitchA: '#18181b'
  })
}

const CRITICAL_CSS = 'html.dsu-lock,html.dsu-lock body{overflow:hidden!important}html.dsu-lock body{background-color:#000!important}#dsh-startup-root.dsu-boot{position:fixed;inset:0;z-index:2147483000;background:#000}'

const SHELL_CSS = [
  '@font-face{font-family:"MFDisplay";src:url("/dsh-startup/fonts/unbounded-latin-700.woff2") format("woff2");font-weight:700;font-style:normal;font-display:swap}',
  ':root{--lp-canvas:radial-gradient(ellipse at 20% 0%,rgba(255,255,255,.9),transparent 48%),linear-gradient(155deg,#dfe4e8 0%,#eef1f4 50%,#e6eaee 100%);--lp-surface:#ffffff;--lp-ink:#18181b;--lp-muted:#5b5d63;--lp-line:rgba(60,60,67,.12);--lp-line-strong:rgba(60,60,67,.18);--lp-shadow:0 22px 60px -34px rgba(30,32,35,.30),0 0 0 .5px rgba(60,60,67,.08)}',
  '*{box-sizing:border-box}',
  'html,body{height:100%}',
  'body{margin:0;font:15px/1.5 -apple-system,BlinkMacSystemFont,"SF Pro Text","PingFang SC","Microsoft YaHei",sans-serif;color:var(--lp-ink);background:var(--lp-canvas);-webkit-font-smoothing:antialiased;overflow:hidden}',
  '.lp-chrome{position:fixed;top:0;left:0;right:0;height:26px;z-index:20;display:flex;align-items:stretch;justify-content:flex-end;background:transparent;user-select:none}',
  '.lp-drag{flex:1;height:100%}',
  '.lp-win{display:none;align-items:stretch}',
  'html.tauri .lp-win{display:flex}',
  '.lp-win button{width:46px;height:26px;border:0;border-radius:32px;background:transparent;color:var(--lp-ink);display:grid;place-items:center;padding:0;cursor:default;transition:background .16s ease}',
  '.lp-win button:hover{background:rgba(118,118,128,.14)}',
  '.lp-win button[data-win=close]:hover{background:rgba(118,118,128,.14);color:var(--lp-ink)}',
  '.lp-board{position:fixed;inset:26px 8px 8px 8px;background:var(--lp-surface);border:1px solid var(--lp-line);border-radius:32px;box-shadow:var(--lp-shadow);display:flex;align-items:center;justify-content:center;padding:28px;overflow:hidden}',
  '.lp-gate{position:fixed;inset:0;z-index:10;background:var(--lp-canvas)}',
  '.lp-gate[hidden]{display:none}',
  '.lp-gate-inner{display:flex;flex-direction:column;align-items:center;gap:16px;width:280px;max-width:100%;text-align:center}',
  '.lp-gate-brand{font-family:"MFDisplay","Bahnschrift","Arial Narrow",sans-serif;font-size:22px;font-weight:700;letter-spacing:-.01em;display:flex;align-items:center;gap:8px;color:var(--lp-ink)}',
  '.lp-gate-brand .tag{font-size:9px;letter-spacing:.16em;background:#18181b;color:#fff;padding:4px 8px;border-radius:999px;font-weight:700}',
  '.lp-gate-hint{margin:0;font-size:13px;letter-spacing:.02em;color:var(--lp-muted)}',
  'body.lp-connecting .card{display:none}',
  '.lp-gate-line{position:relative;width:100%;height:2px;border-radius:999px;background:rgba(60,60,67,.12);overflow:hidden}',
  '.lp-gate-line::after{content:"";position:absolute;top:0;left:-40%;width:40%;height:100%;border-radius:999px;background:#18181b;animation:lp-gate-slide 1.25s ease-in-out infinite}',
  '@keyframes lp-gate-slide{0%{left:-40%}100%{left:100%}}',
  '@media (prefers-reduced-motion:reduce){.lp-gate-line::after{animation:none;left:0;width:100%;opacity:.4}}'
].join(String.fromCharCode(10))

const LOGIN_CSS = [
  '.card{position:relative;width:min(440px,100%);aspect-ratio:1280/860;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:10px;padding:16px 24px 18px;border-radius:32px;overflow:hidden;background:linear-gradient(180deg,#ffffff 0%,#fafbfc 100%);box-shadow:0 12px 28px -22px rgba(20,25,35,.34),0 2px 6px -3px rgba(20,25,35,.10),0 0 0 1px rgba(60,60,67,.10),inset 0 1px 0 rgba(255,255,255,.95)}',
  '.card.has-error{overflow:visible}',
  '.brand-lockup{display:flex;align-items:center;justify-content:center;gap:7px;flex-wrap:nowrap}',
  '.wordmark{font-family:"MFDisplay","Bahnschrift","Arial Narrow",sans-serif;font-weight:700;font-size:20px;line-height:1;letter-spacing:-.01em;color:#18181b;white-space:nowrap}',
  '.brand-lockup .tag{position:relative;top:-1px;display:inline-block;font-family:"MFDisplay","Bahnschrift","Arial Narrow",sans-serif;font-size:7px;letter-spacing:.14em;background:#18181b;color:#fff;padding:3px 6px;border-radius:999px;font-weight:700;line-height:1.1}',
  '.login-form{width:100%;max-width:310px;display:flex;flex-direction:column}',
  '.field{margin:0 0 10px}',
  '.field label{display:block;font-size:12px;line-height:1.3;font-weight:500;color:var(--lp-muted);margin:0 0 4px}',
  'input:not([type=checkbox]){width:100%;min-height:38px;padding:7px 14px;border:1px solid var(--lp-line-strong);border-radius:32px;background:#f5f6f8;font:inherit;font-size:14px;color:var(--lp-ink);outline:none;transition:background .2s,border-color .2s,box-shadow .2s}',
  'input:not([type=checkbox]):focus{background:#fff;border-color:rgba(24,24,27,.38);box-shadow:0 0 0 3.5px rgba(24,24,27,.08)}',
  '.pw-wrap{position:relative}',
  '.pw-wrap input{padding-right:42px}',
  '.pw-toggle{position:absolute;right:3px;top:50%;transform:translateY(-50%);width:30px;height:30px;border:0;border-radius:50%;background:transparent;color:var(--lp-muted);display:grid;place-items:center;padding:0;cursor:pointer;transition:background .16s,color .16s}',
  '.pw-toggle svg{width:16px;height:16px}',
  '.pw-toggle:hover{background:rgba(118,118,128,.14);color:var(--lp-ink)}',
  '.pw-toggle:focus-visible{outline:2px solid rgba(24,24,27,.35);outline-offset:1px}',
  '.pw-toggle .eye-off{display:none}',
  '.pw-toggle[aria-pressed=true] .eye-open{display:none}',
  '.pw-toggle[aria-pressed=true] .eye-off{display:block}',
  '.err{color:#9b2f2f;background:rgba(155,47,47,.07);border:1px solid rgba(155,47,47,.14);border-radius:12px;padding:7px 10px;font-size:12px;line-height:1.45;margin:0 0 10px}',
  '.err[hidden]{display:none}',
  '.prefs{display:flex;gap:16px;margin-top:1px;font-size:12px;color:var(--lp-muted)}',
  '.prefs label{display:flex;align-items:center;gap:6px;margin:0;font-size:12px;line-height:1.4;font-weight:400;cursor:pointer}',
  '.prefs input{width:auto;min-height:0;accent-color:#18181b;margin:0}',
  'button.submit{margin-top:12px;width:100%;min-height:40px;padding:8px 14px;border:0;border-radius:32px;background:#18181b;color:#fff;font:inherit;font-size:14px;font-weight:600;cursor:pointer;box-shadow:0 10px 20px -14px rgba(0,0,0,.5);transition:transform .22s cubic-bezier(.22,1,.36,1),background .2s}',
  'button.submit:hover{background:#000}',
  'button.submit:active{transform:scale(.97);background:#000}',
  'button.submit:disabled{opacity:.55;cursor:default;transform:none}',
  '@media (max-width:520px){.card{width:100%;padding:16px}.wordmark{font-size:18px}}'
].join(String.fromCharCode(10))

function chromeHtml() {
  return '<div class="lp-chrome" id="ltb" data-tauri-drag-region>' +
    '<div class="lp-drag" data-tauri-drag-region></div>' +
    '<div class="lp-win">' +
    '<button type="button" data-win="minimize" aria-label="最小化"><svg width="12" height="12" viewBox="0 0 12 12"><path d="M2 6h8" stroke="currentColor" stroke-width="1.2"/></svg></button>' +
    '<button type="button" data-win="maximize" aria-label="最大化"><svg width="12" height="12" viewBox="0 0 12 12"><rect x="2" y="2" width="8" height="8" rx="1" fill="none" stroke="currentColor" stroke-width="1.1"/></svg></button>' +
    '<button type="button" data-win="close" aria-label="关闭"><svg width="12" height="12" viewBox="0 0 12 12"><path d="M2.5 2.5l7 7M9.5 2.5l-7 7" stroke="currentColor" stroke-width="1.2"/></svg></button>' +
    '</div></div>'
}

function gateHtml(hidden) {
  return '<div class="lp-gate" id="lp-gate"' + (hidden ? ' hidden' : '') + '>' +
    '<div class="lp-board"><div class="lp-gate-inner">' +
    '<div class="lp-gate-brand">meansfuture <span class="tag">HARNESS</span></div>' +
    '<div class="lp-gate-line"></div>' +
    '<p class="lp-gate-hint">正在连接中…</p>' +
    '</div></div></div>'
}

function clientScript(mode, clearPrefs) {
  return `
(function(){
  var MODE = '${mode}';
  var KEY = 'edu-login-prefs';
  var state = { ready:false, url:'', done:false, navigating:false, failed:false };
  var polling = false;
  var pollTimer = 0;
  var busy = false;
  var awaitingLogin = false;
  var gate = document.getElementById('lp-gate');
  var errBox = document.getElementById('login-error');
  var form = document.getElementById('login-form');
  var submitBtn = form ? form.querySelector('button[type=submit]') : null;
  var account = form ? form.account : null;
  var password = form ? form.password : null;
  var remember = document.getElementById('remember');
  var pwToggle = document.getElementById('pw-toggle');

  function showError(text) {
    if (!errBox) return;
    var card = document.querySelector('.card');
    if (text) { errBox.textContent = text; errBox.hidden = false; if (card) card.classList.add('has-error'); }
    else { errBox.textContent = ''; errBox.hidden = true; if (card) card.classList.remove('has-error'); }
  }
  function showGate(on) { if (gate) gate.hidden = !on; }
  function removeSplashRoot() {
    try {
      var r = document.getElementById('dsh-startup-root');
      if (r && r.parentNode) r.parentNode.removeChild(r);
    } catch (e) {}
  }
  function disarmLock() {
    try {
      document.documentElement.classList.remove('dsu-lock');
      document.documentElement.style.overflow = '';
      if (document.body) document.body.style.overflow = '';
    } catch (e) {}
  }
  function failLogin(message) {
    if (state.navigating || state.failed) return;
    state.failed = true;
    awaitingLogin = false;
    polling = false;
    if (pollTimer) { clearTimeout(pollTimer); pollTimer = 0; }
    try {
      var cur = window.__DSH_STARTUP_API__;
      if (cur && typeof cur.dispose === 'function') cur.dispose();
    } catch (e) {}
    removeSplashRoot();
    disarmLock();
    showGate(false);
    if (document.body) document.body.classList.remove('lp-connecting');
    busy = false;
    if (submitBtn) submitBtn.disabled = false;
    showError(message || '登录失败，请重试。');
    if (password) { try { password.focus(); } catch (e) {} }
  }
  function entryUrl() {
    try {
      var u = new URL(state.url, location.href);
      u.hash = 'edu_splash=played';
      return u.toString();
    } catch (e) { return state.url; }
  }
  function navigate() {
    if (state.navigating || !state.done || !state.ready || !state.url) return;
    state.navigating = true;
    polling = false;
    if (pollTimer) { clearTimeout(pollTimer); pollTimer = 0; }
    location.replace(entryUrl());
  }
  window.__DSH_STARTUP_HOLD__ = function(){ return !state.ready; };
  window.__DSH_STARTUP_ON_DISMISS__ = function(){ if (!state.ready) showGate(true); };

  function poll() {
    if (!polling) return;
    fetch('/status', { cache: 'no-store' }).then(function(res){
      if (!res.ok) throw new Error('status');
      return res.json();
    }).then(function(info){
      if (!polling) return;
      if (info && info.loginRequired && !state.navigating && !awaitingLogin) {
        if (MODE === 'boot') { location.replace('/login'); return; }
        failLogin(info.error || '本机工作台未能启动，请重新登录。');
        return;
      }
      if (info && info.url && !state.url && !awaitingLogin) {
        state.url = info.url;
        state.ready = true;
        if (MODE === 'boot') showGate(false);
        try {
          var cur = window.__DSH_STARTUP_API__;
          if (cur && typeof cur.release === 'function') cur.release();
        } catch (e) {}
        navigate();
      }
      schedulePoll();
    }).catch(function(){
      if (polling) schedulePoll();
    });
  }
  function schedulePoll() {
    if (!polling) return;
    pollTimer = setTimeout(poll, 420);
  }
  function startPolling() {
    if (polling) return;
    polling = true;
    poll();
  }
  function onDone() {
    state.done = true;
    if (!state.ready) showGate(true);
    navigate();
  }
  window.addEventListener('dsh-startup:done', onDone);

  if (window.__TAURI__ && window.__TAURI__.window && window.__TAURI__.window.getCurrentWindow) {
    document.documentElement.classList.add('tauri');
    var win = window.__TAURI__.window.getCurrentWindow();
    var bar = document.getElementById('ltb');
    if (bar) {
      bar.addEventListener('mousedown', function(ev){
        if (ev.button !== 0 || ev.target.closest('button')) return;
        if (win && win.startDragging) { ev.preventDefault(); win.startDragging(); }
      });
      bar.addEventListener('dblclick', function(ev){
        if (ev.target.closest('button')) return;
        if (win && win.toggleMaximize) win.toggleMaximize();
      });
      bar.querySelectorAll('[data-win]').forEach(function(btn){
        btn.addEventListener('click', function(ev){
          ev.stopPropagation();
          var action = btn.getAttribute('data-win');
          var method = action === 'maximize' ? 'toggleMaximize' : action;
          if (win && typeof win[method] === 'function') win[method]();
        });
      });
    }
  }

  if (MODE === 'boot') {
    startPolling();
    setTimeout(function(){
      if (state.navigating || window.__DSH_STARTUP_RUNNING__ === true) return;
      removeSplashRoot();
      disarmLock();
      state.done = true;
      showGate(true);
      navigate();
    }, 1600);
    return;
  }

  var clearPrefs = ${clearPrefs ? 'true' : 'false'};
  function readPrefs() {
    try { return JSON.parse(localStorage.getItem(KEY) || 'null'); } catch (e) { return null; }
  }
  function writePrefs(value) {
    try { localStorage.setItem(KEY, JSON.stringify(value)); } catch (e) {}
  }
  var saved = readPrefs();
  if (location.search.indexOf('logout=1') >= 0 || clearPrefs) {
    // 退出登录只清除口令，保留账号，下次打开不自动填写口令。
    saved = saved && saved.account ? { account: saved.account } : null;
    if (saved) writePrefs(saved);
    else { try { localStorage.removeItem(KEY); } catch (e) {} }
  }
  if (saved && saved.account && account) account.value = saved.account;
  if (saved && saved.remember && saved.password && password) {
    password.value = saved.password;
    if (remember) remember.checked = true;
  }
  if (pwToggle && password) {
    pwToggle.addEventListener('click', function(){
      var show = password.type === 'password';
      password.type = show ? 'text' : 'password';
      pwToggle.setAttribute('aria-pressed', show ? 'true' : 'false');
      pwToggle.setAttribute('aria-label', show ? '隐藏口令' : '显示口令');
      try { password.focus({ preventScroll: true }); } catch (e) { try { password.focus(); } catch (e2) {} }
    });
  }

  function startSplash() {
    state.ready = false;
    state.url = '';
    state.done = false;
    state.failed = false;
    state.navigating = false;
    showGate(false);
    if (MODE === 'login' && document.body) document.body.classList.add('lp-connecting');
    var cur = window.__DSH_STARTUP_API__;
    if (cur && typeof cur.replay === 'function') {
      try { cur.replay(); return; } catch (e) {}
    }
    state.done = true;
    showGate(true);
  }

  if (form) {
    form.addEventListener('submit', function(ev){
      ev.preventDefault();
      if (busy || state.navigating) return;
      if (!form.reportValidity()) return;
      busy = true;
      awaitingLogin = true;
      showError('');
      if (submitBtn) submitBtn.disabled = true;
      startSplash();
      var body = new URLSearchParams();
      body.set('account', account ? account.value : '');
      body.set('password', password ? password.value : '');
      fetch('/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8', 'Accept': 'application/json' },
        body: body.toString()
      }).then(function(res){
        return res.json().catch(function(){ return { ok:false, error:'登录服务响应异常，请重试。' }; });
      }).then(function(result){
        awaitingLogin = false;
        if (!result || result.ok !== true) {
          failLogin((result && result.error) || '登录失败，请重试。');
          return;
        }
        var nextPrefs = { account: account ? account.value : '' };
        if (remember && remember.checked) {
          nextPrefs.password = password ? password.value : '';
          nextPrefs.remember = true;
        }
        writePrefs(nextPrefs);
        startPolling();
      }).catch(function(){
        awaitingLogin = false;
        failLogin('无法连接本机登录服务，请重新提交。');
      });
    });
  }
})();
`
}

export function loginPageHtml(options) {
  const error = String((options && options.error) || '')
  const clearPrefs = Boolean(options && options.clearLoginPrefs)
  const config = (options && options.config) || {}
  const errHtml = '<p class="err" id="login-error"' + (error ? '' : ' hidden') + '>' + esc(error) + '</p>'
  return `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>meansfuture HARNESS · 登录</title>
<link rel="stylesheet" href="/dsh-startup/splash.css">
<style id="dsh-startup-critical">${CRITICAL_CSS}</style>
<style>${SHELL_CSS}
${LOGIN_CSS}</style></head>
<body>
${chromeHtml()}
<div class="lp-board"><section class="card">
<div class="brand-lockup"><span class="wordmark">meansfuture</span><span class="tag">HARNESS</span></div>
<form method="post" action="/login" id="login-form" class="login-form">
${errHtml}
<div class="field"><label for="login-account">账号</label><input id="login-account" name="account" type="text" autocomplete="username" required autofocus></div>
<div class="field"><label for="login-password">口令</label><div class="pw-wrap"><input id="login-password" name="password" type="password" autocomplete="current-password" required><button type="button" class="pw-toggle" id="pw-toggle" aria-label="显示口令" aria-pressed="false"><svg class="eye-open" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7S1 12 1 12z"/><circle cx="12" cy="12" r="3"/></svg><svg class="eye-off" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M17.94 17.94A10.07 10.07 0 0 1 12 19c-7 0-11-7-11-7a18.45 18.45 0 0 1 5.06-5.94"/><path d="M9.9 4.24A9.12 9.12 0 0 1 12 5c7 0 11 7 11 7a18.5 18.5 0 0 1-2.16 3.19"/><path d="M1 1l22 22"/><path d="M14.12 14.12a3 3 0 1 1-4.24-4.24"/></svg></button></div></div>
<div class="prefs"><label><input type="checkbox" id="remember"> 记住账号</label></div>
<button type="submit" class="submit">登录</button></form>
</section></div>
${gateHtml(true)}
<script>window.__DSH_STARTUP_SKIP__=true;window.__DSH_STARTUP__=${scriptJson(config)};</script>
<script src="/dsh-startup/splash.js"></script>
<script>${clientScript('login', clearPrefs)}</script>
</body></html>`
}

export function startupPageHtml(options) {
  const config = (options && options.config) || {}
  return `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>meansfuture HARNESS</title>
<link rel="stylesheet" href="/dsh-startup/splash.css">
<style id="dsh-startup-critical">${CRITICAL_CSS}</style>
<style>${SHELL_CSS}</style></head>
<body>
${chromeHtml()}
${gateHtml(false)}
<div id="dsh-startup-root" class="dsu-root dsu-boot"></div>
<script>window.__DSH_STARTUP__=${scriptJson(config)};</script>
<script>${clientScript('boot', false)}</script>
<script src="/dsh-startup/splash.js"></script>
</body></html>`
}
