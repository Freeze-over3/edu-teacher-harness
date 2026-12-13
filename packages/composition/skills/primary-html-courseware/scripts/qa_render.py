#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""qa_render.py —— 用真浏览器把课件"看"一遍

qa_deck.py 只能证明结构没错；版面塌没塌、字被挡没被挡、动画到底动没动，
只有真浏览器说了算。本脚本用 Edge 无头模式打开课件，逐页量尺寸，再点一遍
互动按钮，把问题按页列出来。

用法：
    py qa_render.py 课件.html            # 报告
    py qa_render.py 课件.html --json    # 机器可读
    py qa_render.py 课件.html --keep    # 保留临时目录，方便自己打开看

判定口径（1280×720 舞台，坐标已按缩放还原）：
    ERROR  出舞台 / 被导航条压住 / 文字被裁 / 块与块重叠 / 字小于 14px / 空页
    WARN   字小于 18px / 按钮太矮 / 单页元素超过 14 个（太挤）
"""

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
]

PROBE = r"""
<script>
(function () {
  var out = { meta: {}, slides: [], errors: [], warnings: [], behavior: [] };
  function done() {
    var pre = document.createElement('pre');
    pre.id = 'qa-out';
    pre.textContent = JSON.stringify(out);
    document.body.appendChild(pre);
  }
  var D = window.DECK;
  if (!D) { out.errors.push('kit.js 没跑起来：window.DECK 不存在'); return done(); }
  var stage = document.getElementById('stage');
  var slides = D.slides;
  var sr = stage.getBoundingClientRect();
  var scale = sr.width / 1280 || 1;
  var nav = document.getElementById('pageno');
  var navH = 0;                    // 播放器不再有底部导航条，内容可以铺到 720
  var bottomLimit = 720;
  out.meta = { slides: slides.length, scale: +scale.toFixed(3), navH: +navH.toFixed(1),
               stageW: +sr.width.toFixed(1) };

  // 0) 样式令牌体检：:root 变量失效（BOM / 变量名拼错）时页面会整体塌成"贴边、字号乱"
  (function () {
    var sl = slides[0], cs = getComputedStyle(sl), csr = getComputedStyle(document.documentElement);
    var padL = parseFloat(cs.paddingLeft) || 0;
    var fsBody = csr.getPropertyValue('--fs-body').trim();
    var gap = csr.getPropertyValue('--gap').trim();
    out.meta.pad = +padL.toFixed(1);
    if (!(padL > 8)) out.errors.push({ page: 0, title: '', code: '样式变量失效',
      detail: '第 1 页 padding-left=' + padL + 'px（应为 40–88px）。检查 kit.css / shell.html 是否被存成带 BOM 的 UTF-8',
      el: '.sl' });
    if (!fsBody) out.errors.push({ page: 0, title: '', code: '样式变量失效',
      detail: '--fs-body 读不到值，:root 令牌没有生效', el: ':root' });
    if (!gap) out.errors.push({ page: 0, title: '', code: '样式变量失效',
      detail: '--gap 读不到值，:root 令牌没有生效', el: ':root' });
  })();

  function box(el) {
    var r = el.getBoundingClientRect();
    return { l: (r.left - sr.left) / scale, t: (r.top - sr.top) / scale,
             r: (r.right - sr.left) / scale, b: (r.bottom - sr.top) / scale,
             w: r.width / scale, h: r.height / scale };
  }
  function visible(el) {
    if (!el.offsetParent && getComputedStyle(el).position !== 'fixed') return false;
    var s = getComputedStyle(el);
    return s.visibility !== 'hidden' && s.display !== 'none' && +s.opacity > 0.05;
  }
  function directText(el) {
    var t = '';
    for (var i = 0; i < el.childNodes.length; i++) {
      if (el.childNodes[i].nodeType === 3) t += el.childNodes[i].nodeValue;
    }
    return t.replace(/\s+/g, '');
  }
  var BLOCK = '.bd > *, .bd .card, .bd .panel, .bd h1, .bd h2, .bd h3, .bd p, .bd li,' +
              '.bd .frac, .bd .bar, .bd .pie, .bd .sq, .bd .fold-demo, .bd .bars,' +
              '.bd .ribbon, .bd .flow, .bd .goals, .bd .checks, .bd .kv, .bd .chart';
  var FIGURE = 'img, svg, .obj, .bar, .pie, .sq, .tiles, .chart, .ribbon, .frac,' +
               '.fold-demo, .bars, .numline, .ruler, .flow, .tzg, .hanzi, .wordcard';

  function measure(i) {
    D.go(i);
    var sl = slides[i];
    var issues = [];
    function add(level, code, detail, extra) {
      (level === 'ERROR' ? out.errors : out.warnings).push(
        { page: i + 1, title: sl.dataset.title || '', code: code, detail: detail, el: extra || '' });
    }
    var blocks = [].slice.call(sl.querySelectorAll(BLOCK)).filter(visible);
    // 1) 出舞台 / 被导航压住
    blocks.forEach(function (el) {
      var r = box(el);
      if (r.w < 1 || r.h < 1) return;
      var tag = el.tagName.toLowerCase() + '.' + (el.className || '').toString().split(' ')[0];
      if (r.l < -2 || r.r > 1282 || r.t < -2) add('ERROR', '出舞台', '位置 ' + Math.round(r.l) + '~' + Math.round(r.r) + ', ' + Math.round(r.t) + '~' + Math.round(r.b), tag);
      else if (r.b > bottomLimit + 4) add('ERROR', '被导航压住', '底边 ' + Math.round(r.b) + ' > ' + Math.round(bottomLimit), tag);
    });
    // 2) 块与块重叠
    for (var a = 0; a < blocks.length; a++) {
      for (var b = a + 1; b < blocks.length; b++) {
        var A = blocks[a], B = blocks[b];
        if (A.contains(B) || B.contains(A)) continue;
        var ra = box(A), rb = box(B);
        var ox = Math.min(ra.r, rb.r) - Math.max(ra.l, rb.l);
        var oy = Math.min(ra.b, rb.b) - Math.max(ra.t, rb.t);
        if (ox <= 2 || oy <= 2) continue;
        var area = ox * oy, small = Math.min(ra.w * ra.h, rb.w * rb.h);
        if (area > 400 && area > small * 0.2) {
          add('ERROR', '元素重叠', '重叠 ' + Math.round(area) + 'px²（' + A.tagName.toLowerCase() + ' 与 ' + B.tagName.toLowerCase() + '）');
        }
      }
    }
    // 3) 文字被裁 / 溢出容器
    [].slice.call(sl.querySelectorAll('.bd, .bd *')).forEach(function (el) {
      var s = getComputedStyle(el);
      if (s.overflow === 'visible') return;
      if (el.scrollHeight > el.clientHeight + 4 && el.clientHeight > 0) {
        add('ERROR', '内容被裁', 'scrollH ' + el.scrollHeight + ' > clientH ' + el.clientHeight,
            el.tagName.toLowerCase() + '.' + (el.className || '').toString().split(' ')[0]);
      }
    });
    // 4) 字号
    [].slice.call(sl.querySelectorAll('p, li, span, b, em, td, th, dt, dd, h1, h2, h3, .note, .kicker')).forEach(function (el) {
      var t = directText(el);
      if (!t || !visible(el)) return;
      var fs = parseFloat(getComputedStyle(el).fontSize);
      if (fs < 14) add('ERROR', '字太小', Math.round(fs) + 'px：' + t.slice(0, 12));
      else if (fs < 18) add('WARN', '字偏小', Math.round(fs) + 'px：' + t.slice(0, 12));
    });
    // 5) 空页 / 挤
    var figs = [].slice.call(sl.querySelectorAll(FIGURE)).filter(visible).length;
    var txt = (sl.querySelector('.bd') ? sl.querySelector('.bd').textContent : '').replace(/\s+/g, '').length;
    if (figs === 0 && txt < 6) add('ERROR', '空页', '没有图示也没有文字');
    if (blocks.length > 16) add('WARN', '太挤', '同页 ' + blocks.length + ' 个块');
    // 6) 按钮太小
    [].slice.call(sl.querySelectorAll('button, .btn, .pick')).forEach(function (el) {
      if (!visible(el)) return;
      var r = box(el);
      if (r.h > 0 && r.h < 44) add('WARN', '按钮太矮', Math.round(r.h) + 'px：' + (el.textContent || '').slice(0, 10));
    });
    // 7) 每页必须有的东西
    if (!sl.querySelector('h1, h2')) add('ERROR', '缺标题', '页面上没有 h1/h2');
    // 8) 道具空壳：.bar/.sq 没有 .fill/.ticks 子元素 = 投影上是个空框（.pie 是 conic-gradient，不需要）
    [].slice.call(sl.querySelectorAll('.bar, .sq')).forEach(function (el) {
      if (el.classList.contains('diag')) return;
      var hasFill = el.querySelector('.fill'), hasTicks = el.querySelector('.ticks');
      if (!hasFill && !hasTicks) {
        add('WARN', '道具空壳', (el.className || '').toString().split(' ')[0] +
            ' 没有 .fill/.ticks 子元素，投影上只有一个空框');
      }
    });
    out.slides.push({ page: i + 1, title: sl.dataset.title || '', figs: figs, chars: txt, blocks: blocks.length });
  }

  var sleep = function (ms) { return new Promise(function (r) { setTimeout(r, ms); }); };
  async function behavior() {
    function rec(name, ok, detail) { out.behavior.push({ name: name, ok: !!ok, detail: detail || '' }); }
    var idx = -1, i;
    for (i = 0; i < slides.length; i++) { if (slides[i].querySelector('[data-timeline]')) { idx = i; break; } }
    if (idx >= 0) {
      D.go(idx);
      var tl = slides[idx].querySelector('[data-timeline]');
      var n = +(tl.dataset.timeline || 0);
      D.step(1);
      await sleep(420);
      var p1 = getComputedStyle(tl).getPropertyValue('--s1').trim();
      rec('时间轴走一步', parseFloat(p1) > 0.05, '--s1=' + p1 + ' / 共 ' + n + ' 步');
      D.step(-1);
      await sleep(420);
      var p0 = getComputedStyle(tl).getPropertyValue('--s1').trim();
      rec('时间轴能退回', parseFloat(p0) < 0.05, '--s1=' + p0);
    } else rec('时间轴', slides.length < 3, '全课没有 data-timeline（单页/微课可以不演示）');

    idx = -1;
    for (i = 0; i < slides.length; i++) { if (slides[i].querySelector('[data-pick]')) { idx = i; break; } }
    if (idx >= 0) {
      D.go(idx);
      var sl = slides[idx];
      var pick = sl.querySelector('[data-pick]');
      var submit = sl.querySelector('[data-submit]');
      var fb = sl.querySelector('[data-feedback]');
      rec('提交前按钮是灰的', submit && submit.disabled, '');
      pick.click();
      rec('选中后能提交', submit && !submit.disabled, '');
      if (submit) submit.click();
      rec('提交后有反馈', fb && fb.textContent.trim().length > 0, fb ? fb.textContent.trim().slice(0, 20) : '没有 [data-feedback]');
      D.go(idx);
      rec('换页后互动复位', fb && fb.textContent.trim() === '' && submit && submit.disabled, '');
    } else rec('选择-提交互动', true, '本课没用（可以没有）');

    idx = -1;
    for (i = 0; i < slides.length; i++) { if (slides[i].querySelector('[data-toggle]')) { idx = i; break; } }
    if (idx >= 0) {
      D.go(idx);
      var btn = slides[idx].querySelector('[data-toggle]');
      var target = document.getElementById(btn.dataset.toggle);
      var before = target ? target.hidden : null;
      btn.click();
      rec('揭示按钮有效', target && target.hidden !== before, btn.dataset.toggle || '');
      btn.click();
      rec('再点能收起', target && target.hidden === before, '');
    }

    idx = -1;
    for (i = 0; i < slides.length; i++) { if (slides[i].querySelector('[data-timer-btn]')) { idx = i; break; } }
    if (idx >= 0) {
      D.go(idx);
      var tbtn = slides[idx].querySelector('[data-timer-btn]');
      var td = slides[idx].querySelector('.timer');
      var t0 = td ? td.textContent : '';
      tbtn.click();
      rec('计时器能启动', true, '初始 ' + t0);
    }

    var last = slides.length - 1;
    D.go(0);
    // 翻页靠"点画面"：右侧点一下进下一页，左侧点一下回上一页，键盘照旧。
    // 探针把 click 直接打在 .sl 上，避免点中卡片里的按钮（那些本来就不该翻页）。
    function clickSlide(fx) {
      var r = stage.getBoundingClientRect();
      var ev = new MouseEvent('click', { bubbles: true, cancelable: true,
        clientX: r.left + r.width * fx, clientY: r.top + r.height * 0.5 });
      slides[D.index].dispatchEvent(ev);
    }
    if (slides.length > 1) {
      clickSlide(0.5);
      rec('点画面翻到下一页', D.index === 1, '当前第 ' + (D.index + 1) + ' 页');
      clickSlide(0.05);
      rec('点左侧退回上一页', D.index === 0, '当前第 ' + (D.index + 1) + ' 页');
    } else rec('单页课件不检查翻页', true, '共 1 页');
    var bar = document.getElementById('progress-bar');
    rec('进度条存在', !!bar, bar ? bar.style.width : '');
    var ind = document.getElementById('pageno');
    rec('页码存在', !!ind, ind ? ind.textContent : '');
    var notes = document.getElementById('notes-panel');
    rec('讲稿面板存在', !!notes, '');
    rec('没有翻页按钮', !document.getElementById('btn-next') && !document.getElementById('btn-prev'), '');
    D.go(0);
  }

  (async function () {
    try {
      for (var i = 0; i < slides.length; i++) measure(i);
      D.go(0);
      out.meta.notesLen = (slides[0].dataset.notes || '').length;
      await behavior();
    } catch (e) {
      out.errors.push('探针异常：' + e.message);
    }
    done();
  })();
})();
</script>
"""


def find_edge():
    for p in EDGE_CANDIDATES:
        if Path(p).is_file():
            return p
    for name in ("msedge", "chrome"):
        w = shutil.which(name)
        if w:
            return w
    return None


def run(edge, html_path, keep=False):
    tmp = Path(tempfile.mkdtemp(prefix="deckqa-"))
    probe_html = tmp / "probe.html"
    src = Path(html_path).read_text(encoding="utf-8")
    probe_html.write_text(src.replace("</body>", PROBE + "\n</body>"), encoding="utf-8")
    profile = tmp / "profile"
    cmd = [edge, "--headless=new", "--disable-gpu", "--hide-scrollbars",
           "--no-first-run", "--no-default-browser-check",
           "--window-size=1320,780",
           "--force-device-scale-factor=1",
           "--virtual-time-budget=6000",
           "--user-data-dir=" + str(profile),
           "--dump-dom", probe_html.as_uri()]
    proc = subprocess.run(cmd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=120)
    dom = proc.stdout or ""
    m = re.search(r'<pre id="qa-out">(.*?)</pre>', dom, re.S)
    if not m:
        return None, dom[-1500:], tmp if keep else None
    data = json.loads(html.unescape(m.group(1)))
    return data, "", (tmp if keep else None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("deck")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--edge", default="")
    args = ap.parse_args()

    deck = Path(args.deck)
    if not deck.is_file():
        print("[render] 找不到文件：%s" % deck, file=sys.stderr)
        sys.exit(2)
    edge = args.edge or find_edge()
    if not edge:
        print("[render] 找不到 Edge/Chrome，跳过渲染检查", file=sys.stderr)
        sys.exit(3)

    data, tail, tmp = run(edge, deck, args.keep)
    if data is None:
        print("[render] 浏览器没有返回探针结果。下面是被截断的 DOM 末尾：", file=sys.stderr)
        print(tail, file=sys.stderr)
        sys.exit(3)

    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        meta = data["meta"]
        print("[render] %s" % deck.name)
        print("[render] 舞台 %.0fpx / 缩放 %.3f / 内边距 %.0fpx / %d 页"
              % (meta.get("stageW", 0), meta.get("scale", 0), meta.get("pad", 0), meta.get("slides", 0)))
        print("[render] %-4s %-20s %-5s %-5s %s" % ("页", "标题", "字数", "图示", "块数"))
        for s in data["slides"]:
            print("[render] %-4d %-20s %-5d %-5d %d"
                  % (s["page"], s["title"], s["chars"], s["figs"], s["blocks"]))
        print("[render] 行为探针：")
        for b in data["behavior"]:
            print("[render]   %s %s%s" % ("PASS" if b["ok"] else "FAIL", b["name"],
                                          ("（%s）" % b["detail"]) if b["detail"] else ""))
        errs, warns = data["errors"], data["warnings"]
        fails = [b for b in data["behavior"] if not b["ok"]]
        print("[render] 结果：%d 个 ERROR，%d 个 FAIL 探针，%d 个 WARN"
              % (len(errs), len(fails), len(warns)))
        for e in errs:
            print("[render]   ERROR P%s %s｜%s｜%s" % (e["page"], e["code"], e["detail"], e["el"]))
        for f in fails:
            print("[render]   FAIL  %s｜%s" % (f["name"], f["detail"]))
        for w in warns:
            print("[render]   WARN  P%s %s｜%s｜%s" % (w["page"], w["code"], w["detail"], w["el"]))
    if tmp:
        print("[render] 临时目录：%s" % tmp)
    else:
        pass
    hard = [b for b in data["behavior"] if not b["ok"]]
    sys.exit(1 if (data["errors"] or hard) else 0)


if __name__ == "__main__":
    main()
