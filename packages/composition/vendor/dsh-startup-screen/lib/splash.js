/* ============================================================================
 * dsh-startup-screen — 启动动画运行时（浏览器端，零依赖）
 * ----------------------------------------------------------------------------
 * 由 Host 半侧注入到 index.html，在 React 应用挂载之前接管首屏：
 *
 *   第一幕  黑幕 + DeepSeek 鲸鱼标识／"深度求索"／"DEEPSEEK"（字距收紧 + 扫光）
 *   过场    过曝洗白（黑 → 灰 → 暖白底板），对应参考片的硬切洗白
 *   第二幕  暖白"技术档案"底板：左上品牌块左→右擦出、右下 POWERED BY、进度条
 *   序列    需要访问许可 → 身份资料确认 → 接收访问需求 → 读取完毕 → 验证通过
 *           → 欢迎 <身份名称> 访问；每步中文大字 + 英文等宽字幕 + 底部长句日志
 *   交互    第 1、2 步等待用户确认（按钮 / Enter / 空格 / 点击），可跳过
 *   终幕    WELCOME TO / [DEEPSEEK HARNESS] / 鲸鱼标识，青红色散故障后揭幕
 *
 * 配置来自 window.__DSH_STARTUP__（Host 侧注入），也可用
 * window.__DSH_STARTUP_API__.replay() 重播。
 * ========================================================================== */
(function () {
  'use strict'

  if (window.__DSH_STARTUP_LOADED__) return
  window.__DSH_STARTUP_LOADED__ = true

  var ROOT_ID = 'dsh-startup-root'

  /* ── DeepSeek 官方鲸鱼标识（取自 DSH 自带 favicon.svg 的路径数据）──────── */
  var WHALE_PATH =
    'M48.8354 10.0479C48.3232 9.79199 48.1025 10.2798 47.8032 10.5278C47.7007 10.6079 ' +
    '47.6143 10.7119 47.5273 10.8076C46.7793 11.624 45.9048 12.1597 44.7622 12.0957C43.0923 ' +
    '12 41.666 12.5356 40.4058 13.8398C40.1377 12.2319 39.2476 11.272 37.8926 10.6558C37.1836 ' +
    '10.3359 36.4668 10.0156 35.9702 9.31982C35.6235 8.82373 35.5293 8.27197 35.356 ' +
    '7.72754C35.2456 7.3999 35.1353 7.06396 34.7651 7.00781C34.3633 6.94385 34.2056 7.2876 ' +
    '34.0479 7.57568C33.418 8.75195 33.1733 10.0479 33.1973 11.3599C33.2524 14.312 34.4736 ' +
    '16.6641 36.8999 18.3359C37.1758 18.5278 37.2466 18.7197 37.1597 19C36.9946 19.5757 ' +
    '36.7974 20.1357 36.624 20.7119C36.5137 21.0801 36.3486 21.1597 35.9624 21C34.6309 ' +
    '20.4321 33.481 19.5918 32.4644 18.5757C30.7393 16.8721 29.1792 14.9917 27.2334 ' +
    '13.52C26.7764 13.1758 26.3193 12.856 25.8467 12.5518C23.8618 10.584 26.1069 8.96777 ' +
    '26.627 8.77588C27.1704 8.57568 26.8159 7.8877 25.0591 7.896C23.3022 7.90381 21.6953 ' +
    '8.50391 19.647 9.30371C19.3477 9.42383 19.0322 9.51172 18.7095 9.58398C16.8501 9.22363 ' +
    '14.9199 9.14355 12.9033 9.37598C9.10596 9.80762 6.07275 11.6396 3.84326 14.7681C1.16455 ' +
    '18.5278 0.53418 22.7998 1.30664 27.2559C2.11768 31.9521 4.46582 35.8398 8.07373 ' +
    '38.8799C11.8159 42.0322 16.1255 43.5762 21.041 43.2803C24.0269 43.104 27.3516 42.6963 ' +
    '31.1016 39.4561C32.0469 39.936 33.0396 40.1279 34.686 40.272C35.9546 40.3921 37.1758 ' +
    '40.208 38.1211 40.0078C39.6021 39.688 39.4995 38.2881 38.9639 38.0322C34.623 35.9678 ' +
    '35.5762 36.8081 34.71 36.1279C36.9155 33.4639 40.2402 30.6958 41.54 21.728C41.6426 ' +
    '21.0161 41.5557 20.5679 41.54 19.9917C41.5322 19.6396 41.6108 19.5039 42.0049 ' +
    '19.4639C43.0923 19.3359 44.1479 19.0317 45.1167 18.4878C47.9292 16.9199 49.064 14.3438 ' +
    '49.3315 11.2559C49.3711 10.7837 49.3237 10.2959 48.8354 10.0479ZM24.3262 ' +
    '37.8398C20.1196 34.4639 18.0791 33.3521 17.2358 33.3999C16.4482 33.4482 16.5898 ' +
    '34.3682 16.7632 34.9678C16.9443 35.5601 17.1812 35.9683 17.5117 36.4878C17.7402 ' +
    '36.832 17.8979 37.3442 17.2832 37.728C15.9282 38.584 13.5728 37.4399 13.4624 ' +
    '37.3838C10.7207 35.7358 8.42822 33.5601 6.81348 30.584C5.25342 27.7197 4.34766 ' +
    '24.6479 4.19775 21.3677C4.1582 20.5757 4.38672 20.2959 5.15869 20.1519C6.17529 ' +
    '19.96 7.22314 19.9199 8.23926 20.0718C12.5327 20.7119 16.1885 22.6719 19.2529 ' +
    '25.7759C21.002 27.5439 22.3252 29.6558 23.6885 31.7202C25.1377 33.9121 26.6978 36 ' +
    '28.6831 37.7119C29.3843 38.312 29.9434 38.7681 30.479 39.104C28.8643 39.2881 26.1699 ' +
    '39.3281 24.3262 37.8398ZM26.3433 24.6001C26.3433 24.248 26.6191 23.9678 26.9658 ' +
    '23.9678C27.0444 23.9678 27.1152 23.9839 27.1782 24.0078C27.2651 24.04 27.3438 ' +
    '24.0879 27.4067 24.1602C27.5171 24.272 27.5801 24.4321 27.5801 24.6001C27.5801 ' +
    '24.9521 27.3042 25.2319 26.9575 25.2319C26.6108 25.2319 26.3433 24.9521 26.3433 ' +
    '24.6001ZM32.6064 27.8799C32.2046 28.0479 31.8027 28.1919 31.4165 28.208C30.8179 ' +
    '28.2397 30.1641 27.9922 29.8096 27.688C29.2583 27.2158 28.8643 26.9521 28.6987 ' +
    '26.1279C28.6279 25.7759 28.6675 25.2319 28.7305 24.9199C28.8721 24.248 28.7144 ' +
    '23.8159 28.2495 23.4238C27.8716 23.104 27.3911 23.0161 26.8633 23.0161C26.666 ' +
    '23.0161 26.4849 22.9277 26.3511 22.856C26.1304 22.7441 25.9492 22.4639 26.1226 ' +
    '22.1201C26.1777 22.0078 26.4458 21.7358 26.5088 21.688C27.2256 21.272 28.0527 ' +
    '21.4077 28.8169 21.7197C29.5259 22.0161 30.0615 22.5601 30.834 23.3281C31.6216 ' +
    '24.2559 31.7632 24.5117 32.2124 25.208C32.5669 25.752 32.8901 26.312 33.1104 ' +
    '26.9521C33.2446 27.3521 33.0713 27.6802 32.6064 27.8799Z'

  /* ── 默认配置（与 Host 侧 lib/index.js 的 DEFAULTS 保持一致）──────────── */
  var DEFAULTS = {
    enabled: true,
    mode: 'session',            // always | session | daily
    theme: 'light',             // light | dark
    speed: 1,
    requireInteraction: false,   // 第 1、2 步等待用户确认
    allowSkip: true,
    sound: false,                // 界面音效（WebAudio 合成，无音频文件）
    soundVolume: 0.5,
    voice: false,                // 女声播报
    voiceLang: 'en',            // en | zh | both
    voiceName: '',              // '' = 自动挑女声（见 FEMALE_HINTS）
    voiceRate: 0.88,            // 电影旁白档：比朗读慢，字与字之间才有重量
    voicePitch: 0.85,           // 压低音调，深沉的 AI 女声
    voiceVolume: 0.9,
    voiceCue: true,             // 念台词前的一声轻提示
    sfx: 'synth',               // audio=真素材（用户音频里抠的音效）/ synth=现场合成
    voiceSource: 'tts',       // asset=优先用真声素材 / tts=全部 TTS 合成
    voiceLead: 240,             // 提示音之后留一小段空白再开口
    identity: '教师',    // ← 设置页可改的"身份名称"
    identityId: 'TEACHER',
    accessLevel: '3',
    brand1: 'MEANSFUTURE',
    brand2: 'TEACHING WORKBENCH',
    brand3a: 'HARNESS',
    brand3b: 'EDU',
    orgZh: '明思未来',
    orgEn: 'MEANSFUTURE',
    orgSub: 'TEACHING WORKBENCH',
    welcomeBox: 'MEANSFUTURE HARNESS',
    footer: 'MEANSFUTURE EDUCATION',
    accent: '#18181b',
    glitchA: '#18181b',
    glitchB: '#BCBBBF'
  }

  /* ── 序列脚本：中文主字 + 英文等宽字幕 + 底部日志 ───────────────────────
     `say` 是专门给语音播报用的自然语句（照着参考片里女声念状态行的节奏，
     正好卡在各自文字出现的时间点上）。 */
  /* ── 序列脚本 ──────────────────────────────────────────────────────────
     文字与真声素材一一对应（来自你给的音频）：
       line-1.mp3 = V1 需要访问许可
       line-2.mp3 = V2 身份资料确认
       line-3.mp3 = V4 接收访问需求
       line-4.mp3 = V5 开始读取权限
       line-5.mp3 = V6 读取完毕 · 核验通过
     V3 是用户名字独白，按你的要求不用。
     `say` 是素材拿不到时的 TTS 兜底文本；`audio` 是素材文件名（不含扩展名）。 */
  var STEPS = [
    {
      zh: '正在进入教师工作台',
      en: 'STARTING TEACHING WORKBENCH',
      say: 'Starting teaching workbench.',
      audio: 'line-1',
      log: '正在加载教师工作台…',
      logEn: 'INITIALIZING WORKBENCH',
      badge: 'START',
      action: 'auto',
      btnZh: '继续',
      btnEn: 'CONTINUE',
      hold: 700,
      progress: 0.34
    },
    {
      zh: '载入班级资料',
      en: 'LOADING CLASS ROSTER',
      say: 'Loading class roster.',
      audio: 'line-2',
      log: '载入班级、学生与课表…',
      logEn: 'LOADING CLASSES AND SCHEDULES',
      badge: 'ROSTER',
      action: 'auto',
      btnZh: '继续',
      btnEn: 'CONTINUE',
      hold: 700,
      progress: 0.5
    },
    {
      zh: '同步课程与资源',
      en: 'SYNCING LESSONS AND RESOURCES',
      say: 'Syncing lessons and resources.',
      audio: 'line-3',
      log: '同步课程、教案与教学资源…',
      logEn: 'SYNCING LESSONS AND MATERIALS',
      badge: 'SYNC',
      action: 'auto',
      hold: 1000,
      progress: 0.66,
      assembleLogo: true
    },
    {
      zh: '准备工作区',
      en: 'PREPARING WORKSPACE',
      say: 'Preparing workspace.',
      audio: 'line-4',
      log: '准备备课、作业与班级育人工作区…',
      logEn: 'PREPARING WORKSPACES',
      badge: 'WORKSPACE',
      action: 'auto',
      hold: 1000,
      progress: 0.8,
      hex: true
    },
    {
      zh: '准备工作已完成',
      en: 'WORKBENCH READY',
      say: 'Workbench ready.',
      audio: 'line-5',
      log: '班级、课程与资源已就绪',
      logEn: 'ALL SET',
      badge: 'READY',
      action: 'auto',
      hold: 1200,
      progress: 0.93,
      reticle: true
    }
  ]

    function cfg() {
    var raw = (window.__DSH_STARTUP__ && typeof window.__DSH_STARTUP__ === 'object')
      ? window.__DSH_STARTUP__
      : {}
    var out = {}
    for (var k in DEFAULTS) if (Object.prototype.hasOwnProperty.call(DEFAULTS, k)) out[k] = DEFAULTS[k]
    for (var k2 in raw) {
      if (Object.prototype.hasOwnProperty.call(raw, k2) && raw[k2] !== undefined && raw[k2] !== null) {
        out[k2] = raw[k2]
      }
    }
    out.speed = Math.min(3, Math.max(0.35, Number(out.speed) || 1))
    out.identity = String(out.identity || DEFAULTS.identity).slice(0, 48)
    /* 代号取身份名称里的字母数字；纯中文名字取不到时退回 OPERATOR */
    out.identityId = String(out.identityId || out.identity).toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 12)
    if (!out.identityId) out.identityId = 'OPERATOR'
    return out
  }

  var C = cfg()

  /* ── 桌面端标题栏同步（Windows · Windows Controls Overlay）─────────────────
     DeepSeek Harness Desktop 在 Windows 上用 titleBarOverlay 画最小化/最大化/关闭，
     底色跟随应用主题。于是启动动画播放时右上角会留一块与应用主题同色的方块：
     第一幕纯黑时是一条亮带，暖白底板阶段三个深色图标压在浅色块上，色差刺眼。
     这里把 preload 用来测色的隐藏探针改成完全透明，逼它发出
     setTitleBarOverlay({ color: rgba(0,0,0,0), symbolColor: rgba(0,0,0,0) })：
     overlay 与按钮图标一起消失，启动界面直接透上来，任何一幕都天然无缝。
     这正是桌面端欢迎窗自己的写法（titleBarOverlay.color 就是 '#00000000'）。
     探针的 var() 由最近一层声明解析，只改 <html> 上的 token 会被主题层遮蔽，
     所以主路径直改探针自身的内联样式，token 一并改当作双保险。
     揭幕 / 跳过 / 自举失败 / 9 秒兜底一律还原；浏览器与 macOS 下整段空转。
     任何一步失败都静默降级 —— 标题栏保持原样，动画绝不受影响。 */
  var chromeSync = (function () {
    var CLEAR = 'rgba(0, 0, 0, 0)'
    var VARS = ['--dsw-specific-sidebar-fill', '--dsw-alias-label-primary']
    var MAX_HOLD_MS = 60000          /* 硬上限：万一动画卡住，别把按钮永久藏住 */
    var rootEl = document.documentElement
    var state = { applied: false, probe: null, settledHits: 0 }
    var savedVars = {}
    var retryTimers = []
    var keepAlive = null
    var holdTimer = null

    function isDesktopWin() {
      try {
        var nav = (typeof window !== 'undefined' && window.navigator) ||
          (typeof navigator !== 'undefined' ? navigator : null)
        if (!nav || !/Win/.test(nav.userAgent || '')) return false
        /* 判据不只认协议字符串：桌面端还会在文档上打 data-windows-titlebar 标记，
           任一个命中即认为是 Windows 桌面端，避免协议改名后整段静默失效 */
        var loc = (typeof window !== 'undefined' && window.location) ||
          (typeof location !== 'undefined' ? location : null)
        if (loc && loc.protocol === 'dsh-app:') return true
        var de = document.documentElement
        return !!(de && de.hasAttribute && de.hasAttribute('data-windows-titlebar'))
      } catch (e) { return false }
    }

    /* preload 的探针是 span，内联 background-color 的声明值里带这个 token 名 */
    function findProbe() {
      try {
        if (!document.querySelector) return null
        var el = document.querySelector('span[style*="dsw-specific-sidebar-fill"]')
        if (el) return el
        /* 兜底：某些实现不把内联样式暴露给属性选择器 */
        if (!document.querySelectorAll) return null
        var spans = document.querySelectorAll('span')
        for (var i = 0; i < spans.length; i++) {
          var s = spans[i]
          if (!s.style || typeof s.style.getPropertyValue !== 'function') continue
          var bg = s.style.getPropertyValue('background-color')
          if (bg && bg.indexOf('--dsw-specific-sidebar-fill') !== -1) return s
        }
      } catch (e) { /* 兜底不再抛 */ }
      return null
    }

    /* preload 观察 head 的 childList 与 body 的 style；两条一起打，任一条生效即可 */
    function poke() {
      try {
        if (document.head) {
          var st = document.createElement('style')
          st.setAttribute('data-dsu-chrome-poke', '1')
          st.textContent = '/*dsu-poke*/'
          document.head.appendChild(st)
          if (st.parentNode) st.parentNode.removeChild(st)
        }
      } catch (e) { /* 兜底不再抛 */ }
      try {
        if (document.body && document.body.style) {
          document.body.style.setProperty('--dsu-chrome-poke', String(Date.now() % 1000000))
          document.body.style.removeProperty('--dsu-chrome-poke')
        }
      } catch (e) { /* 兜底不再抛 */ }
    }

    /** 探针是否已经真的透明了；拿不到计算样式就当作「未确认」，继续补打。 */
    function settled() {
      try {
        var p = state.probe
        if (!p || p.isConnected === false) return false
        if (typeof getComputedStyle !== 'function') return false
        return getComputedStyle(p).backgroundColor === CLEAR
      } catch (e) { return false }
    }

    function apply() {
      try {
        /* 探针可能被应用重挂（主题切换 / 热重载）：缓存节点一旦脱离文档就重找，
           否则会对着死节点空打，标题栏在动画中途突然回到主题色 */
        var probe = state.probe
        if (!probe || probe.isConnected === false) probe = state.probe = findProbe()
        if (probe) {
          probe.style.setProperty('background-color', CLEAR)
          probe.style.setProperty('color', CLEAR)
        }
        if (rootEl) for (var j = 0; j < VARS.length; j++) rootEl.style.setProperty(VARS[j], CLEAR)
        poke()
      } catch (e) { /* 兜底不再抛 */ }
    }

    function stopTimers() {
      for (var r = 0; r < retryTimers.length; r++) clearTimeout(retryTimers[r])
      retryTimers = []
      if (keepAlive) { clearInterval(keepAlive); keepAlive = null }
      if (holdTimer) { clearTimeout(holdTimer); holdTimer = null }
    }

    function hide() {
      if (!isDesktopWin()) return
      try {
        if (!state.applied) {
          state.applied = true
          state.settledHits = 0
          for (var i = 0; i < VARS.length; i++) savedVars[VARS[i]] = rootEl.style.getPropertyValue(VARS[i])
          state.probe = findProbe()
          /* 万一动画卡住不揭幕，到点强制还原，绝不把三个按钮永久藏住 */
          holdTimer = setTimeout(show, MAX_HOLD_MS)
        }
        apply()
        /* defer 注入路径下 splash.js 可能早于 preload 装探针：补打几次 */
        for (var r = 0; r < retryTimers.length; r++) clearTimeout(retryTimers[r])
        retryTimers = []
        var delays = [140, 520, 1400]
        for (var d = 0; d < delays.length; d++) retryTimers.push(setTimeout(apply, delays[d]))
        /* 自愈：应用挂载过程中若它自己重发（主题就绪）也拉回透明；
           已经连续两次确认透明就收手，别一直空打 IPC */
        if (!keepAlive) {
          keepAlive = setInterval(function () {
            if (!state.applied) return
            if (settled()) {
              if (++state.settledHits >= 2) { clearInterval(keepAlive); keepAlive = null }
              return
            }
            state.settledHits = 0
            apply()
          }, 600)
        }
      } catch (e) { /* 兜底不再抛 */ }
    }

    function show() {
      if (!state.applied) return
      state.applied = false
      try {
        stopTimers()
        var probe = state.probe
        if (probe) {
          probe.style.removeProperty('background-color')
          probe.style.removeProperty('color')
        }
        if (rootEl) {
          for (var k = 0; k < VARS.length; k++) {
            if (savedVars[VARS[k]]) rootEl.style.setProperty(VARS[k], savedVars[VARS[k]])
            else rootEl.style.removeProperty(VARS[k])
          }
        }
        poke()
        state.probe = null
        state.settledHits = 0
      } catch (e) { /* 兜底不再抛 */ }
    }

    /* 双保险：无论从哪条路退出（揭幕 / 跳过 / 自举失败 / 9 秒兜底），
       #dsh-startup-root 一被移除就还原标题栏 */
    var observerInstalled = false
    function installObserver() {
      if (observerInstalled) return
      observerInstalled = true
      try {
        if (typeof MutationObserver !== 'function' || !document.body) return
        var mo = new MutationObserver(function (muts) {
          for (var m = 0; m < muts.length; m++) {
            var nodes = muts[m].removedNodes
            for (var n = 0; nodes && n < nodes.length; n++) {
              if (nodes[n] && nodes[n].nodeType === 1 && nodes[n].id === ROOT_ID) { show(); return }
            }
          }
        })
        mo.observe(document.body, { childList: true })
      } catch (e) { /* 兜底不再抛 */ }
    }
    if (document.body) installObserver()
    else if (document.addEventListener) document.addEventListener('DOMContentLoaded', installObserver)

    return { hide: hide, show: show, isDesktopWin: isDesktopWin }
  })()

  /* 排查 / 冒烟测试用的把手：只读开关，不改变插件行为 */
  try { window.__DSH_STARTUP_CHROME__ = chromeSync } catch (e) { /* noop */ }

  /* 代际号：replay 会重新挂一份脚本，旧脚本的时间线必须立刻失效 */
  var GEN = (window.__DSH_STARTUP_GEN__ = (window.__DSH_STARTUP_GEN__ || 0) + 1)
  function stale() { return window.__DSH_STARTUP_GEN__ !== GEN }
  function noop() {}

  /* 停滞看门狗：任意一幕卡住（音频不 resolve / 音频设备切换 / 音频上下文被挂起）都要放行。
     每推进一幕重新上弦；等用户操作时 disarm，不把正在犹豫的人踢出去。 */
  var STALL_MS = 15000
  var stallTimer = null
  function disarmStall() {
    if (stallTimer) { clearTimeout(stallTimer); stallTimer = null }
  }
  function armStall() {
    disarmStall()
    stallTimer = setTimeout(function () {
      if (finished || stale()) return
      window.__DSH_STARTUP_STALLED__ = true
      try { console.warn('[dsh-startup-screen] 时间线停滞超过 ' + STALL_MS + 'ms，强制揭幕') } catch (e) { /* noop */ }
      finish()
    }, STALL_MS)
  }

  /** 拆掉当前实例：停时间线、清定时器、停语音、解滚动锁、摘根节点。replay 前必须先调它。 */
  function dispose() {
    finished = true
    holdResolve = null
    try { window.__DSH_STARTUP_HELD__ = false } catch (e) { /* noop */ }
    disarmStall()
    try { restoreAppBackdrop() } catch (e) { /* noop */ }
    endStartupExposure()
    try { releaseAll() } catch (e) { /* noop */ }
    try { stopHex() } catch (e) { /* noop */ }
    if (clockTimer) { clearInterval(clockTimer); clockTimer = null }
    try { voice.stop() } catch (e) { /* noop */ }
    try {
      document.documentElement.classList.remove('dsu-lock')
      document.documentElement.style.overflow = ''
      if (document.body) document.body.style.overflow = ''
    } catch (e) { /* noop */ }
    try {
      var r = document.getElementById(ROOT_ID)
      if (r && r.parentNode) r.parentNode.removeChild(r)
    } catch (e) { /* noop */ }
    /* 把"这一轮的状态"也清干净：新实例要重新置位 RUNNING，
       否则它自己的 9 秒兜底会因为 RUNNING 还是 true 而永远不生效 */
    try {
      window.__DSH_STARTUP_RUNNING__ = false
      window.__DSH_STARTUP_FINISHED__ = false
    } catch (e) { /* noop */ }
  }

  /** 重播：先拆旧实例（它整条 run() 链和定时器都还活着），再把运行时脚本重新挂一次。 */
  function injectSelf() {
    var prev = window.__DSH_STARTUP_API__
    if (prev && typeof prev.dispose === 'function' && prev.dispose !== noop) {
      try { prev.dispose() } catch (e) { /* 旧实例拆不干净也不能挡住重播 */ }
    }
    window.__DSH_STARTUP_LOADED__ = false
    var old = document.getElementById(ROOT_ID)
    if (old && old.parentNode) old.parentNode.removeChild(old)
    window.__DSH_STARTUP_SKIP__ = false

    /* 先把之前注入过的运行时脚本摘掉：同一个 src 反复挂会留下多条执行上下文，
       某些浏览器还会因为"同一 URL 已执行过"而直接跳过 —— 重播就静默失效了 */
    try {
      var stale = document.querySelectorAll('script[data-dsh-startup-runtime]')
      for (var i = 0; i < stale.length; i++) {
        if (stale[i] && stale[i].parentNode) stale[i].parentNode.removeChild(stale[i])
      }
    } catch (e) { /* noop */ }

    var s = document.createElement('script')
    try { s.setAttribute('data-dsh-startup-runtime', '1') } catch (e) { /* noop */ }
    /* 正式运行时由 Host 路由提供（加时间戳绕开缓存）；
       离线预览页会把相对路径写进 __DSH_STARTUP_SCRIPT_URL__，file:// 下不加查询串。 */
    if (window.__DSH_STARTUP_SCRIPT_URL__) {
      s.src = window.__DSH_STARTUP_SCRIPT_URL__
    } else {
      s.src = '/dsh-startup/splash.js?t=' + Date.now()
    }
    document.head.appendChild(s)
    return s
  }

  /* Host 侧的首屏兜底脚本已经判定"这次不播"（未启用 / 本会话已播 / 今日已播）：
     这里不再建 DOM，但仍然暴露 API，方便设置页按需重播。 */
  if (window.__DSH_STARTUP_SKIP__ === true) {
    window.__DSH_STARTUP_API__ = {
      replay: injectSelf,
      skip: function () {},
      finish: function () {},
      release: function () {},
      dispose: noop,
      config: C
    }
    return
  }

  /* 最后一道保险：脚本连 run() 都没进去（404 / 语法错 / 被拦）时，9 秒后无条件放行。
     判的是「有没有开始跑」而不是类名 —— `dsu-boot` 在 run() 之前就被摘掉了，
     按类名判等于永不生效（这正是旧实现漏掉的那类卡死）。 */
  setTimeout(function () {
    try {
      if (window.__DSH_STARTUP_RUNNING__ === true) return
      var r = document.getElementById(ROOT_ID)
      if (r && r.parentNode) r.parentNode.removeChild(r)
      document.documentElement.classList.remove('dsu-lock')
      if (document.body) document.body.style.overflow = ''
      window.__DSH_STARTUP_FAILED__ = true
    } catch (e) { /* 兜底本身不许再抛 */ }
  }, 9000)

  /* ── 小工具 ───────────────────────────────────────────────────────────── */
  function el(tag, cls, text) {
    var n = document.createElement(tag)
    if (cls) n.className = cls
    if (text != null) n.textContent = text
    return n
  }

  var TEACHER_LOGO_WHITE = "data:image/png;base64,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"
  var TEACHER_LOGO_DARK = "data:image/png;base64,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"

  function svgWhale(cls) {
    var img = document.createElement('img')
    img.setAttribute('alt', '')
    img.setAttribute('aria-hidden', 'true')
    if (cls) img.setAttribute('class', cls)
    img.src = cls === 'dsu-whale' ? TEACHER_LOGO_WHITE : TEACHER_LOGO_DARK
    return img
  }

  /** 逐字渐显：比逐字截断更稳（居中排版不会因为字宽变化而抖动） */
  function typeIn(host, text, stagger) {
    host.textContent = ''
    var frag = document.createDocumentFragment()
    var n = 0
    for (var i = 0; i < text.length; i++) {
      var ch = text.charAt(i)
      if (ch === ' ') {
        frag.appendChild(document.createTextNode('\u00a0'))
        continue
      }
      var s = el('span', 'dsu-ch', ch)
      s.style.transitionDelay = Math.round(n * stagger) + 'ms'
      frag.appendChild(s)
      n++
    }
    host.appendChild(frag)
  }

  function setIn(node, on, cls) {
    if (!node) return
    node.classList.toggle(cls || 'dsu-in', !!on)
  }

  /* ── DOM 搭建 ─────────────────────────────────────────────────────────── */
  var root = document.getElementById(ROOT_ID)
  if (!root) {
    root = el('div')
    root.id = ROOT_ID
    root.className = 'dsu-root'
    document.body.appendChild(root)
  }
  root.classList.toggle('dsu-dark', C.theme === 'dark')
  beginStartupExposure()
  var backdropOn = false
  root.style.setProperty('--dsu-speed', String(C.speed))
  root.style.setProperty('--dsu-accent', C.accent)
  root.style.setProperty('--dsu-glitch-a', C.glitchA)
  root.style.setProperty('--dsu-glitch-b', C.glitchB)

  /* 液态玻璃：只让「背景层」（底板 / 黑幕）半透明 + 磨砂，
     文字、线条、鲸鱼标识、读数这些主体素材保持实心 —— 所以稿面还在，只是透出了背后的界面。 */
  var blurredNodes = []
  /** 是否第三方浮层：约定标记 data-dsh-overlay，或 fixed 且层级低于启动界面。 */
  function isForeignOverlay(node) {
    try {
      if (node.hasAttribute && node.hasAttribute('data-dsh-overlay')) return true
      var cs = window.getComputedStyle(node)
      if (cs && cs.position === 'fixed') {
        var z = parseInt(cs.zIndex, 10)
        if (!isNaN(z) && z < 2147483000) return true
      }
    } catch (e) { /* noop */ }
    return false
  }

  /** 兜底：backdrop-filter 不可用时，直接模糊应用本体（除自己的根节点与第三方浮层）。 */
  function blurAppBackdrop(px) {
    try {
      if (!document.body || !document.body.children) return
      for (var i = 0; i < document.body.children.length; i++) {
        var node = document.body.children[i]
        if (!node || !node.style || node.id === ROOT_ID) continue
        /* 启动界面只处理应用本体：第三方浮层（鲸鱼挂件、播报条等）不糊、也不改写它的 filter，
           否则 !important 自保与 inline 覆盖会互相打架，状态不可预测。 */
        if (isForeignOverlay(node)) continue
        blurredNodes.push({ node: node, filter: node.style.filter || '' })
        node.style.transition = 'filter 420ms ease'
        node.style.filter = px > 0 ? 'blur(' + px + 'px)' : ''
      }
    } catch (e) { /* 兜底不抛 */ }
  }
  /* 启动期对外契约：
     1) body[data-dsh-startup-running] —— 第三方只需一条 CSS 就能自己隐身；
     2) window.dshwRegisterMask(root) —— 浮层管理器据此把启动界面算进「当前最高可见层」。
     两者都在实例创建时登记、收尾时撤销，幂等且不抛。 */
  var unregisterMask = null
  function beginStartupExposure() {
    try {
      if (document.body) document.body.setAttribute('data-dsh-startup-running', '')
    } catch (e) { /* noop */ }
    try {
      if (typeof window.dshwRegisterMask === 'function' && !unregisterMask) {
        unregisterMask = window.dshwRegisterMask(root)
      }
    } catch (e) { unregisterMask = null }
  }
  function endStartupExposure() {
    try {
      if (document.body) document.body.removeAttribute('data-dsh-startup-running')
    } catch (e) { /* noop */ }
    try {
      if (typeof unregisterMask === 'function') unregisterMask()
    } catch (e) { /* noop */ }
    unregisterMask = null
  }

  function restoreAppBackdrop() {
    for (var i = 0; i < blurredNodes.length; i++) {
      var it = blurredNodes[i]
      try {
        it.node.style.filter = it.filter
        it.node.style.transition = ''
      } catch (e) { /* noop */ }
    }
    blurredNodes.length = 0
  }

  if (C.glass) {
    var gAlpha = clamp01(C.glassOpacity, 0.15, 0.95)
    var gBlur = clamp01(C.glassBlur, 0, 60)
    var gSat = clamp01(C.glassSaturate, 100, 200)
    root.classList.add('dsu-glass')
    root.style.setProperty('--dsu-glass-alpha', String(gAlpha))
    root.style.setProperty('--dsu-glass-blur', gBlur + 'px')
    root.style.setProperty('--dsu-glass-sat', gSat + '%')
    /* 这里刻意不置 transparent：DSH 0.2.1 起启动期 body 被强制白底，
       一上来透明就会在首帧露出白色，看起来就是「闪一下」。
       等底板铺满（下方 plate opacity=1 之后）再放开。 */
    /* 背景模糊：独立一层，专门糊「玻璃背后的东西」，和玻璃自身的磨砂是两个参数 */
    backdropOn = true
    var backdropBlur = clamp01(C.glassBackdropBlur, 0, 80)
    root.style.setProperty('--dsu-backdrop-blur', backdropBlur + 'px')
    /* 直接模糊应用本体：backdrop-filter 在跨层级/跨堆叠上下文时会被静默忽略
       （实测表现是「底板透明了但背后不糊」），所以背景模糊不再依赖它 ——
       给 body 里除自己以外的根节点加 filter，效果确定、可在 finish/dispose 还原。 */
    /* 上限 60：再高就只剩一片纯色，看不出「背景变糊」而像「背景没了」 */
    if (backdropBlur > 0) blurAppBackdrop(Math.min(60, backdropBlur))
  } else {
    root.classList.remove('dsu-glass')
  }

  var ui = {}
  var clockTimer = null
  var html =
    '<div class="dsu-plate"></div>' +
    '<div class="dsu-vignette"></div>' +
    '<div class="dsu-watermark"></div>' +
    '<div class="dsu-grain"></div>' +
    '<div class="dsu-black">' +
      '<div class="dsu-black-inner"></div>' +
      '<div class="dsu-sweep"></div>' +
    '</div>' +
    '<div class="dsu-wash"></div>' +
    '<header class="dsu-brand">' +
      '<div class="dsu-brand-1"></div><div class="dsu-brand-2"></div>' +
      '<div class="dsu-brand-3"><b></b><span></span></div>' +
    '</header>' +
    '<div class="dsu-stepcount">[ 00 / 06 ] INIT</div>' +
    '<div class="dsu-center">' +
      '<div class="dsu-status"><span class="dsu-status-zh"></span><i class="dsu-caret"></i></div>' +
      '<div class="dsu-sub-en"></div>' +
      '<div class="dsu-rule"></div>' +
      '<div class="dsu-logo"></div>' +
      '<div class="dsu-dots" hidden></div>' +
    '</div>' +
    '<div class="dsu-idline"></div>' +
    '<div class="dsu-reticle"></div>' +
    '<div class="dsu-hex"></div>' +
    '<div class="dsu-welcome">' +
      '<div class="dsu-w1">WELCOME TO</div>' +
      '<div class="dsu-w2"></div>' +
      '<div class="dsu-w3"></div>' +
      '<div class="dsu-w4"></div>' +
    '</div>' +
    '<div class="dsu-action">' +
      '<div class="dsu-card" hidden></div>' +
      '<button class="dsu-btn" type="button">' +
        '<span class="dsu-btn-zh"></span><span class="dsu-btn-en"></span>' +
      '</button>' +
      '<div class="dsu-hint"></div>' +
    '</div>' +
    '<div class="dsu-frame">' +
      '<i class="dsu-corner dsu-c-tl"></i><i class="dsu-corner dsu-c-tr"></i>' +
      '<i class="dsu-corner dsu-c-bl"></i><i class="dsu-corner dsu-c-br"></i>' +
      '<div class="dsu-scanline"></div>' +
    '</div>' +
    '<div class="dsu-slats"></div>' +
    '<div class="dsu-voice"><i></i><i></i><i></i><i></i><i></i></div>' +
    '<div class="dsu-meta"><span class="dsu-meta-1"></span><span class="dsu-meta-2"></span></div>' +
    '<div class="dsu-skip">SKIP ▸</div>' +
    '<footer class="dsu-foot"><span></span><i></i></footer>' +
    '<div class="dsu-subtitle">' +
      '<span class="dsu-sub-zh"></span><span class="dsu-sub-en2"></span>' +
    '</div>' +
    '<div class="dsu-progress"><i></i></div>' +
    '<div class="dsu-bloom"></div>' +
    '<div class="dsu-streak"></div>' +
    '<div class="dsu-flash"></div>'

  root.innerHTML = html

  /* 背景层：只在液态玻璃开启时插入，专门做「背景模糊」——
     它自己透明、只带 backdrop-filter，所以和底板/黑幕的磨砂互不影响。 */
  if (backdropOn) {
    var backdropEl = el('div', 'dsu-backdrop')
    root.insertBefore(backdropEl, root.firstChild)
  }

  function q(sel) { return root.querySelector(sel) }
  ui.plate = q('.dsu-plate')
  ui.watermark = q('.dsu-watermark')
  ui.black = q('.dsu-black')
  ui.blackInner = q('.dsu-black-inner')
  ui.sweep = q('.dsu-sweep')
  ui.wash = q('.dsu-wash')
  ui.flash = q('.dsu-flash')
  ui.bloom = q('.dsu-bloom')
  ui.streak = q('.dsu-streak')
  ui.vignette = q('.dsu-vignette')
  ui.brand = q('.dsu-brand')
  ui.center = q('.dsu-center')
  ui.brand1 = q('.dsu-brand-1')
  ui.brand2 = q('.dsu-brand-2')
  ui.brand3b = q('.dsu-brand-3 b')
  ui.brand3s = q('.dsu-brand-3 span')
  ui.stepcount = q('.dsu-stepcount')
  ui.status = q('.dsu-status')
  ui.statusZh = q('.dsu-status-zh')
  ui.caret = q('.dsu-caret')
  ui.subEn = q('.dsu-sub-en')
  ui.rule = q('.dsu-rule')
  ui.logo = q('.dsu-logo')
  ui.dots = q('.dsu-dots')
  ui.idline = q('.dsu-idline')
  ui.reticle = q('.dsu-reticle')
  ui.hex = q('.dsu-hex')
  ui.welcome = q('.dsu-welcome')
  ui.w1 = q('.dsu-w1')
  ui.w2 = q('.dsu-w2')
  ui.w3 = q('.dsu-w3')
  ui.w4 = q('.dsu-w4')
  ui.action = q('.dsu-action')
  ui.card = q('.dsu-card')
  ui.btn = q('.dsu-btn')
  ui.btnZh = q('.dsu-btn-zh')
  ui.btnEn = q('.dsu-btn-en')
  ui.hint = q('.dsu-hint')
  ui.skip = q('.dsu-skip')
  ui.foot = q('.dsu-foot')
  ui.footText = q('.dsu-foot span')
  ui.subZh = q('.dsu-sub-zh')
  ui.subEn2 = q('.dsu-sub-en2')
  ui.progress = q('.dsu-progress')
  ui.bar = q('.dsu-progress i')
  ui.frame = q('.dsu-frame')
  ui.scanline = q('.dsu-scanline')
  ui.slats = q('.dsu-slats')
  ui.voice = q('.dsu-voice')
  ui.meta = q('.dsu-meta')
  ui.meta1 = q('.dsu-meta-1')
  ui.meta2 = q('.dsu-meta-2')

  /* 内容填充 */
  ui.brand1.textContent = C.brand1
  ui.brand2.textContent = C.brand2
  ui.brand3b.textContent = C.brand3a
  ui.brand3s.textContent = C.brand3b
  ui.footText.textContent = C.footer
  ui.w2.textContent = C.welcomeBox
  ui.w4.textContent = '欢迎 ' + C.identity + ' 访问'
  ui.idline.textContent = '· ID CONFIRMED : ' + C.identityId

  ;(function blackStage() {
    var inner = ui.blackInner
    var whale = svgWhale('dsu-whale')
    inner.appendChild(whale)
    inner.appendChild(el('div', 'dsu-black-zh', C.orgZh))
    var en = el('div', 'dsu-black-en', C.orgEn)
    inner.appendChild(en)
    inner.appendChild(el('div', 'dsu-black-sub', C.orgSub))
    ui.blackEn = en
  })()

  ;(function logoStage() {
    ui.logo.appendChild(svgWhale())
    ui.logo.appendChild(el('div', 'dsu-logolabel', 'M E A N S F U T U R E'))
  })()

  ;(function welcomeLogo() {
    ui.w3.appendChild(svgWhale())
    ui.w3.appendChild(el('span', 'dsu-w3label', 'M E A N S F U T U R E  ·  H A R N E S S'))
  })()

  ;(function watermark() {
    var boxes = [
      [0.60, 0.02, 0.16, 0.96], [0.78, 0.02, 0.16, 0.96], [0.96, 0.02, 0.16, 0.96],
      [0.05, 0.02, 0.10, 0.5]
    ]
    for (var i = 0; i < boxes.length; i++) {
      var b = boxes[i]
      var n = el('div', 'dsu-wm')
      n.style.left = (b[0] * 100) + '%'
      n.style.top = (b[1] * 100) + '%'
      n.style.width = (b[2] * 100) + '%'
      n.style.height = (b[3] * 100) + '%'
      ui.watermark.appendChild(n)
    }
  })()

  /* 左侧六格阶段柱 + 品牌块下方的小字数据行 + 实时时钟 */
  ;(function slatsAndMeta() {
    for (var i = 0; i < STEPS.length + 1; i++) ui.slats.appendChild(el('i', 'dsu-slat'))
    ui.meta1.textContent = 'REV 0.1.0 · WEB PROFILE'
    paintClock()
    clockTimer = setInterval(paintClock, 1000)
  })()

  ;(function reticle() {
    var ns = 'http://www.w3.org/2000/svg'
    var svg = document.createElementNS(ns, 'svg')
    svg.setAttribute('viewBox', '0 0 400 400')
    function arc(cx, cy, r, a0, a1, cls, cap) {
      var rad = function (d) { return (d - 90) * Math.PI / 180 }
      var x0 = cx + r * Math.cos(rad(a0)), y0 = cy + r * Math.sin(rad(a0))
      var x1 = cx + r * Math.cos(rad(a1)), y1 = cy + r * Math.sin(rad(a1))
      var large = (a1 - a0) > 180 ? 1 : 0
      var p = document.createElementNS(ns, 'path')
      p.setAttribute('d', 'M' + x0.toFixed(2) + ' ' + y0.toFixed(2) +
        ' A' + r + ' ' + r + ' 0 ' + large + ' 1 ' + x1.toFixed(2) + ' ' + y1.toFixed(2))
      p.setAttribute('class', cls)
      if (cap) p.setAttribute('stroke-linecap', cap)
      return { node: p, x: x1, y: y1, x0: x0, y0: y0 }
    }
    var gA = document.createElementNS(ns, 'g')
    gA.setAttribute('class', 'dsu-ret-rot-a')
    /* 300° 弧，缺口留在正下方 6 点钟方向：底部字幕永远不会被压到，
       弧末端圆点落在 5 点钟位置，和原片一致。 */
    var a = arc(200, 200, 150, 215, 505, 'dsu-ring-a', 'round')
    gA.appendChild(a.node)
    var da = document.createElementNS(ns, 'circle')
    da.setAttribute('class', 'dsu-dot-a')
    da.setAttribute('cx', a.x.toFixed(2)); da.setAttribute('cy', a.y.toFixed(2)); da.setAttribute('r', '7')
    gA.appendChild(da)
    svg.appendChild(gA)

    var gB = document.createElementNS(ns, 'g')
    gB.setAttribute('class', 'dsu-ret-rot-b')
    var b = arc(200, 200, 104, 200, 490, 'dsu-ring-b', 'round')
    gB.appendChild(b.node)
    var db = document.createElementNS(ns, 'circle')
    db.setAttribute('class', 'dsu-dot-b')
    db.setAttribute('cx', b.x0.toFixed(2)); db.setAttribute('cy', b.y0.toFixed(2)); db.setAttribute('r', '4')
    gB.appendChild(db)
    svg.appendChild(gB)

    var gC = document.createElementNS(ns, 'g')
    var bl = arc(200, 200, 62, 118, 242, 'dsu-bracket', 'round')
    var br = arc(200, 200, 62, 298, 62, 'dsu-bracket', 'round')
    gC.appendChild(bl.node); gC.appendChild(br.node)
    svg.appendChild(gC)

    var pts = [[152, 132], [252, 268], [278, 150]]
    for (var i = 0; i < pts.length; i++) {
      var c = document.createElementNS(ns, 'circle')
      c.setAttribute('class', 'dsu-dot-o')
      c.setAttribute('cx', pts[i][0]); c.setAttribute('cy', pts[i][1]); c.setAttribute('r', '2.8')
      svg.appendChild(c)
    }
    ui.reticle.appendChild(svg)
  })()

  /* ── 时间线引擎 ───────────────────────────────────────────────────────── */
  var timers = []
  var waiters = []
  var skipped = false
  var finished = false
  var holdResolve = null
  var hexTimer = null

  function ms(base) { return Math.round(base / C.speed) }

  function wait(base) {
    return new Promise(function (resolve) {
      if (skipped) return resolve()
      var done = false
      function fin() {
        if (done) return
        done = true
        var i = waiters.indexOf(fin)
        if (i >= 0) waiters.splice(i, 1)
        resolve()
      }
      var t = setTimeout(fin, Math.max(0, ms(base)))
      timers.push(t)
      waiters.push(fin)
    })
  }

  function waitAction() {
    return new Promise(function (resolve) {
      if (skipped || !C.requireInteraction) return resolve()
      /* 等用户操作期间不上弦：正在犹豫的人不该被看门狗踢出去 */
      disarmStall()
      var done = false
      function fin() {
        if (done) return
        done = true
        cleanup()
        armStall()
        resolve()
      }
      function onKey(e) {
        if (e.key === 'Enter' || e.key === ' ' || e.key === 'Spacebar') { e.preventDefault(); fin() }
      }
      function onClick(e) { e.preventDefault(); fin() }
      function cleanup() {
        ui.btn.removeEventListener('click', onClick)
        ui.action.removeEventListener('click', onClick)
        document.removeEventListener('keydown', onKey)
        var i = waiters.indexOf(fin)
        if (i >= 0) waiters.splice(i, 1)
      }
      ui.btn.addEventListener('click', onClick)
      ui.action.addEventListener('click', onClick)
      document.addEventListener('keydown', onKey)
      waiters.push(fin)
    })
  }

  function releaseAll() {
    for (var i = 0; i < timers.length; i++) clearTimeout(timers[i])
    timers.length = 0
    var list = waiters.slice()
    waiters.length = 0
    for (var j = 0; j < list.length; j++) { try { list[j]() } catch (err) { /* noop */ } }
  }

  function setProgress(p) {
    var pct = Math.max(0, Math.min(1, p))
    ui.bar.style.width = Math.round(pct * 100) + '%'
  }

  /** 六格阶段柱：走过的压暗、当前的拉满并点亮主题橙 */
  function setSlats(active) {
    var items = ui.slats.children
    for (var i = 0; i < items.length; i++) {
      var idx = i + 1
      items[i].classList.toggle('dsu-on', idx === active)
      items[i].classList.toggle('dsu-past', idx < active)
    }
  }

  /** 扫描线自上而下扫一遍（底板洗白后一次，验准时再一次） */
  function sweep() {
    if (!ui.scanline) return
    ui.scanline.classList.remove('dsu-go')
    void ui.scanline.offsetWidth
    ui.scanline.classList.add('dsu-go')
  }

  function paintClock() {
    var d = new Date()
    var pad = function (n) { return (n < 10 ? '0' : '') + n }
    ui.meta2.textContent = pad(d.getHours()) + ':' + pad(d.getMinutes()) + ':' + pad(d.getSeconds())
  }

  function setSubtitle(zh, en) {
    ui.subZh.classList.remove('dsu-in')
    ui.subEn2.classList.remove('dsu-in')
    setTimeout(function () {
      ui.subZh.textContent = zh || ''
      ui.subEn2.textContent = en || ''
      ui.subZh.classList.add('dsu-in')
      if (en) ui.subEn2.classList.add('dsu-in')
    }, ms(140))
  }

  function setStepCount(i, code) {
    var totalSteps = STEPS.length + 1
    ui.stepcount.textContent = '[ ' + String(i).padStart(2, '0') + ' / ' +
      String(totalSteps).padStart(2, '0') + ' ] ' + code
  }

  function startHex() {
    var lines = 12
    function line() {
      var s = ''
      for (var i = 0; i < 26; i++) {
        s += '0123456789ABCDEF'.charAt(Math.floor(Math.random() * 16))
        if (i % 2 === 1) s += ' '
      }
      return s
    }
    function paint() {
      var out = []
      for (var i = 0; i < lines; i++) out.push(line())
      ui.hex.innerHTML = out.join('<br>')
    }
    paint()
    ui.hex.classList.add('dsu-in')
    audio.tickRun()
    hexTimer = setInterval(paint, 110)
  }
  function stopHex() {
    if (hexTimer) { clearInterval(hexTimer); hexTimer = null }
    ui.hex.classList.remove('dsu-in')
  }

  /* ── 声音 ──────────────────────────────────────────────────────────────
   * 两条独立的通道，都不依赖任何音频文件：
   *   audio —— 界面音效，WebAudio 现场合成（咔哒 / 双音确认 / 噪声扫频 / 和声钟）
   *   voice —— 女声播报，Web Speech API 念每一行的英文（照参考片的女声节奏：
   *            7.3-9.3s 念状态行、19.6-21.2s 念 PERMISSION AUTHORIZED）
   * 浏览器策略要求"先有用户手势"，所以第一次点击/按键会补一次解锁 + 补播。 */
  function clamp01(v, lo, hi) {
    var n = Number(v)
    return isFinite(n) ? Math.min(hi, Math.max(lo, n)) : lo
  }

  var audio = (function () {
    var ctx = null
    function ac(force) {
      /* 语音素材要独立于「界面音效」开关：force=true 时无视 C.sound */
      if (!C.sound && !force) return null
      try {
        var AC = window.AudioContext || window.webkitAudioContext
        if (!AC) return null
        if (!ctx) ctx = new AC()
        if (ctx.state === 'suspended' && typeof ctx.resume === 'function') ctx.resume()
        return ctx
      } catch (e) { return null }
    }
    function vol(gain) { return Math.max(0.0002, (gain == null ? 0.05 : gain) * clamp01(C.soundVolume, 0, 1) * 2) }
    function tone(freq, dur, type, gain, delay, glideTo) {
      var c = ac(); if (!c) return
      try {
        var t0 = c.currentTime + (delay || 0)
        var o = c.createOscillator(), g = c.createGain()
        o.type = type || 'sine'
        o.frequency.setValueAtTime(freq, t0)
        if (glideTo) o.frequency.exponentialRampToValueAtTime(glideTo, t0 + dur)
        g.gain.setValueAtTime(0.0001, t0)
        g.gain.exponentialRampToValueAtTime(vol(gain), t0 + Math.min(0.02, dur * 0.3))
        g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur)
        o.connect(g); g.connect(c.destination)
        o.start(t0); o.stop(t0 + dur + 0.03)
      } catch (e) { /* 静默降级 */ }
    }
    function noise(dur, gain) {
      var c = ac(); if (!c) return
      try {
        var n = Math.floor(c.sampleRate * dur)
        var buf = c.createBuffer(1, n, c.sampleRate)
        var d = buf.getChannelData(0)
        for (var i = 0; i < n; i++) d[i] = (Math.random() * 2 - 1) * (1 - i / n)
        var src = c.createBufferSource(); src.buffer = buf
        var f = c.createBiquadFilter(); f.type = 'bandpass'
        f.frequency.value = 1500; f.Q.value = 0.6
        var g = c.createGain(); g.gain.value = vol(gain)
        src.connect(f); f.connect(g); g.connect(c.destination)
        src.start()
      } catch (e) { /* 静默降级 */ }
    }
    /* 从 /dsh-startup/asset/ 拉真素材（用户音频里抠出来的"哒"）并解码缓存；
       拿不到就自动回落到下面合成的音，功能不依赖网络/素材存在与否。 */
    var buffers = {}
    var fetching = {}
    function loadAsset(name) {
      if (C.sfx === 'synth') return
      if (buffers[name] || fetching[name]) return
      fetching[name] = true
      try {
        fetch('/dsh-startup/asset/' + name + '.mp3')
          .then(function (r) { return r.ok ? r.arrayBuffer() : null })
          .then(function (ab) { return ab ? ac().decodeAudioData(ab) : null })
          .then(function (buf) { if (buf) buffers[name] = buf })
          .catch(function () { /* 没素材就走合成音 */ })
      } catch (e) { /* fetch 不存在也一样降级 */ }
    }
    /* 素材预加载：fetch + decodeAudioData 不需要用户手势，所以加载时就拉，
       这样第一步就能用真声，而不用等用户第一次点击。 */
    var pending = {}
    function ensureAsset(name) {
      if (buffers[name]) return Promise.resolve(true)
      if (pending[name]) return pending[name]
      if (C.voiceSource === 'tts') return Promise.resolve(false)
      pending[name] = new Promise(function (resolve) {
        try {
          fetch('/dsh-startup/asset/' + name + '.mp3')
            .then(function (r) { return r.ok ? r.arrayBuffer() : null })
            .then(function (ab) { if (!ab) return null; return ac(true).decodeAudioData(ab) })
            .then(function (buf) {
              if (buf) { buffers[name] = buf; resolve(true) } else { resolve(false) }
            })
            .catch(function () { resolve(false) })
        } catch (e) { resolve(false) }
      })
      return pending[name]
    }

    /** 播素材并等它播完，resolve 实际时长(ms)。拿不到素材 resolve 0。
     *  onended 是唯一正常出口，但音频上下文挂起时它永远不会来 —— 加一道超时兜底，
     *  保证这一步的 Promise 一定会有结果，不会把用户永久锁在黑幕里。 */
    function playAssetAndWait(name, gain) {
      return new Promise(function (resolve) {
        var c = ac(true)
        var buf = buffers[name]
        if (!c || !buf) { resolve(0); return }
        var done = false
        function fin(ms) {
          if (done) return
          done = true
          resolve(ms)
        }
        try {
          var src = c.createBufferSource()
          src.buffer = buf
          var g = c.createGain()
          g.gain.value = Math.min(1, (gain == null ? 0.85 : gain) * clamp01(C.voiceVolume, 0, 1) * 1.6)
          src.connect(g); g.connect(c.destination)
          src.onended = function () { fin(Math.round(buf.duration * 1000)) }
          src.start()
          setTimeout(function () { fin(Math.round(buf.duration * 1000)) }, buf.duration * 1000 + 1500)
        } catch (e) { fin(0) }
      })
    }

    function playAsset(name, gain) {
      var c = ac(); if (!c) return false
      var buf = buffers[name]
      if (!buf) { loadAsset(name); return false }
      try {
        var src = c.createBufferSource()
        src.buffer = buf
        var g = c.createGain()
        g.gain.value = Math.min(1, (gain == null ? 0.55 : gain) * clamp01(C.soundVolume, 0, 1) * 2)
        src.connect(g); g.connect(c.destination)
        src.start()
        return true
      } catch (e) { return false }
    }

    return {
      resume: function () { ac(); loadAsset('sfx-tick'); loadAsset('sfx-ticks-run') },
      preload: function () { loadAsset('sfx-tick'); loadAsset('sfx-ticks-run') },
      ensureAsset: ensureAsset,
      playAssetAndWait: playAssetAndWait,
      /* 文字渐显 / 阶段推进 / 按钮确认 —— 优先用真素材 */
      tick: function () { if (!playAsset('sfx-tick', 0.45)) tone(1760, 0.035, 'square', 0.022) },
      confirm: function () { if (!playAsset('sfx-tick', 0.85)) { tone(660, 0.09, 'triangle', 0.07); tone(990, 0.17, 'triangle', 0.055, 0.085) } },
      tickRun: function () { playAsset('sfx-ticks-run', 0.5) },
      step: function () { if (!playAsset('sfx-tick', 0.6)) { tone(880, 0.05, 'sine', 0.05); tone(1320, 0.07, 'sine', 0.028, 0.045) } },
      hover: function () { tone(2200, 0.02, 'sine', 0.018) },
      sweep: function () { noise(0.75, 0.035) },
      /* 念台词之前的两声轻提示：这一笔让 TTS 从"浏览器念字"变成"系统播报" */
      cue: function () { tone(1046.5, 0.05, 'sine', 0.028); tone(1568, 0.06, 'sine', 0.02, 0.075) },
      rise: function () { tone(220, 1.1, 'sine', 0.032, 0, 990) },
      chime: function () {
        tone(659.25, 0.9, 'sine', 0.055)
        tone(830.61, 0.9, 'sine', 0.04, 0.09)
        tone(987.77, 1.3, 'sine', 0.045, 0.18)
      }
    }
  })()

  var voice = (function () {
    var supported = typeof window !== 'undefined' && !!window.speechSynthesis &&
      typeof window.SpeechSynthesisUtterance === 'function'
    var voices = []
    var picked = { en: null, zh: null }
    var meter = null
    var saidOnce = false
    var pending = { en: '', zh: '' }

    /* 想让它听起来像"AI 播报"，音色本身比什么都重要。
       同一台机器上，"Microsoft Zira Desktop" 是上世纪拼接合成，念长句塑料味很重；
       Edge 的 "... Online (Natural)"、Chrome 的 "Google ..."、macOS 的 Siri 才是神经网络音色。
       所以这里按分数挑，而不是挨个名字第一个命中。 */
    var NATURAL_HINTS = ['natural', 'neural', 'online', 'premium', 'enhanced', 'siri', 'google']
    var FEMALE_HINTS = [
      'aria', 'jenny', 'michelle', 'emma', 'ava', 'libby', 'sonia', 'maisie',
      'zira', 'samantha', 'karen', 'moira', 'tessa', 'victoria', 'serena', 'allison',
      'susan', 'fiona', 'hazel', 'female', 'woman',
      'xiaoxiao', 'xiaoyi', 'xiaomo', 'huihui', 'yaoyao', '晓晓', '晓伊', '女声'
    ]
    var MALE_HINTS = ['david', 'mark', 'guy', 'ryan', 'george', 'daniel', 'alex', 'fred',
      'male', 'yunxi', 'yunjian', 'kangkang']

    /** 给一个音色打分：神经网络 > 女声 > 语种吻合 > 本地 */
    function score(v, want) {
      var name = String(v.name || '').toLowerCase()
      var lang = String(v.lang || '').toLowerCase()
      var sc = 0
      for (var i = 0; i < NATURAL_HINTS.length; i++) {
        if (name.indexOf(NATURAL_HINTS[i]) !== -1) { sc += 60; break }
      }
      for (var j = 0; j < FEMALE_HINTS.length; j++) {
        if (name.indexOf(FEMALE_HINTS[j]) !== -1) { sc += 40; break }
      }
      for (var k = 0; k < MALE_HINTS.length; k++) {
        if (name.indexOf(MALE_HINTS[k]) !== -1) { sc -= 45; break }
      }
      if (lang.indexOf(want) === 0) sc += 25
      if (v.localService) sc += 4          /* 本地音色起播快，不会先卡半秒 */
      if (v.default) sc += 3
      return sc
    }

    /** 挑某语种最合适的一个音色（want 传 'en' / 'zh' 这样的两字母前缀） */
    function bestFor(want) {
      if (!voices.length) return null
      if (C.voiceName) {
        for (var i = 0; i < voices.length; i++) {
          var v = voices[i]
          if (v.name === C.voiceName && String(v.lang || '').toLowerCase().indexOf(want) === 0) return v
        }
      }
      var pool = []
      for (var j = 0; j < voices.length; j++) {
        if (String(voices[j].lang || '').toLowerCase().indexOf(want) === 0) pool.push(voices[j])
      }
      if (!pool.length) pool = voices.slice()
      var best = null
      var bs = -1e9
      for (var n = 0; n < pool.length; n++) {
        var sc = score(pool[n], want)
        if (sc > bs) { bs = sc; best = pool[n] }
      }
      return best
    }

    function setMeter(on) { if (meter) meter.classList.toggle('dsu-on', !!on) }

    function load() {
      if (!supported) return
      try { voices = window.speechSynthesis.getVoices() || [] } catch (e) { voices = [] }
      picked.en = bestFor('en')
      picked.zh = bestFor('zh')
    }

    /** 全大写名字有些引擎会一个字母一个字母念，转成 Title Case 更像在叫名字 */
    function spokenName(name) {
      return String(name || '').replace(/\S+/g, function (w) {
        return (/^[A-Z0-9.\-]+$/.test(w) && w.length > 1) ? w.charAt(0) + w.slice(1).toLowerCase() : w
      })
    }

    function utter(text, lang) {
      try {
        var u = new window.SpeechSynthesisUtterance(text)
        var v = lang.indexOf('zh') === 0 ? picked.zh : picked.en
        if (v) { u.voice = v; u.lang = v.lang || lang } else u.lang = lang
        /* 神经网络音色在 .95 / 1.02 这个档位最像"系统在播报"：
           再快就赶，再慢就假；音调略抬一点显得干净利落 */
        u.rate = clamp01(C.voiceRate, 0.5, 2)
        u.pitch = clamp01(C.voicePitch, 0, 2)
        u.volume = clamp01(C.voiceVolume, 0, 1)
        u.onstart = function () { setMeter(true) }
        u.onend = function () { setMeter(false) }
        u.onerror = function () { setMeter(false) }
        window.speechSynthesis.speak(u)
        return true
      } catch (e) { return false }
    }

    /** 一句话的时长估算（个别引擎不触发 onend 时兜底；中文按字、英文按字符） */
    function estimateMs(items) {
      var chars = 0
      var rate = clamp01(C.voiceRate, 0.5, 2) || 1
      for (var i = 0; i < items.length; i++) {
        var t = String(items[i].t || '')
        chars += /[\u4e00-\u9fa5]/.test(t) ? t.length * 1.7 : t.length
      }
      return Math.round((chars / 13) * 1000 / rate) + 460
    }

    function buildUtter(text, lang) {
      var u = new window.SpeechSynthesisUtterance(text)
      var v = lang.indexOf('zh') === 0 ? picked.zh : picked.en
      if (v) { u.voice = v; u.lang = v.lang || lang } else u.lang = lang
      u.rate = clamp01(C.voiceRate, 0.5, 2)
      u.pitch = clamp01(C.voicePitch, 0, 2)
      u.volume = clamp01(C.voiceVolume, 0, 1)
      return u
    }

    return {
      supported: supported,
      load: load,
      attach: function (node) { meter = node },

      /**
       * 念一行，返回"这一行实际花了多久(ms)"的 Promise。
       *
       * 三个关键决定：
       *  - **不 cancel 上一句**。原来每步都 cancel，用户点快一点、或者
       *    hold 短于台词长度，语音就被硬生生掐断 —— 那正是要避免的。
       *    speechSynthesis 本身是队列，不 cancel 就是顺序播报。
       *  - 提示音响过之后留 `voiceLead` 的空白再开口，这是旁白的呼吸感。
       *  - 等 `onend` 才 resolve，动画据此决定这一步停多久；个别引擎不触发
       *    onend 时按估算兜底，绝不把动画卡死。
       */
      line: function (en, zh, asset) {
        /* 有真声素材就优先用素材（音色就是你给的那个）；拿不到再回落 TTS */
        if (asset && C.voice && C.voiceSource !== 'tts' && !finished) {
          return audio.ensureAsset(asset).then(function (ok) {
            if (!ok || finished) return 0
            if (C.voiceCue !== false) audio.cue()
            return audio.playAssetAndWait(asset, 0.85).then(function (ms) {
              if (ms > 0) setMeter(true)
              return ms
            })
          }).then(function (ms) {
            if (ms > 0) { saidOnce = true; return ms }
            return ttsLine(en, zh)
          })
        }
        return ttsLine(en, zh)
      },

      /** TTS 路径：素材缺失 / voiceSource=tts / 终幕那条动态名字 */
      tts: function (en, zh) { return ttsLine(en, zh) },

      /** 不等待的版本：设置页试听 / 任何"念完就行"的场合 */
      say: function (en, zh) { return this.line(en, zh) },

      /** 浏览器要求"先有用户手势"才放声：第一次点击/按键解锁 + 补播当前行 */
      unlock: function () {
        try { if (supported) window.speechSynthesis.resume() } catch (e) {}
        audio.resume()
        /* 预热：先无声念一个空格，把引擎唤醒，避免第一句被吃掉开头半个字 */
        if (supported && !saidOnce) {
          try {
            var w = new window.SpeechSynthesisUtterance(' ')
            w.volume = 0
            var v = picked.en || picked.zh
            if (v) { w.voice = v; w.lang = v.lang }
            window.speechSynthesis.speak(w)
          } catch (e) { /* noop */ }
        }
        if (!saidOnce && C.voice && (pending.en || pending.zh)) this.say(pending.en, pending.zh)
      },
      speakName: spokenName,
      current: function () {
        var a = picked.en ? picked.en.name : ''
        var b = picked.zh ? picked.zh.name : ''
        return a === b ? a : (a + (b ? '  /  ' + b : ''))
      },
      listVoices: function () { return voices.slice() },
      /** 只有这里才真的掐断语音（跳过 / 揭幕） */
      stop: function () { try { if (supported) window.speechSynthesis.cancel() } catch (e) {} setMeter(false) }
    }

    /** TTS 合成并等它念完，resolve 实际时长(ms)；拿不到引擎时 resolve 0。 */
    function ttsLine(en, zh) {
      return new Promise(function (resolve) {
        if (!supported || !C.voice || finished) { resolve(0); return }
        pending = { en: en || '', zh: zh || '' }
        var items = []
        var mode = C.voiceLang
        if (mode === 'zh') { if (zh) items.push({ t: zh, l: 'zh-CN' }) }
        else if (mode === 'both') {
          if (zh) items.push({ t: zh, l: 'zh-CN' })
          if (en) items.push({ t: en, l: 'en-US' })
        } else if (en) { items.push({ t: en, l: 'en-US' }) }
        if (!items.length) { resolve(0); return }

        saidOnce = true
        if (C.voiceCue !== false) audio.cue()

        var startedAt = Date.now()
        var est = estimateMs(items)
        var lead = clamp01(C.voiceLead, 0, 1200)
        var settled = false
        var watchdog = null

        function settle() {
          if (settled) return
          settled = true
          if (watchdog) clearTimeout(watchdog)
          setMeter(false)
          resolve(Math.max(0, Date.now() - startedAt))
        }

        setTimeout(function () {
          if (finished) { settle(); return }
          var last = items.length - 1
          for (var i = 0; i <= last; i++) {
            var u = buildUtter(items[i].t, items[i].l)
            if (i === last) {
              u.onstart = function () { setMeter(true) }
              u.onend = settle
              u.onerror = settle
            }
            try { window.speechSynthesis.speak(u) } catch (e) { if (i === last) settle() }
          }
          watchdog = setTimeout(settle, est + 900)
        }, lead)
      })
    }
  })()

  /* 语音/音效接线：声卡要等用户手势才能出声，这里挂一次性解锁 */
  voice.attach(q('.dsu-voice'))
  ;(function preloadVoices() {
    if (C.voiceSource === 'tts') return
    for (var i = 0; i < STEPS.length; i++) if (STEPS[i].audio) audio.ensureAsset(STEPS[i].audio)
    audio.ensureAsset('line-6')   /* 终幕欢迎语 */
  })()
  ;(function wireSound() {
    voice.load()
    if (voice.supported && typeof window.speechSynthesis.addEventListener === 'function') {
      try { window.speechSynthesis.addEventListener('voiceschanged', function () { voice.load() }) } catch (e) {}
    }
    var unlocked = false
    function unlock() {
      if (unlocked) return
      unlocked = true
      voice.unlock()
      document.removeEventListener('pointerdown', unlock, true)
      document.removeEventListener('keydown', unlock, true)
      document.removeEventListener('touchstart', unlock, true)
    }
    document.addEventListener('pointerdown', unlock, true)
    document.addEventListener('keydown', unlock, true)
    document.addEventListener('touchstart', unlock, true)
  })()

  /* ── 时间线 ───────────────────────────────────────────────────────────── */
  function run() {
    /* 标记「时间线真的跑起来了」：9 秒兜底只放行"压根没跑"的情况，不误杀正常播放 */
    window.__DSH_STARTUP_RUNNING__ = true
    armStall()
    /* 第一幕就是纯黑：先把桌面端标题栏整层透明化，按钮与色块一并消失 */
    chromeSync.hide()
    return Promise.resolve()
      /* 第一幕：黑幕 --> DeepSeek 标识 */
      .then(function () { return wait(820) })
      .then(function () {
        ui.blackInner.classList.add('dsu-in')
        audio.rise()
        return wait(240)
      })
      .then(function () {
        ui.blackEn.classList.add('dsu-tighten')
        return wait(880)
      })
      .then(function () {
        ui.sweep.classList.add('dsu-go')
        return wait(760)
      })
      /* 过场：过曝洗白 */
      .then(function () {
        ui.blackInner.classList.add('dsu-out')
        audio.sweep()
        ui.wash.style.transition = 'opacity ' + ms(220) + 'ms linear'
        ui.wash.style.opacity = '1'
        return wait(260)
      })
      .then(function () {
        ui.plate.style.transition = 'opacity ' + ms(900) + 'ms ease'
        ui.plate.style.opacity = '1'
        /* 底板铺满之后才让根节点透出去；多留 60ms，避免收尾帧仍露出 body 白底。 */
        if (C.glass) {
          setTimeout(function () {
            try { root.style.background = 'transparent' } catch (e) { /* noop */ }
          }, ms(900) + 60)
        }
        ui.watermark.style.transition = 'opacity ' + ms(1100) + 'ms ease'
        ui.watermark.style.opacity = '1'
        ui.wash.style.transition = 'opacity ' + ms(720) + 'ms cubic-bezier(.2,.9,.2,1)'
        ui.wash.style.opacity = '0'
        ui.black.style.transition = 'opacity ' + ms(720) + 'ms ease'
        ui.black.style.opacity = '0'
        return wait(760)
      })
      /* 第二幕：品牌块 / 页脚 / 进度条 */
      .then(function () {
        ui.brand.classList.add('dsu-in')
        ui.foot.classList.add('dsu-in')
        ui.stepcount.classList.add('dsu-in')
        ui.idline.classList.add('dsu-in')
        ui.frame.classList.add('dsu-in')
        ui.slats.classList.add('dsu-in')
        ui.meta.classList.add('dsu-in')
        ui.vignette.classList.add('dsu-in')
        ui.voice.classList.add('dsu-in')
        setProgress(0.12)
        setStepCount(0, 'BOOT')
        setSlats(0)
        setSubtitle('系统自检中…', 'SYSTEM SELF-CHECK')
        if (C.allowSkip) ui.skip.classList.add('dsu-in')
        return wait(700)
      })
      .then(function () { ui.black.style.display = 'none'; sweep() })
      /* 六个阶段 */
      .then(function () { return stepLoop() })
      /* 终幕 */
      .then(function () { return finale() })
      .catch(function (err) {
        try { console.warn('[dsh-startup-screen] 动画异常，直接揭幕：', err) } catch (e2) {}
        return finish()
      })
  }

  function stepLoop() {
    var chain = Promise.resolve()
    STEPS.forEach(function (step, i) {
      chain = chain.then(function () {
        if (finished || stale()) return
        armStall()
        var n = i + 1
        /* 身份读数讲的是「身份已确认」，只属于前两幕。第 3 幕起是「接收访问需求」，
           这句信息已经过期，跟着身份核验一起退场，不再一路挂到终幕。 */
        if (i >= 2) ui.idline.classList.remove('dsu-in')
        setStepCount(n, step.badge)
        setSlats(n)
        setProgress(step.progress)
        setSubtitle(step.log, step.logEn)
        audio.step()
        /* 语音在这里起头，但**不阻塞**下面的文字渐显 —— 两者同时发生 */
        var spoke = voice.line(step.say, step.zh, step.audio)

        ui.status.classList.toggle('dsu-zhline', true)
        /* 先摘掉 dsu-in 并强制一次样式计算，新的逐字 span 才会重新走渐显动画 */
        ui.status.classList.remove('dsu-in')
        ui.subEn.classList.remove('dsu-in')
        void ui.status.offsetWidth
        typeIn(ui.statusZh, step.zh, 46)
        typeIn(ui.subEn, step.en, 13)
        ui.caret.classList.toggle('dsu-on', !!step.action && step.action !== 'auto')
        requestAnimationFrame(function () {
          if (finished) return
          ui.status.classList.add('dsu-in')
          ui.subEn.classList.add('dsu-in')
        })
        ui.rule.classList.add('dsu-in')

        if (step.assembleLogo) assembleLogo()
        if (step.reticle) {
          /* 照原片：准星出现时中央只留状态字，鲸鱼标识和虚线收掉，别挤成一团 */
          ui.logo.classList.remove('dsu-in')
          ui.dots.hidden = true
          ui.reticle.classList.add('dsu-in')
          sweep()
        }
        if (step.hex) startHex()

        /* 这一步停多久 = max(视觉基准, 实际播报时长 + 收尾留白) —— 台词长就多停，
           台词短也不会干等。用户点得快时同样等这一句念完，不掐断。 */
        function holdFor(spoken) {
          var target = Math.max(ms(step.hold), (spoken || 0) + ms(240))
          return wait(Math.max(0, target - (spoken || 0)))
        }

        if (step.action === 'grant' || step.action === 'confirm') {
          showAction(step)
          return wait(520).then(function () { return waitAction() }).then(function () {
            hideAction()
            audio.confirm()
            ui.caret.classList.remove('dsu-on')
            return spoke
          }).then(function () { return wait(ms(320)) })
        }
        if (step.hex) {
          return spoke.then(holdFor).then(function () { stopHex() })
        }
        return spoke.then(holdFor)
      })
    })
    return chain
  }

  function assembleLogo() {
    ui.logo.classList.add('dsu-in')
    ui.dots.hidden = false
    var path = ui.logo.querySelector('path')
    if (path && typeof path.getTotalLength === 'function') {
      try {
        var len = path.getTotalLength()
        path.style.fill = 'none'
        path.style.stroke = 'currentColor'
        path.style.strokeWidth = '1.1'
        path.style.strokeDasharray = len
        path.style.strokeDashoffset = len
        /* 参考片的"一笔画成"：先勾线，再落墨成面 */
        path.animate(
          [{ strokeDashoffset: len }, { strokeDashoffset: 0 }],
          { duration: ms(1400), easing: 'cubic-bezier(.55,.06,.24,1)', fill: 'forwards' }
        )
        setTimeout(function () {
          path.style.transition = 'fill ' + ms(420) + 'ms ease, stroke-width ' + ms(420) + 'ms ease'
          path.style.fill = ''
          path.style.strokeWidth = '0'
        }, ms(1450))
      } catch (err) { /* Web Animations 不可用时直接落墨 */ }
    }
    return wait(300)
  }

  function showAction(step) {
    ui.btnZh.textContent = step.btnZh
    ui.btnEn.textContent = step.btnEn
    ui.card.hidden = step.action !== 'confirm'
    if (step.action === 'confirm') {
      ui.card.innerHTML = ''
      /* 纯中文标签 + 数字/名称，去掉英文双写与主机行，别堆信息 */
      var rows = [
        ['身份名称', C.identity, true],
        ['身份编号', C.identityId, false],
        ['权限等级', C.accessLevel, false]
      ]
      rows.forEach(function (r) {
        var row = el('div', 'dsu-card-row')
        row.appendChild(el('span', null, r[0]))
        row.appendChild(el('b', r[2] ? 'dsu-zhname' : null, r[1]))
        ui.card.appendChild(row)
      })
    }
    ui.hint.innerHTML = '按 <kbd>Enter</kbd> / <kbd>Space</kbd>，或点击按钮继续'
    ui.action.classList.add('dsu-in')
    ui.btn.classList.add('dsu-pulse')
  }

  function hideAction() {
    ui.action.classList.remove('dsu-in')
    ui.btn.classList.remove('dsu-pulse')
  }

  function finale() {
    if (finished || stale()) return Promise.resolve()
    armStall()
    setStepCount(6, 'WELCOME')
    setSlats(6)
    setProgress(1)
    /* 底部日志和终幕里的「欢迎 xxx 访问」区分开，避免同一句出现两遍 */
    setSubtitle('身份验证完成，会话已建立', 'IDENTITY VERIFIED · SESSION ESTABLISHED')
    audio.chime()
    /* 终幕欢迎语：自制落幕词素材 line-6（3.73 秒），在欢迎文案亮起的同一刻开念。
       素材缺失 / voiceSource=tts / voice 关闭时静音（调用时 en、zh 都传 null，不会念出合成腔）。 */
    var welcome = null

    ui.status.classList.remove('dsu-in')
    ui.subEn.classList.remove('dsu-in')
    ui.rule.classList.remove('dsu-in')
    ui.reticle.classList.remove('dsu-in')
    stopHex()
    /* 中央区（状态行/分隔线/鲸鱼/虚线）整体退场：不清掉会和 WELCOME 版式叠字 */
    ui.center.classList.add('dsu-off')
    ui.dots.hidden = true

    return wait(360)
      .then(function () {
        ui.welcome.classList.add('dsu-in')
        ui.idline.classList.remove('dsu-in')
        /* 欢迎文案亮起的同一刻开口 —— 早于画面会让人以为「话没说完画面就跳了」 */
        welcome = voice.line(null, null, 'line-6')
        return wait(420)
      })
      .then(function () {
        /* 结尾色散故障：分片位移 + 0.5px 模糊 + 混合模式，读起来像镜头色散 */
        var targets = [ui.w1, ui.w2, ui.w4]
        targets.forEach(function (t) {
          t.classList.add('dsu-glitch')
          t.setAttribute('data-text', t.textContent)
        })
        ui.w2.classList.add('dsu-glitch-box')   /* 黑底白字那块换加色混合 */
        void ui.welcome.offsetWidth
        targets.forEach(function (t) { t.classList.add('dsu-on') })
        return wait(640)
      })
      /* 光晕从中心炸开 + 变形光条横扫 + 文字青色 halation */
      .then(function () {
        root.classList.add('dsu-peak')
        ui.bloom.classList.add('dsu-go')
        ui.streak.classList.add('dsu-go')
        return wait(430)
      })
      /* 光晕最亮那一下补一记极短高光（是"眨一下"，不是长时间糊白） */
      .then(function () {
        ui.flash.style.transition = 'opacity ' + ms(70) + 'ms linear'
        ui.flash.style.opacity = '0.72'
        return wait(90)
      })
      .then(function () {
        ui.flash.style.transition = 'opacity ' + ms(340) + 'ms cubic-bezier(0.4, 0, 0.2, 1)'
        ui.flash.style.opacity = '0'
        return wait(320)
      })
      /* 欢迎语没播完就不揭幕（素材缺失时这个 Promise 立刻 resolve，不影响节奏） */
      .then(function () { return welcome })
      /* 外部可在此停住终幕（例如登录页等后台服务就绪），就绪后调用 API.release() 再揭幕 */
      .then(function () { return holdBeforeHandoff() })
      /* 揭幕：整个机位后撤 + 轻微失焦，比单纯淡出更有镜头感 */
      .then(function () {
        root.classList.add('dsu-handoff')
        return wait(780)
      })
      .then(function () { return finish() })
  }

  function holdBeforeHandoff() {
    if (typeof window.__DSH_STARTUP_HOLD__ !== 'function') return Promise.resolve()
    var hold = false
    try { hold = window.__DSH_STARTUP_HOLD__() === true } catch (e) { hold = false }
    if (!hold) return Promise.resolve()
    disarmStall()
    try { window.__DSH_STARTUP_HELD__ = true } catch (e) { /* noop */ }
    return new Promise(function (resolve) { holdResolve = resolve })
  }

  function releaseHold() {
    if (!holdResolve) return
    var resume = holdResolve
    holdResolve = null
    try { window.__DSH_STARTUP_HELD__ = false } catch (e) { /* noop */ }
    resume()
  }

  function finish() {
    if (finished) return
    try { if (typeof window.__DSH_STARTUP_ON_DISMISS__ === 'function') window.__DSH_STARTUP_ON_DISMISS__() } catch (e) { /* noop */ }
    finished = true
    holdResolve = null
    try { window.__DSH_STARTUP_HELD__ = false } catch (e) { /* noop */ }
    window.__DSH_STARTUP_FINISHED__ = true
    disarmStall()
    /* 揭幕即还原桌面端标题栏（root 被移除时 MutationObserver 还会再兜一次） */
    chromeSync.show()
    try { restoreAppBackdrop() } catch (e) { /* noop */ }
    endStartupExposure()
    releaseAll()
    stopHex()
    voice.stop()
    if (clockTimer) { clearInterval(clockTimer); clockTimer = null }
    try {
      if (C.mode === 'session') window.sessionStorage.setItem('dsh-startup-screen:shown', '1')
      if (C.mode === 'daily') {
        window.localStorage.setItem('dsh-startup-screen:day', new Date().toISOString().slice(0, 10))
      }
    } catch (err) { /* 隐私模式下不可写，忽略 */ }
    /* 解锁：Host 注入的关键样式用 html.dsu-lock 锁滚动，这里必须一并摘掉，
       否则揭幕后主界面会永远滚不动。 */
    document.documentElement.classList.remove('dsu-lock')
    document.documentElement.style.overflow = ''
    if (document.body) document.body.style.overflow = ''
    root.classList.remove('dsu-boot')
    root.classList.add('dsu-gone')
    setTimeout(function () {
      if (root && root.parentNode) root.parentNode.removeChild(root)
      try { window.dispatchEvent(new CustomEvent('dsh-startup:done')) } catch (err) { /* noop */ }
    }, ms(900))
  }

  function requestSkip() {
    if (skipped || finished) return
    skipped = true
    releaseAll()
    finish()
  }

  if (C.allowSkip && ui.skip) {
    ui.skip.hidden = false
    ui.skip.addEventListener('click', function (e) { e.stopPropagation(); requestSkip() })
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') requestSkip()
    })
  } else if (ui.skip) {
    ui.skip.hidden = true
  }

  /* 对外 API：settings 面板里的"立即预览"按钮和重播都走它 */
  window.__DSH_STARTUP_API__ = {
    /* 设置页试听与冒烟测试用：直接念一行 */
    speak: function (en, zh) { voice.say(en, zh) },
    speakName: function (n) { return voice.speakName(n) },
    get voice() { return voice.current() },
    replay: injectSelf,
    skip: requestSkip,
    finish: finish,
    release: releaseHold,
    dispose: dispose,
    config: C
  }

  /* 锁滚动，动画期间不露出下面的应用 */
  document.documentElement.classList.add('dsu-lock')
  document.documentElement.style.overflow = 'hidden'
  if (document.body) document.body.style.overflow = 'hidden'
  setProgress(0.05)
  root.classList.remove('dsu-boot')

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () { run() })
  } else {
    run()
  }
})()
