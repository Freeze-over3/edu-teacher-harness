/* ==========================================================================
   kit.js — 小学 HTML 课件播放器（v2）
   由 build_deck.py 内联进产物。页面只写内容，翻页/讲稿/互动全部由这里统一处理。

   页面可用的声明式接口：
   [data-toggle="目标id"]        点击显隐目标（.reveal 默认 hidden）
   [data-timeline="n"]          过程时间轴，n 为步数；→/← 逐步，翻页前不打断
   [data-steps="n"]             分步演示容器，配合 [data-step-next="id"] / [data-step-reset="id"]
   [data-pick="key"][data-fb="诊断文案"][data-ok]   选项
   [data-submit]                提交按钮（选中选项前 disabled）
   [data-feedback]              反馈输出位置
   [data-timer-btn] / [data-roll-call] / .timer / .roll
   [data-role="重点|难点突破"]   重点页标记（QA 用）
   ========================================================================== */
(function () {
  'use strict';

  const slides = Array.prototype.slice.call(document.querySelectorAll('.sl'));
  if (!slides.length) return;
  const stage = document.getElementById('stage');
  const $ = (sel, root) => (root || document).querySelector(sel);
  const $$ = (sel, root) => Array.prototype.slice.call((root || document).querySelectorAll(sel));
  const total = slides.reduce((sum, el) => sum + Number(el.dataset.duration || 0), 0);
  const pad = n => String(n).padStart(2, '0');
  const fmt = s => Math.floor(s / 60) + ':' + pad(s % 60);
  let cur = 0, timerId = null, remain = 0, tickId = null, muted = false;

  /* ---------- 缩放：固定 1280×720 舞台整体等比缩放 ---------- */
  function fit() {
    const s = Math.min(window.innerWidth / 1280, window.innerHeight / 720);
    document.documentElement.style.setProperty('--scale', s.toFixed(4));
  }

  /* ---------- 时间轴引擎 ----------
     画面是进度 p 的连续函数：--s1..--sN 是各段完成度。
     用 setInterval 而不是 rAF：老旧一体机 / 后台标签页会把 rAF 节流到不触发，
     那样会出现“步数已到 n/n、画面还停在第 0 步”的事故。 */
  const timelines = $$('[data-timeline]').map(el => {
    el.classList.add('tl');
    return { el: el, host: el.closest('.sl'), n: Number(el.dataset.timeline) || 0, step: 0, p: 0, target: 0 };
  });

  function applyTimeline(t) {
    const q = t.p * t.n;
    for (let i = 1; i <= t.n; i++) {
      t.el.style.setProperty('--s' + i, Math.max(0, Math.min(1, q - (i - 1))).toFixed(3));
    }
    const label = $('.tl-step', t.host);
    if (label) label.textContent = t.step + ' / ' + t.n;
  }

  function tick() {
    let moving = false;
    const lite = stage.hasAttribute('data-lite');
    timelines.forEach(t => {
      const d = t.target - t.p;
      if (lite) t.p = t.target;
      else if (Math.abs(d) > 0.002) { t.p += d * 0.18; moving = true; }
      else t.p = t.target;
      applyTimeline(t);
    });
    if (!moving && tickId) { clearInterval(tickId); tickId = null; }
  }

  function activeTimeline() {
    for (let i = 0; i < timelines.length; i++) if (timelines[i].host === slides[cur]) return timelines[i];
    return null;
  }

  function stepTimeline(dir) {
    const t = activeTimeline();
    if (!t) return false;
    const next = t.step + dir;
    if (next < 0 || next > t.n) return false;
    t.step = next;
    t.target = t.n ? next / t.n : 0;
    applyTimeline(t);
    if (!tickId) tickId = setInterval(tick, 16);
    return true;
  }

  /* ---------- 分步演示（离散 step-N，不是时间轴） ---------- */
  function setStep(host, n) {
    if (!host) return;
    const max = Number(host.dataset.steps) || 0;
    const v = Math.max(0, Math.min(max, n));
    for (let i = 0; i <= max; i++) host.classList.remove('step-' + i);
    host.classList.add('step-' + v);
    host.dataset.step = v;
  }

  /* ---------- 翻页 ---------- */
  function resetSlide(sl) {
    $$('.reveal', sl).forEach(el => { if (el.dataset.keep !== '1') el.hidden = true; });
    $$('[data-toggle]', sl).forEach(b => b.classList.remove('on'));
    $$('[data-pick]', sl).forEach(b => b.classList.remove('on'));
    $$('[data-feedback]', sl).forEach(el => { el.textContent = ''; el.classList.remove('ok', 'no'); });
    $$('[data-submit]', sl).forEach(b => { b.disabled = true; });
    $$('[data-steps]', sl).forEach(h => setStep(h, 0));
    $$('.fold-card', sl).forEach((c, i) => c.classList.toggle('on', i === 0));
    $$('.roll', sl).forEach(o => { o.textContent = ''; });
    timelines.forEach(t => {
      if (t.host !== sl) return;
      t.step = 0; t.p = 0; t.target = 0;
      for (let i = 1; i <= t.n; i++) t.el.style.setProperty('--s' + i, '0');
      const label = $('.tl-step', t.host);
      if (label) label.textContent = '0 / ' + t.n;
    });
    if (tickId) { clearInterval(tickId); tickId = null; }
    clearInterval(timerId); timerId = null;
    const sec = Number(sl.dataset.timer || 0);
    const disp = $('.timer', sl) || $('.timer-display', sl);
    remain = sec;
    if (disp) disp.textContent = fmt(sec);
  }

  function notesMeta(i) {
    let used = 0;
    for (let k = 0; k <= i; k++) used += Number(slides[k].dataset.duration || 0);
    return '本页约 ' + (slides[i].dataset.duration || '?') + ' 分钟 · 累计 ' + used + ' / ' + total + ' 分钟';
  }

  function go(next) {
    if (next < 0 || next >= slides.length) return;
    slides[cur].classList.remove('active');
    cur = next;
    const sl = slides[cur];
    sl.classList.add('active');
    resetSlide(sl);
    const pn = document.getElementById('pageno');
    if (pn) pn.textContent = (cur + 1) + ' / ' + slides.length;
    const bar = document.getElementById('progress-bar');
    if (bar) bar.style.width = ((cur + 1) / slides.length * 100) + '%';
    const panel = document.getElementById('notes-panel');
    if (panel && !panel.hidden) paintNotes();
  }

  function advance() { if (!stepTimeline(1)) go(cur + 1); }
  function retreat() { if (!stepTimeline(-1)) go(cur - 1); }

  /* ---------- 教师讲稿 ---------- */
  function paintNotes() {
    const sl = slides[cur];
    const text = document.getElementById('notes-text');
    const meta = document.getElementById('notes-meta');
    const next = document.getElementById('notes-next');
    if (text) text.textContent = sl.dataset.notes || '（本页暂无讲稿）';
    if (meta) meta.textContent = notesMeta(cur);
    if (next) {
      const n = slides[cur + 1];
      next.textContent = n ? '下一页：' + (n.dataset.title || '—') : '已是最后一页';
    }
  }
  function toggleNotes() {
    const p = document.getElementById('notes-panel');
    if (!p) return;
    p.hidden = !p.hidden;
    if (!p.hidden) paintNotes();
  }

  /* ---------- 课堂工具 ---------- */
  function rollCall() {
    const names = (document.body.dataset.names || '').split(/[,，]/).map(s => s.trim()).filter(Boolean);
    const out = $$('.roll', slides[cur]);
    if (!names.length || !out.length) return;
    out.forEach(o => { o.textContent = '请 ' + names[Math.floor(Math.random() * names.length)] + ' 回答'; });
  }

  function toggleTimer() {
    const sl = slides[cur];
    const sec = Number(sl.dataset.timer || 0);
    const disp = $('.timer', sl) || $('.timer-display', sl);
    if (!sec || !disp) return;
    if (timerId) { clearInterval(timerId); timerId = null; return; }
    remain = sec;
    timerId = setInterval(() => {
      disp.textContent = fmt(Math.max(remain, 0));
      if (--remain < 0) { clearInterval(timerId); timerId = null; }
    }, 1000);
  }

  function toggleLite() {
    const on = !stage.hasAttribute('data-lite');
    if (on) stage.setAttribute('data-lite', ''); else stage.removeAttribute('data-lite');
    const flag = document.getElementById('lite-flag');
    if (flag) flag.hidden = !on;
  }

  function overlay(id, show) {
    const el = document.getElementById(id);
    if (!el) return;
    el.hidden = show === undefined ? !el.hidden : !show;
  }

  /* ---------- 交互绑定 ---------- */
  $$('[data-toggle]').forEach(btn => {
    btn.addEventListener('click', () => {
      const el = document.getElementById(btn.dataset.toggle);
      if (!el) return;
      el.hidden = !el.hidden;
      btn.classList.toggle('on', !el.hidden);
    });
  });

  $$('[data-step-next]').forEach(btn => {
    btn.addEventListener('click', () => {
      const host = document.getElementById(btn.dataset.stepNext);
      if (!host) return;
      const max = Number(host.dataset.steps) || 0;
      const n = Number(host.dataset.step || 0);
      setStep(host, n >= max ? 0 : n + 1);
    });
  });
  $$('[data-step-prev]').forEach(btn => {
    btn.addEventListener('click', () => {
      const host = document.getElementById(btn.dataset.stepPrev);
      if (!host) return;
      setStep(host, Number(host.dataset.step || 0) - 1);
    });
  });
  $$('[data-step-reset]').forEach(btn => {
    btn.addEventListener('click', () => setStep(document.getElementById(btn.dataset.stepReset), 0));
  });
  $$('[data-steps]').forEach(h => setStep(h, 0));

  $$('[data-pick]').forEach(btn => {
    btn.addEventListener('click', () => {
      const sl = btn.closest('.sl');
      $$('[data-pick]', sl).forEach(b => b.classList.remove('on'));
      btn.classList.add('on');
      const submit = $('[data-submit]', sl);
      if (submit) submit.disabled = false;
    });
  });
  $$('[data-submit]').forEach(btn => {
    btn.addEventListener('click', () => {
      const sl = btn.closest('.sl');
      const pick = $('[data-pick].on', sl);
      const fb = $('[data-feedback]', sl);
      if (!pick || !fb) return;
      fb.textContent = pick.dataset.fb || '';
      fb.classList.toggle('ok', pick.hasAttribute('data-ok'));
      fb.classList.toggle('no', !pick.hasAttribute('data-ok'));
    });
  });

  $$('[data-roll-call]').forEach(b => b.addEventListener('click', rollCall));
  $$('[data-timer-btn]').forEach(b => b.addEventListener('click', toggleTimer));
  $$('[data-notes-btn]').forEach(b => b.addEventListener('click', toggleNotes));
  $$('[data-overview-btn]').forEach(b => b.addEventListener('click', () => overlay('overview')));
  $$('[data-help-btn]').forEach(b => b.addEventListener('click', () => overlay('help')));

  /* ---------- 翻页：点画面即翻，没有任何按钮 ----------
     右侧 82% 一律“下一步”，左侧 18% 是“退一步”；
     点到可交互控件（按钮 / 选项 / 分步 / 浮层）不翻页，交给控件自己处理。 */
  const NO_FLIP = 'button, a, input, select, textarea, label, kbd, ' +
    '[data-toggle], [data-pick], [data-submit], [data-step-next], [data-step-prev], ' +
    '[data-step-reset], [data-roll-call], [data-timer-btn], [data-notes-btn], ' +
    '[data-overview-btn], [data-help-btn], #notes-panel, #overview, #help';
  const edgeOf = e => {
    const r = stage.getBoundingClientRect();
    const x = (e.clientX - r.left) / r.width;
    return x < 0.18 ? 'l' : (x > 0.82 ? 'r' : '');
  };
  stage.addEventListener('click', e => {
    if (e.target.closest(NO_FLIP)) return;
    if (edgeOf(e) === 'l') retreat(); else advance();
  });
  stage.addEventListener('mousemove', e => {
    stage.dataset.edge = e.target.closest(NO_FLIP) ? '' : edgeOf(e);
  });
  stage.addEventListener('mouseleave', () => { stage.dataset.edge = ''; });

  const ov = document.getElementById('overview');
  if (ov && !ov.dataset.built) {
    ov.dataset.built = '1';
    const grid = document.createElement('div');
    grid.className = 'ov-grid';
    slides.forEach((s, i) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.textContent = (i + 1) + '. ' + (s.dataset.title || '未命名');
      b.addEventListener('click', () => { go(i); overlay('overview', false); });
      grid.appendChild(b);
    });
    ov.appendChild(grid);
  }

  document.addEventListener('keydown', e => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const k = e.key;
    const low = k.toLowerCase();
    if (low === 'escape') { overlay('overview', false); overlay('help', false); return; }
    const helpBox = document.getElementById('help');
    if (helpBox && !helpBox.hidden && (low === '?' || low === '/')) { overlay('help', false); return; }
    if (k === 'ArrowRight' || k === 'ArrowDown' || k === ' ') { e.preventDefault(); advance(); }
    else if (k === 'ArrowLeft' || k === 'ArrowUp') { e.preventDefault(); retreat(); }
    else if (k === 'PageDown') { e.preventDefault(); go(cur + 1); }
    else if (k === 'PageUp') { e.preventDefault(); go(cur - 1); }
    else if (k === 'Home') { e.preventDefault(); go(0); }
    else if (k === 'End') { e.preventDefault(); go(slides.length - 1); }
    else if (low === 'n') toggleNotes();
    else if (low === 'r') rollCall();
    else if (low === 't') toggleTimer();
    else if (low === 'b') toggleLite();
    else if (low === 'o') overlay('overview');
    else if (low === '?' || low === '/') overlay('help');
    else if (low === 'f') {
      if (document.fullscreenElement) document.exitFullscreen();
      else if (document.documentElement.requestFullscreen) document.documentElement.requestFullscreen();
    }
  });

  window.addEventListener('resize', fit);

  /* ---------- 同源自检：图示分母必须和同一组里的分数记法一致 ---------- */
  (function selfCheck() {
    const bad = [];
    $$('.bar, .pie, .sq').forEach(fig => {
      const den = (fig.style.getPropertyValue('--den') || '').trim();
      const host = fig.closest('.inline, .stack, .sl');
      if (!den || !host) return;
      $$('.frac .d', host).forEach(d => {
        if (d.textContent.trim() !== den) bad.push(d.textContent.trim() + ' ≠ ' + den);
      });
    });
    $$('[data-toggle]').forEach(b => {
      if (!document.getElementById(b.dataset.toggle)) bad.push('揭示目标不存在：' + b.dataset.toggle);
    });
    if (bad.length) console.warn('[kit 自检]', bad);
    document.documentElement.dataset.selfcheck = bad.length ? 'fail' : 'ok';
  })();

  /* ---------- 启动 ---------- */
  fit();
  go(0);
  document.documentElement.dataset.deckReady = '1';
  document.dispatchEvent(new CustomEvent('deck:ready'));

  /* 供 QA 探针使用，不影响课堂 */
  window.DECK = {
    get index() { return cur; },
    get slides() { return slides; },
    get timelines() { return timelines; },
    go: go,
    step: stepTimeline,
    reset: () => resetSlide(slides[cur]),
    timer: toggleTimer,
    roll: rollCall,
    lite: toggleLite
  };
})();
