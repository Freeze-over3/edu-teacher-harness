window.__ModuleLoader__.load({
	id: "@edu-harness/plugin-education-ui",
	factory: (require) => {
		var module = { exports: {} };
		var exports = module.exports;
		Object.defineProperty(exports, Symbol.toStringTag, { value: "Module" });
		const React = require("react");
		const ReactDOM = require("react-dom");
		const nativeH = React.createElement;
		const selectOptionText = (node) => {
			if (node == null || node === false) return "";
			if (Array.isArray(node)) return node.map(selectOptionText).join("");
			if (typeof node === "string" || typeof node === "number") return String(node);
			return node.props ? selectOptionText(node.props.children) : "";
		};
		const collectSelectOptions = (children, out = []) => {
			(children || []).forEach((node) => {
				if (node == null || node === false) return;
				if (Array.isArray(node)) { collectSelectOptions(node, out); return; }
				if (node.type === "option") {
					out.push({ value: String(node.props.value ?? ""), label: selectOptionText(node.props.children).trim() });
					return;
				}
				if (node.props && node.props.children) collectSelectOptions([].concat(node.props.children), out);
			});
			return out;
		};
		const h = (type, props, ...children) => {
			if (type === "select") {
				const options = collectSelectOptions(children);
				if (options.length > 0) {
					return nativeH(Combo, {
						...props,
						options,
						ariaLabel: (props && (props["aria-label"] || props.ariaLabel)) || "选择",
						onChange: (value) => { if (props && props.onChange) props.onChange({ target: { value } }); },
					});
				}
			}
			return nativeH(type, props, ...children);
		};
		const { useState, useEffect } = React;
		let FileTypeIcon = null;
		let fileSizeText = null;
		try {
			const primitives = require("@deepseek-ai/dsh-client-ui-primitives");
			FileTypeIcon = primitives.FileTypeIcon || null;
			fileSizeText = primitives.fileSizeText || null;
		} catch (ignored) { /* 插件运行环境未暴露 primitives 时退回内置字形 */ }

const CLASSROOM_CSS = "\n/* =========================================================\n   班主任工作台 · 白色科技感\n   ========================================================= */\n:root {\n  --bg: #f5f5f4;\n  --side: #fbfbfa;\n  --panel: #ffffff;\n  --ink: #171717;\n  --ink2: #5c5c5a;\n  --ink3: #9a9a97;\n  --line: #ececea;\n  --line2: #e2e2df;\n  --fill: #f3f3f2;\n  --fill2: #ebebea;\n  --blue: #2f7ff0;\n  --blue-soft: #e8f1fe;\n  --red: #e5483b;\n  --red-soft: #fdecea;\n  --amber: #e89a0c;\n  --amber-soft: #fdf3df;\n  --green: #1d9a57;\n  --green-soft: #e6f5ec;\n  --tag-bg: #f8eee8;\n  --tag-ink: #ad5136;\n  --r-xl: 20px;\n  --r-lg: 16px;\n  --r-md: 12px;\n  --r-sm: 8px;\n  --sh-card: 0 12px 40px rgba(0, 0, 0, .075), 0 2px 6px rgba(0, 0, 0, .04);\n  --sh-pop: 0 18px 60px rgba(0, 0, 0, .12), 0 3px 10px rgba(0, 0, 0, .05);\n  --font: \"PingFang SC\", \"HarmonyOS Sans SC\", \"MiSans\", \"Microsoft YaHei UI\", \"Microsoft YaHei\", \"Noto Sans CJK SC\", \"Source Han Sans SC\", system-ui, sans-serif;\n  --num: \"SF Pro Display\", \"Segoe UI Variable Display\", \"Segoe UI\", \"PingFang SC\", \"Microsoft YaHei\", sans-serif;\n  --side-w: 216px;\n  --rail-w: 300px;\n}\n* { box-sizing: border-box; }\nhtml, body { margin: 0; height: 100%; }\nbody { background: var(--bg); color: var(--ink); font-family: var(--font); font-size: 14px; line-height: 1.5; -webkit-font-smoothing: antialiased; overflow: hidden; }\nbutton, input, select, textarea { font: inherit; color: inherit; }\nbutton { cursor: pointer; border: 0; background: none; padding: 0; }\na { color: var(--blue); text-decoration: none; }\n:focus-visible { outline: 2px solid var(--blue); outline-offset: 2px; border-radius: 6px; }\n::selection { background: #d6e6fd; }\n.num { font-family: var(--num); font-variant-numeric: tabular-nums; }\n.muted { color: var(--ink3); }\n.sub { color: var(--ink2); }\n.hide { display: none !important; }\nsvg { display: block; }\n.ava .t-arm { display: none; }\nsvg.ava { border-radius: 50%; overflow: hidden; }\n.flabel svg, .ai-note svg { display: inline; vertical-align: -3px; }\n\n/* ---------- 框架 ---------- */\n.app { display: grid; grid-template-columns: var(--side-w) 1fr; position: fixed; inset: 0; }\n.app.with-rail { grid-template-columns: var(--side-w) 1fr var(--rail-w); }\n.side { background: var(--side); border-right: 1px solid var(--line); display: flex; flex-direction: column; padding: 18px 12px 12px; min-height: 0; }\n.main { position: relative; min-width: 0; min-height: 0; overflow: hidden; }\n.rail { min-height: 0; overflow-y: auto; padding: 22px 22px 22px 8px; }\n.app:not(.with-rail) .rail { display: none; }\n.app { grid-template-rows: minmax(0, 1fr); }\n.rail::-webkit-scrollbar, .scroll::-webkit-scrollbar { width: 8px; height: 8px; }\n.rail::-webkit-scrollbar-thumb, .scroll::-webkit-scrollbar-thumb { background: #dcdcda; border-radius: 8px; border: 2px solid var(--bg); }\n\n/* 侧边栏 */\n.brand { display: flex; align-items: center; gap: 9px; padding: 2px 8px 14px; }\n.brand-mark { width: 30px; height: 30px; flex: none; }\n.brand-name { font-size: 16px; font-weight: 700; letter-spacing: .2px; line-height: 1.15; }\n.brand-sub { font-size: 11px; color: var(--ink3); line-height: 1.3; }\n.search { position: relative; margin: 0 2px 12px; }\n.search input { width: 100%; height: 32px; border: 0; background: var(--fill); border-radius: 9px; padding: 0 10px 0 30px; font-size: 13px; outline: none; }\n.search input:focus { background: #fff; box-shadow: 0 0 0 1.5px var(--ink) inset; }\n.search svg { position: absolute; left: 10px; top: 9px; }\n.search-pop { position: absolute; left: 0; right: 0; top: 36px; background: #fff; border-radius: 12px; box-shadow: var(--sh-pop); padding: 6px; z-index: 40; max-height: 320px; overflow: auto; }\n.search-pop button { display: flex; width: 100%; align-items: center; gap: 8px; padding: 6px 8px; border-radius: 8px; text-align: left; font-size: 13px; }\n.search-pop button:hover, .search-pop button.on { background: var(--fill); }\n.nav-label { font-size: 12px; color: var(--ink3); padding: 14px 10px 6px; }\n.nav a, .nav button { display: flex; align-items: center; gap: 10px; height: 34px; padding: 0 10px; border-radius: 9px; color: var(--ink); font-size: 13.5px; width: 100%; text-align: left; }\n.nav a:hover, .nav button:hover { background: #f1f1ef; }\n.nav a.on { background: #ececea; font-weight: 600; }\n.nav .ico { width: 18px; height: 18px; flex: none; display: grid; place-items: center; }\n.nav .cnt { margin-left: auto; font-size: 11.5px; color: var(--ink3); }\n.recent { display: flex; flex-direction: column; gap: 1px; }\n.recent button { font-size: 12.5px; color: var(--ink2); height: 30px; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; display: block; line-height: 30px; }\n.side-foot { margin-top: auto; padding-top: 10px; }\n.me { display: flex; align-items: center; gap: 9px; padding: 8px; border-radius: 10px; width: 100%; text-align: left; }\n.me:hover { background: #f1f1ef; }\n.me .ava { border-radius: 50%; }\n.me-name { font-size: 13px; font-weight: 600; line-height: 1.2; }\n.me-sub { font-size: 11.5px; color: var(--ink3); line-height: 1.2; }\n.me .gear { margin-left: auto; color: var(--ink3); }\n.sign { font-size: 10.5px; letter-spacing: .3px; color: #c2c2bf; padding: 8px 10px 0; font-family: var(--num); white-space: nowrap; }\n\n/* ---------- 通用组件 ---------- */\n.btn { display: inline-flex; align-items: center; justify-content: center; gap: 6px; height: 34px; padding: 0 16px; border-radius: 999px; font-size: 13px; font-weight: 500; white-space: nowrap; transition: background .15s, transform .1s; }\n.btn:active { transform: scale(.98); }\n.btn-dark { background: var(--ink); color: #fff; }\n.btn-dark:hover { background: #333; }\n.btn-light { background: #fff; color: var(--ink); box-shadow: 0 0 0 1px var(--line2) inset; }\n.btn-light:hover { background: var(--fill); }\n.btn-ghost { color: var(--ink2); }\n.btn-ghost:hover { background: var(--fill); color: var(--ink); }\n.btn-red { background: var(--red); color: #fff; }\n.btn-sm { height: 28px; padding: 0 12px; font-size: 12.5px; }\n.btn-xs { height: 24px; padding: 0 9px; font-size: 12px; }\n.btn-icon { width: 34px; padding: 0; }\n.btn[disabled] { opacity: .45; pointer-events: none; }\n.tag { display: inline-flex; align-items: center; height: 22px; padding: 0 8px; border-radius: 6px; background: var(--tag-bg); color: var(--tag-ink); font-size: 12px; white-space: nowrap; }\n.tag.gray { background: var(--fill); color: var(--ink2); }\n.tag.blue { background: var(--blue-soft); color: #1f63c7; }\n.tag.red { background: var(--red-soft); color: #c23a2e; }\n.tag.amber { background: var(--amber-soft); color: #a86c00; }\n.tag.green { background: var(--green-soft); color: #167a45; }\n.tags { display: flex; flex-wrap: wrap; gap: 6px; }\n.seg { display: inline-flex; background: var(--fill); border-radius: 999px; padding: 3px; gap: 2px; }\n.seg button { height: 28px; padding: 0 14px; border-radius: 999px; font-size: 13px; color: var(--ink2); white-space: nowrap; }\n.seg button:hover { color: var(--ink); }\n.seg button.on { background: var(--ink); color: #fff; font-weight: 500; }\n.seg.light button.on { background: #fff; color: var(--ink); box-shadow: 0 1px 3px rgba(0, 0, 0, .1); }\n.field { display: flex; flex-direction: column; gap: 6px; margin-bottom: 14px; min-width: 0; }\n.field > label, .flabel { font-size: 13px; color: var(--ink); font-weight: 500; }\n.field > label .req { color: var(--red); margin-left: 2px; }\n.field .hint { font-size: 12px; color: var(--ink3); }\n.inp, .sel, .ta { width: 100%; border: 0; background: var(--fill); border-radius: 9px; padding: 0 12px; height: 38px; font-size: 13.5px; outline: none; transition: box-shadow .15s, background .15s; }\n.ta { padding: 10px 12px; height: auto; min-height: 84px; resize: vertical; line-height: 1.6; }\n.inp:focus, .sel:focus, .ta:focus { background: #fff; box-shadow: 0 0 0 1.5px var(--ink) inset; }\n.sel { appearance: none; -webkit-appearance: none; background-image: url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='10' height='6'%3E%3Cpath d='M1 1l4 4 4-4' fill='none' stroke='%239a9a97' stroke-width='1.5'/%3E%3C/svg%3E\"); background-repeat: no-repeat; background-position: right 12px center; padding-right: 30px; }\n.row2 { display: grid; grid-template-columns: 1fr 1fr; gap: 0 14px; }\n.row3 { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 0 14px; }\n.chk { display: inline-flex; align-items: center; gap: 7px; font-size: 13px; cursor: pointer; user-select: none; }\n.chk input { width: 16px; height: 16px; accent-color: var(--ink); margin: 0; }\n.chips { display: flex; flex-wrap: wrap; gap: 6px; }\n.chips button { height: 28px; padding: 0 11px; border-radius: 999px; background: var(--fill); font-size: 12.5px; color: var(--ink2); }\n.chips button:hover { color: var(--ink); background: var(--fill2); }\n.chips button.on { background: var(--ink); color: #fff; }\n.hr { height: 1px; background: var(--line); margin: 16px 0; }\n.empty { text-align: center; padding: 34px 12px; color: var(--ink3); font-size: 13px; }\n.empty .ava { margin: 0 auto 8px; opacity: .35; }\n.kbd { font-family: var(--num); font-size: 11px; padding: 1px 5px; border-radius: 4px; background: var(--fill); color: var(--ink2); }\n\n/* ---------- 页面通用 ---------- */\n.page { height: 100%; overflow-y: auto; padding: 26px 34px 40px; }\n.page-head { display: flex; align-items: center; gap: 14px; margin-bottom: 20px; min-height: 36px; flex-wrap: wrap; }\n.page-title { font-size: 20px; font-weight: 700; margin: 0; letter-spacing: .2px; }\n.page-desc { font-size: 13px; color: var(--ink3); }\n.page-head .grow { flex: 1; }\n.panel { background: var(--panel); border-radius: var(--r-lg); padding: 20px; box-shadow: 0 0 0 1px var(--line); }\n.panel-title { font-size: 15px; font-weight: 600; margin: 0 0 2px; }\n.panel-sub { font-size: 12.5px; color: var(--ink3); margin: 0 0 14px; }\n.grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }\n.grid3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; }\n\n/* ---------- 教室页 ---------- */\n.class-page { position: absolute; inset: 0; }\n.stage { position: absolute; inset: 0; overflow: hidden; cursor: default; }\n.stage.panning { cursor: grabbing; }\n.stage-inner { position: absolute; left: 0; top: 0; transform-origin: 0 0; will-change: transform; }\n.class-title { position: absolute; left: 50%; top: 18px; transform: translateX(-50%); font-size: 17px; font-weight: 700; z-index: 5; pointer-events: none; white-space: nowrap; text-shadow: 0 0 6px var(--bg), 0 0 12px var(--bg); }\n.class-title small { font-weight: 400; color: var(--ink3); font-size: 12.5px; margin-left: 8px; }\n.top-tools { position: absolute; right: 16px; top: 12px; z-index: 6; display: flex; gap: 8px; align-items: center; }\n.zoom { display: inline-flex; background: #fff; border-radius: 999px; box-shadow: 0 0 0 1px var(--line2); }\n.zoom button { width: 32px; height: 32px; display: grid; place-items: center; color: var(--ink2); border-radius: 999px; }\n.zoom button:hover { color: var(--ink); background: var(--fill); }\n.zoom button.zoom-fit { width: auto; padding: 0 10px; font-size: 12.5px; }\n/* 全屏按钮：固定在窗口最右上角 */\n.fs-global { position: fixed; top: 12px; right: 16px; z-index: 55; box-shadow: 0 0 0 1px var(--line2) inset, 0 2px 8px rgba(0, 0, 0, .04); }\n.page-head { padding-right: 96px; }\n.thread-head { padding-right: 128px !important; }\n.app.with-rail .rail { padding-top: 56px; }.scene-svg .wm { font-size: 9.5px; fill: #c4c4c1; letter-spacing: .4px; font-family: var(--num); pointer-events: none; }\n.scene-svg .zone-lbl { font-size: 11.5px; fill: #b0b0ad; letter-spacing: 2px; font-weight: 500; pointer-events: none; }\n.scene-svg .wall-board[data-sact] { cursor: pointer; }\n.scene-svg .wall-board[data-sact]:hover rect:nth-child(2) { stroke: #c9c9c6; }\n.dock { position: absolute; left: 50%; bottom: 18px; transform: translateX(-50%); z-index: 6; display: flex; flex-direction: column; align-items: center; gap: 10px; }\n.dock .seg { background: #fff; box-shadow: var(--sh-card), 0 0 0 1px var(--line); padding: 4px; }\n.dock .seg button { height: 32px; padding: 0 16px; font-size: 13.5px; display: inline-flex; align-items: center; gap: 6px; }\n.subbar { background: #fff; border-radius: 14px; box-shadow: var(--sh-card), 0 0 0 1px var(--line); padding: 7px 8px 7px 14px; display: flex; align-items: center; gap: 10px; font-size: 13px; white-space: nowrap; animation: pop .18s ease-out; }\n.subbar .sel { height: 30px; width: auto; font-size: 13px; }\n.subbar .inp { height: 30px; width: auto; font-size: 13px; }\n.subbar .dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; margin-right: 4px; }\n.legend-ramp { display: inline-flex; align-items: center; gap: 6px; color: var(--ink3); font-size: 12px; }\n.legend-ramp i { display: inline-block; width: 14px; height: 10px; border-radius: 3px; }\n@keyframes pop { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }\n\n/* 场景 SVG 内样式 */\n.scene-svg { overflow: visible; user-select: none; }\n.scene-svg text { font-family: var(--font); }\n.scene-svg .lbl { font-size: 13px; fill: #3b3b3a; font-weight: 500; paint-order: stroke; stroke: #fff; stroke-width: 3px; stroke-linejoin: round; pointer-events: none; }\n.scene-svg .plate { font-size: 11px; fill: #5c5c5a; font-weight: 500; }\n.scene-svg .seatno { font-size: 9.5px; fill: #a3a3a0; font-family: var(--num); }\n.seat { cursor: pointer; }\n.seat .hit { fill: transparent; }\n.seat:hover .hit { fill: rgba(47, 127, 240, .05); }\n.seat .stu { transition: opacity .3s; }\n.seat .stu-in { transition: opacity .35s, transform .35s; }\n.seat .face { opacity: 0; transition: opacity .18s; }\n.seat .head { transition: transform .25s cubic-bezier(.3, 1.4, .6, 1); }\n.seat .arm { opacity: 0; transform: translateY(16px) scaleY(.3); transform-origin: 14px 16px; transition: opacity .2s, transform .3s cubic-bezier(.3, 1.4, .6, 1); }\n.seat .zz { opacity: 0; }\n.seat:hover .face, .seat.turn .face { opacity: 1; }\n.seat:hover .head, .seat.turn .head { transform: translateY(-3px); }\n.seat.hand .arm { opacity: 1; transform: none; }\n.seat.sleep .head { transform: translateY(4px) rotate(-10deg); }\n.seat.sleep .zz { opacity: 1; animation: zz 2.2s ease-in-out infinite; }\n.seat.ghost .stu-in { opacity: .16; }\n.seat.ghost:hover .stu-in { opacity: .35; }\n.seat.dim .stu-in, .seat.dim .desk-g, .seat.dim .lbl { opacity: .35; }\n.seat.empty .add { opacity: 0; transition: opacity .15s; }\n.seat.empty:hover .add, .seat.empty.show-add .add { opacity: 1; }\n.seat.drop-on .hit { fill: rgba(47, 127, 240, .12); stroke: var(--blue); stroke-width: 1.5; stroke-dasharray: 4 4; }\n.seat.dragging { opacity: .35; }\n.seat.picked .hit { fill: rgba(47, 127, 240, .10); stroke: var(--blue); stroke-width: 2; }\n.seat .tint { mix-blend-mode: multiply; pointer-events: none; opacity: .6; }\n.stage.picking .seat:not(.picked) { opacity: .42; transition: opacity .25s; }\n.stage.picking .seat.picked .hit { fill: rgba(47, 127, 240, .14); stroke: var(--blue); stroke-width: 2; }\n@keyframes zz { 0%, 100% { transform: translateY(0); opacity: .9; } 50% { transform: translateY(-4px); opacity: .5; } }\n.badge .badge-bg { fill: var(--ink); }\n.badge .badge-tx { fill: #fff; font-size: 10.5px; font-weight: 600; font-family: var(--num); }\n.badge.light .badge-bg { fill: #fff; stroke: #dcdcda; }\n.badge.light .badge-tx { fill: var(--ink); }\n.badge.up .badge-bg { fill: var(--green); }\n.badge.down .badge-bg { fill: var(--red); }\n.chip .chip-bg { fill: #fff; stroke: #e1e1df; }\n.chip .chip-tx { font-size: 11px; font-weight: 600; fill: var(--ink2); }\n.chip.amber .chip-bg { fill: #fff6e3; stroke: #f3d28d; } .chip.amber .chip-tx { fill: #a86c00; }\n.chip.red .chip-bg { fill: #fdecea; stroke: #f2b2ab; } .chip.red .chip-tx { fill: #c23a2e; }\n.chip.blue .chip-bg { fill: #e8f1fe; stroke: #a9c9f6; } .chip.blue .chip-tx { fill: #1f63c7; }\n.teacher { cursor: pointer; }\n.teacher .t-arm { opacity: 0; transform: rotate(40deg); transform-origin: 30px 44px; transition: opacity .2s, transform .45s cubic-bezier(.3, 1.4, .6, 1); }\n.teacher.point .t-arm { opacity: 1; transform: none; }\n.teacher .t-head { transition: transform .3s; }\n.teacher:hover .t-head { transform: translateY(-3px); }\n.teacher .t-pupil { transition: transform .4s; }\n.float-pt { font-family: var(--num); font-weight: 700; font-size: 18px; animation: floatUp 1.1s ease-out forwards; pointer-events: none; }\n@keyframes floatUp { 0% { transform: translateY(0); opacity: 0; } 15% { opacity: 1; } 100% { transform: translateY(-38px); opacity: 0; } }\n.spot { pointer-events: none; transition: transform .12s linear; }\n.enter .seat .stu-in { animation: enter .5s both; }\n@keyframes enter { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }\n\n/* 悬浮信息卡 */\n.hcard { position: fixed; z-index: 60; width: 300px; background: #fff; border-radius: 16px; box-shadow: var(--sh-pop); padding: 16px 18px 14px; opacity: 0; transform: translateY(6px); transition: opacity .15s, transform .15s; pointer-events: none; }\n.hcard.on { opacity: 1; transform: none; pointer-events: auto; }\n.hcard::after { content: \"\"; position: absolute; left: var(--ax, 50%); width: 14px; height: 14px; background: #fff; transform: translateX(-50%) rotate(45deg); border-radius: 2px; }\n.hcard.below::after { top: -6px; }\n.hcard.above::after { bottom: -6px; }\n.hc-head { display: flex; gap: 12px; align-items: center; padding-bottom: 12px; border-bottom: 1px solid var(--line); }\n.hc-head .ava { flex: none; border-radius: 50%; box-shadow: 0 0 0 1px var(--line); }\n.hc-name { font-size: 17px; font-weight: 700; line-height: 1.25; }\n.hc-role { font-size: 12.5px; color: var(--ink2); }\n.hc-status { font-size: 12px; color: var(--ink3); display: flex; align-items: center; gap: 4px; margin-top: 1px; }\n.hc-status i { width: 7px; height: 7px; border-radius: 50%; background: var(--green); display: inline-block; }\n.hc-sec { margin-top: 10px; }\n.hc-k { font-size: 12px; color: var(--ink3); margin-bottom: 3px; }\n.hc-v { font-size: 13px; color: #333; line-height: 1.55; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }\n.hc-stats { display: grid; grid-template-columns: repeat(3, 1fr); margin-top: 12px; background: var(--fill); border-radius: 10px; padding: 8px 0; text-align: center; }\n.hc-stats b { display: block; font-size: 15px; font-family: var(--num); font-weight: 650; }\n.hc-stats span { font-size: 11px; color: var(--ink3); }\n.hc-act { display: flex; gap: 6px; margin-top: 12px; }\n.hc-act .btn { flex: 1; }\n\n/* 点评浮层 */\n.pop { position: fixed; z-index: 62; background: #fff; border-radius: 14px; box-shadow: var(--sh-pop); padding: 12px; width: 286px; animation: pop .15s ease-out; }\n.pop-title { font-size: 13px; font-weight: 600; margin-bottom: 8px; display: flex; align-items: center; gap: 8px; }\n.pop .chips button.plus { background: var(--green-soft); color: #167a45; }\n.pop .chips button.minus { background: var(--red-soft); color: #c23a2e; }\n\n.empty-class { position: absolute; left: 50%; top: 56%; transform: translate(-50%, -50%); z-index: 7; background: #fff; border-radius: 18px; box-shadow: var(--sh-pop); padding: 18px 22px 18px 18px; display: flex; gap: 14px; align-items: center; animation: pop .25s ease-out; }\n\n/* 随机点名 */\n.pick-card { position: absolute; left: 50%; top: 64px; transform: translateX(-50%); z-index: 8; background: #fff; border-radius: 18px; box-shadow: var(--sh-pop); padding: 14px 22px 14px 14px; display: flex; align-items: center; gap: 14px; animation: pop .25s ease-out; }\n.pick-card .nm { font-size: 26px; font-weight: 800; letter-spacing: 2px; line-height: 1.1; }\n.pick-card .ava { border-radius: 50%; }\n\n/* 右侧栏 */\n.rail-sec { padding: 0 0 18px; margin-bottom: 18px; border-bottom: 1px solid var(--line); }\n.rail-sec:last-child { border-bottom: 0; }\n.rail-k { font-size: 12px; color: var(--ink3); margin-bottom: 4px; display: flex; align-items: center; justify-content: space-between; }\n.rail-k a, .rail-k button { font-size: 12px; color: var(--ink2); }\n.rail-k a:hover, .rail-k button:hover { color: var(--ink); }\n.rail-big { font-size: 22px; font-weight: 700; font-family: var(--num); letter-spacing: -.3px; line-height: 1.2; }\n.rail-big small { font-size: 13px; font-weight: 500; color: var(--ink3); margin-left: 2px; }\n.rail-date { font-size: 17px; font-weight: 700; }\n.trio { display: grid; grid-template-columns: repeat(3, 1fr); background: #fff; border-radius: 14px; box-shadow: 0 0 0 1px var(--line); padding: 12px 0; margin-top: 10px; }\n.trio > div { text-align: center; position: relative; }\n.trio > div + div::before { content: \"\"; position: absolute; left: 0; top: 8px; bottom: 8px; width: 1px; background: var(--line); }\n.trio b { display: block; font-size: 18px; font-family: var(--num); font-weight: 650; line-height: 1.3; }\n.trio span { font-size: 11.5px; color: var(--ink3); }\n.attbar { display: flex; height: 6px; border-radius: 6px; overflow: hidden; background: var(--fill); margin: 8px 0 6px; gap: 2px; }\n.attbar i { display: block; height: 100%; }\n.mini-list { display: flex; flex-direction: column; gap: 2px; margin-top: 6px; }\n.mini-item { display: flex; align-items: center; gap: 9px; padding: 6px 6px; border-radius: 10px; font-size: 13px; width: 100%; text-align: left; }\n.mini-item:hover { background: #ededeb; }\n.mini-item .ava { border-radius: 50%; flex: none; }\n.mini-item .grow { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }\n.mini-item .r { font-size: 12px; color: var(--ink3); white-space: nowrap; }\n.todo { display: flex; align-items: flex-start; gap: 9px; padding: 6px 4px; font-size: 13px; border-radius: 8px; }\n.todo:hover { background: #ededeb; }\n.todo input { margin-top: 3px; accent-color: var(--ink); width: 15px; height: 15px; flex: none; }\n.todo.done span { color: var(--ink3); text-decoration: line-through; }\n.todo .x { margin-left: auto; color: var(--ink3); opacity: 0; font-size: 15px; line-height: 1; padding: 2px 4px; }\n.todo:hover .x { opacity: 1; }\n.todo-add { display: flex; gap: 6px; margin-top: 6px; }\n.todo-add .inp { height: 32px; font-size: 13px; background: #ebebea; }\n.feed { display: flex; flex-direction: column; gap: 9px; margin-top: 8px; }\n.feed-item { display: flex; gap: 8px; font-size: 12.5px; line-height: 1.45; }\n.feed-item .d { flex: none; width: 34px; font-family: var(--num); color: var(--ink3); font-size: 11.5px; padding-top: 1px; }\n.feed-item .pt { font-family: var(--num); font-weight: 650; }\n.feed-item .pt.up { color: var(--green); } .feed-item .pt.dn { color: var(--red); }\n.privacy { display: flex; gap: 8px; align-items: center; font-size: 12px; color: var(--ink3); background: #fff; border-radius: 12px; padding: 10px 12px; box-shadow: 0 0 0 1px var(--line); }\n.privacy button { color: var(--ink); font-weight: 500; margin-left: auto; font-size: 12px; }\n.rail-toggle { display: none; }\n\n/* ---------- 抽屉 / 弹窗 ---------- */\n.mask { position: fixed; inset: 0; background: rgba(20, 20, 20, .22); z-index: 80; animation: fade .18s; }\n@keyframes fade { from { opacity: 0; } to { opacity: 1; } }\n.modal { position: fixed; left: 50%; top: 50%; transform: translate(-50%, -50%); z-index: 81; background: #fff; border-radius: 18px; box-shadow: var(--sh-pop); width: min(520px, calc(100vw - 32px)); max-height: calc(100vh - 48px); display: flex; flex-direction: column; animation: mpop .2s ease-out; }\n.modal.wide { width: min(760px, calc(100vw - 32px)); }\n@keyframes mpop { from { opacity: 0; transform: translate(-50%, -48%) scale(.98); } to { opacity: 1; transform: translate(-50%, -50%); } }\n.modal-head { padding: 20px 22px 6px; display: flex; align-items: center; }\n.modal-title { font-size: 16px; font-weight: 700; }\n.modal-x { margin-left: auto; width: 28px; height: 28px; border-radius: 8px; display: grid; place-items: center; color: var(--ink3); }\n.modal-x:hover { background: var(--fill); color: var(--ink); }\n.modal-body { padding: 12px 22px 8px; overflow-y: auto; }\n.modal-foot { padding: 12px 22px 20px; display: flex; justify-content: flex-end; gap: 8px; }\n.drawer { position: fixed; right: 0; top: 0; bottom: 0; width: min(760px, 100vw); background: var(--bg); z-index: 81; box-shadow: var(--sh-pop); display: flex; flex-direction: column; animation: slide .24s cubic-bezier(.2, .8, .2, 1); }\n@keyframes slide { from { transform: translateX(40px); opacity: 0; } to { transform: none; opacity: 1; } }\n.drawer-body { flex: 1; overflow-y: auto; padding: 0 28px 32px; }\n.dr-hero { display: flex; gap: 18px; align-items: center; padding: 24px 28px 18px; position: relative; }\n.dr-hero .ava { border-radius: 50%; background: #fff; box-shadow: 0 0 0 1px var(--line); flex: none; }\n.dr-name { font-size: 24px; font-weight: 800; line-height: 1.2; display: flex; align-items: center; gap: 10px; }\n.dr-meta { font-size: 13px; color: var(--ink2); margin-top: 3px; }\n.dr-tools { position: absolute; right: 22px; top: 20px; display: flex; gap: 6px; }\n.tabs { display: flex; gap: 22px; border-bottom: 1px solid var(--line2); margin: 0 28px; }\n.tabs button { height: 40px; font-size: 14px; color: var(--ink3); position: relative; }\n.tabs button.on { color: var(--ink); font-weight: 600; }\n.tabs button.on::after { content: \"\"; position: absolute; left: 0; right: 0; bottom: -1px; height: 2px; background: var(--ink); border-radius: 2px; }\n.kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin: 18px 0 14px; }\n.kpi { background: #fff; border-radius: 14px; padding: 12px 14px; box-shadow: 0 0 0 1px var(--line); }\n.kpi .k { font-size: 12px; color: var(--ink3); }\n.kpi .v { font-size: 22px; font-weight: 700; font-family: var(--num); line-height: 1.25; letter-spacing: -.3px; }\n.kpi .v small { font-size: 12.5px; color: var(--ink3); font-weight: 500; margin-left: 2px; }\n.kpi .d { font-size: 12px; margin-top: 1px; }\n.up { color: var(--green); } .dn { color: var(--red); }\n.info-grid { display: grid; grid-template-columns: 96px 1fr; gap: 9px 14px; font-size: 13.5px; }\n.info-grid .k { color: var(--ink3); }\n.timeline { position: relative; padding-left: 18px; }\n.timeline::before { content: \"\"; position: absolute; left: 5px; top: 6px; bottom: 6px; width: 1.5px; background: var(--line2); }\n.tl-item { position: relative; padding: 0 0 14px; }\n.tl-item::before { content: \"\"; position: absolute; left: -17px; top: 6px; width: 9px; height: 9px; border-radius: 50%; background: #fff; box-shadow: 0 0 0 2px var(--ink); }\n.tl-item.t-表扬::before, .tl-item.t-获奖::before { box-shadow: 0 0 0 2px var(--green); }\n.tl-item.t-提醒::before { box-shadow: 0 0 0 2px var(--red); }\n.tl-item.t-家访::before { box-shadow: 0 0 0 2px var(--blue); }\n.tl-top { font-size: 12px; color: var(--ink3); display: flex; gap: 8px; align-items: center; }\n.tl-txt { font-size: 13.5px; margin-top: 2px; }\n.tl-item .del { opacity: 0; color: var(--ink3); font-size: 12px; }\n.tl-item:hover .del { opacity: 1; }\n.cmt { background: #fff; border-radius: 12px; padding: 12px 14px; box-shadow: 0 0 0 1px var(--line); font-size: 13.5px; line-height: 1.7; margin-bottom: 10px; }\n.cmt-meta { font-size: 12px; color: var(--ink3); display: flex; gap: 8px; margin-bottom: 4px; align-items: center; }\n.cmt-meta .grow { flex: 1; }\n\n/* ---------- 表格 ---------- */\n.tbl-wrap { background: #fff; border-radius: 16px; box-shadow: 0 0 0 1px var(--line); overflow: auto; }\n.drawer .edu-student-scores { font-size: 14px; }\n.drawer .edu-student-scores th { padding: 13px 14px; font-size: 12px; color: var(--ink3); font-weight: 400; border: 0; border-bottom: 1px solid var(--line); }\n.drawer .edu-student-scores td { padding: 15px 14px; border: 0; border-bottom: 1px solid #f3f3f1; }\n.drawer .edu-student-scores td:first-child { font-size: 14px; font-weight: 650; color: var(--ink); }\n.drawer .edu-student-scores .exam-date { display: block; margin-top: 2px; font-size: 11.5px; font-weight: 400; color: var(--ink3); }\n.drawer .edu-student-scores td.c.num { font-size: 14px; color: var(--ink); }\n.drawer .edu-student-scores .edu-score-total { font-weight: 700; }\n.drawer .edu-student-scores .edu-score-rank { color: var(--ink2); }\n.drawer .edu-student-scores tbody tr:hover td { background: #fafaf9; }\n.tbl { width: 100%; border-collapse: collapse; font-size: 13px; }\n.tbl th { text-align: left; font-weight: 500; color: var(--ink3); font-size: 12px; padding: 10px 12px; border-bottom: 1px solid var(--line); white-space: nowrap; background: #fff; position: sticky; top: 0; z-index: 1; }\n.tbl th.sortable { cursor: pointer; }\n.tbl th.sortable:hover { color: var(--ink); }\n.tbl td { padding: 8px 12px; border-bottom: 1px solid #f2f2f0; white-space: nowrap; }\n.tbl tr:last-child td { border-bottom: 0; }\n.tbl tbody tr:hover td { background: #fafaf9; }\n.tbl tr.click { cursor: pointer; }\n.tbl .r { text-align: right; }\n.tbl .c { text-align: center; }\n.tbl .nm { display: flex; align-items: center; gap: 9px; font-weight: 500; }\n.tbl .nm .ava { border-radius: 50%; }\n.tbl .ops { opacity: 0; } .tbl tr:hover .ops { opacity: 1; }\n.filterbar { display: flex; gap: 10px; align-items: center; margin-bottom: 14px; flex-wrap: wrap; }\n.filterbar .inp { width: 220px; height: 34px; background: #fff; box-shadow: 0 0 0 1px var(--line2) inset; }\n\n/* 成绩录入表 */\n.score-layout { display: grid; grid-template-columns: 260px 1fr; gap: 18px; align-items: start; }\n.exam-list { display: flex; flex-direction: column; gap: 8px; }\n.exam-item { background: #fff; border-radius: 14px; padding: 12px 14px; box-shadow: 0 0 0 1px var(--line); text-align: left; width: 100%; }\n.exam-item:hover { box-shadow: 0 0 0 1px var(--line2), 0 4px 14px rgba(0, 0, 0, .04); }\n.exam-item.on { box-shadow: 0 0 0 1.5px var(--ink); }\n.exam-item .t { font-weight: 600; font-size: 14px; display: flex; align-items: center; gap: 6px; }\n.exam-item .m { font-size: 12px; color: var(--ink3); margin-top: 2px; }\n.prog { height: 4px; background: var(--fill); border-radius: 4px; margin-top: 8px; overflow: hidden; }\n.prog i { display: block; height: 100%; background: var(--ink); border-radius: 4px; }\n.grid-tbl td.cell { padding: 0; }\n.grid-tbl input { width: 100%; min-width: 64px; height: 34px; border: 0; background: transparent; text-align: center; font-family: var(--num); font-size: 13.5px; outline: none; border-radius: 0; }\n.grid-tbl input:focus { background: var(--blue-soft); box-shadow: 0 0 0 1.5px var(--blue) inset; }\n.grid-tbl input.bad { color: var(--red); background: var(--red-soft); }\n.grid-tbl input.miss { color: var(--amber); }\n.grid-tbl input.low { color: var(--red); }\n.grid-tbl th small { color: var(--ink3); font-weight: 400; }\n.grid-tbl td.tot { font-family: var(--num); font-weight: 600; text-align: center; }\n.grid-tbl td.rk { font-family: var(--num); color: var(--ink2); text-align: center; }\n.paste-hint { font-size: 12.5px; color: var(--ink2); background: #fff; border-radius: 12px; padding: 10px 14px; box-shadow: 0 0 0 1px var(--line); margin-bottom: 12px; display: flex; gap: 10px; align-items: center; }\n\n/* ---------- 图表 ---------- */\n.chart { position: relative; }\n.chart svg text { font-family: var(--num); }\n.chart .ax { fill: #8b8a85; font-size: 11px; }\n.chart .ax-cn { fill: #8b8a85; font-size: 11.5px; font-family: var(--font); }\n.chart .lab { fill: var(--ink); font-size: 11.5px; font-weight: 600; }\n.chart .grid { stroke: #ecebe6; }\n.chart .base { stroke: #cfcec7; }\n.chart .hot { cursor: default; }\n.chart .hot:hover + .mk, .chart .mk.on { stroke-width: 3; }\n.legend { display: flex; gap: 16px; font-size: 12px; color: var(--ink2); margin-top: 6px; flex-wrap: wrap; }\n.legend span { display: inline-flex; align-items: center; gap: 6px; }\n.legend i { width: 14px; height: 3px; border-radius: 2px; display: inline-block; }\n.legend i.sq { width: 10px; height: 10px; border-radius: 3px; }\n.tip { position: fixed; z-index: 90; pointer-events: none; background: #fff; color: var(--ink); border-radius: 10px; box-shadow: var(--sh-pop); padding: 8px 11px; font-size: 12.5px; line-height: 1.55; opacity: 0; transition: opacity .1s; max-width: 260px; }\n.tip.on { opacity: 1; }\n.tip b { font-weight: 650; }\n.tip .tk { color: var(--ink3); }\n.stat-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 12px; margin-bottom: 16px; }\n.small-mult { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px 18px; }\n.sm-cell .t { font-size: 12.5px; font-weight: 600; display: flex; justify-content: space-between; }\n.sm-cell .t span { font-weight: 400; color: var(--ink3); font-family: var(--num); }\n.warn-list { display: flex; flex-direction: column; gap: 6px; }\n\n/* ---------- AI 助手 ---------- */\n.ai-page { height: 100%; display: flex; flex-direction: column; }\n.ai-home { flex: 1; overflow-y: auto; padding: 48px 34px 40px; }\n.ai-wrap { max-width: 860px; margin: 0 auto; }\n.ai-hello { display: flex; align-items: center; gap: 14px; margin-bottom: 22px; }\n.ai-hello .ava { border-radius: 50%; }\n.ai-hello h1 { font-size: 26px; margin: 0; font-weight: 800; letter-spacing: .3px; }\n.ai-hello p { margin: 0; color: var(--ink2); font-size: 13.5px; display: flex; align-items: center; gap: 6px; }\n.composer { background: #fff; border-radius: 18px; box-shadow: 0 0 0 1px var(--line), 0 6px 24px rgba(0, 0, 0, .04); padding: 14px 16px 12px; }\n.composer textarea { width: 100%; border: 0; outline: none; resize: none; min-height: 72px; max-height: 220px; font-size: 14.5px; line-height: 1.6; background: transparent; }\n.composer-bar { display: flex; align-items: center; gap: 8px; margin-top: 6px; flex-wrap: wrap; }\n.composer-bar .grow { flex: 1; }\n.ctx-chip { display: inline-flex; align-items: center; gap: 5px; height: 28px; padding: 0 11px; border-radius: 999px; background: var(--fill); font-size: 12.5px; color: var(--ink2); }\n.ctx-chip:hover { color: var(--ink); background: var(--fill2); }\n.ctx-chip.on { background: var(--ink); color: #fff; }\n.send { width: 34px; height: 34px; border-radius: 50%; background: var(--ink); color: #fff; display: grid; place-items: center; flex: none; }\n.send:hover { background: #333; }\n.send[disabled] { background: #cfcfcd; }\n.api-pill { display: inline-flex; align-items: center; gap: 6px; font-size: 12px; color: var(--ink2); background: #fff; border-radius: 999px; padding: 4px 10px; box-shadow: 0 0 0 1px var(--line2); }\n.api-pill i { width: 7px; height: 7px; border-radius: 50%; background: #c9c9c6; }\n.api-pill.ok i { background: var(--green); }\n.tpl-tabs { display: flex; gap: 18px; margin: 26px 0 12px; font-size: 13px; }\n.tpl-tabs button { color: var(--ink3); }\n.tpl-tabs button.on { color: var(--ink); font-weight: 600; }\n.tpl-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }\n.tpl { background: #fff; border-radius: 14px; padding: 14px 16px; text-align: left; box-shadow: 0 0 0 1px var(--line); transition: box-shadow .15s, transform .15s; min-height: 92px; display: flex; flex-direction: column; }\n.tpl:hover { box-shadow: 0 0 0 1px var(--line2), 0 8px 24px rgba(0, 0, 0, .06); transform: translateY(-1px); }\n.tpl .t { font-size: 14px; font-weight: 600; display: flex; align-items: center; gap: 8px; }\n.tpl .t i { width: 20px; height: 20px; border-radius: 6px; display: grid; place-items: center; font-style: normal; flex: none; }\n.tpl .d { font-size: 12.5px; color: var(--ink3); margin-top: 6px; line-height: 1.55; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }\n.ai-thread { flex: 1; overflow-y: auto; padding: 20px 34px 10px; }\n.ai-thread .ai-wrap { max-width: 820px; }\n.thread-head { display: flex; align-items: center; gap: 10px; padding: 18px 34px 0; }\n.thread-head .t { font-size: 15px; font-weight: 700; flex: 1; text-align: center; }\n.msg { margin: 16px 0; display: flex; gap: 10px; }\n.msg.user { justify-content: flex-end; }\n.msg.user .bubble { background: #fff; box-shadow: 0 0 0 1px var(--line); border-radius: 14px 14px 4px 14px; padding: 10px 14px; max-width: 76%; font-size: 13.5px; white-space: pre-wrap; }\n.msg.bot .ava { border-radius: 50%; flex: none; margin-top: 2px; }\n.msg.bot .body { flex: 1; min-width: 0; }\n.msg.bot .who { font-size: 12px; color: var(--ink3); margin-bottom: 4px; display: flex; gap: 8px; align-items: center; }\n.md { font-size: 14px; line-height: 1.8; color: #222; background: #fff; border-radius: 4px 14px 14px 14px; padding: 14px 18px; box-shadow: 0 0 0 1px var(--line); overflow-wrap: anywhere; }\n.md h1, .md h2, .md h3 { font-size: 15.5px; margin: 14px 0 6px; line-height: 1.5; }\n.md h1 { font-size: 17px; }\n.md p { margin: 6px 0; }\n.md ul, .md ol { margin: 6px 0; padding-left: 22px; }\n.md li { margin: 2px 0; }\n.md table { border-collapse: collapse; margin: 8px 0; font-size: 13px; }\n.md td, .md th { border: 1px solid var(--line2); padding: 4px 8px; }\n.md blockquote { margin: 8px 0; padding: 4px 12px; border-left: 3px solid var(--line2); color: var(--ink2); }\n.md code { background: var(--fill); padding: 1px 5px; border-radius: 4px; font-size: 12.5px; }\n.md hr { border: 0; border-top: 1px solid var(--line); margin: 12px 0; }\n.md .cursor { display: inline-block; width: 7px; height: 15px; background: var(--ink); vertical-align: -2px; animation: blink 1s steps(2) infinite; margin-left: 2px; }\n@keyframes blink { 50% { opacity: 0; } }\n.msg-tools { display: flex; gap: 4px; margin-top: 6px; }\n.msg-err { background: var(--red-soft); color: #a8322a; border-radius: 12px; padding: 10px 14px; font-size: 13px; line-height: 1.6; }\n.ai-foot { padding: 10px 34px 18px; }\n.ai-foot .composer textarea { min-height: 44px; }\n.ai-note { text-align: center; font-size: 11.5px; color: var(--ink3); margin-top: 8px; }\n.batch-item { background: #fff; border-radius: 12px; padding: 12px 14px; box-shadow: 0 0 0 1px var(--line); margin-bottom: 8px; }\n.batch-item .h { display: flex; align-items: center; gap: 8px; font-size: 13px; font-weight: 600; margin-bottom: 4px; }\n.batch-item .h .grow { flex: 1; }\n.batch-item .tx { font-size: 13.5px; line-height: 1.75; white-space: pre-wrap; }\n.pick-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(92px, 1fr)); gap: 6px; max-height: 240px; overflow-y: auto; padding: 2px; }\n.pick-grid label { display: flex; align-items: center; gap: 6px; font-size: 13px; background: var(--fill); border-radius: 8px; padding: 6px 8px; cursor: pointer; }\n.pick-grid input { accent-color: var(--ink); margin: 0; }\n.prompt-box { background: var(--fill); border-radius: 12px; padding: 12px 14px; font-size: 12.5px; line-height: 1.65; white-space: pre-wrap; max-height: 300px; overflow: auto; color: var(--ink2); font-family: var(--font); }\n\n/* ---------- 设置 ---------- */\n.set-layout { display: grid; grid-template-columns: 180px 1fr; gap: 24px; align-items: start; max-width: 1060px; }\n.set-nav { position: sticky; top: 0; display: flex; flex-direction: column; gap: 2px; }\n.set-nav button { text-align: left; height: 34px; padding: 0 12px; border-radius: 9px; font-size: 13.5px; color: var(--ink2); }\n.set-nav button:hover { background: var(--fill); color: var(--ink); }\n.set-nav button.on { background: #ececea; color: var(--ink); font-weight: 600; }\n.set-sec { margin-bottom: 16px; }\n.gender-pick { display: flex; gap: 14px; }\n.gender-pick button { display: flex; flex-direction: column; align-items: center; gap: 8px; padding: 12px 16px 10px; border-radius: 16px; font-size: 13px; color: var(--ink2); box-shadow: 0 0 0 1px var(--line); background: #fff; }\n.gender-pick button .ava { border-radius: 50%; }\n.gender-pick button.on { box-shadow: 0 0 0 2px var(--ink); color: var(--ink); font-weight: 600; }\n.sub-list { display: flex; flex-wrap: wrap; gap: 8px; }\n.sub-item { display: inline-flex; align-items: center; gap: 6px; background: var(--fill); border-radius: 10px; padding: 4px 6px 4px 10px; font-size: 13px; }\n.sub-item input { width: 52px; height: 26px; border: 0; border-radius: 6px; background: #fff; text-align: center; font-family: var(--num); font-size: 12.5px; outline: none; }\n.sub-item button { color: var(--ink3); width: 20px; height: 20px; border-radius: 6px; }\n.sub-item button:hover { background: #fff; color: var(--red); }\n.mini-class { display: inline-grid; gap: 3px; padding: 10px; background: var(--fill); border-radius: 12px; }\n.mini-class i { display: block; width: 14px; height: 10px; background: #fff; border-radius: 2px; box-shadow: 0 0 0 1px var(--line2); }\n\n/* ---------- 引导 ---------- */\n.welcome { position: fixed; inset: 0; z-index: 100; background: var(--bg); display: grid; place-items: center; animation: fade .3s; overflow-y: auto; padding: 24px; }\n.welcome-in { text-align: center; max-width: 620px; width: 100%; }\n.welcome h1 { font-size: 22px; margin: 0 0 4px; font-weight: 700; }\n.welcome p.lead { color: var(--ink2); margin: 0 0 30px; font-size: 15px; }\n.w-avatars { display: flex; justify-content: center; gap: 28px; margin-bottom: 26px; }\n.w-avatars button { display: flex; flex-direction: column; align-items: center; gap: 10px; font-size: 13px; color: var(--ink3); }\n.w-avatars button .circle { width: 108px; height: 108px; border-radius: 50%; background: #fff; display: grid; place-items: center; box-shadow: 0 10px 30px rgba(0, 0, 0, .06); transition: transform .2s, box-shadow .2s; }\n.w-avatars button:hover .circle { transform: translateY(-3px); }\n.w-avatars button.on .circle { box-shadow: 0 0 0 2.5px var(--ink), 0 10px 30px rgba(0, 0, 0, .08); }\n.w-avatars button.on { color: var(--ink); font-weight: 600; }\n.w-form { display: grid; grid-template-columns: 1fr 1fr; gap: 0 14px; text-align: left; max-width: 440px; margin: 0 auto; }\n.w-mode { display: flex; gap: 10px; justify-content: center; margin: 4px 0 28px; }\n.w-mode button { padding: 10px 16px; border-radius: 12px; background: #fff; box-shadow: 0 0 0 1px var(--line); font-size: 13px; color: var(--ink2); text-align: left; width: 212px; }\n.w-mode button b { display: block; color: var(--ink); font-size: 14px; margin-bottom: 2px; }\n.w-mode button.on { box-shadow: 0 0 0 2px var(--ink); }\n.w-go { height: 44px; padding: 0 44px; font-size: 15px; }\n\n/* toast */\n.toast { position: fixed; left: 50%; bottom: 140px; transform: translateX(-50%); z-index: 120; background: var(--ink); color: #fff; padding: 9px 16px; border-radius: 999px; font-size: 13px; box-shadow: var(--sh-pop); animation: pop .2s; white-space: nowrap; }\n\n/* 演示数据横幅 */\n.demo-bar { position: absolute; left: 16px; top: 14px; z-index: 6; display: flex; align-items: center; gap: 8px; font-size: 12px; color: var(--ink2); background: #fff; border-radius: 999px; padding: 4px 4px 4px 12px; box-shadow: 0 0 0 1px var(--line2); }\n\n/* ---------- 响应式（PC 为主） ---------- */\n@media (max-width: 1440px) {\n  :root { --rail-w: 272px; --side-w: 200px; }\n  .page { padding: 22px 24px 36px; }\n}\n@media (max-width: 1280px) {\n  .app.with-rail { grid-template-columns: var(--side-w) 1fr; }\n  .app.with-rail .rail { position: fixed; right: 0; top: 0; bottom: 0; width: 300px; background: var(--bg); z-index: 50; box-shadow: var(--sh-pop); padding-left: 22px; transform: translateX(100%); transition: transform .25s; }\n  .app.rail-open .rail { transform: none; }\n  .rail-toggle { display: inline-flex; }\n  .top-tools { right: 112px; }\n  .app.with-rail .rail { padding-top: 60px; }\n  .tpl-grid { grid-template-columns: repeat(2, 1fr); }\n}\n@media (max-width: 1080px) {\n  :root { --side-w: 64px; }\n  .brand-name, .brand-sub, .nav a span.t, .nav-label, .recent, .me-name, .me-sub, .me .gear, .sign, .search, .nav .cnt { display: none; }\n  .nav a { justify-content: center; padding: 0; }\n  .brand { justify-content: center; padding-left: 0; padding-right: 0; }\n  .score-layout { grid-template-columns: 1fr; }\n  .grid2 { grid-template-columns: 1fr; }\n  .set-layout { grid-template-columns: 1fr; }\n  .set-nav { position: static; flex-direction: row; flex-wrap: wrap; }\n}\n@media (max-width: 760px) {\n  .dock .seg button { padding: 0 10px; font-size: 12.5px; }\n  .tpl-grid { grid-template-columns: 1fr; }\n  .kpis { grid-template-columns: repeat(2, 1fr); }\n  .small-mult { grid-template-columns: repeat(2, 1fr); }\n  .class-title { display: none; }\n}\n@media (prefers-reduced-motion: reduce) {\n  *, *::before, *::after { animation-duration: .01ms !important; animation-iteration-count: 1 !important; transition-duration: .01ms !important; }\n}\n@media print {\n  body { overflow: visible; }\n}\n\n\n\n\n/* 嵌入教师工作台：只保留教室舞台与底部模式栏 */\nhtml,body{height:100%;overflow:hidden;background:transparent!important}.app,.main,.class-page,.stage{background:transparent!important}\n.app{grid-template-columns:minmax(0,1fr)!important}\n.side,.rail,.fs-global,.class-title,.top-tools,.demo-bar{display:none!important}\n.main{position:absolute;inset:0;overflow:hidden}\n.class-page{position:absolute;inset:0}\n.stage{inset:0}\n.drawer .dr-miss{display:inline-grid;place-items:center;width:15px;height:15px;margin-left:5px;border-radius:50%;background:#e5483b;color:#fff;font-size:10px;font-weight:700;line-height:1}\nhtml[data-ds-dark-theme]{--bg:#1c1d1f;--side:#1c1d1f;--panel:#242427;--ink:#f5f5f7;--ink2:#c7c7cc;--ink3:#98989e;--line:rgba(255,255,255,.12);--line2:rgba(255,255,255,.18);--fill:#2c2c2e;--fill2:#3a3a3c;--tag-bg:#3a2b29;--tag-ink:#ffaaa5}\nhtml[data-ds-dark-theme] body,html[data-ds-dark-theme] .drawer,html[data-ds-dark-theme] .modal,html[data-ds-dark-theme] .panel,html[data-ds-dark-theme] .kpi,html[data-ds-dark-theme] .subbar,html[data-ds-dark-theme] .seg,html[data-ds-dark-theme] .card{background:var(--panel);color:var(--ink)}\nhtml[data-ds-dark-theme] .drawer{box-shadow:0 18px 60px rgba(0,0,0,.5);border:1px solid rgba(255,255,255,.1)}\nhtml[data-ds-dark-theme] .drawer .dr-meta,html[data-ds-dark-theme] .muted,html[data-ds-dark-theme] .panel-sub{color:var(--ink3)}\nhtml[data-ds-dark-theme] .tabs button{color:var(--ink3)}html[data-ds-dark-theme] .tabs button.on{color:var(--ink)}\nhtml[data-ds-dark-theme] .scene-svg .plate,html[data-ds-dark-theme] .scene-svg .seatno{fill:#a8a8ad}html[data-ds-dark-theme] .scene-svg .zone-lbl{fill:#6f6f73}\nhtml[data-ds-dark-theme] .stage{background:transparent!important}\nhtml[data-ds-dark-theme] .dock .seg{background:#242427!important;box-shadow:0 0 0 1px rgba(255,255,255,.12),0 18px 40px -24px rgba(0,0,0,.8)!important}html[data-ds-dark-theme] .dock .seg button{color:#c7c7cc!important}html[data-ds-dark-theme] .dock .seg button.on{background:#f5f5f7!important;color:#171717!important}\n\n\nbody{font-family:\"PingFang SC\",\"Microsoft YaHei\",sans-serif;padding:24px;color:#171717}h1{font-size:20px;text-align:center;margin:0 0 4px}p{text-align:center;color:#777;margin:0 0 18px;font-size:12px}.pod{width:40%;margin:0 auto 18px;text-align:center;border:1.5px solid #171717;border-radius:8px;padding:8px;font-weight:600}table{border-collapse:separate;border-spacing:6px;margin:0 auto}td{width:84px;height:46px;border:1px solid #cfcfcc;border-radius:6px;text-align:center;font-size:14px}td.gap{border:0;width:18px}td small{display:block;color:#999;font-size:10px}td.e{color:#ccc}@media print{body{padding:0}}\n\n' +\n    '*{box-sizing:border-box}body{margin:0;background:#f5f5f4;color:#171717;font:14px/1.5 \"Microsoft YaHei\",\"PingFang SC\",sans-serif}.page{max-width:1500px;margin:0 auto;padding:30px 34px 40px}.hero{display:flex;align-items:flex-start;justify-content:space-between;gap:20px;margin-bottom:18px}h1{font-size:25px;margin:0 0 4px;letter-spacing:-.02em}.meta{font-size:12.5px;color:#777}.badge{font-size:12px;color:#5c5c5a;background:#fff;border:1px solid #e4e4e1;border-radius:18px;padding:6px 13px}.kpis{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:13px;margin-bottom:18px}.kpi{background:#fff;border:1px solid #ececea;border-radius:14px;padding:14px 16px}.kpi-k{font-size:12px;color:#8b8a85}.kpi-v{font-size:26px;font-weight:700;line-height:1.15;margin-top:5px}.kpi-v small{font-size:13px;font-weight:500;color:#8b8a85;margin-left:3px}.kpi-d{font-size:11px;color:#8b8a85;margin-top:4px}.grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:16px}.card{background:#fff;border:1px solid #ececea;border-radius:16px;padding:18px 18px 14px;min-width:0}.card-title{font-size:15px;font-weight:650;margin:0 0 2px}.card-title small{font-size:12px;color:#8b8a85;font-weight:400;margin-left:8px}.card-sub{font-size:12px;color:#8b8a85;margin-bottom:8px}.chart svg{width:100%;height:auto;display:block}.trend-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}.trend-grid .card-title{font-size:13px}.ax,.ax-cn{font-family:\"Microsoft YaHei\",sans-serif;font-size:10px;fill:#8b8a85}.lab{font-family:\"Microsoft YaHei\",sans-serif;font-size:10px;fill:#5c5c5a}.grid{stroke:#ecebe6}.base{stroke:#cfcec7}@media(max-width:900px){.kpis{grid-template-columns:repeat(2,minmax(0,1fr))}.grid2{grid-template-columns:1fr}.trend-grid{grid-template-columns:1fr 1fr}}\n\nbody{font-family:\"宋体\",SimSun,\"Songti SC\",serif;font-size:12pt;line-height:1.8}h1{font-size:18pt;text-align:center}h2{font-size:15pt}h3{font-size:13pt}table{border-collapse:collapse;margin:6pt 0}td,th{border:1px solid #999;padding:4pt 8pt}blockquote{color:#555;border-left:3px solid #ccc;padding-left:8pt}";
const CLASSROOM_DEMO_STATE = JSON.parse("{\"v\":1,\"demo\":true,\"settings\":{\"school\":\"\u661f\u6cb3\u5b9e\u9a8c\u4e2d\u5b66\",\"className\":\"\u521d\u4e8c\uff083\uff09\u73ed\",\"stage\":\"\u521d\u4e2d\",\"grade\":\"\u521d\u4e8c\",\"term\":\"2026\u20142027 \u5b66\u5e74 \u7b2c\u4e00\u5b66\u671f\",\"termStart\":\"2026-08-31\",\"countdown\":{\"label\":\"\u671f\u672b\u8003\u8bd5\",\"date\":\"2027-01-15\"},\"teacher\":{\"name\":\"\u674e\u8001\u5e08\",\"gender\":\"F\",\"subject\":\"\u6570\u5b66\"},\"rows\":6,\"pairs\":4,\"subjects\":[{\"name\":\"\u8bed\u6587\",\"full\":120},{\"name\":\"\u6570\u5b66\",\"full\":120},{\"name\":\"\u82f1\u8bed\",\"full\":120},{\"name\":\"\u7269\u7406\",\"full\":100},{\"name\":\"\u9053\u6cd5\",\"full\":100},{\"name\":\"\u5386\u53f2\",\"full\":100},{\"name\":\"\u751f\u7269\",\"full\":100}],\"boardLeft\":\"1 \u8bed\u6587  2 \u6570\u5b66\\n3 \u82f1\u8bed  4 \u7269\u7406\\n5 \u4f53\u80b2  6 \u9053\u6cd5\\n7 \u5386\u53f2  8 \u81ea\u4e60\",\"boardRight\":\"\u503c\u65e5\uff1a\u848b\u8bd7\u6db5 \u7f57\u715c\u57ce\\n\u4f5c\u4e1a\uff1a\u6570\u5b66\u7ec3\u4e60\u518c P32\u201333\\n\u82f1\u8bed\uff1a\u80cc\u8bf5 Unit 4 \u8bfe\u6587\",\"reasons\":[{\"t\":\"\u79ef\u6781\u53d1\u8a00\",\"d\":1},{\"t\":\"\u4f5c\u4e1a\u4f18\u79c0\",\"d\":1},{\"t\":\"\u4e50\u4e8e\u52a9\u4eba\",\"d\":1},{\"t\":\"\u503c\u65e5\u8ba4\u771f\",\"d\":1},{\"t\":\"\u8003\u8bd5\u8fdb\u6b65\",\"d\":2},{\"t\":\"\u4e3a\u73ed\u4e89\u5149\",\"d\":3},{\"t\":\"\u4e0a\u8bfe\u8d70\u795e\",\"d\":-1},{\"t\":\"\u4f5c\u4e1a\u672a\u4ea4\",\"d\":-1},{\"t\":\"\u8fdf\u5230\",\"d\":-1},{\"t\":\"\u8fdd\u53cd\u7eaa\u5f8b\",\"d\":-2}],\"anim\":true,\"ai\":{\"provider\":\"deepseek\",\"base\":\"https://api.deepseek.com\",\"key\":\"\",\"model\":\"deepseek-flash\",\"mask\":true,\"temp\":0.7},\"lastBackup\":0,\"onboarded\":true},\"students\":[{\"id\":\"stu100\",\"name\":\"\u848b\u8bd7\u6db5\",\"gender\":\"F\",\"no\":\"250318\",\"seat\":\"1-2\",\"group\":1,\"birthday\":\"2012-09-21\",\"role\":\"\",\"tags\":[],\"boarding\":false,\"parents\":[{\"name\":\"\u848b\u78ca\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800009685\",\"job\":\"\u53f8\u673a\"},{\"name\":\"\u9093\u71d5\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900007123\",\"job\":\"\u516c\u52a1\u5458\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u4e8c\u5b69\u5bb6\u5ead\uff0c\u6709\u4e00\u4e2a\u4e0a\u5c0f\u5b66\u7684\u59b9\u59b9\",\"study\":\"\u5b66\u4e60\u6001\u5ea6\u7aef\u6b63\uff0c\u6210\u7ee9\u6709\u4e0a\u5347\u7a7a\u95f4\",\"strengths\":\"\",\"personality\":\"\u6d3b\u6cfc\u597d\u52a8\uff0c\u96c6\u4f53\u8363\u8a89\u611f\u5f3a\",\"health\":\"\u6709\u54ee\u5598\u53f2\uff0c\u4f53\u80b2\u8bfe\u9700\u6ce8\u610f\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu101\",\"name\":\"\u7f57\u715c\u57ce\",\"gender\":\"M\",\"no\":\"250325\",\"seat\":\"3-7\",\"group\":3,\"birthday\":\"2012-09-06\",\"role\":\"\u73ed\u957f\",\"tags\":[\"\u5355\u4eb2\"],\"boarding\":false,\"parents\":[{\"name\":\"\u4f55\u6653\u71d5\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900002989\",\"job\":\"\u6559\u5e08\"}],\"family\":\"\u5355\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u8ddf\u968f\u5988\u5988\u751f\u6d3b\uff0c\u5988\u5988\u5de5\u4f5c\u65f6\u95f4\u957f\uff0c\u5b69\u5b50\u6bd4\u8f83\u72ec\u7acb\",\"study\":\"\u81ea\u4e3b\u5b66\u4e60\u80fd\u529b\u5f3a\uff0c\u53ef\u4ee5\u5e26\u52a8\u5c0f\u7ec4\u540c\u5b66\",\"strengths\":\"\",\"personality\":\"\u5fc3\u601d\u7ec6\u817b\uff0c\u6bd4\u8f83\u654f\u611f\",\"health\":\"\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu102\",\"name\":\"\u4e8e\u9759\u6021\",\"gender\":\"F\",\"no\":\"250337\",\"seat\":\"5-1\",\"group\":0,\"birthday\":\"2013-01-15\",\"role\":\"\",\"tags\":[],\"boarding\":false,\"parents\":[{\"name\":\"\u4e8e\u658c\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800002100\",\"job\":\"\u52a1\u519c\"},{\"name\":\"\u8463\u79c0\u82f1\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900007300\",\"job\":\"\u53f8\u673a\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u4e8c\u5b69\u5bb6\u5ead\uff0c\u6709\u4e00\u4e2a\u4e0a\u5c0f\u5b66\u7684\u59b9\u59b9\",\"study\":\"\u4e0a\u8bfe\u8ba4\u771f\u4f46\u4e0d\u592a\u6562\u4e3e\u624b\u53d1\u8a00\",\"strengths\":\"\",\"personality\":\"\u5185\u5411\u5b89\u9759\uff0c\u505a\u4e8b\u8ba4\u771f\u7ec6\u81f4\",\"health\":\"\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu103\",\"name\":\"\u8d3e\u4fca\u6770\",\"gender\":\"M\",\"no\":\"250315\",\"seat\":\"4-5\",\"group\":2,\"birthday\":\"2012-12-02\",\"role\":\"\",\"tags\":[\"\u91cd\u70b9\u5173\u6ce8\"],\"boarding\":false,\"parents\":[{\"name\":\"\u8d3e\u658c\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800005739\",\"job\":\"\u81ea\u7531\u804c\u4e1a\"},{\"name\":\"\u97e9\u6167\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900003793\",\"job\":\"\u53f8\u673a\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u4e8c\u5b69\u5bb6\u5ead\uff0c\u6709\u4e00\u4e2a\u4e0a\u5c0f\u5b66\u7684\u59b9\u59b9\",\"study\":\"\u5b66\u4e60\u4e60\u60ef\u8fd8\u5728\u517b\u6210\uff0c\u4e0a\u8bfe\u5bb9\u6613\u8d70\u795e\uff0c\u9700\u591a\u9f13\u52b1\",\"strengths\":\"\",\"personality\":\"\u5f00\u6717\u5927\u65b9\uff0c\u4e50\u4e8e\u52a9\u4eba\",\"health\":\"\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu104\",\"name\":\"\u5f6d\u96e8\u8431\",\"gender\":\"F\",\"no\":\"250327\",\"seat\":\"1-7\",\"group\":3,\"birthday\":\"2012-12-02\",\"role\":\"\u52b3\u52a8\u59d4\u5458\",\"tags\":[\"\u7559\u5b88\",\"\u6587\u827a\u7279\u957f\"],\"boarding\":false,\"parents\":[{\"name\":\"\u5f6d\u5976\u5976\",\"rel\":\"\u7956\u6bcd\",\"phone\":\"13700009498\",\"job\":\"\u9000\u4f11\"},{\"name\":\"\u5f6d\u52c7\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800008233\",\"job\":\"\u5728\u5916\u52a1\u5de5\"}],\"family\":\"\u7236\u6bcd\u5728\u5916\u52a1\u5de5\",\"familyNote\":\"\u7236\u6bcd\u5728\u5916\u7701\u52a1\u5de5\uff0c\u6625\u8282\u56de\u5bb6\uff0c\u5e73\u65f6\u8ddf\u7237\u7237\u5976\u5976\u751f\u6d3b\",\"study\":\"\u6587\u79d1\u8f83\u597d\uff0c\u7406\u79d1\u8ba1\u7b97\u5bb9\u6613\u5931\u5206\",\"strengths\":\"\",\"personality\":\"\u6d3b\u6cfc\u597d\u52a8\uff0c\u96c6\u4f53\u8363\u8a89\u611f\u5f3a\",\"health\":\"\u6709\u54ee\u5598\u53f2\uff0c\u4f53\u80b2\u8bfe\u9700\u6ce8\u610f\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu105\",\"name\":\"\u8427\u94ed\u8f69\",\"gender\":\"M\",\"no\":\"250331\",\"seat\":\"3-1\",\"group\":0,\"birthday\":\"2013-06-28\",\"role\":\"\u7eaa\u5f8b\u59d4\u5458\",\"tags\":[\"\u5355\u4eb2\",\"\u4f4f\u6821\"],\"boarding\":true,\"parents\":[{\"name\":\"\u848b\u9759\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900007400\",\"job\":\"\u6559\u5e08\"}],\"family\":\"\u5355\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u8ddf\u968f\u5988\u5988\u751f\u6d3b\uff0c\u5988\u5988\u5de5\u4f5c\u65f6\u95f4\u957f\uff0c\u5b69\u5b50\u6bd4\u8f83\u72ec\u7acb\",\"study\":\"\u57fa\u7840\u624e\u5b9e\uff0c\u5076\u6709\u5ba1\u9898\u6216\u8ba1\u7b97\u5931\u8bef\uff0c\u9700\u8981\u52a0\u5f3a\u9519\u9898\u6574\u7406\",\"strengths\":\"\",\"personality\":\"\u597d\u80dc\u5fc3\u5f3a\uff0c\u4e0d\u670d\u8f93\",\"health\":\"\u5bf9\u82b1\u751f\u8fc7\u654f\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu106\",\"name\":\"\u9a6c\u715c\u57ce\",\"gender\":\"M\",\"no\":\"250326\",\"seat\":\"4-0\",\"group\":0,\"birthday\":\"2012-10-03\",\"role\":\"\",\"tags\":[\"\u4f4f\u6821\",\"\u4f53\u80b2\u7279\u957f\"],\"boarding\":true,\"parents\":[{\"name\":\"\u9a6c\u4f1f\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800000974\",\"job\":\"\u5de5\u7a0b\u5e08\"},{\"name\":\"\u5434\u5a1f\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900005922\",\"job\":\"\u4f01\u4e1a\u804c\u5458\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u7236\u6bcd\u90fd\u5f88\u91cd\u89c6\u5b66\u4e60\uff0c\u6bcf\u5468\u4f1a\u4e3b\u52a8\u6c9f\u901a\u4e00\u6b21\",\"study\":\"\u57fa\u7840\u624e\u5b9e\uff0c\u5076\u6709\u5ba1\u9898\u6216\u8ba1\u7b97\u5931\u8bef\uff0c\u9700\u8981\u52a0\u5f3a\u9519\u9898\u6574\u7406\",\"strengths\":\"\",\"personality\":\"\u5f00\u6717\u5927\u65b9\uff0c\u4e50\u4e8e\u52a9\u4eba\",\"health\":\"\u8f7b\u5ea6\u8fd1\u89c6\uff0c\u5df2\u914d\u773c\u955c\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu107\",\"name\":\"\u5f90\u8bd7\u6db5\",\"gender\":\"F\",\"no\":\"250336\",\"seat\":\"0-0\",\"group\":0,\"birthday\":\"2012-10-20\",\"role\":\"\",\"tags\":[],\"boarding\":false,\"parents\":[{\"name\":\"\u5f90\u78ca\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800008539\",\"job\":\"\u4f01\u4e1a\u804c\u5458\"},{\"name\":\"\u90ed\u5a1f\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900000019\",\"job\":\"\u52a1\u519c\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u7236\u6bcd\u5de5\u4f5c\u8f83\u5fd9\uff0c\u5e73\u65f6\u4e3b\u8981\u662f\u5988\u5988\u8f85\u5bfc\u4f5c\u4e1a\",\"study\":\"\u5b66\u4e60\u6001\u5ea6\u7aef\u6b63\uff0c\u6210\u7ee9\u6709\u4e0a\u5347\u7a7a\u95f4\",\"strengths\":\"\",\"personality\":\"\u6d3b\u6cfc\u597d\u52a8\uff0c\u96c6\u4f53\u8363\u8a89\u611f\u5f3a\",\"health\":\"\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu108\",\"name\":\"\u674e\u5609\u8c6a\",\"gender\":\"M\",\"no\":\"250319\",\"seat\":\"2-5\",\"group\":2,\"birthday\":\"2012-12-13\",\"role\":\"\",\"tags\":[],\"boarding\":false,\"parents\":[{\"name\":\"\u674e\u5976\u5976\",\"rel\":\"\u7956\u6bcd\",\"phone\":\"13700008287\",\"job\":\"\u9000\u4f11\"}],\"family\":\"\u9694\u4ee3\u629a\u517b\",\"familyNote\":\"\u7236\u6bcd\u5728\u5916\u5730\u5de5\u4f5c\uff0c\u7531\u5976\u5976\u7167\u987e\uff0c\u4f5c\u4e1a\u4e3b\u8981\u9760\u81ea\u89c9\",\"study\":\"\u4f5c\u4e1a\u5076\u5c14\u62d6\u6b20\uff0c\u9700\u8981\u5bb6\u6821\u914d\u5408\u7763\u4fc3\",\"strengths\":\"\",\"personality\":\"\u5185\u5411\u5b89\u9759\uff0c\u505a\u4e8b\u8ba4\u771f\u7ec6\u81f4\",\"health\":\"\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu109\",\"name\":\"\u9b4f\u5b87\u8f69\",\"gender\":\"M\",\"no\":\"250329\",\"seat\":\"3-0\",\"group\":0,\"birthday\":\"2012-10-06\",\"role\":\"\",\"tags\":[],\"boarding\":false,\"parents\":[{\"name\":\"\u9b4f\u6d69\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800002547\",\"job\":\"\u81ea\u7531\u804c\u4e1a\"},{\"name\":\"\u5f6d\u82b3\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900007992\",\"job\":\"\u5de5\u4eba\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u5bb6\u957f\u914d\u5408\u5ea6\u9ad8\uff0c\u5bb6\u957f\u7fa4\u91cc\u56de\u590d\u53ca\u65f6\",\"study\":\"\u4e0a\u8bfe\u8ba4\u771f\u4f46\u4e0d\u592a\u6562\u4e3e\u624b\u53d1\u8a00\",\"strengths\":\"\",\"personality\":\"\u5f00\u6717\u5927\u65b9\uff0c\u4e50\u4e8e\u52a9\u4eba\",\"health\":\"\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu110\",\"name\":\"\u90d1\u53ef\u6b23\",\"gender\":\"F\",\"no\":\"250342\",\"seat\":\"2-0\",\"group\":0,\"birthday\":\"2012-11-15\",\"role\":\"\",\"tags\":[],\"boarding\":false,\"parents\":[{\"name\":\"\u90d1\u4f1f\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800002092\",\"job\":\"\u4e2a\u4f53\u7ecf\u8425\"},{\"name\":\"\u8427\u971e\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900005438\",\"job\":\"\u5de5\u4eba\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u7236\u6bcd\u5de5\u4f5c\u8f83\u5fd9\uff0c\u5e73\u65f6\u4e3b\u8981\u662f\u5988\u5988\u8f85\u5bfc\u4f5c\u4e1a\",\"study\":\"\u57fa\u7840\u624e\u5b9e\uff0c\u5076\u6709\u5ba1\u9898\u6216\u8ba1\u7b97\u5931\u8bef\uff0c\u9700\u8981\u52a0\u5f3a\u9519\u9898\u6574\u7406\",\"strengths\":\"\",\"personality\":\"\u5e7d\u9ed8\u98ce\u8da3\uff0c\u4eba\u7f18\u597d\",\"health\":\"\u8f7b\u5ea6\u8fd1\u89c6\uff0c\u5df2\u914d\u773c\u955c\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu111\",\"name\":\"\u8d3e\u96e8\u8431\",\"gender\":\"F\",\"no\":\"250316\",\"seat\":\"1-3\",\"group\":1,\"birthday\":\"2013-12-05\",\"role\":\"\",\"tags\":[\"\u91cd\u70b9\u5173\u6ce8\"],\"boarding\":false,\"parents\":[{\"name\":\"\u8d3e\u52c7\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800004192\",\"job\":\"\u533b\u751f\"},{\"name\":\"\u5f90\u82b3\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900006992\",\"job\":\"\u516c\u52a1\u5458\"}],\"family\":\"\u91cd\u7ec4\u5bb6\u5ead\",\"familyNote\":\"\u91cd\u7ec4\u5bb6\u5ead\uff0c\u4e0e\u7ee7\u7236\u5173\u7cfb\u8fd8\u5728\u78e8\u5408\uff0c\u9700\u8981\u591a\u5173\u5fc3\u60c5\u7eea\",\"study\":\"\u4f5c\u4e1a\u5076\u5c14\u62d6\u6b20\uff0c\u9700\u8981\u5bb6\u6821\u914d\u5408\u7763\u4fc3\",\"strengths\":\"\",\"personality\":\"\u6709\u4e3b\u89c1\uff0c\u7ec4\u7ec7\u80fd\u529b\u5f3a\",\"health\":\"\u5bf9\u82b1\u751f\u8fc7\u654f\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu112\",\"name\":\"\u8c22\u96e8\u6850\",\"gender\":\"F\",\"no\":\"250334\",\"seat\":\"2-1\",\"group\":0,\"birthday\":\"2013-05-03\",\"role\":\"\",\"tags\":[],\"boarding\":false,\"parents\":[{\"name\":\"\u8c22\u6653\u4e1c\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800006275\",\"job\":\"\u5de5\u4eba\"},{\"name\":\"\u848b\u971e\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900008072\",\"job\":\"\u516c\u52a1\u5458\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u5bb6\u957f\u914d\u5408\u5ea6\u9ad8\uff0c\u5bb6\u957f\u7fa4\u91cc\u56de\u590d\u53ca\u65f6\",\"study\":\"\u4f5c\u4e1a\u5076\u5c14\u62d6\u6b20\uff0c\u9700\u8981\u5bb6\u6821\u914d\u5408\u7763\u4fc3\",\"strengths\":\"\",\"personality\":\"\u6d3b\u6cfc\u597d\u52a8\uff0c\u96c6\u4f53\u8363\u8a89\u611f\u5f3a\",\"health\":\"\u5bf9\u82b1\u751f\u8fc7\u654f\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu113\",\"name\":\"\u8427\u96e8\u5f64\",\"gender\":\"F\",\"no\":\"250332\",\"seat\":\"4-1\",\"group\":0,\"birthday\":\"2013-07-20\",\"role\":\"\",\"tags\":[],\"boarding\":false,\"parents\":[{\"name\":\"\u8427\u6d69\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800003909\",\"job\":\"\u9500\u552e\"},{\"name\":\"\u8bb8\u71d5\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900004677\",\"job\":\"\u53f8\u673a\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u5bb6\u957f\u914d\u5408\u5ea6\u9ad8\uff0c\u5bb6\u957f\u7fa4\u91cc\u56de\u590d\u53ca\u65f6\",\"study\":\"\u5b66\u4e60\u6001\u5ea6\u7aef\u6b63\uff0c\u6210\u7ee9\u6709\u4e0a\u5347\u7a7a\u95f4\",\"strengths\":\"\",\"personality\":\"\u5fc3\u601d\u7ec6\u817b\uff0c\u6bd4\u8f83\u654f\u611f\",\"health\":\"\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu114\",\"name\":\"\u8463\u94ed\u8f69\",\"gender\":\"M\",\"no\":\"250306\",\"seat\":\"5-2\",\"group\":1,\"birthday\":\"2012-09-18\",\"role\":\"\u526f\u73ed\u957f\",\"tags\":[\"\u4f4f\u6821\"],\"boarding\":true,\"parents\":[{\"name\":\"\u8463\u78ca\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800000415\",\"job\":\"\u4e2a\u4f53\u7ecf\u8425\"},{\"name\":\"\u51af\u654f\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900009115\",\"job\":\"\u53f8\u673a\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u5bb6\u5ead\u6c1b\u56f4\u597d\uff0c\u5468\u672b\u5e38\u5e26\u5b69\u5b50\u53c2\u52a0\u6237\u5916\u6d3b\u52a8\",\"study\":\"\u5b66\u4e60\u4e3b\u52a8\uff0c\u601d\u7ef4\u6d3b\u8dc3\uff0c\u4f5c\u4e1a\u8d28\u91cf\u9ad8\",\"strengths\":\"\",\"personality\":\"\u597d\u80dc\u5fc3\u5f3a\uff0c\u4e0d\u670d\u8f93\",\"health\":\"\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu115\",\"name\":\"\u80e1\u6c90\u6674\",\"gender\":\"F\",\"no\":\"250314\",\"seat\":\"1-5\",\"group\":2,\"birthday\":\"2012-10-17\",\"role\":\"\u7269\u7406\u8bfe\u4ee3\u8868\",\"tags\":[],\"boarding\":false,\"parents\":[{\"name\":\"\u80e1\u52c7\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800000363\",\"job\":\"\u9500\u552e\"},{\"name\":\"\u8d3e\u7ea2\u6885\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900009771\",\"job\":\"\u81ea\u7531\u804c\u4e1a\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u5bb6\u957f\u914d\u5408\u5ea6\u9ad8\uff0c\u5bb6\u957f\u7fa4\u91cc\u56de\u590d\u53ca\u65f6\",\"study\":\"\u5b66\u4e60\u6001\u5ea6\u7aef\u6b63\uff0c\u6210\u7ee9\u6709\u4e0a\u5347\u7a7a\u95f4\",\"strengths\":\"\",\"personality\":\"\u6d3b\u6cfc\u597d\u52a8\uff0c\u96c6\u4f53\u8363\u8a89\u611f\u5f3a\",\"health\":\"\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu116\",\"name\":\"\u9648\u96c5\u742a\",\"gender\":\"F\",\"no\":\"250303\",\"seat\":\"5-3\",\"group\":1,\"birthday\":\"2012-10-09\",\"role\":\"\",\"tags\":[],\"boarding\":false,\"parents\":[{\"name\":\"\u9648\u52c7\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800004415\",\"job\":\"\u4f1a\u8ba1\"},{\"name\":\"\u80e1\u5a1f\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900008888\",\"job\":\"\u6559\u5e08\"}],\"family\":\"\u91cd\u7ec4\u5bb6\u5ead\",\"familyNote\":\"\u91cd\u7ec4\u5bb6\u5ead\uff0c\u4e0e\u7ee7\u7236\u5173\u7cfb\u8fd8\u5728\u78e8\u5408\uff0c\u9700\u8981\u591a\u5173\u5fc3\u60c5\u7eea\",\"study\":\"\u5b66\u4e60\u6001\u5ea6\u7aef\u6b63\uff0c\u6210\u7ee9\u6709\u4e0a\u5347\u7a7a\u95f4\",\"strengths\":\"\",\"personality\":\"\u5185\u5411\u5b89\u9759\uff0c\u505a\u4e8b\u8ba4\u771f\u7ec6\u81f4\",\"health\":\"\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu117\",\"name\":\"\u6797\u601d\u742a\",\"gender\":\"F\",\"no\":\"250320\",\"seat\":\"3-4\",\"group\":2,\"birthday\":\"2012-11-05\",\"role\":\"\",\"tags\":[],\"boarding\":false,\"parents\":[{\"name\":\"\u6797\u658c\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800003352\",\"job\":\"\u4e2a\u4f53\u7ecf\u8425\"},{\"name\":\"\u6768\u79c0\u82f1\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900006351\",\"job\":\"\u9500\u552e\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u5bb6\u5ead\u6c1b\u56f4\u597d\uff0c\u5468\u672b\u5e38\u5e26\u5b69\u5b50\u53c2\u52a0\u6237\u5916\u6d3b\u52a8\",\"study\":\"\u57fa\u7840\u6bd4\u8f83\u8584\u5f31\uff0c\u82f1\u8bed\u5355\u8bcd\u79ef\u7d2f\u4e0d\u591f\",\"strengths\":\"\",\"personality\":\"\u597d\u80dc\u5fc3\u5f3a\uff0c\u4e0d\u670d\u8f93\",\"health\":\"\u8f7b\u5ea6\u8fd1\u89c6\uff0c\u5df2\u914d\u773c\u955c\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu118\",\"name\":\"\u5f90\u82e5\u66e6\",\"gender\":\"F\",\"no\":\"250335\",\"seat\":\"0-5\",\"group\":2,\"birthday\":\"2012-11-02\",\"role\":\"\u8bed\u6587\u8bfe\u4ee3\u8868\",\"tags\":[],\"boarding\":false,\"parents\":[{\"name\":\"\u5f90\u658c\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800004602\",\"job\":\"\u4f01\u4e1a\u804c\u5458\"},{\"name\":\"\u7a0b\u71d5\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900005910\",\"job\":\"\u4f01\u4e1a\u804c\u5458\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u5bb6\u957f\u914d\u5408\u5ea6\u9ad8\uff0c\u5bb6\u957f\u7fa4\u91cc\u56de\u590d\u53ca\u65f6\",\"study\":\"\u6210\u7ee9\u7a33\u5b9a\u5728\u524d\u5217\uff0c\u6570\u5b66\u548c\u7269\u7406\u662f\u5f3a\u9879\",\"strengths\":\"\",\"personality\":\"\u8e0f\u5b9e\u7a33\u91cd\uff0c\u8d23\u4efb\u5fc3\u5f3a\",\"health\":\"\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu119\",\"name\":\"\u8d75\u4fca\u7199\",\"gender\":\"M\",\"no\":\"250340\",\"seat\":\"3-3\",\"group\":1,\"birthday\":\"2012-09-27\",\"role\":\"\",\"tags\":[],\"boarding\":false,\"parents\":[{\"name\":\"\u8d75\u5fd7\u5f3a\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800000765\",\"job\":\"\u9500\u552e\"},{\"name\":\"\u9ec4\u971e\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900005023\",\"job\":\"\u4e2a\u4f53\u7ecf\u8425\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u5bb6\u957f\u914d\u5408\u5ea6\u9ad8\uff0c\u5bb6\u957f\u7fa4\u91cc\u56de\u590d\u53ca\u65f6\",\"study\":\"\u5b66\u4e60\u4e60\u60ef\u8fd8\u5728\u517b\u6210\uff0c\u4e0a\u8bfe\u5bb9\u6613\u8d70\u795e\uff0c\u9700\u591a\u9f13\u52b1\",\"strengths\":\"\",\"personality\":\"\u5fc3\u601d\u7ec6\u817b\uff0c\u6bd4\u8f83\u654f\u611f\",\"health\":\"\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu120\",\"name\":\"\u90d1\u4fca\u7199\",\"gender\":\"M\",\"no\":\"250341\",\"seat\":\"0-1\",\"group\":0,\"birthday\":\"2012-11-28\",\"role\":\"\",\"tags\":[\"\u4f4f\u6821\",\"\u4f53\u80b2\u7279\u957f\"],\"boarding\":true,\"parents\":[{\"name\":\"\u90d1\u7acb\u65b0\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800005752\",\"job\":\"\u52a1\u519c\"},{\"name\":\"\u4e8e\u6167\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900002973\",\"job\":\"\u6559\u5e08\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u7236\u6bcd\u90fd\u5f88\u91cd\u89c6\u5b66\u4e60\uff0c\u6bcf\u5468\u4f1a\u4e3b\u52a8\u6c9f\u901a\u4e00\u6b21\",\"study\":\"\u4e0a\u8bfe\u8ba4\u771f\u4f46\u4e0d\u592a\u6562\u4e3e\u624b\u53d1\u8a00\",\"strengths\":\"\",\"personality\":\"\u5f00\u6717\u5927\u65b9\uff0c\u4e50\u4e8e\u52a9\u4eba\",\"health\":\"\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu121\",\"name\":\"\u5362\u6b23\u6021\",\"gender\":\"F\",\"no\":\"250323\",\"seat\":\"5-4\",\"group\":2,\"birthday\":\"2012-12-15\",\"role\":\"\",\"tags\":[\"\u4f4f\u6821\"],\"boarding\":true,\"parents\":[{\"name\":\"\u8c22\u5916\u5a46\",\"rel\":\"\u5916\u7956\u6bcd\",\"phone\":\"13700008388\",\"job\":\"\u9000\u4f11\"}],\"family\":\"\u9694\u4ee3\u629a\u517b\",\"familyNote\":\"\u7236\u6bcd\u5728\u5916\u5730\u5de5\u4f5c\uff0c\u7531\u5976\u5976\u7167\u987e\uff0c\u4f5c\u4e1a\u4e3b\u8981\u9760\u81ea\u89c9\",\"study\":\"\u6210\u7ee9\u7a33\u5b9a\u5728\u524d\u5217\uff0c\u6570\u5b66\u548c\u7269\u7406\u662f\u5f3a\u9879\",\"strengths\":\"\",\"personality\":\"\u5185\u5411\u5b89\u9759\uff0c\u505a\u4e8b\u8ba4\u771f\u7ec6\u81f4\",\"health\":\"\u5bf9\u82b1\u751f\u8fc7\u654f\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu122\",\"name\":\"\u8881\u8bed\u5ae3\",\"gender\":\"F\",\"no\":\"250338\",\"seat\":\"1-1\",\"group\":0,\"birthday\":\"2012-12-09\",\"role\":\"\",\"tags\":[],\"boarding\":false,\"parents\":[{\"name\":\"\u8881\u519b\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800008063\",\"job\":\"\u53f8\u673a\"},{\"name\":\"\u97e9\u79c0\u82f1\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900005215\",\"job\":\"\u5de5\u4eba\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u5bb6\u5ead\u6c1b\u56f4\u597d\uff0c\u5468\u672b\u5e38\u5e26\u5b69\u5b50\u53c2\u52a0\u6237\u5916\u6d3b\u52a8\",\"study\":\"\u6210\u7ee9\u7a33\u5b9a\u5728\u524d\u5217\uff0c\u6570\u5b66\u548c\u7269\u7406\u662f\u5f3a\u9879\",\"strengths\":\"\",\"personality\":\"\u5e7d\u9ed8\u98ce\u8da3\uff0c\u4eba\u7f18\u597d\",\"health\":\"\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu123\",\"name\":\"\u9ad8\u5b50\u6db5\",\"gender\":\"F\",\"no\":\"250310\",\"seat\":\"5-0\",\"group\":0,\"birthday\":\"2013-01-22\",\"role\":\"\",\"tags\":[],\"boarding\":false,\"parents\":[{\"name\":\"\u9ad8\u658c\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800008534\",\"job\":\"\u516c\u52a1\u5458\"},{\"name\":\"\u4e8e\u5a1f\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900008985\",\"job\":\"\u533b\u751f\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u4e8c\u5b69\u5bb6\u5ead\uff0c\u6709\u4e00\u4e2a\u4e0a\u5c0f\u5b66\u7684\u59b9\u59b9\",\"study\":\"\u4e0a\u8bfe\u8ba4\u771f\u4f46\u4e0d\u592a\u6562\u4e3e\u624b\u53d1\u8a00\",\"strengths\":\"\",\"personality\":\"\u597d\u80dc\u5fc3\u5f3a\uff0c\u4e0d\u670d\u8f93\",\"health\":\"\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu124\",\"name\":\"\u66fe\u715c\u57ce\",\"gender\":\"M\",\"no\":\"250301\",\"seat\":\"0-6\",\"group\":3,\"birthday\":\"2012-09-03\",\"role\":\"\u5b66\u4e60\u59d4\u5458\",\"tags\":[],\"boarding\":false,\"parents\":[{\"name\":\"\u66fe\u658c\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800008941\",\"job\":\"\u4e2a\u4f53\u7ecf\u8425\"},{\"name\":\"\u6768\u5a1f\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900009198\",\"job\":\"\u4f01\u4e1a\u804c\u5458\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u4e8c\u5b69\u5bb6\u5ead\uff0c\u6709\u4e00\u4e2a\u4e0a\u5c0f\u5b66\u7684\u59b9\u59b9\",\"study\":\"\u5b66\u4e60\u4e3b\u52a8\uff0c\u601d\u7ef4\u6d3b\u8dc3\uff0c\u4f5c\u4e1a\u8d28\u91cf\u9ad8\",\"strengths\":\"\",\"personality\":\"\u5185\u5411\u5b89\u9759\uff0c\u505a\u4e8b\u8ba4\u771f\u7ec6\u81f4\",\"health\":\"\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu125\",\"name\":\"\u5085\u4f73\u6021\",\"gender\":\"F\",\"no\":\"250308\",\"seat\":\"4-3\",\"group\":1,\"birthday\":\"2013-03-02\",\"role\":\"\",\"tags\":[\"\u4f53\u80b2\u7279\u957f\"],\"boarding\":false,\"parents\":[{\"name\":\"\u5085\u9e4f\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800004784\",\"job\":\"\u52a1\u519c\"},{\"name\":\"\u9648\u5a77\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900004688\",\"job\":\"\u516c\u52a1\u5458\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u5bb6\u957f\u914d\u5408\u5ea6\u9ad8\uff0c\u5bb6\u957f\u7fa4\u91cc\u56de\u590d\u53ca\u65f6\",\"study\":\"\u57fa\u7840\u624e\u5b9e\uff0c\u5076\u6709\u5ba1\u9898\u6216\u8ba1\u7b97\u5931\u8bef\uff0c\u9700\u8981\u52a0\u5f3a\u9519\u9898\u6574\u7406\",\"strengths\":\"\",\"personality\":\"\u5e7d\u9ed8\u98ce\u8da3\uff0c\u4eba\u7f18\u597d\",\"health\":\"\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu126\",\"name\":\"\u97e9\u6cfd\u5b87\",\"gender\":\"M\",\"no\":\"250313\",\"seat\":\"0-2\",\"group\":1,\"birthday\":\"2012-09-19\",\"role\":\"\",\"tags\":[],\"boarding\":false,\"parents\":[{\"name\":\"\u97e9\u6d77\u6d9b\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800008044\",\"job\":\"\u52a1\u519c\"},{\"name\":\"\u9b4f\u654f\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900009123\",\"job\":\"\u533b\u751f\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u7236\u6bcd\u5de5\u4f5c\u8f83\u5fd9\uff0c\u5e73\u65f6\u4e3b\u8981\u662f\u5988\u5988\u8f85\u5bfc\u4f5c\u4e1a\",\"study\":\"\u4f5c\u4e1a\u5076\u5c14\u62d6\u6b20\uff0c\u9700\u8981\u5bb6\u6821\u914d\u5408\u7763\u4fc3\",\"strengths\":\"\",\"personality\":\"\u6d3b\u6cfc\u597d\u52a8\uff0c\u96c6\u4f53\u8363\u8a89\u611f\u5f3a\",\"health\":\"\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu127\",\"name\":\"\u90d1\u6c90\u6674\",\"gender\":\"F\",\"no\":\"250343\",\"seat\":\"0-3\",\"group\":1,\"birthday\":\"2012-09-01\",\"role\":\"\",\"tags\":[\"\u5355\u4eb2\",\"\u4f4f\u6821\"],\"boarding\":true,\"parents\":[{\"name\":\"\u848b\u7ea2\u6885\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900006681\",\"job\":\"\u53f8\u673a\"}],\"family\":\"\u5355\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u8ddf\u968f\u5988\u5988\u751f\u6d3b\uff0c\u5988\u5988\u5de5\u4f5c\u65f6\u95f4\u957f\uff0c\u5b69\u5b50\u6bd4\u8f83\u72ec\u7acb\",\"study\":\"\u6587\u79d1\u8f83\u597d\uff0c\u7406\u79d1\u8ba1\u7b97\u5bb9\u6613\u5931\u5206\",\"strengths\":\"\",\"personality\":\"\u597d\u80dc\u5fc3\u5f3a\uff0c\u4e0d\u670d\u8f93\",\"health\":\"\u5bf9\u82b1\u751f\u8fc7\u654f\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu128\",\"name\":\"\u97e9\u96e8\u5f64\",\"gender\":\"F\",\"no\":\"250312\",\"seat\":\"2-6\",\"group\":3,\"birthday\":\"2012-10-24\",\"role\":\"\u82f1\u8bed\u8bfe\u4ee3\u8868\",\"tags\":[],\"boarding\":false,\"parents\":[{\"name\":\"\u97e9\u4f1f\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800002116\",\"job\":\"\u6559\u5e08\"},{\"name\":\"\u5f90\u4e3d\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900004914\",\"job\":\"\u4f1a\u8ba1\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u5bb6\u957f\u914d\u5408\u5ea6\u9ad8\uff0c\u5bb6\u957f\u7fa4\u91cc\u56de\u590d\u53ca\u65f6\",\"study\":\"\u6587\u79d1\u8f83\u597d\uff0c\u7406\u79d1\u8ba1\u7b97\u5bb9\u6613\u5931\u5206\",\"strengths\":\"\",\"personality\":\"\u8e0f\u5b9e\u7a33\u91cd\uff0c\u8d23\u4efb\u5fc3\u5f3a\",\"health\":\"\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu129\",\"name\":\"\u90ed\u5609\u8c6a\",\"gender\":\"M\",\"no\":\"250311\",\"seat\":\"1-0\",\"group\":0,\"birthday\":\"2012-12-14\",\"role\":\"\",\"tags\":[\"\u4f4f\u6821\",\"\u6587\u827a\u7279\u957f\"],\"boarding\":true,\"parents\":[{\"name\":\"\u90ed\u5fd7\u5f3a\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800003937\",\"job\":\"\u6559\u5e08\"},{\"name\":\"\u4e8e\u6167\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900006981\",\"job\":\"\u516c\u52a1\u5458\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u5bb6\u5ead\u6c1b\u56f4\u597d\uff0c\u5468\u672b\u5e38\u5e26\u5b69\u5b50\u53c2\u52a0\u6237\u5916\u6d3b\u52a8\",\"study\":\"\u4f5c\u4e1a\u5076\u5c14\u62d6\u6b20\uff0c\u9700\u8981\u5bb6\u6821\u914d\u5408\u7763\u4fc3\",\"strengths\":\"\",\"personality\":\"\u5f00\u6717\u5927\u65b9\uff0c\u4e50\u4e8e\u52a9\u4eba\",\"health\":\"\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu130\",\"name\":\"\u8427\u5609\u8c6a\",\"gender\":\"M\",\"no\":\"250330\",\"seat\":\"2-2\",\"group\":1,\"birthday\":\"2013-07-13\",\"role\":\"\",\"tags\":[],\"boarding\":false,\"parents\":[{\"name\":\"\u8427\u658c\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800008858\",\"job\":\"\u533b\u751f\"},{\"name\":\"\u82cf\u82b3\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900007223\",\"job\":\"\u81ea\u7531\u804c\u4e1a\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u4e8c\u5b69\u5bb6\u5ead\uff0c\u6709\u4e00\u4e2a\u4e0a\u5c0f\u5b66\u7684\u59b9\u59b9\",\"study\":\"\u6587\u79d1\u8f83\u597d\uff0c\u7406\u79d1\u8ba1\u7b97\u5bb9\u6613\u5931\u5206\",\"strengths\":\"\",\"personality\":\"\u6d3b\u6cfc\u597d\u52a8\uff0c\u96c6\u4f53\u8363\u8a89\u611f\u5f3a\",\"health\":\"\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu131\",\"name\":\"\u6c88\u7693\u8f69\",\"gender\":\"M\",\"no\":\"250328\",\"seat\":\"5-5\",\"group\":2,\"birthday\":\"2013-01-19\",\"role\":\"\",\"tags\":[],\"boarding\":false,\"parents\":[{\"name\":\"\u6c88\u519b\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800000151\",\"job\":\"\u4e2a\u4f53\u7ecf\u8425\"},{\"name\":\"\u51af\u71d5\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900008538\",\"job\":\"\u516c\u52a1\u5458\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u5bb6\u957f\u914d\u5408\u5ea6\u9ad8\uff0c\u5bb6\u957f\u7fa4\u91cc\u56de\u590d\u53ca\u65f6\",\"study\":\"\u5b66\u4e60\u4e60\u60ef\u8fd8\u5728\u517b\u6210\uff0c\u4e0a\u8bfe\u5bb9\u6613\u8d70\u795e\uff0c\u9700\u591a\u9f13\u52b1\",\"strengths\":\"\",\"personality\":\"\u5e7d\u9ed8\u98ce\u8da3\uff0c\u4eba\u7f18\u597d\",\"health\":\"\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu132\",\"name\":\"\u90d1\u601d\u6210\",\"gender\":\"M\",\"no\":\"250344\",\"seat\":\"2-7\",\"group\":3,\"birthday\":\"2012-11-04\",\"role\":\"\",\"tags\":[],\"boarding\":false,\"parents\":[{\"name\":\"\u90d1\u6653\u4e1c\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800009879\",\"job\":\"\u533b\u751f\"},{\"name\":\"\u8463\u82b3\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900000379\",\"job\":\"\u5de5\u4eba\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u5bb6\u5ead\u6c1b\u56f4\u597d\uff0c\u5468\u672b\u5e38\u5e26\u5b69\u5b50\u53c2\u52a0\u6237\u5916\u6d3b\u52a8\",\"study\":\"\u4f5c\u4e1a\u5076\u5c14\u62d6\u6b20\uff0c\u9700\u8981\u5bb6\u6821\u914d\u5408\u7763\u4fc3\",\"strengths\":\"\",\"personality\":\"\u6d3b\u6cfc\u597d\u52a8\uff0c\u96c6\u4f53\u8363\u8a89\u611f\u5f3a\",\"health\":\"\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu133\",\"name\":\"\u4e01\u4f73\u6021\",\"gender\":\"F\",\"no\":\"250304\",\"seat\":\"3-2\",\"group\":1,\"birthday\":\"2012-12-23\",\"role\":\"\",\"tags\":[\"\u6587\u827a\u7279\u957f\"],\"boarding\":false,\"parents\":[{\"name\":\"\u4e01\u519b\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800006802\",\"job\":\"\u533b\u751f\"},{\"name\":\"\u8d75\u7ea2\u6885\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900006377\",\"job\":\"\u5de5\u7a0b\u5e08\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u4e8c\u5b69\u5bb6\u5ead\uff0c\u6709\u4e00\u4e2a\u4e0a\u5c0f\u5b66\u7684\u59b9\u59b9\",\"study\":\"\u5b66\u4e60\u4e60\u60ef\u8fd8\u5728\u517b\u6210\uff0c\u4e0a\u8bfe\u5bb9\u6613\u8d70\u795e\uff0c\u9700\u591a\u9f13\u52b1\",\"strengths\":\"\",\"personality\":\"\u597d\u80dc\u5fc3\u5f3a\uff0c\u4e0d\u670d\u8f93\",\"health\":\"\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu134\",\"name\":\"\u848b\u5609\u8c6a\",\"gender\":\"M\",\"no\":\"250317\",\"seat\":\"3-6\",\"group\":3,\"birthday\":\"2012-10-15\",\"role\":\"\",\"tags\":[],\"boarding\":false,\"parents\":[{\"name\":\"\u848b\u4f1f\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800009339\",\"job\":\"\u516c\u52a1\u5458\"},{\"name\":\"\u6731\u654f\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900008999\",\"job\":\"\u81ea\u7531\u804c\u4e1a\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u7236\u6bcd\u5de5\u4f5c\u8f83\u5fd9\uff0c\u5e73\u65f6\u4e3b\u8981\u662f\u5988\u5988\u8f85\u5bfc\u4f5c\u4e1a\",\"study\":\"\u5b66\u4e60\u4e3b\u52a8\uff0c\u601d\u7ef4\u6d3b\u8dc3\uff0c\u4f5c\u4e1a\u8d28\u91cf\u9ad8\",\"strengths\":\"\",\"personality\":\"\u8e0f\u5b9e\u7a33\u91cd\uff0c\u8d23\u4efb\u5fc3\u5f3a\",\"health\":\"\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu135\",\"name\":\"\u5362\u4e00\u5e06\",\"gender\":\"M\",\"no\":\"250324\",\"seat\":\"2-4\",\"group\":2,\"birthday\":\"2013-02-03\",\"role\":\"\",\"tags\":[],\"boarding\":false,\"parents\":[{\"name\":\"\u5362\u6d77\u6d9b\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800004435\",\"job\":\"\u4f01\u4e1a\u804c\u5458\"},{\"name\":\"\u5434\u6167\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900003942\",\"job\":\"\u6559\u5e08\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u5bb6\u5ead\u6c1b\u56f4\u597d\uff0c\u5468\u672b\u5e38\u5e26\u5b69\u5b50\u53c2\u52a0\u6237\u5916\u6d3b\u52a8\",\"study\":\"\u57fa\u7840\u624e\u5b9e\uff0c\u5076\u6709\u5ba1\u9898\u6216\u8ba1\u7b97\u5931\u8bef\uff0c\u9700\u8981\u52a0\u5f3a\u9519\u9898\u6574\u7406\",\"strengths\":\"\",\"personality\":\"\u6d3b\u6cfc\u597d\u52a8\uff0c\u96c6\u4f53\u8363\u8a89\u611f\u5f3a\",\"health\":\"\u6709\u54ee\u5598\u53f2\uff0c\u4f53\u80b2\u8bfe\u9700\u6ce8\u610f\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu136\",\"name\":\"\u5218\u6b23\u598d\",\"gender\":\"F\",\"no\":\"250321\",\"seat\":\"0-4\",\"group\":2,\"birthday\":\"2012-09-21\",\"role\":\"\",\"tags\":[\"\u4f4f\u6821\",\"\u4f53\u80b2\u7279\u957f\"],\"boarding\":true,\"parents\":[{\"name\":\"\u5218\u6653\u4e1c\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800006554\",\"job\":\"\u4e2a\u4f53\u7ecf\u8425\"},{\"name\":\"\u4e8e\u5a1f\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900007534\",\"job\":\"\u4f1a\u8ba1\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u5bb6\u957f\u914d\u5408\u5ea6\u9ad8\uff0c\u5bb6\u957f\u7fa4\u91cc\u56de\u590d\u53ca\u65f6\",\"study\":\"\u5b66\u4e60\u6001\u5ea6\u7aef\u6b63\uff0c\u6210\u7ee9\u6709\u4e0a\u5347\u7a7a\u95f4\",\"strengths\":\"\",\"personality\":\"\u6709\u4e3b\u89c1\uff0c\u7ec4\u7ec7\u80fd\u529b\u5f3a\",\"health\":\"\u8f7b\u5ea6\u8fd1\u89c6\uff0c\u5df2\u914d\u773c\u955c\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu137\",\"name\":\"\u5468\u5b50\u8f69\",\"gender\":\"M\",\"no\":\"250345\",\"seat\":\"3-5\",\"group\":2,\"birthday\":\"2013-02-07\",\"role\":\"\",\"tags\":[\"\u5355\u4eb2\",\"\u6587\u827a\u7279\u957f\"],\"boarding\":false,\"parents\":[{\"name\":\"\u5468\u6653\u4e1c\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800004132\",\"job\":\"\u516c\u52a1\u5458\"},{\"name\":\"\u8d3e\u5a1f\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900009130\",\"job\":\"\u6559\u5e08\"}],\"family\":\"\u5355\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u8ddf\u968f\u5988\u5988\u751f\u6d3b\uff0c\u5988\u5988\u5de5\u4f5c\u65f6\u95f4\u957f\uff0c\u5b69\u5b50\u6bd4\u8f83\u72ec\u7acb\",\"study\":\"\u4e0a\u8bfe\u8ba4\u771f\u4f46\u4e0d\u592a\u6562\u4e3e\u624b\u53d1\u8a00\",\"strengths\":\"\",\"personality\":\"\u6d3b\u6cfc\u597d\u52a8\uff0c\u96c6\u4f53\u8363\u8a89\u611f\u5f3a\",\"health\":\"\u8f7b\u5ea6\u8fd1\u89c6\uff0c\u5df2\u914d\u773c\u955c\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu138\",\"name\":\"\u6731\u601d\u742a\",\"gender\":\"F\",\"no\":\"250346\",\"seat\":\"0-7\",\"group\":3,\"birthday\":\"2013-08-20\",\"role\":\"\",\"tags\":[\"\u91cd\u70b9\u5173\u6ce8\"],\"boarding\":false,\"parents\":[{\"name\":\"\u6731\u4f1f\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800009231\",\"job\":\"\u533b\u751f\"},{\"name\":\"\u6c88\u6653\u71d5\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900005535\",\"job\":\"\u4f1a\u8ba1\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u4e8c\u5b69\u5bb6\u5ead\uff0c\u6709\u4e00\u4e2a\u4e0a\u5c0f\u5b66\u7684\u59b9\u59b9\",\"study\":\"\u4f5c\u4e1a\u5076\u5c14\u62d6\u6b20\uff0c\u9700\u8981\u5bb6\u6821\u914d\u5408\u7763\u4fc3\",\"strengths\":\"\",\"personality\":\"\u8e0f\u5b9e\u7a33\u91cd\uff0c\u8d23\u4efb\u5fc3\u5f3a\",\"health\":\"\u8f7b\u5ea6\u8fd1\u89c6\uff0c\u5df2\u914d\u773c\u955c\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu139\",\"name\":\"\u9648\u4fca\u7199\",\"gender\":\"M\",\"no\":\"250302\",\"seat\":\"4-4\",\"group\":2,\"birthday\":\"2012-11-02\",\"role\":\"\",\"tags\":[\"\u4f4f\u6821\"],\"boarding\":true,\"parents\":[{\"name\":\"\u9648\u6d77\u6d9b\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800009170\",\"job\":\"\u533b\u751f\"},{\"name\":\"\u90d1\u9759\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900008426\",\"job\":\"\u533b\u751f\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u5bb6\u957f\u914d\u5408\u5ea6\u9ad8\uff0c\u5bb6\u957f\u7fa4\u91cc\u56de\u590d\u53ca\u65f6\",\"study\":\"\u57fa\u7840\u6bd4\u8f83\u8584\u5f31\uff0c\u82f1\u8bed\u5355\u8bcd\u79ef\u7d2f\u4e0d\u591f\",\"strengths\":\"\",\"personality\":\"\u8e0f\u5b9e\u7a33\u91cd\uff0c\u8d23\u4efb\u5fc3\u5f3a\",\"health\":\"\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu140\",\"name\":\"\u9ad8\u660e\u8fdc\",\"gender\":\"M\",\"no\":\"250309\",\"seat\":\"4-7\",\"group\":3,\"birthday\":\"2012-09-06\",\"role\":\"\u4f53\u80b2\u59d4\u5458\",\"tags\":[\"\u4f4f\u6821\",\"\u4f53\u80b2\u7279\u957f\"],\"boarding\":true,\"parents\":[{\"name\":\"\u9ad8\u52c7\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800001748\",\"job\":\"\u9500\u552e\"},{\"name\":\"\u66f9\u5a77\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900002814\",\"job\":\"\u4f01\u4e1a\u804c\u5458\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u5bb6\u5ead\u6c1b\u56f4\u597d\uff0c\u5468\u672b\u5e38\u5e26\u5b69\u5b50\u53c2\u52a0\u6237\u5916\u6d3b\u52a8\",\"study\":\"\u5b66\u4e60\u6001\u5ea6\u7aef\u6b63\uff0c\u6210\u7ee9\u6709\u4e0a\u5347\u7a7a\u95f4\",\"strengths\":\"\",\"personality\":\"\u5e7d\u9ed8\u98ce\u8da3\uff0c\u4eba\u7f18\u597d\",\"health\":\"\u8f7b\u5ea6\u8fd1\u89c6\uff0c\u5df2\u914d\u773c\u955c\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu141\",\"name\":\"\u8427\u715c\u57ce\",\"gender\":\"M\",\"no\":\"250333\",\"seat\":\"2-3\",\"group\":1,\"birthday\":\"2013-03-01\",\"role\":\"\",\"tags\":[\"\u91cd\u70b9\u5173\u6ce8\"],\"boarding\":false,\"parents\":[{\"name\":\"\u8427\u52c7\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800002992\",\"job\":\"\u9500\u552e\"},{\"name\":\"\u8427\u4e3d\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900008703\",\"job\":\"\u52a1\u519c\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u5bb6\u957f\u914d\u5408\u5ea6\u9ad8\uff0c\u5bb6\u957f\u7fa4\u91cc\u56de\u590d\u53ca\u65f6\",\"study\":\"\u57fa\u7840\u6bd4\u8f83\u8584\u5f31\uff0c\u82f1\u8bed\u5355\u8bcd\u79ef\u7d2f\u4e0d\u591f\",\"strengths\":\"\",\"personality\":\"\u6709\u4e3b\u89c1\uff0c\u7ec4\u7ec7\u80fd\u529b\u5f3a\",\"health\":\"\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu142\",\"name\":\"\u4e01\u601d\u742a\",\"gender\":\"F\",\"no\":\"250305\",\"seat\":\"1-6\",\"group\":3,\"birthday\":\"2012-10-12\",\"role\":\"\",\"tags\":[],\"boarding\":false,\"parents\":[{\"name\":\"\u4e01\u519b\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800008006\",\"job\":\"\u52a1\u519c\"},{\"name\":\"\u9a6c\u71d5\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900001514\",\"job\":\"\u81ea\u7531\u804c\u4e1a\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u5bb6\u957f\u914d\u5408\u5ea6\u9ad8\uff0c\u5bb6\u957f\u7fa4\u91cc\u56de\u590d\u53ca\u65f6\",\"study\":\"\u57fa\u7840\u6bd4\u8f83\u8584\u5f31\uff0c\u82f1\u8bed\u5355\u8bcd\u79ef\u7d2f\u4e0d\u591f\",\"strengths\":\"\",\"personality\":\"\u5185\u5411\u5b89\u9759\uff0c\u505a\u4e8b\u8ba4\u771f\u7ec6\u81f4\",\"health\":\"\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu143\",\"name\":\"\u5f20\u715c\u57ce\",\"gender\":\"M\",\"no\":\"250339\",\"seat\":\"4-6\",\"group\":3,\"birthday\":\"2012-12-06\",\"role\":\"\",\"tags\":[],\"boarding\":false,\"parents\":[{\"name\":\"\u5f20\u6d69\",\"rel\":\"\u7236\u4eb2\",\"phone\":\"13800006789\",\"job\":\"\u5de5\u4eba\"},{\"name\":\"\u8d3e\u71d5\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900000045\",\"job\":\"\u81ea\u7531\u804c\u4e1a\"}],\"family\":\"\u53cc\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u5bb6\u957f\u914d\u5408\u5ea6\u9ad8\uff0c\u5bb6\u957f\u7fa4\u91cc\u56de\u590d\u53ca\u65f6\",\"study\":\"\u81ea\u4e3b\u5b66\u4e60\u80fd\u529b\u5f3a\uff0c\u53ef\u4ee5\u5e26\u52a8\u5c0f\u7ec4\u540c\u5b66\",\"strengths\":\"\",\"personality\":\"\u5185\u5411\u5b89\u9759\uff0c\u505a\u4e8b\u8ba4\u771f\u7ec6\u81f4\",\"health\":\"\u5bf9\u82b1\u751f\u8fc7\u654f\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu144\",\"name\":\"\u8463\u777f\u6cfd\",\"gender\":\"M\",\"no\":\"250307\",\"seat\":\"1-4\",\"group\":2,\"birthday\":\"2012-10-18\",\"role\":\"\u6587\u827a\u59d4\u5458\",\"tags\":[],\"boarding\":false,\"parents\":[{\"name\":\"\u8463\u7237\u7237\",\"rel\":\"\u7956\u7236\",\"phone\":\"13700007870\",\"job\":\"\u9000\u4f11\"}],\"family\":\"\u9694\u4ee3\u629a\u517b\",\"familyNote\":\"\u7236\u6bcd\u5728\u5916\u5730\u5de5\u4f5c\uff0c\u7531\u5976\u5976\u7167\u987e\uff0c\u4f5c\u4e1a\u4e3b\u8981\u9760\u81ea\u89c9\",\"study\":\"\u6587\u79d1\u8f83\u597d\uff0c\u7406\u79d1\u8ba1\u7b97\u5bb9\u6613\u5931\u5206\",\"strengths\":\"\",\"personality\":\"\u597d\u80dc\u5fc3\u5f3a\uff0c\u4e0d\u670d\u8f93\",\"health\":\"\",\"note\":\"\",\"comments\":[]},{\"id\":\"stu145\",\"name\":\"\u5362\u660e\u8fdc\",\"gender\":\"M\",\"no\":\"250322\",\"seat\":\"4-2\",\"group\":1,\"birthday\":\"2012-12-25\",\"role\":\"\u6570\u5b66\u8bfe\u4ee3\u8868\",\"tags\":[\"\u5355\u4eb2\"],\"boarding\":false,\"parents\":[{\"name\":\"\u5510\u9759\",\"rel\":\"\u6bcd\u4eb2\",\"phone\":\"13900006095\",\"job\":\"\u533b\u751f\"}],\"family\":\"\u5355\u4eb2\u5bb6\u5ead\",\"familyNote\":\"\u8ddf\u968f\u5988\u5988\u751f\u6d3b\uff0c\u5988\u5988\u5de5\u4f5c\u65f6\u95f4\u957f\uff0c\u5b69\u5b50\u6bd4\u8f83\u72ec\u7acb\",\"study\":\"\u6210\u7ee9\u7a33\u5b9a\u5728\u524d\u5217\uff0c\u6570\u5b66\u548c\u7269\u7406\u662f\u5f3a\u9879\",\"strengths\":\"\",\"personality\":\"\u5185\u5411\u5b89\u9759\uff0c\u505a\u4e8b\u8ba4\u771f\u7ec6\u81f4\",\"health\":\"\",\"note\":\"\",\"comments\":[]}],\"exams\":[{\"id\":\"ex1\",\"name\":\"\u521d\u4e00\u671f\u4e2d\",\"date\":\"2026-04-24\",\"type\":\"\u671f\u4e2d\",\"subjects\":[{\"name\":\"\u8bed\u6587\",\"full\":120},{\"name\":\"\u6570\u5b66\",\"full\":120},{\"name\":\"\u82f1\u8bed\",\"full\":120},{\"name\":\"\u751f\u7269\",\"full\":100},{\"name\":\"\u9053\u6cd5\",\"full\":100},{\"name\":\"\u5386\u53f2\",\"full\":100}],\"scores\":{\"stu100\":{\"\u8bed\u6587\":91,\"\u6570\u5b66\":92,\"\u82f1\u8bed\":84.5,\"\u751f\u7269\":73.5,\"\u9053\u6cd5\":76,\"\u5386\u53f2\":78},\"stu101\":{\"\u8bed\u6587\":115,\"\u6570\u5b66\":107.5,\"\u82f1\u8bed\":114,\"\u751f\u7269\":92,\"\u9053\u6cd5\":98.5,\"\u5386\u53f2\":97.5},\"stu102\":{\"\u8bed\u6587\":114,\"\u6570\u5b66\":100,\"\u82f1\u8bed\":98.5,\"\u751f\u7269\":88.5,\"\u9053\u6cd5\":83.5,\"\u5386\u53f2\":86},\"stu103\":{\"\u8bed\u6587\":83.5,\"\u6570\u5b66\":76,\"\u82f1\u8bed\":77.5,\"\u751f\u7269\":64.5,\"\u9053\u6cd5\":78.5,\"\u5386\u53f2\":75.5},\"stu104\":{\"\u8bed\u6587\":97.5,\"\u6570\u5b66\":106.5,\"\u82f1\u8bed\":103.5,\"\u751f\u7269\":84,\"\u9053\u6cd5\":92.5,\"\u5386\u53f2\":70.5},\"stu105\":{\"\u8bed\u6587\":95.5,\"\u6570\u5b66\":93.5,\"\u82f1\u8bed\":98.5,\"\u751f\u7269\":82,\"\u9053\u6cd5\":83,\"\u5386\u53f2\":68.5},\"stu106\":{\"\u8bed\u6587\":86,\"\u6570\u5b66\":71.5,\"\u82f1\u8bed\":74.5,\"\u751f\u7269\":79,\"\u9053\u6cd5\":89,\"\u5386\u53f2\":78.5},\"stu107\":{\"\u8bed\u6587\":96,\"\u6570\u5b66\":90,\"\u82f1\u8bed\":90.5,\"\u751f\u7269\":80.5,\"\u9053\u6cd5\":78.5,\"\u5386\u53f2\":87.5},\"stu108\":{\"\u8bed\u6587\":86,\"\u6570\u5b66\":67,\"\u82f1\u8bed\":81,\"\u751f\u7269\":79,\"\u9053\u6cd5\":80.5,\"\u5386\u53f2\":77.5},\"stu109\":{\"\u8bed\u6587\":93.5,\"\u6570\u5b66\":102.5,\"\u82f1\u8bed\":101,\"\u751f\u7269\":84,\"\u9053\u6cd5\":92,\"\u5386\u53f2\":90.5},\"stu110\":{\"\u8bed\u6587\":85.5,\"\u6570\u5b66\":74,\"\u82f1\u8bed\":81,\"\u751f\u7269\":73.5,\"\u9053\u6cd5\":81,\"\u5386\u53f2\":74.5},\"stu111\":{\"\u8bed\u6587\":80,\"\u6570\u5b66\":85.5,\"\u82f1\u8bed\":70,\"\u751f\u7269\":70.5,\"\u9053\u6cd5\":66,\"\u5386\u53f2\":67.5},\"stu112\":{\"\u8bed\u6587\":94,\"\u6570\u5b66\":87.5,\"\u82f1\u8bed\":69.5,\"\u751f\u7269\":74.5,\"\u9053\u6cd5\":75,\"\u5386\u53f2\":64.5},\"stu113\":{\"\u8bed\u6587\":90,\"\u6570\u5b66\":75.5,\"\u82f1\u8bed\":81,\"\u751f\u7269\":77.5,\"\u9053\u6cd5\":71.5,\"\u5386\u53f2\":72},\"stu114\":{\"\u8bed\u6587\":118,\"\u6570\u5b66\":115.5,\"\u82f1\u8bed\":105.5,\"\u751f\u7269\":96.5,\"\u9053\u6cd5\":90.5,\"\u5386\u53f2\":94},\"stu115\":{\"\u8bed\u6587\":96.5,\"\u6570\u5b66\":98.5,\"\u82f1\u8bed\":94,\"\u751f\u7269\":86,\"\u9053\u6cd5\":89.5,\"\u5386\u53f2\":94.5},\"stu116\":{\"\u8bed\u6587\":96,\"\u6570\u5b66\":83,\"\u82f1\u8bed\":108.5,\"\u751f\u7269\":81,\"\u9053\u6cd5\":92.5,\"\u5386\u53f2\":78.5},\"stu117\":{\"\u8bed\u6587\":87,\"\u6570\u5b66\":98.5,\"\u82f1\u8bed\":88.5,\"\u751f\u7269\":80.5,\"\u9053\u6cd5\":87.5,\"\u5386\u53f2\":76.5},\"stu118\":{\"\u8bed\u6587\":109,\"\u6570\u5b66\":103,\"\u82f1\u8bed\":107.5,\"\u751f\u7269\":98.5,\"\u9053\u6cd5\":95,\"\u5386\u53f2\":96},\"stu119\":{\"\u8bed\u6587\":87,\"\u6570\u5b66\":79,\"\u82f1\u8bed\":90.5,\"\u751f\u7269\":72.5,\"\u9053\u6cd5\":76,\"\u5386\u53f2\":72.5},\"stu120\":{\"\u8bed\u6587\":96,\"\u6570\u5b66\":90.5,\"\u82f1\u8bed\":104.5,\"\u751f\u7269\":85,\"\u9053\u6cd5\":80.5,\"\u5386\u53f2\":91},\"stu121\":{\"\u8bed\u6587\":118,\"\u6570\u5b66\":118,\"\u82f1\u8bed\":109,\"\u751f\u7269\":98.5,\"\u9053\u6cd5\":98.5,\"\u5386\u53f2\":95.5},\"stu122\":{\"\u8bed\u6587\":118,\"\u6570\u5b66\":105,\"\u82f1\u8bed\":103,\"\u751f\u7269\":98.5,\"\u9053\u6cd5\":98.5,\"\u5386\u53f2\":96.5},\"stu123\":{\"\u8bed\u6587\":103,\"\u6570\u5b66\":97.5,\"\u82f1\u8bed\":83.5,\"\u751f\u7269\":91,\"\u9053\u6cd5\":80.5,\"\u5386\u53f2\":76.5},\"stu124\":{\"\u8bed\u6587\":118,\"\u6570\u5b66\":117,\"\u82f1\u8bed\":118,\"\u751f\u7269\":98.5,\"\u9053\u6cd5\":98.5,\"\u5386\u53f2\":98.5},\"stu125\":{\"\u8bed\u6587\":95,\"\u6570\u5b66\":82.5,\"\u82f1\u8bed\":83.5,\"\u751f\u7269\":85.5,\"\u9053\u6cd5\":79,\"\u5386\u53f2\":69.5},\"stu126\":{\"\u8bed\u6587\":90,\"\u6570\u5b66\":86.5,\"\u82f1\u8bed\":86.5,\"\u751f\u7269\":76.5,\"\u9053\u6cd5\":76.5,\"\u5386\u53f2\":77},\"stu127\":{\"\u8bed\u6587\":116.5,\"\u6570\u5b66\":98,\"\u82f1\u8bed\":104.5,\"\u751f\u7269\":79,\"\u9053\u6cd5\":98.5,\"\u5386\u53f2\":94.5},\"stu128\":{\"\u8bed\u6587\":118,\"\u6570\u5b66\":105,\"\u82f1\u8bed\":92.5,\"\u751f\u7269\":91,\"\u9053\u6cd5\":85.5,\"\u5386\u53f2\":81},\"stu129\":{\"\u8bed\u6587\":90,\"\u6570\u5b66\":87.5,\"\u82f1\u8bed\":84,\"\u751f\u7269\":75.5,\"\u9053\u6cd5\":73,\"\u5386\u53f2\":77.5},\"stu130\":{\"\u8bed\u6587\":77.5,\"\u6570\u5b66\":80.5,\"\u82f1\u8bed\":82.5,\"\u751f\u7269\":75,\"\u9053\u6cd5\":79.5,\"\u5386\u53f2\":85.5},\"stu131\":{\"\u8bed\u6587\":94,\"\u6570\u5b66\":81,\"\u82f1\u8bed\":84,\"\u751f\u7269\":78,\"\u9053\u6cd5\":74.5,\"\u5386\u53f2\":76.5},\"stu132\":{\"\u8bed\u6587\":79.5,\"\u6570\u5b66\":77,\"\u82f1\u8bed\":66.5,\"\u751f\u7269\":74.5,\"\u9053\u6cd5\":64.5,\"\u5386\u53f2\":77},\"stu133\":{\"\u8bed\u6587\":89.5,\"\u6570\u5b66\":83,\"\u82f1\u8bed\":81.5,\"\u751f\u7269\":72.5,\"\u9053\u6cd5\":63.5,\"\u5386\u53f2\":67.5},\"stu134\":{\"\u8bed\u6587\":115.5,\"\u6570\u5b66\":118,\"\u82f1\u8bed\":103,\"\u751f\u7269\":97.5,\"\u9053\u6cd5\":98.5,\"\u5386\u53f2\":98.5},\"stu135\":{\"\u8bed\u6587\":86.5,\"\u6570\u5b66\":90.5,\"\u82f1\u8bed\":81,\"\u751f\u7269\":84,\"\u9053\u6cd5\":68.5,\"\u5386\u53f2\":84.5},\"stu136\":{\"\u8bed\u6587\":92.5,\"\u6570\u5b66\":79,\"\u82f1\u8bed\":90,\"\u751f\u7269\":72,\"\u9053\u6cd5\":79.5,\"\u5386\u53f2\":75},\"stu137\":{\"\u8bed\u6587\":94,\"\u6570\u5b66\":81,\"\u82f1\u8bed\":86.5,\"\u751f\u7269\":78.5,\"\u9053\u6cd5\":74,\"\u5386\u53f2\":76},\"stu138\":{\"\u8bed\u6587\":74.5,\"\u6570\u5b66\":66,\"\u82f1\u8bed\":71.5,\"\u751f\u7269\":61,\"\u9053\u6cd5\":66,\"\u5386\u53f2\":52.5},\"stu139\":{\"\u8bed\u6587\":80.5,\"\u6570\u5b66\":71.5,\"\u82f1\u8bed\":61.5,\"\u751f\u7269\":79.5,\"\u9053\u6cd5\":78.5,\"\u5386\u53f2\":82.5},\"stu140\":{\"\u8bed\u6587\":101,\"\u6570\u5b66\":98,\"\u82f1\u8bed\":96.5,\"\u751f\u7269\":90.5,\"\u9053\u6cd5\":86.5,\"\u5386\u53f2\":90.5},\"stu141\":{\"\u8bed\u6587\":72,\"\u6570\u5b66\":74,\"\u82f1\u8bed\":83,\"\u751f\u7269\":66.5,\"\u9053\u6cd5\":55.5,\"\u5386\u53f2\":77.5},\"stu142\":{\"\u8bed\u6587\":101.5,\"\u6570\u5b66\":87,\"\u82f1\u8bed\":87,\"\u751f\u7269\":77.5,\"\u9053\u6cd5\":79,\"\u5386\u53f2\":86},\"stu143\":{\"\u8bed\u6587\":113,\"\u6570\u5b66\":99.5,\"\u82f1\u8bed\":101.5,\"\u751f\u7269\":89.5,\"\u9053\u6cd5\":82,\"\u5386\u53f2\":87.5},\"stu144\":{\"\u8bed\u6587\":90,\"\u6570\u5b66\":83.5,\"\u82f1\u8bed\":81,\"\u751f\u7269\":82,\"\u9053\u6cd5\":84.5,\"\u5386\u53f2\":91.5},\"stu145\":{\"\u8bed\u6587\":110.5,\"\u6570\u5b66\":108,\"\u82f1\u8bed\":118,\"\u751f\u7269\":97,\"\u9053\u6cd5\":92,\"\u5386\u53f2\":97}}},{\"id\":\"ex2\",\"name\":\"\u521d\u4e00\u671f\u672b\",\"date\":\"2026-06-30\",\"type\":\"\u671f\u672b\",\"subjects\":[{\"name\":\"\u8bed\u6587\",\"full\":120},{\"name\":\"\u6570\u5b66\",\"full\":120},{\"name\":\"\u82f1\u8bed\",\"full\":120},{\"name\":\"\u751f\u7269\",\"full\":100},{\"name\":\"\u9053\u6cd5\",\"full\":100},{\"name\":\"\u5386\u53f2\",\"full\":100}],\"scores\":{\"stu100\":{\"\u8bed\u6587\":93.5,\"\u6570\u5b66\":95,\"\u82f1\u8bed\":95,\"\u751f\u7269\":67,\"\u9053\u6cd5\":94,\"\u5386\u53f2\":79.5},\"stu101\":{\"\u8bed\u6587\":118,\"\u6570\u5b66\":113.5,\"\u82f1\u8bed\":114,\"\u751f\u7269\":98.5,\"\u9053\u6cd5\":98.5,\"\u5386\u53f2\":96.5},\"stu102\":{\"\u8bed\u6587\":116.5,\"\u6570\u5b66\":110,\"\u82f1\u8bed\":99,\"\u751f\u7269\":90.5,\"\u9053\u6cd5\":90.5,\"\u5386\u53f2\":89},\"stu103\":{\"\u8bed\u6587\":76.5,\"\u6570\u5b66\":68.5,\"\u82f1\u8bed\":69.5,\"\u751f\u7269\":54,\"\u9053\u6cd5\":70.5,\"\u5386\u53f2\":70},\"stu104\":{\"\u8bed\u6587\":95.5,\"\u6570\u5b66\":98,\"\u82f1\u8bed\":94.5,\"\u751f\u7269\":81.5,\"\u9053\u6cd5\":89,\"\u5386\u53f2\":77.5},\"stu105\":{\"\u8bed\u6587\":108.5,\"\u6570\u5b66\":99,\"\u82f1\u8bed\":90.5,\"\u751f\u7269\":84,\"\u9053\u6cd5\":79,\"\u5386\u53f2\":66},\"stu106\":{\"\u8bed\u6587\":98.5,\"\u6570\u5b66\":79.5,\"\u82f1\u8bed\":90,\"\u751f\u7269\":77,\"\u9053\u6cd5\":84.5,\"\u5386\u53f2\":77},\"stu107\":{\"\u8bed\u6587\":92.5,\"\u6570\u5b66\":86.5,\"\u82f1\u8bed\":91,\"\u751f\u7269\":87,\"\u9053\u6cd5\":73.5,\"\u5386\u53f2\":82},\"stu108\":{\"\u8bed\u6587\":90,\"\u6570\u5b66\":73.5,\"\u82f1\u8bed\":79.5,\"\u751f\u7269\":72,\"\u9053\u6cd5\":84.5,\"\u5386\u53f2\":73},\"stu109\":{\"\u8bed\u6587\":93.5,\"\u6570\u5b66\":95.5,\"\u82f1\u8bed\":80.5,\"\u751f\u7269\":85,\"\u9053\u6cd5\":86.5,\"\u5386\u53f2\":89.5},\"stu110\":{\"\u8bed\u6587\":76.5,\"\u6570\u5b66\":90,\"\u82f1\u8bed\":86.5,\"\u751f\u7269\":74.5,\"\u9053\u6cd5\":81,\"\u5386\u53f2\":82.5},\"stu111\":{\"\u8bed\u6587\":70.5,\"\u6570\u5b66\":76,\"\u82f1\u8bed\":73.5,\"\u751f\u7269\":63.5,\"\u9053\u6cd5\":71.5,\"\u5386\u53f2\":74},\"stu112\":{\"\u8bed\u6587\":97.5,\"\u6570\u5b66\":87.5,\"\u82f1\u8bed\":79.5,\"\u751f\u7269\":74.5,\"\u9053\u6cd5\":71.5,\"\u5386\u53f2\":74.5},\"stu113\":{\"\u8bed\u6587\":89.5,\"\u6570\u5b66\":78.5,\"\u82f1\u8bed\":86,\"\u751f\u7269\":83.5,\"\u9053\u6cd5\":78,\"\u5386\u53f2\":71},\"stu114\":{\"\u8bed\u6587\":118,\"\u6570\u5b66\":108,\"\u82f1\u8bed\":112.5,\"\u751f\u7269\":96.5,\"\u9053\u6cd5\":95,\"\u5386\u53f2\":94.5},\"stu115\":{\"\u8bed\u6587\":99,\"\u6570\u5b66\":99,\"\u82f1\u8bed\":95.5,\"\u751f\u7269\":87.5,\"\u9053\u6cd5\":95.5,\"\u5386\u53f2\":92},\"stu116\":{\"\u8bed\u6587\":87,\"\u6570\u5b66\":87,\"\u82f1\u8bed\":100,\"\u751f\u7269\":81.5,\"\u9053\u6cd5\":80,\"\u5386\u53f2\":77},\"stu117\":{\"\u8bed\u6587\":84,\"\u6570\u5b66\":93.5,\"\u82f1\u8bed\":86.5,\"\u751f\u7269\":77,\"\u9053\u6cd5\":82.5,\"\u5386\u53f2\":73.5},\"stu118\":{\"\u8bed\u6587\":105.5,\"\u6570\u5b66\":103,\"\u82f1\u8bed\":101.5,\"\u751f\u7269\":90,\"\u9053\u6cd5\":94,\"\u5386\u53f2\":89.5},\"stu119\":{\"\u8bed\u6587\":80.5,\"\u6570\u5b66\":61.5,\"\u82f1\u8bed\":79,\"\u751f\u7269\":66.5,\"\u9053\u6cd5\":71,\"\u5386\u53f2\":69},\"stu120\":{\"\u8bed\u6587\":96,\"\u6570\u5b66\":88,\"\u82f1\u8bed\":106,\"\u751f\u7269\":92,\"\u9053\u6cd5\":86.5,\"\u5386\u53f2\":88.5},\"stu121\":{\"\u8bed\u6587\":118,\"\u6570\u5b66\":114.5,\"\u82f1\u8bed\":107,\"\u751f\u7269\":98.5,\"\u9053\u6cd5\":98.5,\"\u5386\u53f2\":95.5},\"stu122\":{\"\u8bed\u6587\":112,\"\u6570\u5b66\":110,\"\u82f1\u8bed\":106,\"\u751f\u7269\":97.5,\"\u9053\u6cd5\":98.5,\"\u5386\u53f2\":89},\"stu123\":{\"\u8bed\u6587\":98.5,\"\u6570\u5b66\":96,\"\u82f1\u8bed\":94.5,\"\u751f\u7269\":84.5,\"\u9053\u6cd5\":75,\"\u5386\u53f2\":77},\"stu124\":{\"\u8bed\u6587\":118,\"\u6570\u5b66\":116.5,\"\u82f1\u8bed\":113.5,\"\u751f\u7269\":98.5,\"\u9053\u6cd5\":98.5,\"\u5386\u53f2\":95.5},\"stu125\":{\"\u8bed\u6587\":86.5,\"\u6570\u5b66\":85.5,\"\u82f1\u8bed\":85.5,\"\u751f\u7269\":76,\"\u9053\u6cd5\":79.5,\"\u5386\u53f2\":86},\"stu126\":{\"\u8bed\u6587\":101,\"\u6570\u5b66\":85.5,\"\u82f1\u8bed\":89.5,\"\u751f\u7269\":71,\"\u9053\u6cd5\":79,\"\u5386\u53f2\":71},\"stu127\":{\"\u8bed\u6587\":109.5,\"\u6570\u5b66\":95,\"\u82f1\u8bed\":100,\"\u751f\u7269\":79.5,\"\u9053\u6cd5\":91,\"\u5386\u53f2\":91.5},\"stu128\":{\"\u8bed\u6587\":118,\"\u6570\u5b66\":101.5,\"\u82f1\u8bed\":91,\"\u751f\u7269\":86.5,\"\u9053\u6cd5\":82.5,\"\u5386\u53f2\":87.5},\"stu129\":{\"\u8bed\u6587\":90.5,\"\u6570\u5b66\":90.5,\"\u82f1\u8bed\":77.5,\"\u751f\u7269\":69.5,\"\u9053\u6cd5\":78,\"\u5386\u53f2\":57.5},\"stu130\":{\"\u8bed\u6587\":82.5,\"\u6570\u5b66\":83.5,\"\u82f1\u8bed\":90.5,\"\u751f\u7269\":71.5,\"\u9053\u6cd5\":78,\"\u5386\u53f2\":77},\"stu131\":{\"\u8bed\u6587\":90,\"\u6570\u5b66\":84.5,\"\u82f1\u8bed\":76,\"\u751f\u7269\":78,\"\u9053\u6cd5\":68.5,\"\u5386\u53f2\":74.5},\"stu132\":{\"\u8bed\u6587\":77.5,\"\u6570\u5b66\":67.5,\"\u82f1\u8bed\":63,\"\u751f\u7269\":75,\"\u9053\u6cd5\":69.5,\"\u5386\u53f2\":80},\"stu133\":{\"\u8bed\u6587\":84.5,\"\u6570\u5b66\":85,\"\u82f1\u8bed\":85,\"\u751f\u7269\":68,\"\u9053\u6cd5\":67,\"\u5386\u53f2\":67.5},\"stu134\":{\"\u8bed\u6587\":118,\"\u6570\u5b66\":118,\"\u82f1\u8bed\":109.5,\"\u751f\u7269\":97.5,\"\u9053\u6cd5\":98.5,\"\u5386\u53f2\":98.5},\"stu135\":{\"\u8bed\u6587\":89.5,\"\u6570\u5b66\":99.5,\"\u82f1\u8bed\":81,\"\u751f\u7269\":81,\"\u9053\u6cd5\":74.5,\"\u5386\u53f2\":85},\"stu136\":{\"\u8bed\u6587\":87,\"\u6570\u5b66\":76.5,\"\u82f1\u8bed\":92,\"\u751f\u7269\":77.5,\"\u9053\u6cd5\":83.5,\"\u5386\u53f2\":74.5},\"stu137\":{\"\u8bed\u6587\":84,\"\u6570\u5b66\":84,\"\u82f1\u8bed\":92.5,\"\u751f\u7269\":72.5,\"\u9053\u6cd5\":71,\"\u5386\u53f2\":73},\"stu138\":{\"\u8bed\u6587\":73.5,\"\u6570\u5b66\":67.5,\"\u82f1\u8bed\":92.5,\"\u751f\u7269\":62,\"\u9053\u6cd5\":72.5,\"\u5386\u53f2\":58},\"stu139\":{\"\u8bed\u6587\":79.5,\"\u6570\u5b66\":67,\"\u82f1\u8bed\":73,\"\u751f\u7269\":76.5,\"\u9053\u6cd5\":71,\"\u5386\u53f2\":68},\"stu140\":{\"\u8bed\u6587\":103.5,\"\u6570\u5b66\":92,\"\u82f1\u8bed\":97,\"\u751f\u7269\":89.5,\"\u9053\u6cd5\":80,\"\u5386\u53f2\":88},\"stu141\":{\"\u8bed\u6587\":75,\"\u6570\u5b66\":75.5,\"\u82f1\u8bed\":87,\"\u751f\u7269\":61,\"\u9053\u6cd5\":50.5,\"\u5386\u53f2\":70.5},\"stu142\":{\"\u8bed\u6587\":93,\"\u6570\u5b66\":79.5,\"\u82f1\u8bed\":73,\"\u751f\u7269\":86.5,\"\u9053\u6cd5\":77,\"\u5386\u53f2\":75.5},\"stu143\":{\"\u8bed\u6587\":116,\"\u6570\u5b66\":98.5,\"\u82f1\u8bed\":112,\"\u751f\u7269\":97,\"\u9053\u6cd5\":85,\"\u5386\u53f2\":84.5},\"stu144\":{\"\u8bed\u6587\":96.5,\"\u6570\u5b66\":90.5,\"\u82f1\u8bed\":79,\"\u751f\u7269\":78.5,\"\u9053\u6cd5\":85,\"\u5386\u53f2\":92.5},\"stu145\":{\"\u8bed\u6587\":105,\"\u6570\u5b66\":102.5,\"\u82f1\u8bed\":118,\"\u751f\u7269\":96,\"\u9053\u6cd5\":95.5,\"\u5386\u53f2\":97.5}}},{\"id\":\"ex3\",\"name\":\"\u4e5d\u6708\u6708\u8003\",\"date\":\"2026-09-26\",\"type\":\"\u6708\u8003\",\"subjects\":[{\"name\":\"\u8bed\u6587\",\"full\":120},{\"name\":\"\u6570\u5b66\",\"full\":120},{\"name\":\"\u82f1\u8bed\",\"full\":120},{\"name\":\"\u7269\u7406\",\"full\":100},{\"name\":\"\u9053\u6cd5\",\"full\":100},{\"name\":\"\u5386\u53f2\",\"full\":100}],\"scores\":{\"stu100\":{\"\u8bed\u6587\":98,\"\u6570\u5b66\":103.5,\"\u82f1\u8bed\":96.5,\"\u7269\u7406\":70.5,\"\u9053\u6cd5\":88.5,\"\u5386\u53f2\":87.5},\"stu101\":{\"\u8bed\u6587\":118,\"\u6570\u5b66\":115,\"\u82f1\u8bed\":116,\"\u7269\u7406\":98.5,\"\u9053\u6cd5\":98.5,\"\u5386\u53f2\":98.5},\"stu102\":{\"\u8bed\u6587\":118,\"\u6570\u5b66\":114,\"\u82f1\u8bed\":109,\"\u7269\u7406\":77,\"\u9053\u6cd5\":90,\"\u5386\u53f2\":94},\"stu103\":{\"\u8bed\u6587\":71.5,\"\u6570\u5b66\":62.5,\"\u82f1\u8bed\":64.5,\"\u7269\u7406\":50.5,\"\u9053\u6cd5\":64.5,\"\u5386\u53f2\":60},\"stu104\":{\"\u8bed\u6587\":94,\"\u6570\u5b66\":90,\"\u82f1\u8bed\":96.5,\"\u7269\u7406\":70,\"\u9053\u6cd5\":85,\"\u5386\u53f2\":73.5},\"stu105\":{\"\u8bed\u6587\":98,\"\u6570\u5b66\":102,\"\u82f1\u8bed\":96.5,\"\u7269\u7406\":80,\"\u9053\u6cd5\":87.5,\"\u5386\u53f2\":78},\"stu106\":{\"\u8bed\u6587\":97.5,\"\u6570\u5b66\":82,\"\u82f1\u8bed\":81.5,\"\u7269\u7406\":66,\"\u9053\u6cd5\":87,\"\u5386\u53f2\":83.5},\"stu107\":{\"\u8bed\u6587\":91,\"\u6570\u5b66\":80,\"\u82f1\u8bed\":83.5,\"\u7269\u7406\":69,\"\u9053\u6cd5\":68,\"\u5386\u53f2\":78},\"stu108\":{\"\u8bed\u6587\":93.5,\"\u6570\u5b66\":68,\"\u82f1\u8bed\":87,\"\u7269\u7406\":80,\"\u9053\u6cd5\":74.5,\"\u5386\u53f2\":75},\"stu109\":{\"\u8bed\u6587\":94.5,\"\u6570\u5b66\":88.5,\"\u82f1\u8bed\":90,\"\u7269\u7406\":75.5,\"\u9053\u6cd5\":78.5,\"\u5386\u53f2\":83},\"stu110\":{\"\u8bed\u6587\":96.5,\"\u6570\u5b66\":85.5,\"\u82f1\u8bed\":93,\"\u7269\u7406\":59.5,\"\u9053\u6cd5\":85,\"\u5386\u53f2\":88},\"stu111\":{\"\u8bed\u6587\":80.5,\"\u6570\u5b66\":79.5,\"\u82f1\u8bed\":64,\"\u7269\u7406\":58.5,\"\u9053\u6cd5\":68.5,\"\u5386\u53f2\":62},\"stu112\":{\"\u8bed\u6587\":89.5,\"\u6570\u5b66\":87.5,\"\u82f1\u8bed\":67.5,\"\u7269\u7406\":60,\"\u9053\u6cd5\":74,\"\u5386\u53f2\":76.5},\"stu113\":{\"\u8bed\u6587\":106,\"\u6570\u5b66\":85,\"\u82f1\u8bed\":93,\"\u7269\u7406\":84.5,\"\u9053\u6cd5\":83.5,\"\u5386\u53f2\":83},\"stu114\":{\"\u8bed\u6587\":111.5,\"\u6570\u5b66\":118,\"\u82f1\u8bed\":100.5,\"\u7269\u7406\":92,\"\u9053\u6cd5\":93,\"\u5386\u53f2\":95.5},\"stu115\":{\"\u8bed\u6587\":106,\"\u6570\u5b66\":98,\"\u82f1\u8bed\":93.5,\"\u7269\u7406\":78.5,\"\u9053\u6cd5\":93.5,\"\u5386\u53f2\":92.5},\"stu116\":{\"\u8bed\u6587\":86.5,\"\u6570\u5b66\":69.5,\"\u82f1\u8bed\":86,\"\u7269\u7406\":61,\"\u9053\u6cd5\":80.5,\"\u5386\u53f2\":74},\"stu117\":{\"\u8bed\u6587\":77,\"\u6570\u5b66\":85,\"\u82f1\u8bed\":78.5,\"\u7269\u7406\":69.5,\"\u9053\u6cd5\":81.5,\"\u5386\u53f2\":68.5},\"stu118\":{\"\u8bed\u6587\":99.5,\"\u6570\u5b66\":106,\"\u82f1\u8bed\":98,\"\u7269\u7406\":73,\"\u9053\u6cd5\":90,\"\u5386\u53f2\":82.5},\"stu119\":{\"\u8bed\u6587\":72.5,\"\u6570\u5b66\":59.5,\"\u82f1\u8bed\":75.5,\"\u7269\u7406\":45.5,\"\u9053\u6cd5\":72.5,\"\u5386\u53f2\":57},\"stu120\":{\"\u8bed\u6587\":99,\"\u6570\u5b66\":91.5,\"\u82f1\u8bed\":114,\"\u7269\u7406\":70.5,\"\u9053\u6cd5\":88.5,\"\u5386\u53f2\":91},\"stu121\":{\"\u8bed\u6587\":106.5,\"\u6570\u5b66\":108,\"\u82f1\u8bed\":94,\"\u7269\u7406\":76,\"\u9053\u6cd5\":98.5,\"\u5386\u53f2\":91.5},\"stu122\":{\"\u8bed\u6587\":117,\"\u6570\u5b66\":106,\"\u82f1\u8bed\":108,\"\u7269\u7406\":84,\"\u9053\u6cd5\":94.5,\"\u5386\u53f2\":91.5},\"stu123\":{\"\u8bed\u6587\":100,\"\u6570\u5b66\":88.5,\"\u82f1\u8bed\":76,\"\u7269\u7406\":71,\"\u9053\u6cd5\":67.5,\"\u5386\u53f2\":75.5},\"stu124\":{\"\u8bed\u6587\":118,\"\u6570\u5b66\":118,\"\u82f1\u8bed\":114,\"\u7269\u7406\":93.5,\"\u9053\u6cd5\":98,\"\u5386\u53f2\":98.5},\"stu125\":{\"\u8bed\u6587\":94,\"\u6570\u5b66\":89.5,\"\u82f1\u8bed\":88.5,\"\u7269\u7406\":73,\"\u9053\u6cd5\":81,\"\u5386\u53f2\":79},\"stu126\":{\"\u8bed\u6587\":77,\"\u6570\u5b66\":78,\"\u82f1\u8bed\":80.5,\"\u7269\u7406\":62,\"\u9053\u6cd5\":79,\"\u5386\u53f2\":73},\"stu127\":{\"\u8bed\u6587\":107.5,\"\u6570\u5b66\":90.5,\"\u82f1\u8bed\":96.5,\"\u7269\u7406\":75.5,\"\u9053\u6cd5\":96,\"\u5386\u53f2\":89.5},\"stu128\":{\"\u8bed\u6587\":118,\"\u6570\u5b66\":107.5,\"\u82f1\u8bed\":87,\"\u7269\u7406\":70,\"\u9053\u6cd5\":80,\"\u5386\u53f2\":80},\"stu129\":{\"\u8bed\u6587\":78,\"\u6570\u5b66\":79.5,\"\u82f1\u8bed\":75,\"\u7269\u7406\":55.5,\"\u9053\u6cd5\":65,\"\u5386\u53f2\":63},\"stu130\":{\"\u8bed\u6587\":77,\"\u6570\u5b66\":84,\"\u82f1\u8bed\":90.5,\"\u7269\u7406\":76.5,\"\u9053\u6cd5\":80,\"\u5386\u53f2\":74.5},\"stu131\":{\"\u8bed\u6587\":80.5,\"\u6570\u5b66\":78,\"\u82f1\u8bed\":73.5,\"\u7269\u7406\":55.5,\"\u9053\u6cd5\":68.5,\"\u5386\u53f2\":67},\"stu132\":{\"\u8bed\u6587\":78,\"\u6570\u5b66\":83.5,\"\u82f1\u8bed\":67.5,\"\u7269\u7406\":57.5,\"\u9053\u6cd5\":73,\"\u5386\u53f2\":79},\"stu133\":{\"\u8bed\u6587\":86,\"\u6570\u5b66\":72.5,\"\u82f1\u8bed\":86,\"\u7269\u7406\":57,\"\u9053\u6cd5\":65,\"\u5386\u53f2\":66.5},\"stu134\":{\"\u8bed\u6587\":113,\"\u6570\u5b66\":118,\"\u82f1\u8bed\":116.5,\"\u7269\u7406\":89,\"\u9053\u6cd5\":98,\"\u5386\u53f2\":98.5},\"stu135\":{\"\u8bed\u6587\":88,\"\u6570\u5b66\":93,\"\u82f1\u8bed\":81.5,\"\u7269\u7406\":66,\"\u9053\u6cd5\":72.5,\"\u5386\u53f2\":76.5},\"stu136\":{\"\u8bed\u6587\":96,\"\u6570\u5b66\":73.5,\"\u82f1\u8bed\":84,\"\u7269\u7406\":71.5,\"\u9053\u6cd5\":83.5,\"\u5386\u53f2\":71.5},\"stu137\":{\"\u8bed\u6587\":94.5,\"\u6570\u5b66\":85,\"\u82f1\u8bed\":89,\"\u7269\u7406\":78,\"\u9053\u6cd5\":75.5,\"\u5386\u53f2\":77},\"stu138\":{\"\u8bed\u6587\":79,\"\u6570\u5b66\":67,\"\u82f1\u8bed\":88.5,\"\u7269\u7406\":49.5,\"\u9053\u6cd5\":79,\"\u5386\u53f2\":63.5},\"stu139\":{\"\u8bed\u6587\":72,\"\u6570\u5b66\":67.5,\"\u82f1\u8bed\":63,\"\u7269\u7406\":49.5,\"\u9053\u6cd5\":73.5,\"\u5386\u53f2\":72},\"stu140\":{\"\u8bed\u6587\":97.5,\"\u6570\u5b66\":88.5,\"\u82f1\u8bed\":96,\"\u7269\u7406\":71,\"\u9053\u6cd5\":88.5,\"\u5386\u53f2\":83},\"stu141\":{\"\u8bed\u6587\":62,\"\u6570\u5b66\":60.5,\"\u82f1\u8bed\":78.5,\"\u7269\u7406\":51,\"\u9053\u6cd5\":54,\"\u5386\u53f2\":68},\"stu142\":{\"\u8bed\u6587\":89,\"\u6570\u5b66\":70,\"\u82f1\u8bed\":67.5,\"\u7269\u7406\":59.5,\"\u9053\u6cd5\":63,\"\u5386\u53f2\":67},\"stu143\":{\"\u8bed\u6587\":106,\"\u6570\u5b66\":109.5,\"\u82f1\u8bed\":110,\"\u7269\u7406\":72,\"\u9053\u6cd5\":90.5,\"\u5386\u53f2\":91},\"stu144\":{\"\u8bed\u6587\":88,\"\u6570\u5b66\":92.5,\"\u82f1\u8bed\":78.5,\"\u7269\u7406\":74.5,\"\u9053\u6cd5\":90.5,\"\u5386\u53f2\":88},\"stu145\":{\"\u8bed\u6587\":101.5,\"\u6570\u5b66\":106.5,\"\u82f1\u8bed\":118,\"\u7269\u7406\":85.5,\"\u9053\u6cd5\":94.5,\"\u5386\u53f2\":92.5}}},{\"id\":\"ex4\",\"name\":\"\u671f\u4e2d\u8003\u8bd5\",\"date\":\"2026-10-23\",\"type\":\"\u671f\u4e2d\",\"subjects\":[{\"name\":\"\u8bed\u6587\",\"full\":120},{\"name\":\"\u6570\u5b66\",\"full\":120},{\"name\":\"\u82f1\u8bed\",\"full\":120},{\"name\":\"\u7269\u7406\",\"full\":100},{\"name\":\"\u9053\u6cd5\",\"full\":100},{\"name\":\"\u5386\u53f2\",\"full\":100}],\"scores\":{\"stu100\":{\"\u8bed\u6587\":103.5,\"\u6570\u5b66\":99,\"\u82f1\u8bed\":98.5,\"\u7269\u7406\":78,\"\u9053\u6cd5\":92,\"\u5386\u53f2\":87},\"stu101\":{\"\u8bed\u6587\":118,\"\u6570\u5b66\":113.5,\"\u82f1\u8bed\":118,\"\u7269\u7406\":94.5,\"\u9053\u6cd5\":98.5,\"\u5386\u53f2\":98.5},\"stu102\":{\"\u8bed\u6587\":118,\"\u6570\u5b66\":116.5,\"\u82f1\u8bed\":114.5,\"\u7269\u7406\":84,\"\u9053\u6cd5\":89.5,\"\u5386\u53f2\":98.5},\"stu103\":{\"\u8bed\u6587\":65,\"\u6570\u5b66\":65.5,\"\u82f1\u8bed\":58,\"\u7269\u7406\":43.5,\"\u9053\u6cd5\":59,\"\u5386\u53f2\":60.5},\"stu104\":{\"\u8bed\u6587\":90,\"\u6570\u5b66\":83,\"\u82f1\u8bed\":91,\"\u7269\u7406\":67.5,\"\u9053\u6cd5\":82.5,\"\u5386\u53f2\":64},\"stu105\":{\"\u8bed\u6587\":106.5,\"\u6570\u5b66\":97,\"\u82f1\u8bed\":106,\"\u7269\u7406\":82.5,\"\u9053\u6cd5\":83,\"\u5386\u53f2\":78},\"stu106\":{\"\u8bed\u6587\":93.5,\"\u6570\u5b66\":79,\"\u82f1\u8bed\":80.5,\"\u7269\u7406\":72.5,\"\u9053\u6cd5\":87,\"\u5386\u53f2\":82.5},\"stu107\":{\"\u8bed\u6587\":92,\"\u6570\u5b66\":78,\"\u82f1\u8bed\":83.5,\"\u7269\u7406\":66.5,\"\u9053\u6cd5\":71,\"\u5386\u53f2\":76},\"stu108\":{\"\u8bed\u6587\":96,\"\u6570\u5b66\":77.5,\"\u82f1\u8bed\":77,\"\u7269\u7406\":74.5,\"\u9053\u6cd5\":88,\"\u5386\u53f2\":73},\"stu109\":{\"\u8bed\u6587\":88,\"\u6570\u5b66\":90,\"\u82f1\u8bed\":78.5,\"\u7269\u7406\":76.5,\"\u9053\u6cd5\":82,\"\u5386\u53f2\":82},\"stu110\":{\"\u8bed\u6587\":94.5,\"\u6570\u5b66\":91,\"\u82f1\u8bed\":89,\"\u7269\u7406\":64.5,\"\u9053\u6cd5\":86.5,\"\u5386\u53f2\":95},\"stu111\":{\"\u8bed\u6587\":77,\"\u6570\u5b66\":73.5,\"\u82f1\u8bed\":66,\"\u7269\u7406\":54,\"\u9053\u6cd5\":57,\"\u5386\u53f2\":61},\"stu112\":{\"\u8bed\u6587\":91.5,\"\u6570\u5b66\":87,\"\u82f1\u8bed\":66,\"\u7269\u7406\":62.5,\"\u9053\u6cd5\":76,\"\u5386\u53f2\":73.5},\"stu113\":{\"\u8bed\u6587\":104,\"\u6570\u5b66\":86,\"\u82f1\u8bed\":110,\"\u7269\u7406\":83.5,\"\u9053\u6cd5\":94,\"\u5386\u53f2\":86.5},\"stu114\":{\"\u8bed\u6587\":112.5,\"\u6570\u5b66\":109,\"\u82f1\u8bed\":103.5,\"\u7269\u7406\":96.5,\"\u9053\u6cd5\":91,\"\u5386\u53f2\":92},\"stu115\":{\"\u8bed\u6587\":99,\"\u6570\u5b66\":107.5,\"\u82f1\u8bed\":96,\"\u7269\u7406\":76,\"\u9053\u6cd5\":97,\"\u5386\u53f2\":94},\"stu116\":{\"\u8bed\u6587\":76.5,\"\u6570\u5b66\":67,\"\u82f1\u8bed\":89.5,\"\u7269\u7406\":57,\"\u9053\u6cd5\":72.5,\"\u5386\u53f2\":76},\"stu117\":{\"\u8bed\u6587\":80,\"\u6570\u5b66\":75.5,\"\u82f1\u8bed\":77,\"\u7269\u7406\":65,\"\u9053\u6cd5\":80,\"\u5386\u53f2\":63.5},\"stu118\":{\"\u8bed\u6587\":97.5,\"\u6570\u5b66\":104,\"\u82f1\u8bed\":102.5,\"\u7269\u7406\":65.5,\"\u9053\u6cd5\":94.5,\"\u5386\u53f2\":87},\"stu119\":{\"\u8bed\u6587\":66,\"\u6570\u5b66\":57,\"\u82f1\u8bed\":75.5,\"\u7269\u7406\":46.5,\"\u9053\u6cd5\":69.5,\"\u5386\u53f2\":56},\"stu120\":{\"\u8bed\u6587\":106.5,\"\u6570\u5b66\":98.5,\"\u82f1\u8bed\":null,\"\u7269\u7406\":69.5,\"\u9053\u6cd5\":90,\"\u5386\u53f2\":88.5},\"stu121\":{\"\u8bed\u6587\":103.5,\"\u6570\u5b66\":107.5,\"\u82f1\u8bed\":92,\"\u7269\u7406\":70.5,\"\u9053\u6cd5\":98,\"\u5386\u53f2\":90},\"stu122\":{\"\u8bed\u6587\":113.5,\"\u6570\u5b66\":112,\"\u82f1\u8bed\":104.5,\"\u7269\u7406\":80.5,\"\u9053\u6cd5\":94,\"\u5386\u53f2\":87.5},\"stu123\":{\"\u8bed\u6587\":89,\"\u6570\u5b66\":82,\"\u82f1\u8bed\":83,\"\u7269\u7406\":63,\"\u9053\u6cd5\":61,\"\u5386\u53f2\":78.5},\"stu124\":{\"\u8bed\u6587\":118,\"\u6570\u5b66\":117,\"\u82f1\u8bed\":111.5,\"\u7269\u7406\":84.5,\"\u9053\u6cd5\":98.5,\"\u5386\u53f2\":95.5},\"stu125\":{\"\u8bed\u6587\":89,\"\u6570\u5b66\":85.5,\"\u82f1\u8bed\":94.5,\"\u7269\u7406\":73.5,\"\u9053\u6cd5\":85.5,\"\u5386\u53f2\":79},\"stu126\":{\"\u8bed\u6587\":82,\"\u6570\u5b66\":75.5,\"\u82f1\u8bed\":89.5,\"\u7269\u7406\":63.5,\"\u9053\u6cd5\":77.5,\"\u5386\u53f2\":71},\"stu127\":{\"\u8bed\u6587\":117,\"\u6570\u5b66\":83.5,\"\u82f1\u8bed\":101,\"\u7269\u7406\":75.5,\"\u9053\u6cd5\":98.5,\"\u5386\u53f2\":80},\"stu128\":{\"\u8bed\u6587\":118,\"\u6570\u5b66\":107,\"\u82f1\u8bed\":89.5,\"\u7269\u7406\":71,\"\u9053\u6cd5\":82.5,\"\u5386\u53f2\":82},\"stu129\":{\"\u8bed\u6587\":79.5,\"\u6570\u5b66\":75,\"\u82f1\u8bed\":64,\"\u7269\u7406\":57.5,\"\u9053\u6cd5\":76.5,\"\u5386\u53f2\":60.5},\"stu130\":{\"\u8bed\u6587\":83,\"\u6570\u5b66\":82,\"\u82f1\u8bed\":92.5,\"\u7269\u7406\":84.5,\"\u9053\u6cd5\":75.5,\"\u5386\u53f2\":76},\"stu131\":{\"\u8bed\u6587\":74,\"\u6570\u5b66\":66.5,\"\u82f1\u8bed\":71.5,\"\u7269\u7406\":54.5,\"\u9053\u6cd5\":65.5,\"\u5386\u53f2\":60},\"stu132\":{\"\u8bed\u6587\":78,\"\u6570\u5b66\":71.5,\"\u82f1\u8bed\":65,\"\u7269\u7406\":60,\"\u9053\u6cd5\":68,\"\u5386\u53f2\":73.5},\"stu133\":{\"\u8bed\u6587\":85.5,\"\u6570\u5b66\":79.5,\"\u82f1\u8bed\":82.5,\"\u7269\u7406\":62,\"\u9053\u6cd5\":69,\"\u5386\u53f2\":68},\"stu134\":{\"\u8bed\u6587\":115.5,\"\u6570\u5b66\":118,\"\u82f1\u8bed\":115.5,\"\u7269\u7406\":92,\"\u9053\u6cd5\":98.5,\"\u5386\u53f2\":98.5},\"stu135\":{\"\u8bed\u6587\":87.5,\"\u6570\u5b66\":90.5,\"\u82f1\u8bed\":80,\"\u7269\u7406\":67.5,\"\u9053\u6cd5\":64.5,\"\u5386\u53f2\":81.5},\"stu136\":{\"\u8bed\u6587\":99.5,\"\u6570\u5b66\":70,\"\u82f1\u8bed\":85,\"\u7269\u7406\":66,\"\u9053\u6cd5\":75.5,\"\u5386\u53f2\":70.5},\"stu137\":{\"\u8bed\u6587\":90.5,\"\u6570\u5b66\":93,\"\u82f1\u8bed\":91,\"\u7269\u7406\":84,\"\u9053\u6cd5\":73.5,\"\u5386\u53f2\":83},\"stu138\":{\"\u8bed\u6587\":87.5,\"\u6570\u5b66\":69,\"\u82f1\u8bed\":95,\"\u7269\u7406\":56.5,\"\u9053\u6cd5\":77.5,\"\u5386\u53f2\":66},\"stu139\":{\"\u8bed\u6587\":84,\"\u6570\u5b66\":60,\"\u82f1\u8bed\":59.5,\"\u7269\u7406\":55.5,\"\u9053\u6cd5\":69.5,\"\u5386\u53f2\":68.5},\"stu140\":{\"\u8bed\u6587\":85,\"\u6570\u5b66\":88.5,\"\u82f1\u8bed\":98.5,\"\u7269\u7406\":70.5,\"\u9053\u6cd5\":84,\"\u5386\u53f2\":81.5},\"stu141\":{\"\u8bed\u6587\":65,\"\u6570\u5b66\":61.5,\"\u82f1\u8bed\":71.5,\"\u7269\u7406\":43.5,\"\u9053\u6cd5\":51,\"\u5386\u53f2\":61.5},\"stu142\":{\"\u8bed\u6587\":95,\"\u6570\u5b66\":61,\"\u82f1\u8bed\":58,\"\u7269\u7406\":49.5,\"\u9053\u6cd5\":72.5,\"\u5386\u53f2\":65.5},\"stu143\":{\"\u8bed\u6587\":113.5,\"\u6570\u5b66\":102.5,\"\u82f1\u8bed\":109.5,\"\u7269\u7406\":78,\"\u9053\u6cd5\":88,\"\u5386\u53f2\":82.5},\"stu144\":{\"\u8bed\u6587\":89.5,\"\u6570\u5b66\":93.5,\"\u82f1\u8bed\":92.5,\"\u7269\u7406\":73.5,\"\u9053\u6cd5\":91.5,\"\u5386\u53f2\":95.5},\"stu145\":{\"\u8bed\u6587\":102.5,\"\u6570\u5b66\":104.5,\"\u82f1\u8bed\":118,\"\u7269\u7406\":83,\"\u9053\u6cd5\":92,\"\u5386\u53f2\":98.5}}}],\"attendance\":{\"2026-12-02\":{\"stu107\":\"leave\",\"stu130\":\"late\"},\"2026-12-01\":{\"stu112\":\"leave\",\"stu118\":\"late\"},\"2026-11-30\":{},\"2026-11-27\":{\"stu109\":\"absent\"},\"2026-11-26\":{},\"2026-11-25\":{\"stu106\":\"leave\"},\"2026-11-24\":{\"stu122\":\"leave\"},\"2026-11-23\":{\"stu108\":\"leave\"},\"2026-11-20\":{\"stu119\":\"late\"},\"2026-11-19\":{\"stu127\":\"late\"},\"2026-11-18\":{\"stu112\":\"leave\"},\"2026-11-17\":{},\"2026-11-16\":{\"stu134\":\"late\",\"stu133\":\"late\"},\"2026-11-13\":{\"stu131\":\"late\",\"stu102\":\"late\"}},\"points\":[{\"id\":\"p12\",\"sid\":\"stu117\",\"d\":1,\"r\":\"\u4e50\u4e8e\u52a9\u4eba\",\"t\":1796213320364},{\"id\":\"p88\",\"sid\":\"stu144\",\"d\":1,\"r\":\"\u4f5c\u4e1a\u4f18\u79c0\",\"t\":1796206120364},{\"id\":\"p8\",\"sid\":\"stu112\",\"d\":-1,\"r\":\"\u4f5c\u4e1a\u672a\u4ea4\",\"t\":1796202520364},{\"id\":\"p32\",\"sid\":\"stu106\",\"d\":-1,\"r\":\"\u4f5c\u4e1a\u672a\u4ea4\",\"t\":1796198920364},{\"id\":\"p42\",\"sid\":\"stu106\",\"d\":3,\"r\":\"\u4e3a\u73ed\u4e89\u5149\",\"t\":1796137720364},{\"id\":\"p60\",\"sid\":\"stu115\",\"d\":1,\"r\":\"\u79ef\u6781\u53d1\u8a00\",\"t\":1796134120364},{\"id\":\"p6\",\"sid\":\"stu103\",\"d\":1,\"r\":\"\u79ef\u6781\u53d1\u8a00\",\"t\":1796130520364},{\"id\":\"p16\",\"sid\":\"stu129\",\"d\":1,\"r\":\"\u4f5c\u4e1a\u4f18\u79c0\",\"t\":1796130520364},{\"id\":\"p38\",\"sid\":\"stu122\",\"d\":1,\"r\":\"\u503c\u65e5\u8ba4\u771f\",\"t\":1796119720364},{\"id\":\"p71\",\"sid\":\"stu143\",\"d\":-1,\"r\":\"\u4f5c\u4e1a\u672a\u4ea4\",\"t\":1796119720364},{\"id\":\"p21\",\"sid\":\"stu139\",\"d\":1,\"r\":\"\u503c\u65e5\u8ba4\u771f\",\"t\":1796116120364},{\"id\":\"p95\",\"sid\":\"stu125\",\"d\":1,\"r\":\"\u4e50\u4e8e\u52a9\u4eba\",\"t\":1796051320364},{\"id\":\"p36\",\"sid\":\"stu108\",\"d\":1,\"r\":\"\u4e50\u4e8e\u52a9\u4eba\",\"t\":1796047720364},{\"id\":\"p86\",\"sid\":\"stu119\",\"d\":1,\"r\":\"\u79ef\u6781\u53d1\u8a00\",\"t\":1796044120364},{\"id\":\"p18\",\"sid\":\"stu108\",\"d\":1,\"r\":\"\u79ef\u6781\u53d1\u8a00\",\"t\":1796040520364},{\"id\":\"p92\",\"sid\":\"stu140\",\"d\":-2,\"r\":\"\u8fdd\u53cd\u7eaa\u5f8b\",\"t\":1796036920364},{\"id\":\"p22\",\"sid\":\"stu119\",\"d\":1,\"r\":\"\u79ef\u6781\u53d1\u8a00\",\"t\":1796033320364},{\"id\":\"p68\",\"sid\":\"stu131\",\"d\":3,\"r\":\"\u4e3a\u73ed\u4e89\u5149\",\"t\":1796033320364},{\"id\":\"p15\",\"sid\":\"stu124\",\"d\":-1,\"r\":\"\u4f5c\u4e1a\u672a\u4ea4\",\"t\":1796026120364},{\"id\":\"p34\",\"sid\":\"stu145\",\"d\":-2,\"r\":\"\u8fdd\u53cd\u7eaa\u5f8b\",\"t\":1796026120364},{\"id\":\"p3\",\"sid\":\"stu127\",\"d\":1,\"r\":\"\u4e50\u4e8e\u52a9\u4eba\",\"t\":1795961320364},{\"id\":\"p56\",\"sid\":\"stu110\",\"d\":2,\"r\":\"\u8003\u8bd5\u8fdb\u6b65\",\"t\":1795957720364},{\"id\":\"p45\",\"sid\":\"stu137\",\"d\":1,\"r\":\"\u4f5c\u4e1a\u4f18\u79c0\",\"t\":1795939720364},{\"id\":\"p62\",\"sid\":\"stu108\",\"d\":1,\"r\":\"\u79ef\u6781\u53d1\u8a00\",\"t\":1795874920364},{\"id\":\"p48\",\"sid\":\"stu123\",\"d\":1,\"r\":\"\u4f5c\u4e1a\u4f18\u79c0\",\"t\":1795860520364},{\"id\":\"p17\",\"sid\":\"stu102\",\"d\":1,\"r\":\"\u503c\u65e5\u8ba4\u771f\",\"t\":1795856920364},{\"id\":\"p28\",\"sid\":\"stu133\",\"d\":2,\"r\":\"\u8003\u8bd5\u8fdb\u6b65\",\"t\":1795856920364},{\"id\":\"p117\",\"sid\":\"stu111\",\"d\":2,\"r\":\"\u8003\u8bd5\u8fdb\u6b65\",\"t\":1795853320364},{\"id\":\"p4\",\"sid\":\"stu120\",\"d\":-1,\"r\":\"\u4e0a\u8bfe\u8d70\u795e\",\"t\":1795792120364},{\"id\":\"p10\",\"sid\":\"stu103\",\"d\":2,\"r\":\"\u8003\u8bd5\u8fdb\u6b65\",\"t\":1795792120364},{\"id\":\"p74\",\"sid\":\"stu108\",\"d\":-2,\"r\":\"\u8fdd\u53cd\u7eaa\u5f8b\",\"t\":1795792120364},{\"id\":\"p113\",\"sid\":\"stu142\",\"d\":3,\"r\":\"\u4e3a\u73ed\u4e89\u5149\",\"t\":1795792120364},{\"id\":\"p58\",\"sid\":\"stu129\",\"d\":1,\"r\":\"\u503c\u65e5\u8ba4\u771f\",\"t\":1795781320364},{\"id\":\"p55\",\"sid\":\"stu136\",\"d\":-1,\"r\":\"\u4e0a\u8bfe\u8d70\u795e\",\"t\":1795705720364},{\"id\":\"p67\",\"sid\":\"stu101\",\"d\":3,\"r\":\"\u4e3a\u73ed\u4e89\u5149\",\"t\":1795705720364},{\"id\":\"p75\",\"sid\":\"stu127\",\"d\":1,\"r\":\"\u4e50\u4e8e\u52a9\u4eba\",\"t\":1795691320364},{\"id\":\"p27\",\"sid\":\"stu135\",\"d\":1,\"r\":\"\u79ef\u6781\u53d1\u8a00\",\"t\":1795687720364},{\"id\":\"p103\",\"sid\":\"stu119\",\"d\":1,\"r\":\"\u4e50\u4e8e\u52a9\u4eba\",\"t\":1795687720364},{\"id\":\"p29\",\"sid\":\"stu134\",\"d\":1,\"r\":\"\u4f5c\u4e1a\u4f18\u79c0\",\"t\":1795684120364},{\"id\":\"p39\",\"sid\":\"stu135\",\"d\":1,\"r\":\"\u79ef\u6781\u53d1\u8a00\",\"t\":1795684120364},{\"id\":\"p106\",\"sid\":\"stu141\",\"d\":1,\"r\":\"\u4f5c\u4e1a\u4f18\u79c0\",\"t\":1795680520364},{\"id\":\"p93\",\"sid\":\"stu127\",\"d\":2,\"r\":\"\u8003\u8bd5\u8fdb\u6b65\",\"t\":1795619320364},{\"id\":\"p112\",\"sid\":\"stu114\",\"d\":-1,\"r\":\"\u8fdf\u5230\",\"t\":1795619320364},{\"id\":\"p64\",\"sid\":\"stu124\",\"d\":-1,\"r\":\"\u4f5c\u4e1a\u672a\u4ea4\",\"t\":1795608520364},{\"id\":\"p20\",\"sid\":\"stu143\",\"d\":-1,\"r\":\"\u4f5c\u4e1a\u672a\u4ea4\",\"t\":1795597720364},{\"id\":\"p24\",\"sid\":\"stu101\",\"d\":1,\"r\":\"\u4e50\u4e8e\u52a9\u4eba\",\"t\":1795597720364},{\"id\":\"p98\",\"sid\":\"stu129\",\"d\":2,\"r\":\"\u8003\u8bd5\u8fdb\u6b65\",\"t\":1795594120364},{\"id\":\"p23\",\"sid\":\"stu118\",\"d\":1,\"r\":\"\u79ef\u6781\u53d1\u8a00\",\"t\":1795532920364},{\"id\":\"p54\",\"sid\":\"stu124\",\"d\":2,\"r\":\"\u8003\u8bd5\u8fdb\u6b65\",\"t\":1795532920364},{\"id\":\"p72\",\"sid\":\"stu139\",\"d\":3,\"r\":\"\u4e3a\u73ed\u4e89\u5149\",\"t\":1795529320364},{\"id\":\"p118\",\"sid\":\"stu137\",\"d\":-2,\"r\":\"\u8fdd\u53cd\u7eaa\u5f8b\",\"t\":1795529320364},{\"id\":\"p50\",\"sid\":\"stu104\",\"d\":2,\"r\":\"\u8003\u8bd5\u8fdb\u6b65\",\"t\":1795518520364},{\"id\":\"p7\",\"sid\":\"stu116\",\"d\":2,\"r\":\"\u8003\u8bd5\u8fdb\u6b65\",\"t\":1795439320364},{\"id\":\"p85\",\"sid\":\"stu128\",\"d\":-1,\"r\":\"\u4e0a\u8bfe\u8d70\u795e\",\"t\":1795439320364},{\"id\":\"p96\",\"sid\":\"stu116\",\"d\":-1,\"r\":\"\u4f5c\u4e1a\u672a\u4ea4\",\"t\":1795439320364},{\"id\":\"p83\",\"sid\":\"stu126\",\"d\":1,\"r\":\"\u503c\u65e5\u8ba4\u771f\",\"t\":1795435720364},{\"id\":\"p19\",\"sid\":\"stu125\",\"d\":3,\"r\":\"\u4e3a\u73ed\u4e89\u5149\",\"t\":1795432120364},{\"id\":\"p63\",\"sid\":\"stu136\",\"d\":-1,\"r\":\"\u8fdf\u5230\",\"t\":1795432120364},{\"id\":\"p69\",\"sid\":\"stu124\",\"d\":-2,\"r\":\"\u8fdd\u53cd\u7eaa\u5f8b\",\"t\":1795432120364},{\"id\":\"p79\",\"sid\":\"stu130\",\"d\":2,\"r\":\"\u8003\u8bd5\u8fdb\u6b65\",\"t\":1795428520364},{\"id\":\"p5\",\"sid\":\"stu119\",\"d\":1,\"r\":\"\u503c\u65e5\u8ba4\u771f\",\"t\":1795421320364},{\"id\":\"p61\",\"sid\":\"stu130\",\"d\":-1,\"r\":\"\u4e0a\u8bfe\u8d70\u795e\",\"t\":1795421320364},{\"id\":\"p82\",\"sid\":\"stu102\",\"d\":1,\"r\":\"\u503c\u65e5\u8ba4\u771f\",\"t\":1795349320364},{\"id\":\"p30\",\"sid\":\"stu117\",\"d\":1,\"r\":\"\u4e50\u4e8e\u52a9\u4eba\",\"t\":1795273720364},{\"id\":\"p70\",\"sid\":\"stu117\",\"d\":2,\"r\":\"\u8003\u8bd5\u8fdb\u6b65\",\"t\":1795270120364},{\"id\":\"p77\",\"sid\":\"stu138\",\"d\":1,\"r\":\"\u4f5c\u4e1a\u4f18\u79c0\",\"t\":1795262920364},{\"id\":\"p78\",\"sid\":\"stu143\",\"d\":-1,\"r\":\"\u4e0a\u8bfe\u8d70\u795e\",\"t\":1795259320364},{\"id\":\"p59\",\"sid\":\"stu120\",\"d\":1,\"r\":\"\u4f5c\u4e1a\u4f18\u79c0\",\"t\":1795255720364},{\"id\":\"p115\",\"sid\":\"stu128\",\"d\":3,\"r\":\"\u4e3a\u73ed\u4e89\u5149\",\"t\":1795255720364},{\"id\":\"p40\",\"sid\":\"stu145\",\"d\":1,\"r\":\"\u503c\u65e5\u8ba4\u771f\",\"t\":1795252120364},{\"id\":\"p57\",\"sid\":\"stu145\",\"d\":2,\"r\":\"\u8003\u8bd5\u8fdb\u6b65\",\"t\":1795180120364},{\"id\":\"p84\",\"sid\":\"stu107\",\"d\":1,\"r\":\"\u4e50\u4e8e\u52a9\u4eba\",\"t\":1795169320364},{\"id\":\"p31\",\"sid\":\"stu119\",\"d\":-1,\"r\":\"\u4f5c\u4e1a\u672a\u4ea4\",\"t\":1795097320364},{\"id\":\"p33\",\"sid\":\"stu120\",\"d\":1,\"r\":\"\u503c\u65e5\u8ba4\u771f\",\"t\":1795090120364},{\"id\":\"p110\",\"sid\":\"stu140\",\"d\":1,\"r\":\"\u4f5c\u4e1a\u4f18\u79c0\",\"t\":1795086520364},{\"id\":\"p25\",\"sid\":\"stu107\",\"d\":1,\"r\":\"\u79ef\u6781\u53d1\u8a00\",\"t\":1795010920364},{\"id\":\"p81\",\"sid\":\"stu121\",\"d\":1,\"r\":\"\u4f5c\u4e1a\u4f18\u79c0\",\"t\":1795010920364},{\"id\":\"p76\",\"sid\":\"stu124\",\"d\":2,\"r\":\"\u8003\u8bd5\u8fdb\u6b65\",\"t\":1795000120364},{\"id\":\"p107\",\"sid\":\"stu109\",\"d\":3,\"r\":\"\u4e3a\u73ed\u4e89\u5149\",\"t\":1795000120364},{\"id\":\"p1\",\"sid\":\"stu137\",\"d\":1,\"r\":\"\u503c\u65e5\u8ba4\u771f\",\"t\":1794989320364},{\"id\":\"p11\",\"sid\":\"stu127\",\"d\":3,\"r\":\"\u4e3a\u73ed\u4e89\u5149\",\"t\":1794913720364},{\"id\":\"p111\",\"sid\":\"stu108\",\"d\":-1,\"r\":\"\u4f5c\u4e1a\u672a\u4ea4\",\"t\":1794910120364},{\"id\":\"p52\",\"sid\":\"stu115\",\"d\":-1,\"r\":\"\u4f5c\u4e1a\u672a\u4ea4\",\"t\":1794906520364},{\"id\":\"p90\",\"sid\":\"stu142\",\"d\":3,\"r\":\"\u4e3a\u73ed\u4e89\u5149\",\"t\":1794906520364},{\"id\":\"p87\",\"sid\":\"stu102\",\"d\":1,\"r\":\"\u79ef\u6781\u53d1\u8a00\",\"t\":1794902920364},{\"id\":\"p108\",\"sid\":\"stu129\",\"d\":1,\"r\":\"\u79ef\u6781\u53d1\u8a00\",\"t\":1794841720364},{\"id\":\"p94\",\"sid\":\"stu137\",\"d\":1,\"r\":\"\u79ef\u6781\u53d1\u8a00\",\"t\":1794838120364},{\"id\":\"p119\",\"sid\":\"stu125\",\"d\":-1,\"r\":\"\u8fdf\u5230\",\"t\":1794838120364},{\"id\":\"p2\",\"sid\":\"stu112\",\"d\":1,\"r\":\"\u503c\u65e5\u8ba4\u771f\",\"t\":1794830920364},{\"id\":\"p114\",\"sid\":\"stu127\",\"d\":1,\"r\":\"\u503c\u65e5\u8ba4\u771f\",\"t\":1794830920364},{\"id\":\"p99\",\"sid\":\"stu103\",\"d\":1,\"r\":\"\u503c\u65e5\u8ba4\u771f\",\"t\":1794827320364},{\"id\":\"p46\",\"sid\":\"stu109\",\"d\":1,\"r\":\"\u503c\u65e5\u8ba4\u771f\",\"t\":1794816520364},{\"id\":\"p35\",\"sid\":\"stu142\",\"d\":3,\"r\":\"\u4e3a\u73ed\u4e89\u5149\",\"t\":1794751720364},{\"id\":\"p73\",\"sid\":\"stu143\",\"d\":3,\"r\":\"\u4e3a\u73ed\u4e89\u5149\",\"t\":1794740920364},{\"id\":\"p43\",\"sid\":\"stu127\",\"d\":-1,\"r\":\"\u8fdf\u5230\",\"t\":1794665320364},{\"id\":\"p65\",\"sid\":\"stu108\",\"d\":1,\"r\":\"\u79ef\u6781\u53d1\u8a00\",\"t\":1794647320364},{\"id\":\"p37\",\"sid\":\"stu110\",\"d\":1,\"r\":\"\u503c\u65e5\u8ba4\u771f\",\"t\":1794578920364},{\"id\":\"p80\",\"sid\":\"stu102\",\"d\":2,\"r\":\"\u8003\u8bd5\u8fdb\u6b65\",\"t\":1794568120364},{\"id\":\"p0\",\"sid\":\"stu114\",\"d\":2,\"r\":\"\u8003\u8bd5\u8fdb\u6b65\",\"t\":1794564520364},{\"id\":\"p89\",\"sid\":\"stu119\",\"d\":1,\"r\":\"\u4f5c\u4e1a\u4f18\u79c0\",\"t\":1794557320364},{\"id\":\"p26\",\"sid\":\"stu131\",\"d\":2,\"r\":\"\u8003\u8bd5\u8fdb\u6b65\",\"t\":1794496120364},{\"id\":\"p102\",\"sid\":\"stu126\",\"d\":3,\"r\":\"\u4e3a\u73ed\u4e89\u5149\",\"t\":1794474520364},{\"id\":\"p9\",\"sid\":\"stu112\",\"d\":1,\"r\":\"\u4e50\u4e8e\u52a9\u4eba\",\"t\":1794406120364},{\"id\":\"p105\",\"sid\":\"stu132\",\"d\":1,\"r\":\"\u4e50\u4e8e\u52a9\u4eba\",\"t\":1794402520364},{\"id\":\"p13\",\"sid\":\"stu144\",\"d\":1,\"r\":\"\u79ef\u6781\u53d1\u8a00\",\"t\":1794323320364},{\"id\":\"p41\",\"sid\":\"stu116\",\"d\":3,\"r\":\"\u4e3a\u73ed\u4e89\u5149\",\"t\":1794319720364},{\"id\":\"p51\",\"sid\":\"stu120\",\"d\":3,\"r\":\"\u4e3a\u73ed\u4e89\u5149\",\"t\":1794319720364},{\"id\":\"p14\",\"sid\":\"stu130\",\"d\":1,\"r\":\"\u4e50\u4e8e\u52a9\u4eba\",\"t\":1794312520364},{\"id\":\"p44\",\"sid\":\"stu143\",\"d\":1,\"r\":\"\u4e50\u4e8e\u52a9\u4eba\",\"t\":1794308920364},{\"id\":\"p100\",\"sid\":\"stu110\",\"d\":3,\"r\":\"\u4e3a\u73ed\u4e89\u5149\",\"t\":1794305320364},{\"id\":\"p49\",\"sid\":\"stu125\",\"d\":2,\"r\":\"\u8003\u8bd5\u8fdb\u6b65\",\"t\":1794301720364},{\"id\":\"p116\",\"sid\":\"stu129\",\"d\":1,\"r\":\"\u79ef\u6781\u53d1\u8a00\",\"t\":1794298120364},{\"id\":\"p47\",\"sid\":\"stu138\",\"d\":1,\"r\":\"\u503c\u65e5\u8ba4\u771f\",\"t\":1794236920364},{\"id\":\"p109\",\"sid\":\"stu131\",\"d\":1,\"r\":\"\u4f5c\u4e1a\u4f18\u79c0\",\"t\":1794233320364},{\"id\":\"p91\",\"sid\":\"stu139\",\"d\":1,\"r\":\"\u4e50\u4e8e\u52a9\u4eba\",\"t\":1794226120364},{\"id\":\"p104\",\"sid\":\"stu142\",\"d\":2,\"r\":\"\u8003\u8bd5\u8fdb\u6b65\",\"t\":1794226120364},{\"id\":\"p53\",\"sid\":\"stu143\",\"d\":-1,\"r\":\"\u8fdf\u5230\",\"t\":1794222520364},{\"id\":\"p101\",\"sid\":\"stu126\",\"d\":3,\"r\":\"\u4e3a\u73ed\u4e89\u5149\",\"t\":1794222520364},{\"id\":\"p97\",\"sid\":\"stu103\",\"d\":1,\"r\":\"\u4e50\u4e8e\u52a9\u4eba\",\"t\":1794215320364},{\"id\":\"p66\",\"sid\":\"stu103\",\"d\":3,\"r\":\"\u4e3a\u73ed\u4e89\u5149\",\"t\":1794211720364}],\"records\":[{\"id\":\"r0\",\"sid\":\"stu103\",\"type\":\"\u8c08\u8bdd\",\"text\":\"\u671f\u4e2d\u82f1\u8bed\u7f3a\u8003\uff0c\u4e86\u89e3\u60c5\u51b5\u4e3a\u53d1\u70e7\u8bf7\u5047\uff0c\u5df2\u5b89\u6392\u8865\u8003\",\"date\":\"2026-11-27\"},{\"id\":\"r1\",\"sid\":\"stu110\",\"type\":\"\u8868\u626c\",\"text\":\"\u4e3b\u52a8\u5e2e\u52a9\u540c\u5b66\u8bb2\u89e3\u6570\u5b66\u9519\u9898\uff0c\u5728\u73ed\u4f1a\u4e0a\u63d0\u51fa\u8868\u626c\",\"date\":\"2026-12-02\"},{\"id\":\"r2\",\"sid\":\"stu117\",\"type\":\"\u5bb6\u8bbf\",\"text\":\"\u5bb6\u8bbf\uff1a\u5976\u5976\u53cd\u6620\u665a\u4e0a\u73a9\u624b\u673a\u65f6\u95f4\u504f\u957f\uff0c\u7ea6\u5b9a\u6bcf\u5929 9 \u70b9\u4ea4\u624b\u673a\",\"date\":\"2026-11-23\"},{\"id\":\"r3\",\"sid\":\"stu124\",\"type\":\"\u83b7\u5956\",\"text\":\"\u6821\u8fd0\u4f1a 400 \u7c73\u7b2c\u4e8c\u540d\",\"date\":\"2026-11-30\"},{\"id\":\"r4\",\"sid\":\"stu131\",\"type\":\"\u8c08\u8bdd\",\"text\":\"\u6700\u8fd1\u4e0a\u8bfe\u6ce8\u610f\u529b\u4e0d\u96c6\u4e2d\uff0c\u8c08\u8bdd\u540e\u8868\u793a\u613f\u610f\u8c03\u6574\u4f5c\u606f\",\"date\":\"2026-11-18\"},{\"id\":\"r5\",\"sid\":\"stu138\",\"type\":\"\u63d0\u9192\",\"text\":\"\u8fde\u7eed\u4e24\u6b21\u4f5c\u4e1a\u672a\u6309\u65f6\u63d0\u4ea4\uff0c\u5df2\u4e0e\u5bb6\u957f\u7535\u8bdd\u6c9f\u901a\",\"date\":\"2026-11-11\"},{\"id\":\"r6\",\"sid\":\"stu145\",\"type\":\"\u83b7\u5956\",\"text\":\"\u533a\u4f5c\u6587\u6bd4\u8d5b\u4e8c\u7b49\u5956\",\"date\":\"2026-11-26\"},{\"id\":\"r7\",\"sid\":\"stu106\",\"type\":\"\u8868\u626c\",\"text\":\"\u4e3b\u52a8\u627f\u62c5\u9ed1\u677f\u62a5\u8bbe\u8ba1\uff0c\u6392\u7248\u548c\u914d\u8272\u5f88\u7528\u5fc3\",\"date\":\"2026-11-15\"},{\"id\":\"r8\",\"sid\":\"stu113\",\"type\":\"\u8c08\u8bdd\",\"text\":\"\u60c5\u7eea\u4f4e\u843d\uff0c\u81ea\u8ff0\u548c\u540c\u684c\u95f9\u77db\u76fe\uff0c\u5df2\u8c03\u89e3\",\"date\":\"2026-11-20\"},{\"id\":\"r9\",\"sid\":\"stu120\",\"type\":\"\u5bb6\u8bbf\",\"text\":\"\u7535\u8bdd\u5bb6\u8bbf\uff1a\u5988\u5988\u5e0c\u671b\u591a\u5173\u6ce8\u5b69\u5b50\u7684\u6570\u5b66\",\"date\":\"2026-11-07\"}],\"todos\":[{\"id\":\"t1\",\"text\":\"\u5468\u4e94\u524d\u6536\u9f50\u79cb\u6e38\u5b89\u5168\u56de\u6267\",\"done\":false},{\"id\":\"t2\",\"text\":\"\u51c6\u5907\u5468\u4e00\u73ed\u4f1a\u8bfe\uff1a\u671f\u4e2d\u8003\u8bd5\u603b\u7ed3\",\"done\":false},{\"id\":\"t3\",\"text\":\"\u8054\u7cfb 3 \u4f4d\u6210\u7ee9\u4e0b\u6ed1\u5b66\u751f\u7684\u5bb6\u957f\",\"done\":false},{\"id\":\"t4\",\"text\":\"\u63d0\u4ea4\u5341\u6708\u73ed\u7ea7\u5b89\u5168\u6559\u80b2\u8bb0\u5f55\",\"done\":true}],\"chats\":[]}");
const CLASSROOM_ART = (function () {
  var INK = '#171717';
  var GROUPS = [
    { name: '第一组', color: '#e5483b' },
    { name: '第二组', color: '#2f7ff0' },
    { name: '第三组', color: '#f2b01e' },
    { name: '第四组', color: '#14b0a6' },
    { name: '第五组', color: '#7a5af5' },
    { name: '第六组', color: '#3ea35c' }
  ];

  function r1(v) { return Math.round(v * 10) / 10; }
  function at(o) {
    var s = '';
    for (var k in o) {
      if (o[k] === undefined || o[k] === null || o[k] === false) continue;
      s += ' ' + k + '="' + o[k] + '"';
    }
    return s;
  }
  function T(name, o, inner) {
    return '<' + name + at(o) + (inner === undefined ? '/>' : '>' + inner + '</' + name + '>');
  }
  function rect(x, y, w, h, rx, fill, extra) {
    var o = { x: r1(x), y: r1(y), width: r1(w), height: r1(h) };
    if (rx) o.rx = rx;
    if (fill) o.fill = fill;
    if (extra) for (var k in extra) o[k] = extra[k];
    return T('rect', o);
  }
  function circ(cx, cy, r, fill, extra) {
    var o = { cx: r1(cx), cy: r1(cy), r: r }; if (fill) o.fill = fill;
    if (extra) for (var k in extra) o[k] = extra[k];
    return T('circle', o);
  }
  function ell(cx, cy, rx, ry, fill, extra) {
    var o = { cx: r1(cx), cy: r1(cy), rx: rx, ry: ry }; if (fill) o.fill = fill;
    if (extra) for (var k in extra) o[k] = extra[k];
    return T('ellipse', o);
  }
  function path(d, fill, extra) {
    var o = { d: d }; if (fill) o.fill = fill;
    if (extra) for (var k in extra) o[k] = extra[k];
    return T('path', o);
  }
  function poly(pts, fill, extra) {
    var o = { points: pts.map(function (p) { return r1(p[0]) + ',' + r1(p[1]); }).join(' ') };
    if (fill) o.fill = fill;
    if (extra) for (var k in extra) o[k] = extra[k];
    return T('polygon', o);
  }
  function txt(x, y, s, extra) {
    var o = { x: r1(x), y: r1(y) };
    if (extra) for (var k in extra) o[k] = extra[k];
    return T('text', o, s);
  }
  function escx(s) {
    return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }
  function hash(str) {
    var h = 2166136261;
    str = String(str);
    for (var i = 0; i < str.length; i++) { h ^= str.charCodeAt(i); h = Math.imul(h, 16777619); }
    return h >>> 0;
  }
  function rng(seed) {
    return function () {
      seed |= 0; seed = seed + 0x6D2B79F5 | 0;
      var t = Math.imul(seed ^ seed >>> 15, 1 | seed);
      t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
      return ((t ^ t >>> 14) >>> 0) / 4294967296;
    };
  }
  function groupColor(i) { return GROUPS[((i % GROUPS.length) + GROUPS.length) % GROUPS.length].color; }

  /* ---------- 布局 ---------- */
  /* extra：根据屏幕宽高比加宽教室两侧（放图书角、生物角等），避免左右大片留白 */
  function layout(rows, pairs, extra) {
    var L = { rows: rows, pairs: pairs };
    extra = Math.max(0, Math.round(extra || 0));
    L.DW = 92; L.DD = 44; L.DF = 10; L.LEG = 18;
    L.PAIR = L.DW * 2; L.AISLE = 58; L.SIDE = 96; L.WT = 16;
    var ae = pairs > 1 ? Math.min(56, Math.floor(extra * 0.07)) : 0;
    L.AISLE += ae; extra -= ae * (pairs - 1);
    var half = Math.min(320, Math.floor(extra / 2));   // 两侧各最多加宽 320，再宽就留一点边距
    L.SIDEL = L.SIDE + half; L.SIDER = L.SIDE + half;
    L.FRONT = 0;              // 嵌入态不画前墙
    L.PLAT = 0;               // 嵌入态不画讲台
    L.ROW = 112;              // 行距
    L.gridW = pairs * L.PAIR + (pairs - 1) * L.AISLE;
    L.W = L.gridW + L.SIDEL + L.SIDER + 2 * L.WT;
    L.gx0 = L.WT + L.SIDEL; L.gx1 = L.gx0 + L.gridW;
    L.row0 = 24;
    L.BACK = 24;
    L.H = L.row0 + rows * L.ROW + L.BACK + L.WT;
    L.seatX = function (c) {
      var p = Math.floor(c / 2), s = c % 2;
      return L.gx0 + p * (L.PAIR + L.AISLE) + s * L.DW;
    };
    L.seatY = function (r) { return L.row0 + r * L.ROW; };
    L.headX = function (c) { return L.seatX(c) + L.DW / 2; };
    L.headY = function (r) { return L.seatY(r) + L.DD + 2; };
    return L;
  }

  /* ---------- 公共 defs ---------- */
  function defs() {
    return '<defs>' +
      '<filter id="fxShadow" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="9"/></filter>' +
      '<filter id="fxShadowS" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="2.2"/></filter>' +
      '<filter id="fxLight" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="7"/></filter>' +
      '<linearGradient id="gFloor" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#efefed"/><stop offset="1" stop-color="#f3f3f1"/></linearGradient>' +
      '<linearGradient id="gWall" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f9f9f8"/><stop offset=".8" stop-color="#f1f1ef"/><stop offset="1" stop-color="#e9e9e7"/></linearGradient>' +
      '<linearGradient id="gDeskTop" x1="0" y1="0" x2=".3" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#f5f5f4"/></linearGradient>' +
      '<linearGradient id="gDeskFace" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#e9e9e8"/><stop offset="1" stop-color="#dededc"/></linearGradient>' +
      '<linearGradient id="gChair" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#eeeeed"/></linearGradient>' +
      '<linearGradient id="gChalk" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#2d3833"/><stop offset="1" stop-color="#222b27"/></linearGradient>' +
      '<linearGradient id="gScreen" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#4b9bff"/><stop offset="1" stop-color="#2a6fe0"/></linearGradient>' +
      '<linearGradient id="gPlat" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f7f7f6"/><stop offset="1" stop-color="#fbfbfa"/></linearGradient>' +
      '<linearGradient id="gLectFace" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f4f4f3"/><stop offset="1" stop-color="#e7e7e5"/></linearGradient>' +
      '<linearGradient id="gWallAO" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#000" stop-opacity=".07"/><stop offset="1" stop-color="#000" stop-opacity="0"/></linearGradient>' +
      '<linearGradient id="gWallAOx" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#000" stop-opacity=".05"/><stop offset="1" stop-color="#000" stop-opacity="0"/></linearGradient>' +
      '<linearGradient id="gWallAOxr" x1="1" y1="0" x2="0" y2="0"><stop offset="0" stop-color="#000" stop-opacity=".05"/><stop offset="1" stop-color="#000" stop-opacity="0"/></linearGradient>' +
      '<linearGradient id="gGlass" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#d9e9fb"/><stop offset="1" stop-color="#eef5fd"/></linearGradient>' +
      '<pattern id="pTiles" width="88" height="88" patternUnits="userSpaceOnUse"><path d="M88 0H0V88" fill="none" stroke="#000" stroke-opacity=".03"/></pattern>' +
      '</defs>';
  }

  /* ---------- 角色：学生（背面坐姿，原点=头部中心） ---------- */
  function studentFigure(st, color) {
    var g = st.gender === 'F';
    var v = hash(st.id || st.name) % 3;
    var s = '';
    // 举手的手臂（默认隐藏）
    s += '<g class="arm">' + path('M14 16 C 20 4 23 -10 22 -30', 'none', { stroke: INK, 'stroke-width': 8, 'stroke-linecap': 'round' }) + circ(22, -33, 5.6, INK) + '</g>';
    // 身体
    s += path('M-22 44 C-23 24 -14 12 0 12 C14 12 23 24 22 44 Z', INK, { 'class': 'body' });
    // 围巾
    s += '<g class="scarf">' +
      path('M-13 10.5 Q0 17 13 10.5 L14 16.5 Q0 23.5 -14 16.5 Z', color) +
      path('M7 18 L13 30 L7.5 31.5 L4 19.5 Z', color) + '</g>';
    // 头部
    var head = '';
    if (g) {
      if (v === 0) { // 双马尾
        head += ell(-17, 9, 6.2, 10, INK, { transform: 'rotate(28 -17 9)' }) + ell(17, 9, 6.2, 10, INK, { transform: 'rotate(-28 17 9)' });
        head += circ(-14.5, 1.5, 2.6, color) + circ(14.5, 1.5, 2.6, color);
      } else if (v === 1) { // 波波头
        head += path('M-19 -2 C-21 10 -19 18 -13 20 L13 20 C19 18 21 10 19 -2 Z', INK);
        head += rect(8, -13, 7, 3.2, 1.6, color, { transform: 'rotate(-30 11 -11)' });
      } else { // 丸子头
        head += circ(0, -18, 8.5, INK);
        head += rect(-6, -12.5, 12, 3.2, 1.6, color);
      }
    } else {
      head += circ(-16.5, 2, 4.4, INK) + circ(16.5, 2, 4.4, INK); // 耳朵
    }
    head += circ(0, 0, 17, INK);
    if (g) {
      if (v === 0) head += path('M-2 -21 C 2 -26 9 -25 10 -19 C 6 -21 3 -20 -2 -21 Z', INK);
      if (v === 1) head += path('M-17 -4 C -15 -18 15 -18 17 -4 C 9 -12 -9 -12 -17 -4 Z', INK);
    } else {
      if (v === 0) head += path('M-7 -14 L-5 -23 L-1 -16 L3 -25 L5 -15 L10 -21 L9 -12 Z', INK);
      else if (v === 1) head += path('M-12 -12 C -10 -24 6 -27 14 -18 C 8 -19 2 -18 -2 -14 Z', INK);
      else head += path('M-3 -16 C -2 -24 5 -26 8 -22 C 4 -21 2 -19 2 -15 Z', INK);
    }
    // 正脸（回头时显示）
    head += '<g class="face">' +
      ell(-6.6, -0.5, 4.3, 5.1, '#fff') + ell(6.6, -0.5, 4.3, 5.1, '#fff') +
      circ(-5.6, 0.4, 2.3, INK) + circ(7.6, 0.4, 2.3, INK) +
      ell(-11, 7, 3, 1.7, '#ff8f86', { opacity: '.55' }) + ell(11, 7, 3, 1.7, '#ff8f86', { opacity: '.55' }) +
      '</g>';
    s += '<g class="head">' + head + '</g>';
    s += '<g class="zz">' + txt(16, -18, 'z', { 'font-size': 11, 'font-weight': 700, fill: '#9a9a9a' }) + txt(24, -28, 'z', { 'font-size': 8, 'font-weight': 700, fill: '#b5b5b5' }) + '</g>';
    return s;
  }

  /* ---------- 角色：头像（正面，用于卡片） ---------- */
  function avatar(st, size, opts) {
    opts = opts || {};
    var color = opts.color || groupColor(st.group || 0);
    var g = st.gender === 'F';
    var v = hash(st.id || st.name) % 3;
    var s = '';
    s += path('M-26 58 C-27 32 -16 18 0 18 C16 18 27 32 26 58 Z', INK);
    s += path('M-14 16 Q0 24 14 16 L15 23 Q0 31 -15 23 Z', color);
    s += path('M-5 25 L-10 39 L-3 40 L1 27 Z', color);
    var head = '';
    if (g) {
      if (v === 0) { head += ell(-17, 9, 6.2, 10, INK, { transform: 'rotate(28 -17 9)' }) + ell(17, 9, 6.2, 10, INK, { transform: 'rotate(-28 17 9)' }) + circ(-14.5, 1.5, 2.6, color) + circ(14.5, 1.5, 2.6, color); }
      else if (v === 1) { head += path('M-19 -2 C-21 10 -19 18 -13 20 L13 20 C19 18 21 10 19 -2 Z', INK); }
      else { head += circ(0, -18, 8.5, INK) + rect(-6, -12.5, 12, 3.2, 1.6, color); }
    } else {
      head += circ(-16.5, 2, 4.4, INK) + circ(16.5, 2, 4.4, INK);
    }
    head += circ(0, 0, 17, INK);
    if (g) {
      if (v === 1) head += rect(8, -13, 7, 3.2, 1.6, color, { transform: 'rotate(-30 11 -11)' });
    } else {
      if (v === 0) head += path('M-7 -14 L-5 -23 L-1 -16 L3 -25 L5 -15 L10 -21 L9 -12 Z', INK);
      else if (v === 1) head += path('M-12 -12 C -10 -24 6 -27 14 -18 C 8 -19 2 -18 -2 -14 Z', INK);
      else head += path('M-3 -16 C -2 -24 5 -26 8 -22 C 4 -21 2 -19 2 -15 Z', INK);
    }
    head += ell(-6.6, -0.5, 4.3, 5.1, '#fff') + ell(6.6, -0.5, 4.3, 5.1, '#fff') + circ(-5.6, 0.4, 2.3, INK) + circ(7.6, 0.4, 2.3, INK);
    head += ell(-11, 7, 3, 1.7, '#ff8f86', { opacity: '.55' }) + ell(11, 7, 3, 1.7, '#ff8f86', { opacity: '.55' });
    s += head;
    var bg = opts.bg === false ? '' : circ(0, 8, 46, opts.bg || '#f3f3f2');
    return '<svg class="ava" viewBox="-46 -38 92 92" width="' + size + '" height="' + size + '" aria-hidden="true">' + bg + '<g transform="translate(0,6)">' + s + '</g></svg>';
  }

  /* ---------- 角色：老师（正面站立，原点=头部中心） ---------- */
  function teacherFigure(t) {
    var f = t.gender === 'F';
    var s = '';
    // 指示棒手臂（默认隐藏，点名/讲课时抬起）
    s += '<g class="t-arm">' + path('M30 44 C 44 30 52 14 58 -4', 'none', { stroke: INK, 'stroke-width': 11, 'stroke-linecap': 'round' }) +
      circ(59, -7, 6.5, INK) + path('M60 -8 L 92 -56', 'none', { stroke: '#c9a46c', 'stroke-width': 3, 'stroke-linecap': 'round' }) + '</g>';
    s += path('M-44 92 C-46 52 -30 26 0 26 C30 26 46 52 44 92 Z', INK);
    if (f) {
      s += path('M-14 24 Q0 33 14 24 L16 32 Q0 42 -16 32 Z', '#ef5b4c');
      s += path('M5 33 L13 50 L5 52 L1 35 Z', '#ef5b4c');
      s += rect(-26, 58, 13, 17, 2, '#fff') + rect(-26, 58, 13, 4, 2, '#2f7ff0');
    } else {
      s += path('M-10 26 L0 42 L10 26 Z', '#fff');
      s += path('M-3.6 33 L3.6 33 L5.4 62 L0 69 L-5.4 62 Z', '#2f7ff0');
      s += rect(-28, 58, 13, 17, 2, '#fff') + rect(-28, 58, 13, 4, 2, '#2f7ff0');
    }
    var head = '';
    if (f) {
      // 丸子头：头顶发髻 + 发圈，两侧头发收在耳上
      head += circ(3, -29, 12, INK);
      head += path('M-4 -33 C 0 -40 10 -38 11 -30', 'none', { stroke: '#3b3b3a', 'stroke-width': 1.6, 'stroke-linecap': 'round' });
    } else {
      head += circ(-22.5, 3, 5.5, INK) + circ(22.5, 3, 5.5, INK);
    }
    head += circ(0, 0, 23, INK);
    if (f) {
      head += path('M-20 -10 C -14 -22 6 -26 18 -14', 'none', { stroke: '#3b3b3a', 'stroke-width': 1.4, 'stroke-linecap': 'round' });
      head += rect(-5, -24.5, 16, 4.4, 2.2, '#ef5b4c', { transform: 'rotate(-5 3 -22)' });
      head += circ(-15.5, -14.5, 2.4, '#ffffff', { opacity: '.9' }) + circ(-12, -17.5, 2.4, '#ffffff', { opacity: '.9' });
    } else head += path('M-18 -12 C -16 -30 12 -36 24 -16 C 22 -22 12 -22 6 -20 C 2 -27 -10 -24 -18 -12 Z', INK);
    head += ell(-8.5, 1, 4.6, 5.4, '#fff') + ell(8.5, 1, 4.6, 5.4, '#fff');
    head += '<g class="t-pupil">' + circ(-8, 2.4, 2.5, INK) + circ(9, 2.4, 2.5, INK) + '</g>';
    if (f) {
      head += path('M-13 -4.5 L-15.5 -7', 'none', { stroke: INK, 'stroke-width': 1.6, 'stroke-linecap': 'round' });
      head += path('M13 -4.5 L15.5 -7', 'none', { stroke: INK, 'stroke-width': 1.6, 'stroke-linecap': 'round' });
      head += ell(-14, 10, 3.4, 2, '#ff8f86', { opacity: '.5' }) + ell(14, 10, 3.4, 2, '#ff8f86', { opacity: '.5' });
    } else {
      head += rect(-16, -6, 15, 13, 4, 'none', { stroke: '#fff', 'stroke-width': 1.7 });
      head += rect(1, -6, 15, 13, 4, 'none', { stroke: '#fff', 'stroke-width': 1.7 });
      head += path('M-1 -1 L1 -1', 'none', { stroke: '#fff', 'stroke-width': 1.7 });
    }
    s += '<g class="t-head">' + head + '</g>';
    return s;
  }
  function teacherAvatar(t, size, bg) {
    return '<svg class="ava" viewBox="-60 -50 120 120" width="' + size + '" height="' + size + '" aria-hidden="true">' +
      (bg === false ? '' : circ(0, 10, 60, bg || '#f3f3f2')) + '<g transform="translate(0,4)">' + teacherFigure(t) + '</g></svg>';
  }

  /* ---------- 课桌 ---------- */
  var BOOK = ['#efe4d1', '#dbe7f6', '#f2dada', '#dfeee1', '#ebe9e4', '#f6ecc9'];
  var SPINE = ['#cdb894', '#9fbde3', '#dfa9a9', '#a8cdb0', '#c9c6be', '#e2c66e'];
  function deskProps(x, y, W, seed) {
    var R = rng(seed), s = '';
    var leftKind = Math.floor(R() * 4), rightKind = Math.floor(R() * 4);
    function books(bx, by) {
      var n = 2 + Math.floor(R() * 2), out = '';
      for (var i = 0; i < n; i++) {
        var c = Math.floor(R() * BOOK.length);
        var ang = r1((R() - 0.5) * 14);
        var ox = bx + i * 1.6, oy = by - i * 2.2;
        out += '<g transform="rotate(' + ang + ' ' + r1(ox + 10) + ' ' + r1(oy + 13) + ')">' +
          rect(ox, oy, 21, 26, 1.5, BOOK[c], { stroke: SPINE[c], 'stroke-width': .8 }) + rect(ox, oy, 3, 26, 1, SPINE[c]) + '</g>';
      }
      return out;
    }
    function openBook(bx, by) {
      return '<g transform="rotate(' + r1((R() - 0.5) * 10) + ' ' + r1(bx + 13) + ' ' + r1(by + 10) + ')">' +
        rect(bx, by, 26, 19, 1.5, '#fff', { stroke: '#dcdcda', 'stroke-width': .8 }) +
        path('M' + r1(bx + 13) + ' ' + r1(by + 1) + 'V' + r1(by + 18), 'none', { stroke: '#d6d6d3', 'stroke-width': .8 }) +
        path('M' + r1(bx + 3) + ' ' + r1(by + 6) + 'h7M' + r1(bx + 3) + ' ' + r1(by + 10) + 'h7M' + r1(bx + 3) + ' ' + r1(by + 14) + 'h5M' + r1(bx + 16) + ' ' + r1(by + 6) + 'h7M' + r1(bx + 16) + ' ' + r1(by + 10) + 'h6', 'none', { stroke: '#cfcfcc', 'stroke-width': .9 }) + '</g>';
    }
    function pencil(bx, by) {
      var cs = ['#171717', '#e5483b', '#2f7ff0', '#7a5af5', '#f2b01e'];
      return '<g transform="rotate(' + r1((R() - 0.5) * 12) + ' ' + r1(bx + 11) + ' ' + r1(by + 4) + ')">' + rect(bx, by, 22, 7, 3.5, cs[Math.floor(R() * cs.length)]) + rect(bx + 3, by + 3, 10, 1.6, .8, '#fff', { opacity: '.6' }) + '</g>';
    }
    var L = [books, openBook, pencil, books];
    var Rr = [books, openBook, pencil, books];
    var lk = L[leftKind];
    if (lk === pencil) s += pencil(x + 5, y + 30); else if (lk === openBook) s += openBook(x + 3, y + 19); else s += lk(x + 5, y + 15);
    var rk = Rr[rightKind];
    if (rk === pencil) s += pencil(x + W - 27, y + 30);
    else if (rk === openBook) s += openBook(x + W - 29, y + 19);
    else s += rk(x + W - 29, y + 15);
    return s;
  }
  function desk(L, x, y) {
    var W = L.DW, D = L.DD, F = L.DF, G = L.LEG, s = '';
    s += rect(x + 4, y + D + F - 2, W - 8, G - 2, 2, '#000', { 'fill-opacity': '.045' });
    s += rect(x + 6, y + D + F - 3, 4, G, 1, '#d2d3d5') + rect(x + W - 10, y + D + F - 3, 4, G, 1, '#d2d3d5');
    s += rect(x + 0.5, y + D - 2, W - 1, F + 2, 2, 'url(#gDeskFace)');
    s += rect(x + 4, y + D + 1, W - 8, F - 4, 1, '#d4d4d2');
    s += rect(x, y, W, D, 3, 'url(#gDeskTop)', { stroke: '#e3e3e1', 'stroke-width': .8 });
    return s;
  }
  function chairSeat(cx, cy) {
    return rect(cx - 25, cy + 20, 50, 15, 5, '#f0f0ef', { stroke: '#e0e0de', 'stroke-width': .8 });
  }
  function chairBack(cx, cy) {
    return rect(cx - 20, cy + 50, 3.4, 14, 1, '#cfd0d2') + rect(cx + 16.6, cy + 50, 3.4, 14, 1, '#cfd0d2') +
      rect(cx - 24, cy + 32, 48, 20, 6, 'url(#gChair)', { stroke: '#dfdfdd', 'stroke-width': .8 }) +
      rect(cx - 18, cy + 35, 36, 2.4, 1.2, '#fff');
  }

  /* ---------- 阴影 ---------- */
  function deskShadow(L, x, y) {
    var W = L.DW, D = L.DD;
    return poly([[x + W - 2, y + 4], [x + W - 2, y + D], [x + 2, y + D], [x - 40, y + D + 50], [x + W - 46, y + D + 50], [x + W - 30, y + 30]], '#000', { 'fill-opacity': '.15' });
  }
  function seatShadow(cx, cy) {
    return poly([[cx + 24, cy + 34], [cx - 24, cy + 34], [cx - 58, cy + 76], [cx - 12, cy + 76]], '#000', { 'fill-opacity': '.12' }) +
      ell(cx - 8, cy + 22, 24, 10, '#000', { 'fill-opacity': '.07' });
  }

  /* ---------- 前墙：黑板 + 智慧屏 + 时钟 ---------- */
  function frontWall(L, b) {
    var s = '', W = L.W;
    s += rect(0, 0, W, L.FRONT, 0, 'url(#gWall)');
    s += rect(0, 0, W, 10, 0, '#ffffff');
    s += rect(0, 10, W, 1, 0, '#e4e4e2');
    s += rect(0, L.FRONT - 8, W, 8, 0, '#e6e6e4');
    s += rect(0, L.FRONT - 8, W, 1, 0, '#dcdcda');
    var BW = Math.min(800, L.gridW + 40), BH = 106, bx = (W - BW) / 2, by = 28;
    var SW = 292;
    var pw = (BW - SW - 16) / 2;
    // 黑板阴影
    s += rect(bx - 4, by + 4, BW + 8, BH + 10, 6, '#000', { 'fill-opacity': '.10', filter: 'url(#fxShadowS)' });
    s += rect(bx - 6, by - 6, BW + 12, BH + 12, 5, '#dcdddf');
    s += rect(bx - 6, by - 6, BW + 12, 2, 1, '#eeeeef');
    // 左板
    s += rect(bx, by, pw, BH, 2, 'url(#gChalk)');
    // 右板
    s += rect(bx + BW - pw, by, pw, BH, 2, 'url(#gChalk)');
    // 智慧屏
    var sx = bx + pw + 8;
    s += rect(sx, by - 2, SW, BH + 4, 4, '#141414');
    s += rect(sx + 5, by + 3, SW - 10, BH - 6, 2, 'url(#gScreen)');
    s += rect(sx + 5, by + 3, SW - 10, (BH - 6) * 0.45, 2, '#fff', { opacity: '.06' });
    // 黑板内容
    var chalk = 'font-family="Kaiti SC, STKaiti, KaiTi, 楷体, serif" fill="#f1f1ec"';
    s += '<g class="board-left" ' + chalk + '>';
    s += txt(bx + 16, by + 24, escx(b.leftTitle || '今日课程'), { 'font-size': 14, opacity: '.95' });
    (b.leftLines || []).slice(0, 4).forEach(function (ln, i) {
      s += txt(bx + 16, by + 47 + i * 17, escx(ln), { 'font-size': 12.5, opacity: '.78' });
    });
    s += '</g>';
    var rx0 = bx + BW - pw + 16;
    s += '<g class="board-right" ' + chalk + '>';
    s += txt(rx0, by + 24, escx(b.rightTitle || '值日'), { 'font-size': 14, opacity: '.95' });
    (b.rightLines || []).slice(0, 4).forEach(function (ln, i) {
      s += txt(rx0, by + 47 + i * 17, escx(ln), { 'font-size': 12.5, opacity: '.78' });
    });
    s += '</g>';
    // 智慧屏内容
    var cxs = sx + SW / 2;
    s += '<g class="screen" font-family="inherit" fill="#fff" text-anchor="middle">';
    s += txt(cxs, by + 26, escx(b.screenTop || ''), { 'font-size': 12, opacity: '.85' });
    if (b.days !== undefined && b.days !== null) {
      s += txt(cxs - 26, by + 74, escx('距' + (b.countLabel || '期末')), { 'font-size': 13, opacity: '.92', 'text-anchor': 'end' });
      s += txt(cxs, by + 79, escx(String(b.days)), { 'font-size': 40, 'font-weight': 700, 'letter-spacing': '-1' });
      s += txt(cxs + 30, by + 74, '天', { 'font-size': 13, opacity: '.92', 'text-anchor': 'start' });
    }
    s += txt(cxs, by + 97, escx(b.screenBottom || ''), { 'font-size': 10.5, opacity: '.7' });
    s += '</g>';
    // 粉笔槽
    s += rect(bx - 4, by + BH + 6, BW + 8, 6, 2, '#d3d4d6');
    s += rect(bx + 40, by + BH + 6.8, 16, 3.4, 1.7, '#fbfbfb') + rect(bx + 62, by + BH + 6.8, 12, 3.4, 1.7, '#f6c9cf') + rect(bx + 80, by + BH + 6.8, 13, 3.4, 1.7, '#f4e3a1');
    s += rect(bx + BW - 80, by + BH + 4.5, 30, 6.5, 1.5, '#6b6f73') + rect(bx + BW - 80, by + BH + 4.5, 30, 2.4, 1, '#9a9ea2');
    // 两侧墙面：宽的时候放「本周之星」「本月寿星」展板，窄的时候只放公约纸和时钟
    var segL = bx - 6, segR = W - (bx + BW + 6);
    function paper(px, py) {
      return '<g transform="rotate(-3 ' + r1(px + 22) + ' ' + r1(py + 28) + ')">' +
        rect(px + 2, py + 3, 44, 58, 1, '#000', { 'fill-opacity': '.08', filter: 'url(#fxShadowS)' }) +
        rect(px, py, 44, 58, 1, '#fff') + rect(px + 8, py + 9, 28, 3, 1, '#e5483b', { opacity: '.85' }) +
        rect(px + 7, py + 19, 30, 1.6, .8, '#d5d5d3') + rect(px + 7, py + 25, 26, 1.6, .8, '#d5d5d3') + rect(px + 7, py + 31, 30, 1.6, .8, '#d5d5d3') +
        rect(px + 7, py + 37, 22, 1.6, .8, '#d5d5d3') + rect(px + 7, py + 43, 28, 1.6, .8, '#d5d5d3') + circ(px + 22, py + 2, 2.2, '#2f7ff0') + '</g>';
    }
    function clock(clx, cly) {
      var c = circ(clx + 2, cly + 4, 23, '#000', { 'fill-opacity': '.08', filter: 'url(#fxShadowS)' });
      c += circ(clx, cly, 23, '#fff', { stroke: '#dadad8', 'stroke-width': 2.5 });
      for (var i = 0; i < 12; i++) {
        var a = i * Math.PI / 6;
        c += T('line', { x1: r1(clx + Math.sin(a) * 17), y1: r1(cly - Math.cos(a) * 17), x2: r1(clx + Math.sin(a) * (i % 3 === 0 ? 13.5 : 15)), y2: r1(cly - Math.cos(a) * (i % 3 === 0 ? 13.5 : 15)), stroke: '#9a9a98', 'stroke-width': i % 3 === 0 ? 1.6 : 1 });
      }
      c += '<g class="clock" data-cx="' + r1(clx) + '" data-cy="' + r1(cly) + '">' +
        T('line', { 'class': 'clock-h', x1: r1(clx), y1: r1(cly), x2: r1(clx), y2: r1(cly - 9), stroke: INK, 'stroke-width': 2.4, 'stroke-linecap': 'round' }) +
        T('line', { 'class': 'clock-m', x1: r1(clx), y1: r1(cly), x2: r1(clx), y2: r1(cly - 14), stroke: INK, 'stroke-width': 1.6, 'stroke-linecap': 'round' }) +
        circ(clx, cly, 2, '#e5483b') + '</g>';
      return c;
    }
    // 展板：白底卡片 + 标题 + 最多 3 行名字
    function board(x, y, w, title, color, rows, act) {
      var h = 112, g = '<g class="wall-board"' + (act ? ' data-sact="' + act + '"' : '') + '>';
      g += rect(x + 3, y + 5, w, h, 6, '#000', { 'fill-opacity': '.09', filter: 'url(#fxShadowS)' });
      g += rect(x, y, w, h, 6, '#ffffff', { stroke: '#e3e3e1', 'stroke-width': .8 });
      g += rect(x, y, w, 4, 2, color);
      g += txt(x + 14, y + 26, escx(title), { 'font-size': 13, 'font-weight': 700, fill: '#2a2a29' });
      if (!rows.length) g += txt(x + 14, y + 56, '暂时还没有', { 'font-size': 11.5, fill: '#a8a8a5' });
      rows.slice(0, 3).forEach(function (r, i) {
        var yy = y + 40 + i * 23;
        g += rect(x + 10, yy, w - 20, 19, 9.5, '#f5f5f4');
        g += circ(x + 21, yy + 9.5, 5, i === 0 ? color : '#d9d9d6');
        g += txt(x + 32, yy + 13.5, escx(r[0]), { 'font-size': 11.5, 'font-weight': 600, fill: '#2a2a29' });
        if (r[1]) g += txt(x + w - 16, yy + 13.5, escx(r[1]), { 'font-size': 10.5, fill: '#8b8a85', 'text-anchor': 'end' });
      });
      return g + '</g>';
    }
    if (segL >= 260) {
      var bwL = Math.min(210, segL - 110);
      s += board(segL - 90 - bwL, 26, bwL, '本周之星', '#f2b01e', (b.stars || []).map(function (x) { return [x.name, x.pts]; }), 'pt-board');
      s += paper(segL - 72, 40);
    } else if (segL > 70) s += paper(segL / 2 - 22, 46);
    if (segR >= 260) {
      var bwR = Math.min(210, segR - 110);
      s += clock(bx + BW + 6 + 52, 72);
      s += board(bx + BW + 6 + 96, 26, bwR, '本月寿星', '#e5483b', (b.bdays || []).map(function (x) { return [x.name, x.date]; }), null);
    } else if (segR > 60) s += clock(bx + BW + 6 + segR / 2, 70);
    return s;
  }

  /* ---------- 讲台 ---------- */
  function podium(L, t) {
    var s = '', W = L.W;
    var pw = Math.min(L.gridW + 60, 900), px = (W - pw) / 2, py = L.FRONT, ph = L.PLAT - 8;
    // 地台
    s += rect(px, py, pw, ph, 0, 'url(#gPlat)');
    s += rect(px, py, pw, 1, 0, '#e8e8e6');
    s += rect(px, py + ph, pw, 8, 0, '#e4e4e2');
    s += rect(px, py + ph, pw, 1, 0, '#d9d9d7');
    s += poly([[px + pw, py + ph + 8], [px, py + ph + 8], [px - 18, py + ph + 34], [px + pw - 18, py + ph + 34]], '#000', { 'fill-opacity': '.07', filter: 'url(#fxShadow)' });
    // 作业筐
    var hx = px + 60, hy = py + 22;
    s += rect(hx - 8, hy + 10, 70, 46, 6, '#000', { 'fill-opacity': '.07', filter: 'url(#fxShadowS)' });
    s += rect(hx, hy, 70, 46, 5, '#ffffff', { stroke: '#dcdcda', 'stroke-width': .9 });
    s += rect(hx + 5, hy + 5, 60, 36, 3, '#f1f1ef');
    s += rect(hx + 9, hy + 9, 24, 28, 1.5, '#dbe7f6', { stroke: '#9fbde3', 'stroke-width': .7, transform: 'rotate(-6 ' + (hx + 21) + ' ' + (hy + 23) + ')' });
    s += rect(hx + 32, hy + 8, 24, 28, 1.5, '#f6ecc9', { stroke: '#e2c66e', 'stroke-width': .7, transform: 'rotate(5 ' + (hx + 44) + ' ' + (hy + 22) + ')' });
    s += rect(hx + 20, hy + 11, 24, 28, 1.5, '#ffffff', { stroke: '#d5d5d3', 'stroke-width': .7 });
    // 讲桌
    var lw = 240, lx = (W - lw) / 2, ly = py + 12, ld = 46, lf = 30;
    var tx = W / 2 - 34, ty = ly - 52;
    s += '<g class="teacher" transform="translate(' + r1(tx) + ',' + r1(ty) + ') scale(1.2)">' +
      '<rect x="-60" y="-50" width="120" height="110" fill="transparent"/><g class="t-in">' + teacherFigure(t) + '</g></g>';
    s += poly([[lx + lw, ly + 6], [lx + lw, ly + ld + lf], [lx, ly + ld + lf], [lx - 40, ly + ld + lf + 34], [lx + lw - 40, ly + ld + lf + 34], [lx + lw - 26, ly + 40]], '#000', { 'fill-opacity': '.12', filter: 'url(#fxShadow)' });
    s += rect(lx, ly + ld - 2, lw, lf + 2, 2, 'url(#gLectFace)', { stroke: '#e1e1df', 'stroke-width': .8 });
    // 讲桌铭牌
    s += rect(lx + lw / 2 - 58, ly + ld + 6, 116, 18, 9, '#ffffff', { stroke: '#dcdcda', 'stroke-width': .8 });
    s += txt(lx + lw / 2, ly + ld + 19, escx(t.label || ''), { 'class': 'plate', 'text-anchor': 'middle' });
    s += rect(lx, ly, lw, ld, 3, 'url(#gDeskTop)', { stroke: '#e1e1df', 'stroke-width': .8 });
    // 桌面物件：笔记本电脑（看到的是屏幕背面）、作业本、马克杯、粉笔盒
    s += rect(lx + 156, ly + 7, 60, 33, 3, '#e4e5e7', { stroke: '#d1d2d4', 'stroke-width': .8 });
    s += circ(lx + 186, ly + 23, 4, '#cfd0d3');
    s += rect(lx + 16, ly + 12, 30, 26, 1.5, '#dbe7f6', { stroke: '#9fbde3', 'stroke-width': .8, transform: 'rotate(-4 ' + (lx + 31) + ' ' + (ly + 25) + ')' });
    s += rect(lx + 20, ly + 9, 30, 26, 1.5, '#efe4d1', { stroke: '#cdb894', 'stroke-width': .8 });
    s += rect(lx + 24, ly + 6, 30, 26, 1.5, '#f2dada', { stroke: '#dfa9a9', 'stroke-width': .8, transform: 'rotate(3 ' + (lx + 39) + ' ' + (ly + 19) + ')' });
    s += circ(lx + 132, ly + 26, 8.5, '#ffffff', { stroke: '#d7d7d5', 'stroke-width': 1 }) + circ(lx + 132, ly + 26, 6, '#8a5a3c') + circ(lx + 132, ly + 26, 6, 'none', { stroke: '#2f7ff0', 'stroke-width': 1.2 });
    s += rect(lx + 70, ly + 18, 22, 15, 1.5, '#fff', { stroke: '#d7d7d5', 'stroke-width': .8 }) + rect(lx + 73, ly + 21, 3, 9, 1, '#f1f1ec') + rect(lx + 78, ly + 21, 3, 9, 1, '#f6c9cf') + rect(lx + 83, ly + 21, 3, 9, 1, '#f4e3a1') + rect(lx + 88, ly + 21, 2, 9, 1, '#cfe3f7');
    return s;
  }

  /* ---------- 房间：地板、墙体、窗、门、后排陈设 ---------- */
  function room(L) {
    var s = '', W = L.W, H = L.H, WT = L.WT;
    s += rect(WT, L.FRONT, W - 2 * WT, H - L.FRONT - WT, 0, 'url(#gFloor)');
    s += rect(WT, L.FRONT, W - 2 * WT, H - L.FRONT - WT, 0, 'url(#pTiles)');
    // 窗户投下的光斑
    var nwin = Math.max(3, L.rows - 2), span = (H - L.FRONT - 160) / nwin;
    var lights = '';
    for (var i = 0; i < nwin; i++) {
      var y1 = L.FRONT + 120 + i * span, y2 = y1 + span * 0.62, xw = W - WT;
      lights += poly([[xw, y1], [xw, y2], [xw - 300, y2 + 120], [xw - 300, y1 + 120]], '#fff', { 'fill-opacity': '.75' });
    }
    s += '<g filter="url(#fxLight)">' + lights + '</g>';
    // 墙根暗角
    s += rect(WT, L.FRONT, W - 2 * WT, 26, 0, 'url(#gWallAO)');
    s += rect(WT, L.FRONT, 22, H - L.FRONT - WT, 0, 'url(#gWallAOx)');
    s += rect(W - WT - 22, L.FRONT, 22, H - L.FRONT - WT, 0, 'url(#gWallAOxr)');
    // 左右墙 + 后墙
    s += rect(0, L.FRONT - 2, WT, H - L.FRONT + 2, 0, '#fcfcfb') + rect(WT - 1, L.FRONT, 1, H - L.FRONT - WT, 0, '#e2e2e0');
    s += rect(W - WT, L.FRONT - 2, WT, H - L.FRONT + 2, 0, '#fcfcfb') + rect(W - WT, L.FRONT, 1, H - L.FRONT - WT, 0, '#e2e2e0');
    s += rect(0, H - WT, W, WT, 0, '#fcfcfb') + rect(WT, H - WT, W - 2 * WT, 1, 0, '#e2e2e0');
    // 右墙窗户
    for (var j = 0; j < nwin; j++) {
      var wy = L.FRONT + 120 + j * span;
      s += rect(W - WT + 3, wy, WT - 6, span * 0.62, 1, 'url(#gGlass)', { stroke: '#c9dcf1', 'stroke-width': .8 });
      s += rect(W - WT + 3, wy + span * 0.31 - 1, WT - 6, 2, 0, '#c9dcf1');
    }
    // 左墙前门、后门
    function door(y) {
      // 门洞 + 门垫（俯视）
      return rect(0, y, WT, 70, 0, '#f0f0ee') + rect(0, y, WT, 2, 0, '#d9d9d7') + rect(0, y + 68, WT, 2, 0, '#d9d9d7') +
        rect(WT + 6, y + 12, 26, 46, 4, '#e9e9e6', { stroke: '#dededb', 'stroke-width': .8 }) +
        rect(WT + 10, y + 16, 18, 38, 2, 'none', { stroke: '#dcdcd9', 'stroke-width': .8, 'stroke-dasharray': '2 2' });
    }
    s += door(L.FRONT + 6);
    s += door(H - WT - 150);
    // 后墙储物柜
    var lockN = Math.floor((W - 2 * WT - 360) / 58), lw = 54, lx0 = (W - lockN * 58) / 2 + 2, ly = H - WT - 40;
    s += poly([[lx0 + lockN * 58, ly], [lx0, ly], [lx0 - 30, ly + 30], [lx0 + lockN * 58 - 30, ly + 30]], '#000', { 'fill-opacity': '.05', filter: 'url(#fxShadow)' });
    for (var k = 0; k < lockN; k++) {
      var x = lx0 + k * 58;
      s += rect(x, ly, lw, 38, 3, '#ffffff', { stroke: '#e1e1df', 'stroke-width': .8 });
      s += rect(x + lw / 2 - 6, ly + 8, 12, 3, 1.5, '#d6d6d4');
      s += rect(x + 6, ly + 26, 10, 6, 1, ['#f3d9d6', '#dbe7f6', '#f6ecc9', '#dcefe9'][k % 4]);
    }
    // 绿植
    function plant(cx, cy, r) {
      return ell(cx - 8, cy + 10, r + 4, r * 0.5, '#000', { 'fill-opacity': '.08', filter: 'url(#fxShadowS)' }) +
        circ(cx, cy, r * 0.62, '#efe9df', { stroke: '#ddd4c5', 'stroke-width': 1 }) +
        ell(cx - r * 0.35, cy - r * 0.2, r * 0.55, r * 0.32, '#5fb276', { transform: 'rotate(-30 ' + r1(cx - r * 0.35) + ' ' + r1(cy - r * 0.2) + ')' }) +
        ell(cx + r * 0.38, cy - r * 0.1, r * 0.55, r * 0.3, '#3f9a5e', { transform: 'rotate(25 ' + r1(cx + r * 0.38) + ' ' + r1(cy - r * 0.1) + ')' }) +
        ell(cx, cy + r * 0.38, r * 0.5, r * 0.28, '#7cc48a', { transform: 'rotate(80 ' + r1(cx) + ' ' + r1(cy + r * 0.38) + ')' }) +
        ell(cx + r * 0.05, cy - r * 0.45, r * 0.42, r * 0.26, '#8fd09c', { transform: 'rotate(-80 ' + r1(cx + r * 0.05) + ' ' + r1(cy - r * 0.45) + ')' }) +
        circ(cx, cy, r * 0.14, '#2f7d4c');
    }
    function shade(x, y, w, h, rx, op) { return rect(x - 12, y + 12, w + 4, h + 2, rx || 6, '#000', { 'fill-opacity': op || '.08', filter: 'url(#fxShadow)' }); }
    function cabinet(x, y, w, h) { return shade(x, y, w, h, 4, '.08') + rect(x, y, w, h, 3, '#ffffff', { stroke: '#e1e1df', 'stroke-width': .8 }); }
    var BOOKC = ['#e5483b', '#2f7ff0', '#f2b01e', '#14b0a6', '#7a5af5', '#ebe9e4', '#dbe7f6', '#f2dada', '#dfeee1'];
    function shelfV(x, y, w, h) {
      var g = cabinet(x, y, w, h);
      for (var m = 0; m * 9 + 12 < h; m++) {
        var len = Math.min(w - 10, 16 + (hash('v' + x + y + m) % Math.max(4, w - 20)));
        g += rect(x + 5, y + 6 + m * 9, len, 6, 1, BOOKC[(m * 7 + Math.round(x)) % BOOKC.length], { opacity: m % 3 === 0 ? '.9' : '.55' });
      }
      return g;
    }
    function shelfH(x, y, w, h) {
      var g = cabinet(x, y, w, h);
      for (var m = 0; m * 9 + 12 < w; m++) {
        var len = Math.min(h - 10, 14 + (hash('h' + x + y + m) % Math.max(4, h - 18)));
        g += rect(x + 6 + m * 9, y + 5, 6, len, 1, BOOKC[(m * 5 + Math.round(y)) % BOOKC.length], { opacity: m % 3 === 1 ? '.9' : '.55' });
      }
      return g;
    }
    function rug(x, y, w, h, fill, line) {
      return rect(x, y, w, h, Math.min(28, h / 2), fill, { stroke: line, 'stroke-width': 1 }) +
        rect(x + 8, y + 8, w - 16, h - 16, Math.min(22, h / 2 - 8), 'none', { stroke: line, 'stroke-width': 1, 'stroke-dasharray': '3 5' });
    }
    function beanbag(bx, by, c, cs) {
      return ell(bx - 7, by + 9, 20, 16, '#000', { 'fill-opacity': '.08', filter: 'url(#fxShadowS)' }) +
        ell(bx, by, 19, 16, c, { stroke: cs, 'stroke-width': 1 }) + ell(bx - 3, by - 4, 9, 6, '#fff', { opacity: '.5' });
    }
    function roundTable(cx, cy, r) {
      return circ(cx - 9, cy + 11, r + 1, '#000', { 'fill-opacity': '.09', filter: 'url(#fxShadow)' }) + circ(cx, cy, r, '#ffffff', { stroke: '#e0e0de', 'stroke-width': .9 });
    }
    function zoneLabel(x, y, t) { return txt(x, y, t, { 'class': 'zone-lbl', 'text-anchor': 'middle' }); }
    var gx0 = L.gx0, gx1 = L.gx1;
    var lx0 = WT + 8, lx1 = gx0 - 70, zl = lx1 - lx0;
    var rx1 = W - WT - 8, rx0 = gx1 + 70, zr = rx1 - rx0;
    var y0 = L.row0 - 6, y1 = H - WT - 64, zh = y1 - y0;
    // 饮水机 + 前角绿植（右前）
    var wx = W - WT - 92, wy2 = L.FRONT + 22;
    s += rect(wx - 6, wy2 + 6, 34, 34, 4, '#000', { 'fill-opacity': '.08', filter: 'url(#fxShadowS)' });
    s += rect(wx, wy2, 32, 32, 4, '#ffffff', { stroke: '#dededc', 'stroke-width': .8 });
    s += circ(wx + 16, wy2 + 16, 11, '#cfe3f7', { stroke: '#a9c9ec', 'stroke-width': 1 }) + circ(wx + 16, wy2 + 16, 4.5, '#2f7ff0', { opacity: '.85' });
    s += plant(W - WT - 40, L.FRONT + 46, 20);
    if (zl < 130) {
      // 窄布局：书架缩在左后
      s += shelfV(WT + 18, H - WT - 132, 50, 120);
      var gx = WT + 34, gy = H - WT - 186;
      s += circ(gx + 3, gy + 4, 12, '#000', { 'fill-opacity': '.08', filter: 'url(#fxShadowS)' });
      s += circ(gx, gy, 12, '#e9e9e7', { stroke: '#d4d4d2', 'stroke-width': 1 }) + circ(gx, gy, 8.5, '#d9d9d7');
    } else {
      // —— 左侧上：图书角 ——
      var bandA = zh * 0.5, ay = y0;
      s += shelfV(lx0, ay, 42, bandA - 30);
      if (zl >= 220) s += shelfH(lx0 + 52, ay, Math.min(zl - 60, 220), 40);
      var rgW = Math.min(zl - 60, 290), rgH = Math.min(bandA - (zl >= 220 ? 92 : 44), 220);
      var rgX = lx0 + 56 + (zl - 60 - rgW) / 2, rgY = ay + (zl >= 220 ? 56 : 8) + (bandA - (zl >= 220 ? 92 : 44) - rgH) / 2;
      s += rug(rgX, rgY, rgW, rgH, '#f3f1ed', '#e6e1d8');
      var tcx = rgX + rgW / 2, tcy = rgY + rgH / 2, tr = Math.min(30, rgW * 0.16);
      function readTable() {
        return roundTable(tcx, tcy, tr) +
          '<g transform="rotate(-12 ' + r1(tcx - 4) + ' ' + r1(tcy) + ')">' + rect(tcx - 18, tcy - 9, 26, 18, 1.5, '#fff', { stroke: '#d8d8d5', 'stroke-width': .8 }) + T('line', { x1: r1(tcx - 5), y1: r1(tcy - 8), x2: r1(tcx - 5), y2: r1(tcy + 8), stroke: '#d6d6d3', 'stroke-width': .8 }) + '</g>' +
          circ(tcx + 13, tcy + 10, 5.5, '#fff', { stroke: '#d7d7d5', 'stroke-width': 1 }) + circ(tcx + 13, tcy + 10, 3.6, '#8a5a3c');
      }
      var bags = [[-1, -0.55, '#dbe7f6', '#b9cfec'], [1, -0.5, '#f6ecc9', '#e6d394'], [-0.85, 0.7, '#f3d9d6', '#e3b6b0'], [0.9, 0.65, '#dcefe9', '#a9d5c5']];
      var ox = Math.min(rgW / 2 - 28, tr + 40), oy = Math.min(rgH / 2 - 24, tr + 20);
      if (rgW >= 250 && rgH >= 180) {
        // 双人小沙发靠在地毯上沿
        var sfW = 120, sfX = tcx - sfW / 2, sfY = rgY + 14;
        s += rect(sfX - 8, sfY + 10, sfW + 4, 36, 10, '#000', { 'fill-opacity': '.08', filter: 'url(#fxShadowS)' });
        s += rect(sfX, sfY, sfW, 38, 10, '#ffffff', { stroke: '#dcdcda', 'stroke-width': .9 }) + rect(sfX + 6, sfY + 12, sfW / 2 - 9, 22, 6, '#f1f1ef') + rect(sfX + sfW / 2 + 3, sfY + 12, sfW / 2 - 9, 22, 6, '#f1f1ef');
        s += rect(sfX + 14, sfY + 15, 18, 12, 4, '#f6ecc9') + rect(sfX + sfW - 32, sfY + 15, 18, 12, 4, '#dbe7f6');
        tcy += 22;
        bags = [[-1, 0.75, '#dbe7f6', '#b9cfec'], [1, 0.75, '#f6ecc9', '#e6d394'], [-1.25, -0.1, '#f3d9d6', '#e3b6b0'], [1.25, -0.1, '#dcefe9', '#a9d5c5']];
      }
      s += readTable();
      bags.slice(0, rgW >= 170 ? 4 : 3).forEach(function (p) { s += beanbag(tcx + p[0] * ox, tcy + p[1] * oy * 1.4, p[2], p[3]); });
      if (rgW >= 200) { s += circ(rgX + rgW - 22, rgY + rgH - 22, 11, '#fff', { stroke: '#dcdcda', 'stroke-width': 1 }) + circ(rgX + rgW - 22, rgY + rgH - 22, 5, '#ffe7a3'); }
      s += zoneLabel(rgX + rgW / 2, rgY + rgH + 20, '图书角');
      // —— 左侧中：荣誉展柜 ——
      var by2 = ay + bandA + 8, bh2 = Math.min(150, zh * 0.24);
      s += cabinet(lx0, by2, 42, bh2);
      s += circ(lx0 + 21, by2 + 22, 11, '#cfe3f7', { stroke: '#8fb7e6', 'stroke-width': 1 }) + path('M' + (lx0 + 14) + ' ' + (by2 + 18) + 'q5 -4 9 1 q3 5 8 1', 'none', { stroke: '#5fb276', 'stroke-width': 2.2, 'stroke-linecap': 'round' });
      for (var tp = 0; tp < 3 && by2 + 52 + tp * 30 < by2 + bh2 - 6; tp++) {
        var ty = by2 + 52 + tp * 30;
        s += circ(lx0 + 21, ty, 9, '#f6d37a', { stroke: '#d9ad3c', 'stroke-width': 1 }) + circ(lx0 + 21, ty, 4, '#e9bd4f') + rect(lx0 + 9, ty - 2, 4, 5, 2, '#d9ad3c') + rect(lx0 + 29, ty - 2, 4, 5, 2, '#d9ad3c');
      }
      if (zl >= 180) {
        // 墙边奖状（平放的展示台）
        var cw = Math.min(zl - 70, 150);
        s += cabinet(lx0 + 56, by2 + 8, cw, 52);
        for (var cq = 0; cq * 46 + 40 < cw; cq++) s += rect(lx0 + 64 + cq * 46, by2 + 14, 38, 40, 2, '#fff7f0', { stroke: '#e8b9a3', 'stroke-width': 1.2 }) + rect(lx0 + 70 + cq * 46, by2 + 22, 26, 3, 1, '#e5483b', { opacity: '.8' }) + circ(lx0 + 83 + cq * 46, by2 + 42, 5, '#f2c14e');
        s += zoneLabel(lx0 + 56 + cw / 2, by2 + 78, '荣誉展柜');
      }
      // —— 左侧下：卫生角 ——
      var gyy = Math.max(by2 + bh2 + 40, y1 - 120), gxx = lx0 + 18;
      if (gyy + 40 < H - WT - 150 || gyy < y1) {
        s += circ(gxx + 3, gyy + 4, 13, '#000', { 'fill-opacity': '.08', filter: 'url(#fxShadowS)' }) + circ(gxx, gyy, 13, '#e9e9e7', { stroke: '#d4d4d2', 'stroke-width': 1 }) + circ(gxx, gyy, 9, '#d9d9d7');
        s += circ(gxx + 31, gyy + 4, 13, '#000', { 'fill-opacity': '.08', filter: 'url(#fxShadowS)' }) + circ(gxx + 28, gyy, 13, '#dbe7f6', { stroke: '#a9c3e6', 'stroke-width': 1 }) + circ(gxx + 28, gyy, 9, '#c6d9f2');
        s += T('line', { x1: gxx + 52, y1: gyy - 20, x2: gxx + 60, y2: gyy + 38, stroke: '#c9a46c', 'stroke-width': 3, 'stroke-linecap': 'round' });
        s += path('M' + (gxx + 52) + ' ' + (gyy + 36) + 'l15 -2 l4 17 l-21 3 z', '#e8d6a8', { stroke: '#d6bf86', 'stroke-width': .8 });
        s += T('line', { x1: gxx + 74, y1: gyy - 18, x2: gxx + 78, y2: gyy + 34, stroke: '#9fb4c9', 'stroke-width': 3, 'stroke-linecap': 'round' }) + ell(gxx + 78, gyy + 38, 10, 6, '#e6ecf2', { stroke: '#c5d2df', 'stroke-width': 1 });
        s += zoneLabel(gxx + 40, gyy + 64, '卫生角');
        if (zl >= 200) s += plant(lx1 - 30, gyy + 4, 24);
      }
    }
    if (zr >= 130) {
      // —— 右侧上：作业收纳架（按科目分格） ——
      var subs = (L.subjects || ['语文', '数学', '英语', '物理', '道法', '历史']).slice(0, 6);
      var hwW = Math.min(zr - 64, 40 + subs.length * 34), hwX = rx0 + Math.max(0, (zr - 56 - hwW) / 2), hwY = y0;
      if (hwW >= 120) {
        var cell = (hwW - 12) / subs.length;
        s += cabinet(hwX, hwY, hwW, 62);
        subs.forEach(function (nm, i) {
          var cx2 = hwX + 6 + i * cell;
          s += rect(cx2 + 2, hwY + 6, cell - 4, 50, 2, '#f4f4f3');
          var n = 1 + (hash(nm) % 3);
          for (var q = 0; q < n; q++) s += rect(cx2 + 6 + q * 1.5, hwY + 12 + q * 2, cell - 12, 20, 1.5, ['#dbe7f6', '#f6ecc9', '#f3d9d6', '#dfeee1'][(i + q) % 4], { stroke: '#d3d3d0', 'stroke-width': .6 });
          s += txt(cx2 + cell / 2, hwY + 50, escx(nm.slice(0, 2)), { 'font-size': 9.5, fill: '#8b8a85', 'text-anchor': 'middle' });
        });
        s += zoneLabel(hwX + hwW / 2, hwY + 82, '作业收纳');
      }
      // —— 右侧中：生物角（窗下矮柜：鱼缸 + 多肉） ——
      var cbW = 46, cbX = rx1 - cbW, cbY = y0 + 8, cbH = Math.min(zh * 0.56, 330);
      s += cabinet(cbX, cbY, cbW, cbH);
      var tkY = cbY + 92, tkH = Math.min(96, cbH * 0.34);
      // 柜子上方：观察记录板 + 小盆栽
      s += rect(cbX + 8, cbY + 10, 30, 38, 2, '#fff', { stroke: '#d8d8d5', 'stroke-width': .8 }) + rect(cbX + 17, cbY + 7, 12, 5, 2, '#9a9ea2') +
        rect(cbX + 12, cbY + 19, 22, 1.6, .8, '#d5d5d3') + rect(cbX + 12, cbY + 25, 18, 1.6, .8, '#d5d5d3') + rect(cbX + 12, cbY + 31, 22, 1.6, .8, '#d5d5d3') + path('M' + (cbX + 13) + ' ' + (cbY + 40) + 'l4 3 l7 -7', 'none', { stroke: '#5fb276', 'stroke-width': 1.6, 'stroke-linecap': 'round' });
      s += circ(cbX + cbW / 2, cbY + 68, 11, '#efe9df', { stroke: '#ddd4c5', 'stroke-width': .9 }) + ell(cbX + cbW / 2 - 4, cbY + 66, 6, 3.5, '#5fb276', { transform: 'rotate(-30 ' + (cbX + cbW / 2 - 4) + ' ' + (cbY + 66) + ')' }) + ell(cbX + cbW / 2 + 4, cbY + 67, 6, 3.5, '#7cc48a', { transform: 'rotate(30 ' + (cbX + cbW / 2 + 4) + ' ' + (cbY + 67) + ')' });
      s += rect(cbX + 5, tkY, cbW - 10, tkH, 3, '#d7ebfb', { stroke: '#9cc6ec', 'stroke-width': 1.2 });
      s += rect(cbX + 8, tkY + 3, cbW - 16, tkH - 6, 2, '#bfe0f8', { opacity: '.8' });
      s += path('M' + (cbX + 13) + ' ' + (tkY + tkH - 4) + 'q3 -16 -1 -26 M' + (cbX + 31) + ' ' + (tkY + tkH - 4) + 'q-3 -12 2 -20', 'none', { stroke: '#4fa968', 'stroke-width': 2, 'stroke-linecap': 'round' });
      [[0.35, 0.3, '#f28c38'], [0.62, 0.58, '#e5483b'], [0.4, 0.78, '#f2b01e']].forEach(function (f) {
        var fx = cbX + 6 + (cbW - 12) * f[0], fy = tkY + tkH * f[1];
        s += '<g class="fish">' + ell(fx, fy, 4.5, 2.6, f[2]) + path('M' + r1(fx + 4) + ' ' + r1(fy) + 'l4 -3 v6 z', f[2]) + circ(fx - 2.2, fy - .6, .7, '#171717') + '</g>';
      });
      for (var pz = 0; pz < 4; pz++) {
        var py = tkY + tkH + 24 + pz * 32;
        if (py + 12 > cbY + cbH) break;
        s += circ(cbX + cbW / 2, py, 11, '#efe9df', { stroke: '#ddd4c5', 'stroke-width': .9 });
        s += path('M' + (cbX + cbW / 2) + ' ' + (py - 8) + 'l3 6 l6 -1 l-4 5 l3 6 l-8 -3 l-8 3 l3 -6 l-4 -5 l6 1 z', ['#7cc48a', '#5fb276', '#8fd09c', '#4fa968'][pz]);
      }
      if (zr >= 170) {
        s += plant(cbX - 40, tkY + tkH / 2, 30);
        s += ell(cbX - 30, tkY + tkH + 40, 9, 6, '#cfe3f7', { stroke: '#8fb7e6', 'stroke-width': 1 }) + T('line', { x1: r1(cbX - 22), y1: r1(tkY + tkH + 38), x2: r1(cbX - 12), y2: r1(tkY + tkH + 30), stroke: '#8fb7e6', 'stroke-width': 2.2, 'stroke-linecap': 'round' });
      }
      s += zoneLabel(cbX - (zr >= 170 ? 40 : 6), tkY + tkH + 78, '生物角');
      // —— 右侧：体育器材筐 ——
      var tBand = y1 - (cbY + cbH) - 20;
      if (tBand >= 250) {
        var eqX = rx1 - 76, eqY = cbY + cbH + 30;
        s += cabinet(eqX, eqY, 70, 52);
        s += rect(eqX + 4, eqY + 4, 62, 44, 3, '#f1f1ef');
        s += circ(eqX + 20, eqY + 22, 12, '#f08a3c', { stroke: '#c96a24', 'stroke-width': 1 }) + path('M' + (eqX + 8) + ' ' + (eqY + 22) + 'h24M' + (eqX + 20) + ' ' + (eqY + 10) + 'v24', 'none', { stroke: '#a85618', 'stroke-width': 1 });
        s += circ(eqX + 47, eqY + 26, 11, '#ffffff', { stroke: '#cfcfcc', 'stroke-width': 1 }) + path('M' + (eqX + 47) + ' ' + (eqY + 21) + 'l4.5 3.2 l-1.7 5.3 h-5.6 l-1.7 -5.3 z', '#2a2a29');
        s += ell(eqX + 38, eqY + 40, 9, 4, 'none', { stroke: '#2f7ff0', 'stroke-width': 2 });
        s += zoneLabel(eqX + 35, eqY + 72, '器材筐');
      }
      // —— 右侧下：谈心角 ——
      if (zr >= 170 && tBand >= 120) {
        var tw = Math.min(zr - 20, 230), th = Math.min(tBand >= 250 ? tBand - 120 : tBand - 20, 170), tx0 = rx0 + (zr - tw) / 2 + 6, ty0 = y1 - th;
        s += rug(tx0, ty0, tw, th, '#f1f4f8', '#dfe5ee');
        var tcx2 = tx0 + tw / 2, tcy2 = ty0 + th / 2;
        s += roundTable(tcx2, tcy2, 22);
        s += circ(tcx2 - 7, tcy2 - 4, 4.5, '#fff', { stroke: '#d7d7d5', 'stroke-width': 1 }) + circ(tcx2 + 8, tcy2 + 4, 4.5, '#fff', { stroke: '#d7d7d5', 'stroke-width': 1 }) + rect(tcx2 - 5, tcy2 + 8, 10, 6, 1.5, '#dbe7f6');
        [-1, 1].forEach(function (dx) {
          var chx = tcx2 + dx * 46;
          s += rect(chx - 20, tcy2 - 6, 30, 30, 8, '#000', { 'fill-opacity': '.07', filter: 'url(#fxShadowS)' });
          s += rect(chx - 15, tcy2 - 15, 30, 30, 8, '#ffffff', { stroke: '#dcdcda', 'stroke-width': .9 });
          s += rect(chx + (dx > 0 ? 9 : -15), tcy2 - 15, 6, 30, 3, '#ececea');
        });
        if (tw >= 200) s += plant(tx0 + tw - 22, ty0 + 24, 16);
        s += zoneLabel(tcx2, ty0 + th - 14, '谈心角');
      } else s += plant(W - WT - 44, H - WT - 70, 26);
    } else {
      s += plant(W - WT - 44, H - WT - 70, 26);
    }
    return s;
  }

  /* ---------- 整个场景 ---------- */
  /* data: { rows, pairs, seats: {"r-c": student}, teacher:{gender,label}, board:{...}, views:{sid:{...}}, mode } */
  function scene(data) {
    var L = layout(data.rows, data.pairs, data.extra);
    L.subjects = data.subjects;
    var cols = data.pairs * 2;
    var out = '<svg class="scene-svg" viewBox="0 0 ' + L.W + ' ' + L.H + '" width="' + L.W + '" height="' + L.H + '" xmlns="http://www.w3.org/2000/svg">' + defs();
    // 嵌入态只保留学生座位
    // 阴影层
    var sh = '';
    for (var r = 0; r < data.rows; r++) {
      for (var c = 0; c < cols; c++) {
        sh += deskShadow(L, L.seatX(c), L.seatY(r));
        sh += seatShadow(L.headX(c), L.headY(r));
      }
    }
    out += '<g filter="url(#fxShadow)">' + sh + '</g>';
    // 课桌 + 学生，逐行绘制（越往下越靠近镜头）
    for (var r2 = 0; r2 < data.rows; r2++) {
      var rowS = '';
      for (var c2 = 0; c2 < cols; c2++) {
        var key = r2 + '-' + c2;
        var st = data.seats[key];
        var x = L.seatX(c2), y = L.seatY(r2), cx = L.headX(c2), cy = L.headY(r2);
        var v = (st && data.views && data.views[st.id]) || {};
        var cls = 'seat' + (st ? ' has' : ' empty') + (v.cls ? ' ' + v.cls : '');
        rowS += '<g class="' + cls + '" data-seat="' + key + '"' + (st ? ' data-sid="' + st.id + '"' : '') + '>';
        rowS += rect(x + 2, y - 6, L.DW - 4, L.ROW - 4, 10, 'transparent', { 'class': 'hit' });
        rowS += '<g class="desk-g">' + desk(L, x, y);
        if (v.tint) rowS += rect(x, y, L.DW, L.DD, 3, v.tint, { 'class': 'tint' });
        if (data.mode !== "grade") rowS += deskProps(x, y, L.DW, hash(key + (st ? st.id : '')));
        rowS += '</g>';
        if (st) {
          rowS += txt(cx, y + 12.5, escx(st.name), { 'class': 'lbl', 'text-anchor': 'middle' });
        }
        rowS += chairSeat(cx, cy);
        if (st) {
          var color = v.color || groupColor(st.group || 0);
          rowS += '<g class="stu" transform="translate(' + r1(cx) + ',' + r1(cy) + ')"><g class="stu-in">' + studentFigure(st, color) + '</g></g>';
        } else {
          rowS += '<g class="add" transform="translate(' + r1(cx) + ',' + r1(cy) + ')">' +
            circ(0, 2, 16, '#fff', { stroke: '#c9c9c7', 'stroke-width': 1.2, 'stroke-dasharray': '3 3' }) +
            path('M-6 2H6M0 -4V8', 'none', { stroke: '#9a9a98', 'stroke-width': 1.6, 'stroke-linecap': 'round' }) + '</g>';
        }
        rowS += chairBack(cx, cy);
        if (v.badge) {
          var bw = Math.max(26, v.badge.length * 7 + 12);
          rowS += '<g class="badge ' + (v.badgeTone || '') + '" transform="translate(' + r1(x + L.DW - bw - 2) + ',' + r1(y - 15) + ')">' +
            rect(0, 0, bw, 17, 8.5, null, { 'class': 'badge-bg' }) + txt(bw / 2, 12.2, escx(v.badge), { 'text-anchor': 'middle', 'class': 'badge-tx' }) + '</g>';
        }
        if (v.chip) {
          rowS += '<g class="chip ' + (v.chipTone || '') + '" transform="translate(' + r1(cx) + ',' + r1(cy - 2) + ')">' +
            rect(-17, -10, 34, 20, 10, null, { 'class': 'chip-bg' }) + txt(0, 4.4, escx(v.chip), { 'text-anchor': 'middle', 'class': 'chip-tx' }) + '</g>';
        }
        if (data.seatNos) rowS += txt(x + 6, y + L.DD - 5, (r2 + 1) + '-' + (c2 + 1), { 'class': 'seatno' });
        rowS += '</g>';
      }
      out += '<g class="row">' + rowS + '</g>';
    }
    out += '<g class="fx-layer"></g>';
    out += '</svg>';
    return { svg: out, L: L };
  }

  return {
    INK: INK, GROUPS: GROUPS, groupColor: groupColor, layout: layout, scene: scene,
    avatar: avatar, teacherAvatar: teacherAvatar, hash: hash, rng: rng
  };
})();

		const STYLE_ID = "edu-console-style";
		const CSS = `.edu-page{
  --edu-ink: #18181b;
  --edu-muted: #52525b;
  --edu-faint: #71717a;
  --edu-line: #e4e4e7;
  --edu-line-strong: #d4d4d8;
  --edu-paper: #ffffff;
  --edu-soft: #f4f4f5;
  --edu-soft-strong: #ececee;
  --edu-control: 360px;
  display:flex;flex-direction:column;height:100%;min-height:0;
  font-family:"Fira Sans","Noto Sans SC","PingFang SC","Microsoft YaHei",sans-serif;
  font-size:13.5px;line-height:1.6;letter-spacing:.01em;
  color:var(--edu-ink);background:#fafafa;
}@keyframes edu-page-in{from{opacity:0}to{opacity:1}}@keyframes edu-pop-in{from{opacity:0;transform:translateY(-3px) scale(.995)}to{opacity:1;transform:none}}@keyframes edu-panel-in{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}.edu-body>div{animation:edu-page-in 220ms cubic-bezier(.16,1,.3,1) both}.edu-combo-list{animation:edu-pop-in 140ms cubic-bezier(.16,1,.3,1) both}.edu-cloud-panel{animation:edu-panel-in 180ms cubic-bezier(.16,1,.3,1) both}.edu-btn{will-change:transform}.edu-btn:active{transform:translateY(1px) scale(.985)}.edu-item{transition:background-color 160ms ease,border-color 160ms ease,color 160ms ease}.edu-table tbody tr{transition:background-color 160ms ease}.edu-table tbody tr:hover{background:#f8f8f7}.edu-file:focus-within{outline:2px solid var(--edu-ink);outline-offset:2px}.edu-file{transition:border-color 160ms ease,background-color 160ms ease}.edu-page-head{width:100%;max-width:1280px;margin:0 auto;padding:26px 32px 16px;box-sizing:border-box;border-bottom:1px solid var(--edu-line)}.edu-page-kicker{font-size:10.5px;letter-spacing:.14em;color:var(--edu-faint);text-transform:uppercase;margin-bottom:4px}.edu-page-head h1{margin:0;font-size:24px;line-height:1.25;font-weight:500;letter-spacing:-.01em;color:var(--edu-ink)}.edu-page-subtitle{margin:6px 0 0;font-size:12.5px;color:var(--edu-muted)}.edu-body{flex:1;min-height:0;overflow:auto;padding:20px 32px 48px;width:100%;max-width:1280px;margin:0 auto;box-sizing:border-box}.edu-cols{display:flex;gap:20px;align-items:flex-start;flex-wrap:wrap}.edu-lesson-layout{display:grid;grid-template-columns:minmax(0,1fr) 340px;align-items:start}.edu-lesson-layout>.edu-col{min-width:0}.edu-lesson-layout>.edu-col:last-child{position:sticky;top:20px}.edu-todo-layout{display:grid;grid-template-columns:minmax(240px,340px) minmax(0,1fr);align-items:start}.edu-homework-layout{display:grid;grid-template-columns:minmax(0,1fr) 340px;gap:20px;align-items:start;flex:1 1 100%;width:100%}.edu-homework-layout>.edu-card{min-width:0}.edu-homework-layout>.edu-card:nth-child(2){position:sticky;top:20px}@media (max-width:1000px){.edu-homework-layout{grid-template-columns:1fr}.edu-homework-layout>.edu-card:nth-child(2){position:static}}.edu-todo-layout>.edu-col{min-width:0}@media (max-width:1000px){
  .edu-lesson-layout,.edu-todo-layout{grid-template-columns:1fr}
  .edu-lesson-layout>.edu-col:last-child{position:static}
  .edu-page-head{padding:20px 20px 14px}
  .edu-body{padding:16px 20px 32px}
}.edu-col{flex:1 1 340px;min-width:280px;display:flex;flex-direction:column;gap:14px}.edu-card{
  background:var(--edu-paper);border:1px solid var(--edu-line);border-radius:8px;
  padding:20px 22px;box-shadow:none;
}.edu-card h3{margin:0 0 12px;font-size:14px;font-weight:500;letter-spacing:.02em;color:var(--edu-ink)}.edu-row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.edu-lesson{display:flex;flex-direction:column;gap:12px}.edu-lesson-top{display:grid;grid-template-columns:minmax(300px,400px) minmax(320px,1fr);gap:18px;align-items:start}.edu-lesson-top>h3,.edu-lesson-top>p{grid-column:1;margin:0}.edu-lesson-top>.edu-form{grid-column:1;grid-row:2/span 20;display:flex;flex-direction:column;gap:10px}.edu-lesson-top>.edu-row{grid-column:2}.edu-lesson-top>.edu-progress{grid-column:2}.edu-lesson-top>.edu-field{grid-column:1}.edu-lesson-top>.edu-advanced{grid-column:1;grid-row:auto}.edu-lesson-top>.edu-advanced .edu-form{display:flex;flex-direction:column;gap:10px}.edu-lesson-top>.edu-error{grid-column:2}.edu-form{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px;max-width:var(--edu-control)}.edu-form-grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:12px 16px;max-width:none}.edu-file-card{display:flex;align-items:center;gap:12px;padding:12px 14px;border:1px solid var(--edu-line);border-radius:8px;background:var(--edu-paper);min-width:0}.edu-file-glyph{display:inline-flex;align-items:center;justify-content:center;flex:0 0 34px;width:34px;height:34px;border-radius:8px;background:#1a1a1a;color:#fff;font-weight:600;font-size:13px}.edu-file-main{flex:1 1 auto;min-width:0}.edu-file-main>div:first-child{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:12.5px}.edu-file-actions{display:flex;gap:8px;flex:0 0 auto;margin-left:auto}.edu-homework-layout>.edu-file-card{grid-column:1/-1}.edu-generate-cell{grid-column:1/-1;display:flex;align-items:flex-end;gap:10px;margin-top:2px;padding-top:14px;border-top:1px solid var(--edu-line)}.edu-generate-cell .edu-field{gap:2px;margin:0}.edu-generate-cell .edu-field .edu-select{height:40px;min-height:40px}.edu-generate-cell .edu-btn{height:40px}.edu-field{display:flex;flex-direction:column;gap:6px;font-size:12px;color:var(--edu-muted)}.edu-field>span{color:var(--edu-muted)}.edu-field .edu-input,.edu-field .edu-select{width:100%;max-width:var(--edu-control);box-sizing:border-box;display:block}.edu-field .edu-combo{width:100%;max-width:var(--edu-control);box-sizing:border-box}.edu-combo{position:relative;min-width:0}.edu-field>.edu-combo{width:100%;box-sizing:border-box}.edu-combo-list{
  position:absolute;z-index:120;top:calc(100% + 6px);left:0;right:0;max-height:192px;overflow:auto;
  background:var(--edu-paper);border:1px solid var(--edu-line-strong);border-radius:6px;
  box-shadow:0 12px 32px rgba(0,0,0,.10);padding:4px;
}.edu-combo-item{display:block;width:100%;text-align:left;padding:8px 10px;border:0;border-radius:6px;background:transparent;color:inherit;font:inherit;cursor:pointer}.edu-combo-item:hover,.edu-combo-item:focus{background:var(--edu-soft-strong);outline:none}.edu-combo-item[data-active="true"]{background:var(--edu-soft-strong);font-weight:500}.edu-preview-modal.edu-quiz-modal{width:min(920px,94vw);height:auto;max-height:88vh;padding:0;display:flex;flex-direction:column}.edu-quiz-head{display:flex;align-items:flex-start;justify-content:space-between;gap:16px;padding:20px 24px 16px;border-bottom:1px solid var(--edu-line)}.edu-quiz-head h3{margin:0 0 4px;font-size:16px;font-weight:500}.edu-quiz-head .edu-meta{margin:0}.edu-quiz-body{min-height:0;overflow:auto;padding:4px 24px 20px}.edu-quiz-section{margin:20px 0 2px;font-size:11px;letter-spacing:.08em;color:var(--edu-muted);font-weight:500}.edu-quiz-row{display:grid;grid-template-columns:190px minmax(0,1fr);gap:18px;align-items:start;padding:14px 0;border-bottom:1px solid var(--edu-line)}.edu-quiz-label{font-size:12.5px;line-height:1.5;color:var(--edu-ink);padding-top:8px}.edu-quiz-opts{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:6px}.edu-quiz-opt{display:flex;align-items:flex-start;gap:6px;min-height:54px;padding:7px 8px;border:1px solid var(--edu-line-strong);border-radius:6px;background:var(--edu-paper);color:var(--edu-ink);font:inherit;font-size:11.5px;line-height:1.35;text-align:left;cursor:pointer;transition:background-color .15s ease,border-color .15s ease,color .15s ease}.edu-quiz-opt:hover{background:var(--edu-soft)}.edu-quiz-opt[data-active="true"]{border-color:var(--edu-ink);background:var(--edu-ink);color:var(--edu-paper)}.edu-quiz-score{flex:0 0 16px;font-size:10px;line-height:1.6;color:var(--edu-muted)}.edu-target-opt{display:inline-flex;align-items:center;justify-content:center;min-height:30px;height:30px;padding:4px 12px;font-size:12px;gap:0;border-radius:6px}.edu-quiz-opt[data-active="true"] .edu-quiz-score{color:var(--edu-paper)}.edu-quiz-foot{display:flex;align-items:center;justify-content:flex-end;gap:10px;padding:14px 24px;border-top:1px solid var(--edu-line);background:var(--edu-paper)}.edu-quiz-foot .edu-meta{margin-right:auto}@media (max-width:760px){
  .edu-quiz-head,.edu-quiz-body,.edu-quiz-foot{padding-left:16px;padding-right:16px}
  .edu-quiz-row{grid-template-columns:1fr;gap:8px;padding:12px 0}
  .edu-quiz-label{padding-top:0}
  .edu-quiz-opts{grid-template-columns:repeat(2,minmax(0,1fr))}
  .edu-quiz-foot{flex-wrap:wrap}
  .edu-quiz-foot .edu-meta{flex:1 1 100%;margin-bottom:4px}
}.edu-progress{display:flex;flex-direction:column;gap:8px;margin-top:14px;padding-top:12px;border-top:1px solid var(--edu-line)}.edu-step{display:flex;gap:9px;align-items:center;font-size:12px;color:var(--edu-muted)}.edu-step[data-state="wait"]{opacity:.45}.edu-step[data-state="active"]{font-weight:500;color:var(--edu-ink)}.edu-dot{width:11px;height:11px;border-radius:50%;border:1px solid var(--edu-line-strong);flex:0 0 auto}.edu-step[data-state="done"] .edu-dot{background:var(--edu-ink);border-color:var(--edu-ink)}.edu-step[data-state="active"] .edu-dot{border-color:var(--edu-ink);animation:edu-pulse 1.4s ease-out infinite}.edu-bar{height:2px;border-radius:2px;background:var(--edu-soft-strong);overflow:hidden;margin-bottom:2px}.edu-bar>i{display:block;height:100%;background:var(--edu-ink);transition:width .4s ease}@keyframes edu-pulse{0%{box-shadow:0 0 0 0 color-mix(in srgb,var(--edu-ink) 30%,transparent)}100%{box-shadow:0 0 0 7px transparent}}.edu-list{display:flex;flex-direction:column;gap:8px;margin:0;padding:0;list-style:none}.edu-item{
  border:1px solid var(--edu-line);border-radius:6px;padding:10px 12px;cursor:pointer;
  background:transparent;text-align:left;color:inherit;font:inherit;transition:background .15s ease,border-color .15s ease;
}.edu-item:hover{background:var(--edu-soft)}.edu-item[data-active="true"]{border-color:var(--edu-line-strong);background:var(--edu-soft-strong);box-shadow:inset 3px 0 0 var(--edu-ink)}.edu-meta{color:var(--edu-muted);font-size:12px}.edu-input,.edu-select{
  padding:7px 10px;border:1px solid var(--edu-line-strong);border-radius:6px;
  background:var(--edu-paper);color:var(--edu-ink);font:inherit;min-width:0;box-sizing:border-box;
}.edu-input::placeholder{color:var(--edu-faint)}.edu-input:focus,.edu-select:focus{outline:none;border-color:var(--edu-ink);box-shadow:0 0 0 3px var(--edu-soft-strong)}.edu-card .edu-input,.edu-card .edu-select{max-width:var(--edu-control)}.edu-card .edu-input[type="file"]{max-width:none}.edu-input[type="number"]{width:76px}.edu-btn{
  padding:7px 14px;border-radius:6px;border:1px solid var(--edu-line-strong);
  background:var(--edu-paper);color:var(--edu-ink);cursor:pointer;font:inherit;line-height:1.3;
  transition:background .15s ease,border-color .15s ease,transform .1s ease;
}.edu-btn:hover{background:var(--edu-soft-strong);border-color:var(--edu-line-strong)}.edu-btn:active{transform:scale(.98)}.edu-btn:focus-visible{outline:2px solid var(--edu-ink);outline-offset:2px}.edu-btn:disabled{opacity:.4;cursor:default;transform:none}a.edu-btn{display:inline-block;text-decoration:none;line-height:1.3}.edu-btn-primary{background:var(--edu-ink);border-color:var(--edu-ink);color:var(--edu-paper)}.edu-btn-primary:hover{background:color-mix(in srgb,var(--edu-ink) 82%,transparent);border-color:color-mix(in srgb,var(--edu-ink) 82%,transparent)}.edu-btn-sm{padding:4px 10px;font-size:12px;border-radius:6px}.edu-error{color:#9b2f2f;margin:8px 0;font-size:12px}.edu-empty{color:var(--edu-muted);padding:8px 0;font-size:12px}.edu-minutes{
  white-space:pre-wrap;line-height:1.8;max-height:300px;overflow:auto;margin:8px 0 0;
  padding:14px 16px;border:1px solid var(--edu-line);border-radius:10px;
  background:var(--edu-soft);font:inherit;
}.edu-meeting-section{margin-top:16px;padding-top:14px;border-top:1px solid var(--edu-line)}.edu-meeting-section>h4{margin:0 0 8px;font-size:12px;font-weight:500;letter-spacing:.03em;color:var(--edu-muted)}.edu-meeting-points .edu-list{gap:8px}.edu-meeting-add{margin-top:12px;padding:12px;border:1px solid var(--edu-line);border-radius:10px;background:var(--edu-soft)}.edu-meeting-add .edu-input{flex:1 1 200px}.edu-meeting-todos>.edu-item{background:var(--edu-soft)}.edu-check{display:flex;gap:8px;align-items:flex-start;margin:5px 0}.edu-check input{margin-top:3px;accent-color:var(--edu-ink)}.edu-slot{display:grid;grid-template-columns:64px repeat(5,1fr);gap:5px}.edu-cell{border:1px solid var(--edu-line);border-radius:7px;padding:4px 6px;min-height:24px;font-size:12px}.edu-tag{
  display:inline-block;padding:2px 7px;border-radius:999px;
  background:var(--edu-soft-strong);border:1px solid var(--edu-line);
  color:var(--edu-muted);font-size:11px;margin-left:6px;font-weight:400;
}.edu-cloud-trigger{border:0;background:0 0;color:var(--edu-muted);cursor:pointer;font:inherit;padding:7px 10px;border-radius:8px}.edu-cloud-label{display:inline-block;max-width:120px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;vertical-align:bottom}.edu-cloud-trigger:hover{color:var(--edu-ink);background:var(--edu-soft-strong)}.edu-cloud-panel{
  position:fixed;z-index:80;width:300px;max-height:60vh;overflow:auto;padding:16px 18px;border-radius:14px;
  background:var(--edu-paper);color:var(--edu-ink);box-shadow:0 16px 44px rgba(0,0,0,.16);
  border:1px solid var(--edu-line-strong);font-size:13px;line-height:1.6;
}.edu-cloud-panel h4{margin:0 0 7px;font-size:11px;font-weight:500;letter-spacing:.06em;color:var(--edu-muted)}.edu-cloud-panel ul{margin:0 0 14px;padding-left:16px}.edu-preview-modal>.edu-row{position:relative;z-index:5}.edu-preview-modal{
  position:fixed;top:50%;left:50%;transform:translate(-50%,-50%);z-index:160;width:min(1100px,92vw);height:min(78vh,820px);
  max-height:88vh;overflow:hidden;margin:0;background:var(--edu-paper);border:1px solid var(--edu-line-strong);
  border-radius:16px;box-shadow:0 0 0 100vmax rgba(0,0,0,.42),0 28px 70px rgba(0,0,0,.26);
}.edu-preview-notes{
  position:absolute;top:72px;right:12px;bottom:12px;width:310px;overflow:auto;z-index:2;
  background:var(--edu-paper);border:1px solid var(--edu-line-strong);border-radius:12px;
  box-shadow:0 10px 28px rgba(0,0,0,.14);padding:12px;z-index:3;
}.edu-preview-notes h4{margin:0 0 8px;font-size:13px;font-weight:500}.edu-preview-note{border:1px solid var(--edu-line);border-radius:8px;padding:8px;margin-bottom:8px;background:var(--edu-soft)}.edu-preview-note-title{font-size:12px;font-weight:500;margin-bottom:4px}.edu-preview-note textarea{width:100%;box-sizing:border-box;min-height:76px}.edu-file{
  position:relative;display:flex;align-items:center;gap:12px;padding:14px 16px;
  border:1px dashed var(--edu-line-strong);border-radius:10px;background:var(--edu-soft);
  cursor:pointer;color:var(--edu-ink);transition:border-color .15s ease,background .15s ease;
}.edu-file:hover{border-color:var(--edu-ink);background:var(--edu-soft-strong)}.edu-file input{position:absolute;width:1px;height:1px;opacity:0;overflow:hidden}.edu-file-mark{display:grid;place-items:center;flex:0 0 28px;width:28px;height:28px;border:1px solid var(--edu-line-strong);border-radius:8px;background:var(--edu-paper);font-size:17px;line-height:1;font-weight:400}.edu-file-copy{display:flex;flex-direction:column;gap:2px;min-width:0}.edu-file-copy strong{font-size:12.5px;font-weight:500;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.edu-file-copy span{font-size:11.5px;color:var(--edu-muted)}.edu-filter-row .edu-select{flex:1 1 0;min-width:0;max-width:220px}.edu-row>input[type="date"]{width:150px;flex:0 0 150px}.edu-todo-list{gap:0}.edu-todo-list>li{padding:9px 0;border-bottom:1px solid var(--edu-line)}.edu-todo-list>li:last-child{border-bottom:0}.edu-todo-list .edu-row{align-items:center}.edu-todo-list .edu-btn{opacity:.65}.edu-todo-list .edu-row:hover .edu-btn{opacity:1}.edu-toast{
  position:fixed;right:24px;bottom:28px;z-index:200;background:var(--edu-ink);color:var(--edu-paper);
  border-radius:10px;padding:9px 15px;font-size:12px;opacity:0;transform:translateY(6px);
  transition:opacity .18s ease,transform .18s ease;pointer-events:none;box-shadow:0 10px 28px rgba(0,0,0,.18);
}.edu-toast.show{opacity:1;transform:translateY(0)}.edu-table-wrap{border:1px solid var(--edu-line);border-radius:8px;overflow:auto;background:var(--edu-paper)}.edu-table{width:100%;border-collapse:collapse;font-size:12px;min-width:520px}.edu-table th,.edu-table td{border-bottom:1px solid var(--edu-line);border-right:1px solid var(--edu-line);padding:9px 10px;text-align:left;vertical-align:top}.edu-table tr:last-child td,.edu-table tr:last-child th{border-bottom:0}.edu-table th:last-child,.edu-table td:last-child{border-right:0}.edu-table thead th{background:var(--edu-soft);color:var(--edu-muted);font-weight:500;letter-spacing:.03em;white-space:nowrap}.edu-table tbody th{width:54px;background:var(--edu-soft);color:var(--edu-muted);font-weight:400;text-align:center;white-space:nowrap}.edu-table td{color:var(--edu-ink);min-width:92px}.edu-table .edu-table-empty{color:var(--edu-faint)}/* ---------- 班级育人：左窄栏（学生、学情、沟通）+ 右宽栏（课表、动态） ---------- */.edu-class-page{display:flex;flex-direction:column;gap:14px;height:100%;min-height:0}.edu-class-content{display:flex;flex-direction:column;flex:1 1 auto;min-height:0;overflow:auto}.edu-class-dock{display:flex;justify-content:center;gap:8px;align-self:center;margin-top:8px;padding:8px 10px;border:1px solid var(--edu-line);border-radius:20px;background:var(--edu-paper);box-shadow:0 14px 30px -24px rgba(20,25,35,.35)}.edu-class-dock-btn{border:0;background:transparent;color:var(--edu-muted);font:inherit;font-size:13px;line-height:1;padding:10px 18px;border-radius:14px;cursor:pointer;white-space:nowrap}.edu-class-dock-btn:hover{background:var(--edu-soft)}.edu-class-dock-btn[data-active="true"]{background:var(--edu-ink);color:var(--edu-paper)}.edu-comm-shell{display:flex;justify-content:center;width:100%}.edu-class-right>.edu-comm-card{width:min(780px,100%);padding:22px 24px}.edu-comm-head{display:flex;align-items:flex-start;justify-content:space-between;gap:14px;padding-bottom:8px}.edu-comm-eyebrow{font-size:11px;letter-spacing:.12em;color:var(--edu-muted)}.edu-comm-head h3{font-size:20px;letter-spacing:-.02em}.edu-comm-thread{display:flex;flex-direction:column;gap:10px;min-height:150px;max-height:300px;overflow:auto;padding:12px 2px;border-top:1px solid var(--edu-line);border-bottom:1px solid var(--edu-line);background:linear-gradient(180deg,transparent,rgba(120,128,136,.035),transparent)}.edu-comm-day{align-self:center;font-size:11px;color:var(--edu-faint);background:var(--edu-soft);border-radius:20px;padding:3px 10px}.edu-comm-bubble{max-width:86%;padding:11px 15px;border-radius:18px;line-height:1.7;font-size:13px;white-space:pre-wrap;word-break:break-word}.edu-comm-bubble-teacher{align-self:flex-end;background:var(--edu-ink);color:var(--edu-paper);border-bottom-right-radius:6px;box-shadow:0 10px 22px -18px rgba(20,25,35,.6)}.edu-comm-hint{align-self:center;color:var(--edu-muted);font-size:12px;padding:22px 10px;text-align:center}.edu-comm-direction{display:flex;flex-direction:column;gap:5px;font-size:11px;color:var(--edu-muted)}.edu-comm-direction .edu-input{min-height:58px;resize:vertical;line-height:1.6}.edu-comm-composer{display:flex;flex-direction:column;gap:8px}.edu-comm-input{min-height:130px;resize:vertical;line-height:1.7;font-size:13px}.edu-comm-tools{display:flex;align-items:center;gap:7px;flex-wrap:wrap}.edu-comm-tools .edu-meta{flex:1 1 auto;margin:0;font-size:11px}.edu-comm-actions{display:flex;justify-content:flex-end;gap:8px;margin-top:2px}.edu-comm-emoji{display:flex;flex-wrap:wrap;gap:6px;padding:8px;border:1px solid var(--edu-line);border-radius:14px;background:var(--edu-soft)}.edu-comm-emoji-btn{display:inline-flex;align-items:center;gap:6px;border:1px solid transparent;border-radius:10px;padding:5px 9px;background:var(--edu-paper);color:var(--edu-ink);font:inherit;font-size:12px;cursor:pointer}.edu-comm-emoji-btn:hover{border-color:var(--edu-line-strong);background:#fff}.edu-comm-emoji-glyph{font-size:17px;line-height:1}.edu-radar{padding:8px 0 2px}.edu-radar svg{max-width:560px}.edu-analysis-card{padding-top:18px}
.edu-class-layout{display:grid;grid-template-columns:minmax(330px,.42fr) minmax(0,1fr);gap:18px;align-items:start}.edu-class-layout-solo{grid-template-columns:minmax(0,1fr)}.edu-class-layout-room{flex:1 1 auto;height:auto;min-height:0;align-items:stretch}.edu-class-layout-room>.edu-class-right{height:auto;min-height:0}.edu-classroom-page{position:relative;width:100%;height:100%;min-height:0;overflow:hidden;border:0;border-radius:20px;background:transparent}.edu-class-picker{position:absolute;left:18px;top:16px;z-index:6;display:flex;align-items:center;gap:8px;padding:8px 10px;border:1px solid rgba(255,255,255,.8);border-radius:14px;background:rgba(255,255,255,.9);box-shadow:0 10px 24px -20px rgba(0,0,0,.45);font-size:12px;color:var(--edu-muted)}.edu-class-picker .edu-select{min-height:30px;padding:3px 9px;font-size:12px;max-width:180px}[data-ds-dark-theme] .edu-class-picker{background:rgba(44,44,46,.9);border-color:rgba(255,255,255,.12);color:rgba(235,235,245,.68);box-shadow:0 10px 24px -20px rgba(0,0,0,.8)}[data-ds-dark-theme] .edu-class-picker .edu-select{background:rgba(255,255,255,.06);border-color:rgba(255,255,255,.12);color:#f5f5f7}.edu-classroom-frame{display:block;width:100%;height:100%;min-height:0;border:0;border-radius:20px;background:transparent}.edu-classroom-wrap{width:100%;height:100%;min-height:0;overflow:hidden;border:1px solid var(--edu-line);border-radius:20px;background:#f5f5f4}.edu-classroom-frame{display:block;width:100%;height:100%;min-height:0;border:0;border-radius:20px;background:transparent}.edu-class-left,.edu-class-right{display:flex;flex-direction:column;gap:14px;min-width:0}.edu-class-left>.edu-card,.edu-class-right>.edu-card{padding:16px 18px}.edu-inline-fields{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:10px}.edu-inline-fields .edu-field{margin:0}.edu-class-left .edu-combo,.edu-class-left .edu-select,.edu-class-left .edu-input{max-width:none}.edu-class-left .edu-card h3{font-size:13.5px}.edu-class-left .edu-row{gap:4px}.edu-class-left .edu-target-opt{min-width:42px;padding:4px 6px;font-size:11px}.edu-report-file .edu-btn{flex:0 0 auto;white-space:nowrap;padding:4px 7px}@media (max-width:1180px){
  .edu-class-layout{grid-template-columns:1fr}
  .edu-inline-fields{grid-template-columns:1fr}
}/* ---------- 六维雷达 ---------- */.edu-radar{display:flex;justify-content:center;padding:2px 0 0;margin:0 -4px}.edu-radar svg{width:100%;max-width:560px;height:auto;overflow:visible}.edu-radar .edu-radar-grid{fill:none;stroke:var(--edu-line);stroke-width:1}.edu-radar .edu-radar-axis{stroke:var(--edu-line);stroke-width:1}.edu-radar .edu-radar-area{fill:color-mix(in srgb,var(--edu-ink) 12%,transparent);stroke:var(--edu-ink);stroke-width:1.7;stroke-linejoin:round}.edu-radar .edu-radar-dot{fill:var(--edu-ink)}.edu-radar .edu-radar-label{font-size:12.5px;fill:var(--edu-muted)}.edu-radar .edu-radar-value{font-size:13px;fill:var(--edu-ink);font-weight:600}.edu-radar-empty{display:flex;align-items:center;justify-content:center;min-height:168px;border:1px dashed var(--edu-line-strong);border-radius:12px;color:var(--edu-muted);font-size:12px;background:var(--edu-soft)}.edu-report-file{display:flex;align-items:center;gap:10px;padding:10px 12px;border:1px solid var(--edu-line);border-radius:10px;background:var(--edu-soft)}.edu-report-file .edu-report-glyph{flex:0 0 30px;display:grid;place-items:center;width:30px;height:30px;border-radius:8px;background:#1a1a1a;color:#fff;font-weight:600;font-size:12px}.edu-report-file .edu-report-main{flex:1 1 auto;min-width:0}.edu-report-file .edu-report-main>div:first-child{font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.edu-report-generate{width:100%;margin-top:2px}.edu-import-row{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.edu-import-row .edu-input[type="file"]{flex:1 1 150px;min-width:0;font-size:11.5px}/* ---------- 文稿润色 / 表情 / 语音 ---------- */.edu-draft-tools{display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin:6px 0}.edu-icon-btn{display:inline-flex;align-items:center;justify-content:center;width:30px;height:30px;padding:0;border:1px solid var(--edu-line);border-radius:8px;background:var(--edu-paper);color:var(--edu-muted);cursor:pointer}.edu-icon-btn:hover{background:var(--edu-soft);color:var(--edu-ink)}.edu-icon-btn[data-active="true"]{background:var(--edu-ink);border-color:var(--edu-ink);color:var(--edu-paper)}.edu-emoji-row{display:flex;gap:4px;flex-wrap:wrap;margin:6px 0}.edu-emoji{width:30px;height:30px;border:1px solid var(--edu-line);border-radius:8px;background:var(--edu-paper);font-size:16px;line-height:1;cursor:pointer}.edu-emoji:hover{background:var(--edu-soft-strong)}.edu-segment{display:inline-flex;padding:2px;border-radius:9px;background:var(--edu-soft-strong);gap:2px}.edu-segment>button{border:0;background:transparent;color:var(--edu-muted);font:inherit;font-size:12px;padding:5px 10px;border-radius:7px;cursor:pointer}.edu-segment>button[data-active="true"]{background:var(--edu-paper);color:var(--edu-ink);box-shadow:0 1px 2px rgba(0,0,0,.08)}.edu-writing-result{margin-top:8px}/* ---------- 待办优先级 ---------- */.edu-todo-group{margin-top:12px}.edu-todo-group>h4{margin:0 0 4px;font-size:11px;letter-spacing:.06em;color:var(--edu-muted);font-weight:500}.edu-todo-list>li{position:relative;padding-left:14px}.edu-todo-list>li::before{content:"";position:absolute;left:0;top:14px;width:6px;height:6px;border-radius:50%;background:var(--edu-line-strong)}.edu-todo-list>li[data-priority="urgent"]::before{background:#d7443e}.edu-todo-list>li[data-priority="soon"]::before{background:#e08a1e}.edu-todo-legend{display:flex;gap:12px;align-items:center;font-size:11px;color:var(--edu-muted)}.edu-todo-legend span{display:inline-flex;align-items:center;gap:5px}.edu-todo-legend i{width:6px;height:6px;border-radius:50%;display:inline-block}/* ---------- 苹果风材质：灰白渐变底、半透明卡片、统一大圆角 ---------- */.edu-page{
  background:
    radial-gradient(1200px 600px at 12% -10%,rgba(255,255,255,.9),transparent 60%),
    linear-gradient(180deg,#fbfbfd 0%,#f5f5f7 46%,#f2f2f4 100%);
}.edu-card{
  border:1px solid rgba(0,0,0,.065);border-radius:14px;
  background:rgba(255,255,255,.82);
  box-shadow:0 1px 2px rgba(0,0,0,.03),0 10px 28px rgba(0,0,0,.035);
}.edu-btn,.edu-input,.edu-select,.edu-item,.edu-file,.edu-combo-list{border-radius:9px}.edu-btn{background:rgba(255,255,255,.9)}.edu-btn-primary{background:#1d1d1f;border-color:#1d1d1f}.edu-item[data-active="true"]{box-shadow:inset 3px 0 0 var(--edu-ink);background:rgba(0,0,0,.045)}[data-ds-dark-theme] .edu-page{background:linear-gradient(180deg,#141416,#101012)}[data-ds-dark-theme] .edu-card{background:rgba(28,28,30,.78);border-color:rgba(255,255,255,.08)}/* ---------- 侧栏：去掉工作区标题，放大图标与行距 ---------- */.edu-brand-name{font-size:17px;font-weight:600;letter-spacing:.02em;white-space:nowrap}.edu-ask-ai{display:inline-flex;align-items:center;gap:6px;flex:0 0 auto;white-space:nowrap}.edu-ask-ai svg{width:17px;height:17px}.edu-cloud-trigger{font-size:12px;padding:7px 6px}.edu-cloud-label{max-width:96px}@media (prefers-reduced-motion: reduce){
  .edu-body>div,.edu-card,.edu-combo-list,.edu-cloud-panel,.edu-preview-modal{animation:none!important}
  .edu-page *{transition-property:background-color,border-color,color,opacity!important;transition-duration:120ms!important}
  .edu-btn:active{transform:none}
}@media (max-width:640px){
  .edu-page-head h1{font-size:20px}
  .edu-page-subtitle{font-size:12px}
}[data-ds-dark-theme] .edu-page{--edu-paper:#1c1c1e;--edu-ink:#f4f4f5;--edu-muted:#a1a1aa;--edu-faint:#71717a;--edu-soft:#242426;--edu-soft-strong:#2c2c2e;--edu-line:#35353a;--edu-line-strong:#4a4a50;background:#141416}[data-ds-dark-theme] .edu-btn-primary{background:#f2f2ee;color:#171715;border-color:#f2f2ee}[data-ds-dark-theme] .edu-btn-primary:hover{background:#dcdcd6;border-color:#dcdcd6}/* ==========================================================================
   iOS / Apple HIG 视觉层
   参考：al1h3n/apple-skills（ios、liquid-glass）、tzzs/apple-design-skill（HIG）
   - 8pt 节奏、44pt 触控高度、连续圆角、分组列表
   - 系统色、半透明材质、弹簧动效、底部 Sheet
   ========================================================================== */.edu-page{
  --ios-blue:#1a1a1a;
  --ios-blue-press:#000000;
  --ios-on-accent:#ffffff;
  --ios-green:#1a1a1a;
  --ios-orange:#8e8e93;
  --ios-red:#b42318;
  --ios-focus:rgba(0,0,0,.16);
  --ios-bg:#f2f2f7;
  --ios-card:#ffffff;
  --ios-fill:rgba(118,118,128,.12);
  --ios-fill-strong:rgba(118,118,128,.18);
  --ios-label:#1c1c1e;
  --ios-secondary:rgba(60,60,67,.62);
  --ios-tertiary:rgba(60,60,67,.34);
  --ios-separator:rgba(60,60,67,.16);
  --edu-ink:var(--ios-label);
  --edu-muted:var(--ios-secondary);
  --edu-faint:var(--ios-tertiary);
  --edu-line:var(--ios-separator);
  --edu-line-strong:rgba(60,60,67,.26);
  --edu-paper:var(--ios-card);
  --edu-soft:#f7f7fa;
  --edu-soft-strong:#ececf0;
  font-family:-apple-system,BlinkMacSystemFont,"SF Pro Text","SF Pro Display","PingFang SC","Helvetica Neue","Microsoft YaHei",sans-serif;
  font-size:14px;
  line-height:1.5;
  letter-spacing:-.006em;
  color:var(--ios-label);
  background:
    radial-gradient(90% 45% at 50% -12%,rgba(255,255,255,.95),transparent 72%),
    var(--ios-bg);
}.edu-body{padding:22px 28px 52px}.edu-card{
  border:0;
  border-radius:18px;
  padding:18px 20px;
  background:var(--ios-card);
  box-shadow:0 0 0 .5px rgba(60,60,67,.12),0 1px 2px rgba(0,0,0,.04),0 10px 28px rgba(0,0,0,.035);
  transition:box-shadow .3s ease,transform .3s cubic-bezier(.22,1,.36,1);
}.edu-card h3{
  font-size:17px;font-weight:600;letter-spacing:-.015em;color:var(--ios-label);
  margin:0 0 12px;
}.edu-card h4{font-size:14px;font-weight:600;letter-spacing:-.01em}.edu-meta{font-size:13px;color:var(--ios-secondary)}.edu-empty{
  display:flex;flex-direction:column;align-items:center;justify-content:center;
  gap:8px;padding:26px 12px;text-align:center;color:var(--ios-tertiary);font-size:13px;
}.edu-empty p{margin:0}.edu-empty svg{opacity:.5}.edu-field{font-size:13px;color:var(--ios-secondary);gap:6px}.edu-field>span{font-weight:500;color:var(--ios-secondary)}.edu-error{color:var(--ios-red);font-size:13px}/* 控件：44pt 触控、连续圆角、系统填充色 */.edu-btn{
  min-height:40px;padding:8px 16px;border:0;border-radius:12px;
  background:var(--ios-fill);color:var(--ios-blue);font-size:14px;font-weight:500;
  transition:background-color .2s ease,transform .24s cubic-bezier(.22,1,.36,1),opacity .2s ease;
}.edu-btn:hover{background:var(--ios-fill-strong)}.edu-btn:active{transform:scale(.96)}.edu-btn-primary{
  background:var(--ios-blue);color:var(--ios-on-accent);border-color:transparent;
  box-shadow:0 1px 2px rgba(0,0,0,.16),0 8px 20px rgba(0,0,0,.12);
}.edu-btn-primary:hover{background:var(--ios-blue-press);border-color:transparent}.edu-btn:disabled{opacity:.36;box-shadow:none}.edu-btn-sm{min-height:32px;padding:5px 12px;font-size:13px;border-radius:10px}a.edu-btn{color:var(--ios-blue)}.edu-input,.edu-select{
  min-height:40px;padding:8px 12px;border:0;border-radius:11px;
  background:var(--ios-fill);color:var(--ios-label);font-size:14px;
  transition:background-color .2s ease,box-shadow .2s ease;
}.edu-input::placeholder{color:var(--ios-tertiary)}.edu-input:focus,.edu-select:focus{
  outline:none;border-color:transparent;background:var(--ios-card);
  box-shadow:0 0 0 3.5px var(--ios-focus),0 0 0 .5px rgba(0,0,0,.32);
}.edu-card .edu-input,.edu-card .edu-select{max-width:var(--edu-control)}.edu-input[type="file"]{background:transparent;padding-left:0}.edu-file{
  border:0;border-radius:14px;background:var(--ios-fill);padding:12px 14px;
  transition:background-color .2s ease,transform .24s cubic-bezier(.22,1,.36,1);
}.edu-file:hover{background:var(--ios-fill-strong);border-color:transparent}.edu-file:active{transform:scale(.995)}.edu-file-mark{background:var(--ios-card);border:0;border-radius:10px;box-shadow:0 1px 3px rgba(0,0,0,.08)}.edu-file-glyph,.edu-file-glyph{background:var(--ios-blue);color:var(--ios-on-accent)}.edu-report-file .edu-report-glyph{background:var(--ios-blue);color:var(--ios-on-accent)}.edu-list{gap:0}.edu-item{
  border:0;border-radius:12px;padding:11px 12px;position:relative;
  transition:background-color .2s ease,color .2s ease,transform .24s cubic-bezier(.22,1,.36,1);
}.edu-list>.edu-item+.edu-item::after{
  content:"";position:absolute;left:12px;right:12px;top:0;height:.5px;
  background:var(--ios-separator);pointer-events:none;
}.edu-minutes{
  border:0;border-radius:14px;background:var(--ios-fill);
  padding:14px 16px;font-size:13px;line-height:1.7;
}.edu-item:hover{background:var(--ios-fill)}.edu-item:active{transform:scale(.995)}.edu-item[data-active="true"]{
  background:rgba(0,0,0,.06);box-shadow:none;color:var(--ios-blue);
}.edu-tag{
  border:0;background:var(--ios-fill);color:var(--ios-secondary);
  border-radius:6px;padding:2px 7px;font-size:11px;font-weight:500;
}.edu-segment{background:var(--ios-fill);border-radius:10px;padding:2px}.edu-segment>button{border-radius:8px;font-size:13px;font-weight:500;transition:background-color .2s,color .2s,box-shadow .2s}.edu-segment>button[data-active="true"]{
  background:var(--ios-card);color:var(--ios-label);
  box-shadow:0 1px 3px rgba(0,0,0,.12),0 0 0 .5px rgba(60,60,67,.08);
}.edu-segment-scope{flex:0 0 auto}.edu-segment-scope>button{white-space:nowrap;padding:5px 12px}.edu-emoji{border:0;background:var(--ios-fill);border-radius:10px;transition:transform .2s cubic-bezier(.22,1,.36,1)}.edu-emoji:hover{background:var(--ios-fill-strong);transform:scale(1.06)}.edu-icon-btn{border:0;background:var(--ios-fill);border-radius:10px;color:var(--ios-secondary)}.edu-icon-btn:hover{background:var(--ios-fill-strong);color:var(--ios-label)}.edu-icon-btn[data-active="true"]{background:var(--ios-blue);color:var(--ios-on-accent)}/* iOS 开关 */.edu-check{gap:10px;font-size:14px;align-items:flex-start}.edu-check input{
  -webkit-appearance:none;appearance:none;flex:0 0 auto;
  width:44px;height:27px;margin:0;border-radius:14px;border:0;
  background:rgba(120,120,128,.24);position:relative;cursor:pointer;
  transition:background-color .26s ease;
}.edu-check input::after{
  content:"";position:absolute;left:2px;top:2px;width:23px;height:23px;border-radius:50%;
  background:#fff;box-shadow:0 1px 3px rgba(0,0,0,.2);
  transition:transform .3s cubic-bezier(.22,1,.36,1);
}.edu-check input:checked{background:var(--ios-green)}.edu-check input:checked::after{transform:translateX(17px)}/* 分组表格 */.edu-table-wrap{
  border:0;border-radius:14px;background:var(--ios-card);
  box-shadow:0 0 0 .5px rgba(60,60,67,.1);overflow:auto;
}.edu-table{border-collapse:separate;border-spacing:0;font-size:13px;min-width:520px}.edu-table th,.edu-table td{
  border-right:0;border-bottom:1px solid var(--ios-separator);
  padding:10px 12px;vertical-align:middle;
}.edu-table tr:last-child td,.edu-table tr:last-child th{border-bottom:0}.edu-table thead th{
  background:#f7f7fa;color:var(--ios-secondary);font-size:11.5px;
  font-weight:600;letter-spacing:0;text-transform:none;
}.edu-table tbody th{background:#fafafa;color:var(--ios-secondary);font-weight:500}.edu-table td{color:var(--ios-label)}.edu-table .edu-table-empty{color:var(--ios-tertiary)}.edu-class-right .edu-table{min-width:0}.edu-class-right .edu-table th,.edu-class-right .edu-table td{padding:9px 8px}.edu-class-right .edu-table td{min-width:0}.edu-file-card{
  border:0;border-radius:14px;background:var(--ios-fill);padding:12px 14px;
}.edu-progress{border-top:1px solid var(--ios-separator)}.edu-bar{background:var(--ios-fill)}.edu-bar>i{background:var(--ios-blue)}.edu-step[data-state="done"] .edu-dot{background:var(--ios-blue);border-color:var(--ios-blue)}.edu-step[data-state="active"] .edu-dot{border-color:var(--ios-blue)}.edu-meeting-section{border-top:1px solid var(--ios-separator)}.edu-meeting-add{border:0;border-radius:14px;background:var(--ios-fill)}.edu-meeting-todos>.edu-item{background:var(--ios-fill)}/* 侧栏：iOS 半透明材质与选中胶囊 */.edu-brand-lockup{display:flex!important;flex-direction:column!important;align-items:flex-start!important;text-align:left!important;gap:0!important;min-width:0;line-height:1.12!important;height:auto!important}.edu-brand-cn{font-size:13px;font-weight:700;letter-spacing:.06em;color:inherit;white-space:nowrap;line-height:1.15;text-align:left}.edu-brand-en{font-size:9px;font-weight:600;letter-spacing:-.01em;color:rgba(17,17,19,.45);white-space:nowrap;text-transform:lowercase;line-height:1.2;text-align:center}[data-ds-dark-theme] .edu-brand-en{color:rgba(235,235,245,.45)}.edu-brand-mark{display:block;object-fit:contain}[data-ds-dark-theme] .edu-brand-mark{filter:invert(1) brightness(1.55)}[data-ds-dark-theme] .edu-brand-badge{background:#f5f5f7;color:#111}[class$="_titleGroup"]>span:first-child::after{
  content:"HARNESS";display:inline-block;margin-left:7px;padding:2px 4px;border-radius:3px;
  background:#1a1a1a;color:#fff;font-size:8px;font-weight:800;letter-spacing:.09em;
  line-height:1;vertical-align:middle;
}[data-ds-dark-theme] [class$="_titleGroup"]>span:first-child::after{background:#f5f5f7;color:#111}.edu-ask-ai{display:inline-flex;align-items:center;gap:5px;flex:0 0 auto;white-space:nowrap;color:var(--ios-blue)}.edu-ask-ai svg{width:18px;height:18px}.edu-cloud-trigger{font-size:12px;padding:7px 6px;color:var(--ios-secondary)}.edu-cloud-trigger.edu-ask-ai{color:var(--ios-blue)}.edu-cloud-label{max-width:96px}/* 弹层：iOS Sheet、菜单与 Toast */.edu-preview-modal{
  top:auto;bottom:0;left:50%;transform:translateX(-50%);
  border:0;border-radius:24px 24px 0 0;
  box-shadow:0 0 0 100vmax rgba(0,0,0,.3),0 28px 90px rgba(0,0,0,.28);
  animation:ios-sheet-up .48s cubic-bezier(.22,1,.36,1) both;
}.edu-preview-modal::before{
  content:"";position:absolute;top:8px;left:50%;transform:translateX(-50%);
  width:36px;height:5px;border-radius:3px;background:rgba(60,60,67,.24);z-index:5;
}.edu-preview-modal>.edu-row:first-child{
  padding:18px 20px 12px;margin:0;border-bottom:1px solid var(--ios-separator);
}.edu-preview-modal>.edu-row:first-child h4{font-size:17px;font-weight:600;letter-spacing:-.015em;margin:0}.edu-preview-modal>div[style*="max-height"]{padding:16px!important;background:var(--ios-bg)!important}.edu-quiz-head{padding-top:26px}@keyframes ios-sheet-up{
  from{opacity:0;transform:translate(-50%,48px) scale(.98)}
  to{opacity:1;transform:translate(-50%,0) scale(1)}
}.edu-quiz-head{border-bottom:1px solid var(--ios-separator);padding-top:22px}.edu-quiz-foot{border-top:1px solid var(--ios-separator);background:rgba(255,255,255,.9)}.edu-combo-list{
  border:0;border-radius:14px;background:rgba(255,255,255,.96);
  
  
  box-shadow:0 12px 44px rgba(0,0,0,.16),0 0 0 .5px rgba(60,60,67,.12);
  padding:6px;
  animation:ios-menu-in .24s cubic-bezier(.22,1,.36,1) both;
}@keyframes ios-menu-in{from{opacity:0;transform:translateY(-4px) scale(.985)}to{opacity:1;transform:none}}.edu-combo-item{border-radius:9px;padding:9px 10px;font-size:14px}.edu-cloud-panel{
  border:0;border-radius:18px;background:rgba(255,255,255,.9);
  
  
  box-shadow:0 20px 60px rgba(0,0,0,.18),0 0 0 .5px rgba(60,60,67,.12);
}.edu-toast{
  left:50%;right:auto;bottom:28px;transform:translate(-50%,10px);
  background:rgba(28,28,30,.86);color:#fff;border-radius:999px;
  padding:10px 18px;font-size:13px;
  
  box-shadow:0 10px 30px rgba(0,0,0,.2);
}.edu-toast.show{transform:translate(-50%,0)}/* 学情雷达与选中态 */.edu-radar .edu-radar-area{fill:rgba(0,0,0,.12);stroke:var(--ios-blue);stroke-width:1.8}.edu-radar .edu-radar-dot{fill:var(--ios-blue)}.edu-radar .edu-radar-label{fill:var(--ios-secondary);font-size:11px}.edu-radar .edu-radar-value{fill:var(--ios-blue);font-weight:600}.edu-radar-empty{
  border:0;border-radius:14px;background:var(--ios-fill);color:var(--ios-secondary);
}.edu-quiz-opt{border:0;background:var(--ios-fill);border-radius:10px;transition:background-color .18s,color .18s,transform .22s}.edu-quiz-opt:hover{background:var(--ios-fill-strong)}.edu-quiz-opt[data-active="true"]{background:var(--ios-blue);border-color:transparent;color:var(--ios-on-accent);box-shadow:0 4px 12px rgba(0,0,0,.18)}.edu-quiz-opt[data-active="true"] .edu-quiz-score{color:var(--ios-on-accent)}.edu-target-opt[data-active="true"]{background:var(--ios-blue)}.edu-report-file{border:0;background:var(--ios-fill);border-radius:14px}.edu-import-row .edu-input{background:var(--ios-fill)}/* 待办：iOS 提醒事项式行 */.edu-reminders{padding:20px 22px}.edu-reminders-head{display:flex;align-items:baseline;justify-content:space-between;gap:12px;margin-bottom:4px}.edu-reminders-head h3{font-size:22px;font-weight:700;letter-spacing:-.03em;margin:0}.edu-reminder-section{margin-top:18px}.edu-reminder-section h4{margin:0 0 4px;font-size:12px;font-weight:600;letter-spacing:.01em;color:var(--ios-secondary)}.edu-reminder-list{list-style:none;margin:0;padding:0}.edu-reminder-list>li{display:flex;align-items:flex-start;gap:12px;padding:11px 0;border-bottom:1px solid var(--ios-separator)}.edu-reminder-list>li:last-child{border-bottom:0}.edu-reminder-check{
  flex:0 0 auto;width:23px;height:23px;margin:1px 0 0;padding:0;border-radius:50%;
  border:1.5px solid rgba(60,60,67,.34);background:transparent;cursor:pointer;
  transition:border-color .2s ease,background-color .2s ease,transform .24s cubic-bezier(.22,1,.36,1);
}.edu-reminder-check:hover{border-color:var(--ios-label);background:var(--ios-fill)}.edu-reminder-check:active{transform:scale(.9)}.edu-reminder-check:focus-visible{outline:2px solid var(--ios-label);outline-offset:2px}.edu-reminder-main{flex:1 1 auto;min-width:0;display:flex;flex-direction:column;gap:2px}.edu-reminder-title{font-size:16px;line-height:1.35;font-weight:500;color:var(--ios-label);word-break:break-word}.edu-reminder-date{font-size:13.5px;line-height:1.4;color:var(--ios-secondary)}.edu-reminder-list>li[data-priority="urgent"] .edu-reminder-title{font-weight:600}.edu-reminder-note{margin:16px 0 0;font-size:12px;color:var(--ios-tertiary)}[data-ds-dark-theme] .edu-reminders{background:#000;box-shadow:0 0 0 .5px rgba(84,84,88,.5)}[data-ds-dark-theme] .edu-reminder-check{border-color:rgba(235,235,245,.34)}[data-ds-dark-theme] .edu-reminder-check:hover{border-color:#fff;background:rgba(255,255,255,.1)}/* 动效：导航推进、卡片浮入、按压缩放 */@keyframes ios-page-in{
  from{opacity:0;margin-top:8px}
  to{opacity:1;margin-top:0}
}@keyframes ios-card-in{
  from{opacity:0}
  to{opacity:1}
}.edu-body>div{animation:ios-page-in .34s cubic-bezier(.22,1,.36,1) both}/* 滚动条 */.edu-body::-webkit-scrollbar{width:10px;height:10px}.edu-body::-webkit-scrollbar-thumb{
  background:rgba(60,60,67,.2);border-radius:999px;border:3px solid transparent;background-clip:padding-box;
}.edu-body::-webkit-scrollbar-thumb:hover{background:rgba(60,60,67,.32);border:3px solid transparent;background-clip:padding-box}/* 深色：iOS 深色系统色 */[data-ds-dark-theme] .edu-page{
  --ios-bg:#000;--ios-card:#1c1c1e;--ios-fill:rgba(118,118,128,.24);
  --ios-fill-strong:rgba(118,118,128,.32);--ios-label:#fff;
  --ios-blue:#f5f5f7;--ios-blue-press:#e5e5ea;--ios-on-accent:#111111;
  --ios-green:#f5f5f7;--ios-focus:rgba(255,255,255,.24);
  --ios-secondary:rgba(235,235,245,.62);--ios-tertiary:rgba(235,235,245,.32);
  --ios-separator:rgba(84,84,88,.54);
  --edu-ink:#fff;--edu-muted:rgba(235,235,245,.62);--edu-faint:rgba(235,235,245,.32);
  --edu-line:rgba(84,84,88,.54);--edu-line-strong:rgba(84,84,88,.7);
  --edu-paper:#1c1c1e;--edu-soft:#2c2c2e;--edu-soft-strong:#3a3a3c;
  background:#000;
}[data-ds-dark-theme] .edu-card{background:#1c1c1e;box-shadow:0 0 0 .5px rgba(84,84,88,.5)}[data-ds-dark-theme] .edu-btn-primary{background:#f5f5f7;color:#111}[data-ds-dark-theme] .edu-btn-primary:hover{background:#e5e5ea}[data-ds-dark-theme] .edu-check input:checked::after{background:#111}[data-ds-dark-theme] .edu-radar .edu-radar-area{fill:rgba(255,255,255,.16)}[data-ds-dark-theme] .edu-quiz-foot{background:rgba(28,28,30,.9)}[data-ds-dark-theme] .edu-combo-list{background:rgba(44,44,46,.96)}[data-ds-dark-theme] .edu-cloud-panel{background:rgba(44,44,46,.92)}[data-ds-dark-theme] .edu-table thead th{background:#2c2c2e}[data-ds-dark-theme] .edu-table tbody th{background:#242426}[data-ds-dark-theme] .edu-toast{background:rgba(58,58,60,.92)}[data-ds-dark-theme] .edu-segment>button[data-active="true"]{background:#48484a;color:#fff;box-shadow:0 1px 3px rgba(0,0,0,.4)}[data-ds-dark-theme] .edu-cloud-trigger{color:rgba(235,235,245,.6)}[data-ds-dark-theme] .edu-cloud-trigger.edu-ask-ai{color:#fff}/* 无边框桌面壳：18px 外框圆角 + DSH 式顶栏 */#edu-titlebar{
  position:fixed;top:0;left:0;right:0;height:40px;z-index:2147483000;
  display:flex;align-items:center;gap:2px;padding:0 0 0 12px;box-sizing:border-box;
  background:rgba(250,250,252,.78);
  
  border-bottom:.5px solid rgba(60,60,67,.16);
  border-radius:8px 8px 0 0;
  font-family:-apple-system,BlinkMacSystemFont,"SF Pro Text","PingFang SC","Microsoft YaHei",sans-serif;
  color:#1c1c1e;user-select:none;
}[data-ds-dark-theme] #edu-titlebar{background:rgba(28,28,30,.8);border-bottom-color:rgba(84,84,88,.54);color:#fff}#edu-titlebar .etb-brand{display:flex;align-items:center;gap:6px;flex:0 0 auto;padding-right:8px}#edu-titlebar .etb-brand svg{width:19px;height:19px;color:inherit}#edu-titlebar .etb-word{font-size:13px;font-weight:700;letter-spacing:-.03em;white-space:nowrap}#edu-titlebar .etb-badge{font-size:7px;font-weight:800;letter-spacing:.06em;padding:2px 3px;border-radius:3px;background:#1c1c1e;color:#fff}[data-ds-dark-theme] #edu-titlebar .etb-badge{background:#f5f5f7;color:#111}#edu-titlebar .etb-menus{display:flex;align-items:center;gap:1px;flex:0 0 auto}#edu-titlebar .etb-menu-btn{
  border:0;background:transparent;color:inherit;font:inherit;font-size:12px;
  padding:5px 8px;border-radius:6px;cursor:default;
}#edu-titlebar .etb-menu-btn:hover{background:rgba(118,118,128,.14)}#edu-titlebar .etb-drag{flex:1 1 auto;height:100%;min-width:20px}#edu-titlebar .etb-win{display:flex;align-items:center;flex:0 0 auto;height:40px}#edu-titlebar .etb-win button{
  width:46px;height:40px;border:0;background:transparent;color:inherit;
  display:grid;place-items:center;padding:0;cursor:default;
}#edu-titlebar .etb-win button:hover{background:rgba(118,118,128,.14)}#edu-titlebar .etb-win button[data-win="close"]:hover{background:#e81123;color:#fff}.etb-popover{
  position:fixed;z-index:2147483001;min-width:168px;padding:5px;
  border-radius:12px;background:rgba(255,255,255,.96);
  
  box-shadow:0 16px 44px rgba(0,0,0,.18),0 0 0 .5px rgba(60,60,67,.12);
  font-family:-apple-system,BlinkMacSystemFont,"SF Pro Text","PingFang SC","Microsoft YaHei",sans-serif;
  font-size:13px;color:#1c1c1e;
}[data-ds-dark-theme] .etb-popover{background:rgba(44,44,46,.96);color:#fff;box-shadow:0 16px 44px rgba(0,0,0,.4),0 0 0 .5px rgba(84,84,88,.6)}.etb-popover button{display:block;width:100%;text-align:left;border:0;background:transparent;color:inherit;font:inherit;padding:7px 10px;border-radius:7px;cursor:default}.etb-popover button:hover{background:rgba(118,118,128,.16)}@media (max-width:760px){
  .edu-body{padding:16px 16px 40px}
  .edu-preview-modal{left:0;bottom:0;width:100%;max-height:92vh;border-radius:24px 24px 0 0;transform:none;animation:ios-sheet-mobile .46s cubic-bezier(.22,1,.36,1) both}
  @keyframes ios-sheet-mobile{from{opacity:0;transform:translateY(60px)}to{opacity:1;transform:none}}
}/* ===== 参考工业控制台：浅灰玻璃、黑色字重、少量红色状态点 ===== */.edu-page{
  --ref-red:#D71019;
  --ref-ink:#111214;
  --ref-muted:rgba(17,18,20,.52);
  --ref-line:rgba(17,18,20,.08);
  background:
    radial-gradient(120% 90% at 78% 12%,rgba(255,255,255,.62),transparent 58%),
    radial-gradient(80% 70% at 8% 100%,rgba(255,255,255,.48),transparent 68%),
    linear-gradient(145deg,#e6e9eb 0%,#d9dde0 50%,#eef0f2 100%);
}.edu-page::before{
  content:"";position:fixed;inset:-12%;z-index:0;pointer-events:none;
  background:
    radial-gradient(34% 46% at 66% 38%,rgba(255,255,255,.58),transparent 70%),
    radial-gradient(26% 34% at 72% 60%,rgba(120,128,136,.20),transparent 72%);
  
}.edu-body{position:relative;z-index:1}.edu-card{
  border:1px solid rgba(255,255,255,.9);
  border-radius:16px;
  background:rgba(255,255,255,.74);
  box-shadow:0 26px 48px -30px rgba(15,23,42,.30),inset 0 1px 0 rgba(255,255,255,.9);
  color:var(--ref-ink);
}.edu-card h3{font-size:15px;font-weight:650;letter-spacing:-.012em;color:var(--ref-ink)}.edu-card h4{font-size:12px;font-weight:600;color:var(--ref-muted);letter-spacing:.03em}.edu-meta{font-size:11.5px;letter-spacing:.01em;color:var(--ref-muted);font-variant-numeric:tabular-nums}.edu-field>span{font-size:11px;font-weight:500;letter-spacing:.035em;color:var(--ref-muted)}.edu-input,.edu-select{
  background:rgba(255,255,255,.55);
  border:1px solid rgba(255,255,255,.75);
  border-radius:10px;color:var(--ref-ink);
}.edu-input:focus,.edu-select:focus{background:#fff;border-color:rgba(17,18,20,.18);box-shadow:0 0 0 3.5px rgba(17,18,20,.08)}.edu-btn{
  background:rgba(255,255,255,.6);border:1px solid rgba(255,255,255,.8);
  border-radius:9px;color:var(--ref-ink);box-shadow:inset 0 1px 0 rgba(255,255,255,.7);
}.edu-btn:hover{background:rgba(255,255,255,.82);border-color:rgba(255,255,255,.9)}.edu-btn-primary{background:#111214;border-color:#111214;color:#fff;box-shadow:0 12px 24px -14px rgba(0,0,0,.55)}.edu-btn-primary:hover{background:#000;border-color:#000}.edu-tag{
  background:rgba(255,255,255,.58);border:1px solid rgba(17,18,20,.08);
  color:var(--ref-muted);font-size:10px;letter-spacing:.02em;
}.edu-item[data-active="true"]{background:rgba(255,255,255,.72);color:var(--ref-ink);box-shadow:inset 3px 0 0 var(--ref-red)}.edu-file{background:rgba(255,255,255,.44);border:1px solid rgba(255,255,255,.7);border-radius:12px}.edu-table-wrap{background:rgba(255,255,255,.48);box-shadow:none;border:1px solid rgba(255,255,255,.68)}.edu-table thead th{background:transparent;color:var(--ref-muted);font-size:10.5px;letter-spacing:.05em;font-weight:500}.edu-table tbody th{background:rgba(255,255,255,.34);color:var(--ref-muted)}.edu-table th,.edu-table td{border-bottom-color:rgba(17,18,20,.075)}.edu-radar .edu-radar-area{fill:rgba(229,72,77,.10);stroke:#111214}.edu-radar .edu-radar-dot{fill:var(--ref-red)}.edu-radar .edu-radar-value{fill:var(--ref-red)}#edu-titlebar{background:rgba(255,255,255,.62);border-bottom:1px solid rgba(17,18,20,.06)}.edu-reminder-list>li[data-priority="urgent"] .edu-reminder-check{border-color:var(--ref-red)}.edu-reminder-list>li[data-priority="urgent"] .edu-reminder-date{color:var(--ref-red)}.edu-reminders{background:rgba(255,255,255,.62)}[data-ds-dark-theme] .edu-page{
  background:
    radial-gradient(120% 90% at 78% 12%,rgba(70,74,78,.25),transparent 58%),
    linear-gradient(145deg,#161719 0%,#0d0e10 55%,#191a1c 100%);
}[data-ds-dark-theme] .edu-card{background:rgba(28,29,31,.66);border-color:rgba(255,255,255,.08);box-shadow:0 28px 50px -32px rgba(0,0,0,.7)}[data-ds-dark-theme] .edu-input,[data-ds-dark-theme] .edu-select{background:rgba(255,255,255,.06);border-color:rgba(255,255,255,.1)}[data-ds-dark-theme] .edu-btn{background:rgba(255,255,255,.08);border-color:rgba(255,255,255,.1);color:#fff}[data-ds-dark-theme] .edu-btn-primary{background:#f5f5f7;border-color:#f5f5f7;color:#111}[data-ds-dark-theme] .edu-btn-primary:hover{background:#fff;border-color:#fff}[data-ds-dark-theme] .edu-table-wrap{background:rgba(28,29,31,.55);border-color:rgba(255,255,255,.08)}[data-ds-dark-theme] .edu-table thead th{background:transparent}[data-ds-dark-theme] #edu-titlebar{background:rgba(28,29,31,.7);border-bottom-color:rgba(255,255,255,.08)}[data-ds-dark-theme] .edu-reminders{background:rgba(28,29,31,.72)}/* ===== 浮动深色侧栏：WorkBuddy 式独立圆角面板 ===== *//* 问 AI：与备课同级，会话作为子区 */.edu-new-chat{
  width:26px;height:26px;border:1px solid rgba(255,226,229,.18);border-radius:8px;
  background:rgba(255,235,238,.06);color:rgba(250,235,238,.75);
  font:16px/1 -apple-system,BlinkMacSystemFont,"SF Pro Text","PingFang SC",sans-serif;
  display:grid;place-items:center;cursor:pointer;
}.edu-new-chat:hover{background:rgba(255,235,238,.16);color:#fff}/* 左下角：账户 + 通知 + 设置 */.edu-account-name{font-size:12.5px;font-weight:500;color:#fff4f5;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.edu-account-school{font-size:10px;color:rgba(250,235,238,.46);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}/* ===== 64px 圆角、收起侧栏让位、明暗渐变底色 ===== */#edu-titlebar{
  height:64px!important;
  border-radius:64px 64px 0 0!important;
}#edu-titlebar .etb-win,
#edu-titlebar .etb-win button{height:64px!important}/* ===== 冷白 / 银灰 / 正红 + 毛玻璃 ===== */.edu-page{
  --ref-red:#D71019;
  --ref-ink:#111214;
  --ref-muted:rgba(17,17,19,.52);
  background:
    radial-gradient(65% 52% at 78% 6%,rgba(255,255,255,.92),transparent 62%),
    radial-gradient(50% 58% at 70% 48%,rgba(188,187,191,.52),transparent 70%),
    radial-gradient(38% 42% at 8% 96%,rgba(160,162,168,.32),transparent 72%),
    radial-gradient(32% 36% at 92% 82%,rgba(215,16,25,.055),transparent 72%),
    linear-gradient(145deg,#f2f3f4 0%,#e1e4e7 48%,#eceef0 100%);
}.edu-page::before{
  background:
    radial-gradient(34% 44% at 62% 36%,rgba(255,255,255,.82),transparent 70%),
    radial-gradient(26% 36% at 72% 62%,rgba(170,173,178,.44),transparent 72%),
    radial-gradient(18% 22% at 88% 18%,rgba(215,16,25,.05),transparent 70%);
}.edu-page::after{
  content:"";position:fixed;inset:0;z-index:0;pointer-events:none;opacity:.035;
  background-image:radial-gradient(rgba(17,17,19,.65) .55px,transparent .6px);
  background-size:3px 3px;
}.edu-card{
  position:relative;isolation:isolate;
  background:rgba(255,255,255,.36);
  border:1px solid rgba(255,255,255,.68);
  box-shadow:0 28px 58px -32px rgba(40,42,45,.34),inset 0 1px 0 rgba(255,255,255,.9);
}.edu-card::before{
  content:"";position:absolute;inset:0;border-radius:inherit;pointer-events:none;z-index:-1;
  background:linear-gradient(135deg,rgba(255,255,255,.5),rgba(255,255,255,.12));
  
  
}.edu-card h3,.edu-card h4{color:#111214}.edu-meta,.edu-field>span{color:rgba(17,17,19,.52)}.edu-input,.edu-select{
  background:rgba(255,255,255,.38);
  border:1px solid rgba(255,255,255,.7);
  color:#111214;
}.edu-input:focus,.edu-select:focus{background:rgba(255,255,255,.64);border-color:rgba(188,187,191,.8);box-shadow:0 0 0 3.5px rgba(215,16,25,.08)}.edu-btn{
  background:rgba(255,255,255,.38);border:1px solid rgba(255,255,255,.68);color:#111214;
  box-shadow:inset 0 1px 0 rgba(255,255,255,.75);
  
}.edu-btn:hover{background:rgba(255,255,255,.58);border-color:rgba(188,187,191,.7)}.edu-btn-primary{background:#D71019;border-color:#D71019;color:#fff;box-shadow:0 14px 28px -16px rgba(215,16,25,.6)}.edu-btn-primary:hover{background:#b80d15;border-color:#b80d15}.edu-tag{background:rgba(255,255,255,.36);border-color:rgba(188,187,191,.5);color:#5f6064}.edu-item[data-active="true"]{background:rgba(255,255,255,.5);color:#111214;box-shadow:inset 3px 0 0 #D71019}.edu-table-wrap{
  background:rgba(255,255,255,.32);border-color:rgba(255,255,255,.6);
  
}.edu-table thead th{color:rgba(17,17,19,.5)}.edu-table th,.edu-table td{border-bottom-color:rgba(188,187,191,.38)}.edu-reminders{
  background:rgba(255,255,255,.36);
  
}.edu-radar .edu-radar-area{fill:rgba(215,16,25,.09);stroke:#111214}.edu-radar .edu-radar-dot,.edu-radar .edu-radar-value{fill:#D71019}.edu-preview-modal{
  background:rgba(255,255,255,.55)!important;border:1px solid rgba(255,255,255,.72);
  
  box-shadow:0 30px 80px -28px rgba(30,32,35,.45);
}.etb-popover,.edu-cloud-panel,.edu-combo-list{
  background:rgba(235,236,238,.62)!important;
  
  border:1px solid rgba(255,255,255,.7);
}.edu-segment{background:rgba(255,255,255,.3);}.edu-reminder-list>li[data-priority="urgent"] .edu-reminder-check{border-color:#D71019}.edu-reminder-list>li[data-priority="urgent"] .edu-reminder-date{color:#D71019}.edu-reminder-list>li[data-done="true"] .edu-reminder-title{text-decoration:line-through;color:rgba(17,17,19,.38)}.edu-reminder-list>li[data-done="true"] .edu-reminder-date{color:rgba(17,17,19,.32)}.edu-reminder-list>li[data-done="true"] .edu-reminder-check{background:#D71019;border-color:#D71019;position:relative}.edu-reminder-list>li[data-done="true"] .edu-reminder-check::after{content:"";position:absolute;left:7px;top:4px;width:5px;height:9px;border:solid #fff;border-width:0 1.5px 1.5px 0;transform:rotate(45deg)}/* 侧栏：冷白玻璃 + 正红选中 */#edu-titlebar{
  background:rgba(235,236,238,.55)!important;
  border-bottom:1px solid rgba(188,187,191,.45)!important;
  
}#edu-titlebar .etb-menu-btn:hover,#edu-titlebar .etb-win button:hover{background:rgba(255,255,255,.45)}#edu-titlebar .etb-win button[data-win="close"]:hover{background:#D71019;color:#fff}.uV2eYG_card{
  background:rgba(255,255,255,.38)!important;
  border:1px solid rgba(255,255,255,.7)!important;
  border-radius:64px!important;
  box-shadow:0 24px 54px -30px rgba(40,42,45,.3),inset 0 1px 0 rgba(255,255,255,.85)!important;
  
}.uV2eYG_primary{background:#D71019!important;color:#fff!important;border-radius:64px!important;box-shadow:0 10px 22px -12px rgba(215,16,25,.58)!important}.uV2eYG_primary:hover{background:#b80d15!important}.uV2eYG_primary svg{color:#fff!important}.pXSMma_previewBadge{background:rgba(215,16,25,.1)!important;color:#D71019!important;border:1px solid rgba(215,16,25,.16)!important}/* 深色模式：冷灰玻璃 */[data-ds-dark-theme] .edu-page{
  background:
    radial-gradient(70% 55% at 80% 8%,rgba(90,93,98,.28),transparent 62%),
    radial-gradient(48% 58% at 8% 94%,rgba(188,187,191,.12),transparent 68%),
    linear-gradient(145deg,#181a1c 0%,#111214 50%,#191b1d 100%);
}[data-ds-dark-theme] .edu-page::after{background-image:radial-gradient(rgba(255,255,255,.38) .55px,transparent .6px);opacity:.05}[data-ds-dark-theme] .edu-card{background:rgba(30,32,35,.38);border-color:rgba(255,255,255,.09);box-shadow:0 26px 54px -32px rgba(0,0,0,.7)}[data-ds-dark-theme] .edu-card h3,[data-ds-dark-theme] .edu-card h4{color:#f5f5f7}[data-ds-dark-theme] .edu-meta,[data-ds-dark-theme] .edu-field>span{color:rgba(235,235,245,.55)}[data-ds-dark-theme] .edu-input,[data-ds-dark-theme] .edu-select{background:rgba(255,255,255,.06);border-color:rgba(255,255,255,.1);color:#fff}[data-ds-dark-theme] .edu-btn{background:rgba(255,255,255,.07);border-color:rgba(255,255,255,.1);color:#fff}[data-ds-dark-theme] .edu-tag{background:rgba(255,255,255,.08);border-color:rgba(255,255,255,.12);color:rgba(235,235,245,.7)}[data-ds-dark-theme] .edu-table-wrap{background:rgba(30,32,35,.35);border-color:rgba(255,255,255,.08)}[data-ds-dark-theme] .edu-table thead th{color:rgba(235,235,245,.55)}[data-ds-dark-theme] .edu-table th,[data-ds-dark-theme] .edu-table td{border-bottom-color:rgba(255,255,255,.08)}[data-ds-dark-theme] .edu-preview-modal{background:rgba(30,32,35,.6)!important;border-color:rgba(255,255,255,.1)}[data-ds-dark-theme] .etb-popover,[data-ds-dark-theme] .edu-cloud-panel,[data-ds-dark-theme] .edu-combo-list{background:rgba(30,32,35,.72)!important;border-color:rgba(255,255,255,.1)}[data-ds-dark-theme] #edu-titlebar{background:rgba(28,30,32,.55)!important;border-bottom-color:rgba(255,255,255,.1)!important}[data-ds-dark-theme] .uV2eYG_card{background:rgba(30,32,35,.46)!important;border-color:rgba(255,255,255,.1)!important}[data-ds-dark-theme] .pXSMma_previewBadge{background:rgba(215,16,25,.18)!important;color:#ff8b91!important;border-color:rgba(215,16,25,.28)!important}/* ===== WWDC25 Liquid Glass：超薄光学玻璃，无模糊/无磨砂 ===== */.edu-page{
  font-family:-apple-system,BlinkMacSystemFont,"SF Pro Display","SF Pro Text","PingFang SC","Microsoft YaHei",sans-serif;
  background:
    linear-gradient(118deg,rgba(255,255,255,0) 16%,rgba(188,187,191,.2) 46%,rgba(255,255,255,0) 72%),
    linear-gradient(155deg,#eef1f3 0%,#e2e6e9 52%,#eceef1 100%);
}.edu-page::before,.edu-page::after{display:none!important}.edu-card{
  background:
    linear-gradient(110deg,rgba(255,255,255,.34),rgba(255,255,255,.04) 36%,rgba(255,255,255,.14) 66%,rgba(255,255,255,.3));
  background-size:230% 100%;
  border:1px solid rgba(255,255,255,.86);
  box-shadow:
    0 18px 48px -32px rgba(30,32,35,.26),
    inset 0 1px 0 rgba(255,255,255,.98),
    inset 0 -1px 0 rgba(255,255,255,.34),
    inset 0 0 0 1px rgba(167,169,174,.14);
  animation:lg-flow 24s ease-in-out infinite alternate;
}.edu-card::before{display:none!important}.edu-card::after{
  content:"";position:absolute;inset:0;border-radius:inherit;padding:1px;pointer-events:none;
  background:linear-gradient(135deg,rgba(215,16,25,.1),rgba(255,255,255,0) 20%,rgba(255,255,255,.36) 50%,rgba(255,255,255,0) 78%,rgba(80,140,215,.08));
  -webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);
  -webkit-mask-composite:xor;mask-composite:exclude;
}@keyframes lg-flow{from{background-position:0% 50%}to{background-position:100% 50%}}.edu-card h3,.edu-card h4{color:#111214}.edu-meta,.edu-field>span{color:rgba(17,17,19,.5)}.edu-input,.edu-select{
  background:linear-gradient(145deg,rgba(255,255,255,.38),rgba(255,255,255,.12));
  border:1px solid rgba(255,255,255,.74);
  color:#111214;
  box-shadow:inset 0 1px 0 rgba(255,255,255,.7),0 1px 2px rgba(30,32,35,.04);
}.edu-input:focus,.edu-select:focus{background:linear-gradient(145deg,rgba(255,255,255,.6),rgba(255,255,255,.25));border-color:rgba(255,255,255,.9);box-shadow:0 0 0 3px rgba(17,17,19,.06),inset 0 1px 0 rgba(255,255,255,.9)}.edu-btn{
  background:linear-gradient(145deg,rgba(255,255,255,.4),rgba(255,255,255,.14));
  border:1px solid rgba(255,255,255,.76);color:#111214;
  box-shadow:inset 0 1px 0 rgba(255,255,255,.8),0 2px 6px rgba(30,32,35,.05);
}.edu-btn:hover{background:linear-gradient(145deg,rgba(255,255,255,.58),rgba(255,255,255,.24));border-color:rgba(255,255,255,.9)}.edu-btn-primary{background:#D71019;border-color:rgba(255,255,255,.24);color:#fff;box-shadow:0 12px 26px -14px rgba(215,16,25,.5),inset 0 1px 0 rgba(255,255,255,.26)}.edu-btn-primary:hover{background:#bf0e17;border-color:rgba(255,255,255,.28)}.edu-tag{background:linear-gradient(145deg,rgba(255,255,255,.4),rgba(255,255,255,.12));border-color:rgba(255,255,255,.7);color:#5d5e62}.edu-item[data-active="true"]{background:rgba(255,255,255,.44);color:#111214;box-shadow:inset 3px 0 0 #D71019}.edu-table-wrap{
  background:linear-gradient(145deg,rgba(255,255,255,.32),rgba(255,255,255,.05));
  border-color:rgba(255,255,255,.72);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.8),0 1px 2px rgba(30,32,35,.04);
}.edu-table thead th{color:rgba(17,17,19,.46)}.edu-table th,.edu-table td{border-bottom-color:rgba(167,169,174,.24)}.edu-reminders{background:linear-gradient(145deg,rgba(255,255,255,.32),rgba(255,255,255,.06));box-shadow:inset 0 1px 0 rgba(255,255,255,.8),0 18px 40px -32px rgba(30,32,35,.2)}.edu-radar .edu-radar-area{fill:rgba(215,16,25,.07);stroke:#111214}.edu-radar .edu-radar-dot,.edu-radar .edu-radar-value{fill:#D71019}.edu-preview-modal{
  background:linear-gradient(160deg,rgba(255,255,255,.68),rgba(242,244,246,.36))!important;
  border:1px solid rgba(255,255,255,.8);
  box-shadow:0 30px 80px -34px rgba(30,32,35,.4),inset 0 1px 0 rgba(255,255,255,.9);
}.etb-popover,.edu-cloud-panel,.edu-combo-list{
  background:linear-gradient(160deg,rgba(255,255,255,.7),rgba(240,242,244,.38))!important;
  border:1px solid rgba(255,255,255,.8);
  box-shadow:0 18px 50px -30px rgba(30,32,35,.3),inset 0 1px 0 rgba(255,255,255,.9);
}.edu-segment{background:linear-gradient(145deg,rgba(255,255,255,.32),rgba(255,255,255,.1));border:1px solid rgba(255,255,255,.55)}.edu-switch{background:linear-gradient(145deg,rgba(255,255,255,.34),rgba(255,255,255,.12))!important;box-shadow:inset 0 1px 2px rgba(30,32,35,.08),0 1px 0 rgba(255,255,255,.7)}.edu-reminder-list>li[data-priority="urgent"] .edu-reminder-check{border-color:#D71019}.edu-reminder-list>li[data-priority="urgent"] .edu-reminder-date{color:#D71019}.edu-reminder-list>li[data-done="true"] .edu-reminder-title{text-decoration:line-through;color:rgba(17,17,19,.38)}.edu-reminder-list>li[data-done="true"] .edu-reminder-date{color:rgba(17,17,19,.32)}.edu-reminder-list>li[data-done="true"] .edu-reminder-check{background:#D71019;border-color:#D71019;position:relative}.edu-reminder-list>li[data-done="true"] .edu-reminder-check::after{content:"";position:absolute;left:7px;top:4px;width:5px;height:9px;border:solid #fff;border-width:0 1.5px 1.5px 0;transform:rotate(45deg)}#edu-titlebar{
  background:linear-gradient(180deg,rgba(255,255,255,.5),rgba(236,238,241,.1))!important;
  border-bottom:1px solid rgba(167,169,174,.24)!important;
  box-shadow:inset 0 -1px 0 rgba(255,255,255,.55);
}#edu-titlebar .etb-menu-btn:hover,#edu-titlebar .etb-win button:hover{background:rgba(255,255,255,.45)}#edu-titlebar .etb-win button[data-win="close"]:hover{background:#D71019;color:#fff}.uV2eYG_card{
  background:linear-gradient(120deg,rgba(255,255,255,.4),rgba(255,255,255,.06) 44%,rgba(255,255,255,.26))!important;
  border:1px solid rgba(255,255,255,.82)!important;
  border-radius:64px!important;
  box-shadow:0 18px 46px -30px rgba(30,32,35,.28),inset 0 1px 0 rgba(255,255,255,.92),inset 0 -1px 0 rgba(255,255,255,.3)!important;
}.uV2eYG_primary{background:#D71019!important;color:#fff!important;border-radius:64px!important;box-shadow:0 10px 22px -12px rgba(215,16,25,.48),inset 0 1px 0 rgba(255,255,255,.25)!important}.uV2eYG_primary:hover{background:#bf0e17!important}.uV2eYG_primary svg{color:#fff!important}.pXSMma_previewBadge{background:rgba(215,16,25,.09)!important;color:#D71019!important;border:1px solid rgba(215,16,25,.16)!important}@supports (color: color(display-p3 1 1 1)){
  .edu-card{
    background:
      linear-gradient(110deg,color(display-p3 1 1 1 / .5),color(display-p3 .92 .94 .96 / .08) 34%,color(display-p3 1 1 1 / .24) 64%,color(display-p3 .97 .98 1 / .46));
    background-size:230% 100%;
  }
  .edu-card::after{
    background:linear-gradient(135deg,color(display-p3 1 .5 .55 / .12),color(display-p3 1 1 1 / 0) 20%,color(display-p3 1 1 1 / .4) 50%,color(display-p3 1 1 1 / 0) 78%,color(display-p3 .55 .72 1 / .1));
  }
}@media (dynamic-range:high){
  .edu-card{box-shadow:0 18px 48px -32px rgba(30,32,35,.2),inset 0 1px 0 rgba(255,255,255,1),inset 0 -1px 0 rgba(255,255,255,.38),inset 0 0 0 1px rgba(255,255,255,.18)}
}@media (prefers-reduced-motion:reduce){
  .edu-card{animation:none}
}[data-ds-dark-theme] .edu-page{
  background:
    radial-gradient(65% 50% at 78% 0%,rgba(80,84,88,.22),transparent 70%),
    linear-gradient(155deg,#181a1c 0%,#111214 54%,#191b1d 100%);
}[data-ds-dark-theme] .edu-card{
  background:linear-gradient(110deg,rgba(255,255,255,.1),rgba(255,255,255,.02) 36%,rgba(255,255,255,.06) 66%,rgba(255,255,255,.1));
  background-size:230% 100%;
  border-color:rgba(255,255,255,.12);
  box-shadow:0 18px 48px -32px rgba(0,0,0,.6),inset 0 1px 0 rgba(255,255,255,.14),inset 0 -1px 0 rgba(255,255,255,.04);
}[data-ds-dark-theme] .edu-card h3,[data-ds-dark-theme] .edu-card h4{color:#f5f5f7}[data-ds-dark-theme] .edu-meta,[data-ds-dark-theme] .edu-field>span{color:rgba(235,235,245,.55)}[data-ds-dark-theme] .edu-input,[data-ds-dark-theme] .edu-select{background:linear-gradient(145deg,rgba(255,255,255,.08),rgba(255,255,255,.02));border-color:rgba(255,255,255,.14);color:#fff}[data-ds-dark-theme] .edu-btn{background:linear-gradient(145deg,rgba(255,255,255,.1),rgba(255,255,255,.03));border-color:rgba(255,255,255,.14);color:#fff}[data-ds-dark-theme] .edu-tag{background:rgba(255,255,255,.07);border-color:rgba(255,255,255,.12);color:rgba(235,235,245,.7)}[data-ds-dark-theme] .edu-table-wrap{background:linear-gradient(145deg,rgba(255,255,255,.08),rgba(255,255,255,.02));border-color:rgba(255,255,255,.12)}[data-ds-dark-theme] .edu-table thead th{color:rgba(235,235,245,.55)}[data-ds-dark-theme] .edu-table tbody th{background:transparent!important;color:rgba(235,235,245,.62)!important}[data-ds-dark-theme] .edu-table th,[data-ds-dark-theme] .edu-table td{border-bottom-color:rgba(255,255,255,.07)}[data-ds-dark-theme] .edu-preview-modal{background:linear-gradient(160deg,rgba(30,32,35,.78),rgba(20,21,23,.48))!important;border-color:rgba(255,255,255,.12)}[data-ds-dark-theme] .etb-popover,[data-ds-dark-theme] .edu-cloud-panel,[data-ds-dark-theme] .edu-combo-list{background:linear-gradient(160deg,rgba(34,36,39,.86),rgba(22,24,26,.6))!important;border-color:rgba(255,255,255,.12)}[data-ds-dark-theme] #edu-titlebar{background:linear-gradient(180deg,rgba(255,255,255,.09),rgba(255,255,255,.02))!important;border-bottom-color:rgba(255,255,255,.1)!important}[data-ds-dark-theme] .uV2eYG_card{background:linear-gradient(120deg,rgba(255,255,255,.1),rgba(255,255,255,.02) 44%,rgba(255,255,255,.07))!important;border-color:rgba(255,255,255,.13)!important}[data-ds-dark-theme] .pXSMma_previewBadge{background:rgba(215,16,25,.16)!important;color:#ff8d93!important;border-color:rgba(215,16,25,.24)!important}/* ===== 整块半透明底色：侧栏与内容框都浮在它上面 ===== */#edu-titlebar{
  background:transparent!important;
  border-bottom:0!important;
  box-shadow:none!important;
}/* 待办分类、学生二级菜单、资源库检索优先 */.edu-todo-add{margin-top:10px;padding:12px;border:1px solid rgba(255,255,255,.75);border-radius:28px;background:linear-gradient(145deg,rgba(255,255,255,.4),rgba(255,255,255,.1))}.edu-todo-add .edu-input,.edu-todo-add .edu-select{min-height:38px}.edu-todo-add .edu-btn{margin-top:8px}.edu-subtabs{display:flex;gap:4px;padding:4px;border:1px solid rgba(255,255,255,.7);border-radius:64px;background:linear-gradient(145deg,rgba(255,255,255,.38),rgba(255,255,255,.1));margin-bottom:10px}.edu-subtabs button{border:0;background:transparent;color:rgba(17,17,19,.58);font:inherit;font-size:13px;padding:7px 16px;border-radius:64px;cursor:pointer}.edu-subtabs button[data-active="true"]{background:#D71019;color:#fff;box-shadow:0 8px 18px -12px rgba(215,16,25,.5)}.edu-point-row{display:flex;align-items:flex-start;gap:8px;width:100%}.edu-point-row .edu-check{flex:1 1 auto;min-width:0}.edu-point-edit{flex:0 0 auto;width:26px;height:26px;border:1px solid rgba(255,255,255,.7);border-radius:50%;background:rgba(255,255,255,.35);color:rgba(17,17,19,.55);display:grid;place-items:center;cursor:pointer}.edu-point-edit:hover{background:rgba(255,255,255,.6);color:#111214}.edu-point-edit-row{display:flex;align-items:center;gap:6px;width:100%}.edu-point-edit-row .edu-input{flex:1 1 auto;min-height:34px}.edu-knowledge{display:flex;flex-direction:column;gap:16px;width:100%;max-width:980px;margin:0 auto}.edu-knowledge-hero{position:relative;padding:36px 38px 30px;border:1px solid rgba(255,255,255,.86);border-radius:64px;background:linear-gradient(120deg,rgba(255,255,255,.48),rgba(255,255,255,.1) 48%,rgba(255,255,255,.3));box-shadow:0 18px 48px -34px rgba(30,32,35,.28),inset 0 1px 0 rgba(255,255,255,.95)}.edu-knowledge-hero h2{font-size:28px;line-height:1.15;letter-spacing:-.035em;margin:0 0 6px;color:#111214}.edu-knowledge-hero>p{margin:0 0 22px}.edu-knowledge-search{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.edu-knowledge-search .edu-input{flex:1 1 300px;min-height:52px;font-size:16px;padding-left:18px}.edu-knowledge-tools{display:flex;gap:8px;position:absolute;top:24px;right:24px}.edu-knowledge-tool{display:inline-flex;align-items:center;gap:7px;border:1px solid rgba(255,255,255,.78);border-radius:64px;background:linear-gradient(145deg,rgba(255,255,255,.42),rgba(255,255,255,.14));color:#111214;font:inherit;font-size:12px;padding:8px 13px;cursor:pointer;box-shadow:inset 0 1px 0 rgba(255,255,255,.8)}.edu-knowledge-tool:hover{background:rgba(255,255,255,.6)}.edu-knowledge-results{max-width:980px;margin:0 auto;width:100%}.edu-dialog-backdrop{position:fixed;inset:0;z-index:2147483200;display:grid;place-items:center;padding:24px;background:rgba(17,18,20,.2)}.edu-dialog{width:min(620px,94vw);max-height:82vh;overflow:auto;padding:24px;border:1px solid rgba(255,255,255,.86);border-radius:64px;background:linear-gradient(160deg,rgba(255,255,255,.8),rgba(242,244,246,.5));box-shadow:0 30px 80px -34px rgba(30,32,35,.4),inset 0 1px 0 rgba(255,255,255,.95)}.edu-dialog-head{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:14px}.edu-dialog-head h3{margin:0;font-size:17px}.edu-dialog-close{width:34px;height:34px;border:0;border-radius:50%;background:rgba(255,255,255,.5);color:#111214;font-size:20px;line-height:1;cursor:pointer}.edu-dialog-body{display:flex;flex-direction:column;gap:8px}[data-ds-dark-theme] .edu-knowledge-hero,[data-ds-dark-theme] .edu-dialog{background:linear-gradient(120deg,rgba(255,255,255,.1),rgba(255,255,255,.02) 48%,rgba(255,255,255,.07));border-color:rgba(255,255,255,.12)}[data-ds-dark-theme] .edu-knowledge-hero h2,[data-ds-dark-theme] .edu-dialog-head h3{color:#f5f5f7}[data-ds-dark-theme] .edu-knowledge-tool,[data-ds-dark-theme] .edu-subtabs{border-color:rgba(255,255,255,.12);background:rgba(255,255,255,.06);color:#fff}[data-ds-dark-theme] .edu-subtabs button{color:rgba(235,235,245,.6)}[data-ds-dark-theme] .edu-dialog-close{background:rgba(255,255,255,.08);color:#fff}@media (max-width:820px){
  .edu-knowledge-tools{position:static;margin-top:12px}
  .edu-knowledge-hero{padding:24px}
  .edu-knowledge-search .edu-input{flex-basis:100%}
}/* ---- Motion: iOS-like spring, press and reveal ---- */:root{
  --edu-spring:cubic-bezier(.22,1,.36,1);
  --edu-spring-soft:cubic-bezier(.32,.72,0,1);
  --edu-pop:cubic-bezier(.34,1.56,.64,1);
  --edu-ease:cubic-bezier(.4,0,.2,1);
  --edu-fast:160ms;
  --edu-mid:260ms;
  --edu-slow:420ms;
}@keyframes edu-page-enter{from{opacity:0;transform:translateY(10px) scale(.996)}to{opacity:1;transform:none}}@keyframes edu-nav-pop{0%{transform:scale(.965)}55%{transform:scale(1.018)}100%{transform:scale(1)}}@keyframes edu-backdrop-in{from{opacity:0}to{opacity:1}}@keyframes edu-dialog-in{from{opacity:0;transform:translateY(14px) scale(.97)}to{opacity:1;transform:none}}@keyframes edu-rise{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}@keyframes edu-check-pop{0%{transform:scale(.82)}60%{transform:scale(1.08)}100%{transform:scale(1)}}.edu-page{animation:edu-page-enter var(--edu-slow) var(--edu-spring) both}.edu-nav-icon .edu-icon-outline,.edu-nav-icon .edu-icon-filled{
  transform-box:fill-box;transform-origin:center;
  transition:opacity var(--edu-mid) var(--edu-ease),transform var(--edu-slow) var(--edu-spring);
}.edu-nav-icon .edu-icon-filled{opacity:0;transform:scale(.62)}.edu-btn:hover{transform:translateY(-1px)}.edu-btn:active{transform:scale(.96);transition-duration:var(--edu-fast)}.edu-btn-primary:hover{box-shadow:0 12px 26px -18px rgba(215,16,25,.55)}.edu-card{transform:translateZ(0)}.edu-card:hover{transform:translateY(-2px)}.edu-card:active{transform:scale(.997)}.edu-item:hover{transform:translateX(2px)}.edu-item:active{transform:scale(.995)}.edu-reminder-check:hover{transform:scale(1.08)}.edu-reminder-check:active{transform:scale(.86);transition-duration:var(--edu-fast)}.edu-reminder-list>li[data-done="true"] .edu-reminder-check{animation:edu-check-pop var(--edu-slow) var(--edu-pop) both}.edu-subtabs button:hover{transform:translateY(-1px)}.edu-subtabs button:active{transform:scale(.95)}.edu-subtabs button[data-active="true"]{transform:translateY(-.5px)}.edu-input,.edu-select,.edu-textarea{transition:border-color var(--edu-mid) var(--edu-ease),background-color var(--edu-mid) var(--edu-ease),box-shadow var(--edu-mid) var(--edu-ease),transform var(--edu-mid) var(--edu-spring)}.edu-input:focus,.edu-select:focus,.edu-textarea:focus{transform:translateY(-.5px);box-shadow:0 0 0 3px rgba(215,16,25,.07)}.edu-dialog-backdrop{animation:edu-backdrop-in 220ms var(--edu-ease) both}.edu-dialog{animation:edu-dialog-in var(--edu-slow) var(--edu-spring) both}.edu-knowledge-tool:hover{transform:translateY(-1px)}.edu-knowledge-tool:active{transform:scale(.96)}.edu-reminder-section,.edu-meeting-section,.edu-stat,.edu-quiz-card{animation:edu-rise var(--edu-slow) var(--edu-spring) both}.edu-reminder-section:nth-child(2),.edu-meeting-section:nth-child(2){animation-delay:40ms}.edu-reminder-section:nth-child(3),.edu-meeting-section:nth-child(3){animation-delay:80ms}.edu-reminder-section:nth-child(4),.edu-meeting-section:nth-child(4){animation-delay:120ms}@media (prefers-reduced-motion:reduce){
  .edu-page,[data-slot="sidebar"] .hHd-Xa_panelRow.hHd-Xa_panelActive,.edu-reminder-list>li[data-done="true"] .edu-reminder-check,.edu-dialog,.edu-dialog-backdrop,.edu-reminder-section,.edu-meeting-section,.edu-stat,.edu-quiz-card{animation:none!important}
  .edu-page *,[data-slot="sidebar"] *{transition-duration:.01ms!important;animation-duration:.01ms!important}
}:root{
  --edu-pop-bg:#fff;
  --edu-pop-ink:#111214;
  --edu-pop-muted:rgba(60,60,67,.62);
  --edu-pop-line:rgba(60,60,67,.14);
  --edu-pop-hover:rgba(118,118,128,.10);
  --edu-pop-shadow:0 24px 64px -24px rgba(30,32,35,.38),0 0 0 .5px rgba(60,60,67,.12);
  --edu-nav-active-bg:rgba(215,16,25,.10);
  --edu-nav-active-ink:#111214;
  --edu-nav-active-line:#D71019;
  --edu-danger:#D71019;
}[data-ds-dark-theme]{
  --edu-pop-bg:#2c2c2e;
  --edu-pop-ink:#f5f5f7;
  --edu-pop-muted:rgba(235,235,245,.58);
  --edu-pop-line:rgba(255,255,255,.12);
  --edu-pop-hover:rgba(255,255,255,.08);
  --edu-pop-shadow:0 24px 64px -24px rgba(0,0,0,.65),0 0 0 .5px rgba(255,255,255,.08);
  --edu-nav-active-bg:rgba(215,16,25,.20);
  --edu-nav-active-ink:#f5f5f7;
  --edu-nav-active-line:#D71019;
  --edu-danger:#ff5a61;
}.edu-popover{
  position:fixed;z-index:1000;box-sizing:border-box;
  background:var(--edu-pop-bg);color:var(--edu-pop-ink);
  border:1px solid var(--edu-pop-line);box-shadow:var(--edu-pop-shadow);
  animation:edu-panel-in 220ms var(--edu-spring) both;
}.edu-notify-panel{width:310px;max-height:min(60vh,420px);padding:16px 18px}.edu-notification-wrap{display:inline-flex;position:relative}.edu-notify-head{display:flex;align-items:baseline;justify-content:space-between;gap:10px;margin:0 0 7px;color:var(--edu-pop-ink)}.edu-notify-head strong{font-size:12px;font-weight:650;letter-spacing:.01em}.edu-notify-head span{font-size:10.5px;color:var(--edu-pop-muted)}.edu-notify-list{margin:0 0 14px;padding:0;list-style:none}.edu-notify-list li{padding:6px 0;border-bottom:1px solid var(--edu-pop-line);font-size:12.5px;line-height:1.45;color:var(--edu-pop-ink)}.edu-notify-list li:last-child{border-bottom:0}.edu-notify-day{margin:0;padding:0;list-style:none}.edu-notify-day li{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:5px 0;border-bottom:1px solid var(--edu-pop-line);font-size:12px}.edu-notify-day li:last-child{border-bottom:0}.edu-notify-day span{color:var(--edu-pop-muted)}.edu-notify-day b{font-weight:550;color:var(--edu-pop-ink)}.edu-account-menu{
  width:220px;padding:8px;border-radius:20px;
  font:13px/1.55 -apple-system,BlinkMacSystemFont,"SF Pro Text","PingFang SC","Microsoft YaHei",sans-serif;
}.edu-account-menu-head{display:flex;align-items:center;gap:10px;padding:8px 10px 10px}.edu-account-menu-copy{display:flex;flex-direction:column;min-width:0;line-height:1.2}.edu-account-menu-copy strong{font-size:13px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.edu-account-menu-copy span{font-size:11px;color:var(--edu-pop-muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.edu-account-menu-rule{height:1px;margin:4px 6px;background:var(--edu-pop-line)}.edu-account-menu-item{
  display:flex;width:100%;align-items:center;min-height:38px;padding:0 10px;border:0;border-radius:12px;
  background:transparent;color:var(--edu-pop-ink);font:inherit;text-align:left;cursor:pointer;
  transition:background-color var(--edu-mid) var(--edu-ease),transform var(--edu-mid) var(--edu-spring);
}.edu-account-menu-item:hover{background:var(--edu-pop-hover)}.edu-account-menu-item:active{transform:scale(.975)}.edu-account-menu-danger{color:var(--edu-danger)}/* Sidebar theme. Geometry, rail width, and the open/close transition stay owned by dsh-client-ui-sidebar. */[data-slot="sidebar"]{
  --edu-sidebar-surface:rgba(249,249,251,.84);
  --edu-sidebar-line:rgba(60,60,67,.12);
  --edu-sidebar-ink:#111214;
  --edu-sidebar-muted:rgba(17,17,19,.56);
  --edu-sidebar-hover:rgba(118,118,128,.10);
  --edu-sidebar-active:rgba(215,16,25,.10);
  --edu-sidebar-active-line:#D71019;
  --edu-sidebar-danger:#D71019;
}[data-ds-dark-theme] [data-slot="sidebar"]{
  --edu-sidebar-surface:rgba(24,25,27,.80);
  --edu-sidebar-line:rgba(255,255,255,.10);
  --edu-sidebar-ink:#f5f5f7;
  --edu-sidebar-muted:rgba(235,235,245,.58);
  --edu-sidebar-hover:rgba(255,255,255,.08);
  --edu-sidebar-active:rgba(215,16,25,.18);
  --edu-sidebar-active-line:#D71019;
  --edu-sidebar-danger:#ff5a61;
}[data-slot="sidebar"] .hHd-Xa_root{
  background:var(--edu-sidebar-surface);
  color:var(--edu-sidebar-ink);
  border:1px solid var(--edu-sidebar-line);
  border-radius:20px;
  box-shadow:0 18px 48px -34px rgba(30,32,35,.32);
}[data-slot="sidebar"] .hHd-Xa_brand,
[data-slot="sidebar"] .hHd-Xa_brandName,
[data-slot="sidebar"] .hHd-Xa_brandMark,
[data-slot="sidebar"] .hHd-Xa_toggle{color:var(--edu-sidebar-ink)}[data-slot="sidebar"] .hHd-Xa_brandName{
  flex:0 1 auto!important;
  width:auto!important;
  max-width:none!important;
  overflow:visible!important;
  align-items:flex-start;
}[data-slot="sidebar"] .hHd-Xa_brandMark{height:24px;display:flex;align-items:center}[data-slot="sidebar"] .hHd-Xa_brandMark img{height:20px;width:auto;max-width:42px;display:block}[data-slot="sidebar"] .hHd-Xa_railMark{width:36px;height:36px;display:flex;align-items:center;justify-content:center}[data-slot="sidebar"] .hHd-Xa_railMark img{width:34px;height:20px;max-width:none}.edu-brand-lockup{
  display:flex!important;
  flex-direction:column!important;
  align-items:flex-start!important;
  text-align:left!important;
  gap:0!important;
  min-width:0;
  height:auto!important;
  line-height:1.12!important;
}.edu-brand-cn{font-size:13px;font-weight:700;letter-spacing:.06em;color:inherit;white-space:nowrap;line-height:1.15;text-align:left}.edu-brand-en{font-size:9px;font-weight:600;letter-spacing:-.01em;color:var(--edu-sidebar-muted);white-space:nowrap;text-transform:lowercase;line-height:1.2;text-align:left}[data-slot="sidebar"] .hHd-Xa_panelRow{
  border-radius:10px;
  font-weight:500;
  transition:background-color 220ms var(--edu-ease),color 220ms var(--edu-ease),transform 280ms var(--edu-spring);
}[data-slot="sidebar"] .hHd-Xa_panelRow:hover{background:var(--edu-sidebar-hover);transform:translateY(-1px)}[data-slot="sidebar"] .hHd-Xa_panelRow:active{transform:scale(.97);transition-duration:var(--edu-fast)}[data-slot="sidebar"] .hHd-Xa_panelRow.hHd-Xa_panelActive{
  position:relative;
  background:var(--edu-sidebar-active)!important;
  color:var(--edu-sidebar-ink)!important;
  font-weight:600;
  box-shadow:inset 0 0 0 1px var(--edu-sidebar-line);
  animation:edu-nav-pop var(--edu-slow) var(--edu-pop) both;
}[data-slot="sidebar"] .hHd-Xa_panelRow.hHd-Xa_panelActive::before{
  content:"";position:absolute;left:5px;top:50%;width:3px;height:18px;border-radius:2px;
  background:var(--edu-sidebar-active-line);transform:translateY(-50%);
}[data-slot="sidebar"] .hHd-Xa_panelGlyph svg{width:22px!important;height:22px!important;stroke:none!important;color:var(--edu-sidebar-ink)}[data-slot="sidebar"] .hHd-Xa_panelActive .hHd-Xa_panelGlyph svg{color:var(--edu-sidebar-ink)!important}[data-slot="sidebar"] .hHd-Xa_panelActive .edu-icon-filled{opacity:0!important;transform:scale(.62)!important}[data-slot="sidebar"] .hHd-Xa_panelActive .edu-icon-outline{opacity:1!important;transform:scale(1)!important}[data-slot="sidebar"] .hHd-Xa_panelRow:hover .hHd-Xa_panelGlyph{transform:none}.edu-ai-section{display:flex;flex-direction:column;gap:2px;padding:2px 0 0;flex:none;width:100%;box-sizing:border-box}.edu-ai-nav{
  display:flex;align-items:center;gap:9px;width:100%;min-height:36px;padding:0 9px;box-sizing:border-box;
  border:0;border-radius:10px;background:transparent;color:var(--edu-sidebar-ink);
  font:inherit;font-size:14px;text-align:left;cursor:default;
  transition:background-color 220ms var(--edu-ease),transform 280ms var(--edu-spring);
}.edu-ai-nav:hover{background:var(--edu-sidebar-hover);transform:translateY(-1px)}.edu-ai-nav:active{transform:scale(.97);transition-duration:var(--edu-fast)}.edu-ai-nav svg{flex:0 0 auto;width:22px;height:22px}[data-slot="sidebar"] .hHd-Xa_collapsed .edu-ai-nav,
[data-slot="sidebar"] .hHd-Xa_collapsed .edu-account-trigger{
  width:36px;height:36px;min-height:36px;padding:0;justify-content:center;align-self:center;
}[data-slot="sidebar"] .hHd-Xa_collapsed .edu-ai-nav span,
[data-slot="sidebar"] .hHd-Xa_collapsed .edu-account-copy,
[data-slot="sidebar"] .hHd-Xa_collapsed .edu-session-head,
[data-slot="sidebar"] .hHd-Xa_collapsed .edu-ai-children{display:none}.edu-session-head{display:flex;align-items:center;justify-content:space-between;padding:8px 9px 2px;font-size:10px;color:var(--edu-sidebar-muted)}.edu-account-trigger{
  display:flex;align-items:center;gap:8px;width:100%;min-height:36px;padding:0 8px;box-sizing:border-box;
  border:0;border-radius:10px;background:transparent;color:var(--edu-sidebar-ink);font:inherit;text-align:left;
  transition:background-color 220ms var(--edu-ease),transform 280ms var(--edu-spring);
}.edu-account-trigger:hover{background:var(--edu-sidebar-hover);transform:translateY(-1px)}.edu-account-trigger:active{transform:scale(.97)}.edu-account-avatar{display:grid;place-items:center;flex:0 0 30px;width:30px;height:30px;border-radius:50%;background:var(--edu-sidebar-danger);color:#fff;font-size:11px;font-weight:600}.edu-account-copy{display:flex;flex-direction:column;min-width:0;line-height:1.18;text-align:left}.edu-account-name{font-size:12.5px;font-weight:500;color:var(--edu-sidebar-ink);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.edu-account-school{font-size:10px;color:var(--edu-sidebar-muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.edu-footer-icon{
  display:inline-flex;align-items:center;justify-content:center;width:36px;height:36px;padding:0;border:0;border-radius:10px;
  background:transparent;color:var(--edu-sidebar-muted);cursor:pointer;
  transition:background-color 220ms var(--edu-ease),color 220ms var(--edu-ease),transform 280ms var(--edu-spring);
}.edu-footer-icon:hover{background:var(--edu-sidebar-hover);color:var(--edu-sidebar-ink)}.edu-footer-icon:active{transform:scale(.92)}[data-slot="sidebar"] .hHd-Xa_footerActions{display:flex;align-items:center;gap:4px;padding:2px 0}[data-slot="sidebar"] .hHd-Xa_newSession{display:none!important}[data-slot="sidebar"] .bhn1Oq_sectionHeader{display:none!important}[data-slot="sidebar"] .YDXeBa_projectRow{display:none!important}[data-slot="sidebar"] .hHd-Xa_collapsed .hHd-Xa_footerActions{
  flex-direction:column;align-items:center;justify-content:center;
  width:36px;gap:2px;padding:0;
}[data-slot="sidebar"] .hHd-Xa_collapsed .hHd-Xa_footerActions>*{flex:0 0 36px}[data-slot="sidebar"] .hHd-Xa_settingsArea{color:var(--edu-sidebar-muted)}[data-ds-dark-theme] .edu-brand-en{color:var(--edu-sidebar-muted)}[data-slot="sidebar"] .hHd-Xa_collapsed .hHd-Xa_panelRow.hHd-Xa_panelActive{box-shadow:inset 0 0 0 1px var(--edu-sidebar-line)}/* App shell: one canvas, two surfaces. Page components stay transparent. */:root{
  --edu-canvas:
    radial-gradient(ellipse at 20% 0%, rgba(255,255,255,.9), transparent 48%),
    linear-gradient(155deg,#dfe4e8 0%,#eef1f4 50%,#e6eaee 100%);
  --edu-surface:#ffffff;
  --edu-surface-raised:#ffffff;
  --edu-surface-muted:#f5f6f8;
  --edu-shell-ink:#18181b;
  --edu-shell-muted:#5b5d63;
  --edu-shell-line:rgba(60,60,67,.12);
  --edu-shell-shadow:0 22px 60px -34px rgba(30,32,35,.30),0 0 0 .5px rgba(60,60,67,.08);
}body[data-ds-dark-theme]{
  --edu-canvas:
    radial-gradient(ellipse at 20% 0%, rgba(255,255,255,.05), transparent 46%),
    linear-gradient(155deg,#111315 0%,#1a1c1e 50%,#131517 100%);
  --edu-surface:#1c1d1f;
  --edu-surface-raised:#242527;
  --edu-surface-muted:#202124;
  --edu-shell-ink:#f5f5f7;
  --edu-shell-muted:rgba(235,235,245,.62);
  --edu-shell-line:rgba(255,255,255,.10);
  --edu-shell-shadow:0 24px 64px -34px rgba(0,0,0,.70),0 0 0 .5px rgba(255,255,255,.06);
}[data-slot="sidebar"] .hHd-Xa_root{
  background:var(--edu-surface);
  color:var(--edu-shell-ink);
  border:1px solid var(--edu-shell-line);
  border-radius:24px;
  margin:8px 0;
  height:calc(100% - 16px);
  box-shadow:var(--edu-shell-shadow);
}

:root{
  --edu-done-ink:rgba(17,17,19,.38);
  --edu-done-meta:rgba(17,17,19,.32);
  --edu-subtab-ink:rgba(17,17,19,.58);
  --edu-control-ink:rgba(17,17,19,.55);
}
body[data-ds-dark-theme]{
  --edu-done-ink:rgba(235,235,245,.50);
  --edu-done-meta:rgba(235,235,245,.36);
  --edu-subtab-ink:rgba(235,235,245,.62);
  --edu-control-ink:rgba(235,235,245,.64);
}
.edu-reminder-list>li[data-done="true"] .edu-reminder-title{color:var(--edu-done-ink)}
.edu-reminder-list>li[data-done="true"] .edu-reminder-date{color:var(--edu-done-meta)}
.edu-subtabs button{color:var(--edu-subtab-ink)}
.edu-subtabs button[data-active="true"]{color:#fff}
.edu-point-edit{color:var(--edu-control-ink)}
body[data-ds-dark-theme] .edu-todo-add,
body[data-ds-dark-theme] .edu-subtabs,
body[data-ds-dark-theme] .edu-file,
body[data-ds-dark-theme] .edu-table-wrap,
body[data-ds-dark-theme] .edu-segment,
body[data-ds-dark-theme] .edu-switch,
body[data-ds-dark-theme] .edu-point-edit,
body[data-ds-dark-theme] .edu-dialog-close{
  background:var(--edu-surface-muted);
  border-color:var(--edu-shell-line);
  color:var(--edu-shell-ink);
  box-shadow:none;
}
body[data-ds-dark-theme] .edu-item[data-active="true"]{background:var(--edu-surface-raised);color:var(--edu-shell-ink)}
body[data-ds-dark-theme] .edu-item,
body[data-ds-dark-theme] .edu-item .edu-tag{color:var(--edu-shell-ink)}
body[data-ds-dark-theme] .edu-target-opt{
  background:var(--edu-surface-muted);
  border-color:var(--edu-shell-line);
  color:var(--edu-shell-ink);
}
body[data-ds-dark-theme] .edu-target-opt[data-active="true"]{
  background:var(--edu-primary-bg);
  border-color:var(--edu-primary-bg);
  color:var(--edu-primary-ink);
  box-shadow:none;
}

html,body,#root{height:100%;margin:0}
body{
  background:var(--edu-canvas);
  color:var(--edu-shell-ink);
  overflow:hidden;
}
#root{background:transparent;overflow:hidden}
html.edu-frameless .pI_x6G_frame{
  background:transparent!important;
  padding-top:64px;
  box-sizing:border-box;
}
:root{
  --edu-ink:#17181a;
  --edu-ink-muted:#5f6064;
  --edu-primary-bg:#D71019;
  --edu-primary-hover:#b80d15;
  --edu-primary-ink:#ffffff;
  --edu-primary-shadow:0 12px 26px -16px rgba(215,16,25,.55);
  --edu-secondary-bg:rgba(255,255,255,.42);
  --edu-secondary-hover:rgba(255,255,255,.68);
  --edu-secondary-ink:#17181a;
  --edu-secondary-line:rgba(188,187,191,.58);
}
body[data-ds-dark-theme]{
  --edu-ink:#f5f5f7;
  --edu-ink-muted:rgba(235,235,245,.62);
  --edu-primary-bg:#D71019;
  --edu-primary-hover:#b80d15;
  --edu-primary-ink:#ffffff;
  --edu-primary-shadow:0 12px 26px -18px rgba(0,0,0,.72);
  --edu-secondary-bg:#242527;
  --edu-secondary-hover:#2d2e31;
  --edu-secondary-ink:#f5f5f7;
  --edu-secondary-line:rgba(255,255,255,.12);
}
.edu-btn{
  background:var(--edu-secondary-bg);
  border-color:var(--edu-secondary-line);
  color:var(--edu-secondary-ink);
  box-shadow:none;
}
.edu-btn:hover{background:var(--edu-secondary-hover);border-color:var(--edu-secondary-line)}
.edu-btn-primary,.uV2eYG_primary,.edu-subtabs button[data-active="true"]{
  background:var(--edu-primary-bg)!important;
  border-color:var(--edu-primary-bg)!important;
  color:var(--edu-primary-ink)!important;
  box-shadow:var(--edu-primary-shadow)!important;
}
.edu-btn-primary:hover,.uV2eYG_primary:hover{background:var(--edu-primary-hover)!important;border-color:var(--edu-primary-hover)!important}
body[data-ds-dark-theme] .edu-card h3,
body[data-ds-dark-theme] .edu-card h4,
body[data-ds-dark-theme] .edu-input,
body[data-ds-dark-theme] .edu-select,
body[data-ds-dark-theme] .edu-textarea,
body[data-ds-dark-theme] .edu-item[data-active="true"],
body[data-ds-dark-theme] .edu-knowledge-tool,
body[data-ds-dark-theme] .edu-dialog-close,
body[data-ds-dark-theme] .edu-table thead th,
body[data-ds-dark-theme] .edu-table tbody th{color:var(--edu-ink)}
.edu-tag{color:var(--edu-ink-muted)}
.edu-item{color:var(--edu-ink)}
.edu-target-opt{color:var(--edu-ink)}

.pI_x6G_sidebarCol,.pI_x6G_centerCol{background:transparent!important;border:0!important}
.pI_x6G_mainPanel{
  background:var(--edu-surface)!important;
  color:var(--edu-shell-ink);
  border:1px solid var(--edu-shell-line);
  border-radius:32px;
  margin:8px;
  min-height:0;
  overflow:hidden;
  box-shadow:var(--edu-shell-shadow);
}
.edu-page,.edu-body,.wSkVaW_root,.wSkVaW_body,.wSkVaW_scrollBody{background:transparent!important}
.edu-page::before,.edu-page::after{display:none!important}
#edu-titlebar{background:transparent!important;border-bottom:0!important;box-shadow:none!important;color:var(--edu-shell-ink)}
#edu-titlebar .etb-menu-btn,#edu-titlebar .etb-win button{color:var(--edu-shell-ink)}
.edu-report-file{color:var(--edu-ink)}
.edu-report-file .edu-report-main>div:first-child{color:var(--edu-ink)}
.edu-report-file .edu-report-main>div:last-child{color:var(--edu-ink-muted)}
:root{--edu-dropdown-bg:#ffffff}
body[data-ds-dark-theme]{--edu-dropdown-bg:#242527}
select,.edu-select,select option{background:var(--edu-dropdown-bg)!important;color:var(--edu-ink)!important}
select{color-scheme:light}
body[data-ds-dark-theme] select{color-scheme:dark}
.edu-combo-list,.etb-popover,.edu-cloud-panel,.edu-popover,.edu-account-menu{
  background:var(--edu-dropdown-bg)!important;
  color:var(--edu-ink)!important;
  border-color:var(--edu-shell-line)!important;
  opacity:1!important;
  backdrop-filter:none!important;
}
.edu-preview-modal{
  --edu-paper:#ffffff;
  --edu-ink:#17181a;
  --edu-muted:#5f6064;
  --edu-faint:#8a8b90;
  --edu-line:rgba(60,60,67,.12);
  --edu-line-strong:rgba(60,60,67,.20);
  top:50%!important;
  bottom:auto!important;
  left:50%!important;
  position:fixed!important;
  z-index:2147483000!important;
  margin:0!important;
  transform:translate(-50%,-50%)!important;
  width:min(1100px,92vw)!important;
  height:min(78vh,820px)!important;
  max-height:88vh!important;
  border-radius:20px!important;
  background:var(--edu-paper)!important;
  color:var(--edu-ink)!important;
}
body[data-ds-dark-theme] .edu-preview-modal{
  --edu-paper:#1c1d1f;
  --edu-ink:#f5f5f7;
  --edu-muted:rgba(235,235,245,.62);
  --edu-faint:rgba(235,235,245,.38);
  --edu-line:rgba(255,255,255,.10);
  --edu-line-strong:rgba(255,255,255,.18);
  background:#1c1d1f!important;
}
.edu-preview-modal::before{display:none!important}
/* Motion: menu capsule, card light, border beam, preview zoom. */
.edu-card,.edu-knowledge-hero,.edu-meeting-block,.edu-meeting-card,.edu-recording-error,.edu-knowledge-cta,.edu-scene-card{--edu-glow-x:50%;--edu-glow-y:40%;--edu-rx:0deg;--edu-ry:0deg;position:relative;isolation:isolate;will-change:transform}
.edu-card:not(.edu-preview-modal):hover,
.edu-knowledge-hero:hover,
.edu-meeting-block:hover,
.edu-meeting-card:hover,
.edu-recording-error:hover,
.edu-knowledge-cta:hover,
.edu-scene-card:hover{
  transform:perspective(900px) rotateX(var(--edu-rx)) rotateY(var(--edu-ry)) translateY(-1px);
  transition:transform .28s cubic-bezier(.22,1,.36,1),border-color .2s ease,box-shadow .2s ease;
}
.edu-card,.edu-knowledge-hero{will-change:transform;position:relative;isolation:isolate}
[data-slot="sidebar"] .hHd-Xa_root{position:relative;isolation:isolate}
[data-slot="sidebar"] .hHd-Xa_panelRow{position:relative;z-index:1;background:transparent!important}
[data-slot="sidebar"] .hHd-Xa_panelRow.hHd-Xa_panelActive{background:transparent!important;box-shadow:none!important}
.edu-sidebar-capsule{
  position:absolute;left:0;top:0;width:0;height:0;border-radius:10px;z-index:0;pointer-events:none;
  background:linear-gradient(180deg,rgba(255,255,255,.82),rgba(255,255,255,.42));
  border:1px solid rgba(255,255,255,.92);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.95),0 8px 20px -18px rgba(20,25,35,.45),0 0 0 1px rgba(215,16,25,.06);
  transition:top .36s cubic-bezier(.22,1,.36,1),left .36s cubic-bezier(.22,1,.36,1),width .36s cubic-bezier(.22,1,.36,1),height .36s cubic-bezier(.22,1,.36,1),opacity .18s ease;
  opacity:0;
}
body[data-ds-dark-theme] .edu-sidebar-capsule{
  background:linear-gradient(180deg,rgba(255,255,255,.10),rgba(255,255,255,.035));
  border-color:rgba(255,255,255,.13);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.10),0 8px 20px -18px rgba(0,0,0,.7);
}
@property --edu-beam-angle{syntax:"<angle>";inherits:false;initial-value:0deg}
@keyframes edu-border-beam{from{--edu-beam-angle:0deg}to{--edu-beam-angle:360deg}}
@keyframes edu-preview-zoom{from{opacity:0;transform:translate(-50%,-50%) scale(.9)}to{opacity:1;transform:translate(-50%,-50%) scale(1)}}
.edu-preview-modal{animation:edu-preview-zoom .30s cubic-bezier(.22,1,.36,1) both}
@media (prefers-reduced-motion:reduce){
  .edu-card:not(.edu-preview-modal):hover{transform:none}
  .edu-sidebar-capsule{transition:none}
  .edu-preview-modal{animation:none}
}
:root{--edu-radius:32px}
.pI_x6G_mainPanel,
[data-slot="sidebar"] .hHd-Xa_root,
.edu-card,
.edu-preview-modal,
.edu-dialog,
.edu-knowledge-hero,
.edu-knowledge-tool,
.edu-table-wrap,
.edu-file-card,
.edu-file,
.edu-file-mark,
.edu-report-file,
.edu-report-glyph,
.edu-file-glyph,
.edu-input,
.edu-select,
.edu-textarea,
.edu-btn,
.edu-item,
.edu-combo-list,
.edu-combo-item,
.edu-cloud-panel,
.edu-popover,
.edu-account-menu,
.edu-notify-panel,
.edu-preview-notes,
.edu-preview-note,
.edu-segment,
.edu-segment>button,
.edu-switch,
.edu-subtabs,
.edu-subtabs button,
.edu-quiz-opt,
.edu-icon-btn,
.edu-emoji,
.edu-toast{
  border-radius:var(--edu-radius)!important;
}
#edu-titlebar{border-radius:32px 32px 0 0!important}
#edu-titlebar .etb-win,#edu-titlebar .etb-win button{border-radius:32px!important}
.uV2eYG_card,.uV2eYG_primary{border-radius:32px!important}
.edu-card{
  border-color:rgba(60,60,67,.13)!important;
  box-shadow:0 10px 24px -18px rgba(20,25,35,.30),0 2px 6px -3px rgba(20,25,35,.10),inset 0 1px 0 rgba(255,255,255,.95)!important;
}
body[data-ds-dark-theme] .edu-card{
  border-color:rgba(255,255,255,.14)!important;
  box-shadow:0 12px 28px -22px rgba(0,0,0,.72),0 2px 6px -4px rgba(0,0,0,.55),inset 0 1px 0 rgba(255,255,255,.06)!important;
}
.edu-subtabs,.edu-segment,.edu-toast{overflow:hidden}
/* Keep intentional circles and tags as circles/pills. */
.edu-account-avatar,.edu-dialog-close,.edu-reminder-check,.edu-dot,.edu-radar-dot,.edu-notification-dot,.edu-avatar{
  border-radius:50%!important;
}
.edu-file-card{cursor:pointer;transition:border-color .18s ease,background-color .18s ease,transform .18s ease}
.edu-file-card:hover{border-color:var(--edu-line-strong);background:var(--edu-soft)}
.edu-file-card:focus-visible{outline:2px solid var(--edu-primary-bg);outline-offset:2px}
.edu-file-glyph-native{background:transparent!important;color:inherit!important;padding:0}
.edu-tag{border-radius:32px!important}
.edu-lesson{display:flex;flex-direction:column;gap:0}
.edu-lesson-head{margin-bottom:12px}
.edu-lesson-layout{margin-bottom:0}
.edu-lesson-history{margin-top:14px;margin-bottom:12px}
.edu-lesson-files{margin-top:12px}
.edu-lesson-head{display:flex;flex-direction:column;gap:3px;padding:2px 2px 0}
.edu-lesson-head-row{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.edu-lesson-head h1{margin:0;font-size:23px;line-height:1.3;font-weight:500;letter-spacing:-.02em;color:var(--edu-ink)}
.edu-lesson-layout{display:flex;flex-direction:column;gap:14px;align-items:stretch}
.edu-lesson-layout>.edu-col{width:100%;min-width:0;flex:0 0 auto}
.edu-lesson-layout>.edu-col:last-child{position:static}
.edu-lesson>.edu-lesson-head{order:0}
.edu-lesson>.edu-lesson-layout{order:1}
.edu-lesson>.edu-lesson-history{order:2}
.edu-lesson>.edu-lesson-files{order:3}
.edu-lesson-history .edu-select{max-width:none!important;width:100%}
.edu-params-card[data-collapsed="true"] .edu-form{display:none}
.edu-progress{display:block;border-top:0;padding-top:0;margin-top:4px}
.edu-progress-caption{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:10px;font-size:11px;color:var(--edu-muted)}
.edu-progress-caption strong{font-size:12px;font-weight:500;color:var(--edu-ink)}
.edu-progress-rail{position:relative;display:flex;justify-content:space-between;gap:8px;padding:2px 4px 0}
.edu-progress-rail .edu-bar{position:absolute;left:18px;right:18px;top:15px;height:2px;margin:0;border-radius:2px;background:var(--edu-line);overflow:hidden}
.edu-progress-rail .edu-bar>i{display:block;height:100%;background:var(--edu-primary-bg);transition:width .4s ease}
.edu-progress-rail .edu-step{position:relative;z-index:1;flex:1;min-width:0;display:flex;flex-direction:column;align-items:center;gap:6px;text-align:center;font-size:11px;color:var(--edu-muted);opacity:1}
.edu-progress-rail .edu-step .edu-dot{display:grid;place-items:center;width:28px;height:28px;background:var(--edu-paper);color:var(--edu-muted);font-size:10.5px;border-radius:50%;border:1px solid var(--edu-line-strong);flex:none}
.edu-progress-rail .edu-step[data-state="done"] .edu-dot{background:var(--edu-primary-bg);border-color:var(--edu-primary-bg);color:#fff;animation:none}
.edu-progress-rail .edu-step[data-state="active"] .edu-dot{border-color:var(--edu-primary-bg);color:var(--edu-primary-bg);animation:none}
.edu-progress-rail .edu-step[data-state="wait"]{opacity:.5}
.edu-step-label{max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.edu-progress-foot{display:flex;justify-content:flex-end;gap:8px;margin-top:12px}
.edu-generate-cell{justify-content:flex-end;flex-wrap:wrap}
.edu-field-wide{grid-column:1/-1;max-width:none!important}
.edu-field-wide .edu-input{max-width:none!important}
.edu-lesson-history-list{list-style:none;margin:10px 0 0;padding:0;display:flex;flex-direction:column;gap:4px}
.edu-lesson-history-row{width:100%;display:flex;align-items:center;gap:10px;border:0;background:transparent;border-radius:16px;padding:9px 10px;font:inherit;text-align:left;cursor:pointer;color:var(--edu-ink)}
.edu-lesson-history-row:hover{background:var(--edu-soft)}
.edu-lesson-history-row[data-active="true"]{background:var(--edu-soft)}
.edu-lesson-history-title{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:12.5px}
.edu-lesson-history-row .edu-meta{flex:none;font-size:10.5px}
.edu-slide-editor{
  --edu-ink:#18181b;--edu-muted:#52525b;--edu-line:#e4e4e7;--edu-line-strong:#d4d4d8;
  --edu-paper:#fff;--edu-soft:#f4f4f5;--edu-soft-strong:#ececee;
  position:fixed;top:38px;right:12px;bottom:12px;left:224px;z-index:2147483500;
  display:flex;flex-direction:column;min-width:0;overflow:hidden;
  border:1px solid var(--edu-line-strong);border-radius:32px;background:#f5f5f7;color:var(--edu-ink);
  box-shadow:0 22px 60px -28px rgba(20,25,35,.55);
}
.edu-slide-tabbar{display:flex;align-items:center;gap:4px;height:40px;padding:0 10px;border-bottom:1px solid var(--edu-line);background:#ececee}
.edu-slide-tab{display:flex;align-items:center;gap:8px;height:32px;padding:0 14px;border-radius:10px 10px 0 0;background:var(--edu-paper);font-size:12px;font-weight:500;max-width:320px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.edu-slide-tab-close{border:0;background:transparent;color:var(--edu-muted);font-size:16px;line-height:1;cursor:pointer;padding:4px 6px}
.edu-slide-tab-close:hover{background:var(--edu-soft-strong);border-radius:8px}
.edu-slide-tab-plus{color:var(--edu-muted);font-size:16px;padding:0 8px}
.edu-slide-titlebar{display:flex;align-items:center;gap:10px;height:46px;padding:0 16px;border-bottom:1px solid var(--edu-line);background:var(--edu-paper)}
.edu-slide-titlebar strong{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:14px;font-weight:500}
.edu-slide-menubar{display:flex;gap:2px;height:32px;padding:0 12px;border-bottom:1px solid var(--edu-line);background:var(--edu-paper)}
.edu-slide-menubar span{display:flex;align-items:center;padding:0 12px;font-size:12px;color:var(--edu-muted);border-bottom:2px solid transparent}
.edu-slide-menubar span[data-active="true"]{color:var(--edu-ink);font-weight:500;border-bottom-color:var(--edu-ink)}
.edu-slide-toolbar{display:flex;align-items:center;gap:6px;min-height:50px;padding:8px 12px;border-bottom:1px solid var(--edu-line);background:var(--edu-paper);flex-wrap:wrap}
.edu-slide-tool{border:1px solid var(--edu-line);background:var(--edu-paper);color:var(--edu-ink);font:inherit;font-size:12px;padding:7px 10px;border-radius:12px;cursor:pointer}
.edu-slide-tool:hover{background:var(--edu-soft)}
.edu-slide-tool:disabled{opacity:.42;cursor:default}
.edu-slide-tool-primary{background:#1a1a1a;color:#fff;border-color:#1a1a1a}
.edu-slide-tool-primary:hover{background:#000}
.edu-slide-workspace{flex:1;min-height:0;display:grid;grid-template-columns:146px minmax(0,1fr);gap:12px;padding:12px}
.edu-slide-thumbs{min-height:0;overflow:auto;display:flex;flex-direction:column;gap:8px;padding:2px}
.edu-slide-add{flex:none;border:1px solid var(--edu-line-strong);background:var(--edu-paper);border-radius:12px;padding:9px 8px;font:inherit;font-size:12px;cursor:pointer}
.edu-slide-add:hover{background:var(--edu-soft)}
.edu-slide-thumb{display:grid;grid-template-columns:18px minmax(0,1fr);gap:4px;align-items:start;border:1px solid transparent;border-radius:10px;background:transparent;padding:4px;cursor:pointer}
.edu-slide-thumb[data-active="true"]{border-color:#3b82f6;background:#eaf2ff}
.edu-slide-number{font-size:10px;color:var(--edu-muted);line-height:1.4;text-align:right}
.edu-slide-thumb img{width:100%;display:block;border-radius:4px;box-shadow:0 1px 4px rgba(0,0,0,.14);background:#fff}
.edu-slide-stage{min-width:0;min-height:0;display:flex;align-items:center;justify-content:center;position:relative;overflow:auto;border-radius:16px;background:#e9e9ec;padding:16px}
.edu-slide-canvas{max-width:100%;max-height:100%;object-fit:contain;background:#fff;box-shadow:0 8px 26px -10px rgba(20,25,35,.38)}
.edu-slide-canvas-wrap{position:relative;display:inline-block;max-width:100%;max-height:100%;line-height:0}
.edu-slide-textbox{
  position:absolute;box-sizing:border-box;margin:0;padding:2px 4px;resize:none;overflow:hidden;
  border:1px dashed transparent;background:transparent;color:transparent;caret-color:#18181b;
  font:inherit;font-size:11px;line-height:1.35;border-radius:4px;
}
.edu-slide-textbox:hover{border-color:rgba(59,130,246,.55);background:rgba(255,255,255,.18)}
.edu-slide-textbox:focus{color:#18181b;background:rgba(255,255,255,.94);border-color:#3b82f6;outline:none;overflow:auto;z-index:2;box-shadow:0 4px 14px rgba(20,25,35,.18)}
.edu-slide-pagebar{position:absolute;right:14px;bottom:10px;padding:3px 8px;border-radius:8px;background:rgba(255,255,255,.82);color:#52525b;font-size:11px}
.edu-slide-notes{flex:none;height:148px;padding:10px 14px;border-top:1px solid var(--edu-line);background:var(--edu-paper);display:flex;flex-direction:column;gap:6px}
.edu-slide-notes strong{font-size:12px;font-weight:500;color:var(--edu-muted)}
.edu-slide-notes textarea{flex:1;min-height:0;resize:none;border:1px solid transparent;background:transparent;padding:6px 8px;border-radius:10px;font:inherit;font-size:12.5px;color:var(--edu-ink)}
.edu-slide-notes textarea:hover{border-color:var(--edu-line)}
.edu-slide-notes textarea:focus{outline:none;border-color:var(--edu-line-strong);background:var(--edu-soft)}
.edu-slide-editor .edu-error{margin:0 14px 8px}
body[data-ds-dark-theme] .edu-slide-editor{--edu-ink:#f4f4f5;--edu-muted:#a1a1aa;--edu-line:rgba(255,255,255,.12);--edu-line-strong:rgba(255,255,255,.18);--edu-paper:#1c1d1f;--edu-soft:#27272a;--edu-soft-strong:#3f3f46;background:#141517;border-color:rgba(255,255,255,.14)}
body[data-ds-dark-theme] .edu-slide-tabbar{background:#232427}
body[data-ds-dark-theme] .edu-slide-stage{background:#0f1011}
body[data-ds-dark-theme] .edu-slide-tool-primary{background:#f4f4f5;color:#18181b;border-color:#f4f4f5}

.edu-editor-textarea{
  width:100%;height:52vh;box-sizing:border-box;resize:vertical;
  font-family:"SFMono-Regular",Consolas,"Liberation Mono",monospace;
  font-size:12px;line-height:1.55;white-space:pre;tab-size:2;
}
.edu-editor-modal{width:min(920px,calc(100vw - 48px));max-height:86vh;overflow:auto}
.edu-file-editor{
  --edu-ink:#18181b;--edu-muted:#52525b;--edu-faint:#71717a;
  --edu-line:#e4e4e7;--edu-line-strong:#d4d4d8;
  --edu-paper:#fff;--edu-soft:#f4f4f5;--edu-soft-strong:#ececee;
  position:fixed;top:38px;right:12px;bottom:12px;z-index:2147483500;
  width:min(620px,calc(100vw - 24px));display:flex;flex-direction:column;gap:12px;
  padding:16px;box-sizing:border-box;border:1px solid var(--edu-shell-line,#d4d4d8);border-radius:32px;
  background:var(--edu-paper,#fff);color:var(--edu-ink,#18181b);
  box-shadow:0 22px 60px -28px rgba(20,25,35,.55),0 0 0 .5px rgba(60,60,67,.10);
}
.edu-file-editor .edu-input{background:var(--edu-paper,#fff)}
.edu-file-editor-head{display:flex;align-items:flex-start;justify-content:space-between;gap:12px}
.edu-file-editor-head strong{display:block;max-width:460px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:14px}
.edu-file-editor-body{flex:1;min-height:0;overflow:auto;padding:2px 4px 2px 0}
.edu-file-editor-slide{margin-bottom:14px;padding-bottom:10px;border-bottom:1px solid var(--edu-line)}
.edu-file-editor-slide h4{margin:0 0 8px;font-size:12.5px;font-weight:500;color:var(--edu-muted)}
.edu-file-editor-block{display:flex;flex-direction:column;gap:5px;margin-bottom:10px;font-size:11px;color:var(--edu-muted)}
.edu-file-editor-block textarea{min-height:64px;resize:vertical;font-size:12.5px;line-height:1.5;background:transparent;border-color:transparent;padding:5px 7px;border-radius:10px}
.edu-file-editor-block textarea:hover{border-color:var(--edu-line)}
.edu-file-editor-block textarea:focus{background:var(--edu-paper);border-color:var(--edu-line-strong);outline:none;box-shadow:0 0 0 3px rgba(20,25,35,.06)}
.edu-file-editor-foot{display:flex;align-items:center;justify-content:space-between;gap:12px;padding-top:10px;border-top:1px solid var(--edu-line)}
.edu-file-editor-foot .edu-meta{max-width:360px}
.edu-file-editor-confirm{position:fixed;inset:0;z-index:2147483550;display:grid;place-items:center;background:rgba(20,20,22,.28);backdrop-filter:blur(2px)}
.edu-file-editor-confirm .edu-card{width:min(420px,calc(100vw - 32px));padding:20px}
body[data-ds-dark-theme] .edu-file-editor{--edu-ink:#f4f4f5;--edu-muted:#a1a1aa;--edu-faint:#71717a;--edu-line:rgba(255,255,255,.12);--edu-line-strong:rgba(255,255,255,.18);--edu-paper:#1c1d1f;--edu-soft:#27272a;--edu-soft-strong:#3f3f46;background:#1c1d1f;border-color:rgba(255,255,255,.14);box-shadow:0 22px 60px -28px rgba(0,0,0,.8)}
body[data-ds-dark-theme] .edu-file-editor-confirm{background:rgba(0,0,0,.52)}
.edu-wps-mark{
  display:inline-grid;place-items:center;width:16px;height:16px;border-radius:4px;
  background:#ef3b31;color:#fff;font-size:9px;font-weight:800;line-height:1;
}
.edu-reminders{background:transparent!important;border:0!important;box-shadow:none!important;padding:0!important}
.edu-reminders-head{
  padding:16px 18px;margin-bottom:12px;border:1px solid var(--edu-line-strong);
  border-radius:32px;background:var(--edu-paper);
  box-shadow:0 10px 24px -18px rgba(20,25,35,.30),0 2px 6px -3px rgba(20,25,35,.10);
}
.edu-reminders-head h3{font-size:18px}
.edu-todo-add{margin-bottom:12px;border-radius:32px}
.edu-reminder-section{
  margin-top:12px;padding:16px 18px;border:1px solid var(--edu-line-strong);
  border-radius:32px;background:var(--edu-paper);
  box-shadow:0 10px 24px -18px rgba(20,25,35,.30),0 2px 6px -3px rgba(20,25,35,.10);
}
.edu-reminder-section h4{font-size:13px;margin-bottom:2px}
.edu-todo-group-head{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:6px}
.edu-todo-group-head h4{margin:0}
.edu-todo-group-head .edu-icon-btn{width:26px;height:26px;font-size:18px;line-height:1}
.edu-reminder-section .edu-todo-add{margin:10px 0 4px;padding:10px;border-radius:18px}
body[data-ds-dark-theme] .edu-reminders-head,
body[data-ds-dark-theme] .edu-reminder-section{
  background:#1c1d1f;border-color:rgba(255,255,255,.14);
  box-shadow:0 14px 28px -22px rgba(0,0,0,.72),0 2px 6px -4px rgba(0,0,0,.55);
}
.edu-notification-wrap{position:relative}
.edu-notify-badge{
  position:absolute;top:5px;right:5px;width:7px;height:7px;border-radius:50%;
  background:var(--edu-primary-bg);box-shadow:0 0 0 2px var(--edu-surface);
}
.edu-notify-center{display:flex;flex-direction:column;gap:14px;max-width:1180px;margin:0 auto;padding:22px 2px 40px;box-sizing:border-box}
.edu-notify-head{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;padding:2px 4px 2px}
.edu-notify-head h1{margin:2px 0 0;font-size:26px;line-height:1.2;font-weight:500;letter-spacing:-.02em;color:var(--edu-ink)}
.edu-notify-date{font-size:12px;color:var(--edu-muted);white-space:nowrap}
.edu-school-banner{display:flex;align-items:center;gap:12px;padding:13px 16px;border:1px solid var(--edu-line-strong);border-radius:32px;background:var(--edu-paper);cursor:pointer}
.edu-school-banner:hover{background:var(--edu-soft)}
.edu-school-icon{display:grid;place-items:center;flex:0 0 34px;width:34px;height:34px;border-radius:50%;background:var(--edu-soft);color:var(--edu-ink)}
.edu-school-copy{flex:1;min-width:0}
.edu-school-title{font-size:13px;font-weight:500;color:var(--edu-ink)}
.edu-school-banner .edu-meta{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--edu-muted)}
.edu-school-more{border:0;background:transparent;color:var(--edu-primary-bg);font:inherit;font-size:12px;white-space:nowrap;cursor:pointer;padding:4px 2px}
.edu-notice-list{display:flex;flex-direction:column;gap:2px;padding:6px 16px;border:1px solid var(--edu-line);border-radius:24px;background:var(--edu-paper)}
.edu-notice-row{display:flex;align-items:flex-start;gap:10px;padding:9px 0;border-bottom:1px solid var(--edu-line)}
.edu-notice-row:last-child{border-bottom:0}
.edu-notice-dot{flex:0 0 7px;width:7px;height:7px;margin-top:7px;border-radius:50%;background:var(--edu-primary-bg)}
.edu-notice-dot[data-read="true"]{background:var(--edu-line-strong)}
.edu-notice-row strong{display:block;font-size:12.5px;font-weight:500}
.edu-notify-stats{display:flex;align-items:center;gap:22px;padding:8px 18px;min-height:52px;border:1px solid var(--edu-line-strong);border-radius:32px;background:var(--edu-paper);box-shadow:0 8px 20px -18px rgba(20,25,35,.22)}
.edu-notify-stats>div{display:flex;align-items:baseline;gap:7px;font-size:12px;color:var(--edu-muted)}
.edu-stat-number{font-size:19px;line-height:1;font-weight:500;color:var(--edu-ink)}
.edu-notify-stats>div:first-child .edu-stat-number{color:var(--edu-primary-bg)}
.edu-stat-link{margin-left:auto;border:0;background:transparent;color:var(--edu-primary-bg);font:inherit;font-size:12px;cursor:pointer}
.edu-todo-toolbar{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:4px 2px 0}
.edu-todo-title{display:flex;align-items:center;gap:9px;min-width:0}
.edu-todo-title h2{margin:0;font-size:18px;line-height:1.3;font-weight:500;color:var(--edu-ink)}
.edu-count-badge{display:inline-grid;place-items:center;min-width:24px;height:22px;padding:0 7px;border-radius:999px;background:var(--edu-soft);color:var(--edu-muted);font-size:11px}
.edu-todo-actions{display:flex;align-items:center;gap:8px}
.edu-todo-sort{width:auto;min-width:126px;font-size:12px;padding-top:7px;padding-bottom:7px}
.edu-todo-groups{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;align-items:start}
.edu-scene-card{height:340px;display:flex;flex-direction:column;padding:14px 16px 12px;border:1px solid var(--edu-line-strong);border-left:3px solid var(--edu-primary-bg);border-radius:32px;background:var(--edu-paper);box-shadow:0 10px 24px -18px rgba(20,25,35,.30)}
.edu-scene-head{display:flex;align-items:center;gap:8px;flex:none}
.edu-scene-mark{display:inline-grid;place-items:center;width:23px;height:23px;border-radius:50%;background:var(--edu-soft);color:var(--edu-ink);font-size:11px;font-weight:500}
.edu-scene-head h3{margin:0;font-size:13.5px;font-weight:500;color:var(--edu-ink)}
.edu-scene-count{margin-left:auto;padding:3px 8px;border-radius:999px;background:var(--edu-soft);color:var(--edu-muted);font-size:10.5px;white-space:nowrap}
.edu-scene-head .edu-icon-btn{margin-left:2px;width:26px;height:26px;font-size:18px}
.edu-scene-list{list-style:none;margin:10px 0 0;padding:0 4px 0 0;flex:1;min-height:0;overflow:auto}
.edu-scene-item{display:flex;align-items:flex-start;gap:10px;padding:11px 0;border-bottom:1px solid var(--edu-line)}
.edu-scene-item:last-child{border-bottom:0;padding-bottom:4px}
.edu-scene-item[data-done="true"]{opacity:.52}
.edu-scene-item-main{min-width:0;flex:1;display:flex;flex-direction:column;gap:5px}
.edu-scene-item-title{font-size:13px;line-height:1.4;font-weight:500;color:var(--edu-ink);word-break:break-word}
.edu-scene-tags{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.edu-scene-tag{padding:2px 7px;border-radius:999px;background:var(--edu-soft);color:var(--edu-muted);font-size:10.5px;line-height:1.5}
.edu-scene-date{background:var(--edu-soft);color:var(--edu-primary-bg)}
.edu-scene-item[data-done="true"] .edu-scene-date{background:var(--edu-soft);color:var(--edu-muted)}
.edu-memo-calendar{border:1px solid var(--edu-line-strong);border-radius:32px;background:var(--edu-paper);padding:16px 18px;box-shadow:0 10px 24px -18px rgba(20,25,35,.30)}
.edu-memo-head{display:flex;align-items:flex-end;justify-content:space-between;gap:12px;margin-bottom:12px}
.edu-memo-head h2{margin:0;font-size:16px;font-weight:500}
.edu-memo-head p{margin:3px 0 0}
.edu-memo-month{font-size:12px;color:var(--edu-muted)}
.edu-calendar-nav{display:flex;align-items:center;gap:6px}
.edu-calendar-nav .edu-btn{width:28px;padding:4px 0;height:26px;font-size:14px}
.edu-memo-layout{display:grid;grid-template-columns:minmax(220px,280px) minmax(0,1fr);gap:16px;align-items:stretch}
.edu-calendar{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:3px;align-content:start}
.edu-calendar-week{text-align:center;font-size:10px;color:var(--edu-faint);padding:3px 0 5px}
.edu-calendar-day{position:relative;aspect-ratio:1;border:1px solid transparent;border-radius:50%;background:transparent;color:var(--edu-muted);font:inherit;font-size:11px;cursor:pointer}
.edu-calendar-day:hover{background:var(--edu-soft)}
.edu-calendar-day[data-current="true"]{background:var(--edu-soft);box-shadow:inset 0 0 0 1px var(--edu-line-strong)}
.edu-calendar-day[data-selected="true"]{background:var(--edu-primary-bg);color:#fff;border-color:var(--edu-primary-bg);box-shadow:none}
.edu-calendar-mark{position:absolute;left:50%;bottom:3px;width:3px;height:3px;margin-left:-1.5px;border-radius:50%;background:var(--edu-primary-bg)}
.edu-calendar-day[data-selected="true"] .edu-calendar-mark{background:#fff}
.edu-memo-due{list-style:none;margin:0;padding:6px 9px;border-radius:12px;background:var(--edu-soft);max-height:74px;overflow:auto;display:flex;flex-direction:column;gap:3px}
.edu-memo-due li{font-size:11.5px;line-height:1.4;color:var(--edu-ink);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.edu-memo-editor{display:flex;flex-direction:column;gap:6px;min-width:0}
.edu-memo-selected-row{display:flex;align-items:center;justify-content:space-between;gap:8px}
.edu-memo-selected{font-size:11px;color:var(--edu-muted)}
.edu-memo-selected-row .edu-icon-btn{width:26px;height:26px;font-size:18px}
.edu-memo-add{display:flex;gap:6px;align-items:center}
.edu-memo-add .edu-input{flex:1;min-width:0}
.edu-memo-editor textarea{flex:1;min-height:94px;resize:vertical;font-size:12.5px;line-height:1.55}
.edu-memo-due li{display:flex;align-items:center;gap:7px;font-size:11.5px;line-height:1.4;color:var(--edu-ink)}
.edu-memo-due .edu-reminder-check{flex:0 0 16px;width:16px;height:16px}
.edu-memo-due li>span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.edu-notify-center{padding-bottom:0}
.edu-body:has(.edu-notify-center){padding-bottom:16px}
@media (max-width: 900px){
  .edu-todo-groups,.edu-memo-layout{grid-template-columns:1fr}
  .edu-notify-head{align-items:flex-start;flex-direction:column;gap:4px}
  .edu-todo-toolbar{align-items:flex-start;flex-direction:column}
  .edu-notify-stats{flex-wrap:wrap;gap:12px}
}

.edu-knowledge-search{max-width:820px;margin:0 auto;width:100%}
.edu-knowledge-search .edu-input{
  border:1px solid var(--edu-line-strong)!important;
  background:var(--edu-paper)!important;
  box-shadow:inset 0 1px 0 rgba(255,255,255,.75),0 2px 6px -4px rgba(20,25,35,.18);
}
body[data-ds-dark-theme] .edu-knowledge-search .edu-input{box-shadow:inset 0 1px 0 rgba(255,255,255,.05)}
html.edu-frameless .pI_x6G_frame{padding-top:26px;padding-left:8px;box-sizing:border-box}
#edu-titlebar{height:26px!important;border-radius:32px 32px 0 0!important}
#edu-titlebar .etb-win,#edu-titlebar .etb-win button{height:26px!important}




/* Meeting center */
.edu-meeting-page{display:flex;flex-direction:column;gap:14px;max-width:1180px;margin:0 auto;width:100%;height:100%;min-height:0}
.edu-meeting-head h1{margin:2px 0 0;font-size:23px;line-height:1.3;font-weight:500;letter-spacing:-.02em;color:var(--edu-ink)}
.edu-meeting-layout{display:grid;grid-template-columns:300px minmax(0,1fr);gap:14px;align-items:stretch;flex:1 1 auto;min-height:0}
.edu-meeting-side{display:flex;flex-direction:column;gap:10px;min-width:0;min-height:0}
.edu-meeting-tabs{display:flex;gap:4px;padding:4px;border:1px solid var(--edu-line-strong);border-radius:999px;background:var(--edu-paper)}
.edu-meeting-tabs button{flex:1;border:0;background:transparent;border-radius:999px;padding:6px 8px;font:inherit;font-size:12px;color:var(--edu-muted);cursor:pointer}
.edu-meeting-tabs button[data-active="true"]{background:var(--edu-soft-strong);color:var(--edu-ink)}
.edu-meeting-list{display:flex;flex-direction:column;gap:6px;min-height:0;flex:1 1 auto;max-height:none;overflow-y:auto;padding-right:2px}
.edu-meeting-card{display:flex;flex-direction:column;gap:5px;width:100%;padding:11px 13px;border:1px solid var(--edu-line-strong);border-radius:20px;background:var(--edu-paper);color:var(--edu-ink);font:inherit;text-align:left;cursor:pointer}
.edu-meeting-card:hover{background:var(--edu-soft)}
.edu-meeting-card[data-active="true"]{border-color:var(--edu-ink);box-shadow:inset 3px 0 0 var(--edu-primary-bg)}
.edu-meeting-card strong{font-size:12.5px;font-weight:500;line-height:1.4}
.edu-meeting-type{align-self:flex-start;padding:2px 7px;border-radius:999px;background:var(--edu-soft);color:var(--edu-muted);font-size:10px}
.edu-recording-error{padding:12px 14px;border:1px solid var(--edu-line-strong);border-radius:20px;background:var(--edu-paper)}
.edu-recording-error strong{display:block;font-size:12.5px;font-weight:500;color:var(--edu-ink)}
.edu-recording-error p{margin:4px 0 8px}
.edu-meeting-detail>.edu-card,.edu-meeting-detail>div>.edu-card{background:var(--edu-paper)}
.edu-meeting-detail-head{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;margin-bottom:12px}
.edu-meeting-detail-head h2{margin:0;font-size:17px;line-height:1.35;font-weight:500;color:var(--edu-ink)}
.edu-meeting-detail-head p{margin:3px 0 0}
.edu-meeting-summary{margin:0 0 12px;font-size:12.5px;line-height:1.65;color:var(--edu-muted)}
.edu-meeting-block{padding:14px 16px;border:1px solid var(--edu-line-strong);border-radius:26px;background:var(--edu-paper);margin-bottom:12px}
.edu-meeting-block h3{margin:0;font-size:13.5px;font-weight:500;color:var(--edu-ink)}
.edu-meeting-point-list{display:flex;flex-direction:column;gap:2px;margin-top:10px}
.edu-meeting-point{display:flex;align-items:flex-start;gap:8px;padding:7px 0;border-bottom:1px solid var(--edu-line)}
.edu-meeting-point:last-child{border-bottom:0}
.edu-meeting-point .edu-check{flex:1;min-width:0;margin:0;font-size:12.5px;line-height:1.45}
.edu-meeting-minutes{background:var(--edu-paper)}
.edu-meeting-minutes .edu-minutes{margin:8px 0 0;max-height:260px;overflow:auto;font-size:12px;line-height:1.7;white-space:pre-wrap}
body[data-ds-dark-theme] .edu-meeting-side .edu-meeting-tabs,body[data-ds-dark-theme] .edu-meeting-card,body[data-ds-dark-theme] .edu-meeting-block{background:var(--edu-paper)}
@media (max-width:900px){
  .edu-meeting-layout{grid-template-columns:1fr}
  .edu-meeting-list{max-height:none}
}
/* Resource center */
.edu-knowledge{max-width:1180px;gap:12px}
.edu-knowledge-head{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;padding:2px 2px 4px}
.edu-knowledge-head h1{margin:2px 0 0;font-size:23px;line-height:1.3;font-weight:500;letter-spacing:-.02em;color:var(--edu-ink)}
.edu-knowledge-head-actions{display:flex;gap:8px;align-items:center}
.edu-knowledge-searchbar{display:flex;align-items:center;gap:10px;flex-wrap:wrap;padding:8px;border:1px solid var(--edu-line-strong);border-radius:32px;background:var(--edu-paper)}
.edu-knowledge-scope{flex:0 0 132px;min-height:40px;max-width:none!important}
.edu-knowledge-searchbar .edu-input{flex:1;min-width:180px;max-width:none;min-height:40px;border:1px solid var(--edu-line-strong)}
.edu-knowledge-searchbar .edu-btn{flex:none}
.edu-knowledge-columns{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;align-items:stretch}
.edu-knowledge-list-card{padding:14px 16px;min-height:240px;display:flex;flex-direction:column}
.edu-knowledge-list-card h3{margin-bottom:8px}
.edu-resource-list{display:flex;flex-direction:column;gap:2px}.edu-todo-toolbar[data-collapsed="true"],.edu-todo-groups[data-collapsed="true"]{display:none}.edu-lesson-layout{order:1}.edu-lesson-workbench{order:2;display:flex;flex-direction:column;gap:14px;margin-top:12px;background:var(--edu-paper)}.edu-lesson-workbench .edu-lesson-history{order:1}.edu-lesson-workbench .edu-lesson-files{order:2;margin-top:0;padding-top:12px;border-top:1px solid var(--edu-line)}.edu-lesson-workbench .edu-lesson-files .edu-card{border:0!important;box-shadow:none!important;padding:0!important;background:transparent!important}.edu-lesson-files-body{display:flex;flex-direction:column;gap:10px}.edu-lesson-workbench .edu-lesson-files .edu-list{display:flex;flex-direction:column;gap:8px}.edu-lesson-workbench .edu-lesson-files .edu-list>li{margin:0}.edu-lesson-share{margin-top:0!important}.edu-resource-list.edu-scroll,.edu-list.edu-scroll{max-height:260px;overflow-y:auto;padding-right:4px;overscroll-behavior:contain;scrollbar-width:thin}
.edu-resource-row{display:flex;align-items:center;gap:10px;width:100%;padding:9px 4px;border:0;border-radius:12px;background:transparent;color:var(--edu-ink);font:inherit;text-align:left;cursor:pointer}
.edu-resource-row:hover{background:var(--edu-soft)}
.edu-resource-glyph{display:grid;place-items:center;flex:0 0 28px;width:28px;height:28px;border:1px solid var(--edu-line-strong);border-radius:8px;background:var(--edu-paper);color:var(--edu-muted);font-size:11px;font-weight:500}
.edu-resource-row-main{flex:1;min-width:0;display:flex;flex-direction:column;gap:2px}
.edu-resource-row-main strong{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:12.5px;font-weight:500}
.edu-resource-row-main .edu-meta{font-size:10.5px}
.edu-resource-size{flex:none;font-size:10.5px;color:var(--edu-muted)}
.edu-knowledge-cta{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:14px 16px;border:1px dashed var(--edu-line-strong);border-radius:24px;background:var(--edu-paper)}
.edu-knowledge-cta strong{font-size:12.5px;font-weight:500}
.edu-knowledge-cta p{margin:2px 0 0}
.edu-knowledge-results{margin-top:0}
.edu-knowledge .edu-empty{min-height:100px}
body[data-ds-dark-theme] .edu-knowledge-list-card,body[data-ds-dark-theme] .edu-knowledge-searchbar,body[data-ds-dark-theme] .edu-knowledge-cta{background:var(--edu-paper)}
@media (max-width:820px){
  .edu-knowledge-head{align-items:flex-start;flex-direction:column}
  .edu-knowledge-columns{grid-template-columns:1fr}
  .edu-knowledge-searchbar .edu-input{flex-basis:100%}
}
/* Final control contrast and neutral primary buttons */
.edu-input,.edu-select{border:1px solid var(--edu-line-strong);background:var(--edu-paper)}
.edu-input:hover,.edu-select:hover{border-color:var(--edu-muted)}
.edu-input:focus,.edu-select:focus{border-color:var(--edu-ink);box-shadow:0 0 0 3px var(--edu-soft-strong)}
body[data-ds-dark-theme] .edu-input,body[data-ds-dark-theme] .edu-select{border-color:var(--edu-line-strong);background:var(--edu-paper)}
body[data-ds-dark-theme] .edu-input:hover,body[data-ds-dark-theme] .edu-select:hover{border-color:var(--edu-muted)}
.edu-form-grid .edu-field .edu-input,.edu-form-grid .edu-field .edu-select{max-width:none;width:100%}
.edu-card{border-color:var(--edu-line-strong)}
.edu-btn-primary,.uV2eYG_primary{background:#18181b!important;border-color:#18181b!important;color:#fff!important;box-shadow:0 8px 18px -12px rgba(0,0,0,.55)!important}
.edu-btn-primary:hover,.uV2eYG_primary:hover{background:#000!important;border-color:#000!important}
body[data-ds-dark-theme] .edu-btn-primary,body[data-ds-dark-theme] .uV2eYG_primary{background:#f4f4f5!important;border-color:#f4f4f5!important;color:#18181b!important}
body[data-ds-dark-theme] .edu-btn-primary:hover,body[data-ds-dark-theme] .uV2eYG_primary:hover{background:#d4d4d8!important;border-color:#d4d4d8!important}
.edu-subtabs button[data-active="true"]{background:#18181b!important;border-color:#18181b!important;color:#fff!important}
body[data-ds-dark-theme] .edu-subtabs button[data-active="true"]{background:#f4f4f5!important;border-color:#f4f4f5!important;color:#18181b!important}
.edu-stat-link,.edu-school-more{color:var(--edu-ink)}

/* 作业右侧面板单独滚动，底部导航使用宿主的分段按钮与主题。 */
.edu-body:has(> .edu-hw-shell){display:flex;max-width:none;padding:0;overflow:hidden}
.edu-hw-shell{width:100%;height:100%;min-width:0;min-height:0;display:flex;flex-direction:column}
.edu-hw-shell .hw-scroll{flex:1;min-height:0;overflow:auto}
.edu-hw-shell .hw-content{width:100%;max-width:1236px;margin:0 auto;box-sizing:border-box;padding:22px 28px 16px;display:flex;flex-direction:column;gap:14px}
.edu-hw-shell .hw-content>*,.edu-hw-shell .hw-columns>*,.edu-hw-shell .hw-shortcuts>*{min-width:0}
.edu-hw-shell .hw-content>section,.edu-hw-shell .hw-content>.edu-col,.edu-hw-shell .hw-content>.edu-homework-layout{animation:edu-panel-in 180ms var(--edu-spring) both}
.edu-hw-shell .hw-metrics{flex-wrap:wrap}
.edu-hw-shell .hw-shortcuts{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}
.edu-hw-shell .hw-shortcut{display:grid;gap:5px;text-align:start;font:inherit;color:var(--edu-ink);cursor:pointer}
.edu-hw-shell .hw-shortcut strong{font-size:15px;font-weight:550}
.edu-hw-shell .hw-columns{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}
.edu-hw-shell .hw-line{display:grid;justify-items:start;text-align:start;width:100%;gap:3px;overflow-wrap:anywhere}
.edu-hw-shell .hw-footer{flex:none;display:flex;justify-content:center;align-items:center;padding:8px 6px 13px}
.edu-hw-shell .hw-dock{max-width:100%;box-sizing:border-box;margin:0;border-color:var(--edu-line-strong);background:var(--edu-paper);box-shadow:0 8px 24px -14px var(--edu-muted)}
.edu-hw-shell .hw-dock button{min-width:0;white-space:nowrap;padding:8px clamp(6px,1.2vw,20px);transition:background var(--edu-fast) var(--edu-ease),transform var(--edu-fast) var(--edu-spring)}
.edu-hw-shell .hw-dock button:active{transform:scale(.96)}
.edu-hw-shell .hw-dock button:focus-visible{outline:2px solid var(--edu-ink);outline-offset:-3px}
.edu-hw-shell .edu-col{width:100%;min-width:0}
.edu-hw-shell .edu-col>.edu-card{flex:none}
.edu-hw-shell .edu-field-wide{grid-column:1/-1}
.edu-hw-shell textarea{max-width:100%;overflow-wrap:anywhere;resize:vertical}
.edu-hw-shell .edu-item{overflow-wrap:anywhere;min-width:0}
.edu-hw-shell .edu-card{box-sizing:border-box}
.edu-hw-shell .edu-select{max-width:100%}
.edu-hw-shell .hw-library-layout{grid-template-columns:repeat(2,minmax(0,1fr));align-items:stretch}
.edu-hw-shell .hw-exam-layout{grid-template-columns:minmax(0,12fr) minmax(0,13fr);align-items:stretch}
.hw-exam-overview{container:exam-overview / inline-size}
@container exam-overview (min-width:480px){
  .edu-hw-shell .hw-exam-fields{grid-template-columns:minmax(0,1fr) minmax(0,.8fr) minmax(0,1.5fr)}
  .hw-exam-fields>.edu-field-wide:has(input){grid-column:auto}
  .edu-hw-shell .hw-exam-library{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
  .hw-exam-library>h3,.hw-exam-library>.hw-library-row:last-child{grid-column:1/-1}
  .hw-exam-library>.hw-library-row{display:flex;flex-direction:column;justify-content:space-between;margin:0}
}
.edu-hw-shell :is(.hw-library-layout,.hw-exam-layout)>.edu-card:nth-child(2){position:static}
.hw-exam-questions{display:flex;flex-direction:column}
.hw-exam-questions>.edu-row{margin-bottom:12px}
.hw-library-row{min-width:0;margin-bottom:12px}
.hw-library-row:last-child{margin-bottom:0}
.hw-library-row header{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:5px}
.edu-hw-shell .hw-library-select{position:relative;display:grid;grid-template-columns:minmax(0,1fr) auto 12px;align-items:center;gap:8px;width:100%;padding:4px 10px;box-sizing:border-box}
.hw-library-select>span{overflow:hidden;white-space:nowrap;text-overflow:ellipsis;min-width:0}
.hw-library-select>select{position:absolute;inset:0;width:100%;height:100%;opacity:0;cursor:pointer}
.hw-library-select>select:disabled{cursor:default}
.hw-library-select>button{position:relative;z-index:1}
.hw-library-select::after{content:"";width:6px;height:6px;border:solid currentColor;border-width:0 1.5px 1.5px 0;transform:translateY(-2px) rotate(45deg);pointer-events:none}
.hw-library-select:focus-within{outline:2px solid var(--edu-ink);outline-offset:1px}
@container homework (max-width:740px){
  .hw-bank-row{grid-template-columns:minmax(0,1fr)}
  .edu-hw-shell .hw-content{padding:16px}
  .edu-hw-shell .hw-shortcuts{grid-template-columns:repeat(2,minmax(0,1fr))}
  .edu-hw-shell .hw-columns,.edu-hw-shell .edu-homework-layout{grid-template-columns:minmax(0,1fr)}
  .edu-hw-shell .edu-homework-layout>.edu-card:nth-child(2){position:static}
}
.edu-hw-shell{container:homework / inline-size}

.edu-hw-grade-section { container-type: inline-size; }
.edu-hw-grade-review {
	display: grid;
	grid-template-columns: minmax(8rem, .65fr) minmax(0, 1.4fr) minmax(0, 1fr);
	gap: 18px;
	align-items: start;
}
.edu-hw-grade-review > div { min-width: 0; }
.edu-hw-grade-review > div + div { border-inline-start: 1px solid var(--edu-line); padding-inline-start: 18px; }
.edu-hw-grade-text { white-space: pre-wrap; overflow-wrap: anywhere; }
@container (max-width: 680px) {
	.edu-hw-grade-review { grid-template-columns: 1fr; }
	.edu-hw-grade-review > div + div { border-inline-start: 0; padding-inline-start: 0; border-top: 1px solid var(--edu-line); padding-top: 12px; }
}

`;

		const homeworkQuestionStyle = `
.edu-hw-shell .hw-content>.hw-columns{align-items:stretch}
.edu-hw-shell .hw-progress-list>li+li{border-top:1px solid var(--edu-line)}
.edu-hw-shell .hw-progress-list .hw-progress-row{display:grid;grid-template-columns:auto minmax(0,1fr) auto;align-items:center;gap:4px 9px;padding:10px 8px;width:100%;box-sizing:border-box;text-align:start}
.hw-progress-row>.hw-material-kind{padding:2px 7px;border-radius:6px;white-space:nowrap;font-size:12px;font-weight:600;line-height:1.5;color:#245879;background:#e7f1f8}
.hw-progress-row>.hw-material-kind[data-kind="exam"]{color:#60408a;background:#f0eafa}
body[data-ds-dark-theme] .hw-progress-row>.hw-material-kind{color:#aed8f5;background:#1f3748}
body[data-ds-dark-theme] .hw-progress-row>.hw-material-kind[data-kind="exam"]{color:#d9c2fa;background:#3a2d4a}
.hw-progress-row>strong{min-width:0;max-width:100%;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
.hw-progress-row>.hw-received{justify-self:end;white-space:nowrap;font-size:13px;font-variant-numeric:tabular-nums}
.hw-progress-row>small.edu-meta{grid-column:2/-1;overflow-wrap:anywhere}
.edu-hw-shell .hw-content:has(>.hw-bank-layout){max-width:none}
.edu-hw-shell .hw-bank-layout{display:flex;flex:none;flex-direction:column;align-items:stretch;gap:20px}
.hw-bank-layout>*{flex:none;min-width:0}
.hw-bank-row{display:grid;grid-template-columns:minmax(0,2.2fr) minmax(300px,1fr);gap:20px;align-items:start}
.hw-bank-row>.edu-card{position:relative;top:auto;min-width:0}
.hw-bank-row>.hw-history-card{display:flex;flex-direction:column;height:var(--hw-card-height,auto);overflow:clip}
.hw-history-card>:not(.hw-question-list){flex:none}
.hw-history-card .hw-question-list{flex:1 1 0;min-height:0;overflow:clip}
.hw-history-card .hw-question-list>li{flex:none}
.hw-history-card .hw-full-question{display:none}
.hw-history-card .hw-question-list:not(.hw-measuring)>[data-tall-question]:not([data-off-page]){height:100%;box-sizing:border-box;display:flex;flex-direction:column;align-items:stretch}
.hw-history-card .hw-question-list:not(.hw-measuring)>[data-tall-question]>div:first-child{min-height:0;overflow:hidden}
.hw-history-card .hw-question-list:not(.hw-measuring)>[data-tall-question] .hw-full-question{display:inline-flex}
@media (prefers-reduced-motion:no-preference){
  .edu-hw-shell .hw-history-card:hover{transform:translateY(-1px)}
}
.edu-hw-shell .hw-question-pages,.edu-hw-shell .hw-question-pages form{display:flex;flex-flow:row nowrap;align-items:center;gap:4px}
.edu-hw-shell .hw-question-pages{max-width:100%;overflow-x:auto;padding:2px 0;scrollbar-width:thin}
.edu-hw-shell .hw-question-pages>*{flex:none;white-space:nowrap}
.edu-hw-shell .hw-question-pages form{width:auto;margin:0}
.edu-hw-shell .hw-question-pages .edu-input{width:4.5em;box-sizing:border-box}
.edu-hw-shell .hw-page-gap{min-width:1.25em;text-align:center;color:var(--edu-ink);font-weight:600}
.hw-question-list:not(.hw-measuring)>[data-off-page]{display:none}
.edu-hw-shell .hw-bounded-list{max-height:min(420px,52vh);min-height:0;overflow-y:auto;overflow-x:hidden;scrollbar-gutter:stable;scrollbar-width:thin;padding-inline-end:4px}
@container homework (width > 740px){.hw-exam-questions>.hw-bounded-list{contain:size;max-height:none;flex:1}}
.edu-hw-shell .hw-bounded-list>li{flex:none}
.edu-hw-shell .hw-bounded-list:focus-visible{outline:2px solid var(--edu-ink);outline-offset:2px}
.hw-history-card>dialog:not([open]){display:none}
.hw-studio:has(.hw-report) .hw-content{min-height:100%;padding-bottom:28px;gap:14px}
.hw-studio .hw-report{flex:1;display:grid;grid-template-columns:minmax(0,.85fr) minmax(0,1.15fr);align-items:stretch;gap:16px}
.hw-report>.edu-error{grid-column:1/-1}
.hw-studio .hw-rpt-card{box-sizing:border-box;min-width:0;padding:clamp(18px,2vw,28px);border:1px solid var(--hw-edge);border-radius:16px;background:var(--edu-paper);display:flex;flex-direction:column}
.hw-studio .hw-rpt-card h3{margin:0;font-size:18px;letter-spacing:-.025em}
.hw-studio .hw-rpt-card h4{margin:0;font-size:14px}
.hw-rpt-context,.hw-rpt-cap small,.hw-rpt-counts dt,.hw-rpt-roster small,.hw-rpt-error-n small,.hw-rpt-detail{color:var(--hw-muted)}
.hw-rpt-context{font-size:13px;margin:9px 0 0;overflow-wrap:anywhere}
.hw-rpt-cap,.hw-rpt-roster button{display:flex;align-items:center;justify-content:space-between;gap:8px}
.hw-studio .hw-rpt-completion{gap:0}
.hw-sample-label{border:1px solid var(--hw-edge);border-radius:5px;padding:2px 7px;font-size:11px;color:var(--hw-muted)}
.hw-studio{--hw-submitted:#e69536;--hw-outstanding:#c84448}
[data-ds-dark-theme] .hw-studio{--hw-submitted:#f2ad55;--hw-outstanding:#f07178}
.hw-class-figure{flex:1;display:flex;flex-wrap:wrap;align-items:center;justify-content:center;align-content:center;gap:clamp(16px,2vw,36px);margin:16px 0 8px;padding:clamp(10px,1.4vw,22px);border-radius:12px;background:linear-gradient(145deg,color-mix(in srgb,var(--hw-submitted) 5%,var(--edu-paper)),var(--edu-paper) 78%);border:1px solid var(--hw-edge)}
.hw-ring-wrap{position:relative;flex:0 1 clamp(190px,19vw,290px);min-width:0;max-width:100%;aspect-ratio:1}
.hw-completion-ring{display:block;width:100%;height:100%}
.hw-ring-center{position:absolute;inset:0;display:grid;place-content:center;justify-items:center;gap:3px;pointer-events:none}
.hw-ring-center strong{font-size:clamp(32px,3.5vw,54px);line-height:1.1;letter-spacing:-.055em;font-variant-numeric:tabular-nums;font-weight:650;color:var(--edu-ink)}
.hw-ring-center span,.hw-ring-label,.hw-class-note{font-size:13px;color:var(--hw-muted)}
.hw-ring-legend{display:grid;gap:12px;min-width:88px}
.hw-ring-legend>div{display:flex;align-items:center;justify-content:space-between;gap:13px}
.hw-ring-legend b{font-size:20px;font-variant-numeric:tabular-nums}
.hw-ring-legend small{font-size:12px;color:var(--hw-muted);font-weight:400}
.hw-ring-label{display:flex;align-items:center;gap:7px;white-space:nowrap}
.hw-ring-label i,.hw-missing-name::before{width:9px;height:9px;border-radius:50%;background:var(--hw-submitted)}
.hw-ring-label i[data-status=missing]{background:var(--hw-outstanding)}
.hw-class-note{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:10px 0 17px}.hw-class-note b{color:var(--edu-ink);margin-left:4px}
.hw-rpt-names{border-top:1px solid var(--hw-edge);padding:12px 0}.hw-rpt-names .hw-missing-list{margin:6px 0 0;padding:2px 0;font-size:13px;color:var(--hw-muted);display:flex;align-items:center;flex-wrap:wrap;gap:4px}
.hw-missing-name{display:inline-flex;align-items:center;gap:6px;background:var(--hw-tint);color:var(--edu-ink);padding:4px 8px;border-radius:5px}
.hw-missing-name::before{content:"";display:block;background:var(--hw-outstanding);height:7px;width:7px}
.hw-rpt-roster{border-top:1px solid var(--hw-edge);padding-top:12px;font-size:13px}
.hw-drill{position:relative;min-width:0}
.hw-drill>button{width:100%;border:0;background:transparent;color:inherit;font:inherit;text-align:left;cursor:pointer;border-radius:5px}
.hw-drill>button:is(:hover,:focus-visible){background:var(--hw-tint)}
.hw-drill-preview{position:absolute;z-index:3;left:0;bottom:100%;width:max-content;max-width:min(100%,34rem);max-height:36vh;overflow:auto;box-sizing:border-box;padding:10px 12px;border:1px solid var(--hw-edge);border-radius:8px;background:var(--edu-paper);color:var(--edu-ink);box-shadow:0 4px 18px #0002;font-size:13px;line-height:1.55;overflow-wrap:anywhere;white-space:pre-line;visibility:hidden;opacity:0;transition:opacity 140ms ease,visibility 0s linear 140ms}
.hw-rpt-cap .hw-drill-preview{bottom:auto;top:100%;left:auto;right:0;width:22em;max-width:min(62vw,22em)}
.hw-rpt-cap .hw-drill>button,.hw-rpt-roster button{padding:4px 0;font-size:13px}
.hw-rpt-cap .hw-drill>button{color:var(--hw-muted)}
.hw-drill.is-preview-open>.hw-drill-preview{visibility:visible;opacity:1;transition:opacity 250ms ease,visibility 0s linear 0s}
.hw-drill>button:focus-visible+.hw-drill-preview{visibility:visible;opacity:1}
@media (prefers-reduced-motion:reduce){.hw-drill-preview{transition:none!important}}
.hw-rpt-dialog{width:min(580px,calc(100% - 32px));max-height:min(72vh,660px);box-sizing:border-box;overflow:auto;padding:0;border:1px solid var(--hw-edge);border-radius:14px;color:var(--edu-ink);background:var(--edu-paper);box-shadow:0 16px 56px #0003}
.hw-rpt-dialog::backdrop{background:#0005}
.hw-rpt-dialog header{position:sticky;z-index:1;top:0;display:flex;align-items:center;justify-content:space-between;gap:12px;padding:14px 20px;border-bottom:1px solid var(--hw-edge);background:var(--edu-paper)}
.hw-rpt-dialog h3,.hw-rpt-dialog h4{margin:0}
.hw-rpt-detail{padding:16px 20px;overflow-wrap:anywhere;white-space:pre-line}
.hw-rpt-detail p{margin:4px 0 12px}
.hw-rpt-table table{border-collapse:collapse;width:100%;font-size:13px}
.hw-rpt-table :is(th,td){text-align:left;padding:7px;border-bottom:1px solid var(--hw-edge)}
.hw-rpt-table thead{color:var(--hw-muted)}
.hw-rpt-errors{flex:1;display:flex;flex-direction:column;justify-content:space-evenly;padding-top:14px}
.hw-rpt-errors .hw-drill+.hw-drill{border-top:1px solid var(--hw-edge)}
.hw-rpt-errors button{display:grid;grid-template-columns:54px minmax(0,1fr) auto;align-items:center;gap:12px;padding:10px 0}
.hw-rpt-qno{font-size:13px;background:var(--hw-tint);text-align:center;padding:6px 2px;border-radius:6px;color:var(--edu-ink)}
.hw-rpt-error-main{display:grid;gap:7px}.hw-rpt-error-main strong{font-weight:550;font-size:14px}.hw-rpt-error-n{display:grid;text-align:right;gap:2px}.hw-rpt-error-n b{font-size:13px}.hw-rpt-error-n small{font-size:11px}
.hw-rpt-track{display:block;height:7px;border-radius:8px;background:var(--hw-tint);overflow:hidden}.hw-rpt-track i{display:block;height:100%;border-radius:inherit;background:var(--hw-accent)}
@container homework (max-width:760px){.hw-studio .hw-report{grid-template-columns:1fr}.hw-rpt-progress{padding:16px 0}.hw-rpt-errors button{grid-template-columns:48px minmax(0,1fr) auto;gap:8px}}
.edu-hw-shell.hw-studio{--hw-muted:var(--edu-muted,#656c71);--hw-tint:color-mix(in srgb,var(--edu-ink) 4%,var(--edu-paper));--hw-accent:#55756d;--hw-edge:color-mix(in srgb,var(--edu-ink) 13%,transparent)}
[data-ds-dark-theme] .edu-hw-shell.hw-studio{--hw-accent:#9cbeb3}
.hw-studio .hw-content{max-width:1190px;gap:18px;padding-bottom:36px}
.hw-studio .hw-pages{display:flex;align-items:center;gap:4px;width:fit-content;max-width:100%;padding:4px;border-radius:12px;border:1px solid var(--hw-edge);background:var(--hw-tint)}
.hw-studio .hw-pages button{display:flex;gap:7px;align-items:center;justify-content:center;border:0;background:transparent;color:var(--hw-muted);font:inherit;font-size:13px;padding:8px 15px;cursor:pointer;border-radius:8px}
.hw-studio .hw-pages button[aria-current]{background:var(--edu-ink);color:var(--edu-paper);font-weight:650}
.hw-studio .edu-card{min-width:0;box-shadow:none;transform:none;border:1px solid var(--hw-edge);border-radius:16px}
.hw-studio .hw-sheet,.hw-studio .hw-panel{padding:clamp(16px,2.3vw,26px);background:var(--edu-paper)}
.hw-studio .hw-panel h3,.hw-studio .hw-sheet h3{display:flex;gap:8px;align-items:center;margin:0 0 16px;font-size:17px}
.hw-studio .hw-cap{display:flex;align-items:center;justify-content:space-between;gap:10px}
.hw-studio .hw-cap h3{margin:0}
.hw-studio .hw-count,.hw-studio .hw-small{font-size:12px;color:var(--hw-muted)}
.hw-studio .hw-count{padding:3px 9px;background:var(--hw-tint);border-radius:12px}
.hw-studio .hw-fields{display:grid;grid-template-columns:minmax(180px,2fr) repeat(2,minmax(110px,1fr));gap:14px;margin-bottom:20px}
.hw-studio .hw-fields label,.hw-studio .hw-key-fields label{display:grid;gap:5px;font-size:12px;color:var(--hw-muted)}
.hw-studio .hw-fields :is(input,select),.hw-studio .hw-key-fields input{width:100%;box-sizing:border-box;color:var(--edu-ink)}
.hw-studio .hw-sheet{padding:0;overflow:hidden}
.hw-studio .hw-sheet-head{padding:18px 24px;background:linear-gradient(108deg,var(--hw-tint),var(--edu-paper));border-bottom:1px solid var(--hw-edge)}
.hw-studio .hw-lines{padding:0 24px}
.hw-studio .hw-line-item{display:grid;grid-template-columns:32px minmax(0,1fr) auto;align-items:start;gap:12px;padding:16px 0 10px}
.hw-studio .hw-number{height:28px;width:28px;border:1px solid var(--hw-edge);border-radius:7px;display:grid;place-items:center;font-weight:600;font-variant-numeric:tabular-nums;color:var(--hw-accent);background:var(--hw-tint)}
.hw-studio .hw-stem{display:block;resize:vertical;min-height:32px;width:100%;box-sizing:border-box;color:var(--edu-ink);font:inherit;line-height:30px;padding:0 3px;border:0;border-radius:0;background:repeating-linear-gradient(to bottom,transparent 0 29px,var(--hw-edge) 29px 30px)}
.hw-studio .hw-key-fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:8px 0}
.hw-studio .hw-line-item summary{font-size:12px;cursor:pointer;color:var(--hw-muted);margin:6px 0}
.hw-studio .hw-remove{background:transparent;border:none;color:var(--hw-muted);font-size:21px;cursor:pointer;line-height:28px}
.hw-studio .hw-sheet-foot{padding:10px 24px 16px}
.hw-studio .hw-actions{margin-top:18px;display:flex;gap:10px;flex-wrap:wrap}
.hw-studio :is(.hw-intakes,.hw-analysis){display:grid;gap:14px;grid-template-columns:repeat(3,minmax(0,1fr))}
.hw-studio .hw-analysis{grid-template-columns:repeat(2,minmax(0,1fr))}
.hw-studio .hw-intake{display:flex;flex-direction:column;align-items:flex-start;min-width:0;padding:18px;gap:8px;border:1px solid var(--hw-edge);border-radius:12px;background:var(--hw-tint)}
.hw-studio .hw-intake .hw-small{margin:0 0 4px}
.hw-studio .hw-intake .edu-btn{margin-top:auto}
.hw-studio .hw-symbol{width:32px;height:32px;display:inline-grid;place-items:center;border-radius:9px;background:var(--edu-paper);border:1px solid var(--hw-edge);color:var(--hw-accent)}
.hw-studio .hw-review{display:grid;gap:14px}
.hw-studio .hw-paper-select{display:flex;align-items:center;gap:12px}
.hw-studio .hw-paper-select select{width:min(75%,540px);min-width:0;text-overflow:ellipsis}
.hw-studio .hw-chart-row{display:grid;grid-template-columns:minmax(70px,1fr) minmax(60px,1.6fr) auto;align-items:center;gap:10px;font-size:13px;margin:14px 0;overflow-wrap:anywhere}
.hw-studio .hw-track{border-radius:10px;height:8px;background:var(--hw-tint);box-shadow:inset 0 0 0 1px var(--hw-edge);overflow:hidden}
.hw-studio .hw-fill{display:block;background:var(--hw-accent);height:100%;border-radius:inherit}
.hw-studio .hw-donut-row{display:flex;align-items:center;gap:clamp(12px,3vw,36px);flex-wrap:wrap}
.hw-studio .hw-donut{position:relative;width:118px;height:118px;border-radius:50%;display:grid;place-items:center;background:conic-gradient(var(--hw-accent) var(--hw-rate),var(--hw-tint) 0);flex:none}
.hw-studio .hw-donut>strong{display:grid;place-items:center;align-content:center;width:88px;height:88px;background:var(--edu-paper);border-radius:50%;font-size:24px}
.hw-studio .hw-donut small{font-size:11px;font-weight:400;color:var(--hw-muted)}
.hw-studio .hw-legend{display:grid;gap:8px;min-width:95px;font-size:13px}
.hw-studio .hw-legend>div{display:flex;gap:20px;justify-content:space-between}
.hw-studio .hw-review-note{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px;padding:10px 14px;margin:0 0 16px;border-inline-start:3px solid var(--hw-accent);background:var(--hw-tint);border-radius:3px 8px 8px 3px}
.hw-studio .hw-original{margin:0 0 12px;background:var(--hw-tint);border:1px solid var(--hw-edge);border-radius:12px;overflow:hidden}
.hw-studio .hw-original figcaption{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;padding:10px 14px;font-size:13px}
.hw-studio .hw-original img{display:block;width:100%;max-height:48vh;object-fit:contain;background:var(--edu-paper)}
.hw-studio .hw-original .hw-small{padding:0 14px}
.hw-studio .hw-chart-empty{color:var(--hw-muted);margin:12px 0 0;font-size:13px}
.hw-studio .hw-chart-empty::before{content:"";display:block;height:32px;margin-bottom:12px;border-bottom:1px dashed var(--hw-edge);background:repeating-linear-gradient(90deg,transparent 0 calc(25% - 1px),var(--hw-edge) calc(25% - 1px) 25%)}
@container homework (max-width:680px){.hw-studio .hw-analysis,.hw-studio .hw-intakes{grid-template-columns:1fr}.hw-studio .hw-fields{grid-template-columns:1fr 1fr}.hw-studio .hw-fields label:first-child{grid-column:1/-1}.hw-studio .hw-pages button{font-size:12px;padding:7px}.hw-studio .hw-pages button svg{display:none}.hw-studio .hw-lines{padding:0 12px}.hw-studio .hw-line-item{gap:6px;grid-template-columns:26px minmax(0,1fr) 22px}.hw-studio .hw-key-fields{grid-template-columns:1fr}}
@container homework (max-width:740px){.hw-bank-row{grid-template-columns:minmax(0,1fr)}}
`;
		const OPAQUE_DROPDOWN_CSS = ".edu-combo{position:relative}.edu-combo:focus-within{z-index:2147483000}.edu-combo-list{background:#ffffff!important;background-image:none!important;opacity:1!important;z-index:2147483000!important;backdrop-filter:none!important;-webkit-backdrop-filter:none!important}[data-ds-dark-theme] .edu-combo-list,html[data-ds-dark-theme] .edu-combo-list{background:#242427!important;background-image:none!important;opacity:1!important}.edu-combo-item{background-color:transparent}.edu-combo-item[data-active=\"true\"]{background-color:#f1f1ee!important}[data-ds-dark-theme] .edu-combo-item[data-active=\"true\"]{background-color:#3a3a3c!important}";
		const UI_OVERRIDE_CSS = "/* ===== 教师工作台 2.0 · 仅取消红色，保留其他配色 =====\n   1) 红色 UI 元素改黑白灰\n   2) 会话只在自由问答显示\n   3) 去除多余小字\n*/\n\n/* 1. 红色变量统一改中性色，其他颜色保持原样 */\n:root {\n  --ref-red: #3f3f46;\n  --edu-primary-bg: #18181b;\n  --edu-primary-hover: #2c2c2e;\n  --edu-primary-ink: #ffffff;\n  --edu-primary-shadow: none;\n  --edu-danger: #52525b;\n  --edu-nav-active-line: #18181b;\n  --edu-sidebar-danger: #3f3f46;\n  --red: #52525b;\n  --red-soft: #f4f4f5;\n}\n.edu-page {\n  --ref-red: #3f3f46;\n}\n[data-slot=\"sidebar\"] {\n  --edu-nav-active-line: #18181b;\n  --edu-sidebar-active: rgba(17,17,19,.07);\n  --edu-sidebar-active-line: #18181b;\n  --edu-sidebar-danger: #3f3f46;\n}\n[data-ds-dark-theme],\nbody[data-ds-dark-theme],\n[data-ds-dark-theme] .edu-page,\n[data-ds-dark-theme] [data-slot=\"sidebar\"] {\n  --ref-red: #d4d4d8;\n  --edu-primary-bg: #f4f4f5;\n  --edu-primary-hover: #e4e4e7;\n  --edu-primary-ink: #18181b;\n  --edu-primary-shadow: none;\n  --edu-danger: #a1a1aa;\n  --edu-nav-active-line: #f4f4f5;\n  --edu-sidebar-active: rgba(255,255,255,.08);\n  --edu-sidebar-active-line: #f4f4f5;\n  --edu-sidebar-danger: #d4d4d8;\n  --red: #a1a1aa;\n  --red-soft: #2c2c2e;\n}\n\n/* 红色硬编码按钮、标记和状态统一改为黑白灰 */\n.edu-btn-primary,\n.uV2eYG_primary,\n.btn-red {\n  background: var(--edu-primary-bg, #18181b) !important;\n  border-color: var(--edu-primary-bg, #18181b) !important;\n  color: var(--edu-primary-ink, #fff) !important;\n  box-shadow: none !important;\n}\n.edu-btn-primary:hover,\n.uV2eYG_primary:hover,\n.btn-red:hover {\n  background: var(--edu-primary-hover, #2c2c2e) !important;\n  border-color: var(--edu-primary-hover, #2c2c2e) !important;\n}\n.edu-btn-primary svg,\n.uV2eYG_primary svg {\n  color: var(--edu-primary-ink, #fff) !important;\n}\n.edu-item[data-active=\"true\"] {\n  box-shadow: inset 3px 0 0 var(--edu-nav-active-line, #18181b) !important;\n}\n.edu-input:focus,\n.edu-select:focus,\n.edu-textarea:focus {\n  box-shadow: 0 0 0 3px rgba(17, 17, 19, .06) !important;\n}\n[data-ds-dark-theme] .edu-input:focus,\n[data-ds-dark-theme] .edu-select:focus,\n[data-ds-dark-theme] .edu-textarea:focus {\n  box-shadow: 0 0 0 3px rgba(255, 255, 255, .10) !important;\n}\n.edu-subtabs button[data-active=\"true\"] {\n  background: var(--edu-primary-bg, #18181b) !important;\n  color: var(--edu-primary-ink, #fff) !important;\n  box-shadow: none !important;\n}\n.pXSMma_previewBadge {\n  background: rgba(0, 0, 0, .05) !important;\n  color: #3f3f46 !important;\n  border-color: rgba(0, 0, 0, .10) !important;\n}\n[data-ds-dark-theme] .pXSMma_previewBadge {\n  background: rgba(255, 255, 255, .08) !important;\n  color: #d4d4d8 !important;\n  border-color: rgba(255, 255, 255, .14) !important;\n}\n#edu-titlebar .etb-win button[data-win=\"close\"]:hover {\n  background: #52525b !important;\n  color: #fff !important;\n}\n[data-ds-dark-theme] #edu-titlebar .etb-win button[data-win=\"close\"]:hover {\n  background: #a1a1aa !important;\n  color: #18181b !important;\n}\n.edu-notify-badge {\n  background: #52525b !important;\n  color: #fff !important;\n}\n[data-ds-dark-theme] .edu-notify-badge {\n  background: #d4d4d8 !important;\n  color: #18181b !important;\n}\n.edu-reminder-list>li[data-priority=\"urgent\"] .edu-reminder-check {\n  border-color: #52525b !important;\n}\n.edu-reminder-list>li[data-priority=\"urgent\"] .edu-reminder-date {\n  color: #52525b !important;\n}\n.edu-reminder-list>li[data-done=\"true\"] .edu-reminder-check {\n  background: #52525b !important;\n  border-color: #52525b !important;\n}\n[data-ds-dark-theme] .edu-reminder-list>li[data-priority=\"urgent\"] .edu-reminder-check {\n  border-color: #a1a1aa !important;\n}\n[data-ds-dark-theme] .edu-reminder-list>li[data-priority=\"urgent\"] .edu-reminder-date {\n  color: #a1a1aa !important;\n}\n[data-ds-dark-theme] .edu-reminder-list>li[data-done=\"true\"] .edu-reminder-check {\n  background: #a1a1aa !important;\n  border-color: #a1a1aa !important;\n}\n.edu-radar .edu-radar-area {\n  fill: rgba(82, 82, 91, .08) !important;\n  stroke: #52525b !important;\n}\n.edu-radar .edu-radar-dot,\n.edu-radar .edu-radar-value {\n  fill: #52525b !important;\n}\n[data-ds-dark-theme] .edu-radar .edu-radar-area {\n  fill: rgba(212, 212, 216, .10) !important;\n  stroke: #a1a1aa !important;\n}\n[data-ds-dark-theme] .edu-radar .edu-radar-dot,\n[data-ds-dark-theme] .edu-radar .edu-radar-value {\n  fill: #d4d4d8 !important;\n}\n.tag.red {\n  background: #f4f4f5 !important;\n  color: #3f3f46 !important;\n}\n[data-ds-dark-theme] .tag.red {\n  background: #2c2c2e !important;\n  color: #d4d4d8 !important;\n}\n.msg-err {\n  background: #f4f4f5 !important;\n  color: #3f3f46 !important;\n}\n[data-ds-dark-theme] .msg-err {\n  background: #2c2c2e !important;\n  color: #d4d4d8 !important;\n}\n.edu-account-avatar {\n  background: #52525b !important;\n  color: #fff !important;\n}\n/* 六维雷达：新六维标签与数值可读性 */\n.edu-radar svg {\n  max-width: 100% !important;\n}\n.edu-radar .edu-radar-label {\n  font-size: 16px !important;\n  font-weight: 500 !important;\n}\n.edu-radar .edu-radar-value {\n  font-size: 16px !important;\n  font-weight: 600 !important;\n}\n[data-ds-dark-theme] .edu-account-avatar {\n  background: #d4d4d8 !important;\n  color: #18181b !important;\n}\n\n/* 原生 dialog：焦点陷阱、Escape 关闭、浏览器顶层渲染 */\n.edu-native-dialog {\n  position: fixed;\n  inset: 0;\n  width: 100vw;\n  height: 100vh;\n  max-width: none;\n  max-height: none;\n  margin: 0;\n  padding: 0;\n  border: 0;\n  background: transparent;\n  color: inherit;\n  overflow: auto;\n}\n.edu-native-dialog::backdrop {\n  background: rgba(17, 18, 20, .2);\n}\n\n/* 2. 会话栏只在自由问答出现 */\n[data-slot=\"sidebar\"] .edu-session-head,\n[data-slot=\"sidebar\"] .edu-ai-children {\n  display: none !important;\n}\nbody[data-edu-free-chat=\"1\"] [data-slot=\"sidebar\"] .edu-session-head {\n  display: flex !important;\n}\nbody[data-edu-free-chat=\"1\"] [data-slot=\"sidebar\"] .edu-ai-children {\n  display: flex !important;\n  flex-direction: column;\n}\nbody[data-edu-free-chat=\"1\"] [data-slot=\"sidebar\"] .hHd-Xa_collapsed .edu-ai-children {\n  display: none !important;\n}\n";

		const HOVER_TIMING = Object.freeze({ labelOpen: 500, labelSkip: 400, labelClose: 60, cardOpen: 700, cardClose: 300, previewOpen: 900, previewClose: 400, swap: 60 });

		const CO_CREATE_CSS = ".edu-cocreate{display:flex;flex-direction:column;gap:14px;max-width:1280px;margin:0 auto;padding:24px 32px 40px;box-sizing:border-box}\n.edu-cocreate-head{display:flex;justify-content:space-between;gap:16px;align-items:flex-start;flex-wrap:wrap}\n.edu-cocreate-head h1{margin:0;font-size:24px;font-weight:600;letter-spacing:-.01em}\n.edu-cocreate-layout{display:grid;grid-template-columns:minmax(300px,.78fr) minmax(0,1.7fr);gap:16px;align-items:stretch;height:calc(100vh - 210px);min-height:520px}\n.edu-cocreate-chat{min-width:0;height:100%;padding:0;overflow:hidden;display:flex;flex-direction:column}\n.edu-cocreate-chat-list{display:flex;flex-direction:column;gap:8px;max-height:58vh;overflow:auto;padding:2px 0}\n.edu-cocreate-msg{padding:8px 10px;border-radius:10px;background:#f5f5f4;font-size:12.5px;line-height:1.5}\n.edu-cocreate-msg.is-teacher{background:#171717;color:#fff;margin-left:24px}\n.edu-cocreate-msg-role{font-size:10.5px;opacity:.6;margin-bottom:3px}\n.edu-cocreate-msg-text{white-space:pre-wrap;overflow-wrap:anywhere}\n.edu-cocreate-board{height:100%;overflow:hidden;min-width:0;display:flex;flex-direction:column;background:#fff;border:1px solid #e7e7e3;border-radius:32px;box-shadow:0 2px 10px rgba(0,0,0,.04);padding:14px 16px 0;box-sizing:border-box;transition:box-shadow .3s ease,transform .3s cubic-bezier(.22,1,.36,1);transform:translateZ(0)}.edu-cocreate-board-head{flex:0 0 auto;background:#fff;padding:0 4px 8px 0;border-bottom:1px solid #eee;margin-bottom:8px;border-radius:32px 32px 0 0}.edu-cocreate-work-head{display:flex;justify-content:space-between;align-items:center;padding:10px 2px 8px}.edu-cocreate-work-brand{display:flex;align-items:center;gap:8px}.edu-cocreate-work-avatar{width:26px;height:26px;border-radius:8px;background:#171717;color:#fff;display:flex;align-items:center;justify-content:center;font-size:11px;font-weight:600}.edu-cocreate-work-brand b{display:block;font-size:13px}.edu-cocreate-work-brand span{display:block;font-size:10.5px;color:#8b8a85}.edu-cocreate-board-body{flex:1 1 auto;min-height:0;overflow:auto;padding:0 4px 14px 0}.edu-cocreate-tabs{display:flex;gap:6px;margin-bottom:0;flex-wrap:wrap;background:#fff;padding:0 0 8px}\n.edu-cocreate-tabs button{border:1px solid #dededb;background:#fff;border-radius:8px;padding:6px 10px;font-size:12px;cursor:pointer}\n.edu-cocreate-tabs button.on{background:#171717;color:#fff;border-color:#171717}\n.edu-cocreate-section-strip{position:relative;display:flex;align-items:stretch;gap:8px;margin-top:2px}.edu-cocreate-sections{flex:1 1 auto;min-width:0;display:flex;gap:6px;overflow:auto;padding-bottom:4px;padding-right:96px;scrollbar-width:thin}.edu-cocreate-add-frozen{position:absolute;right:0;top:0;bottom:auto;z-index:3;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;width:82px;height:81px;padding:7px 8px;border:1px solid #e4e4e1;border-radius:9px;background:#fff;color:#77766f;cursor:pointer;box-sizing:border-box}.edu-cocreate-add-frozen b{font-size:16px;line-height:1;font-weight:400}.edu-cocreate-add-frozen span{font-size:10px;white-space:nowrap}.edu-cocreate-add-frozen:hover{border-color:#171717;color:#171717;background:#f7f7f5}.edu-cocreate-dropzones{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:10px}.edu-cocreate-dropzone{display:flex;flex-direction:column;gap:3px;padding:11px 13px;border:1px dashed #d7d7d2;border-radius:14px;background:#fafaf8;color:#8b8a85;text-align:left;font-size:11px;transition:background-color .16s ease,border-color .16s ease,color .16s ease}.edu-cocreate-dropzone b{font-size:12px;font-weight:600;color:#4b4b47}.edu-cocreate-dropzone span{font-size:10.5px;line-height:1.4}.edu-cocreate-dropzone.is-delete b{color:#8b3a31}.edu-cocreate-dropzone.is-delete.is-active{border-color:#b42318;background:#fff8f6;color:#b42318}.edu-cocreate-dropzone.is-delete.is-active b{color:#b42318}.edu-cocreate-dropzone.is-edit.is-active{border-color:#171717;background:#f4f4f2;color:#171717}.edu-cocreate-dropzone.is-edit.is-active b{color:#171717}.edu-cocreate-integrity-warning{margin:8px 0;padding:11px 13px;border:1px solid #e8b4ae;border-left:4px solid #b42318;border-radius:14px;background:#fff8f6;color:#7a271a;font-size:12px;line-height:1.65}.edu-cocreate-integrity-warning b{display:block;margin-bottom:2px;color:#b42318}.edu-cocreate-integrity-warning ul{margin:4px 0 0 18px;padding:0}\n.edu-cocreate-section{flex:0 0 auto;display:flex;flex-direction:column;gap:2px;min-width:82px;padding:7px 8px;border:1px solid #e4e4e1;border-radius:9px;background:#fff;text-align:left;cursor:pointer;font-size:11px;color:#5c5c5a}\n.edu-cocreate-section.on{border-color:#171717;box-shadow:inset 0 0 0 1px #171717}\n.edu-cocreate-section.done{background:#f5f5f4;color:#171717}\n.edu-cocreate-section b{font-size:12px;color:#171717}\n.edu-cocreate-section small{font-size:10px;color:#8b8a85}.edu-cocreate-add-section{align-items:center;justify-content:center;min-width:76px;border-style:dashed;color:#77766f}.edu-cocreate-add-section b{font-size:18px;line-height:1}.edu-cocreate-trash{margin-top:8px;padding:12px;border:1px dashed #d7d7d2;border-radius:32px;background:#fafaf8;color:#8b8a85;text-align:center;font-size:12px;transition:background-color .16s ease,border-color .16s ease,color .16s ease}.edu-cocreate-trash.is-active{border-color:#b42318;background:#fff8f6;color:#b42318}.edu-cocreate-modal-backdrop{position:fixed;inset:0;z-index:50;display:flex;align-items:center;justify-content:center;background:rgba(23,23,23,.28);padding:20px}.edu-cocreate-modal{width:min(420px,100%);padding:18px;box-sizing:border-box}.edu-cocreate-modal h3{margin:0 0 6px}.edu-cocreate-fireworks{position:fixed;inset:0;z-index:65;pointer-events:none;background:rgba(0,0,0,.10)}.edu-cocreate-fireworks i{position:absolute;left:50%;top:50%;width:6px;height:6px;border-radius:50%;background:#fff;box-shadow:0 0 10px rgba(255,255,255,.9);animation:edu-firework 1200ms cubic-bezier(.15,.75,.3,1) forwards}@keyframes edu-firework{0%{transform:translate(-50%,-50%) scale(.6);opacity:1}100%{transform:translate(calc(-50% + var(--tx)),calc(-50% + var(--ty))) scale(.15);opacity:0}}.edu-cocreate-toast{position:fixed;left:50%;top:50%;transform:translate(-50%,-50%);z-index:70;background:#171717;color:#fff;padding:12px 20px;border-radius:16px;font-size:14px;font-weight:500;box-shadow:0 18px 40px -16px rgba(0,0,0,.45);animation:edu-cocreate-toast-in .18s ease-out}@keyframes edu-cocreate-toast-in{from{opacity:0;transform:translate(-50%,-46%) scale(.97)}to{opacity:1;transform:translate(-50%,-50%) scale(1)}}.edu-cocreate-section.is-sortable{touch-action:none;user-select:none;cursor:grab}.edu-cocreate-section.is-dragging{opacity:.55;border-style:dashed}.edu-cocreate-section.is-drag-over{border-color:#171717;box-shadow:0 0 0 2px #17171722}.edu-cocreate-drag-hint{color:#a3a29d}.edu-cocreate-subpage{min-height:100%;padding:4px 2px}.edu-cocreate-subpage h3{margin:0 0 4px;font-size:16px}.edu-cocreate-subpage .edu-card{margin-top:12px;max-width:640px}.edu-item.is-draft{background:#f7f7f4;border-left:3px solid #171717;padding-left:8px;box-shadow:inset 0 0 0 1px #e7e7e2}.edu-item-head{display:flex;align-items:center;justify-content:space-between;gap:10px;min-width:0}.edu-item-title{display:flex;align-items:center;gap:5px;min-width:0;flex:1 1 auto;overflow:hidden;white-space:nowrap}.edu-item-title-text{min-width:0;overflow:hidden;text-overflow:ellipsis}.edu-reflection-tag{flex:0 0 auto}.edu-item-elements{display:flex;align-items:center;justify-content:flex-end;gap:10px;flex:0 1 auto;min-width:0;overflow:hidden;white-space:nowrap}.edu-template-element{display:inline-flex;align-items:center;gap:5px;background:none;border:0;padding:0;color:#6b6b68;font-size:11px;white-space:nowrap}.edu-template-remove{border:1px solid #dddcd6;background:#fff;border-radius:999px;color:#8b8a85;font-size:10px;line-height:1.2;padding:2px 6px;cursor:pointer}.edu-template-remove:hover{color:#b42318;border-color:#e7c4c0}.edu-cocreate-download-card{display:flex;align-items:center;gap:12px;margin-top:14px;padding:12px 14px;border:1px solid #e6e6e1;border-radius:16px;background:#fafaf8}.edu-cocreate-download-glyph{display:inline-flex;align-items:center;justify-content:center;flex:0 0 38px;width:38px;height:38px;border-radius:11px;background:#171717;color:#fff;font-size:9.5px;font-weight:600;letter-spacing:.04em}.edu-cocreate-download-main{display:flex;flex-direction:column;gap:2px;min-width:0;flex:1 1 auto}.edu-cocreate-download-main b{font-size:12.5px;font-weight:500;color:#171717}.edu-cocreate-download-main span{font-size:11px;color:#8b8a85;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.edu-cocreate-download-btn{flex:0 0 auto;min-height:34px;padding-left:16px;padding-right:16px}.edu-cocreate-export-warning{margin-top:10px;padding:10px 11px;border:1px solid #c9c8c2;border-left:3px solid #171717;border-radius:8px;background:#fafaf8;font-size:12px;line-height:1.55}\n.edu-cocreate-question{padding:10px 0;border-top:1px solid #eee}\n.edu-cocreate-answer{margin-top:6px;padding:7px 9px;background:#f5f5f4;border-radius:8px;font-size:12px;white-space:pre-wrap}\n.edu-cocreate-block{padding:9px 10px;border:1px solid #e8e8e5;border-radius:10px;margin:8px 0;background:#fff}\n.edu-cocreate-block>div:first-child{font-size:13px;line-height:1.6}\n.edu-cocreate-evidence{display:flex;gap:4px;flex-wrap:wrap;margin-top:6px}\n.edu-cocreate-evidence .edu-tag{font-size:10px;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}\n.edu-cocreate-analysis{margin-top:8px;padding:9px 10px;border-left:2px solid #171717;background:#fafafa;font-size:12px;line-height:1.6}\n.edu-cocreate-analysis p{margin:0 0 4px}\n.edu-cocreate-check{display:flex;gap:8px;align-items:flex-start;flex-wrap:wrap;padding:7px 0;border-top:1px solid #eee;font-size:12px}\n.edu-cocreate-check b{min-width:72px}.edu-cocreate-check span{font-size:11px;padding:1px 5px;border-radius:5px;background:#f0f0ed}\n.edu-cocreate-check.fail span{background:#171717;color:#fff}.edu-cocreate-check small{display:block;width:100%;color:#6b6b68;font-size:11px}\n@media(max-width:1000px){.edu-cocreate-layout{display:flex;flex-direction:column;height:auto}.edu-cocreate-chat,.edu-cocreate-board{height:auto}.edu-cocreate-chat-list{max-height:40vh}}\n@media(prefers-reduced-motion:reduce){.edu-cocreate *{transition:none!important}}\n";

		function ensureStyle() {
			let homework = document.getElementById("edu-homework-question-style");
			if (!homework) {
				homework = document.createElement("style");
				homework.id = "edu-homework-question-style";
				document.head.appendChild(homework);
			}
			if (homework.textContent !== homeworkQuestionStyle) homework.textContent = homeworkQuestionStyle;
			if (document.getElementById(STYLE_ID)) return;
			const style = document.createElement("style");
			style.id = STYLE_ID;
			style.textContent = CSS + "\n" + UI_OVERRIDE_CSS + "\n" + CO_CREATE_CSS + "\n" + CO_CREATE_GUIDE_CSS + "\n" + OPAQUE_DROPDOWN_CSS;
			document.head.appendChild(style);
		}

		async function api(method, path, body) {
			const response = await fetch(path, {
				method,
				credentials: "same-origin",
				headers: body ? { "Content-Type": "application/json" } : { Accept: "application/json" },
				body: body ? JSON.stringify(body) : undefined,
			});
			const text = await response.text();
			let data = null;
			try { data = text ? JSON.parse(text) : null; } catch { data = null; }
			if (!response.ok) {
				const message = data && data.error && data.error.message ? data.error.message : "HTTP " + response.status;
				throw new Error(message);
			}
			return data;
		}

		async function saveFileToDisk({ name, mediaType, read }) {
			const source = { url: "", name, mediaType, read };
			if (services && services.fileActions && services.fileActions.canSaveAs) {
				return services.fileActions.save(source, "saveAs");
			}
			if (typeof window.showSaveFilePicker === "function") {
				let handle;
				try {
					handle = await window.showSaveFilePicker({ suggestedName: name });
				} catch (failure) {
					if (failure && failure.name === "AbortError") return { status: "cancelled" };
					throw failure;
				}
				const blob = await read();
				const writable = await handle.createWritable();
				await writable.write(blob);
				await writable.close();
				return { status: "saved", path: handle.name };
			}
			const blob = await read();
			const url = URL.createObjectURL(blob);
			const anchor = document.createElement("a");
			anchor.href = url;
			anchor.download = name;
			document.body.append(anchor);
			anchor.click();
			anchor.remove();
			setTimeout(() => URL.revokeObjectURL(url), 30000);
			return { status: "requested" };
		}

		/** 插件实例的 ctx；页面里的「生成」按钮要借它创建会话并提交提示词。 */
		let services = null;

		/** 备课在后台跑的那个会话的引用；不 retain 就拿不到 binding，界面也不该被切走。 */
		let lessonReference = null;

		/** 备课任务放在模块里而不是组件里：切页面、收起进度都不该丢掉它。 */
		let lessonJob = null;
		const lessonJobListeners = new Set();
		let lessonPollTimer = null;
		let lessonWorkspace = "";
		let lessonFileRefs = [];
		let lessonFileSessions = [];
		let lessonFilesStarted = false;
		let lessonFileError = "";

		function releaseLessonReference() {
			if (lessonReference) {
				try { lessonReference.release(); } catch (ignored) { /* 已经释放过 */ }
				lessonReference = null;
			}
		}

		/** 更新备课任务并通知所有订阅者（页面可能不在，但任务继续）。 */
		function setLessonJob(next) {
			lessonJob = typeof next === "function" ? next(lessonJob) : next;
			for (const listener of lessonJobListeners) {
				try { listener(lessonJob); } catch (ignored) { /* 渲染端的错误不影响任务 */ }
			}
		}

		function subscribeLessonJob(listener) {
			lessonJobListeners.add(listener);
			return () => { lessonJobListeners.delete(listener); };
		}

		function stopLessonPolling() {
			if (lessonPollTimer) { clearInterval(lessonPollTimer); lessonPollTimer = null; }
		}

		/** 教师工作区：会话必须跑在这里，否则生成的文件落在别处、上传会被拒绝。 */
		async function lessonWorkspaceRoot() {
			if (lessonWorkspace) return lessonWorkspace;
			try {
				const host = await api("GET", "/edu/-/host");
				lessonWorkspace = host && host.workspaceRoot ? String(host.workspaceRoot) : "";
			} catch (ignored) { lessonWorkspace = ""; }
			return lessonWorkspace;
		}

		/**
		 * 新建会话、保住它、提交提示词，但不切到会话视图。
		 * @param {string} text - 提示词。
		 * @param {object} [options] - 传给 `sessions.create` 的选项（workspaceId / cwd）。
		 * @returns {{sessionId: string, reference: object}} 会话与必须由调用方释放的引用。
		 */
		async function startSession(text, options) {
			if (!services) throw new Error("插件未就绪");
			const created = await services.sessions.create(options || {});
			let reference = null;
			try {
				if (typeof services.sessions.retain === "function") {
					reference = services.sessions.retain(created, { source: "eduLesson" });
				}
				const binding = (reference && reference.binding)
					|| (typeof services.sessions.binding === "function" ? services.sessions.binding(created) : undefined);
				const session = binding && binding.session;
				if (!session || typeof session.prompt !== "function") throw new Error("会话没有就绪，请稍后重试");
				// 默认只在教师工作区内写入；需要完全权限时由教师手动切换。
				try {
				const commandService = services["remote.commands"] || (services.remote && services.remote.commands);
				if (commandService) {
					const permission = (typeof window !== "undefined" && window.__EDU_SESSION_PERMISSION) || "workspace-write";
					await commandService.execute(created, "/permission " + permission);
				}
				} catch (ignored) { /* 预设不可用时继续，由工具层报错 */ }
				const result = await session.prompt([{ type: "text", text }], "queue");
				if (result && result.ok === false) throw new Error((result.error && result.error.message) || "提交失败");
				return { sessionId: created, reference };
			} catch (error) {
				if (reference) { try { reference.release(); } catch (ignored) { /* 已释放 */ } }
				throw error;
			}
		}

		/**
		 * 从页面触发一次 agent 能力并切到会话视图（讲评这类需要看过程的操作）。
		 * 提交不可用时退回"填好草稿"，至少不让老师白点。
		 */
		async function runPrompt(text) {
			try {
				const started = await startSession(text);
				services.uiWorkspace.openSession(started.sessionId);
				return true;
			} catch (error) {
				services.uiWorkspace.startSession(undefined, { prompt: text, whenDraftExists: "replace" });
				return false;
			}
		}

		/** 轮询本机服务推进备课进度；活在模块里，切页面也继续。 */
		function releaseLessonFiles() {
			for (const reference of lessonFileRefs) {
				try { reference.release(); } catch (ignored) { /* 已释放 */ }
			}
			lessonFileRefs = [];
			lessonFileSessions = [];
		}

		async function startLessonFiles(planId) {
			const cwd = await lessonWorkspaceRoot();
			const started = await Promise.all([
				startSession(lessonFilePrompt(planId, "docx"), cwd ? { cwd } : {}),
				startSession(lessonFilePrompt(planId, "pptx"), cwd ? { cwd } : {}),
			]);
			lessonFileRefs = started.map((item) => item.reference).filter(Boolean);
			lessonFileSessions = started.map((item) => item.sessionId);
		}

		/** 轮询本机服务推进备课进度；活在模块里，切页面也继续。 */
		function beginLessonPolling(sessionId, baseline, startedAt) {
			stopLessonPolling();
			let sawRunning = false;
			const poll = async () => {
				try {
					const plans = ((await api("GET", "/edu/api/lesson-plans?limit=50")).items) || [];
					const freshPlans = plans.filter((item) => !baseline.includes(item.id));
					let fresh = null;
					let files = 0;
					for (const candidate of freshPlans) {
						const listing = await api("GET", "/edu/api/lesson-plans/" + candidate.id + "/files");
						const count = (listing.items || []).length;
						if (
							fresh === null
							|| count > files
							|| (count === files && String(candidate.created_at || "") >= String(fresh.created_at || ""))
						) {
							fresh = candidate;
							files = count;
						}
					}
					let snapshot = null;
					try {
						const binding = services && services.sessions ? services.sessions.binding(sessionId) : undefined;
						snapshot = binding && binding.session && binding.session.getSnapshot ? binding.session.getSnapshot() : null;
					} catch (ignored) { snapshot = null; }
					const agentError = snapshot && snapshot.lastAgentError ? String(snapshot.lastAgentError) : "";
					if (snapshot && snapshot.running) sawRunning = true;
					const stopped = sawRunning && !!(snapshot && snapshot.running === false);
					const timedOut = Date.now() - startedAt > 12 * 60 * 1000;

					setLessonJob((current) => {
						if (!current || current.sessionId !== sessionId || current.status !== "running") return current;
						if (agentError) return { ...current, status: "error", error: agentError };
						const planId = fresh ? fresh.id : current.planId;
						const count = Math.max(files, current.files);
						if (count >= 2) return { ...current, planId, files: count, status: "done", finishedAt: Date.now() };
						if (timedOut) {
							return { ...current, planId, files: count, status: "error", error: "生成超过 12 分钟仍未完成，可到会话里看看卡在哪一步" };
						}
						if (stopped) {
							return {
								...current,
								planId,
								files: count,
								status: "error",
								error: planId
									? "课程包已提交，但教案或课件没有登记齐；可到会话里查看原因"
									: "助手结束了这一轮，但没有提交课程包；可在会话里查看原因",
							};
						}
						return { ...current, planId, files: count };
					});

					const done = !!agentError || files >= 2 || stopped || timedOut;
					if (done) { stopLessonPolling(); releaseLessonReference(); }
				} catch (ignored) {
					// 网络抖动：下一轮再试。
				}
			};
			lessonPollTimer = setInterval(poll, 2500);
			poll();
		}

		/**
		 * 开始一次备课生成：会话建在教师工作区里，任务与轮询留在模块里。
		 * @param {string} prompt - 已填槽的提示词。
		 * @param {string[]} baseline - 生成前已有的课程包 id。
		 */
		async function startLessonJob(prompt, baseline) {
			releaseLessonReference();
			releaseLessonFiles();
			stopLessonPolling();
			lessonFilesStarted = false;
			lessonFileError = "";
			const startedAt = Date.now();
			setLessonJob({ status: "starting", sessionId: "", baseline, planId: "", files: 0, startedAt, finishedAt: 0, error: "", collapsed: false });
			try {
				const cwd = await lessonWorkspaceRoot();
				const started = await startSession(prompt, cwd ? { cwd } : {});
				lessonReference = started.reference;
				setLessonJob({ status: "running", sessionId: started.sessionId, baseline, planId: "", files: 0, startedAt, finishedAt: 0, error: "", collapsed: false });
				beginLessonPolling(started.sessionId, baseline, startedAt);
			} catch (failure) {
				const message = failure && failure.message ? failure.message : "无法开始生成";
				setLessonJob({ status: "error", sessionId: "", baseline, planId: "", files: 0, startedAt, finishedAt: Date.now(), error: message, collapsed: false });
			}
		}

		function useApi(path, deps) {
			const [state, setState] = useState({ loading: true, data: null, error: "" });
			const [tick, setTick] = useState(0);
			const key = JSON.stringify(deps || []);
			useEffect(() => {
				let alive = true;
				setState((previous) => ({ ...previous, loading: previous.data === null, error: "" }));
				api("GET", path)
					.then((data) => { if (alive) setState({ loading: false, data, error: "" }); })
					.catch((error) => { if (alive) setState((previous) => ({ ...previous, loading: false, error: error.message })); });
				return () => { alive = false; };
			}, [path, key, tick]);
			return [state, () => setTick((value) => value + 1)];
		}

		function ErrorLine({ error }) {
			return error ? h("p", { className: "edu-error" }, error) : null;
		}

		function Empty({ text }) {
			return h("div", { className: "edu-empty" },
				h("svg", { width: "34", height: "34", viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: "1.3", "aria-hidden": "true" },
					h("circle", { cx: "12", cy: "12", r: "8.5" }),
					h("path", { d: "M8.5 12h7" })),
				h("p", null, text));
		}

		function Check({ checked, onChange, children, disabled }) {
			return h("label", { className: "edu-check", style: disabled ? { opacity: .55, cursor: "default" } : null },
				h("input", { type: "checkbox", checked, disabled: !!disabled, onChange: (event) => onChange(event.target.checked) }),
				h("span", null, children));
		}

		// ---------- 待办 ----------

		function todoPriority(item) {
			const due = item && item.due_at ? String(item.due_at).slice(0, 10) : "";
			if (!due) return "normal";
			const today = new Date();
			const pad = (value) => String(value).padStart(2, "0");
			const now = today.getFullYear() + "-" + pad(today.getMonth() + 1) + "-" + pad(today.getDate());
			if (due < now) return "urgent";
			const soon = new Date(today.getTime() + 3 * 86400000);
			const limit = soon.getFullYear() + "-" + pad(soon.getMonth() + 1) + "-" + pad(soon.getDate());
			return due <= limit ? "soon" : "normal";
		}

		function todoDate(value) {
			const parts = String(value || "").slice(0, 10).split("-");
			return parts.length === 3 ? Number(parts[0]) + "/" + Number(parts[1]) + "/" + Number(parts[2]) : "";
		}

		function todoCategory(item) {
			const type = String((item && item.type) || "");
			if (type.startsWith("meeting")) return "meeting";
			if (type.startsWith("daily")) return "daily";
			if (type.startsWith("oneoff")) return "oneoff";
			if ((item && item.object_type) === "manual") return "oneoff";
			return "daily";
		}

		function todoScene(item) {
			const type = String((item && item.type) || "");
			const object = String((item && item.object_type) || "");
			if (type.startsWith("meeting") || object === "class" || object === "student") return "class";
			return "teaching";
		}

		function todoTypeLabel(item) {
			const type = String((item && item.type) || "");
			if (type.includes("homework")) return "作业";
			if (type.includes("lesson")) return "备课";
			if (type.includes("meeting")) return "会议";
			if (type.includes("class")) return "班级";
			if (type.includes("daily")) return "日常";
			return "待办";
		}

		function recurrenceLabel(value) {
			return ({ daily: "每天", weekdays: "工作日", weekly: "每周", monthly: "每月" })[value] || "";
		}

		function occurrenceDays(item, year, month) {
			const due = String(item.due_at || "").slice(0, 10);
			if (!due) return [];
			const parts = due.split("-").map(Number);
			if (parts.length !== 3) return [];
			const start = new Date(parts[0], parts[1] - 1, parts[2]);
			if (Number.isNaN(start.getTime())) return [];
			const last = new Date(year, month + 1, 0).getDate();
			const days = [];
			for (let day = 1; day <= last; day += 1) {
				const current = new Date(year, month, day);
				if (current < start) continue;
				const rule = String(item.recurrence || "");
				if (!rule) { if (current.getTime() === start.getTime()) days.push(day); continue; }
				if (rule === "daily") days.push(day);
				else if (rule === "weekdays" && current.getDay() >= 1 && current.getDay() <= 5) days.push(day);
				else if (rule === "weekly" && current.getDay() === start.getDay()) days.push(day);
				else if (rule === "monthly" && day === start.getDate()) days.push(day);
			}
			return days;
		}

		function TodoTab() {
			const [state, refresh] = useApi("/edu/api/workflow/todos?limit=100&include_done=true&include_backlog=true");
			const [events] = useApi("/edu/api/events?limit=6");
			const [error, setError] = useState("");
			const [addingGroup, setAddingGroup] = useState("");
			const [draft, setDraft] = useState({ title: "", type: "oneoff.task", due: "", time: "", recurrence: "" });
			const [saving, setSaving] = useState(false);
			const [sortMode, setSortMode] = useState("scene");
			const [noticeOpen, setNoticeOpen] = useState(false);
			const [todoExpanded, setTodoExpanded] = useState(false);
			const items = (state.data && state.data.items) || [];
			const eventItems = (events.data && events.data.items) || [];
			const unreadEvents = eventItems.filter((item) => !item.read);
			const now = new Date();
			const pad = (value) => String(value).padStart(2, "0");
			const todayIso = now.getFullYear() + "-" + pad(now.getMonth() + 1) + "-" + pad(now.getDate());
			const weekIso = new Date(now.getTime() + 7 * 86400000).toISOString().slice(0, 10);
			const openItems = items.filter((item) => item.state !== "done");
			const todayCount = openItems.filter((item) => String(item.due_at || "").slice(0, 10) === todayIso).length;
			const weekCount = openItems.filter((item) => {
				const due = String(item.due_at || "").slice(0, 10);
				return due && due >= todayIso && due <= weekIso;
			}).length;
			const doneCount = items.filter((item) => item.state === "done").length;
			const [memoDate, setMemoDate] = useState(todayIso);
			const [view, setView] = useState({ year: now.getFullYear(), month: now.getMonth() });
			const readMemo = (date) => {
				try { return localStorage.getItem("edu:memo:" + date) || ""; } catch (ignored) { return ""; }
			};
			const readMemoDates = () => {
				const dates = new Set();
				try {
					for (let index = 0; index < localStorage.length; index += 1) {
						const key = localStorage.key(index) || "";
						if (!key.startsWith("edu:memo:")) continue;
						if ((localStorage.getItem(key) || "").trim()) dates.add(key.slice(9));
					}
				} catch (ignored) { /* 本地存储不可用 */ }
				return dates;
			};
			const [memo, setMemo] = useState(() => readMemo(todayIso));
			const [memoDates, setMemoDates] = useState(() => readMemoDates());
			const [memoAdding, setMemoAdding] = useState(false);
			const [memoDraft, setMemoDraft] = useState("");
			const complete = async (id) => {
				setError("");
				try { await api("POST", "/edu/api/workflow/todos/" + id + "/complete", {}); refresh(); }
				catch (failure) { setError(failure.message); }
			};
			const reopen = async (id) => {
				setError("");
				try { await api("POST", "/edu/api/workflow/todos/" + id + "/reopen", {}); refresh(); }
				catch (failure) { setError(failure.message); }
			};
			const create = async () => {
				setError("");
				if (!draft.title.trim()) { setError("先写清要做什么"); return; }
				setSaving(true);
				try {
					const due = draft.due ? (draft.time ? draft.due + "T" + draft.time : draft.due) : "";
					await api("POST", "/edu/api/workflow/todos", {
						title: draft.title.trim(),
						type: draft.type,
						due_at: due,
						recurrence: draft.recurrence,
					});
					setDraft({ title: "", type: "oneoff.task", due: "", time: "", recurrence: "" });
					setAddingGroup("");
					refresh();
				} catch (failure) { setError(failure.message); }
				finally { setSaving(false); }
			};
			const openAdd = (key) => {
				setError("");
				if (addingGroup === key) { setAddingGroup(""); return; }
				setDraft({ title: "", type: key === "daily" ? "daily.task" : "oneoff.task", due: key === "daily" ? todayIso : "", time: "", recurrence: key === "daily" ? "daily" : "" });
				setAddingGroup(key);
			};
			const addForm = (key) => h("div", { className: "edu-todo-add" },
				h("input", { className: "edu-input", placeholder: "要做什么", value: draft.title, onChange: (event) => setDraft({ ...draft, title: event.target.value }) }),
				key === "daily" ? h("div", { className: "edu-row" },
					h("input", { className: "edu-input", type: "date", value: draft.due, onChange: (event) => setDraft({ ...draft, due: event.target.value }) }),
					h("input", { className: "edu-input", type: "time", value: draft.time, onChange: (event) => setDraft({ ...draft, time: event.target.value }) }),
					h("select", { className: "edu-select", value: draft.recurrence, onChange: (event) => setDraft({ ...draft, recurrence: event.target.value }) },
						h("option", { value: "daily" }, "每天"),
						h("option", { value: "weekdays" }, "工作日"),
						h("option", { value: "weekly" }, "每周"),
						h("option", { value: "monthly" }, "每月"))) : null,
				h("div", { className: "edu-row" },
					h("button", { className: "edu-btn edu-btn-sm edu-btn-primary", disabled: saving, onClick: create }, saving ? "保存中…" : "添加"),
					h("button", { className: "edu-btn edu-btn-sm", onClick: () => setAddingGroup("") }, "取消")));
			const dailyItems = items.filter((item) => item.recurrence);
			const undatedItems = items.filter((item) => !item.recurrence && !String(item.due_at || "").slice(0, 10));
			const groups = [
				["daily", "日常待办", dailyItems],
				["undated", "无日期待办", undatedItems],
			].map(([key, label, list]) => [key, label, list.sort((a, b) => {
				if (sortMode === "due") return String(a.due_at || "").localeCompare(String(b.due_at || ""));
				return (a.state === "done" ? 1 : 0) - (b.state === "done" ? 1 : 0);
			})]);
			const selectMemoDate = (date) => {
				setMemoDate(date);
				setMemo(readMemo(date));
				setMemoAdding(false);
			};
			const updateMemo = (value) => {
				setMemo(value);
				setMemoDates((current) => {
					const next = new Set(current);
					if (value.trim()) next.add(memoDate); else next.delete(memoDate);
					return next;
				});
				try { localStorage.setItem("edu:memo:" + memoDate, value); } catch (ignored) { /* 本地存储不可用 */ }
			};
			const createMemoTodo = async () => {
				if (!memoDraft.trim()) { setError("先写清要做什么"); return; }
				setError("");
				try {
					await api("POST", "/edu/api/workflow/todos", { title: memoDraft.trim(), type: "oneoff.task", due_at: memoDate, recurrence: "" });
					setMemoDraft("");
					setMemoAdding(false);
					refresh();
				} catch (failure) { setError(failure.message); }
			};
			const changeMonth = (delta) => {
				const date = new Date(view.year, view.month + delta, 1);
				const nextDate = date.getFullYear() + "-" + pad(date.getMonth() + 1) + "-01";
				setView({ year: date.getFullYear(), month: date.getMonth() });
				setMemoDate(nextDate);
				setMemo(readMemo(nextDate));
				setMemoAdding(false);
			};
			const scrollToTodoGroups = () => {
				if (todoExpanded) { setTodoExpanded(false); return; }
				setTodoExpanded(true);
				setTimeout(() => {
					const target = document.getElementById("edu-todo-groups");
					const scroller = target && target.closest(".edu-body");
					if (!target || !scroller) return;
					const top = scroller.scrollTop + target.getBoundingClientRect().top - scroller.getBoundingClientRect().top - 10;
					scroller.scrollTo({ top: Math.max(0, top), behavior: "smooth" });
				}, 0);
			};
			const firstOffset = (new Date(view.year, view.month, 1).getDay() + 6) % 7;
			const monthDays = new Date(view.year, view.month + 1, 0).getDate();
			const calendarCells = [...Array(firstOffset).fill(null), ...Array.from({ length: monthDays }, (_unused, index) => index + 1)];
			const markedDays = new Set();
			items.forEach((item) => {
				if (item.recurrence) return;
				occurrenceDays(item, view.year, view.month).forEach((day) => markedDays.add(day));
			});
			memoDates.forEach((date) => {
				if (date.startsWith(view.year + "-" + pad(view.month + 1) + "-")) markedDays.add(Number(date.slice(8, 10)));
			});
			const selectedDayItems = memoDate.slice(0, 7) === view.year + "-" + pad(view.month + 1)
				? items.filter((item) => !item.recurrence && occurrenceDays(item, view.year, view.month).includes(Number(memoDate.slice(8, 10))))
				: [];
			return h("div", { className: "edu-notify-center" },
				h("header", { className: "edu-notify-head" },
					h("div", null,
								h("h1", null, "待办与通知")),
					),
				h("section", { className: "edu-school-banner", onClick: () => setNoticeOpen(!noticeOpen) },
					h("span", { className: "edu-school-icon", "aria-hidden": "true" },
						h("svg", { width: "18", height: "18", viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: "1.7" },
							h("path", { d: "M12 4a6 6 0 0 0-6 6v3.2L4.5 17h15L18 13.2V10a6 6 0 0 0-6-6z" }),
							h("path", { d: "M10 19a2 2 0 0 0 4 0" }))),
					h("div", { className: "edu-school-copy" },
						h("div", { className: "edu-school-title" }, "学校通知"),
						h("div", { className: "edu-meta" }, unreadEvents.length
							? unreadEvents.length + " 条未读 · " + unreadEvents.slice(0, 2).map((item) => item.title).join("、")
							: "暂无未读学校通知")),
					h("button", { className: "edu-school-more", onClick: (event) => { event.stopPropagation(); setNoticeOpen(!noticeOpen); } }, "查看全部 →")),
				noticeOpen ? h("div", { className: "edu-notice-list" },
					eventItems.length
						? eventItems.map((item) => h("div", { key: item.id, className: "edu-notice-row" },
							h("span", { className: "edu-notice-dot", "data-read": item.read ? "true" : "false" }),
							h("div", null, h("strong", null, item.title), h("div", { className: "edu-meta" }, String(item.created_at || "").slice(0, 16).replace("T", " ") || "学校通知"))))
						: h("p", { className: "edu-meta" }, "暂无学校通知")) : null,
				h("div", { className: "edu-notify-stats" },
					h("div", null, h("span", { className: "edu-stat-number" }, todayCount), h("span", null, "今天到期")),
					h("div", null, h("span", { className: "edu-stat-number" }, weekCount), h("span", null, "本周截止")),
					h("div", null, h("span", { className: "edu-stat-number" }, doneCount), h("span", null, "已完成")),
					h("button", { className: "edu-stat-link", onClick: scrollToTodoGroups }, todoExpanded ? "收起 ↑" : "去处理 →")),
				h("div", { className: "edu-todo-toolbar", "data-collapsed": todoExpanded ? "false" : "true" },
					h("div", { className: "edu-todo-title" }, h("h2", null, "我的待办"), h("span", { className: "edu-count-badge" }, items.length), h("span", { className: "edu-meta" }, "按场景分组")),
					h("div", { className: "edu-todo-actions" },
						h("select", { className: "edu-select edu-todo-sort", value: sortMode, onChange: (event) => setSortMode(event.target.value) },
							h("option", { value: "scene" }, "按场景分组"),
							h("option", { value: "due" }, "按截止时间")),
						h("button", { className: "edu-btn edu-btn-primary", onClick: () => openAdd("daily") }, "+ 新建待办"))),
				h(ErrorLine, { error: error || state.error }),
				state.loading ? h(Empty, { text: "加载中…" }) : null,
				h("div", { id: "edu-todo-groups", className: "edu-todo-groups", "data-collapsed": todoExpanded ? "false" : "true" },
					groups.map(([key, label, groupItems]) => {
						return h("article", { key, className: "edu-scene-card", "data-scene": key },
							h("div", { className: "edu-scene-head" },
								h("span", { className: "edu-scene-mark" }, key === "daily" ? "日" : "无"),
								h("h3", null, label),
								h("span", { className: "edu-scene-count" }, groupItems.length + " 项"),
								h("button", { type: "button", className: "edu-icon-btn", title: "添加" + label, "aria-label": "添加" + label, onClick: () => openAdd(key) }, "+")),
							addingGroup === key ? addForm(key) : null,
							groupItems.length === 0
								? h("p", { className: "edu-meta" }, "暂无")
								: h("ul", { className: "edu-scene-list" }, groupItems.map((item) => {
									const done = item.state === "done";
									const due = String(item.due_at || "").slice(0, 10);
									return h("li", { key: item.id, className: "edu-scene-item", "data-done": done ? "true" : "false" },
										h("button", { type: "button", className: "edu-reminder-check", "aria-label": (done ? "撤回完成：" : "完成：") + item.title, title: done ? "撤回完成" : "标为完成", onClick: () => done ? reopen(item.id) : complete(item.id) }),
										h("div", { className: "edu-scene-item-main" },
											h("div", { className: "edu-scene-item-title" }, item.title),
											h("div", { className: "edu-scene-tags" },
												h("span", { className: "edu-scene-tag" }, todoTypeLabel(item)),
												item.recurrence ? h("span", { className: "edu-scene-tag" }, recurrenceLabel(item.recurrence)) : null,
												h("span", { className: "edu-scene-tag edu-scene-date" }, done ? "已完成" : (due === todayIso ? "今天" : (due ? todoDate(due) : "无截止日期"))))));
								})),
							);
					})),
				h("section", { className: "edu-memo-calendar" },
					h("div", { className: "edu-memo-head" },
						h("div", null, h("h2", null, "个人备忘录"), h("p", { className: "edu-meta" }, "对应日期就是当天截止的待办")),
						h("div", { className: "edu-calendar-nav" },
							h("button", { className: "edu-btn edu-btn-sm", onClick: () => changeMonth(-1) }, "‹"),
							h("span", { className: "edu-memo-month" }, view.year + " 年 " + (view.month + 1) + " 月"),
							h("button", { className: "edu-btn edu-btn-sm", onClick: () => changeMonth(1) }, "›"))),
					h("div", { className: "edu-memo-layout" },
						h("div", { className: "edu-calendar" },
							["一", "二", "三", "四", "五", "六", "日"].map((day) => h("span", { key: day, className: "edu-calendar-week" }, day)),
							calendarCells.map((day, index) => day === null
								? h("span", { key: "blank-" + index })
								: h("button", { key: day, type: "button", className: "edu-calendar-day", "data-selected": memoDate === view.year + "-" + pad(view.month + 1) + "-" + pad(day) ? "true" : "false", "data-current": view.year + "-" + pad(view.month + 1) + "-" + pad(day) === todayIso ? "true" : "false", "data-marked": markedDays.has(day) ? "true" : "false", onClick: () => selectMemoDate(view.year + "-" + pad(view.month + 1) + "-" + pad(day)) },
									h("span", null, day), markedDays.has(day) ? h("i", { className: "edu-calendar-mark" }) : null))),
						h("div", { className: "edu-memo-editor" },
							h("div", { className: "edu-memo-selected-row" },
								h("span", { className: "edu-memo-selected" }, memoDate),
								h("button", { type: "button", className: "edu-icon-btn", title: "添加当天待办", "aria-label": "添加当天待办", onClick: () => setMemoAdding(!memoAdding) }, "+")),
							memoAdding ? h("div", { className: "edu-memo-add" },
								h("input", { className: "edu-input", placeholder: "当天要做什么", value: memoDraft, onChange: (event) => setMemoDraft(event.target.value), onKeyDown: (event) => { if (event.key === "Enter") createMemoTodo(); } }),
								h("button", { className: "edu-btn edu-btn-sm edu-btn-primary", onClick: createMemoTodo }, "添加")) : null,
							selectedDayItems.length
								? h("ul", { className: "edu-memo-due" }, selectedDayItems.map((item) => {
									const done = item.state === "done";
									return h("li", { key: item.id },
										h("button", { type: "button", className: "edu-reminder-check", title: done ? "撤回完成" : "标为完成", "aria-label": (done ? "撤回完成：" : "完成：") + item.title, onClick: () => done ? reopen(item.id) : complete(item.id) }),
										h("span", null, item.title));
								}))
								: h("p", { className: "edu-meta" }, "当天没有到期待办"),
							h("textarea", { className: "edu-input", placeholder: "加入个人备忘录，以日历的形式", value: memo, onChange: (event) => updateMemo(event.target.value) })))));
		}
		// ---------- 备课 ----------

		const GRADES = ["一年级", "二年级", "三年级", "四年级", "五年级", "六年级", "七年级", "八年级", "九年级"];
		const STAGES = ["六三学制", "五四学制（上海）"];
		const WU_SI_GRADES = ["一年级", "二年级", "三年级", "四年级", "五年级", "预备班（六年级）", "初一（七年级）", "初二（八年级）", "初三（九年级）"];
		function gradesFor(stage) { return stage === "五四学制（上海）" ? WU_SI_GRADES : GRADES; }
		const SUBJECTS = ["语文", "数学", "英语", "科学", "道德与法治", "音乐", "美术", "体育", "信息科技"];
		const DURATIONS = ["40", "45", "60", "90"];
		const TEXTBOOKS = ["人教版", "北师大版", "苏教版", "沪教版", "外研版", "教科版", "自编"];
		const LESSON_TYPES = ["新授", "复习", "习题", "实验", "习作", "阅读"];

		function lessonPrompt(form) {
			return [
				"先加载 courseware-cocreate 技能；需要一键出整套时再加载 lesson-prep、k12-lesson-plan-generator 与 k12-student-analysis；制作课件时加载 shanghai-primary-courseware 技能。",
				"请为我备一节课，并提交课程包与教案成品文件（课件按需）。",
				"参数：学制=" + (form.stage || "六三学制") + "；年级=" + form.grade + "；学科=" + form.subject + "；课时=" + form.duration + "分钟；教材版本=" + form.textbook + "；课型=" + form.lessonType + "；课题=" + (form.topic || "由你根据教材与学情拟定"),
				"步骤：0) 先调用 edu_search_knowledge 检索公共库、校本资料与个人资料，命中的内容作为依据引用，不要编造来源；1) 调用 edu_lesson_plan_spec 获取结构规范；2) 生成符合规范的课程包并调用 edu_save_lesson_plan 提交，**整套流程只允许调用一次 edu_save_lesson_plan**；如果已经拿到 plan_id，后面一律复用它，绝不要再新建课程包；3) 提交后用 jobs 工具同时启动两个后台任务，并行生成两份文件：一个用 office-docx 写教案 .docx，一个用 office-pptx 写课件 .pptx（Python 用 EDU_PYTHON），等待两个任务都结束；4) 分别用 edu_attach_lesson_file 把两份文件登记到 plan_id；5) 用 present 交付；6) 用一句话总结。不要创建子会话，也不要重复提交课程包。",
				"若学制=五四学制（上海），按上海五四学制编排年级与内容（六年级为预备班），教材优先按沪教版相应册次处理。",
				"要求：不要编造学生个人信息；活动时长合计要接近课时总时长；教案与课件的内容必须与提交的课程包一致。",
			].join("\n");
		}

		function lessonFilePrompt(planId, kind) {
			const target = kind === "docx"
				? "教案 .docx（用 office-docx 技能）"
				: "课件 .pptx（用 office-pptx 技能）";
			return [
				"先加载 lesson-prep 技能。",
				"读取课程包：调用 edu_get_lesson_plan，plan_id=" + planId + "。",
				"只生成" + target + "，不要生成另一种文件，也不要新建课程包。",
				"只登记一份文件：同名文件会被更新覆盖；不要重复登记、不要生成第二种文件。",
				"生成后调用 edu_attach_lesson_file 把文件登记到 plan_id=" + planId + "，登记后立即结束。",
				"Python 用环境变量 EDU_PYTHON 指向的解释器；不要重复输出课程包内容。",
			].join("\n");
		}

		function fillTemplate(template, form) {
			return template
				.replaceAll("{stage}", form.stage || "六三学制")
				.replaceAll("{grade}", form.grade)
				.replaceAll("{subject}", form.subject)
				.replaceAll("{duration}", form.duration)
				.replaceAll("{textbook}", form.textbook)
				.replaceAll("{lessonType}", form.lessonType)
				.replaceAll("{topic}", form.topic || "由你根据教材与学情拟定");
		}

		const MANUAL_CHECKS = [
			["objective_match", "教学目标与教材/课标一致"],
			["answer_correct", "例题与练习答案正确"],
			["activity_feasible", "活动在本班可行（设备、场地、时长）"],
		];

		function LessonTab() {
			const [list, refreshList] = useApi("/edu/api/lesson-plans?limit=50");
			const [selected, setSelected] = useState("");
			const [detail, refreshDetail] = useApi(selected ? "/edu/api/lesson-plans/" + selected : "/edu/api/lesson-plans/0000", [selected]);
			const [filesState, refreshFiles] = useApi(selected ? "/edu/api/lesson-plans/" + selected + "/files" : "/edu/api/lesson-plans/0000/files", [selected]);
			const lessonFiles = (filesState.data && filesState.data.items) || [];
			const firstConfirmedFileId = (lessonFiles.find((file) => file.confirmed_at) || {}).id || "";
			const newestFile = lessonFiles.reduce((current, file) => !current || String(file.created_at || "") > String(current.created_at || "") ? file : current, null);
			const newestMinutes = newestFile && newestFile.created_at ? Math.max(0, Math.round((Date.now() - Date.parse(newestFile.created_at)) / 60000)) : 0;
			const fileAge = newestFile ? (newestMinutes < 1 ? "刚刚生成" : newestMinutes + " 分钟前生成") : "";
			const [checks, setChecks] = useState({});
			const [readiness, setReadiness] = useState(null);
			const [error, setError] = useState("");
			const [busy, setBusy] = useState(false);
			const [shareMessage, setShareMessage] = useState("");
			const [preview, setPreview] = useState(null);
			const [previewOpen, setPreviewOpen] = useState(false);
			const previewDrafts = React.useRef({});
			const [editor, setEditor] = useState(null);
			const [fileEditor, setFileEditor] = useState(null);

			const [downloadMessage, setDownloadMessage] = useState("");
			const [fileBusy, setFileBusy] = useState("");
			const [fileMessage, setFileMessage] = useState("");

			const shareLesson = async () => {
				setShareMessage("");
				try {
					await api("POST", "/edu/api/kb/publish", { source: "lesson", id: selected });
					setShareMessage("已提交，等待审批");
				} catch (failure) { setShareMessage(failure.message); }
			};
			const openEditor = () => {
				const document = detail.data && detail.data.document;
				if (!document) { setError("课程包还没有可编辑内容"); return; }
				setEditor({ text: JSON.stringify(document, null, 2), error: "", saving: false });
			};
			const saveEditor = async () => {
				if (!editor) return;
				let document;
				try { document = JSON.parse(editor.text); }
				catch (failure) { setEditor({ ...editor, error: "内容不是合法 JSON：" + failure.message }); return; }
				setEditor({ ...editor, saving: true, error: "" });
				try {
					await api("POST", "/edu/api/lesson-plans/" + selected + "/versions", { document, note: "工作台内嵌编辑" });
					refreshDetail();
					setEditor(null);
					setFileMessage("已保存为新版本；重新生成文件后生效");
				} catch (failure) { setEditor({ ...editor, saving: false, error: failure.message }); }
			};
			const [job, setJobView] = useState(lessonJob);
			const [, tickClock] = useState(0);
			const [gen, setGen] = useState({ stage: "六三学制", grade: "三年级", subject: "数学", duration: "40", textbook: "人教版", lessonType: "新授", topic: "" });
			const [paramsCollapsed, setParamsCollapsed] = useState(false);
			const defaultsFromProfile = (data) => {
				const stage = (data && data.stage) || "六三学制";
				const subjects = (data && data.subjects) || [];
				const subject = subjects[0] || "数学";
				const grades = gradesFor(stage);
				const grade = data && data.grade && grades.includes(data.grade) ? data.grade : grades[0];
				return {
					stage,
					grade,
					subject,
					duration: "40",
					textbook: (data && data.textbooks && data.textbooks[subject]) || "人教版",
					lessonType: "新授",
					topic: "",
				};
			};
			const resetGen = () => setGen(defaultsFromProfile(profile.data));
			const [profile] = useApi("/edu/api/profile");
			useEffect(() => {
				if (!profile.data) return;
				setGen((current) => ({ ...defaultsFromProfile(profile.data), topic: current.topic }));
			}, [profile.data]);
			const items = (list.data && list.data.items) || [];
			const itemsWithFiles = items.filter((item) => Number(item.files || 0) > 0);
			const selectedPlan = items.find((item) => item.id === selected) || null;
			const lessonStatus = selectedPlan ? (Number(selectedPlan.files || 0) > 0 ? "已生成" : "待生成") : "待生成";
			React.useEffect(() => {
				if (selected && itemsWithFiles.some((item) => item.id === selected)) return;
				setSelected(itemsWithFiles[0]?.id || "");
			}, [items, selected]);
			const running = !!job && (job.status === "running" || job.status === "starting") && !job.collapsed;

			// 任务状态放在模块里：切到别的页面、收起进度，回来后仍然接得上。
			useEffect(() => subscribeLessonJob(setJobView), []);

			// 回检：成品齐不齐、结构缺什么。确认按钮据此决定能不能点。
			useEffect(() => {
				if (!selected) { setReadiness(null); return undefined; }
				let alive = true;
				api("GET", "/edu/api/lesson-plans/" + selected + "/readiness")
					.then((value) => { if (alive) setReadiness(value); })
					.catch(() => { if (alive) setReadiness(null); });
				return () => { alive = false; };
			}, [selected, filesState.data]);

			// 生成中每秒刷新一次计时，进度由模块里的轮询推进。
			useEffect(() => {
				if (!running) return undefined;
				const timer = setInterval(() => tickClock((value) => value + 1), 1000);
				return () => clearInterval(timer);
			}, [running]);

			const celebrate = () => {
				if (settings.data && settings.data.fireworks_enabled === false) return;
				if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
				const cores = navigator.hardwareConcurrency || 8;
				const memory = navigator.deviceMemory || 8;
				if (cores < 4 || memory < 4) return;
				clearTimeout(fireworksTimerRef.current);
				setFireworksKey(Date.now());
				fireworksTimerRef.current = setTimeout(() => setFireworksKey(0), 1500);
			};
			const generate = async () => {
				setError("");
				setBusy(true);
				try {
					// 提示词归能力包所有（学校可改），页面只负责填槽；取不到就用内置模板。
					let prompt = lessonPrompt(gen);
					try {
						const caps = await api("GET", "/edu/api/capabilities");
						const pack = (caps.items || []).find((item) => item.key === "lesson" && item.enabled && item.prompt);
						if (pack) prompt = fillTemplate(pack.prompt, gen) + "\n\n先加载 lesson-prep、k12-lesson-plan-generator、k12-student-analysis 与 shanghai-primary-courseware 技能，再开始检索与生成。教案结构必须使用 k12-lesson-plan-generator 技能；教案中的学情分析必须使用 k12-student-analysis 的教案模块模式（知识点导向，与六维量化报告完全解绑）；写教案时加载 office-docx；写课件时加载 office-pptx 与 shanghai-primary-courseware 技能，按上海小学课堂呈现、连续页与投影画布规范设计课件；成品写入 `$EDU_DOCUMENTS_DIR/lesson/<日期>/`，不要写进源码目录；成品文件名必须为《课题名》教案.docx 与《课题名》课件.pptx，不含编号、ID 或日期。\n要求：全部在同一个会话里完成；提交课程包后用 jobs 工具并行生成教案与课件，不要创建子会话，也不要串行等待。";
					} catch (ignored) { /* 用内置模板 */ }
					await startLessonJob(prompt, items.map((item) => item.id));
				} finally {
					setBusy(false);
				}
			};

			const confirm = async () => {
				const manual = MANUAL_CHECKS.filter(([key]) => checks[key]).map(([key]) => key);
				if (manual.length !== MANUAL_CHECKS.length) { setError("三项都要核对后才能确认"); return; }
				setBusy(true); setError("");
				try {
					await api("POST", "/edu/api/lesson-plans/" + selected + "/confirm", { checks: { manual }, note: "工作台确认" });
					refreshDetail(); refreshList();
				} catch (failure) { setError(failure.message); }
				finally { setBusy(false); }
			};

			const downloadFile = async (file) => {
			setError("");
			try {
				const url = "/edu/api/lesson-plans/" + selected + "/files/" + file.id;
				setDownloadMessage("");
				const result = await saveFileToDisk({
					name: file.filename || "lesson-file",
					mediaType: file.media_type || "",
					read: async () => {
						const response = await fetch(url);
						if (!response.ok) throw new Error("下载失败：" + response.status);
						return response.blob();
					},
				});
				if (result && result.status === "cancelled") { setDownloadMessage("已取消保存"); return; }
				if (result && result.status === "saved") setDownloadMessage("已保存：" + (result.path || file.filename));
				else setDownloadMessage("已开始下载：" + (file.filename || "文件"));
			} catch (failure) {
				setError((failure && failure.message) || "保存失败");
			}
		};
			const dshOpenPath = async (path, action) => {
				const remote = services && services.remote;
				const session = remote && remote.session;
				if (!session || typeof session.openWorkspacePath !== "function") return false;
				try {
					await session.openWorkspacePath(action === "reveal" ? { path, action: "reveal" } : { path });
					return true;
				} catch (ignored) { return false; }
			};
			const revealFile = async (file) => {
				setError("");
				try {
					const data = await api("GET", "/edu/api/lesson-plans/" + selected + "/files/" + file.id + "/path");
					if (await dshOpenPath(String((data && data.path) || ""), "reveal")) {
						setFileMessage("已在文件管理器中定位");
						return;
					}
					await api("POST", "/edu/api/lesson-plans/" + selected + "/files/" + file.id + "/reveal", {});
					setFileMessage("已在文件管理器中定位");
				} catch (failure) { setError(failure.message || "无法打开文件位置"); }
			};
			const openFileWithSystem = async (file) => {
				setError("");
				try {
					const data = await api("GET", "/edu/api/lesson-plans/" + selected + "/files/" + file.id + "/path");
					if (await dshOpenPath(String((data && data.path) || ""))) return;
					await api("POST", "/edu/api/lesson-plans/" + selected + "/files/" + file.id + "/open", {});
				} catch (failure) { setError(failure.message || "无法打开文件"); }
			};
			const copyFilePath = async (file) => {
				setError("");
				try {
					const data = await api("GET", "/edu/api/lesson-plans/" + selected + "/files/" + file.id + "/path");
					await navigator.clipboard.writeText(String((data && data.path) || ""));
					setFileMessage("已复制文件路径");
				} catch (failure) { setError(failure.message || "无法复制文件路径"); }
			};
			const confirmFile = async (file) => {
				setError(""); setFileMessage(""); setFileBusy(file.id);
				try {
					await api("PATCH", "/edu/api/lesson-plans/" + selected + "/files/" + file.id + "/confirm", {});
					setFileMessage("已确认此文件");
					refreshFiles();
				} catch (failure) { setError(failure.message); }
				finally { setFileBusy(""); }
			};

			useEffect(() => {
				window.__eduFileAction = (action, target) => {
					const file = lessonFiles.find((item) => item.id === (target && target.fileId));
					if (!file) return;
					if (action === "edit") openFileEditor(file);
					else if (action === "preview") openPreview(file);
					else if (action === "reveal") revealFile(file);
					else if (action === "open") openFileWithSystem(file);
					else if (action === "path") copyFilePath(file);
					else if (action === "save") downloadFile(file);
				};
				return () => { if (window.__eduFileAction) delete window.__eduFileAction; };
			}, [lessonFiles, selected]);

			const openFileMenu = (event, file) => {
				event.preventDefault();
				event.stopPropagation();
				const contextMenus = services && services.contextMenus;
				if (!contextMenus || typeof contextMenus.open !== "function") return;
				contextMenus.open({
					kind: "eduFile",
					value: { planId: selected, fileId: file.id, confirmed: Boolean(file.confirmed_at) },
				}, { x: event.clientX, y: event.clientY });
			};

			const openPreview = async (file) => {
				if (preview && preview.file && preview.file.id === file.id && preview.data) { setPreviewOpen(true); return; }
				const draftKey = selected + "::" + file.id;
				const draft = previewDrafts.current[draftKey] || {};
				setPreviewOpen(true);
				setPreview({ file, draftKey, loading: true, data: null, pages: 0, selected: { ...(draft.selected || {}) }, notes: { ...(draft.notes || {}) }, message: "" });
				try {
					const data = await api("GET", "/edu/api/lesson-plans/" + selected + "/files/" + file.id + "/preview");
					const pageInfo = await api("GET", "/edu/api/lesson-plans/" + selected + "/files/" + file.id + "/pages");
					setPreview((current) => ({ ...current, loading: false, data, pages: pageInfo.count || 0 }));
				} catch (failure) {
					setPreview((current) => ({ ...current, loading: false, message: failure.message }));
				}
			};

			const loadFileEditor = async (file, page) => {
				const detail = await api("GET", "/edu/api/lesson-plans/" + selected + "/files/" + file.id + "/edit");
				let pageCount = detail.kind === "pptx" ? (detail.slides || []).length : 1;
				try {
					const info = await api("GET", "/edu/api/lesson-plans/" + selected + "/files/" + file.id + "/pages");
					pageCount = Math.max(pageCount, Number(info.count) || 0);
				} catch (ignored) { /* 页数不可用时用幻灯片数量 */ }
				const current = Math.min(Math.max(1, Number(page) || 1), Math.max(1, pageCount));
				const notes = detail.kind === "pptx" ? ((detail.slides[current - 1] || {}).notes || "") : "";
				return { file, loading: false, data: detail, draft: JSON.parse(JSON.stringify(detail)), baseline: JSON.stringify(detail), error: "", saving: false, prompt: false, page: current, pages: pageCount, notesDraft: notes, notesBaseline: notes, revision: Date.now() };
			};
			const openFileEditor = async (file) => {
				setError("");
				setFileEditor({ file, loading: true, data: null, draft: null, baseline: "", error: "", saving: false, prompt: false, page: 1, pages: 0, notesDraft: "", notesBaseline: "", revision: 0 });
				try {
					setFileEditor(await loadFileEditor(file, 1));
				} catch (failure) {
					setFileEditor({ file, loading: false, data: null, draft: null, baseline: "", error: failure.message || "无法打开文件", saving: false, prompt: false, page: 1, pages: 0, notesDraft: "", notesBaseline: "", revision: 0 });
				}
			};
			const reloadFileEditor = async (page) => {
				if (!fileEditor) return;
				setFileEditor((current) => current && { ...current, loading: true, error: "" });
				try {
					setFileEditor(await loadFileEditor(fileEditor.file, page === undefined ? fileEditor.page : page));
				} catch (failure) {
					setFileEditor((current) => current && { ...current, loading: false, error: failure.message || "无法读取文件" });
				}
			};
			const selectFilePage = (page) => {
				setFileEditor((current) => {
					if (!current || !current.data) return current;
					const next = Math.min(Math.max(1, page), Math.max(1, current.pages));
					const notes = current.data.kind === "pptx" ? ((current.data.slides[next - 1] || {}).notes || "") : "";
					return { ...current, page: next, notesDraft: notes, notesBaseline: notes };
				});
			};
			const saveFileEditorNotes = async () => {
				if (!fileEditor || fileEditor.data.kind !== "pptx") return true;
				await api("PUT", "/edu/api/lesson-plans/" + selected + "/files/" + fileEditor.file.id + "/slides/" + fileEditor.page + "/notes", { text: fileEditor.notesDraft });
				return true;
			};
			const saveFileEditor = async (closeAfter) => {
				if (!fileEditor || !fileEditor.draft) return;
				setFileEditor((current) => current && { ...current, saving: true, error: "" });
				try {
					if (JSON.stringify(fileEditor.draft) !== fileEditor.baseline) {
						await api("PUT", "/edu/api/lesson-plans/" + selected + "/files/" + fileEditor.file.id + "/edit", fileEditor.draft);
					}
					if (fileEditor.data.kind === "pptx") await saveFileEditorNotes();
					refreshFiles();
					setFileMessage("文件已保存；确认状态已重置");
					if (closeAfter) setFileEditor(null);
					else await reloadFileEditor(fileEditor.page);
				} catch (failure) {
					setFileEditor((current) => current && { ...current, saving: false, error: failure.message || "保存失败" });
				}
			};
			const addFileSlide = async () => {
				if (!fileEditor || fileEditor.data.kind !== "pptx") return;
				setFileEditor((current) => current && { ...current, saving: true, error: "" });
				try {
					await api("POST", "/edu/api/lesson-plans/" + selected + "/files/" + fileEditor.file.id + "/slides", {});
					refreshFiles();
					await reloadFileEditor(fileEditor.pages + 1);
				} catch (failure) {
					setFileEditor((current) => current && { ...current, saving: false, error: failure.message || "添加页面失败" });
				}
			};
			const removeFileSlide = async () => {
				if (!fileEditor || fileEditor.data.kind !== "pptx") return;
				if (fileEditor.pages <= 1) { setFileEditor((current) => current && { ...current, error: "至少保留一页" }); return; }
				setFileEditor((current) => current && { ...current, saving: true, error: "" });
				try {
					await api("DELETE", "/edu/api/lesson-plans/" + selected + "/files/" + fileEditor.file.id + "/slides/" + fileEditor.page, {});
					refreshFiles();
					await reloadFileEditor(Math.max(1, fileEditor.page - 1));
				} catch (failure) {
					setFileEditor((current) => current && { ...current, saving: false, error: failure.message || "删除页面失败" });
				}
			};
			const closeFileEditor = () => {
				if (!fileEditor) return;
				const dirty = (fileEditor.draft && JSON.stringify(fileEditor.draft) !== fileEditor.baseline) || fileEditor.notesDraft !== fileEditor.notesBaseline;
				if (dirty) setFileEditor({ ...fileEditor, prompt: true });
				else setFileEditor(null);
			};
			const updateFileEditor = (updater) => setFileEditor((current) => current && current.draft ? { ...current, draft: updater(current.draft) } : current);

			const togglePreviewBlock = (id) => {
				setPreview((current) => {
					if (!current) return current;
					const selected = { ...current.selected, [id]: !current.selected[id] };
					if (current.draftKey) previewDrafts.current[current.draftKey] = { ...current, selected };
					return { ...current, selected };
				});
			};

			const regenerate = async () => {
				const entries = Object.keys(preview.selected || {}).filter((key) => preview.selected[key]).map((key) => ({ key, label: "第 " + key.replace("page-", "") + " 页", note: String((preview.notes || {})[key] || "").trim() }));
				if (entries.length === 0) { setPreview((current) => ({ ...current, message: "先勾选要修改的页面" })); return; }
				const missing = entries.find((entry) => !entry.note);
				if (missing) { setPreview((current) => ({ ...current, message: "请给 " + missing.label + " 填写修改意见" })); return; }
				try {
					const editable = await api("POST", "/edu/api/lesson-plans/" + selected + "/files/" + preview.file.id + "/editable", {});
					await startSession([
						"先加载 lesson-prep 技能。",
						"打开文件：" + editable.path,
						"只修改下面选中的页面，其他页面保持不变；每页按对应意见修改：",
						...entries.map((entry) => "- " + entry.label + "：" + entry.note),
						"改完选中内容后，必须通读整份文件做一致性检查：标题/页码/活动编号是否连续、前后引用与小结是否仍指向正确内容、目录与作业是否和改动一致、前后表述是否通顺。",
						"因为这次修改引起的其他页面/段落不合理（例如编号跳跃、引用错位、重复或断裂），要一并修复；不要只改选中页，也不要做与本次修改无关的重写。",
						"保存后调用 edu_attach_lesson_file 把该文件重新登记到课程包 plan_id=" + selected + "，不要新建课程包。",
					].join("\n"), {});
					setPreview((current) => ({ ...current, message: "已提交修改任务，内容更新后会自动刷新" }));
					const baseline = new Set((lessonFiles || []).map((file) => file.id));
					const startedAt = Date.now();
					const watch = async () => {
						try {
							const latest = await api("GET", "/edu/api/lesson-plans/" + selected + "/files");
							const changed = (latest.items || []).some((file) => !baseline.has(file.id));
							if (changed) {
								refreshFiles();
								setPreview((current) => ({ ...current, message: "内容已更新" }));
								return;
							}
						} catch (ignored) { /* 继续等下一次 */ }
						if (Date.now() - startedAt < 60000) setTimeout(watch, 3000);
					};
					setTimeout(watch, 3000);
				} catch (failure) {
					setPreview((current) => ({ ...current, message: failure.message }));
				}
			};



			React.useEffect(() => {
				if (job && job.planId && job.planId !== selected) { setSelected(job.planId); refreshFiles(); }
				if (job && job.status === "done") { refreshList(); refreshFiles(); }
			}, [job && job.planId, job && job.status, job && job.files]);

			React.useEffect(() => {
				if (!preview || !preview.file || !lessonFiles.length) return;
				const newest = lessonFiles
					.filter((file) => file.filename === preview.file.filename)
					.sort((left, right) => String(right.created_at || "").localeCompare(String(left.created_at || "")))[0];
				if (newest && newest.id !== preview.file.id) openPreview(newest);
			}, [lessonFiles]);

			const selectedPreviewPages = preview && preview.data
				? Object.keys(preview.selected || {}).filter((key) => preview.selected[key]).map((key) => ({ key, label: "第 " + key.replace("page-", "") + " 页" }))
				: [];
			const elapsed = job && job.startedAt
				? Math.max(0, Math.round(((job.finishedAt || Date.now()) - job.startedAt) / 1000))
				: 0;
			const steps = job ? lessonSteps(job) : [];
			const doneCount = steps.filter(([, state]) => state === "done").length;
			const progressPercent = Math.round((doneCount / (steps.length || 1)) * 100);
			const [displayProgress, setDisplayProgress] = useState(0);
			const [coursewareFormat, setCoursewareFormat] = useState("ppt");
			useEffect(() => {
				if (!job) { setDisplayProgress(0); return undefined; }
				const timer = setInterval(() => {
					setDisplayProgress((current) => {
						const diff = progressPercent - current;
						if (Math.abs(diff) < 0.4) return progressPercent;
						return current + diff * 0.16;
					});
				}, 80);
				return () => clearInterval(timer);
			}, [progressPercent, job && job.status]);
			const profileData = profile.data || {};
			const subjectOptions = (profileData.subjects && profileData.subjects.length) ? profileData.subjects : SUBJECTS;
			const configuredBook = (profileData.textbooks || {})[gen.subject];
			const textbookOptions = configuredBook ? [configuredBook, ...TEXTBOOKS.filter((book) => book !== configuredBook)] : TEXTBOOKS;
			const stageOptions = profileData.stage ? [profileData.stage, ...STAGES.filter((stage) => stage !== profileData.stage)] : STAGES;

			const editorPanel = editor
				? ReactDOM.createPortal(
					h("div", { className: "edu-card edu-preview-modal edu-editor-modal", role: "dialog", "aria-modal": "true", "aria-label": "编辑课程包内容" },
						h("div", { className: "edu-row", style: { justifyContent: "space-between" } },
							h("strong", null, "编辑课程包内容"),
							h("button", { className: "edu-btn edu-btn-sm", onClick: () => setEditor(null) }, "关闭")),
						h("p", { className: "edu-meta" }, "修改课程包结构，保存后生成新版本；重新生成文件后生效。"),
						h("textarea", {
							className: "edu-input edu-editor-textarea",
							value: editor.text,
							spellCheck: false,
							onChange: (event) => setEditor({ ...editor, text: event.target.value, error: "" }),
							onKeyDown: (event) => { if ((event.metaKey || event.ctrlKey) && event.key === "Enter") saveEditor(); },
						}),
						editor.error ? h("p", { className: "edu-error" }, editor.error) : null,
						h("div", { className: "edu-row", style: { justifyContent: "flex-end" } },
							h("button", { className: "edu-btn edu-btn-sm", onClick: () => setEditor(null) }, "取消"),
							h("button", { className: "edu-btn edu-btn-sm edu-btn-primary", disabled: editor.saving, onClick: saveEditor }, editor.saving ? "保存中…" : "保存为新版本"))),
					document.body)
				: null;

			const fileEditorBlock = (key, label, text, onChange) => h("label", { key, className: "edu-file-editor-block" },
				h("span", null, label),
				h("textarea", { className: "edu-input", value: text, onChange: (event) => onChange(event.target.value) }));
			const fileEditorDirty = !!(fileEditor && ((fileEditor.draft && JSON.stringify(fileEditor.draft) !== fileEditor.baseline) || fileEditor.notesDraft !== fileEditor.notesBaseline));
			const updateSlideShape = (page, shapeId, value) => updateFileEditor((draft) => ({
				...draft,
				slides: draft.slides.map((slide) => slide.number === page
					? { ...slide, shapes: slide.shapes.map((shape) => shape.id === shapeId ? { ...shape, text: value } : shape) }
					: slide),
			}));
			const renderFileEditorBody = () => {
				if (!fileEditor || !fileEditor.data || !fileEditor.draft) return null;
				if (fileEditor.data.kind === "docx") {
					return h("div", { className: "edu-file-editor-body" },
						fileEditor.draft.paragraphs.map((paragraph) => fileEditorBlock(
							paragraph.id,
							paragraph.id.startsWith("t") ? "表格" : "段落",
							paragraph.text,
							(value) => updateFileEditor((draft) => ({
								...draft,
								paragraphs: draft.paragraphs.map((item) => item.id === paragraph.id ? { ...item, text: value } : item),
							})),
						)));
				}
				if (fileEditor.data.kind === "pptx") {
					return h("div", { className: "edu-file-editor-body" },
						fileEditor.draft.slides.map((slide) => h("section", { key: slide.number, className: "edu-file-editor-slide" },
							h("h4", null, "第 " + slide.number + " 页"),
							slide.shapes.map((shape) => fileEditorBlock(
								shape.id,
								"文本",
								shape.text,
								(value) => updateFileEditor((draft) => ({
									...draft,
									slides: draft.slides.map((item) => item.number === slide.number
										? { ...item, shapes: item.shapes.map((entry) => entry.id === shape.id ? { ...entry, text: value } : entry) }
										: item),
								})),
							)))));
				}
				return null;
			};
			const slideImageUrl = (number) => !fileEditor || !fileEditor.file ? "" : "/edu/api/lesson-plans/" + selected + "/files/" + fileEditor.file.id + "/pages/" + number + "?v=" + fileEditor.revision;
			const editorPrompt = fileEditor && fileEditor.prompt
				? h("div", { className: "edu-file-editor-confirm" },
					h("div", { className: "edu-card" },
						h("h3", null, "保存文档修改"),
						h("p", { className: "edu-meta" }, "是否保存对「" + fileEditor.file.filename + "」的修改？未保存的修改将丢失。"),
						h("div", { className: "edu-row", style: { justifyContent: "flex-end" } },
							h("button", { className: "edu-btn edu-btn-sm", onClick: () => setFileEditor({ ...fileEditor, prompt: false }) }, "取消"),
							h("button", { className: "edu-btn edu-btn-sm", onClick: () => setFileEditor(null) }, "不保存"),
							h("button", { className: "edu-btn edu-btn-sm edu-btn-primary", disabled: fileEditor.saving, onClick: () => saveFileEditor(true) }, "保存"))))
				: null;
			const renderSlideEditor = () => {
				if (!fileEditor || !fileEditor.file) return null;
				const currentSlide = ((fileEditor.draft.slides || [])[fileEditor.page - 1]) || { shapes: [] };
				return h("div", { className: "edu-slide-editor", role: "dialog", "aria-modal": "true", "aria-label": "编辑课件" },
					h("div", { className: "edu-slide-tabbar" },
						h("span", { className: "edu-slide-tab" }, fileEditor.file.filename),
						h("button", { type: "button", className: "edu-slide-tab-close", onClick: closeFileEditor, "aria-label": "关闭编辑器" }, "×"),
						h("span", { className: "edu-slide-tab-plus" }, "+")),
					h("div", { className: "edu-slide-titlebar" },
						h("strong", null, fileEditor.file.filename),
						h("span", { className: "edu-meta" }, fileEditorDirty ? "有未保存修改" : "已保存"),
						h("button", { className: "edu-btn edu-btn-sm", onClick: closeFileEditor }, "关闭")),
					h("div", { className: "edu-slide-menubar" },
						["开始", "插入", "美化", "切换", "动画", "放映", "视图"].map((label) => h("span", { key: label, "data-active": label === "开始" ? "true" : "false" }, label))),
					h("div", { className: "edu-slide-toolbar" },
						[["＋ 插入页面", addFileSlide, fileEditor.saving],
						["删除本页", removeFileSlide, fileEditor.saving || fileEditor.pages <= 1],
						["上一页", () => selectFilePage(fileEditor.page - 1), fileEditor.page <= 1],
						["下一页", () => selectFilePage(fileEditor.page + 1), fileEditor.page >= fileEditor.pages],
						].map(([label, action, disabled]) => h("button", { key: label, type: "button", className: "edu-slide-tool", disabled: !!disabled, onClick: action }, label)),
						h("button", { type: "button", className: "edu-slide-tool edu-slide-tool-primary", disabled: fileEditor.saving || !fileEditorDirty, onClick: () => saveFileEditor(false) }, fileEditor.saving ? "保存中…" : "保存")),
					h("div", { className: "edu-slide-workspace" },
						h("aside", { className: "edu-slide-thumbs" },
							h("button", { type: "button", className: "edu-slide-add", disabled: fileEditor.saving, onClick: addFileSlide }, "＋ 添加页面"),
							Array.from({ length: fileEditor.pages || 0 }, (_unused, index) => {
								const number = index + 1;
								return h("button", { key: number, type: "button", className: "edu-slide-thumb", "data-active": number === fileEditor.page ? "true" : "false", onClick: () => selectFilePage(number) },
									h("span", { className: "edu-slide-number" }, number),
									h("img", { src: slideImageUrl(number), alt: "第 " + number + " 页" }));
							})),
						h("main", { className: "edu-slide-stage" },
							fileEditor.loading ? h(Empty, { text: "正在加载页面…" }) : null,
							!fileEditor.loading ? h("div", { className: "edu-slide-canvas-wrap" },
								h("img", { className: "edu-slide-canvas", src: slideImageUrl(fileEditor.page), alt: "第 " + fileEditor.page + " 页" }),
								(currentSlide.shapes || []).map((shape) => h("textarea", {
									key: shape.id,
									className: "edu-slide-textbox",
									style: {
										left: (shape.x || 0) + "%",
										top: (shape.y || 0) + "%",
										width: Math.max(4, shape.w || 10) + "%",
										height: Math.max(4, shape.h || 8) + "%",
									},
									value: shape.text,
									onChange: (event) => updateSlideShape(fileEditor.page, shape.id, event.target.value),
								}))) : null,
							h("div", { className: "edu-slide-pagebar" }, "第 " + fileEditor.page + " / " + (fileEditor.pages || 0) + " 页")),
					),
					h("div", { className: "edu-slide-notes" },
						h("strong", null, "备注"),
						h("textarea", { className: "edu-input", placeholder: "点击添加备注", value: fileEditor.notesDraft || "", onChange: (event) => setFileEditor((current) => current && { ...current, notesDraft: event.target.value }) })),
					fileEditor.error ? h("p", { className: "edu-error" }, fileEditor.error) : null,
					editorPrompt);
			};
			const renderDocxEditor = () => h("aside", { className: "edu-file-editor", role: "dialog", "aria-modal": "true", "aria-label": "编辑文件" },
				h("div", { className: "edu-file-editor-head" },
					h("div", null,
						h("strong", null, fileEditor.file.filename),
						h("div", { className: "edu-meta" }, fileEditorDirty ? "有未保存修改" : "已保存")),
					h("button", { type: "button", className: "edu-btn edu-btn-sm", onClick: closeFileEditor }, "关闭")),
				fileEditor.loading ? h(Empty, { text: "正在解析文件…" }) : null,
				fileEditor.error ? h("p", { className: "edu-error" }, fileEditor.error) : null,
				renderFileEditorBody(),
				h("div", { className: "edu-file-editor-foot" },
					h("span", { className: "edu-meta" }, "直接编辑文字，保存后更新原文件并重置确认状态"),
					h("button", { type: "button", className: "edu-btn edu-btn-sm edu-btn-primary", disabled: fileEditor.saving || !fileEditorDirty, onClick: () => saveFileEditor(false) }, fileEditor.saving ? "保存中…" : "保存")),
				editorPrompt);
			const fileEditorPanel = fileEditor && fileEditor.file
				? ReactDOM.createPortal(
					fileEditor.data && fileEditor.data.kind === "pptx" ? renderSlideEditor() : renderDocxEditor(),
					document.body)
				: null;

			return h("div", { className: "edu-lesson" },
				h("header", { className: "edu-lesson-head" },
					h("div", { className: "edu-lesson-head-row" },
						h("div", null,
										h("h1", null, "课件与教案")))),
				h("div", { className: "edu-cols edu-lesson-layout" },
					h("div", { className: "edu-col" },
						h("div", { className: "edu-card edu-params-card", "data-collapsed": paramsCollapsed ? "true" : "false" },
							h("div", { className: "edu-row", style: { justifyContent: "space-between", alignItems: "center" } },
								h("h3", { style: { margin: 0 } }, "课程参数"),
								h("button", { className: "edu-btn edu-btn-sm", onClick: () => setParamsCollapsed(!paramsCollapsed) }, paramsCollapsed ? "展开" : "收起")),
							h("div", { className: "edu-form edu-form-grid" },
								h("label", { className: "edu-field" }, h("span", null, "学制"),
									h("select", { className: "edu-select", value: gen.stage, onChange: (event) => {
										const stage = event.target.value;
										setGen({ ...gen, stage, grade: gradesFor(stage)[0] });
									} }, stageOptions.map((stage) => h("option", { key: stage, value: stage }, stage)))),
								h("label", { className: "edu-field" }, h("span", null, "年级"),
									h("select", { className: "edu-select", value: gen.grade, onChange: (event) => setGen({ ...gen, grade: event.target.value }) },
										gradesFor(gen.stage).map((grade) => h("option", { key: grade, value: grade }, grade)))),
								h("label", { className: "edu-field" }, h("span", null, "学科"),
									h("select", { className: "edu-select", value: gen.subject, onChange: (event) => {
										const subject = event.target.value;
										const book = (profileData.textbooks || {})[subject];
										setGen({ ...gen, subject, ...(book ? { textbook: book } : {}) });
									} }, subjectOptions.map((subject) => h("option", { key: subject, value: subject }, subject)))),
								h("label", { className: "edu-field" }, h("span", null, "课型"),
									h("select", { className: "edu-select", value: gen.lessonType, onChange: (event) => setGen({ ...gen, lessonType: event.target.value }) },
										LESSON_TYPES.map((type) => h("option", { key: type, value: type }, type)))),
								h("label", { className: "edu-field" }, h("span", null, "课时"),
									h("select", { className: "edu-select", value: gen.duration, onChange: (event) => setGen({ ...gen, duration: event.target.value }) },
										DURATIONS.map((minutes) => h("option", { key: minutes, value: minutes }, minutes + " 分钟")))),
								h("label", { className: "edu-field" }, h("span", null, "教材"),
									h("select", { className: "edu-select", value: gen.textbook, onChange: (event) => setGen({ ...gen, textbook: event.target.value }) },
										textbookOptions.map((book) => h("option", { key: book, value: book }, book)))),
								h("label", { className: "edu-field edu-field-wide" }, h("span", null, "课题"),
									h("input", { className: "edu-input", placeholder: "可留空，由助手拟定", value: gen.topic, onChange: (event) => setGen({ ...gen, topic: event.target.value }) })),
								h("div", { className: "edu-generate-cell" },
									h("label", { className: "edu-field", style: { minWidth: "110px" } }, h("span", null, "课件格式"),
										h("select", { className: "edu-select", value: coursewareFormat, onChange: (event) => setCoursewareFormat(event.target.value) },
											h("option", { value: "ppt" }, "PPT"),
											h("option", { value: "html" }, "HTML"))),
									h("button", { className: "edu-btn edu-btn-primary", style: { minWidth: "180px" }, disabled: busy || running, onClick: generate },
										job && job.status === "starting" ? "提交中…" : job && job.status === "running" ? "生成中…" : "生成课程包"),
									job && job.status === "done" ? h("span", { className: "edu-tag" }, "已完成 " + elapsed + "s") : null,
									job && job.status === "error" ? h("span", { className: "edu-error" }, job.error) : null),
								))),
					h("div", { className: "edu-col" },
						h("div", { className: "edu-card" },
							h("div", { className: "edu-row", style: { justifyContent: "space-between", alignItems: "center" } },
								h("h3", { style: { margin: 0 } }, "生成进度"),
								h("span", { className: "edu-meta" }, job && (job.status === "starting" || job.status === "running") ? "正在生成课程" : job && job.status === "done" ? "生成完成" : "尚未开始")),
							h("p", { className: "edu-meta", style: { margin: "4px 0 12px" } }, "填写左侧参数并生成后，这里会显示当前步骤。"),
							!job ? h(Empty, { text: "尚未开始生成" }) : null,
							job && job.collapsed
								? h("div", { className: "edu-row", style: { marginTop: "8px" } },
									h("span", { className: "edu-meta" }, job.status === "done" ? "上一次生成已完成" : job.status === "error" ? "上一次生成失败" : "后台生成中"),
									h("button", { className: "edu-btn edu-btn-sm", onClick: () => setLessonJob({ ...job, collapsed: false }) }, "查看进度"))
								: null,
							job && !job.collapsed ? h("div", { className: "edu-progress" },
								h("div", { className: "edu-progress-caption" }, h("span", null, "生成进度")),
								h("div", { className: "edu-progress-rail" },
									h("div", { className: "edu-bar" }, h("i", { style: { width: displayProgress + "%" } })),
									steps.map(([label, state], index) =>
										h("div", { key: label, className: "edu-step", "data-state": state },
											h("span", { className: "edu-dot" }, state === "done" ? "✓" : String(index + 1)),
											h("span", { className: "edu-step-label" }, label)))),
								h("div", { className: "edu-progress-foot" },
									job.planId ? h("button", { className: "edu-btn edu-btn-sm", onClick: () => { setSelected(job.planId); refreshFiles(); } }, "打开这次生成的课程包") : null,
									h("button", { className: "edu-btn edu-btn-sm", onClick: () => setLessonJob((current) => current && { ...current, collapsed: true }) }, "收起"))) : null))),
				h("div", { className: "edu-card edu-lesson-workbench" },
					h("div", { className: "edu-lesson-history" },
					h("div", { className: "edu-row", style: { justifyContent: "space-between", alignItems: "center" } },
						h("h3", { style: { margin: 0 } }, "历史记录"),
						h("span", { className: "edu-meta" }, itemsWithFiles.length + " 份")),
					h("select", { className: "edu-select", style: { width: "100%", marginTop: "8px" }, value: selected, disabled: itemsWithFiles.length === 0, onChange: (event) => { setSelected(event.target.value); setChecks({}); setError(""); } },
						itemsWithFiles.length === 0 ? h("option", { value: "" }, "暂无历史记录") : itemsWithFiles.map((item) => h("option", { key: item.id, value: item.id }, item.title)))),
				h("div", { className: "edu-cols edu-lesson-files" },
					h("div", { className: "edu-col" },
						selected
							? h("div", null,
								h("div", { className: "edu-lesson-files-body" },
									h("div", { className: "edu-row", style: { justifyContent: "space-between" } },
									h("div", null, h("h3", { style: { margin: 0 } }, "教案与课件"), lessonFiles.length ? h("div", { className: "edu-meta" }, lessonFiles.length + " 个文件 · " + fileAge) : null)),
								fileEditorPanel,
									h(ErrorLine, { error: filesState.error === "404" ? "" : filesState.error }),
									lessonFiles.length === 0 && !filesState.loading
										? h(Empty, { text: "还没有成品。生成课程包后，助手会把 .docx 教案与 .pptx 课件登记进来，这里就能下载。" })
										: null,
									h("ul", { className: "edu-list" }, lessonFiles.map((file) =>
										h("li", {
											key: file.id,
											className: "edu-file-card",
											tabIndex: 0,
											title: "点击预览，双击编辑，右键查看更多操作",
											onClick: () => openPreview(file),
											onDoubleClick: () => openFileEditor(file),
											onContextMenu: (event) => openFileMenu(event, file),
											onKeyDown: (event) => { if (event.key === "Enter") openPreview(file); },
										},
											h("span", { className: FileTypeIcon ? "edu-file-glyph edu-file-glyph-native" : "edu-file-glyph" },
												FileTypeIcon ? h(FileTypeIcon, { path: file.filename, size: 20 }) : (/\.pptx$/i.test(file.filename) ? "P" : "W")),
											h("div", { className: "edu-file-main" },
												h("div", null, file.filename),
												h("div", { className: "edu-meta" }, "课程文件 · " + (fileSizeText ? fileSizeText(file.size) : Math.max(1, Math.round(file.size / 1024)) + " KB"))),
											h("span", { className: "edu-tag" }, file.confirmed_at ? "已确认" : "待确认"),
											h("div", { className: "edu-file-actions" },
												h("button", { className: "edu-btn edu-btn-sm", onClick: (event) => { event.stopPropagation(); openPreview(file); } }, "预览"),
												file.confirmed_at
													? h(React.Fragment, null,
														h("button", { className: "edu-btn edu-btn-sm edu-btn-primary", onClick: (event) => { event.stopPropagation(); downloadFile(file); } }, "下载"),
														file.id === firstConfirmedFileId ? h("button", { className: "edu-btn edu-btn-sm", onClick: (event) => { event.stopPropagation(); shareLesson(); } }, "共享") : null)
													: h("button", { className: "edu-btn edu-btn-sm edu-btn-primary", onClick: (event) => { event.stopPropagation(); confirmFile(file); }, disabled: fileBusy === file.id }, fileBusy === file.id ? "确认中…" : "确认此文件"))))),
									fileMessage ? h("span", { className: "edu-meta", style: { marginLeft: "8px" } }, fileMessage) : null,
									preview && previewOpen
										? ReactDOM.createPortal(h("div", { className: "edu-card edu-preview-modal" },
											h("div", { className: "edu-row", style: { justifyContent: "space-between" } },
												h("strong", null, "预览：" + (preview.file.filename || "")),
												h("button", { className: "edu-btn edu-btn-sm", onClick: () => setPreviewOpen(false) }, "关闭")),
											preview.loading ? h("p", { className: "edu-meta" }, "加载中…") : null,
											preview.message ? h("p", { className: "edu-meta" }, preview.message) : null,
											preview.data
												? h("div", null,
													h("div", { style: { maxHeight: "70vh", overflow: "auto", border: "1px solid rgba(128,128,128,.25)", borderRadius: "8px", background: "#f4f5f7", padding: "10px", paddingRight: selectedPreviewPages.length ? "330px" : "10px" } },
														Array.from({ length: preview.pages || 0 }, (_unused, index) => {
															const pageNo = index + 1;
															const key = "page-" + pageNo;
															return h("div", {
																key,
																onClick: () => togglePreviewBlock(key),
																style: {
																	position: "relative", cursor: "pointer", margin: "10px auto",
																	maxWidth: "900px", border: preview.selected[key] ? "2px solid rgba(80,140,255,.9)" : "1px solid rgba(128,128,128,.22)",
																	borderRadius: "8px", overflow: "hidden", background: "#fff",
																},
															},
																h("img", {
																	src: "/edu/api/lesson-plans/" + selected + "/files/" + preview.file.id + "/pages/" + pageNo,
																	alt: "第 " + pageNo + " 页",
																	loading: index < 2 ? "eager" : "lazy",
																	decoding: "async",
																	style: { width: "100%", display: "block" },
																}),
																h("div", { style: { position: "absolute", top: "8px", right: "8px", background: "rgba(255,255,255,.92)", borderRadius: "6px", padding: "2px 6px" }, onClick: (event) => event.stopPropagation() },
																	h(Check, { checked: !!preview.selected[key], onChange: () => togglePreviewBlock(key) }, "第 " + pageNo + " 页")));
														})),
												selectedPreviewPages.length
													? h("div", { className: "edu-preview-notes" },
													h("h4", null, "修改意见"),
													selectedPreviewPages.map(({ key, label }) =>
															h("div", { key, className: "edu-preview-note" },
																h("div", { className: "edu-preview-note-title" }, label),
																h("textarea", {
																	className: "edu-input",
																	placeholder: "填写这一页的修改意见",
																	value: (preview.notes || {})[key] || "",
																	onChange: (event) => setPreview((current) => {
																		const notes = { ...(current.notes || {}), [key]: event.target.value };
																		if (current.draftKey) previewDrafts.current[current.draftKey] = { ...current, notes };
																		return { ...current, notes };
																	}),
																}))),
													h("button", { className: "edu-btn edu-btn-primary", style: { width: "100%", marginTop: "4px" }, onClick: regenerate }, "提交修改"))
													: null)
												: null), document.body)
										: null,
																		shareMessage ? h("p", { className: "edu-meta" }, shareMessage) : null,
									downloadMessage ? h("p", { className: "edu-meta" }, downloadMessage) : null))
							: h("div", { className: "edu-lesson-files-body" }, h(Empty, { text: "选择课程包查看内容并确认" }))))));
		}

		/** 备课进度：能观测的都来自本机数据（新课程包、课程包里的文件）。 */
		function lessonSteps(job) {
			if (job.status === "starting") {
				return [
					["拟定课题", "active"],
					["生成教案", "wait"],
					["制作课件", "wait"],
					["打包校验", "wait"],
				];
			}
			if (job.status === "done") {
				return [
					["拟定课题", "done"],
					["生成教案", "done"],
					["制作课件", "done"],
					["打包校验", "done"],
				];
			}
			const plan = job.planId ? "done" : "active";
			const docx = job.files >= 1 ? "done" : (job.planId ? "active" : "wait");
			const pptx = job.files >= 2 ? "done" : (job.files >= 1 ? "active" : "wait");
			return [
				["拟定课题", "done"],
				["生成教案", plan],
				["制作课件", docx === "done" ? "active" : docx],
				["打包校验", pptx === "done" ? "active" : pptx],
			];
		}
		// ---------- 作业 ----------


		function ChatTime({ value }) {
			const [detail, setDetail] = React.useState(false);
			let text = "";
			try {
				const date = new Date(value);
				const dateText = date.toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit" });
				text = detail ? (date.getFullYear() + "年" + (date.getMonth() + 1) + "月" + date.getDate() + "日 " + dateText) : dateText;
			} catch (ignored) { text = ""; }
			return h("button", { type: "button", className: "edu-cocreate-time", title: "切换时间显示", onClick: () => setDetail((current) => !current) }, text);
		}

		function Combo({ id, value, onChange, options, placeholder, ariaLabel }) {
			const list = options || [];
			const searchable = list.length > 5;
			const current = list.find((item) => String(item.value) === String(value));
			const [text, setText] = React.useState(current ? current.label : "");
			const [open, setOpen] = React.useState(false);
			const [typed, setTyped] = React.useState(false);
			const [activeIndex, setActiveIndex] = React.useState(-1);
			const anchorRef = React.useRef(null);
			const [anchorRect, setAnchorRect] = React.useState(null);
			const signature = list.map((item) => String(item.value)).join("|");
			React.useEffect(() => {
				if (!open) { setAnchorRect(null); return; }
				const measure = () => {
					if (!anchorRef.current) return;
					const rect = anchorRef.current.getBoundingClientRect();
					setAnchorRect({ top: rect.bottom + 4, left: rect.left, width: rect.width });
				};
				measure();
				window.addEventListener("resize", measure);
				window.addEventListener("scroll", measure, true);
				return () => { window.removeEventListener("resize", measure); window.removeEventListener("scroll", measure, true); };
			}, [open]);
			React.useEffect(() => { setText(current ? current.label : ""); setTyped(false); }, [value, signature]);
			const filtered = searchable && typed
				? list.filter((item) => !text || item.label.includes(text) || String(item.value) === text)
				: list;
			React.useEffect(() => {
				if (!open) { setActiveIndex(-1); return; }
				const selected = filtered.findIndex((item) => String(item.value) === String(value));
				setActiveIndex(selected >= 0 ? selected : 0);
			}, [open, signature, text, value]);
			const choose = (item) => { setText(item.label); setTyped(false); setOpen(false); setActiveIndex(-1); onChange(String(item.value)); };
			const onKeyDown = (event) => {
				if (event.key === "ArrowDown") {
					event.preventDefault();
					if (!open) { setOpen(true); return; }
					setActiveIndex((index) => Math.min(filtered.length - 1, Math.max(0, index + 1)));
					return;
				}
				if (event.key === "ArrowUp") {
					event.preventDefault();
					if (!open) { setOpen(true); return; }
					setActiveIndex((index) => Math.max(0, index - 1));
					return;
				}
				if (event.key === "Enter") {
					if (!open) return;
					event.preventDefault();
					const item = filtered[activeIndex];
					if (item) choose(item);
					return;
				}
				if (event.key === "Escape") {
					if (open) { event.preventDefault(); setOpen(false); }
				}
			};
			const optionId = (index) => id + "-option-" + index;
			return h("div", { className: "edu-combo" },
				h("input", {
					ref: anchorRef,
					id, className: "edu-input", value: text,
					placeholder: searchable ? (placeholder || "输入或选择") : "请选择",
					readOnly: !searchable,
					role: "combobox",
					"aria-label": ariaLabel || undefined,
					"aria-expanded": open ? "true" : "false",
					"aria-controls": id + "-listbox",
					"aria-autocomplete": searchable ? "list" : "none",
					"aria-activedescendant": open && filtered[activeIndex] ? optionId(activeIndex) : undefined,
					style: searchable ? null : { cursor: "pointer", caretColor: "transparent" },
					onFocus: () => { setTyped(false); setOpen(true); },
					onClick: () => setOpen(true),
					onBlur: () => setTimeout(() => setOpen(false), 140),
					onKeyDown,
					onChange: (event) => {
						if (!searchable) return;
						setText(event.target.value);
						setTyped(true);
						setOpen(true);
						const hit = list.find((item) => item.label === event.target.value || String(item.value) === event.target.value);
						if (hit) onChange(String(hit.value));
					},
				}),
				open && anchorRect
					? ReactDOM.createPortal(
						filtered.length
							? h("div", { className: "edu-combo-list", id: id + "-listbox", role: "listbox", style: { position: "fixed", top: anchorRect.top, left: anchorRect.left, width: anchorRect.width, zIndex: 2147483000 } },
								filtered.slice(0, 100).map((item, index) =>
									h("button", {
										type: "button", key: item.value, id: optionId(index),
										className: "edu-combo-item",
										role: "option",
										"aria-selected": String(item.value) === String(value) ? "true" : "false",
										"data-active": index === activeIndex || String(item.value) === String(value) ? "true" : "false",
										onMouseEnter: () => setActiveIndex(index),
										onMouseDown: (event) => { event.preventDefault(); choose(item); },
									}, item.label)))
							: h("div", { className: "edu-combo-list", id: id + "-listbox", role: "status", style: { position: "fixed", top: anchorRect.top, left: anchorRect.left, width: anchorRect.width, zIndex: 2147483000 } }, "无匹配结果"),
						document.body)
					: null);
		}

		async function homeworkUploadFile(file) {
			if (!file.size || file.size > 32 * 1024 * 1024) throw new Error("请选择 32 MiB 以内的非空文件。");
			const digest = await crypto.subtle.digest("SHA-256", await file.arrayBuffer());
			const hash = Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, "0")).join("");
			const url = "/edu/api/homework/uploads";
			const saved = await api("POST", url, { name: file.name, size: file.size, sha256: hash });
			const existing = new Set(saved.received);
			for (let i = 0; i * saved.chunk_size < file.size; i++) {
				if (existing.has(i)) continue;
				const chunk = file.slice(i * saved.chunk_size, (i + 1) * saved.chunk_size);
				const data = await new Promise((resolve, reject) => {
					const reader = new FileReader();
					reader.onload = () => resolve(String(reader.result).split(",")[1]);
					reader.onerror = () => reject(new Error("文件读取失败，请重新选择同一文件。"));
					reader.readAsDataURL(chunk);
				});
				await api("PUT", url + "/" + saved.upload_id + "/chunks/" + i, { content_base64: data });
			}
			return saved.upload_id;
		}

		async function homeworkUploadTable(file) {
			const id = await homeworkUploadFile(file);
			return api("POST", "/edu/api/homework/uploads/" + id + "/import-table", {});
		}

		function HomeworkBatchGrade({ path, disabled, onFinished, pendingKey }) {
			const [job, setJob] = useState(null);
			const [error, setError] = useState("");
			const [starting, setStarting] = useState(false);
			const finish = React.useRef(onFinished);
			finish.current = onFinished;
			const active = job && ["running", "queued"].includes(job.status);
			const attempted=React.useRef("");
			useEffect(() => {
				let alive = true;
				api("GET", path + "/grade-job").then((result) => { if (alive) setJob(result); })
					.catch((err) => { if (alive) setError(err.message); });
				return () => { alive = false; };
			}, [path]);
			useEffect(() => {
				if (!active) return;
				let alive = true, timer;
				async function poll() {
					try {
						const result = await api("GET", path + "/grade-job");
						if (!alive) return;
						setJob(result); setError("");
						if (["running", "queued"].includes(result.status)) timer = setTimeout(poll, 650);
						else await finish.current();
					} catch (err) {
						if (alive) { setError(err.message); timer = setTimeout(poll, 2000); }
					}
				}
				timer = setTimeout(poll, 350);
				return () => { alive = false; clearTimeout(timer); };
			}, [path, active]);
			const start = async () => {
				setStarting(true); setError("");
				try {
					const result = await api("POST", path + "/grade-job", {});
					setJob(result);
					if (result.status === "completed") await finish.current();
				} catch (err) { setError(err.message); } finally { setStarting(false); }
			};
			useEffect(()=>{
				if(!pendingKey){attempted.current="";return;}
				if(!disabled && job && !active && !starting && attempted.current!==pendingKey){
					attempted.current=pendingKey;start();
				}
			},[pendingKey,disabled,job?.status,active,starting]);
			return h("div", { className:"edu-row" },
				h("button", { className:"edu-btn edu-btn-primary edu-btn-sm", disabled:disabled || active || starting, onClick:start },
					job && ["interrupted","failed"].includes(job.status) ? "重试 AI 初批" : "AI 自动批改"),
				active ? h("span", { role:"status" }, "批改中 " + job.done + " / " + job.total) : null,
				job && job.status === "completed" ? h("span",{className:"edu-meta"},"上次批改 " + job.written + " 份") : null,
				h(ErrorLine,{error:error || (job && job.error) || ""}));
		}

		function homeworkGenerationState(binding, startedAt, now = Date.now()) {
			const state = binding.session.getSnapshot();
			const entries = binding.eventSource.getSnapshot().entries;
			const calls = new Map(), questions = new Map();
			let started = false, ended = null, saveError = "", activeSince = startedAt;
			for (const {event} of entries) {
				const data = event.data;
				if (event.type === "turn/start") {
					started = true; ended = null; saveError = "";
					activeSince = event.time || activeSince;
					calls.clear(); questions.clear();
				}
				if (event.type === "turn/end") ended = data.reason;
				if (ended) continue;
				if (event.type === "tool/call") {
					calls.set(data.callId, data.name);
					if (data.name === "ask_user_question") {
						let text = "";
						try { text = JSON.parse(data.arguments).questions.map(q => q.question).filter(q => typeof q === "string").join(" · ").slice(0, 600); } catch {}
						questions.set(data.callId, text);
					}
				}
				if (event.type !== "tool/result") continue;
				const result = data.message;
				if (questions.delete(result.toolCallId)) activeSince = event.time || activeSince;
				if (calls.get(result.toolCallId) !== "edu_save_homework_set") continue;
				const text = result.content.filter(part => part.type === "text").map(part => part.text).join("");
				if (result.isError) { saveError = text.trim().slice(0, 260); continue; }
				let setId;
				try { setId = JSON.parse(text).id; }
				catch {
					// The education tool truncates long results at 20,000 characters. id is its first field.
					if (text.endsWith("…（已截断）")) setId = /^\s*\{\s*"id"\s*:\s*"([a-f0-9]{32})"\s*,/.exec(text)?.[1];
				}
				if (typeof setId === "string" && /^[a-f0-9]{32}$/.test(setId)) {
					return {status:"saved", message:"套题草稿已保存", setId};
				}
				saveError = "保存工具未返回有效的套题编号";
			}
			const failed = state.lastAgentError || state.promptError?.error?.message || state.openError?.message || ended?.error?.message;
			if (failed || ended || state.removed) {
				const detail = failed || saveError || ({aborted:"生成已取消", interrupted:"生成已中断", blocked:"生成受阻",
					"max-tokens":"生成达到输出上限"})[ended?.kind] || (state.removed ? "生成会话已移除" : "生成会话已结束，本次没有保存套题");
				return {status:"error", message:String(detail).slice(0, 260), setId:""};
			}
			if (questions.size) return {status:"waiting", message:"等待补充信息，可在工作台侧栏的原会话中回答", question:[...questions.values()].filter(Boolean).join(" · "), setId:""};
			if (now - activeSince >= 10 * 60 * 1000) return {status:"timeout", message:"生成时间较长，正在等待结果", setId:""};
			return {status:started || state.running ? "running" : "queued", message:saveError || (started || state.running ? "正在生成套题…" : "作业生成已排队…"), setId:""};
		}

		async function findHomeworkGenerations(account, host, signal) {
			const catalog = services?.sessions;
			if (!catalog?.list || !account || !host?.workspaceRoot || !host.dataDir) return [];
			// The launcher assigns one default directory per account. A custom directory may be shared.
			if (!/^[\w.-]+$/.test(account) || account === "." || account === "..") return [];
			const normalize = path => {
				const normalized = String(path).replace(/\\/g, "/").replace(/\/+$/, "");
				return /^[a-z]:\//i.test(normalized) ? normalized.toLowerCase() : normalized;
			};
			const root = normalize(host.workspaceRoot);
			if (root !== normalize(host.dataDir + "/workspaces/" + account)) return [];
			if (catalog.list.getSnapshot().phase !== "ready") await catalog.refresh();
			const {ids, byId} = catalog.list.getSnapshot();
			const rows = ids.map(id => byId[id]).filter(row => row && !row.blank && !row.parentId && !row.origin && row.cwd && normalize(row.cwd) === root)
				.sort((a,b) => b.updatedAt - a.updatedAt).slice(0, 8);
			const found = [];
			for (const row of rows) {
				if (signal?.aborted) break;
				let ref;
				try {
					ref = catalog.retain(row.id, {source:"eduHomework", signal});
					const binding = await ref.ready;
					const window = binding.eventSource.getSnapshot();
					if (window.hasMore || signal?.aborted) continue;
					const first = window.entries.find(({event}) => event.type === "user/message")?.event;
					const prompt = first?.data.content?.filter(part => part.type === "text").map(part => part.text).join("") || "";
					if (!prompt.startsWith("先加载 homework-review 技能。\n为班级「") || !prompt.includes("作业套题：学科=") || !prompt.includes("edu_save_homework_set")) continue;
					const state = homeworkGenerationState(binding, first.time);
					if (state.status === "saved" && found.some(job => job.status === "saved")) continue;
					if (state.status === "error") continue;
					found.push({sessionId:row.id, startedAt:first.time, ...state});
				} catch { /* A deleted or unloaded catalog entry may disappear while opening. */ }
				finally { ref?.release(); }
			}
			return found;
		}

		const homeworkGenerationJobs = new Map();
		const homeworkGenerationWatches = new Map();
		function readHomeworkGeneration(key) {
			if (homeworkGenerationJobs.has(key)) return homeworkGenerationJobs.get(key);
			try {
				const value = JSON.parse(sessionStorage.getItem(key));
				return value && typeof value.sessionId === "string" && Number.isFinite(value.startedAt) ? value : null;
			} catch { return null; }
		}
		function writeHomeworkGeneration(key,job) {
			homeworkGenerationJobs.set(key,job);
			try { sessionStorage.setItem(key,JSON.stringify(job)); } catch {}
			window.dispatchEvent(new CustomEvent("edu-homework-generation",{detail:key}));
		}
		function watchHomeworkGeneration(key,job,reference) {
			const previous = homeworkGenerationWatches.get(key);
			if (previous?.sessionId === job.sessionId) { reference?.release(); return; }
			previous?.stop();
			let ref=reference, timer, stopped=false;
			const stop=() => {
				if (stopped) return;
				stopped=true; clearInterval(timer); ref?.release(); homeworkGenerationWatches.delete(key);
			};
			homeworkGenerationWatches.set(key,{sessionId:job.sessionId,stop});
			writeHomeworkGeneration(key,job);
			(async() => {
				try {
					ref ||= services.sessions.retain(job.sessionId,{source:"eduHomework"});
					const binding = await (ref.ready || ref.binding);
					if(stopped) return;
					const tick=() => {
						const latest=readHomeworkGeneration(key);
						if (latest?.sessionId !== job.sessionId) {stop();return;}
						const state=homeworkGenerationState(binding,job.startedAt);
						if (latest.status!==state.status || latest.message!==state.message || latest.setId!==state.setId || latest.question!==state.question)
							writeHomeworkGeneration(key,{...latest,...state,question:state.question});
						if(state.status==="saved" || state.status==="error") stop();
					};
					timer=setInterval(tick,1000);tick();
				} catch(error) {
					if(!stopped) {
						writeHomeworkGeneration(key,{...job,status:"error",message:error.message || "作业生成会话无法读取"});
						stop();
					}
				}
			})();
		}
		const paperStages={draft:"作业草稿",ready:"已确认待发放",history:"作业历史"};
		function paperStage(paper){
			if(paper.status==="draft") return "draft";
			return ["sent","partial","recorded"].includes(paper.delivery_state) ? "history" : "ready";
		}
		function paperLabel(paper){
			return [paper.class_name,paper.subject,paper.scope || "未填范围",(paper.question_count || 0)+" 题"].filter(Boolean).join(" · ");
		}
		function PaperLibraryRow({ label, papers, selectedId, onSelect, onPreview, action }) {
			const [lastId,setLastId]=useState("");
			const active=papers.find(p=>p.id===selectedId);
			useEffect(()=>{if(active)setLastId(active.id);},[active?.id]);
			const paper=active || papers.find(p=>p.id===lastId) || papers[0];
			const title=paper ? paperLabel(paper) : "暂无"+label;
			return h("div",{className:"hw-library-row"},
				h("header",null,h("strong",null,label+"（"+papers.length+"）"),
					paper && action && h("button",{type:"button",className:"edu-btn edu-btn-sm",onClick:()=>onPreview(paper.id,true)},action)),
				h("div",{className:"edu-select hw-library-select"},
					h("span",{"aria-hidden":true},title),
					h("select",{"aria-label":label,title,value:paper?.id||"",disabled:!paper,onChange:e=>{setLastId(e.target.value);onSelect(e.target.value);}},
						papers.length ? papers.map(p=>h("option",{key:p.id,value:p.id},paperLabel(p))) : h("option",{value:""},title)),
					h("button",{type:"button",className:"edu-btn edu-btn-sm",disabled:!paper,"aria-label":"预览"+label,onClick:()=>onPreview(paper.id)},"预览")));
		}
		function HomeworkSetsCard({ sets, initialId, onSelect, refresh, requestedPreview, clearPreview }) {
			const [klasses, setKlasses] = useState([]);
			const [profile] = useApi("/edu/api/homework/profile");
			const subjectOptions = (profile.data && profile.data.subjects && profile.data.subjects.length) ? profile.data.subjects : SUBJECTS;
			const [form, setForm] = useState({ class_id: "", layer: "all", student_id: "", subject: "", scope: "", extra_scope: "", count: 10, difficulty: "mixed" });
			const [busy, setBusy] = useState(false);
			const [message, setMessage] = useState("");
			const [invalid,setInvalid]=useState(null);
			const formFields=React.useRef(null);
			const validation=(field)=>invalid?.field===field && h("span",{role:"alert",className:"edu-error"},invalid.text);
			const [students, setStudents] = useState([]);
			const [preview, setPreview] = useState(null);
			const [previewOpen, setPreviewOpen] = useState(false);
			const [previewLoading, setPreviewLoading] = useState(false);
			const [convertedExam,setConvertedExam]=useState("");
			const [exportFile, setExportFile] = useState(null);
			const [exportBusy, setExportBusy] = useState(false);
			const [who] = useApi("/edu/api/whoami");
			const [host] = useApi("/edu/-/host");
			const account=who.data?.teacher?.account, school=who.data?.school?.code;
			const jobKey=account && school ? "edu-homework-generation:"+JSON.stringify([school,account]) : "";
			const [job,setJob]=useState(null), [previousJobs,setPreviousJobs]=useState([]);
			const previewRequest=React.useRef(0);
			useEffect(()=>{
				if(!jobKey){setJob(null);return;}
				const update=e=>{if(!e || e.detail===jobKey)setJob(readHomeworkGeneration(jobKey));};
				window.addEventListener("edu-homework-generation",update);
				update();
				const stored=readHomeworkGeneration(jobKey);
				if(stored && !["saved","error"].includes(stored.status)) watchHomeworkGeneration(jobKey,stored);
				return ()=>window.removeEventListener("edu-homework-generation",update);
			},[jobKey]);
			useEffect(()=>{
				setPreviousJobs([]);
				if(!jobKey || !host.data) return;
				const abort=new AbortController();
				findHomeworkGenerations(account,host.data,abort.signal).then(jobs=>{
					if(!abort.signal.aborted) setPreviousJobs(jobs);
				}).catch(()=>{});
				return ()=>abort.abort();
			},[jobKey,host.data]);

			const previewJob = job || previousJobs.find(item => item.status === "saved");

			const [org] = useApi("/edu/api/org/classes");
			useEffect(() => {
				const allowed = (profile.data && profile.data.classes) || [];
				const filtered = ((org.data && org.data.items) || []).filter((item) => allowed.includes(item.name));
				setKlasses(filtered);
				setForm((prev) => filtered.some((item) => item.id === prev.class_id) ? prev : { ...prev, class_id: filtered[0]?.id || "" });
			}, [org.data, profile.data]);
			useEffect(() => {
				if (!form.class_id) { setStudents([]); return; }
				api("GET", "/edu/api/class-edu/classes/" + form.class_id + "/students")
					.then((result) => setStudents(result.items || []))
					.catch(() => setStudents([]));
			}, [form.class_id]);
			useEffect(() => {
				if(profile.data?.subjects?.length===1) setForm(current=>current.subject ? current : {...current,subject:profile.data.subjects[0]});
			}, [profile.data]);

			const objectOptions = [
				{ value: "all", label: "全班统一" },
				{ value: "top", label: "拓展层" },
				{ value: "middle", label: "提升层" },
				{ value: "bottom", label: "基础层" },
				...students.map((student) => ({ value: "student:" + student.id, label: student.name })),
			];
			const objectValue = form.student_id ? "student:" + form.student_id : form.layer;
			const changeObject = (value) => {
				if (value.startsWith("student:")) setForm({ ...form, layer: "special", student_id: value.slice(8) });
				else setForm({ ...form, layer: value, student_id: "" });
			};

			const [showDispatch,setShowDispatch]=useState(false);
			const openPreview = async (id,dispatch=false) => {
				setShowDispatch(dispatch);
				onSelect(id);
				const request=++previewRequest.current;
				if (preview && preview.id === id && !preview.error && !previewLoading) { setPreviewOpen(true); return; }
				setPreviewOpen(true);
				setPreviewLoading(true);
				setPreview({ id, pages: 0 });
				try {
					const detail = await api("GET", "/edu/api/homework/sets/" + id);
					if(request!==previewRequest.current)return;
					setPreview({...detail,pages:0}); setPreviewLoading(false);
					const pageInfo = await api("GET", "/edu/api/homework/sets/" + id + "/preview-pages").catch(() => ({ count: 0 }));
					if (request===previewRequest.current && pageInfo.count) setPreview(current=>current?.id===id ? {...current,pages:pageInfo.count} : current);
				} catch (failure) { if(request===previewRequest.current)setPreview({ id, error: failure.message }); }
				finally { if(request===previewRequest.current)setPreviewLoading(false); }
			};
			useEffect(()=>{
				if(!jobKey || job?.status!=="saved" || readHomeworkGeneration(jobKey)?.sessionId!==job.sessionId) return;
				refresh();
			},[jobKey,job]);
			useEffect(()=>{
				if (requestedPreview) { openPreview(requestedPreview.id, requestedPreview.dispatch); clearPreview(); }
			},[requestedPreview]);
			const generate = async () => {
				setMessage("");
				const issue = !form.class_id ? ["class","请选择要布置作业的班级"] :
					!form.subject ? ["subject","请选择作业学科"] :
					!form.scope.trim() ? ["scope","请先填写知识点或章节范围，例如“分数的加减法”"] :
					!Number.isInteger(Number(form.count)) || Number(form.count)<1 || Number(form.count)>60 ? ["count","题量须为 1 至 60 的整数"] : null;
				if(issue){
					setInvalid({field:issue[0],text:issue[1]});
					formFields.current?.querySelector('[data-generation-field="'+issue[0]+'"] :is(input,select)')?.focus();
					return;
				}
				setInvalid(null);
				if(!jobKey){setMessage("暂未读取到教师账号，请稍后重试");return;}
				setBusy(true);
				try {
					const klass = klasses.find((item) => item.id === form.class_id);
					let weakText = "";
					try {
						const weak = await api("GET", "/edu/api/homework/weak-points?class_id=" + form.class_id);
						weakText = (weak.items || []).slice(0, 8).map((item) => item.knowledge_point + "（错 " + item.count + " 次）").join("、");
					} catch (ignored) { /* 没有历史错题 */ }
					const started=await startSession([
						"先加载 homework-review 技能。",
						"为班级「" + (klass ? klass.name : "") + "」生成一份" + ({all:"班级统一",top:"拓展层",middle:"提升层",bottom:"基础层",special:"特殊定制"}[form.layer] || "班级统一") + "作业套题：学科=" + form.subject + "；范围=" + form.scope + "；题量=" + form.count + "；难度=" + form.difficulty + "。",
						"套题参数已经确认，直接按表单生成和保存，无需再询问题型或难度；没有补充范围时保持空字符串。"
							+ JSON.stringify({class_id:form.class_id,student_id:form.student_id,layer:form.layer,subject:form.subject,scope:form.scope.trim(),extra_scope:form.extra_scope,count:Number(form.count),difficulty:form.difficulty}),
						"步骤：1) edu_search_knowledge(module=homework, purpose=generation)；2) edu_list_homework 取错题历史；3) 按知识点与错因设计基础题、易错题、变式题；4) 每题给答案与解析，并标注认知层次 bloom_level（1记忆 2理解 3应用 4分析 5评价 6创造）、scenario_type（常规或新情境），主观题另标 solo_level（0-4）；5) edu_save_homework_set 保存草稿（class_id、subject、scope、questions 都要填，标注字段一并写入）。",
						"本节课知识点以「" + form.scope + "」为主；班级历史薄弱点：" + (weakText || "暂无") + "。",
						"要求：不出现学生姓名，不编造课标。",
					].join("\n"), host.data?.workspaceRoot ? {cwd:host.data.workspaceRoot} : {});
					watchHomeworkGeneration(jobKey,{sessionId:started.sessionId,startedAt:Date.now(),status:"queued",
						message:"作业生成已排队…",setId:""},started.reference);
				} catch (failure) { setMessage(failure.message); }
				finally { setBusy(false); }
			};

			const generateLayers = async () => {
				setMessage("");
				setBusy(true);
				try {
					const klass = klasses.find((item) => item.id === form.class_id);
					await startSession([
						"先加载 homework-review 技能。",
						"为班级「" + (klass ? klass.name : "") + "」生成三层作业：基础层、提升层、拓展层各一套。学科=" + form.subject + "；范围=" + form.scope + "；每层题量=" + form.count + "；难度按层调整。",
						"每套题都要调用一次 edu_save_homework_set，分别传 layer=top、layer=middle、layer=bottom；extra_scope=" + (form.extra_scope || "空") + "。",
						"每题给答案与解析，并标注 bloom_level、scenario_type，主观题标 solo_level。不出现学生姓名。",
					].join("\n"), {});
					setMessage("已提交三层生成；稍后刷新查看");
					setTimeout(load, 15000);
				} catch (failure) { setMessage(failure.message); }
				finally { setBusy(false); }
			};

			const confirm = async (id) => {
				try {
					await api("POST", "/edu/api/homework/sets/" + id + "/confirm", {});
					setMessage("");
					refresh();
					setPreview((current) => current?.id === id ? { ...current, status: "confirmed" } : current);
				} catch (failure) { setMessage(failure.message); }
			};

			const copyToWeCom = async (id) => {
				setMessage("");
				try {
					const detail = await api("GET", "/edu/api/homework/sets/" + id);
					const lines = [
						"作业发放：" + (detail.subject || "") + " " + (detail.scope || ""),
						"班级：" + (klasses.find((item) => item.id === detail.class_id) || {}).name + "    学科：" + detail.subject,
						"",
						"题目：",
						...(detail.questions || []).map((question) => question.no + ". " + question.stem),
						"",
						"请完成上面的题目，完成后拍照发给班主任。",
					];
					const text = lines.join("\n");
					if (navigator.clipboard && navigator.clipboard.writeText) {
						await navigator.clipboard.writeText(text);
					} else {
						const area = document.createElement("textarea");
						area.value = text; document.body.appendChild(area); area.select(); document.execCommand("copy"); area.remove();
					}
					setMessage("已复制，打开企微班级作业粘贴发布即可");
				} catch (failure) { setMessage(failure.message); }
			};

			const publishToParents = async (id, mode) => {
				setMessage("");
				try {
					const channel = (profile.data && profile.data.channels && profile.data.channels.homework) || "";
					const result = await api("POST", "/edu/api/homework/sets/" + id + "/publish", { mode, ...(channel && mode !== "group" ? { channel } : {}) });
					setMessage(result.note || "已开始发放");
				} catch (failure) { setMessage(failure.message); }
			};
			const saveTag = async (no, field, value) => {
				try {
					await api("PATCH", "/edu/api/homework/sets/" + preview.id + "/questions/" + no, { [field]: value === "" ? null : value });
					setPreview((current) => ({
						...current,
						data: {
							...current.data,
							questions: (current.data.questions || []).map((question) =>
								question.no === no ? { ...question, [field]: value === "" ? null : value } : question),
						},
					}));
				} catch (failure) {
					setPreview((current) => ({ ...current, message: failure.message }));
				}
			};



			const exportWord = async (id) => {
				try {
					await startSession([
						"先加载 homework-review 技能。",
						"调用 edu_get_homework_set 读取套题 " + id + "。",
						"用 office-docx 技能生成 .docx（题目页 + 参考答案页），完成后 present 交付。",
					].join("\n"), {});
					setMessage("已提交导出；完成后在会话里交付");
				} catch (failure) { setMessage(failure.message); }
			};

			const buildExport = async (paper, download=false) => {
				if (!paper?.id) return;
				setExportBusy(true);
				try {
					const name = (paper.document_kind==="exam"?"试卷_":"作业_") + (paper.scope ? paper.scope.replace(/[\\/:*?"<>|]/g, "_") : paper.id) + ".docx";
					const read = async () => {
						const response = await fetch("/edu/api/homework/sets/" + paper.id + "/export");
						if (!response.ok) throw new Error("生成试卷文件失败：" + response.status);
						const blob = await response.blob();
						setExportFile({blob,name,setId:paper.id});
						return blob;
					};
					if (download) {
						const result = await saveFileToDisk({name,mediaType:"application/vnd.openxmlformats-officedocument.wordprocessingml.document",read});
						setPreview(current=>current?.id===paper.id ? {...current,message:result?.status==="cancelled"?"已取消保存":"已提交 Word 试卷下载"} : current);
					} else { await read(); setMessage("作业文档已生成"); }
				} catch (failure) { setMessage(failure.message); setPreview(current=>current?.id===paper.id ? {...current,message:failure.message} : current); }
				finally { setExportBusy(false); }
			};
			const saveExport = async () => {
				if (!exportFile) return;
				try {
					const result = await saveFileToDisk({ name: exportFile.name, mediaType: "application/vnd.openxmlformats-officedocument.wordprocessingml.document", read: async () => exportFile.blob });
					setMessage(result && result.status === "saved" ? "已保存：" + (result.path || exportFile.name) : result && result.status === "cancelled" ? "已取消保存" : "已开始下载");
				} catch (failure) { setMessage(failure.message); }
			};
			return h("div", { className: "edu-homework-layout hw-library-layout" },
				h("div", { className: "edu-card" },
					h("h3", null, "按范围生成作业"),
					h("div", { className: "edu-form edu-form-grid",ref:formFields },
						h("label", { className: "edu-field","data-generation-field":"class" }, h("span", null, "班级"),
							h(Combo, { id: "hw-class-options", value: form.class_id, onChange: (value) => {setInvalid(null);setForm({ ...form, class_id: value, student_id:"", layer:form.student_id?"all":form.layer });}, options: klasses.map((klass) => ({ value: klass.id, label: klass.name })), placeholder: "输入或选择班级" }),validation("class")),
						h("label", { className: "edu-field" }, h("span", null, "作业对象"),
							h(Combo, { id: "hw-object-options", value: objectValue, onChange: changeObject, options: objectOptions, placeholder: "输入或选择作业对象" })),
						h("label", { className: "edu-field","data-generation-field":"subject" }, h("span", null, "学科"),
							h("select", { className: "edu-select", value: form.subject, onChange: (event) => {setInvalid(null);setForm({ ...form, subject: event.target.value });} }, h("option",{value:""},"请选择学科"),subjectOptions.map((subject) => h("option", { key: subject, value: subject }, subject))),validation("subject")),
						h("label", { className: "edu-field","data-generation-field":"scope" }, h("span", null, "范围"),
							h("input", { className: "edu-input", placeholder: "知识点/章节范围（必填）", value: form.scope, onChange: (event) => {setInvalid(null);setForm({ ...form, scope: event.target.value });} }),validation("scope")),
						h("label", { className: "edu-field" }, h("span", null, "补充范围"),
							h("input", { className: "edu-input", placeholder: "选填，如背诵/抄写", value: form.extra_scope, onChange: (event) => setForm({ ...form, extra_scope: event.target.value }) })),
						h("label", { className: "edu-field","data-generation-field":"count" }, h("span", null, "题量"),
							h("input", { className: "edu-input", type: "number", min: "1", max: "60", value: form.count, onChange: (event) => {setInvalid(null);setForm({ ...form, count: event.target.value });} }),validation("count")),
						h("label", { className: "edu-field" }, h("span", null, "难度"),
							h("select", { className: "edu-select", value: form.difficulty, onChange: (event) => setForm({ ...form, difficulty: event.target.value }) },
								h("option", { value: "mixed" }, "混合"), h("option", { value: "easy" }, "基础"), h("option", { value: "medium" }, "中等"), h("option", { value: "hard" }, "提高")))),
					h("div", { className: "edu-row", style: { marginTop: "16px", paddingTop: "12px", borderTop: "1px solid rgba(128,128,128,.18)" } },
						h("button", { className: "edu-btn edu-btn-primary", disabled: busy || ["queued","running"].includes(job?.status), onClick: generate }, busy ? "提交中…" : "生成作业"),
						!busy && previewJob?.status==="saved" && h("button",{type:"button",className:"edu-btn edu-btn-sm",onClick:()=>openPreview(previewJob.setId)},"预览")),
					[job,...previousJobs.filter(item=>item.sessionId!==job?.sessionId && item.status!=="saved")].filter(Boolean).map(item=>
						h("div",{key:item.sessionId,className:"edu-row"},
							h("span",{className:"edu-meta",role:"status"},(item===job ? "" : "之前的生成 · ")+item.message),
							item.question && h("span",{className:"edu-meta"},item.question))),
					message ? h("p", { className: "edu-meta" }, message) : null),
				h("div", { className: "edu-card" },
					h("h3", null, "我的作业"),
					Object.entries(paperStages).map(([key,label])=>h(PaperLibraryRow,{key,label,papers:sets.filter(s=>paperStage(s)===key),
						selectedId:initialId,onSelect,onPreview:openPreview,action:key==="history"?"查看发放记录":key==="ready"?"发送作业":null}))),
				exportFile
					? h("div", { className: "edu-card edu-file-card" },
						h("span", { className: "edu-file-glyph" }, "W"),
						h("div", { className: "edu-file-main" },
							h("div", null, exportFile.name),
							h("div", { className: "edu-meta" }, "作业文档 · " + Math.max(1, Math.round(exportFile.blob.size / 1024)) + " KB")),
						h("div", { className: "edu-file-actions" },
								h("button", { className: "edu-btn edu-btn-sm", onClick: () => openPreview(exportFile.setId) }, "预览"),
							h("button", { className: "edu-btn edu-btn-sm edu-btn-primary", onClick: saveExport }, "下载")))
					: null,

				preview && previewOpen
					? ReactDOM.createPortal(h("div", { className: "edu-card edu-preview-modal",style:{maxHeight:"90vh",overflowY:"auto"} },
						previewLoading
							? h("p", { className: "edu-meta" }, "加载中…")
							: preview.error
								? h("div", null, h(ErrorLine, { error: preview.error }), h("button", { className: "edu-btn", onClick: () => setPreviewOpen(false) }, "关闭"))
								: h("div", null,
									h("div", { className: "edu-row", style: { justifyContent: "space-between" } },
										h("strong", null, "预览：" + (preview.scope || "作业套题")),
										h("button", { className: "edu-btn edu-btn-sm", onClick: () => setPreviewOpen(false) }, "关闭")),
									!showDispatch && h("div", { style: { maxHeight: "50vh", overflow: "auto", border: "1px solid rgba(128,128,128,.25)", borderRadius: "8px", background: "#f4f5f7", padding: "10px" } },
										!preview.pages ? (preview.questions || []).map((q) => h("div", { key: q.no, className: "edu-card" },
											h("strong", null, q.no + ". （"+(q.score ?? 1)+" 分）",h(HomeworkMath,{text:q.stem})), h("p", null,"参考答案：",h(HomeworkMath,{text:q.answer})), q.explanation ? h("p", null,h(HomeworkMath,{text:q.explanation})) : null)) :
										Array.from({ length: preview.pages || 0 }, (_unused, index) => {
											const pageNo = index + 1;
											return h("div", { key: pageNo, style: { margin: "10px auto", maxWidth: "900px", background: "#fff", border: "1px solid rgba(128,128,128,.22)", borderRadius: "8px", overflow: "hidden" } },
												h("img", { src: "/edu/api/homework/sets/" + preview.id + "/preview-pages/" + pageNo, alt: "第 " + pageNo + " 页", loading: index < 2 ? "eager" : "lazy", decoding: "async", style: { width: "100%", display: "block" } }),
												h("div", { className: "edu-meta", style: { textAlign: "center", padding: "4px" } }, "第 " + pageNo + " 页"));
										})),
									h("button",{type:"button",className:"edu-btn edu-btn-sm",disabled:exportBusy,onClick:()=>buildExport(preview,true)},preview.document_kind==="exam"?"下载 Word 试卷":"下载 Word 作业"),
									preview.message && h("p",{className:"edu-meta",role:"status"},preview.message),
									preview.status==="confirmed" && h("button",{type:"button",className:"edu-btn edu-btn-primary",onClick:()=>setShowDispatch(!showDispatch)},showDispatch?"返回题目":preview.document_kind==="exam"?"发送试卷":"发送作业"),
									showDispatch && preview.status==="confirmed" && h(HomeworkDeliveryPanel,{key:preview.id,target:preview,onChanged:refresh,onPublished:onSelect,compose:true}),
									preview.document_kind==="exam" ? (preview.status==="confirmed" ?
										h("button",{type:"button",className:"edu-btn edu-btn-primary",disabled:convertedExam===preview.id,onClick:async()=>{
											setConvertedExam(preview.id);
											try {
												const copy=await api("POST","/edu/api/homework/sets",{source_exam_id:preview.id});
												refresh(); await openPreview(copy.id);
											} catch(error){setPreview(current=>({...current,message:error.message}));}
											finally{setConvertedExam("");}
										}},"用此试卷布置作业") :
										h("button",{type:"button",className:"edu-btn edu-btn-primary",onClick:()=>confirm(preview.id)},"确认生成试卷")) :
									preview.status === "confirmed"
										? h("div",{className:"edu-row"},
											h("button", { className: "edu-btn edu-btn-sm edu-btn-primary", disabled: exportBusy, onClick: ()=>buildExport(preview) }, exportBusy ? "生成中…" : "生成作业文件"))
										: h("button", { className: "edu-btn edu-btn-sm edu-btn-primary", onClick: () => confirm(preview.id) }, "已核对，确认这套题"))), document.body)
					: null);
		}

		function HomeworkPhotoIntake({ photo, setPhoto, onUse, replaceEntry, disabled }) {
			const update = (fields) => setPhoto((prev) => ({ ...prev, ...fields }));
			function choose(file) {
				if (!file || disabled || photo.busy) return;
				if (!/\.(jpe?g|png)$/i.test(file.name) || file.size > 3 * 1024 * 1024 || !file.size) {
					update({ error: "请选择 3 MB 以内的 JPG 或 PNG 图片" });
					return;
				}
				update({ busy: "load", error: "" });
				const reader = new FileReader();
				reader.onerror = () => update({ busy: "", error: "无法读取图片，请重新选择" });
				reader.onload = () => setPhoto({ name: file.name, url: String(reader.result), text: "", engine: "", busy: "", error: "" });
				reader.readAsDataURL(file);
			}
			async function recognize() {
				if (!photo.url || photo.busy || disabled) return;
				update({ busy: "ocr", error: "" });
				try {
					const result = await api("POST", "/edu/api/homework/read-photo", {
						name: photo.name, content_base64: photo.url.slice(photo.url.indexOf(",") + 1)
					});
					update({ text: homeworkMathDelimiters(result.text), engine: result.engine, reasons: result.review_reasons || [], checked: false, busy: "" });
				} catch (error) {
					update({ busy: "", error: error.message });
				}
			}
			const locked = !!photo.busy || disabled;
			const length = (photo.text || "").trim().length;
			return h("section", { className: "edu-card", style: { gridColumn: "1 / -1" } },
				h("h3", null, "拍照取题"),
				h("label", { className: "edu-field" },
					h("span", null, "选择题目图片（JPG / PNG，最多 3 MB）"),
					h("input", { type: "file", accept: "image/jpeg,image/png,.jpg,.jpeg,.png", disabled: locked, onChange: (e) => {
						const file = e.target.files[0]; e.target.value = ""; choose(file);
					} })),
				photo.busy === "load" ? h("p", { className: "edu-meta", role: "status" }, "正在读取本地图片…") : null,
				photo.url ? h("div", { className: "edu-meeting-section" },
					h("div", { style: { display: "flex", flexWrap: "wrap", alignItems: "flex-start", gap: 16 } },
						h("div", { style: { flex: "1 1 260px", minWidth: 0 } },
							h("div", { className: "edu-meta" }, "原图 · " + photo.name),
							h("img", { src: photo.url, alt: "待校对的原始题图", style: { width: "100%", maxHeight: 380, objectFit: "contain" } })),
						h("label", { className: "edu-field", style: { flex: "1 1 260px", minWidth: 0 } },
							h("span", null, "待校对的题干"),
							h("textarea", { className: "edu-textarea", rows: 8, value: photo.text || "", disabled: locked,
								placeholder: "可参照左侧原图手动录入，也可识别后逐字校对。", onChange: (e) => update({ text: e.target.value }) }),
							h("span", { className: "edu-meta" }, (photo.engine ? "识别引擎 " + photo.engine + " · " : "") + length + " / 2000 字"))),
					h("p", { className: "edu-meta" }, length > 2000 ? "请将内容整理为一道不超过 2000 字的题目。" : "识别会将原图提交至学校配置的视觉模型。服务无结果时尝试 Windows 本机 OCR，请核对公式、符号和选项。"),
					photo.reasons?.length ? h("label", { className: "edu-field" },
						h("span", null, photo.reasons.join("。")),
						h("span", null, h("input", { type: "checkbox", checked: !!photo.checked, onChange: (e) => update({ checked: e.target.checked }) }), " 已对照原图核准题干")) : null,
					h("div", { className: "edu-row" },
						h("button", { type: "button", className: "edu-btn", disabled: locked || !!photo.text, onClick: recognize },
							photo.busy === "ocr" ? "正在识别…" : "发送图片到学校配置的视觉服务并识别"),
						h("button", { type: "button", className: "edu-btn edu-btn-primary", disabled: locked || !length || length > 2000 || (!!photo.reasons?.length && !photo.checked), onClick: () => onUse(photo.text.trim()) }, replaceEntry ? "替换录题题干并清空原答案" : "填入题干并补充答案"),
						h("button", { type: "button", className: "edu-btn edu-btn-sm", disabled: locked, onClick: () => setPhoto({}) }, "移除图片和校对文字"))) : null,
				h(ErrorLine, { error: photo.error }));
		}

		function homeworkMathDelimiters(text) {
			return String(text ?? "").replace(/\\\[([\s\S]*?)\\\]|\\\(([^\n]*?)\\\)|\$\$([\s\S]*?)\$\$/g,
				(_, block, inline, dollars) => "$" + (block ?? inline ?? dollars).trim().replace(/\s*\n\s*/g," ") + "$");
		}
		function HomeworkMath({ text }) {
			const operators = { "\\times":"×", "\\div":"÷", "\\pm":"±", "\\le":"≤", "\\ge":"≥", "\\pi":"π" };
			function parse(expression) {
				const tokens = expression.match(/\\[A-Za-z]+|[a-zA-Z]|[0-9]+(?:\.[0-9]+)?|[^\s]/gu) || [];
				let index = 0;
				function atom(depth) {
					if (depth > 24 || index >= tokens.length) throw Error();
					const token = tokens[index++];
					if (token === "{") {
						const content = row(depth + 1);
						if (tokens[index++] !== "}") throw Error();
						return content;
					}
					if (token === "\\frac") return h("mfrac",null,atom(depth+1),atom(depth+1));
					if (token === "\\sqrt") return h("msqrt",null,atom(depth+1));
					return h(/^[0-9]/.test(token) ? "mn" : /^[a-zA-Z]$/.test(token) ? "mi" : "mo",null,operators[token] || token);
				}
				function row(depth) {
					const nodes = [];
					while (index < tokens.length && tokens[index] !== "}") {
						let node=atom(depth);
						while (tokens[index] === "^" || tokens[index] === "_") {
							const mode=tokens[index++];
							node=h(mode==="^" ? "msup" : "msub",null,node,atom(depth+1));
						}
						nodes.push(node);
					}
					return h("mrow",null,...nodes);
				}
				const content=row(0);
				if(index!==tokens.length) throw Error();
				return h("math",{ "aria-label":expression },content);
			}
			const segments=homeworkMathDelimiters(text).split(/(\$[^$\n]+\$)/g);
			return h("span", {style:{whiteSpace:"pre-wrap"}}, ...segments.map(s=>{
				if(s.length<3 || !s.startsWith("$") || !s.endsWith("$")) return s;
				try{return parse(s.slice(1,-1));}catch{return s;}
			}));
		}

		function HomeworkFormulaEditor({ write }) {
			const [part,setPart]=useState("stem"), [kind,setKind]=useState("fraction"), [a,setA]=useState(""), [b,setB]=useState("");
			const expr = kind==="fraction" ? "\\frac{"+a+"}{"+b+"}" : kind==="root" ? "\\sqrt{"+a+"}" : "{"+a+"}"+(kind==="power"?"^":"_")+"{"+b+"}";
			const field=(label,node)=>h("label",{className:"edu-field"},label,node);
			return h("details",{className:"edu-field-wide"},h("summary",null,"公式编辑与预览"),
				h("div",{className:"edu-form edu-form-grid"},
					field("插入位置",h("select",{className:"edu-select",value:part,onChange:e=>setPart(e.target.value)},...Object.entries({stem:"题干",answer:"参考答案",explanation:"解析"}).map(([k,v])=>h("option",{key:k,value:k},v)))),
					field("公式结构",h("select",{className:"edu-select",value:kind,onChange:e=>setKind(e.target.value)},...Object.entries({fraction:"分式",power:"幂",lower:"下标",root:"平方根"}).map(([k,v])=>h("option",{key:k,value:k},v)))),
					field(kind==="fraction"?"分子":kind==="root"?"根号内":"底式",h("input",{className:"edu-input",value:a,maxLength:100,onChange:e=>setA(e.target.value)})),
					kind==="root"?null:field(kind==="fraction"?"分母":kind==="power"?"指数":"下标值",h("input",{className:"edu-input",value:b,maxLength:100,onChange:e=>setB(e.target.value)})),
					a && (kind==="root" || b) ? h(HomeworkMath,{text:"$"+expr+"$"}) : null,
					h("button",{type:"button",className:"edu-btn edu-btn-sm",disabled:!a || kind!=="root"&&!b,onClick:()=>write(part,"$"+expr+"$")},"插入公式")));
		}


		// Measure the actual rows at their final column width, including wrapped text and open answers.
		function useQuestionPages(section, count, anchor, draft, sets, source, search) {
			const listRef = React.useRef(null);
			const [starts, setStarts] = useState([0]);
			React.useLayoutEffect(() => {
				const list = listRef.current;
				if (!list || !count) return;
				const card = list.parentElement, scroll = card.closest(".hw-scroll");
				const side = section === "bank" ? card.nextElementSibling : null;
				let frame = 0;
				function measure() {
					const box = card.getBoundingClientRect(), listBox = list.getBoundingClientRect();
					const beside = side && side.getBoundingClientRect().left >= box.right - 2;
					const viewport = scroll.clientHeight - 16;
					const cardHeight = beside ? Math.min(viewport, side.offsetHeight) : viewport;
					if (section === "bank") card.style.setProperty("--hw-card-height", Math.max(cardHeight, listBox.top - box.top + 120) + "px");
					let footer = 0;
					for (let el = list.nextElementSibling; el; el = el.nextElementSibling)
						footer = Math.max(footer, el.getBoundingClientRect().bottom - listBox.bottom);
					const room = section === "bank" ? list.clientHeight : cardHeight - (listBox.top - box.top) - footer - parseFloat(getComputedStyle(card).paddingBottom);
					const gap = parseFloat(getComputedStyle(list).rowGap) || 0;
					const next = [0];
					let used = 0;
					list.classList.add("hw-measuring");
					try {
						Array.from(list.children).forEach((row, i) => {
							const height = row.offsetHeight;
							if (section === "bank") row.toggleAttribute("data-tall-question", height > room);
							if (used && used + gap + height > room) { next.push(i); used = 0; }
							used += (used ? gap : 0) + height;
						});
					} finally { list.classList.remove("hw-measuring"); }
					setStarts(old => old.length === next.length && old.every((n, i) => n === next[i]) ? old : next);
				}
				function schedule() { cancelAnimationFrame(frame); frame = requestAnimationFrame(measure); }
				measure();
				const observer = new ResizeObserver(schedule);
				observer.observe(scroll);
				observer.observe(list);
				if (side) observer.observe(side);
				if (list.previousElementSibling) observer.observe(list.previousElementSibling);
				list.addEventListener("toggle", schedule, true);
				document.fonts?.addEventListener("loadingdone", schedule);
				return () => {
					observer.disconnect(); cancelAnimationFrame(frame);
					list.removeEventListener("toggle", schedule, true);
					document.fonts?.removeEventListener("loadingdone", schedule);
				};
			}, [section, count, draft, sets, source, search]);
			const pages = starts.filter(i => i < count);
			const index = Math.max(0, pages.findLastIndex(i => i <= Math.min(anchor, count - 1)));
			return {listRef, pages, page:index + 1, first:pages[index] || 0, end:pages[index + 1] ?? count};
		}
		function HomeworkQuestionPages({ label, page, pages, onChange }) {
			if (!pages) return null;
			const numbers = [...new Set([1, page - 1, page, page + 1, pages])]
				.filter(n => n >= 1 && n <= pages).sort((a, b) => a - b);
			const button = (text, to, disabled) => h("button", { type:"button", className:"edu-btn edu-btn-sm",
				onClick:() => onChange(to), disabled }, text);
			return h("nav", { className:"hw-question-pages", "aria-label":label },
				h("span", {className:"edu-meta", "aria-live":"polite"}, "第 " + page + " / " + pages + " 页"),
				pages > 1 && button("上一页", page - 1, page === 1),
				pages > 1 && numbers.map((n, i) => h(React.Fragment, {key:n},
					i > 0 && n > numbers[i - 1] + 1 && h("span", {className:"hw-page-gap","aria-hidden":true}, "…"),
					h("button", {type:"button", className:"edu-btn edu-btn-sm" + (n === page ? " edu-btn-primary" : ""),
						"aria-current":n === page ? "page" : undefined, "aria-label":"第 " + n + " 页", onClick:() => onChange(n)}, n))),
				pages > 1 && button("下一页", page + 1, page === pages),
				pages > 1 && h("form", {onSubmit:e => {
					e.preventDefault();
					const form = e.currentTarget;
					onChange(form.elements.page.valueAsNumber);
					form.reset();
				}}, h("input", {className:"edu-input", type:"number", name:"page", inputMode:"numeric", min:1, max:pages, step:1, required:true, placeholder:"页码", "aria-label":"跳转页码"}),
					h("button", {className:"edu-btn edu-btn-sm", type:"submit"}, "跳转")));
		}

		function HomeworkAuthoring({ section, onNavigate, sets, exams, selectedId, onSelect, onPreview, onSaved }) {
			const [profile, retryProfile] = useApi("/edu/api/homework/profile");
			const [org, retryClasses] = useApi("/edu/api/org/classes");
			const [draft, setDraft] = useState([]);
			const [savedDraft,setSavedDraft] = useState(null);
			const savingDraft = React.useRef(false);
			const [classId, setClassId] = useState("");
			const [subject, setSubject] = useState("");
			const [scope, setScope] = useState("");
			const [sourceId, setSourceId] = useState("");
			const [search, setSearch] = useState("");
			const [historyAnchor, setHistoryAnchor] = useState(0);
			const [fullQuestion, setFullQuestion] = useState(null);
			const orderedList = React.useRef(null);
			const movedIndex = React.useRef(null);
			React.useLayoutEffect(() => {
				const list = orderedList.current, index = movedIndex.current;
				if (!list || index === null) return;
				movedIndex.current = null;
				const row = list.children[index];
				if (!row) return;
				const bounds = list.getBoundingClientRect(), item = row.getBoundingClientRect();
				if (item.top < bounds.top || item.bottom > bounds.bottom) list.scrollTop += item.top - bounds.top;
			}, [draft]);
			const [limit, setLimit] = useState(10);
			const newQuestion = { stem: "", answer: "", explanation: "", knowledge_point: "", type: "填空", difficulty: "medium", score: 1, tags: "", source: "" };
			const [entry, setEntry] = useState(newQuestion);
			const [who] = useApi("/edu/api/whoami");
			const account=who.data?.teacher?.account, school=who.data?.school?.code;
			const cacheKey=account && school ? "edu-homework-draft:"+JSON.stringify([school,account]) : "";
			const [restored,setRestored]=useState("");
			useEffect(()=>{
				if (!cacheKey) return;
				try {
					const saved=JSON.parse(sessionStorage.getItem(cacheKey) || "null");
					if(saved) {
						const questions=(Array.isArray(saved.questions)?saved.questions:[]).filter(q=>typeof q?.stem==="string" && typeof q.answer==="string").slice(0,60);
						setDraft(questions);
						setSavedDraft(saved.setId ? {id:saved.setId,questions,classId:saved.classId,subject:saved.subject,scope:saved.scope} : null);
						setClassId(saved.classId||""); setSubject(saved.subject||""); setScope(saved.scope||"");
						setEntry({...newQuestion,...saved.entry});
					} else if(restored && restored!==cacheKey) {
						setDraft([]); setSavedDraft(null); setScope(""); setClassId(""); setSubject(""); setEntry(newQuestion);
					}
				} catch { /* 存储不可用时仍可手工保存草稿。 */ }
				if (orderedList.current) orderedList.current.scrollTop = 0;
				setRestored(cacheKey);
			},[cacheKey]);
			useEffect(()=>{
				if(!cacheKey || restored!==cacheKey) return;
				try {
					if(draft.length || scope || entry.stem || entry.answer) sessionStorage.setItem(cacheKey,JSON.stringify({questions:draft,classId,subject,scope,entry,setId:savedDraft?.questions===draft && savedDraft.classId===classId && savedDraft.subject===subject && savedDraft.scope===scope.trim() ? savedDraft.id : ""}));
					else sessionStorage.removeItem(cacheKey);
				} catch { /* 浏览器配额不足时仍保留当前页面的编辑状态。 */ }
			},[cacheKey,restored,draft,classId,subject,scope,entry,savedDraft]);
			const [photo, setPhoto] = useState({});
			const manualForm = React.useRef(null);
			const [preview, setPreview] = useState(null);
			const [reading, setReading] = useState(false);
			const [importError, setImportError] = useState("");
			const [busy, setBusy] = useState(false);
			const [feedback, setFeedback] = useState("");
			const [saveError, setSaveError] = useState("");
			const [bank, reloadBank] = useApi("/edu/api/homework/bank");
			const [completed,reloadCompleted] = useApi("/edu/api/homework/bank/completed-sets",[section==="bank"]);
			const [recoverId,setRecoverId] = useState("");
			const [editing,setEditing] = useState(null);
			const [templates, reloadTemplates] = useApi("/edu/api/homework/templates");
			const [schoolItems, setSchoolItems] = useState(null);
			const [pool, setPool] = useState("private");
			const [gradeFilter, setGradeFilter] = useState("");
			const [bankFilters, setBankFilters] = useState({ knowledge_point: "", difficulty: "", type: "", term: "" });
			const [quotas, setQuotas] = useState({});
			const [templateTitle, setTemplateTitle] = useState("");
			const [templateVersion, setTemplateVersion] = useState("");
			const [templateNote,setTemplateNote] = useState("");

			const teacher = profile.data || {};
			const assignments = teacher.assignments || [];
			const subjectsFor = (name) => {
				const roles=assignments.filter(a=>a.class_name===name);
				if(roles.some(a=>a.role==="head_teacher")) return Array.from(new Set([...(teacher.subjects||[]),...SUBJECTS]));
				if(assignments.length) return roles.filter(a=>a.role==="subject_teacher").map(a=>a.subject);
				return (teacher.classes||[]).includes(name) ? teacher.subjects||[] : [];
			};
			const classes = ((org.data && org.data.items) || []).filter((c) => subjectsFor(c.name).length);
			const selectedClass = classes.find((c) => c.id === classId) || classes[0];
			const subjects = selectedClass ? subjectsFor(selectedClass.name) : [];
			const selectedSubject = subjects.includes(subject) ? subject : subjects[0];
			const history = [...(sets || []),...exams.filter(s=>s.status==="confirmed")].filter((set) => classes.some((c) => c.id === set.class_id && subjectsFor(c.name).includes(set.subject)));
			const keyOf = (q) => JSON.stringify([q.stem.trim(), q.answer.trim()]);
			const selectedKeys = new Set(draft.map(keyOf));
			const seen = new Set();
			const results = [];
			const term = search.trim().toLowerCase();
			for (const set of history) {
				if (sourceId && set.id !== sourceId) continue;
				for (const q of set.questions || []) {
					if (!q.stem || !q.answer) continue;
					if (term && ![q.stem, q.knowledge_point, q.type, set.subject, set.scope].join(" ").toLowerCase().includes(term)) continue;
					const key = keyOf(q);
					if (!seen.has(key)) {
						seen.add(key);
						results.push({ q, key, origin: [set.subject, set.scope].filter(Boolean).join(" · ") });
					}
				}
			}
			const layout = useQuestionPages(section, section === "bank" ? results.length : 0, historyAnchor, draft, sets, sourceId, search);
			const canSave = !busy && !profile.error && !org.error && selectedClass && selectedSubject && scope.trim() && draft.length > 0;
			function add(q) {
				if (busy || draft.length >= 60) return false;
				if (selectedKeys.has(keyOf(q))) {
					setFeedback("这道题已在本次组卷中");
					return false;
				}
				setDraft((prev) => prev.concat(q));
				setFeedback("已加入本次组卷");
				setSaveError("");
				return true;
			}
			function move(from, to) {
				if (busy || from === to || from < 0 || from >= draft.length || to < 0 || to >= draft.length) return;
				setDraft((prev) => {
					const next = prev.slice();
					next.splice(to, 0, next.splice(from, 1)[0]);
					return next;
				});
				movedIndex.current = to;
			}
			const matchingDraft = savedDraft?.questions===draft && savedDraft.classId===selectedClass?.id && savedDraft.subject===selectedSubject && savedDraft.scope===scope.trim();
			async function save(open) {
				if (!canSave || savingDraft.current) return;
				savingDraft.current=true; setBusy(true);
				setFeedback("");
				setSaveError("");
				try {
					const saved = matchingDraft ? {id:savedDraft.id} : await api("POST", "/edu/api/homework/sets", {
						document_kind:"exam",class_id: selectedClass.id, subject: selectedSubject, scope: scope.trim(), questions: draft
					});
					setClassId(selectedClass.id);setSubject(selectedSubject);
					setSavedDraft({id:saved.id,questions:draft,classId:selectedClass.id,subject:selectedSubject,scope:scope.trim()});
					setFeedback((open?"预览试卷":"已保存试卷草稿")+"《"+scope.trim()+"》，共 "+draft.length+" 题");
					onSaved(saved,open);
				} catch (error) {
					setSaveError(error.message);
				} finally {
					savingDraft.current=false;setBusy(false);
				}
			}
			const field = (label, control, wide) => h("label", { className: "edu-field" + (wide ? " edu-field-wide" : "") }, h("span", null, label), React.cloneElement(control,{"aria-label":label}));
			const select = (value, onChange, items) => h("select", { className: "edu-select", value: value || "", disabled: busy, onChange: (e) => onChange(e.target.value) },
				items.map(([id, name]) => h("option", { key: id, value: id }, name)));
			const updateEntry = (name, value) => setEntry((prev) => ({ ...prev, [name]: value }));
			const textField = (label, name, max, rows) => field(label, h(rows ? "textarea" : "input", {
				className: rows ? "edu-textarea" : "edu-input", value: entry[name], maxLength: max, rows, disabled: busy,
				required: name === "stem" || name === "answer", onChange: (e) => updateEntry(name, e.target.value)
			}), !!rows);
			const identityError = profile.error || org.error;
			const identityStatus = identityError
				? h("div", { className: "edu-row" }, h(ErrorLine, { error: identityError }), h("button", { className: "edu-btn edu-btn-sm", onClick: () => { retryProfile(); retryClasses(); } }, "重新读取"))
				: profile.loading || org.loading ? h("p", { className: "edu-meta" }, "正在读取任教班级…")
				: !classes.length ? h("p", { className: "edu-meta" }, "当前账号没有可用于组卷的任教学科和班级。") : null;
			const notice = feedback ? h("p", { className: "edu-meta", role: "status" }, feedback) : null;
			const cap = draft.length >= 60;
			const btn = (label, onClick, disabled) => h("button", { type: "button", className: "edu-btn edu-btn-sm", onClick, disabled: busy || disabled }, label);
			const choices = (values) => values.map((v) => [v, v]);
			const entryQuestion = () => ({ ...entry, kind: ["选择","选择题","单选","单选题","多选","多选题","填空","填空题","判断","判断题","客观题"].includes(entry.type) ? "objective" : "subjective" });
			const marks = (value, onChange) => h("input", { type: "number", className: "edu-input", min: 0.001, max: 10000, step: "0.001", value, disabled: busy, onChange: e => onChange(e.target.value) });
			const difficulties = {easy:"易", medium:"中", hard:"难", mixed:"混合"};
			const bankList = [...(bank.data?.items || []), ...(schoolItems || [])];
			const poolItems = bankList.filter(q => (pool === "all" || q.pool === pool) && q.subject === selectedSubject);
			const bankResults = poolItems.filter(q => (!gradeFilter || q.grade === gradeFilter)
				&& ["knowledge_point", "difficulty", "type"].every(k => !bankFilters[k] || q[k] === bankFilters[k])
				&& [q.stem, q.answer, q.source, ...(q.tags || [])].join(" ").toLowerCase().includes(bankFilters.term.trim().toLowerCase()));
			const groupKey = q => JSON.stringify([q.pool, q.grade, q.knowledge_point, q.difficulty, q.type]);
			const groups = new Map();
			for (const q of bankResults) {
				const k = groupKey(q);
				if (!groups.has(k)) groups.set(k, []);
				groups.get(k).push(q);
			}
			const groupName = q => [q.pool === "school" ? "校级" : "个人", q.grade, q.knowledge_point, difficulties[q.difficulty], q.type].filter(Boolean).join(" · ");
			const input = (label, value, change) => field(label, h("input", {className:"edu-input", value, maxLength:120, onChange:e => change(e.target.value)}));
			async function bankAction(action) {
				setBusy(true); setFeedback(""); setSaveError("");
				try { await action(); } catch (e) { setSaveError(e.message); } finally { setBusy(false); }
			}
			async function changePool(value) {
				setPool(value); setQuotas({});
				if (value !== "private") await bankAction(async () => {
					setSchoolItems(null);
					const data = await api("GET", "/edu/api/homework/bank?pool=school");
					setSchoolItems(data.items);
				});
			}
			function putInBank(questions, target, previous=null) {
				if (!questions.length) return;
				bankAction(async () => {
					const data = await api("POST", "/edu/api/homework/bank", {subject:selectedSubject, grade:gradeFilter || selectedClass?.grade || "", pool:target, questions, previous});
					if (target === "school") setSchoolItems((await api("GET","/edu/api/homework/bank?pool=school")).items); else reloadBank();
					if (previous) { setEditing(null); setEntry(newQuestion); }
					setFeedback("已保存 " + data.saved + " 题至" + (target === "school" ? "校级共享题库" : "个人题库"));
				});
			}
			function insertQuota() {
				const added = [], used = new Set(selectedKeys);
				for (const [k, questions] of groups) {
					const n = Number(quotas[k] || 0);
					if (!Number.isInteger(n) || n < 0) { setSaveError("各组题数须为非负整数"); return; }
					const available = questions.filter(q => !used.has(keyOf(q)));
					for (let i=0; i<n; i++) {
						if (!available.length || draft.length + added.length >= 60) { setSaveError("可选题数不足，或整卷超过 60 题。请调整配比"); return; }
						const q = available.splice(Math.floor(Math.random()*available.length),1)[0];
						added.push(q); used.add(keyOf(q));
						for (let j=available.length-1;j>=0;j--) if (keyOf(available[j])===keyOf(q)) available.splice(j,1);
					}
				}
				if (!added.length) { setSaveError("请填写每组需要的题数"); return; }
				setDraft(prev => prev.concat(added)); setSaveError(""); setFeedback("已按配比加入 " + added.length + " 题");
			}
			function swapQuestion(q, index) {
				const options = bankList.filter(row => groupKey(row) === groupKey(q) && row.subject === q.subject && !selectedKeys.has(keyOf(row)));
				if (!options.length) { setSaveError("当前同组没有可替换的其他题"); return; }
				const replacement = options[Math.floor(Math.random()*options.length)];
				setDraft(prev => prev.map((old,i) => i===index ? {...replacement, score:old.score ?? 1} : old));
				setSaveError(""); setFeedback("已换题，保留本题分值");
			}
			const versions = templates.data?.items || [];
			const subjectVersions=versions.filter(t=>t.subject===selectedSubject);
			const chosenVersion = subjectVersions.find(t => JSON.stringify([t.title,t.version]) === templateVersion);
			function saveVersion() {
				bankAction(async () => {
					const title = templateTitle.trim();
					const latest = versions.find(t => t.title === title);
					const result = await api("POST","/edu/api/homework/templates", {title, subject:selectedSubject, questions:draft, expected_version:latest?.version || 0});
					reloadTemplates();
					setTemplateVersion(JSON.stringify([title,result.version]));
					setTemplateNote("已保存模板《" + title + "》第 " + result.version + " 版");
				});
			}

			async function readTable(file) {
				if (!file || reading) return;
				setImportError("");
				if (!/\.(xlsx|docx)$/i.test(file.name) || file.size > 3 * 1024 * 1024) {
					setImportError("请选择 3 MB 以内的 .docx 或 .xlsx 文件");
					return;
				}
				setReading(true);
				try {
					const data = await homeworkUploadTable(file);
					setPreview({ name: file.name, questions: data.questions.map((q) => ({ ...q, checked: true })) });
				} catch (error) {
					setImportError(error.message);
				} finally {
					setReading(false);
				}
			}
			function editPreview(index, fieldName, value) {
				setPreview((prev) => ({ ...prev, questions: prev.questions.map((q, i) => i === index ? { ...q, [fieldName]: value } : q) }));
				setImportError("");
			}
			function importSelected() {
				const unique = new Set(selectedKeys);
				const addList = [];
				let repeats = 0;
				for (const { checked, ...q } of preview.questions) {
					if (!checked) continue;
					if (!q.stem.trim() || !q.answer.trim()) { setImportError("勾选的每道题都需要题干和答案"); return; }
					const key = keyOf(q);
					if (unique.has(key)) repeats++;
					else { unique.add(key); addList.push({ ...q, stem: q.stem.trim(), answer: q.answer.trim() }); }
				}
				if (unique.size > 60) { setImportError("合并后超过 60 题，请减少勾选数量"); return; }
				setDraft((current) => current.concat(addList));
				setImportError("");
				setSaveError("");
				setFeedback("已加入 " + addList.length + " 题" + (repeats ? "，跳过 " + repeats + " 道重复题" : ""));
				setPreview(null);
			}

			if (section === "bank") return h("div", { className: "edu-homework-layout hw-bank-layout" },
				h("section", {className:"edu-card",style:{gridColumn:"1 / -1"}}, h("h3",null,"题库选题"),
					h("div",{className:"edu-form edu-form-grid"},
						field("题库范围",select(pool,changePool,[["private","个人题库"],["school","校级共享题库"],["all","个人与校级"]])),
						field("题库学科",select(selectedSubject,setSubject,choices(subjects))),
						input("年级",gradeFilter,setGradeFilter),
						input("题库关键词",bankFilters.term,v=>setBankFilters(prev=>({...prev,term:v}))),
						...[["知识点","knowledge_point"],["题库难度","difficulty"],["题库题型","type"]].map(([label,k]) => field(label,select(bankFilters[k],
							v=>setBankFilters(prev=>({...prev,[k]:v})),[["","全部"],...Array.from(new Set(poolItems.map(q=>q[k]).filter(Boolean)),v=>[v,k==="difficulty" ? difficulties[v] || v : v])])))),
					h(ErrorLine,{error:bank.error || saveError}), notice,
					h("ul",{className:"edu-list"},bankResults.slice(0,limit).map((q,i)=>h("li",{key:i,className:"edu-item"},
						h("span",{style:{flex:1}},h(HomeworkMath,{text:q.stem})," · "+(q.score ?? 1)+" 分"),
						q.editable ? btn("编辑题目",()=>{
							setEditing(q); setEntry({...newQuestion,...q,tags:(q.tags || []).join("、")});
							setGradeFilter(q.grade);manualForm.current?.scrollIntoView({block:"center"});manualForm.current?.querySelector("textarea")?.focus();
						}) : null, btn("选入试卷",()=>add(q),selectedKeys.has(keyOf(q)) || cap)))),
					bankResults.length>limit ? btn("更多题库题目",()=>setLimit(limit+20)) : null,
					groups.size ? h("details",null,h("summary",null,"按配比抽题"),h("div",{className:"edu-form edu-form-grid"},
						Array.from(groups,([k,qs])=>field(groupName(qs[0])+"（共 "+qs.length+" 题）",h("input",{className:"edu-input",type:"number",min:0,max:qs.length,value:quotas[k]||"",placeholder:"0",onChange:e=>setQuotas(prev=>({...prev,[k]:e.target.value}))})))),
						btn("按配比加入试卷",insertQuota,cap)) : h(Empty,{text:"当前筛选下尚无题目"})),
				h("div", {className:"hw-bank-row"},
				h("section", { className: "edu-card hw-history-card" }, h("h3", null, "历史套题取题"),
					h("div",{className:"edu-form edu-form-grid"},
						field("已批改试卷",select(recoverId,setRecoverId,[["","选择已完成复核的试卷"],...(completed.data?.items || []).map(s=>[s.id,[s.subject,s.class_name,s.scope].join(" · ")])])),
						btn("整卷回收至个人题库",()=>bankAction(async()=>{
							const data=await api("POST","/edu/api/homework/bank/completed-sets/"+encodeURIComponent(recoverId),{});
							reloadBank();setFeedback("整卷已回收 "+data.saved+" 题");
						}),!recoverId)),completed.error ? btn("重新读取已批改试卷",reloadCompleted):null,
					h("div", { className: "edu-form edu-form-grid" },
						field("来源套题", select(sourceId, (id) => { setSourceId(id); setHistoryAnchor(0); }, [["", "全部已载入的任教套题"], ...history.map((s) => [s.id, s.subject + " · " + (s.scope || "未命名")])])),
						field("搜索题目", h("input", { className: "edu-input", value: search, placeholder: "题干、学科、题型或知识点", onChange: (e) => { setSearch(e.target.value); setHistoryAnchor(0); } }))),
					identityStatus,
					!identityStatus && !results.length ? h(Empty, { text: search || sourceId ? "没有符合条件的题目" : "暂无可回收的历史题目，可以先手动录题" }) : null,
					!identityStatus && h(HomeworkQuestionPages, {label:"历史题目分页", page:layout.page, pages:layout.pages.length, onChange:n => setHistoryAnchor(layout.pages[n - 1])}),
					h("ul", { className:"edu-list hw-question-list", ref:layout.listRef }, results.map(({ q, key, origin }, i) => h("li", {
						key, className:"edu-item", "data-off-page":i < layout.first || i >= layout.end ? "" : undefined },
						h("div", { style: { flex: 1, minWidth: 0, overflowWrap: "anywhere" } },
							h("div", { style: { whiteSpace: "pre-wrap" } }, q.stem),
							h("div", { className: "edu-meta" }, [origin, q.type, q.knowledge_point].filter(Boolean).join(" · ")),
							h("details", {onToggle:e => { if(e.currentTarget.open) setHistoryAnchor(i); }}, h("summary", { className: "edu-meta" }, "答案与解析"),
								h("div", { style: { whiteSpace: "pre-wrap" } }, q.answer), q.explanation ? h("p", null, q.explanation) : null)),
						h("div", {className:"edu-row"},
							btn(selectedKeys.has(key) ? "已选" : "加入组卷", () => add(q), selectedKeys.has(key) || cap),
							h("button", {type:"button",className:"edu-btn edu-btn-sm hw-full-question",onClick:e => { setFullQuestion(q); e.currentTarget.closest("section").querySelector("dialog").showModal(); }}, "查看完整题目"))))),
					h("dialog", {className:"edu-card", "aria-label":"完整题目", style:{maxWidth:"min(720px,90vw)",maxHeight:"80vh",overflow:"auto"}},
						fullQuestion && h("div", {style:{whiteSpace:"pre-wrap",overflowWrap:"anywhere"}},
							h(HomeworkMath,{text:fullQuestion.stem}), h("p",null,"参考答案：",h(HomeworkMath,{text:fullQuestion.answer})),
							fullQuestion.explanation && h("p",null,h(HomeworkMath,{text:fullQuestion.explanation}))),
						h("button",{type:"button",className:"edu-btn edu-btn-sm",onClick:e => e.currentTarget.closest("dialog").close()},"关闭"))),
				h("section", { className: "edu-card" }, h("h3", null, editing ? "编辑题目" : "手动录题"),
					h("form", { ref: manualForm, className: "edu-form edu-form-grid", onSubmit: (e) => {
						e.preventDefault();
						if (editing) { putInBank([entryQuestion()],editing.pool,editing); return; }
						if (entry.stem.trim() && entry.answer.trim() && add(entryQuestion())) setEntry(newQuestion);
					} },
						textField("题干", "stem", 2000, 3), textField("参考答案", "answer", 1000, 2),
						field("题型", select(entry.type, (v) => updateEntry("type", v), choices(Array.from(new Set(["选择", "填空", "判断", "解答", "作文", entry.type]))))),
						field("难度", select(entry.difficulty, (v) => updateEntry("difficulty", v), [["easy", "易"], ["medium", "中"], ["hard", "难"]])),
						textField("知识点", "knowledge_point", 120), textField("解析", "explanation", 1000, 2),
						field("单题分值", marks(entry.score, v => updateEntry("score",v))),
						textField("标签", "tags", 240), textField("来源", "source", 300),
						h(HomeworkFormulaEditor,{write:(part,expr)=>{
							const value=(entry[part]||"")+expr;
							if(value.length>(part==="stem"?2000:1000)){setSaveError("加入公式后超出字段长度");return;}
							updateEntry(part,value);
						}}),
						...["stem","answer","explanation"].filter(k=>entry[k]?.includes("$")).map(k=>h("div",{key:k,className:"edu-field-wide"},h(HomeworkMath,{text:entry[k]}))),
						h("div", { className: "edu-generate-cell" },
							editing ? btn("取消编辑",()=>{setEditing(null);setEntry(newQuestion);}) : btn("存入个人题库",()=>putInBank([entryQuestion()],"private"),!selectedSubject || !entry.stem.trim() || !entry.answer.trim()),
							editing ? null : btn("共享至校级题库",()=>putInBank([entryQuestion()],"school"),!selectedSubject || !entry.stem.trim() || !entry.answer.trim()),
							h("button", { type: "submit", className: "edu-btn edu-btn-primary", disabled: busy || (!editing && cap) || !entry.stem.trim() || !entry.answer.trim() }, editing ? "保存题目修改" : "加入本次组卷"),
							btn("去组卷（" + draft.length + "）", () => onNavigate("compose")))),
					cap ? h("p", { className: "edu-meta" }, "单份套题最多 60 题") : null, notice)),
				h("section", { className: "edu-card", style: { gridColumn: "1 / -1" } }, h("h3", null, "Word / Excel 批量取题"),
					h("p", { className: "edu-meta" }, "首行必填题干和答案，可附题型、难度（易、中、难）、知识点、解析、分值、标签、来源。读取 Word 首表或 Excel 首张工作表，最多 60 题、3 MB。"),
					h("label", { className: "edu-field" }, h("span", null, reading ? "正在解析文件…" : "选择 .docx 或 .xlsx 模板文件"),
						h("input", { type: "file", accept: ".docx,.xlsx", disabled: busy || reading, onChange: (e) => {
							const file = e.target.files[0]; e.target.value = ""; readTable(file);
						} })),
					h(ErrorLine, { error: importError }),
					preview ? h("div", { className: "edu-meeting-section" },
						h("h4", null, preview.name + " · " + preview.questions.length + " 题"),
						h("p", { className: "edu-meta" }, "展开题目校对题干和答案，勾选需要加入组卷的题。"),
						h("ul", { className: "edu-list" }, preview.questions.map((q, i) => h("li", { key: i, className: "edu-item" },
							h("input", { type: "checkbox", "aria-label": "选择第 " + (i + 1) + " 题", checked: q.checked, onChange: (e) => editPreview(i, "checked", e.target.checked) }),
							h("details", { style: { flex: 1, minWidth: 0, overflowWrap: "anywhere" } },
								h("summary", null, (i + 1) + ". " + q.stem),
								h("div", { className: "edu-form edu-form-grid" },
									field("校对题干", h("textarea", { className: "edu-textarea", value: q.stem, maxLength: 2000, onChange: (e) => editPreview(i, "stem", e.target.value) }), true),
									field("校对答案", h("textarea", { className: "edu-textarea", value: q.answer, maxLength: 1000, onChange: (e) => editPreview(i, "answer", e.target.value) }), true),
									field("批改方式", select(q.kind, (v) => editPreview(i, "kind", v), [["objective", "客观题"], ["subjective", "主观题"]]))),
								h("div", { className: "edu-meta" }, [q.type, {easy:"易", medium:"中", hard:"难"}[q.difficulty], q.knowledge_point, q.explanation].filter(Boolean).join(" · ")))))),
						h("div", { className: "edu-row" },
							btn("勾选题存入个人库",()=>putInBank(preview.questions.filter(q=>q.checked),"private"),!selectedSubject || !preview.questions.some(q=>q.checked)),
							btn("勾选题共享至校级库",()=>putInBank(preview.questions.filter(q=>q.checked),"school"),!selectedSubject || !preview.questions.some(q=>q.checked)),
							btn("将勾选题加入组卷", importSelected, reading || !preview.questions.some((q) => q.checked)),
							btn("取消本次导入", () => { setPreview(null); setImportError(""); }, reading))) : null),
				h(HomeworkPhotoIntake, { photo, setPhoto, disabled: busy, replaceEntry: !!(entry.stem || entry.answer), onUse: (text) => {
					setEntry((current) => ({ ...current, stem: text, answer: "" }));
					setFeedback("题干已填入，请核对后填写参考答案");
					manualForm.current?.querySelector("textarea")?.focus();
				} }));

			if (section !== "compose") return null;
			const types = new Map();
			const points = new Map();
			let untagged = 0;
			for (const q of draft) {
				const type = q.type || "练习";
				types.set(type, (types.get(type) || 0) + 1);
				const point = (q.knowledge_point || "").trim();
				if (point) points.set(point, (points.get(point) || 0) + 1);
				else untagged++;
			}
			return h("div", { className: "edu-homework-layout hw-exam-layout" },
				h("section", { className: "edu-card hw-exam-questions" }, h("h3", null, "试题顺序 · " + draft.length + " 题"),
					h("div",{className:"edu-row"},btn("继续取题", () => onNavigate("bank")),btn("本卷题目存入个人库",()=>putInBank(draft,"private"),!draft.length || !selectedSubject)),
					draft.length ? h("ol", { className:"edu-list hw-bounded-list",ref:orderedList,tabIndex:0,"aria-label":"本卷题目顺序"}, draft.map((q, i) => {
						return h("li", {
							key: keyOf(q), className: "edu-item", draggable: !busy,
							onDragStart: (e) => e.dataTransfer.setData("application/x-edu-question-index", String(i)),
							onDragOver: (e) => { if (!busy && e.dataTransfer.types.includes("application/x-edu-question-index")) e.preventDefault(); },
							onDrop: (e) => {
								const index = e.dataTransfer.getData("application/x-edu-question-index");
								if (/^\d+$/.test(index)) { e.preventDefault(); move(Number(index), i); }
							}
						}, h("div", { style: { flex: 1, minWidth: 0, whiteSpace: "pre-wrap", overflowWrap: "anywhere" } }, (i + 1) + ". ",h(HomeworkMath,{text:q.stem}),
							h("div", { className: "edu-meta" }, "答案：",h(HomeworkMath,{text:q.answer}))),
						h("div", { className: "edu-row" }, btn("上移", () => move(i, i - 1), i === 0), btn("下移", () => move(i, i + 1), i + 1 === draft.length),
							field("第 " + (i + 1) + " 题移至题号", h("select", {className:"edu-select", value:i + 1, disabled:busy || draft.length < 2,
								onChange:e => move(i, Number(e.target.value) - 1)},
								Array.from({length:draft.length}, (_, n) => h("option", {key:n + 1, value:n + 1}, n + 1)))),
							field("第 "+(i+1)+" 题分值",marks(q.score ?? 1,v=>setDraft(prev=>prev.map((item,n)=>n===i ? {...item,score:v} : item)))),
							q.pool ? btn("同组换题",()=>swapQuestion(q,i)) : null,
							btn("移除", () => {
								setDraft(prev => prev.filter((_, n) => n !== i));
							})));
					})) : null),
				h("section", { className: "edu-card hw-exam-overview" }, h("h3", null, "组卷概览"),
					h("div", { "aria-live": "polite" },
						h("div", null, "已选 " + draft.length + " 题 · 满分 "+ Number(draft.reduce((sum,q)=>sum+Number(q.score ?? 1),0).toFixed(3))+" · 覆盖 " + points.size + " 个考点"),
						h("p", { className: "edu-meta" }, "题型分布　" + (Array.from(types, ([name, count]) => name + " " + count + " 题").join("、") || "尚未选题")),
						h("p", { className: "edu-meta", style: { overflowWrap: "anywhere" } }, "考点覆盖　" + (Array.from(points, ([name, count]) => name + "（" + count + " 题）").join("、") || "暂无已标注考点")
							+ (untagged ? " · " + untagged + " 题未标注" : ""))),
					h("h3", { className: "edu-meeting-section" }, "生成试卷"),
					h("div", { className: "edu-form edu-form-grid hw-exam-fields" },
						field("班级", select(selectedClass && selectedClass.id, setClassId, classes.map((c) => [c.id, c.name]))),
						field("学科", select(selectedSubject, setSubject, choices(subjects))),
						field("套题范围", h("input", { className: "edu-input", placeholder: "如：分数的加减法", maxLength: 500, disabled: busy, value: scope, onChange: (e) => setScope(e.target.value) }), true),
						!draft.length && field("载入已有草稿",select("",id=>{
							const paper=exams.find(s=>s.id===id);
							if(!paper) return;
							setClassId(paper.class_id);setSubject(paper.subject);setScope(paper.scope);setDraft(paper.questions);
							setSavedDraft({id:paper.id,questions:paper.questions,classId:paper.class_id,subject:paper.subject,scope:paper.scope.trim()});
							setSaveError("");setFeedback("已载入试卷草稿《"+paper.scope+"》");
						},[["","选择已保存的试卷草稿"],...exams.filter(s=>s.status==="draft" && s.class_id===selectedClass?.id && s.subject===selectedSubject && s.questions?.length).map(s=>[s.id,s.scope+" · "+s.questions.length+" 题"])]),true),
						h("div",{className:"edu-row edu-field-wide"},
							h("button",{type:"button",className:"edu-btn edu-btn-primary",disabled:!canSave,onClick:()=>save(true)},"生成试卷"),
							btn("保存为草稿",()=>save(false),!canSave || (matchingDraft && exams.some(s=>s.id===savedDraft.id && s.status==="confirmed"))),
							matchingDraft && btn("新建试卷",()=>{setDraft([]);setSavedDraft(null);setScope("");setFeedback("");setTemplateNote("");setTemplateTitle("");setTemplateVersion("");}))),
					identityStatus,h(ErrorLine,{error:saveError}),notice,
					h("section",{className:"edu-meeting-section edu-lesson hw-exam-library"},h("h3",null,"我的试卷"),
						[["draft","历史草稿"],["ready","待发放试卷"],["history","历史试卷"]].map(([key,label])=>h(PaperLibraryRow,{key,label,papers:exams.filter(s=>paperStage(s)===key),
							selectedId,onSelect,onPreview:(id,dispatch)=>onPreview({id,dispatch}),action:key==="ready"?"发送试卷":key==="history"?"查看发放记录":null}))),
					h("details",{className:"edu-meeting-section"},h("summary",null,"试卷模板"),
					h("p",{className:"edu-meta"},"模板用于下次复用当前试卷的题目、题序和分值。"),
					h("div",{className:"edu-form edu-form-grid"},input("模板名称",templateTitle,setTemplateTitle),
						btn("保存模板版本",saveVersion,!templateTitle.trim() || !draft.length || !selectedSubject),
						field("历史模板版本",select(templateVersion,setTemplateVersion,[["",templates.loading?"正在读取模板…":templates.error?"读取失败":subjectVersions.length?"请选择":"本科目尚无已保存模板"],...subjectVersions.map(t=>[JSON.stringify([t.title,t.version]),t.title+" · 第 "+t.version+" 版"])])),
						btn("载入此版并替换当前组卷",()=>{ if(!chosenVersion)return; setDraft(chosenVersion.questions);if (orderedList.current) orderedList.current.scrollTop = 0;setTemplateTitle(chosenVersion.title);setTemplateNote("已载入模板《"+chosenVersion.title+"》第 "+chosenVersion.version+" 版"); },!chosenVersion)),
					h(ErrorLine,{error:templates.error}),templateNote && h("p",{className:"edu-meta",role:"status"},templateNote))));
		}

		const intakeIconPaths={
			camera:"M3 7.5h4l1.6-3h6.8l1.6 3h4a1 1 0 0 1 1 1v10a1.5 1.5 0 0 1-1.5 1.5h-17A1.5 1.5 0 0 1 2 18.5v-10a1 1 0 0 1 1-1z M16 13a4 4 0 1 1-8 0 4 4 0 0 1 8 0z",
			printer:"M6 8V3h12v5 M6 17H4a2 2 0 0 1-2-2v-4a3 3 0 0 1 3-3h14a3 3 0 0 1 3 3v4a2 2 0 0 1-2 2h-2 M6 14h12v7H6z M17 11h2",
			scan:"M3 8V5a2 2 0 0 1 2-2h3 M16 3h3a2 2 0 0 1 2 2v3 M21 16v3a2 2 0 0 1-2 2h-3 M8 21H5a2 2 0 0 1-2-2v-3 M7 7h3v3H7z M14 7h3v3h-3z M7 14h3v3H7z M14 14v3h3 M17 14h.1"
		};
		function StudioIntakeChoices({onUpload,onTicket,disabled=false}) {
			const picker=React.useRef(null),[kind,setKind]=useState("files");
			const chooseFile=(source)=>{setKind(source);const el=picker.current;el.accept=source==="scanner"?".pdf,application/pdf":"image/jpeg,image/png";el.click();};
			return h("section",{className:"edu-card hw-panel"},h("h3",null,"收取答卷"),
				h("input",{hidden:true,type:"file",ref:picker,multiple:true,"aria-label":"选择答卷文件",onChange:e=>{
					const files=Array.from(e.target.files);e.target.value="";if(files.length)onUpload(files,kind);}}),
				h("div",{className:"hw-intakes"},[["files","camera","教师拍照上传","上传学生纸质答卷的 JPG、PNG 照片。","选择照片"],
					["scanner","printer","扫描仪 PDF","上传机器扫描的 PDF，按页识别。","选择 PDF"],
					["ticket","scan","学生扫码上传","学生扫码确认身份，拍照交卷。","获取二维码"]].map(([key,icon,title,detail,action])=>
					h("div",{key,className:"hw-intake"},h("span",{className:"hw-symbol"},
						h("svg",{width:20,height:20,viewBox:"0 0 24 24",fill:"none",stroke:"currentColor",strokeWidth:1.65,strokeLinecap:"round",strokeLinejoin:"round","aria-hidden":true},h("path",{d:intakeIconPaths[icon]}))),
						h("strong",null,title),h("p",{className:"hw-small"},detail),
						h("button",{type:"button",className:"edu-btn edu-btn-sm",disabled:disabled||!onUpload,onClick:()=>key==="ticket"?onTicket():chooseFile(key)},action)))));
		}

		function StudioTicket({ticket,paper,onClose}) {
			const [message,setMessage]=useState("");
			return h("div",{className:"hw-ticket edu-lesson"},h("h4",null,"学生提交二维码"),
				h("img",{src:ticket.qr,alt:"学生提交二维码",width:164,height:164}),
				h("div",{className:"edu-row"},h("a",{href:ticket.url,target:"_blank",rel:"noreferrer"},"打开提交入口"),
					h("button",{className:"edu-btn edu-btn-sm",onClick:async()=>{try{const r=await saveFileToDisk({name:(paper.scope||"作业").replace(/[\\/:*?"<>|]/g,"_")+"-交卷码.png",mediaType:"image/png",read:async()=>new Blob([Uint8Array.from(atob(ticket.qr.split(",")[1]),c=>c.charCodeAt(0))],{type:"image/png"})});
						setMessage(r?.status==="cancelled"?"已取消保存":"已提交图片下载。");}catch(e){setMessage(e.message);}}},"保存二维码图片"),
					h("button",{className:"edu-btn edu-btn-sm",onClick:onClose},"收起")),message&&h("p",{role:"status"},message));
		}
		function HomeworkReceiptQueue({ target, onChanged, onPages }) {
			const path = "/edu/api/homework/sets/" + encodeURIComponent(target.id) + "/receipts";
			const [data, setData] = useState({ items: [], students: [] });
			const [selection, setSelection] = useState([]);
			const [student, setStudent] = useState("");
			const [answers, setAnswers] = useState({});
			const [error, setError] = useState("");
			const [message, setMessage] = useState("");
			const [busy, setBusy] = useState(false);
			const [ticket,setTicket]=useState(null),[showTicket,setShowTicket]=useState(false);
			const [cut,setCut] = useState(50);
			const lock = React.useRef(false);
			const active = React.useRef(true);
			const startedPages=React.useRef(new Set()), attemptedAccept=React.useRef(new Set());
			const [readFailures,setReadFailures]=useState([]);
			const items = data.items;
			const waiting = items.filter((r) => r.status !== "submitted");
			const chosen = waiting.filter((r) => selection.includes(r.id));
			const reload = async () => {
				const fresh = await api("GET", path);
				if (active.current) {setData(fresh);onPages(fresh.items);}
				return fresh;
			};
			useEffect(() => {
				active.current = true;
				setData({ items: [], students: [] }); setSelection([]); setAnswers({}); setStudent("");
				reload().catch((e) => { if (active.current) setError(e.message); });
				return () => { active.current = false; };
			}, [path]);
			const reading = items.some((r) => r.status === "reading");
			useEffect(() => {
				const timer = setInterval(() => {
					if (!document.hidden && !lock.current) reload().catch((e) => { if (active.current) setError(e.message); });
				}, reading ? 2000 : 6000);
				return () => clearInterval(timer);
			}, [reading,path]);
			const run = async (fn) => {
				if (lock.current) return;
				lock.current = true; setBusy(true); setError(""); setMessage("");
				try { await fn(); }
				catch (e) { if (active.current) setError(e.message); }
				finally {
					try { if (active.current) await reload(); } catch (e) { if (active.current) setError(e.message); }
					lock.current = false; if (active.current) setBusy(false);
				}
			};
			const read = async (ids) => {
				for (let i=0; i<ids.length; i+=100) await api("POST",path+"/read",{ids:ids.slice(i,i+100)});
			};
			const upload = async (files, source) => {
				const allowed=source==="scanner"?/\.pdf$/i:/\.(jpe?g|png)$/i;
				if(!files.every(f=>allowed.test(f.name)))throw Error(source==="scanner"?"请选择 PDF 文件。":"请选择 JPG 或 PNG 照片。");
				let count=0, repeated=0;
				for (const file of files) {
					if (!active.current) break;
					const id = await homeworkUploadFile(file);
					const received = await api("POST",path,{ upload_id:id, channel:source });
					count += received.items.filter((r) => !r.duplicate).length;
					repeated += received.items.filter((r) => r.duplicate).length;
				}
				if (active.current) setMessage("已接收 "+count+" 页，跳过 "+repeated+" 页重复文件。");
			};
			useEffect(() => {
				const ids=items.filter(r=>r.status==="queued"&&!startedPages.current.has(r.id)).map(r=>r.id);
				if(!ids.length)return;
				ids.forEach(id=>startedPages.current.add(id));
				read(ids).then(reload).catch(e=>{if(active.current){setReadFailures(prev=>[...prev,...ids]);setError(e.message);}});
			},[items,path]);
			const choose = (ids, pool=waiting) => {
				const selected=pool.filter((r) => ids.includes(r.id));
				setSelection(ids);
				const idsFound=[...new Set(selected.map((r)=>r.student_id).filter(Boolean))];
				setStudent(idsFound.length===1?idsFound[0]:"");
				const values={};
				for (const r of selected) for (const a of r.answers) {
					const key=a.no;
					if (values[key] && a.answer && values[key]!==a.answer) values[key]+="\n"+a.answer;
					else if (a.answer) values[key]=a.answer;
				}
				setAnswers(values);
			};
			const submit = async () => {
				if (!student || !chosen.length) return;
				const result=await api("POST",path+"/accept",{ids:chosen.map(r=>r.id),student_id:student,
					answers:(target.questions||[]).map(q=>({no:q.no,answer:answers[q.no]||""}))});
				choose([]);setMessage(result.duplicate?"已登记过此份答卷。":"已登记作答，可开始批改。");if(onChanged)await onChanged();
			};
			const needsReading=waiting.some(r=>r.status==="queued"||r.status==="reading");
			const clean=waiting.filter(r=>r.status==="review" && (r.identity_verified||r.bound_student) && !r.note && r.student_id
				&& items.filter(other=>other.student_id===r.student_id).length===1 && !selection.includes(r.id));
			useEffect(()=>{
				if(busy||lock.current||needsReading)return;
				const candidates=clean.filter(r=>!attemptedAccept.current.has(r.id));
				if(!candidates.length)return;
				candidates.forEach(r=>attemptedAccept.current.add(r.id));
				run(async()=>{
					let saved=0;const failures=[];
					for(const r of candidates){
						try {await api("POST",path+"/accept",{ids:[r.id],student_id:r.student_id,answers:r.answers});saved++;}
						catch(e){failures.push(r.filename+" · "+e.message);}
					}
					if(saved && onChanged)await onChanged();
					if(failures.length)setError(failures.join("；"));
				});
			},[items,busy,selection,path]);
			const exceptions=waiting.filter(r=>(r.status==="review" && (!clean.includes(r)||(!busy&&attemptedAccept.current.has(r.id)))) || (r.status==="queued"&&readFailures.includes(r.id)));
			const button=(label,fn,off=false)=>h("button",{type:"button",className:"edu-btn edu-btn-sm",disabled:busy||off,onClick:fn},label);
			const labels={queued:"待识别",reading:"识别中",review:"待核对",submitted:"已登记"};
			return h("div",{className:"hw-review"},
				h(StudioIntakeChoices,{disabled:busy,onUpload:(files,source)=>run(()=>upload(files,source)),onTicket:()=>run(async()=>{
					if(!ticket){const personal=target.student_id;setTicket(await api("POST",path.slice(0,-"/receipts".length)+(personal?"/student-ticket":"/class-ticket"),personal?{student_id:personal}:{}));}
					setShowTicket(true);
				})}),
				showTicket&&ticket&&h(StudioTicket,{ticket,paper:target,onClose:()=>setShowTicket(false)}),
				needsReading&&h("p",{className:"hw-small",role:"status"},"正在识别答卷…"),
				exceptions.length>0&&h("section",{className:"edu-card hw-panel"},h("div",{className:"hw-cap"},h("h3",null,"需要核对的答卷"),h("span",{className:"hw-count"},exceptions.length+" 页")),
				h("p",{className:"hw-small"},"请对照原图确认学生和作答内容。"),
				h("div",{className:"edu-list",style:{maxHeight:240,overflowY:"auto"}},exceptions.map(r=>h("label",{className:"edu-item",key:r.id},
					h("input",{type:"checkbox",checked:selection.includes(r.id),disabled:busy,onChange:e=>choose(e.target.checked?[...selection,r.id]:selection.filter(id=>id!==r.id))}),
					" "+r.filename+" · 第 "+r.page_no+" 页 · "+(data.students.find(s=>s.id===r.student_id)?.name||"待归属")+" · "+labels[r.status]))),
				chosen.length?h("div",{className:"edu-col"},h("h4",null,"核对选中答卷"),
					h("div",{className:"edu-row"},button("识别或重新识别选中页",()=>run(()=>read(chosen.map(r=>r.id)))),
						button("采用最新识别结果",()=>choose(selection)),button("移出选中页",()=>{if(window.confirm("从本套待收队列移出选中页？"))run(async()=>{await api("POST",path+"/discard",{ids:selection});choose([]);});})),
					chosen.map(r=>h("details",{key:r.id,open:chosen.length===1},h("summary",null,r.filename+" · 第 "+r.page_no+" 页"),
						h("img",{src:path+"/"+r.id+"/image",alt:"答卷原页",loading:"lazy",style:{maxWidth:"100%",maxHeight:650,objectFit:"contain"}}),
						r.note?h("p",{className:"edu-meta"},r.note):null)),
					chosen.length===1?h("details",null,h("summary",null,"手动分割无分隔带长图"),
						h("div",{style:{position:"relative",display:"inline-block",maxWidth:"100%"}},
							h("img",{src:path+"/"+chosen[0].id+"/image",alt:"定位长图分割线",style:{maxWidth:"100%",maxHeight:550,display:"block"}}),
							h("div",{style:{position:"absolute",top:cut+"%",width:"100%",borderTop:"2px dashed currentColor"}})),
						h("label",{className:"edu-field"},"水平分割线 "+cut+"%",h("input",{type:"range",min:1,max:99,value:cut,onChange:e=>setCut(Number(e.target.value))})),
						button("在此位置切为两页",()=>run(async()=>{await api("POST",path+"/split",{id:chosen[0].id,percent:cut});choose([]);setCut(50);setMessage("原页已分为两页，请分别核对。");}))):null,
					h("label",{className:"edu-field"},"归属学生",h("select",{className:"edu-select",value:student,onChange:e=>setStudent(e.target.value)},
						h("option",{value:""},"请选择"),data.students.map(s=>h("option",{value:s.id,key:s.id},s.name+" "+(s.student_no||""))))),
					(target.questions||[]).map(q=>h("label",{key:q.no,className:"edu-field"},"第 "+q.no+" 题 · "+q.stem,
						h("textarea",{className:"edu-textarea",value:answers[q.no]||"",onChange:e=>setAnswers({...answers,[q.no]:e.target.value})}))),
					button("确认后进入初批",()=>run(submit),!student||!Object.values(answers).some(v=>v.trim()))):null),
				busy?h("p",{role:"status",className:"edu-meta"},"正在处理答卷…"):null,
				message?h("p",{role:"status",className:"edu-meta"},message):null,h(ErrorLine,{error}));
		}

		function SentPaperPicker({ title, kind, sent, target, onKind, onSelect, children }) {
			const noun=kind==="exam"?"试卷":"作业";
			return h("section",{className:"edu-card"},h("h3",null,title),
					h("div",{className:"edu-row"},[["homework","作业"],["exam","试卷"]].map(([key,label])=>h("button",{type:"button",key,className:"edu-btn edu-btn-sm"+(key===kind?" edu-btn-primary":""),"aria-pressed":key===kind,onClick:()=>{
						onKind(key);
					}},label))),
					target ? h("label",{className:"edu-field"},"已发放"+noun,h("select",{className:"edu-select","aria-label":"已发放"+noun,value:target.id,onChange:e=>onSelect(e.target.value)},sent.map(s=>h("option",{key:s.id,value:s.id},paperLabel(s))))) :
						h(Empty,{text:"暂无已发放"+noun+"，可在组卷页确认后发送。"}),children);
		}

		function HomeworkReviewOriginal({pages,submission,no,path}) {
			const [selected,setSelected]=useState("");
			if(pages===null)return h("p",{className:"hw-small"},"正在读取答卷原页…");
			const owned=pages.filter(p=>p.status==="submitted"&&p.submission_id===submission.id&&p.student_id===submission.student_id);
			if(!owned.length)return h("p",{className:"hw-small"},"这份作答没有关联的图片或 PDF 原页，可对照下方录入的答案。");
			const matches=owned.filter(p=>(p.answers||[]).some(a=>String(a.no)===String(no)&&a.answer?.trim()));
			const ordered=[...matches,...owned.filter(p=>!matches.includes(p))];
			const page=ordered.find(p=>p.id===selected)||ordered[0];
			const url=path+"/receipts/"+encodeURIComponent(page.id)+"/image";
			const label=p=>p.filename+" · 第 "+p.page_no+" 页";
			return h("figure",{className:"hw-original"},h("figcaption",null,h("strong",null,(submission.student_name||"学生")+" · 第 "+no+" 题"),
				ordered.length>1?h("select",{className:"edu-select","aria-label":"答卷原页",value:page.id,onChange:e=>setSelected(e.target.value)},ordered.map(p=>h("option",{key:p.id,value:p.id},label(p)+(matches.includes(p)?" · 含本题":"")))):h("span",null,label(page))),
				!matches.length&&owned.length>1&&h("p",{className:"hw-small"},"本题未定位到具体页，请翻看这份答卷。"),
				h("a",{href:url,target:"_blank",rel:"noreferrer",title:"打开原图"},h("img",{src:url,alt:"第 "+no+" 题答卷原页："+label(page)})));
		}

		function HomeworkGradeReview({ target, onChanged, onAnalysis }) {
			const path = "/edu/api/homework/sets/" + encodeURIComponent(target.id);
			const questions = target.questions || [];
			const [subs, setSubs] = useState(null),[pages,setPages]=useState(null);
			const [focusedId, setFocusedId] = useState("");
			const [questionNo, setQuestionNo] = useState(0);
			const [edits, setEdits] = useState({});
			const [comments, setComments] = useState({});
			const [confirmView,setConfirmView]=useState(false);
			const [hasConfirmed,setHasConfirmed]=useState(false);
			const panel=React.useRef(null),entry=React.useRef(null);
			const [busy, setBusy] = useState(false);
			const [message, setMessage] = useState("");
			const [error, setError] = useState("");
			const lock = React.useRef(false);
			const mounted = React.useRef(false);
			const dirty = Object.keys(edits).length > 0 || Object.keys(comments).length > 0;
			const loadSubs = async (active=()=>true) => {
				const result = await api("GET", path + "/submissions");
				if (mounted.current && active()) setSubs(result.items || []);
				return result.items || [];
			};
			useEffect(() => {
				mounted.current = true;
				return () => { mounted.current = false; };
			}, []);
			useEffect(()=>{
				if(dirty)return;
				let active=true;
				loadSubs(()=>active).catch(failure=>{if(active)setError(failure.message);});
				return ()=>{active=false;};
			},[target.received,target.pending,target.reviewing,target.reviewed,dirty]);

			const priority = (s) => s.grade_status==="graded" ? ((s.grade || []).some(g=>g.verdict==="manual") ? 0 : 1) : s.grade_status==="submitted" ? 2 : 3;
			const rows = (subs || []).slice().sort((a,b)=>priority(a)-priority(b));
			const pending = rows.filter((s) => s.grade_status === "graded");
			const submitted = rows.filter((s) => s.grade_status === "submitted");
			const status = { submitted: "待批改", graded: "待确认", confirmed: "已确认" };
			const snapshot = (s) => JSON.stringify([s.answers, s.grade, s.review_version]);
			const run = async (operation) => {
				if (lock.current) return;
				lock.current = true;
				setBusy(true); setMessage(""); setError("");
				try { await operation(); }
				catch (failure) { if (mounted.current) setError(failure.message); }
				finally { lock.current = false; if (mounted.current) setBusy(false); }
			};
			const changed = async () => {
				if (onChanged) onChanged();
				await loadSubs();
			};
			const saveScores = () => run(async () => {
				if (!current || current.grade_status !== "graded") throw new Error("仅可调整待确认的成绩。");
				const scores = [...new Set([...Object.keys(edits),...Object.keys(comments)])].map(key=>{
					const no=Number(key), mark=current.grade.find(g=>g.no===no);
					if(mark.verdict==="manual" && edits[key]===undefined)throw new Error("请先核定第 "+no+" 题的分数。");
					const value=edits[key]===undefined ? String(mark.score) : edits[key];
					return {no,score:value.trim()==="" ? NaN : Number(value),comment:comments[key] ?? mark.teacher_comment ?? ""};
				});
				if (!scores.length || scores.some(s=>!Number.isFinite(s.score) || s.score<0 || s.score>current.grade.find(g=>g.no===s.no).max)) throw new Error("核定分数须在 0 和本题满分之间。");
				const fresh = (await loadSubs()).find((s) => s.id === current.id);
				if (!fresh || fresh.grade_status !== "graded" || snapshot(fresh) !== snapshot(current)) {
					setEdits({}); setComments({}); throw new Error("这份作答的成绩已更新，请重新核对。");
				}
				await api("PATCH", path + "/submissions/" + encodeURIComponent(current.id) + "/scores", { scores, review_version: current.review_version });
				setEdits({}); setComments({}); setFocusedId(current.id);setQuestionNo(0);
				setMessage("已保存教师评分。"); await changed();
			});
			const confirm = (selected) => run(async () => {
				if(dirty||!selected.length||selected.some(s=>!ready.includes(s)))return;
				try{
					const result=await api("POST",path+"/grades/confirm",{submission_ids:selected.map(s=>s.id),
						versions:Object.fromEntries(selected.map(s=>[s.id,s.review_version]))});
					setMessage("已确认 "+result.confirmed+" 份作业。");
					setHasConfirmed(true);setFocusedId("");setQuestionNo(0);
				}finally{await changed();}
			});
			const button = (label, action, disabled, primary = false) => h("button", {
				type: "button", className: "edu-btn edu-btn-sm" + (primary ? " edu-btn-primary" : ""), onClick: action, disabled: busy || disabled,
			}, label);
			const needsReview=s=>(s?.grade||[]).filter(g=>g.verdict==="manual");
			const flagged=pending.filter(s=>needsReview(s).length);
			const count=flagged.reduce((sum,s)=>sum+needsReview(s).length,0);
			const ready=pending.filter(s=>!needsReview(s).length);
			const manualQueue=pending.filter(s=>(s.grade||[]).some(g=>g.verdict==="manual"||g.manual));
			const candidates=confirmView?[...ready,...flagged,...rows.filter(s=>s.grade_status==="confirmed")]:manualQueue;
			const batch=confirmView?ready:ready.filter(s=>manualQueue.includes(s));
			const current=candidates.find(s=>s.id===focusedId)||candidates[0];
			const unresolved=needsReview(current);
			const choices=!confirmView&&unresolved.length?questions.filter(q=>unresolved.some(g=>g.no===q.no)):questions;
			const q=choices.find(item=>item.no===questionNo)||choices[0];
			const answer = current && q && current.answers.find((item) => item.no === q.no);
			const gradeItem = current && q && current.grade.find((item) => item.no === q.no);
			const changeView=open=>{
				setConfirmView(open);setFocusedId("");setQuestionNo(0);setError("");setMessage("");
				requestAnimationFrame(()=>{const node=open?panel.current:entry.current;node?.focus({preventScroll:true});node?.scrollIntoView({block:open?"start":"nearest"});});
			};

			return h(React.Fragment, null,
				h("div",{style:{display:confirmView?"none":"contents"}},h(HomeworkReceiptQueue,{key:target.id,target,onChanged:changed,onPages:setPages}),
				h("section", { className: "edu-card" },
					h("h3", null, "AI 初批"),
					h("div", { className: "edu-row" },
						h("span", { className: "edu-meta" }, subs ? "待批改 " + submitted.length + " 份 · 待复审 "+flagged.length+" 份 · 待确认 " + ready.length + " 份 · 已确认 " + rows.filter((s) => s.grade_status === "confirmed").length + " 份" : error ? "提交记录未载入" : "正在读取提交…"),
						button("刷新提交", () => run(loadSubs), dirty),
						h(HomeworkBatchGrade,{path,disabled:busy || !submitted.length || dirty,onFinished:changed,pendingKey:submitted.map(s=>s.id).sort().join("|")}),
						h("button",{type:"button",ref:entry,className:"edu-btn edu-btn-sm",disabled:dirty||busy,onClick:()=>changeView(true)},"教师确认")))),
				h("section",{className:"edu-card hw-panel edu-hw-grade-section",tabIndex:-1,ref:panel},
					h("div",{className:"hw-cap"},h("h3",null,confirmView?"教师确认":"教师复审"),confirmView&&button("返回回收与批改",()=>changeView(false),dirty)),
					count>0?h("p",{className:"hw-review-note",role:"status"},flagged.length+" 份答卷共 "+count+" 题需要教师复审"):
						batch.length>0?h("p",{className:"hw-small",role:"status"},batch.length+" 份答卷已完成评分，可确认。"):null,
					current ? h("div", { className: "edu-lesson" },
						q&&(gradeItem?.verdict==="manual"||(!confirmView&&gradeItem?.manual))&&h(HomeworkReviewOriginal,{key:current.id+"-"+q.no,path,pages,submission:current,no:q.no}),
						h("div", { className: "edu-hw-grade-review" },
							h("div", { className: "edu-lesson" },
								h("label", { className: "edu-field" }, "学生与状态",
									h("select", { className: "edu-select", disabled: dirty || busy, value: current.id,
										onChange: (e) => { setFocusedId(e.target.value); setQuestionNo(0); } },
										candidates.map((s) => h("option", { key: s.id, value: s.id }, (s.student_name || s.student_id) + " · " + (needsReview(s).length?"待复审 "+needsReview(s).length+" 题":status[s.grade_status]))))),
								h("label", { className: "edu-field" }, "题目",
									h("select", { className: "edu-select", disabled: busy, value: q ? q.no : "", onChange: (e) => setQuestionNo(Number(e.target.value)) },
										choices.map(item=>h("option",{key:item.no,value:item.no},"第 "+item.no+" 题"))))),
							q ? h("div", { className: "edu-lesson" },
								h("strong", null, "第 " + q.no + " 题"), h("div", { className: "edu-hw-grade-text" }, q.stem),
								h("strong", null, "学生作答（录入文本）"),
								h("div", { className: "edu-hw-grade-text" }, answer && answer.answer || "未作答")) : null,
							q ? h("div", { className: "edu-lesson" }, h("strong", null, "参考答案"),
								h("div", { className: "edu-hw-grade-text" }, q.answer || "无"),
								q.explanation ? h("div", { className: "edu-meta edu-hw-grade-text" }, "解析：" + q.explanation) : null,
								gradeItem ? h("div", { className: "edu-hw-grade-text" }, gradeItem.verdict==="manual"?"待教师核定 · 满分 "+gradeItem.max:(gradeItem.manual ? "教师评分 " : "建议分 ") + gradeItem.score + " / " + gradeItem.max,
									gradeItem.rationale ? h("div", { className: "edu-meta" }, gradeItem.rationale) : null,
									gradeItem.confidence!=null ? h("small",null,"模型置信度 " + Math.round(gradeItem.confidence*100) + "%") : null,
									(gradeItem.steps||[]).map((s,i)=>h("div",{key:i},s.label+" · "+s.score+" 分")),
									gradeItem.teacher_comment ? h("div",null,"教师批注　"+gradeItem.teacher_comment) : null) : null,
								gradeItem && current.grade_status === "graded" ? h("label", { className: "edu-field" }, "教师核定得分",
									h("input", { className: "edu-input", type: "number", min: 0, max: gradeItem.max, step: "any", disabled: busy,
										value: edits[q.no] !== undefined ? edits[q.no] : gradeItem.score, onChange: (e) => setEdits({ ...edits, [q.no]: e.target.value }) })) : null,
								gradeItem && current.grade_status === "graded" && gradeItem.verdict === "manual" && edits[q.no] === undefined
									? button("按当前分数记为人工评分", () => setEdits({ ...edits, [q.no]: String(gradeItem.score) }), false) : null,
								gradeItem && current.grade_status === "graded" ? h("label",{className:"edu-field"},"教师批注",
									h("textarea",{className:"edu-input",maxLength:500,value:comments[q.no] ?? gradeItem.teacher_comment ?? "",disabled:busy,onChange:e=>setComments({...comments,[q.no]:e.target.value})})) : null) : null),
						dirty ? h("div", { className: "edu-row" }, button("保存教师评分", saveScores, false, true), button("放弃改分", () => {setEdits({});setComments({});}, false)) : null,
						h("div",{className:"edu-row"},
							button(current.grade_status==="confirmed"?"本份已确认":"确认本份作业",()=>confirm([current]),dirty||!ready.includes(current),true),
							button("一键全部确认（"+batch.length+" 份）",()=>confirm(batch),dirty||!batch.length)))
						: h("p",{className:"hw-small"},subs?(confirmView?"尚无可查看的初批结果。":"暂无需要教师复审的答卷。"):error?"提交记录未载入。":"正在读取初批结果…")),
				busy || message ? h("p", { className: "edu-meta", role: "status" }, busy ? "处理中…" : message) : null,
				hasConfirmed&&button("查看本次作业分析",()=>onAnalysis(target.id),dirty),
				h(ErrorLine, { error }));
		}


		function HomeworkDeliveryPanel({ target, revision, onChanged, onPublished, compose=false }) {
			const noun=target.document_kind==="exam"?"试卷":"作业";
			const path = "/edu/api/homework/sets/" + encodeURIComponent(target.id);
			const [query,refresh] = useApi(path + "/delivery-status");
			const data = query.data;
			const [notifyParents,setNotifyParents] = useState(true), [channel,setChannel] = useState("notice");
			const [due,setDue] = useState(""), [late,setLate] = useState(true);
			const [student,setStudent] = useState(""), [ticket,setTicket] = useState(null);
			const [classTicket,setClassTicket] = useState(null);
			const [sendFeedback,setSendFeedback] = useState("");
			const selectionBox = React.useRef(null), receiptBox = React.useRef(null);
			const [classIds,setClassIds] = useState([target.class_id]), [questionNos,setQuestionNos] = useState(target.questions.map(q=>q.no));
			const toggle=(list,value,on)=>on?[...new Set([...list,value])]:list.filter(v=>v!==value);
			const [busy,setBusy] = useState(false), [message,setMessage] = useState("");
			const lock = React.useRef(false);
			useEffect(() => { refresh(); }, [revision]);
			useEffect(() => {
				if (!data) return;
				const stamp = data.due_at ? new Date(data.due_at) : null;
				setDue(stamp ? new Date(stamp.getTime()-stamp.getTimezoneOffset()*60000).toISOString().slice(0,16) : "");
				setLate(!!data.allow_late);
			}, [data && data.due_at,data && data.allow_late]);
			const run = async (op) => {
				if (lock.current) return;
				lock.current=true; setBusy(true); setMessage("");
				try { const msg=await op(); setMessage(msg ?? "已保存"); refresh(); if(onChanged) onChanged(); }
				catch(e){ setMessage(e.message); refresh(); }
				finally { lock.current=false; setBusy(false); }
			};
			const btn=(text,op,disabled=false)=>h("button",{type:"button",className:"edu-btn edu-btn-sm",disabled:busy||disabled,onClick:()=>run(op)},text);
			const policy=()=>({due_at:due ? new Date(due).toISOString() : "",allow_late:late});
			const groupRestricted=!target.student_id && ["top","middle","bottom"].includes(target.layer);
			const send=async(manual=false)=>{
				if (!data) { setSendFeedback(query.error || "正在读取发放信息，请稍候"); return; }
				if (groupRestricted) { setSendFeedback("这套分层作业还缺少明确的学生名单，请先确认发放对象。"); return; }
				if (!classIds.length || !questionNos.length) { selectionBox.current.open=true; setSendFeedback("请选择至少一个班级和一道题。"); return; }
				if (lock.current) return;
				setSendFeedback("正在提交，请稍候…");
				await run(async () => {
				try {
				const options=manual?{channel:"manual"}:{notify_parents:notifyParents,...(notifyParents && channel==="file"?{mode:"school_file"}:{})};
				if(classIds.length!==1 || classIds[0]!==target.class_id || questionNos.length!==target.questions.length){
					const batches=await api("POST",path+"/publish-selection",{...options,...policy(),class_ids:classIds,question_nos:questionNos});
					const note=batches.items.map(r=>r.class_name+" · "+r.note).join("；");
					const first=batches.items.find(r=>["sent","partial","recorded"].includes(r.status));
					if(first) onPublished?.(first.set_id);
					setSendFeedback(note+"。按班级或部分题目发放的记录可在对应套题下查看。"); receiptBox.current.open=true; return "";
				}
				const result=await api("POST",path+"/publish",{...options,...policy()});
				if(["sent","partial","recorded"].includes(result.status)) onPublished?.(result.set_id);
				setSendFeedback(result.note);receiptBox.current.open=true;return "";
				} catch (error) { setSendFeedback(error.message); receiptBox.current.open=true; throw error; }
				});
			};
			const students=(data && data.students) || [];
			const deliveries=data?.deliveries || [];
			const receiptNames={sent:"已发送",recorded:"仅本地登记",sending:"发送中",partial:"部分送达",rejected:"渠道拒收",unknown:"回执待核实",retryable:"可重新发送"};
			const channelNames={student_portal:"学生答题入口",wecom_parent_app:"学校通知 · 正文",wecom_parent_file:"学校通知 · Word 文件",manual:"本地登记",dingtalk_group:"钉钉班级群",wecom_group:"企业微信班级群"};
			const ticketView=(t,group)=>{
				if (!t) return null;
				const url=new URL(t.url);
				url.searchParams.set("preview","1");
				const name=group?"班级":"个人";
				return h("div",{className:"edu-lesson"},
					h("p",{className:"edu-meta"},"有效期至 "+new Date(t.expires_at).toLocaleDateString()),
					h("a",{href:url.href,referrerPolicy:"no-referrer"},"打开"+name+"入口"),
					h("input",{className:"edu-input",readOnly:true,value:t.url,"aria-label":name+"链接",onFocus:e=>e.target.select()}),
					h("img",{src:t.qr,alt:name+noun+"二维码",style:{display:"block",width:"168px",maxWidth:"min(168px,100%)",height:"auto",alignSelf:"flex-start",imageRendering:"pixelated"}}),
					btn("保存"+name+"二维码图片",async()=>{
						const filename=[target.scope||noun,group?"全班":student,name+"二维码"].join("_").replace(/[\\/:*?"<>|]/g,"_")+".png";
						const result=await saveFileToDisk({name:filename,mediaType:"image/png",read:async()=>new Blob([Uint8Array.from(atob(t.qr.split(",")[1]),c=>c.charCodeAt(0))],{type:"image/png"})});
						return result?.status==="cancelled"?"已取消保存":"已提交二维码图片下载";
					}));
			};
			return h("section",{className:"edu-card edu-lesson"},
				compose && h("div",{className:"edu-lesson"},h("h3",null,"发放本套"+noun),
					groupRestricted ? h("p",{className:"edu-meta"},"分层作业需要明确的学生名单。") : null,
					h("details",{className:"edu-advanced",ref:selectionBox},h("summary",null,"选择发布班级和题目（"+classIds.length+" 班 · "+questionNos.length+" 题）"),
						h("strong",null,"发布班级"),(data?.allowed_classes||[]).map(c=>h(Check,{key:c.id,checked:classIds.includes(c.id),disabled:busy,
							onChange:on=>setClassIds(toggle(classIds,c.id,on))},c.name)),
						h("strong",null,"发布题目"),target.questions.map(q=>h(Check,{key:q.no,checked:questionNos.includes(q.no),disabled:busy,
							onChange:on=>setQuestionNos(toggle(questionNos,q.no,on))},"第 "+q.no+" 题 · "+q.stem))),
					h("label",{className:"edu-field"},"截止时间",h("input",{type:"datetime-local",className:"edu-input",value:due,onChange:e=>setDue(e.target.value)})),
					h(Check,{checked:late,onChange:setLate},"允许迟交"),
					btn("保存截止设置",async()=>{await api("PATCH",path+"/deadline",policy());return "已保存截止设置";},!data),
					h(Check,{checked:notifyParents,disabled:busy,onChange:on=>{setNotifyParents(on);setSendFeedback("");}},"同时通知家长"),
					notifyParents ? h("label",{className:"edu-field"},"家长通知方式",h("select",{className:"edu-select",disabled:busy,value:channel,onChange:e=>setChannel(e.target.value)},
						h("option",{value:"notice"},"学校通知 · "+noun+"正文"),h("option",{value:"file"},"学校通知 · Word 文件"))) :
						h("p",{className:"edu-meta"},"发送后可把二维码或 Word 转发给学生。"),
					h("button",{type:"button",className:"edu-btn edu-btn-primary",disabled:busy||!data||groupRestricted,onClick:()=>send()},busy?"处理中…":"确认发送"+noun),
					sendFeedback && h("p",{role:"status"},sendFeedback),
					h("details",null,h("summary",null,"线下已发"),h("button",{type:"button",className:"edu-btn edu-btn-sm",disabled:busy||!data||groupRestricted,onClick:()=>send(true)},"登记已线下发放"))),
				h("details",{ref:receiptBox},h("summary",null,"发放记录"+(data?"（"+deliveries.length+" 条）":"")),
					data && !deliveries.length && h("p",{className:"edu-meta"},"本份材料还没有发放记录。"),
					deliveries.map(row=>h("div",{key:row.id,className:"edu-item"},
						h("strong",null,receiptNames[row.status] || row.status), h("div",{className:"edu-meta"},new Date(row.created_at).toLocaleString()+" · "+(channelNames[row.channel] || row.channel)),h("div",null,row.note),
						compose && row.status==="unknown"?h("div",{className:"edu-row"},[true,false].map(received=>h("button",{key:String(received),type:"button",className:"edu-btn edu-btn-sm",disabled:busy,
							onClick:()=>run(async()=>(await api("POST",path+"/deliveries/"+row.id+"/reconcile",{received})).note)},received?"已核实送达":"已核实全部未收到"))):null,
						compose && ["partial","rejected"].includes(row.status)&&row.failed_count?btn("仅重发未送达家长",async()=>(await api("POST",path+"/publish",{mode:row.mode,channel:row.channel,request_id:row.id})).note):null))),
				deliveries.some(r=>["sent","partial","recorded"].includes(r.status))?h("p",{className:"edu-meta"},"缺交 "+data.missing.length+" 人"+(data.missing.length?" · "+data.missing.map(s=>s.name).join("、"):"")+"，迟交 "+data.late+" 份"):null,
				!compose && h("div",{className:"edu-row"},h("strong",null,"发布成绩"),h("span",{className:"edu-meta"},data?"待发布 "+data.ready+" 份 · 已发布 "+data.published_grades+" 份":"正在读取…"),
					btn("发布已复核成绩",async()=>{const r=await api("POST",path+"/grades/publish",{});return "本次已发布 "+r.published+" 份成绩"+(r.school_sync?" · 校内统计"+r.school_sync:"");},!data?.ready)),
				h("details",null,h("summary",null,"学生个人提交与查分入口"),
					h("label",{className:"edu-field"},"学生",h("select",{className:"edu-select",disabled:busy,value:student,onChange:e=>{setStudent(e.target.value);setTicket(null);}},
						h("option",{value:""},"请选择学生"),students.map(s=>h("option",{key:s.id,value:s.id},s.name)))),
					btn("生成个人链接及二维码",async()=>{const t=await api("POST",path+"/student-ticket",{student_id:student});setTicket(t);return "已生成个人入口，之前的链接已失效";},!student),
					btn("撤销个人链接",async()=>{await api("DELETE",path+"/student-ticket/"+encodeURIComponent(student));setTicket(null);return "该生旧链接已失效";},!student),
					ticketView(ticket,false)),
				!target.student_id && (!target.layer || target.layer==="all") && h("details",null,h("summary",null,"班级共用提交入口"),
					h("p",{className:"edu-meta"},"同一班级共用这张码，学生填写姓名和学号后交卷。"),
					btn("生成班级共用二维码",async()=>{setClassTicket(await api("POST",path+"/class-ticket",{}));return "已生成班级提交入口。";},target.status!=="confirmed"),
					btn("撤销班级共用码",async()=>{await api("DELETE",path+"/class-ticket");setClassTicket(null);return "班级共用码已撤销。";}),
					ticketView(classTicket,true)),
				query.error?h(ErrorLine,{error:query.error}):null,
				message?h("p",{role:"status",className:"edu-meta"},message):null);
		}

		function HomeworkSchoolReport() {
			const [open,setOpen]=useState(false), [state,setState]=useState(null), [message,setMessage]=useState(""), [working,setWorking]=useState(false), [account,setAccount]=useState("");
			async function act(action,enabled) {
				if(working) return;
				setWorking(true);setMessage("");
				const path="/edu/api/homework/school-report";
				try {
					if(action==="sync") { const r=await api("POST",path+"/sync",{}); setMessage("已同步 "+r.synced+" 套已发布作业"); }
					if(action==="lead") { await api("POST",path+"/lead",{account:account.trim(),enabled}); setMessage(enabled?"已授予校级统计查看权限":"已取消校级统计查看权限"); }
					setState(await api("GET",path));
				} catch(err){setMessage(err.message);} finally{setWorking(false);}
			}
			return h("details",{className:"edu-card",onToggle:e=>{const v=e.currentTarget.open; setOpen(v);if(v&&!state&&!working) act("read");}},
				h("summary",null,"校级作业统计"),open ? h("div",{className:"edu-lesson"},
					h("p",{className:"edu-meta"},"按班级汇总已同步的正式成绩。只传份数和分数合计。"),
					h("div",{className:"edu-row"},h("button",{className:"edu-btn edu-btn-sm",disabled:working,onClick:()=>act("sync")},"同步本机已发布统计"),
						h("button",{className:"edu-btn edu-btn-sm",disabled:working,onClick:()=>act("read")},"刷新统计")),
					state?.can_view ? h("ul",null,state.items.map(r=>h("li",{key:r.class_name+r.subject},r.class_name+" · "+r.subject+" · "+r.sets+" 套 · "+r.papers+" 份 · 均分 "+(r.score/r.papers).toFixed(2)))) :
						state ? h("p",{className:"edu-meta"},"全校统计由学校管理员或已授权的教研组长查看。"):null,
					state?.can_manage ? h("div",{className:"edu-row"},h("label",null,"教研教师账号 ",h("input",{className:"edu-input",maxLength:128,value:account,onChange:e=>setAccount(e.target.value)})),
						h("button",{className:"edu-btn edu-btn-sm",disabled:working||!account.trim(),onClick:()=>act("lead",true)},"授予统计权限"),
						h("button",{className:"edu-btn edu-btn-sm",disabled:working||!account.trim(),onClick:()=>act("lead",false)},"取消统计权限")):null,
					message?h("p",{role:"status"},message):null):null);
		}
		function HomeworkStudentHistory({ paper, student }) {
			const [state] = useApi("/edu/api/homework/sets/" + encodeURIComponent(paper.id) + "/students/" + encodeURIComponent(student) + "/history");
			const result = state.data;
			if (state.error) return h(ErrorLine, {error:state.error});
			if (!result) return h("p", {role:"status"}, "正在读取个人记录…");
			return h("div", {className:"edu-lesson"},
				h("h4", null, "同班同学科历次"+(paper.document_kind==="exam"?"试卷":"作业")+"成绩"),
				result.trend.length ? h("ol",null,result.trend.map((r,i)=>h("li",{key:i}, r.scope + " · " + r.score + " / " + r.max))) : h(Empty,{text:"尚无已发布成绩。"}),
				result.weak_points.length ? h("p",null,"优先复习 " + result.weak_points.slice(0,3).map(p=>p.name+"（"+p.count+"次失分）").join("、")) : null,
				result.missed.length ? h("details",null,h("summary",null,"个人错题本 · "+result.missed.length+" 题"),result.missed.map((q,i)=>h("div",{className:"edu-item",key:i},h("strong",null,q.stem),h("p",null,q.scope+" · "+q.score+" / "+q.max),h("p",null,"参考答案　"+q.answer),q.explanation ? h("p",null,q.explanation):null))) : null);
		}
		function HomeworkHistoryPicker({ paper }) {
			const [roster] = useApi("/edu/api/class-edu/classes/" + encodeURIComponent(paper.class_id) + "/students");
			const [patterns] = useApi("/edu/api/homework/sets/" + encodeURIComponent(paper.id) + "/class-patterns");
			const [student, setStudent] = useState("");
			return h(React.Fragment,null,h("section",{className:"edu-card"},h("h3",null,"班级共性薄弱点与高频错题"),
				h(ErrorLine,{error:patterns.error}),
				patterns.data ? h("div",null,h("p",{className:"edu-meta"},"本班同学科历次"+(paper.document_kind==="exam"?"试卷":"作业")+"已发布成绩 "+patterns.data.submissions+" 份"),
					patterns.data.points.length ? h("p",null,"优先讲评　"+patterns.data.points.slice(0,3).map(p=>p.name+" "+(100*p.score/p.max).toFixed(1)+"%").join("、")):null,
					h("ol",null,patterns.data.mistakes.map((q,i)=>h("li",{key:i},q.stem+" · "+q.missed+" / "+q.samples+" 份失分")))) : null),
				h("section",{className:"edu-card"},h("h3",null,"个人学情"),
				h(ErrorLine,{error:roster.error}),
				h("label",{className:"edu-field"},"选择学生", h("select",{className:"edu-select",value:student,onChange:e=>setStudent(e.target.value)},
					h("option",{value:""},"请选择学生"),((roster.data && roster.data.items)||[]).map(s=>h("option",{key:s.id,value:s.id},s.name)))),
				student ? h(HomeworkStudentHistory,{key:student,paper,student}): null));
		}

		function HomeworkInsights({ paper }) {
			const [view, setView] = useState("published");
			return h(React.Fragment, null,
				paper ? h("label", {className:"edu-field"}, "统计范围",h("select",{className:"edu-select",value:view,onChange:e=>setView(e.target.value)},
					h("option",{value:"published"},"正式发布成绩"),h("option",{value:"preview"},"教师复核预览"))) : null,
				paper ? h(HomeworkInsightReport, { key: paper.id+view, paper, published:view==="published" }) : null,
				paper ? h(HomeworkHistoryPicker,{key:paper.id,paper}) : null,
				h(HomeworkSchoolReport));
		}

		function HomeworkInsightReport({ paper, published }) {
			const path = "/edu/api/homework/sets/" + encodeURIComponent(paper.id);
			const [result, refresh] = useApi(path + "/review-insights?published_only=" + published);
			const [chosen, setChosen] = useState([]);
			const [busy, setBusy] = useState(false);
			const [message, setMessage] = useState("");
			const saving = React.useRef(false);
			const report = result.data;
			const questions = report ? report.questions : [];
			const missed = questions.slice().sort((a,b)=>b.missed-a.missed || a.no-b.no);
			const selected = missed.filter((q) => chosen.includes(q.no)).sort((a, b) => a.no - b.no);
			const percent = (score, maximum) => maximum ? (score / maximum * 100).toFixed(1) + "%" : "—";
			const download = async () => {
				if (saving.current || !selected.length) return;
				saving.current = true; setBusy(true); setMessage("");
				const mime = "application/vnd.openxmlformats-officedocument.presentationml.presentation";
				try {
					const name = ("错题讲评-" + (paper.scope || paper.subject || "作业")).replace(/[\\/:*?"<>|\x00-\x1f]/g, "_").slice(0, 80) + ".pptx";
					const saved = await saveFileToDisk({ name, mediaType: mime, read: async () => {
						const response = await fetch(path + "/review-slides", { method: "POST", credentials: "same-origin",
							headers: { "Content-Type": "application/json", Accept: mime }, body: JSON.stringify({ question_nos: selected.map((q) => q.no), published_only: published }) });
						if (!response.ok) {
							const body = await response.json().catch(() => null);
							throw new Error(body && body.error && body.error.message || "课件导出失败（HTTP " + response.status + "）");
						}
						return response.blob();
					} });
					setMessage(saved && saved.status === "cancelled" ? "已取消保存。" : "讲评课件已交给本地下载。");
				} catch (failure) { setMessage(failure.message); }
				finally { saving.current = false; setBusy(false); }
			};
			if (result.error) return h("section", { className: "edu-card" }, h(ErrorLine, { error: result.error }),
				h("button", { className: "edu-btn edu-btn-sm", onClick: refresh }, "重试"));
			if (!report) return h("p", { className: "edu-meta", role: "status" }, "正在读取已确认成绩…");
			const totals = questions.reduce((acc, q) => [acc[0] + q.score, acc[1] + q.max_score], [0, 0]);
			const bands = ["低于 60%", "60% 至不足 80%", "80% 至不足 90%", "90% 及以上"];
			return h(React.Fragment, null,
				h("section", { className: "edu-card" }, h("h3", null, "本套得分"),
					h("div", { className: "edu-row" },
						h("span", null, (published ? "已发布 " : "已复核 ") + report.confirmed + " 份 · 总得分率 " + percent(totals[0], totals[1])),
						h("button", { className: "edu-btn edu-btn-sm", onClick: refresh, disabled: busy }, "刷新学情")),
					report.confirmed ? h("p", null,"班级均分 " + report.mean + " · 最高 " + report.max + " · 最低 " + report.min +
						" · 及格率（≥60%）" + percent(report.pass_rate,1) + " · 优秀率（≥90%）" + percent(report.excellent_rate,1)) : null,
					h("ul", { className: "edu-list" }, bands.map((label, i) => h("li", { key: label, className: "edu-item" }, label + " · " + report.bands[i] + " 份")))),
				h("section", { className: "edu-card" }, h("h3", null, "逐题得分率"),
					h("p", { className: "edu-meta" }, "部分得分计入失分份数。展开题目可查看失分类型。"),
					h("table", { className: "edu-table" }, h("thead", null, h("tr", null,
						["题目", "得分率", "失分 / 已评"].map((label) => h("th", { key: label }, label)))),
						h("tbody", null, questions.map((q) => h("tr", { key: q.no },
							h("td", null, h("details", null, h("summary", null, "第 " + q.no + " 题"), q.stem,
								Object.entries(q.error_types || {}).map(([label,n])=>h("p",{key:label},label+" · "+n+" 份")))), h("td", null, percent(q.score, q.max_score)), h("td", null, q.missed + " / " + q.samples)))))),
				h("section", { className: "edu-card" }, h("h3", null, "知识点得分率"),
					h("ul", { className: "edu-list" }, report.knowledge.map((k) => h("li", { key: k.name, className: "edu-item" }, k.name + " · " + percent(k.score, k.max_score))))),
				h("section", { className: "edu-card" }, h("h3", null, "试题与错题讲评"),
					missed.length ? h("div", { className: "edu-lesson" },
						h("p", { className: "edu-meta" }, "勾选讲评题目，预览题干、参考答案和解析。导出的课件仅供教师本地预览。"),
						missed.map((q) => h("div", { key: q.no }, h(Check, { checked: chosen.includes(q.no), disabled: busy,
							onChange: (on) => setChosen((prev) => on ? [...prev, q.no] : prev.filter((n) => n !== q.no)) },
							"第 " + q.no + " 题 · " + q.missed + " 份失分 · 得分率 " + percent(q.score, q.max_score)),
							chosen.includes(q.no) ? h("div", { className: "edu-item" }, h("div", null, q.stem), h("div", null, "参考答案：" + q.answer),
								q.explanation ? h("div", { className: "edu-meta" }, "解析：" + q.explanation) : null) : null)),
						h("div", { className: "edu-row" }, h("button", { className: "edu-btn edu-btn-primary", disabled: busy || !selected.length, onClick: download },
							busy ? "正在导出…" : "导出讲评 PPTX" + (selected.length ? "（" + selected.length + " 题）" : ""))),
						message ? h("p", { className: "edu-meta", role: "status" }, message) : null)
						: h(Empty, { text: "本套已确认作答均获得满分。" })));
		}

		const homeworkSections = { home: "首页", bank: "取题", compose: "组卷", grade: "批改", insights: "学情" };

		function HomeworkHome({ published, history, navigate }) {
			const [klass, setKlass] = useState("");
			const recentList = React.useRef(null);
			const counts = history.classes || [];
			const classes = [...new Set(counts.map((s) => s.class_name))];
			const latest = new Map();
			for (const event of history.activity || []) {
				if (event.at && !latest.has(event.id)) latest.set(event.id, event);
			}
			const lastUpdate = s => Date.parse(latest.get(s.id)?.at || s.assigned_at || s.created_at) || 0;
			const sets = published.filter(s => !klass || s.class_name === klass)
				.sort((a,b) => lastUpdate(b) - lastUpdate(a)).slice(0,100);
			const sum = (field) => counts.filter(s=>!klass || s.class_name===klass).reduce((total, item) => total + (item[field] || 0), 0);
			const pending = (history.tasks || []).filter(s=>!klass || s.class_name===klass);
			const actions = [
				["bank", "录入与取题", "手动录题，从历史套题中选题"],
				["compose", "组卷与发布", "生成、确认并发放作业或试卷"],
				["grade", "回收与批改", "选择已发材料，收卷并复核作答"],
				["insights", "查看学情", "查看逐题得分，制作讲评课件"],
			];
			return h(React.Fragment, null,
				h("div", { className: "edu-row" },
					h("label", { className: "edu-row" }, "班级",
						h("select", { className: "edu-select", value: classes.includes(klass) ? klass : "", onChange:e => { setKlass(e.target.value); if (recentList.current) recentList.current.scrollTop = 0; } },
							h("option", { value: "" }, "全部任教班级"), classes.map((name) => h("option", { key: name }, name))))),
				h("div", { className: "edu-notify-stats hw-metrics", "aria-label": "任教范围内的作业处理量" },
					[["本月已批改", sum("month_graded")], ["待批改", sum("pending")], ["待教师复核", sum("reviewing")],
					 ["已复核平均得分率", sum("reviewed_max") ? (100 * sum("reviewed_score") / sum("reviewed_max")).toFixed(1) + "%" : "—"],
					 ["已复核班级均分", sum("reviewed") ? (sum("reviewed_score") / sum("reviewed")).toFixed(2) : "—"],
					 ["待发布成绩",sum("unpublished")],["24 小时内截止",sum("approaching")]].map(([label, count]) =>
						h("div", { key: label }, h("span", { className: "edu-stat-number" }, count), label))),
				h("div", { className: "hw-shortcuts" }, actions.map(([key, name, tip]) =>
					h("button", { type: "button", className: "edu-card hw-shortcut", key, onClick: () => navigate(key) },
						h("strong", null, name), h("span", { className: "edu-meta" }, tip)))),
				h("div", { className: "hw-columns" },
					h("section", { className: "edu-card" }, h("h3", null, "作业待办"),
						pending.length ? h("ul", { className: "edu-list hw-bounded-list",tabIndex:0,"aria-label":"作业待办列表" }, pending.map((s) => h("li", { key: s.id },
							h("button", { type: "button", className: "edu-item hw-line", onClick: () => navigate("grade", s.id) },
								h("strong", null, (s.document_kind==="exam"?"试卷":"作业")+" · "+(s.scope || s.class_name)), h("span", { className: "edu-meta" }, [s.class_name,
									s.receipt_pages ? "待核对原卷 "+s.receipt_pages+" 页" : "",
									s.pending ? "待批改 " + s.pending : "", s.reviewing ? "待复核 " + s.reviewing : "",
									s.unpublished ? "待发布成绩 " + s.unpublished : "", s.approaching ? "截止 " + new Date(s.due_at).toLocaleString() : ""].filter(Boolean).join(" · "))))))
							: h(Empty, { text: "目前没有待处理的作业" })),
					h("section", { className: "edu-card" }, h("h3", null, "作业与试卷提交进度"),
						sets.length ? h("ul", {className:"edu-list hw-bounded-list hw-progress-list",ref:recentList,tabIndex:0,"aria-label":"作业与试卷提交进度列表"}, sets.map(s => {
							const kind = s.document_kind === "exam" ? "试卷" : "作业";
							const title = s.scope || s.subject || kind;
							const knownSize = s.assigned_at || !s.layer || s.layer === "all";
							const expected = s.student_id ? 1 : knownSize ? s.class_size : 0;
							const received = s.received || 0;
							const event = latest.get(s.id);
							const graded = received > 0 && !s.pending && (s.reviewing || 0) + (s.reviewed || 0) >= received;
							let note = "发放", at = s.assigned_at;
							if (graded) {
								note = "已交答卷批改完成";
								at = event?.kind === "graded" ? event.at : "";
							} else if (event?.kind === "received") {
								note = "最近交卷";
								at = event.at;
							}
							const update = at ? note + " " + new Date(at).toLocaleString("zh-CN",{month:"numeric",day:"numeric",hour:"2-digit",minute:"2-digit"}) : graded && note;
							return h("li",{key:s.id},h("button",{type:"button",className:"edu-item hw-line hw-progress-row",onClick:()=>navigate("grade",s.id)},
								h("span",{className:"hw-material-kind","data-kind":s.document_kind},kind),
								h("strong",{title},title),h("span",{className:"hw-received",title:expected?"应交 "+expected+" 人，待交 "+Math.max(0,expected-received)+" 人":undefined},"已交 "+received+(expected?" / "+expected:"")+" 份"),
								h("small",{className:"edu-meta"},[s.class_name,s.subject,update].filter(Boolean).join(" · "))));
						})) : h(Empty, { text: "暂无已发放的作业或试卷。" }))));
		}

		const studioSections={publish:"作业发布",grade:"作业回收与批改",insights:"作业点评与分析"};

		function HomeworkPublish({cacheKey,onSent}) {
			const [profile]=useApi("/edu/api/homework/profile"),[org]=useApi("/edu/api/org/classes");
			const blank=()=>({key:crypto.randomUUID(),stem:"",answer:"",knowledge_point:""});
			const initial=()=>({title:"",classId:"",subject:"",rows:Array.from({length:3},blank),saved:null});
			const [form,setForm]=useState(()=>{
				try {const v=JSON.parse(sessionStorage.getItem(cacheKey));if(v?.rows?.length)return v;} catch {}
				return initial();
			});
			const [busy,setBusy]=useState(""),[notice,setNotice]=useState(""),[err,setErr]=useState("");
			const lock=React.useRef(false);
			useEffect(()=>{try{sessionStorage.setItem(cacheKey,JSON.stringify(form));}catch{}},[form,cacheKey]);
			const change=(fields)=>{setNotice("");setErr("");setForm(v=>({...v,...fields,saved:null}));};
			const teacher=profile.data||{}, assignments=teacher.assignments||[];
			const available=name=>{
				const roles=assignments.filter(a=>a.class_name===name);
				if(roles.some(a=>a.role==="head_teacher"))return [...new Set([...(teacher.subjects||[]),...SUBJECTS])];
				return assignments.length?roles.map(a=>a.subject).filter(Boolean):(teacher.classes||[]).includes(name)?teacher.subjects||[]:[];
			};
			const classes=(org.data?.items||[]).filter(c=>available(c.name).length);
			const klass=classes.find(c=>c.id===form.classId)||classes[0],subjects=klass?available(klass.name):[];
			const subject=subjects.includes(form.subject)?form.subject:subjects[0];
			const filled=form.rows.filter(q=>q.stem.trim());
			const setRow=(key,fields)=>change({rows:form.rows.map(q=>q.key===key?{...q,...fields}:q)});
			const send=async(channel)=>{
				if(lock.current || !klass || !filled.length)return;
				if(form.rows.some(q=>!q.stem.trim()&&(q.answer.trim()||q.knowledge_point.trim()))){setErr("有题目只填了参考答案或知识点，请补上题干。");return;}
				lock.current=true;setBusy(channel);setNotice("");setErr("");
				let saved=form.saved?.classId===klass.id && form.saved?.subject===subject?form.saved:null;
				const remember=patch=>{saved={...saved,...patch};setForm(v=>({...v,saved}));};
				try {
					if(!saved){
						const result=await api("POST","/edu/api/homework/sets",{manual_entry:true,document_kind:"homework",class_id:klass.id,subject,
							scope:form.title.trim()||filled[0].stem.trim().slice(0,40),questions:filled.map(q=>({stem:q.stem.trim(),answer:q.answer.trim(),knowledge_point:q.knowledge_point.trim(),kind:"subjective"}))});
						remember({id:result.id,classId:klass.id,subject,confirmed:false});
					}
					const url="/edu/api/homework/sets/"+encodeURIComponent(saved.id);
					const paper=await api("GET",url);
					if(channel==="screen"&&!paper.class_screen_supported)throw Error("请重新启动桌面工作台，加载新版班级展示服务。");
					if(!saved.confirmed){
						if(paper.status!=="confirmed")await api("POST",url+"/confirm",{});
						remember({confirmed:true});
					}
					const result=await api("POST",url+"/publish",{mode:channel==="screen"?"class_screen":"dingtalk_homework"});
					if(result.status!=="sent")throw Error(result.note||"尚未取得送达回执");
					remember({[channel]:true,...(channel==="screen"?{screenUrl:result.screen_url}:{})});
					setNotice(result.note);onSent(saved.id);
				} catch(e){
					setErr(channel==="parent"&&/钉钉.*(配置|userid)|未配置钉钉/.test(e.message)?"家长端尚未接入钉钉，作业题目已保留。":e.message);
					if(channel==="parent"&&saved?.confirmed){
						const status=await api("GET","/edu/api/homework/sets/"+encodeURIComponent(saved.id)+"/delivery-status").catch(()=>null);
						const delivery=status?.deliveries.find(d=>d.channel==="dingtalk_homework");
						if(delivery?.status==="unknown"){remember({pendingReceipt:delivery.id});setErr("");}
						if(delivery?.status==="sent"){remember({parent:true,pendingReceipt:null});setErr("");setNotice(delivery.note);onSent(saved.id);}
					}
				}
				finally{lock.current=false;setBusy("");}
			};
			const reconcile=async received=>{
				const saved=form.saved;
				if(lock.current||!saved?.pendingReceipt)return;
				lock.current=true;setBusy("verify");setErr("");
				try{
					await api("POST","/edu/api/homework/sets/"+encodeURIComponent(saved.id)+"/deliveries/"+encodeURIComponent(saved.pendingReceipt)+"/reconcile",{received});
					setForm(v=>({...v,saved:{...v.saved,parent:received,pendingReceipt:null}}));
					setNotice(received?"已记录家长端送达。":"已记录未送达，可重新发布到家长端。");
					if(received)onSent(saved.id);
				}catch(e){setErr(e.message);}
				finally{lock.current=false;setBusy("");}
			};
			const select=(value,options,action)=>h("select",{className:"edu-select",value:value||"",disabled:!!busy,onChange:e=>action(e.target.value)},options.map(([v,l])=>h("option",{key:v,value:v},l)));
			return h("div",null,
				h("div",{className:"hw-fields"},h("label",null,"作业名称",h("input",{className:"edu-input",disabled:!!busy,maxLength:150,placeholder:"如：分数的加减法",value:form.title,onChange:e=>change({title:e.target.value})})),
					h("label",null,"发布班级",select(klass?.id,classes.map(c=>[c.id,c.name]),v=>change({classId:v,subject:""}))),
					h("label",null,"学科",select(subject,subjects.map(s=>[s,s]),v=>change({subject:v})))),
				h("section",{className:"edu-card hw-sheet"},h("div",{className:"hw-sheet-head hw-cap"},h("h3",null,h(ICONS.homework,{size:20}),"作业内容"),h("span",{className:"hw-count"},filled.length+" 题")),
					h("div",{className:"hw-lines"},form.rows.map((q,i)=>h("div",{className:"hw-line-item",key:q.key},
						h("span",{className:"hw-number"},i+1),h("div",null,h("textarea",{className:"hw-stem",rows:1,maxLength:2000,disabled:!!busy,"aria-label":"第 "+(i+1)+" 题题目",placeholder:"输入内容",value:q.stem,onChange:e=>setRow(q.key,{stem:e.target.value})}),
						h("details",null,h("summary",null,"参考答案与知识点"),h("div",{className:"hw-key-fields"},[["answer","参考答案",1000],["knowledge_point","知识点",120]].map(([key,title,max])=>h("label",{key},title,h("input",{className:"edu-input",maxLength:max,value:q[key],disabled:!!busy,onChange:e=>setRow(q.key,{[key]:e.target.value})})))))),
						h("button",{className:"hw-remove",type:"button",disabled:!!busy,title:"删除此题","aria-label":"删除第 "+(i+1)+" 题",onClick:()=>change({rows:form.rows.length===1?[blank()]:form.rows.filter(row=>row.key!==q.key)})},"×")))),
					h("div",{className:"hw-sheet-foot"},h("button",{className:"edu-btn edu-btn-sm",disabled:!!busy||form.rows.length>=60,
						onPointerDown:e=>{if(e.isPrimary&&e.button===0)e.currentTarget.setPointerCapture(e.pointerId);},onClick:()=>change({rows:[...form.rows,blank()]})},"＋ 添加题目"))),
				h("div",{className:"hw-actions"},[["parent","发布到家长端"],["screen","发布到班级端"]].map(([id,label])=>h("button",{className:"edu-btn"+(id==="parent"?" edu-btn-primary":""),key:id,disabled:!!busy||!filled.length||!klass||!subject||!!form.saved?.[id]||(id==="parent"&&!!form.saved?.pendingReceipt),onClick:()=>send(id)},busy===id?"发布中…":form.saved?.[id]?(id==="parent"?"已发布到家长端":"已发布到班级端"):label))),
				form.saved?.pendingReceipt&&h("div",null,h("p",{role:"status"},"尚未取得送达回执，请在钉钉家校本核实这份作业。"),h("div",{className:"edu-row"},
					h("button",{className:"edu-btn edu-btn-sm",disabled:!!busy,onClick:()=>reconcile(true)},"已核实送达"),
					h("button",{className:"edu-btn edu-btn-sm",disabled:!!busy,onClick:()=>reconcile(false)},"已核实未送达"))),
				h(ErrorLine,{error:err||profile.error||org.error}),!klass && !profile.loading && !org.loading && h("p",{className:"hw-small"},"当前账号没有可发布作业的班级。"),
				notice && h("p",{role:"status"},notice),
				form.saved?.screenUrl && h("p",{className:"hw-small"},h("a",{href:form.saved.screenUrl,target:"_blank",rel:"noreferrer"},"打开班级展示页")),
				(form.saved?.screen||form.saved?.parent)&&h("button",{className:"edu-btn edu-btn-sm",onClick:()=>{setForm(initial());setNotice("");setErr("");}},"新建作业"));
		}

		function makeHomeworkDemo() {
			const questions=[
				["写出 −8 的绝对值。","绝对值","8"],["计算 |−3|＋|＋5|。","绝对值","8"],
				["计算 −7＋12。","有理数加减","5"],["计算 −4−(−9)。","有理数加减","5"],
				["计算 (−3)×4÷(−2)。","有理数乘除","6"],["计算 −2²＋3×(−2)。","混合运算","−10"]
			].map(([stem,knowledge_point,answer],i)=>({no:i+1,stem,knowledge_point,answer,score:5}));
			const students=Array.from({length:36},(_,i)=>{
				const name="学生"+String(i+1).padStart(2,"0");
				if(i===35)return {name,scores:null};
				const scores=questions.map((q,j)=>{
					const rank=(i*12+j*7)%35;
					return rank<[2,4,5,8,11,14][j]?(rank%3===0?0:3):5;
				});
				return {name,scores,total:scores.reduce((a,b)=>a+b,0)};
			});
			const submitted=students.filter(s=>s.scores),n=submitted.length;
			const stats=questions.map((q,j)=>({...q,samples:n,missed:submitted.filter(s=>s.scores[j]<5).length,score:submitted.reduce((a,s)=>a+s.scores[j],0),max_score:n*5}));
			const knowledge=[...new Set(questions.map(q=>q.knowledge_point))].map(name=>{
				const rows=stats.filter(q=>q.knowledge_point===name);
				return {name,score:rows.reduce((s,q)=>s+q.score,0),max_score:rows.reduce((s,q)=>s+q.max_score,0)};
			});
			const paper={id:"analysis-demo",scope:"有理数运算 · 单元练习",subject:"数学",class_name:"七年级（2）班",questions,question_count:6,class_size:students.length,received:n,reviewed:n};
			const roster=students.map(s=>({id:s.name,name:s.name,status:s.scores?"已交 · 已确认":"未交",score:s.scores?s.total+" / 30":"—",
				missed:s.scores?questions.filter((q,i)=>s.scores[i]<q.score).map(q=>q.no):[]}));
			return {paper,roster,demo:true,report:{questions:stats,knowledge,confirmed:n,mean:submitted.reduce((a,s)=>a+s.total,0)/n}};
		}
		const homeworkDemo=makeHomeworkDemo();

		function HomeworkAnalysis({paper}) {
			const base="/edu/api/homework/sets/"+encodeURIComponent(paper.id);
			const [result]=useApi(base+"/review-insights?published_only=false",[paper.reviewed,paper.reviewed_score]);
			const [delivery]=useApi(base+"/delivery-status",[paper.received]);
			const [submissions]=useApi(base+"/submissions",[paper.received,paper.reviewing,paper.reviewed,paper.reviewed_score]);
			const byStudent=new Map((submissions.data?.items||[]).map(s=>[s.student_id,s]));
			const missing=new Set((delivery.data?.missing||[]).map(s=>s.id));
			const roster=submissions.data&&delivery.data?.students.map(s=>{
				const sub=byStudent.get(s.id),confirmed=sub?.grade_status==="confirmed";
				const status=confirmed?"已交 · 已确认":sub?.grade_status==="graded"?"已交 · 待教师确认":sub?"已交 · 待批改":
					missing.has(s.id)||!paper.received?"未交":delivery.data.assigned_at?"已收件 · 待录入":"待核对";
				return {...s,status,score:confirmed?sub.total_score+" / "+sub.max_score:"—",
					missed:confirmed?sub.grade.filter(g=>g.score<g.max).map(g=>g.no):[]};
			});
			return h(HomeworkCharts,{paper,report:result.data,roster,missing:delivery.data?.missing,error:result.error||delivery.error||submissions.error,loading:result.loading});
		}

		function HomeworkCharts({paper,report,roster,demo,missing,error,loading}) {
			const dialog=React.useRef(null),[detail,setDetail]=useState(null);
			const total=paper?.class_size||0,received=paper?.received||0,confirmed=report?.confirmed??paper?.reviewed??0;
			const percent=(v,m)=>m?(v*100/m).toFixed(1).replace(/\.0$/,"")+"%":"—";
			const missed=(report?.questions||[]).filter(q=>q.samples&&q.missed>0).sort((a,b)=>b.missed-a.missed||a.no-b.no);
			const names=roster?roster.filter(s=>s.status==="未交").map(s=>s.name):(missing||[]).map(s=>s.name);
			const unsubmitted=Math.max(0,total-received), rate=total?Math.min(100,received*100/total):0;
			const questions=paper?.questions||report?.questions||[];
			const detailQuestion=missed.find(q=>q.no===detail);
			const detailTitle=detail==="roster"?"全班提交明细":detail==="missing"?"未交学生":detail==="questions"?"作业内容":"第 "+detail+" 题详情";
			const missedNames=q=>(roster||[]).filter(s=>s.missed.includes(q.no)).map(s=>s.name);
			const drill=(id,label,preview,content,cls="",buttonClass="")=>h("div",{className:"hw-drill "+cls,key:id},
				h("button",{type:"button",className:buttonClass,"aria-label":label,"aria-haspopup":"dialog",onClick:()=>{setDetail(id);dialog.current.showModal();}},content),
				h("div",{className:"hw-drill-preview","aria-hidden":true},preview));
			return h("div",{className:"hw-report"},h(ErrorLine,{error}),
				h("section",{className:"hw-rpt-card hw-rpt-completion"},
					h("div",{className:"hw-rpt-cap"},h("h3",null,"整体作业完成情况"),demo&&h("span",{className:"hw-sample-label"},"课堂练习")),
					h("p",{className:"hw-rpt-context"},[paper?.class_name,paper?.subject,paper?.scope].filter(Boolean).join(" · ")||"暂无已发布作业"),
					h("div",{className:"hw-class-figure"},
						h("div",{className:"hw-ring-wrap"},
							h("svg",{className:"hw-completion-ring",viewBox:"0 0 240 240",role:"img","aria-label":"提交率 "+percent(received,total)+"，已交 "+received+" 人，未交 "+unsubmitted+" 人"},
								h("circle",{cx:120,cy:120,r:100,fill:"none",stroke:"var(--hw-edge)",strokeWidth:21}),
								total>0&&h("g",{transform:"rotate(-90 120 120)"},h("circle",{cx:120,cy:120,r:100,fill:"none",stroke:"var(--hw-submitted)",strokeWidth:21}),
									unsubmitted>0&&h("circle",{cx:120,cy:120,r:100,pathLength:100,fill:"none",stroke:"var(--hw-outstanding)",strokeWidth:21,strokeDasharray:(100-rate)+" "+rate,strokeDashoffset:-rate}))),
							h("div",{className:"hw-ring-center","aria-hidden":"true"},h("strong",null,percent(received,total)),h("span",null,"提交率"))),
						h("div",{className:"hw-ring-legend"},[["已交",received,"received"],["未交",unsubmitted,"missing"]].map(([label,n,key])=>h("div",{key},
							h("span",{className:"hw-ring-label"},h("i",{"data-status":key}),label),h("b",null,n,h("small",null," 人")))))),
					h("div",{className:"hw-class-note"},h("span",null,"应交 ",h("b",null,total+" 人")),h("span",null,"已确认评分 ",h("b",null,confirmed+" 人"))),
					h("div",{className:"hw-rpt-names"},h("div",{className:"hw-rpt-cap"},h("h4",null,"未交学生"),h("small",null,unsubmitted+" 人")),
						names.length?drill("missing","查看未交学生名单",names.join("、"),h(React.Fragment,null,
							names.slice(0,4).map((name,i)=>h("span",{className:"hw-missing-name",key:i},name)),names.length>4&&h("span",null,"…")),"","hw-missing-list"):
							h("p",{className:"hw-missing-list"},paper&&total&&!unsubmitted?"全班已交齐":unsubmitted?"暂未取得未交名单":"暂无名单")),
					paper&&drill("roster","查看全班提交明细","应交 "+total+" 人 · 已交 "+received+" 人 · 未交 "+unsubmitted+" 人",h(React.Fragment,null,"查看全班提交明细",h("small",null,total+" 人 ›")),"hw-rpt-roster")),
				h("section",{className:"hw-rpt-card hw-rpt-mistakes"},h("div",{className:"hw-rpt-cap"},h("h3",null,"易错题与相关知识点"),questions.length>0&&drill("questions","查看作业内容",questions[0].stem,"查看作业内容 ›")),
					h("small",{className:"hw-rpt-context"},confirmed+" 份已确认"),
					missed.length?h("div",{className:"hw-rpt-errors"},missed.map(q=>drill(q.no,"查看第 "+q.no+" 题详情",q.stem+"\n参考答案　"+(q.answer||"未填写"),h(React.Fragment,null,
						h("span",{className:"hw-rpt-qno"},"第 "+q.no+" 题"),
						h("span",{className:"hw-rpt-error-main"},h("strong",null,q.knowledge_point||"未标注知识点"),h("span",{className:"hw-rpt-track","aria-hidden":"true"},h("i",{style:{width:Math.min(100,100*q.missed/q.samples)+"%"}}))),
						h("span",{className:"hw-rpt-error-n"},h("b",null,q.missed+" 人失分"),h("small",null,percent(q.missed,q.samples)+" · 详情 ›")))))):
						h("p",{className:"hw-chart-empty"},loading?"正在读取评分…":error?"评分暂时无法读取。":confirmed?"已确认作答均获满分。":"教师确认评分后显示易错题。")),
				h("dialog",{ref:dialog,className:"hw-rpt-dialog","aria-label":detailTitle,onClose:()=>setDetail(null)},
					h("header",null,h("h3",null,detailTitle),h("button",{type:"button",className:"edu-btn edu-btn-sm",onClick:()=>dialog.current.close()},"返回分析")),
					h("div",{className:"hw-rpt-detail"},
						detail==="roster"&&(roster?.length?h("div",{className:"hw-rpt-table"},h("table",null,h("thead",null,h("tr",null,["学生","状态","得分 / 满分"].map(t=>h("th",{key:t},t)))),
							h("tbody",null,roster.map(s=>h("tr",{key:s.id},h("th",{scope:"row"},s.name),h("td",null,s.status),h("td",null,s.score)))))):h("p",null,error||(!roster?"正在读取名单…":"暂无学生记录"))),
						detail==="missing"&&h("p",null,names.join("、")),
						detail==="questions"&&questions.map(q=>h("section",{key:q.no},h("h4",null,"第 "+q.no+" 题"),h("p",null,q.stem),h("p",null,"参考答案　"+(q.answer||"未填写")+"\n知识点　"+(q.knowledge_point||"未标注")))),
						detailQuestion&&h(React.Fragment,null,h("h4",null,detailQuestion.knowledge_point||"未标注知识点"),h("p",null,detailQuestion.stem),h("p",null,"参考答案　"+(detailQuestion.answer||"未填写")),
							h("h4",null,"失分学生 · "+detailQuestion.missed+" 人"),h("p",null,missedNames(detailQuestion).join("、")||error||(!roster?"正在读取名单…":"暂无对应学生记录"))))));
		}

		function HomeworkTab() {
			const [section,setSection]=useState("publish"),[target,setTarget]=useState("");
			const [desk,refresh]=useApi("/edu/api/homework/desk"),[who]=useApi("/edu/api/whoami");
			const [demo,setDemo]=useState(true);
			const shell=React.useRef(null),press=React.useRef(null);
			useEffect(()=>{if(section==="publish")return;const t=setInterval(()=>{if(!document.hidden)refresh();},12000);return ()=>clearInterval(t);},[section]);
			const papers=(desk.data?.items||[]).filter(p=>p.document_kind!=="exam"&&paperStage(p)==="history");
			const paper=papers.find(p=>p.id===target)||papers[0];
			const showAnalysis=id=>{setTarget(id);setDemo(false);setSection("insights");refresh();shell.current.scrollTop=0;};
			const account=who.data?.teacher?.account,school=who.data?.school?.code;
			return h("div",{className:"edu-hw-shell hw-studio"},h("div",{className:"hw-scroll",ref:shell},h("main",{className:"hw-content"},
				section==="publish" ? account&&school?h(HomeworkPublish,{key:school+account,cacheKey:"edu-homework-manual:"+JSON.stringify([school,account]),onSent:id=>{setTarget(id);refresh();}}):h("p",null,who.error||"正在读取教师身份…"):
					h(React.Fragment,null,h(ErrorLine,{error:desk.error}),h("label",{className:"hw-paper-select"},section==="insights"?"选择作业":"已发布作业",h("select",{className:"edu-select",disabled:section==="grade"&&!papers.length,value:section==="insights"&&demo?"analysis-demo":paper?.id||"",onChange:e=>{const id=e.target.value;if(section==="insights")setDemo(id==="analysis-demo");if(id!=="analysis-demo")setTarget(id);}},
						section==="insights"&&h("option",{value:"analysis-demo"},"有理数运算 · 单元练习"),!papers.length&&h("option",{value:""},desk.loading?"正在读取…":"暂无已发布作业"),papers.map(p=>h("option",{value:p.id,key:p.id},paperLabel(p))))),
						section==="grade"?(paper?h(HomeworkGradeReview,{key:paper.id,target:paper,onChanged:refresh,onAnalysis:showAnalysis}):h(React.Fragment,null,h(StudioIntakeChoices,{}),h("section",{className:"edu-card hw-panel"},h("h3",null,"教师复审"),h("p",{className:"hw-small"},desk.loading?"正在读取作业…":"暂无已发布作业。")))):
						demo?h(HomeworkCharts,{key:"analysis-demo",...homeworkDemo}):paper?h(HomeworkAnalysis,{key:paper.id,paper}):h(HomeworkCharts,{})))),
				h("nav",{className:"hw-footer","aria-label":"作业子页"},h("div",{className:"hw-pages hw-dock"},Object.entries(studioSections).map(([key,label])=>h("button",{
					key,type:"button","aria-current":key===section?"page":undefined,
					onPointerDown:e=>{if(e.isPrimary&&e.button===0){press.current=[e.clientX,e.clientY];e.currentTarget.setPointerCapture(e.pointerId);}},
					onPointerCancel:()=>{press.current=null;},onClick:e=>{
						const start=press.current;press.current=null;
						if(e.detail&&start&&Math.hypot(e.clientX-start[0],e.clientY-start[1])>8)return;
						if(key==="insights"&&section==="grade"&&paper){showAnalysis(paper.id);return;}
						setSection(key);refresh();shell.current.scrollTop=0;
					}
				},label)))));
		}

		// ---------- 班级与课表 ----------

		function ClassTab() {
			const [list, refreshList] = useApi("/edu/api/org/classes");
			const [selected, setSelected] = useState("");
			const [week, refreshWeek] = useApi(selected ? "/edu/api/org/classes/" + selected + "/timetable" : "/edu/api/org/classes/0000/timetable", [selected]);
			const [myWeek] = useApi("/edu/api/org/my-week?days=5");
			const [form, setForm] = useState({ name: "", grade: "", student_count: "" });
			const [slot, setSlot] = useState({ weekday: "1", period: "1", subject: "", room: "", force: false });
			const [error, setError] = useState("");

			const items = (list.data && list.data.items) || [];
			const days = (week.data && week.data.weekdays) || [];
			const myDays = (myWeek.data && myWeek.data.days) || [];

			const create = async () => {
				setError("");
				try {
					await api("POST", "/edu/api/org/classes", { name: form.name, grade: form.grade, student_count: Number(form.student_count || 0) });
					setForm({ name: "", grade: "", student_count: "" });
					refreshList();
				} catch (failure) { setError(failure.message); }
			};
			const saveSlot = async () => {
				setError("");
				try {
					const result = await api("POST", "/edu/api/org/classes/" + selected + "/timetable", {
						weekday: Number(slot.weekday),
						period: Number(slot.period),
						subject: slot.subject,
						room: slot.room,
						force: slot.force,
					});
					if (result && result.conflict) { setError(result.message + "（勾选强制替换后再保存）"); setSlot({ ...slot, force: true }); return; }
					setSlot({ ...slot, subject: "", room: "", force: false });
					refreshWeek();
				} catch (failure) { setError(failure.message); }
			};

			return h("div", { className: "edu-cols" },
				h("div", { className: "edu-col" },
					h("div", { className: "edu-card" },
						h("h3", null, "班级"),
						h(ErrorLine, { error: list.error }),
						h("ul", { className: "edu-list" }, items.map((klass) =>
							h("li", { key: klass.id },
								h("button", { className: "edu-item", "data-active": selected === klass.id ? "true" : "false", onClick: () => { setSelected(klass.id); setError(""); } },
									klass.name,
									h("span", { className: "edu-tag" }, klass.student_count + " 人"),
									h("span", { className: "edu-tag" }, "课表 " + klass.slot_count)))))),
					h("div", { className: "edu-card" },
						h("h3", null, "新建班级"),
						h("div", { className: "edu-row" },
							h("input", { className: "edu-input", placeholder: "班级名", value: form.name, onChange: (event) => setForm({ ...form, name: event.target.value }) }),
							h("input", { className: "edu-input", placeholder: "年级", value: form.grade, onChange: (event) => setForm({ ...form, grade: event.target.value }) }),
							h("input", { className: "edu-input", type: "number", placeholder: "人数", value: form.student_count, onChange: (event) => setForm({ ...form, student_count: event.target.value }) }),
							h("button", { className: "edu-btn edu-btn-primary", onClick: create }, "创建"))),
					h("div", { className: "edu-card" },
						h("h3", null, "我的课（未来五天）"),
						h("ul", { className: "edu-list" }, myDays.map((day) =>
							h("li", { key: day.date, className: "edu-item", style: { cursor: "default" } },
								day.label + " · " + day.slots.length + " 节",
								h("div", { className: "edu-meta" }, day.slots.map((entry) => entry.period + "." + entry.subject).join("  "))))) )),
				h("div", { className: "edu-col" },
					selected
						? h("div", { className: "edu-card" },
							h("h3", null, "周课表"),
							h(ErrorLine, { error: error || week.error }),
							h("div", { className: "edu-slot" },
								h("div", null),
								days.map((day) => h("div", { key: day.day, className: "edu-meta" }, day.label)),
								days.map((day) =>
									h("div", { key: "p" + day.day, style: { display: "contents" } },
										h("div", { className: "edu-meta" }, "第 1–8 节"),
										h("div", { className: "edu-cell", style: { gridColumn: "span 5" } },
											day.slots.length === 0 ? h("span", { className: "edu-meta" }, "无") :
												day.slots.map((entry) => h("span", { key: entry.period, style: { marginRight: "8px" } }, entry.period + "." + entry.subject)))))),
							h("div", { className: "edu-row", style: { marginTop: "10px" } },
								h("select", { className: "edu-select", value: slot.weekday, onChange: (event) => setSlot({ ...slot, weekday: event.target.value }) },
									[1, 2, 3, 4, 5].map((day) => h("option", { key: day, value: String(day) }, "周" + "一二三四五"[day - 1]))),
								h("input", { className: "edu-input", type: "number", placeholder: "节次", value: slot.period, onChange: (event) => setSlot({ ...slot, period: event.target.value }) }),
								h("input", { className: "edu-input", placeholder: "学科", value: slot.subject, onChange: (event) => setSlot({ ...slot, subject: event.target.value }) }),
								h("input", { className: "edu-input", placeholder: "教室", value: slot.room, onChange: (event) => setSlot({ ...slot, room: event.target.value }) }),
								h("button", { className: "edu-btn", onClick: saveSlot }, slot.force ? "强制保存" : "落一格")))
						: h("div", { className: "edu-card" }, h(Empty, { text: "选择班级查看与编辑课表" }))));
		}

		// ---------- 班级育人 ----------

		const EMOJIS = ["👍", "🌹", "🤝", "🙏", "💪", "😄", "😁", "😂", "🤣", "🐶"];
		const COMMUNICATION_EMOJIS = [["🌹", "玫瑰"], ["😁", "呲牙"], ["🙏", "抱拳"], ["🤝", "握手"], ["👍", "点赞"], ["💪", "加油"], ["😊", "微笑"], ["🎉", "庆祝"]];
		const WRITING_STYLES = ["日常沟通", "教学反思", "会议记录", "评语"];

		function WritingPolishCard() {
			const [text, setText] = useState("");
			const [style, setStyle] = useState("日常沟通");
			const [result, setResult] = useState("");
			const [busy, setBusy] = useState(false);
			const [message, setMessage] = useState("");

			const importFile = async (event) => {
				const file = event.target.files && event.target.files[0];
				event.target.value = "";
				if (!file) return;
				if (file.size > 20 * 1024 * 1024) { setMessage("文件不能超过 20MB"); return; }
				setMessage("");
				try {
					const encoded = await new Promise((resolve, reject) => {
						const reader = new FileReader();
						reader.onload = () => resolve(String(reader.result || "").split(",")[1] || "");
						reader.onerror = () => reject(new Error("文件读取失败"));
						reader.readAsDataURL(file);
					});
					const imported = await api("POST", "/edu/api/knowledge/import-file", { filename: file.name, data: encoded, target });
					setText(imported.body || "");
				} catch (failure) { setMessage(failure.message); }
			};

			const polish = async () => {
				setMessage("");
				setBusy(true);
				try {
					const payload = await api("POST", "/edu/api/writing/polish", { text, style });
					setResult(payload.text || "");
				} catch (failure) { setMessage(failure.message); }
				finally { setBusy(false); }
			};

			return h("div", { className: "edu-card" },
				h("h3", null, "文稿润色"),
				h("p", { className: "edu-meta", style: { margin: "0 0 8px" } }, "上传或粘贴会议记录、教学反思、评语，再选择语气。"),
				h("textarea", { className: "edu-input", style: { width: "100%", minHeight: "96px", resize: "vertical" }, placeholder: "粘贴需要润色的文稿", value: text, onChange: (event) => setText(event.target.value) }),
				h("div", { className: "edu-row", style: { marginTop: "8px" } },
					h("select", { className: "edu-select", value: style, onChange: (event) => setStyle(event.target.value) },
						WRITING_STYLES.map((item) => h("option", { key: item, value: item }, item))),
					h("label", { className: "edu-btn edu-btn-sm", style: { cursor: "pointer" } },
						"上传文稿",
						h("input", { type: "file", accept: ".txt,.md,.docx,.pdf", style: { display: "none" }, onChange: importFile })),
					h("button", { className: "edu-btn edu-btn-primary", disabled: busy || text.trim().length < 10, onClick: polish }, busy ? "润色中…" : "开始润色")),
				message ? h("p", { className: "edu-error" }, message) : null,
				result
					? h("div", { className: "edu-writing-result" },
						h("textarea", { className: "edu-input", style: { width: "100%", minHeight: "120px", resize: "vertical" }, value: result, onChange: (event) => setResult(event.target.value) }),
						h("div", { className: "edu-row", style: { marginTop: "6px" } },
							h("button", { className: "edu-btn edu-btn-sm", onClick: async () => { try { await navigator.clipboard.writeText(result); setMessage("已复制"); } catch (failure) { setMessage(failure.message); } } }, "复制")))
					: null);
		}

		function ParentCommunicationCard({ studentId, classId, studentName }) {
			const [prompt, setPrompt] = useState("");
			const [draft, setDraft] = useState("");
			const [message, setMessage] = useState("");
			const [busy, setBusy] = useState(false);
			const [emojiOpen, setEmojiOpen] = useState(false);
			const [listening, setListening] = useState(false);

			const startVoice = () => {
				const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
				if (!Recognition) { setMessage("当前环境不支持语音输入，请检查系统麦克风权限"); return; }
				try {
					const recognition = new Recognition();
					recognition.lang = "zh-CN";
					recognition.interimResults = false;
					recognition.continuous = false;
					recognition.onresult = (event) => {
						const text = Array.from(event.results || []).map((item) => item[0] && item[0].transcript || "").join("");
						if (text) setDraft((current) => (current ? current + text : text));
					};
					recognition.onerror = (event) => setMessage("语音输入失败：" + (event.error || "未知错误"));
					recognition.onend = () => setListening(false);
					recognition.start();
					setListening(true);
				} catch (failure) { setListening(false); setMessage(failure.message); }
			};

			const generate = async () => {
				setMessage("");
				setBusy(true);
				setMessage("正在调用家长沟通技能…");
				try {
					const result = await api("POST", "/edu/api/class-edu/students/" + studentId + "/communication-draft", { prompt: prompt.trim() });
					setDraft(result.draft || "");
					setMessage("已由 parent-communication 技能生成草稿，请核对后外发");
				} catch (failure) { setMessage(failure.message); }
				finally { setBusy(false); }
			};

			const send = async () => {
				setMessage("");
				try {
					const result = await api("POST", "/edu/api/class-edu/students/" + studentId + "/parent-messages", { title: "学情沟通", body: draft });
					setMessage(result.note || "已记录");
				} catch (failure) { setMessage(failure.message); }
			};

			const insertEmoji = (emoji) => setDraft((current) => (current ? current + emoji : emoji));

			return h("div", { className: "edu-comm-shell" },
				h("div", { className: "edu-card edu-comm-card" },
					h("div", { className: "edu-comm-head" },
						h("div", null,
								h("h3", { style: { margin: "2px 0 4px" } }, "和 " + (studentName || "家长") + " 沟通"),
							h("p", { className: "edu-meta", style: { margin: 0 } }, "草稿由 parent-communication 技能生成，确认后才会外发")),
						h("span", { className: "edu-tag" }, studentName || "学生")),
					h("div", { className: "edu-comm-thread", role: "log", "aria-label": "沟通草稿" },
						h("div", { className: "edu-comm-day" }, "今天"),
						prompt.trim() ? h("div", { className: "edu-comm-bubble edu-comm-bubble-teacher" }, "沟通方向：" + prompt) : null,
						draft.trim()
							? h("div", { className: "edu-comm-bubble edu-comm-bubble-teacher" }, draft)
							: h("div", { className: "edu-comm-hint" }, "先写一句沟通方向，或直接点“自动生成草稿”。")),
					h("label", { className: "edu-comm-direction" },
						h("span", null, "本次沟通方向（可选）"),
						h("textarea", { className: "edu-input", rows: 2, placeholder: "例如：重点说订正习惯，语气温和一些", value: prompt, onChange: (event) => setPrompt(event.target.value) })),
					h("div", { className: "edu-comm-composer" },
						h("textarea", {
							className: "edu-input edu-comm-input",
							rows: 6,
							placeholder: "输入要发给家长的话，生成后可以继续修改…",
							value: draft,
							onChange: (event) => setDraft(event.target.value),
						}),
						h("div", { className: "edu-comm-tools" },
							h("button", { type: "button", className: "edu-icon-btn", title: "插入沟通表情", "aria-label": "插入沟通表情", "data-active": emojiOpen ? "true" : "false", onClick: () => setEmojiOpen(!emojiOpen) }, "☺"),
							h("button", { type: "button", className: "edu-icon-btn", title: "语音输入", "aria-label": "语音输入", "data-active": listening ? "true" : "false", onClick: startVoice }, "🎙"),
							h("span", { className: "edu-meta" }, listening ? "正在听…" : "可插入玫瑰、呲牙、抱拳、握手等表情")),
						emojiOpen
							? h("div", { className: "edu-comm-emoji" }, COMMUNICATION_EMOJIS.map(([emoji, label]) =>
								h("button", { type: "button", key: label, className: "edu-comm-emoji-btn", title: label, onClick: () => insertEmoji(emoji) },
									h("span", { className: "edu-comm-emoji-glyph" }, emoji),
									h("span", { className: "edu-comm-emoji-label" }, label))))
							: null,
						h("div", { className: "edu-comm-actions" },
							h("button", { className: "edu-btn", disabled: busy || !studentId || !classId, onClick: generate }, busy ? "家长沟通技能生成中…" : "自动生成草稿"),
							h("button", { className: "edu-btn edu-btn-primary", disabled: !draft.trim(), onClick: send }, "确认外发家长"))),
					message ? h("p", { className: "edu-meta", style: { margin: "2px 0 0", textAlign: "center" } }, message) : null));
		}

		// 学生自评量表：D5 情意态度改由学生自陈（学期初/期末各一次），教师端只负责「发起 + 看进度」，
		// 不再逐人打分。量表题目与学段分档在后端 survey_defs，前端这里只做轮次管理。
		function SurveyLaunchPanel({ classId }) {
			const [rounds, setRounds] = useState([]);
			const [message, setMessage] = useState("");
			const [busy, setBusy] = useState(false);
			const load = async () => {
				if (!classId) return;
				try {
					const data = await api("GET", "/edu/api/analysis/survey-rounds?class_id=" + encodeURIComponent(classId));
					setRounds((data && data.items) || []);
				} catch (failure) { setMessage(failure.message); }
			};
			React.useEffect(() => { load(); }, [classId]);
			const create = async () => {
				if (!classId) return;
				setBusy(true); setMessage("");
				try {
					await api("POST", "/edu/api/analysis/survey-rounds", { class_id: classId, name: "学情自评", term: "" });
					await load();
					setMessage("已发起学生自评量表");
				} catch (failure) { setMessage(failure.message); }
				finally { setBusy(false); }
			};
			const copy = async (url) => {
				try { await navigator.clipboard.writeText(url); setMessage("已复制量表链接"); }
				catch (ignored) { setMessage("量表链接：" + url); }
			};
			return h("div", { className: "edu-survey-panel" },
				h("p", { className: "edu-meta" }, "D5 情意态度改由学生自评（学期初/期末各一次），教师无需逐人打分。"),
				h("button", { className: "edu-btn edu-btn-primary", disabled: busy || !classId, onClick: create }, busy ? "发起中…" : "＋ 发起学生自评"),
				rounds.length === 0
					? h("p", { className: "edu-meta", style: { marginTop: "8px" } }, "还没有量表轮次，点击上方按钮发起。")
					: h("div", { className: "edu-survey-list" }, rounds.map((round) =>
						h("div", { key: round.id, className: "edu-survey-item" },
							h("div", { className: "edu-row", style: { justifyContent: "space-between" } },
								h("span", null, round.name || "学情自评"),
								h("span", { className: "edu-meta" }, "已填 " + round.filled + " / " + round.total)),
							h("div", { className: "edu-row", style: { gap: "8px", marginTop: "4px" } },
								h("input", { className: "edu-input", readOnly: true, value: round.url, style: { flex: 1, fontSize: "12px" } }),
								h("button", { className: "edu-btn edu-btn-sm", onClick: () => copy(round.url) }, "复制"))))),
				message ? h("p", { className: "edu-meta", style: { marginTop: "8px" } }, message) : null);
		}

		const DEMO_DIMENSION_NAMES = ["知识掌握", "认知与能力", "学业表现与趋势", "学习行为与投入", "情意态度", "风险与预警"];

		/** 六维展示：D1–D5 是可比分数雷达；D6 是风险等级，不画成 0–100 分。 */
		function RadarChart({ dimensions, compact = false }) {
			const raw = Array.isArray(dimensions) ? dimensions : [];
			const [activeIndex, setActiveIndex] = React.useState(0);
			const scoredNames = DEMO_DIMENSION_NAMES.slice(0, 5);
			const items = scoredNames.map((name, index) => {
				const key = "D" + (index + 1);
				const found = raw.find((entry) => String(entry.key || "").toUpperCase() === key)
					|| raw.find((entry) => entry.name === name)
					|| raw.find((entry) => String(entry.name || "").includes(name))
					|| raw[index];
				return { key, name, value: found ? found.value : null, conf: found ? found.conf : null, note: found ? found.note : "", detail: found ? found.detail : null };
			});
			const d6 = raw.find((entry) => String(entry.key || "").toUpperCase() === "D6")
				|| raw.find((entry) => entry.name === "风险与预警");
			const riskLevel = d6 && d6.detail && d6.detail.risk_level ? String(d6.detail.risk_level) : "未计算";
			const riskHits = d6 && d6.detail && Array.isArray(d6.detail.risk) ? d6.detail.risk : [];
			const hasScored = items.some((item) => item.value !== null && item.value !== undefined);
			if (!hasScored) {
				return h("div", { className: "edu-radar-empty" }, "还没有可计算的 D1–D5 量化数据");
			}
			const width = 760;
			const height = 540;
			const cx = 380;
			const cy = 250;
			const radius = 160;
			const labelDistance = 82;
			const angle = (index) => -Math.PI / 2 + (index * Math.PI * 2) / 5;
			const point = (index, ratio) => {
				const a = angle(index);
				return [cx + Math.cos(a) * radius * ratio, cy + Math.sin(a) * radius * ratio];
			};
			const polygon = (ratio) => items.map((_item, index) => point(index, ratio).join(",")).join(" ");
			const values = items.map((item) => (item.value === null || item.value === undefined ? 0 : Math.max(0, Math.min(100, Number(item.value)))));
			const area = items.map((_item, index) => point(index, values[index] / 100).join(",")).join(" ");
			const chart = h("svg", { viewBox: "0 0 " + width + " " + height, role: "img", "aria-label": "D1-D5 学情雷达图" },
					[0.2, 0.4, 0.6, 0.8, 1].map((ratio) => h("polygon", { key: "g" + ratio, className: "edu-radar-grid", points: polygon(ratio) })),
					items.map((_item, index) => {
						const [x, y] = point(index, 1);
						return h("line", { key: "a" + index, className: "edu-radar-axis", x1: cx, y1: cy, x2: x, y2: y });
					}),
					h("polygon", { className: "edu-radar-area", points: area }),
					items.map((_item, index) => {
						const [x, y] = point(index, values[index] / 100);
						return h("circle", { key: "d" + index, className: "edu-radar-dot", cx: x, cy: y, r: 3.2 });
					}),
					items.map((item, index) => {
						const a = angle(index);
						const lx = cx + Math.cos(a) * (radius + labelDistance);
						const ly = cy + Math.sin(a) * (radius + labelDistance);
						const anchor = Math.abs(Math.cos(a)) < 0.2 ? "middle" : Math.cos(a) > 0 ? "start" : "end";
						const valueText = item.value === null || item.value === undefined ? "—" : String(Math.round(Number(item.value)));
						return h("g", { key: "l" + index },
							h("text", { className: "edu-radar-label", x: lx, y: ly - 2, textAnchor: anchor }, item.name),
							h("text", { className: "edu-radar-value", x: lx, y: ly + 18, textAnchor: anchor }, valueText));
					}));
			if (compact) return h("div", { className: "edu-radar", style: { flexDirection: "column", alignItems: "center" } }, chart);
			return h("div", { className: "edu-radar", style: { flexDirection: "column", alignItems: "center" } }, chart,
				h("div", { style: { display: "grid", width: "100%", gridTemplateColumns: "repeat(auto-fit, minmax(118px, 1fr))", gap: "6px", marginTop: "8px" } },
					items.map((item, index) => h("button", {
						type: "button", key: item.key,
						className: "edu-radar-dim",
						"data-active": index === activeIndex ? "true" : "false",
						onClick: () => setActiveIndex(index), onMouseEnter: () => setActiveIndex(index), onFocus: () => setActiveIndex(index),
						style: { border: "1px solid " + (index === activeIndex ? "#171717" : "#e7e7e3"), background: index === activeIndex ? "#f7f7f5" : "#fff", borderRadius: "10px", padding: "8px 9px", textAlign: "left", cursor: "pointer", display: "flex", flexDirection: "column", gap: "2px" },
					},
						h("span", { style: { fontSize: "10.5px", color: "#77766f", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" } }, item.name),
						h("span", { style: { display: "flex", alignItems: "baseline", justifyContent: "space-between", gap: "4px" } },
							h("b", { style: { fontSize: "16px", fontWeight: 600, color: "#171717" } }, item.value == null ? "—" : String(Math.round(Number(item.value)))),
							h("small", { style: { fontSize: "9.5px", color: "#a3a29b" } }, item.conf == null ? "" : "置信 " + item.conf))))),
				items[activeIndex] ? h("div", { style: { marginTop: "8px", padding: "9px 11px", borderRadius: "10px", background: "#f7f7f5", color: "#5c5c5a", fontSize: "12px", lineHeight: 1.5 } },
					h("b", { style: { fontWeight: 600, color: "#171717" } }, items[activeIndex].name + "："),
					" " + (items[activeIndex].note || (items[activeIndex].detail && items[activeIndex].detail.risk && items[activeIndex].detail.risk.length ? items[activeIndex].detail.risk.join("；") : "该维度暂无补充说明。"))) : null,
				h("div", { className: "edu-radar-risk", style: { display: "flex", flexWrap: "wrap", alignItems: "baseline", justifyContent: "center", gap: "8px", fontSize: "14px", marginTop: "-4px" } },
					h("span", { style: { color: "var(--edu-muted, #6b7280)" } }, "D6 风险与预警"),
					h("b", null, riskLevel),
					riskHits.length ? h("small", { style: { color: "var(--edu-muted, #6b7280)" } }, riskHits.join("；")) : null));
		}

		function SixDimensionCard({ classId, studentId, studentName }) {
			const [report, setReport] = useState(null);
			const [message, setMessage] = useState("");
			const [target, setTarget] = useState("");
			const [reportFile, setReportFile] = useState(null);
			const [reportPreview, setReportPreview] = useState(null);
			const [month, setMonth] = useState(new Date().toISOString().slice(0, 7));

			const loadReport = async () => {
				setMessage("");
				try {
					const data = await api("GET", "/edu/api/analysis/students/" + studentId + "/six-dimension");
					const dims = (data && data.dimensions) || [];
										setReport(data);
					try { const current = await api("GET", "/edu/api/analysis/students/" + studentId + "/target"); if (current.target_score !== null) setTarget(String(current.target_score)); }
					catch (ignored) { /* 没有目标值时留空 */ }
				} catch (failure) { setMessage(failure.message); }
			};

			React.useEffect(() => {
				setReport(null);
				setReportFile(null);
				setReportPreview(null);
				setTarget("");
				setMessage("");
				if (studentId) loadReport();
			}, [studentId, month]);
			React.useEffect(() => {
				setReportFile(null);
				if (!studentId || !month) return undefined;
				let alive = true;
				fetch("/edu/api/analysis/students/" + studentId + "/report/file?month=" + encodeURIComponent(month))
					.then(async (response) => {
						if (!response.ok || !alive) return;
						const blob = await response.blob();
						if (alive) setReportFile({ blob, name: "学情分析报告_" + (studentName || "学生") + "_" + month + ".docx" });
					})
					.catch(() => { /* 还没有生成过报告 */ });
				return () => { alive = false; };
			}, [studentId, month]);

			const saveTargetScore = async (value) => {
				setMessage("");
				try {
					await api("POST", "/edu/api/analysis/students/" + studentId + "/target", { target_score: value });
					setTarget(String(value));
					setMessage("已保存目标分 " + value);
				} catch (failure) { setMessage(failure.message); }
			};

			const saveSnapshot = async () => {
				setMessage("");
				try {
					await api("POST", "/edu/api/analysis/snapshots", { class_id: classId });
					await loadReport();
					setMessage("已保存本期快照");
				} catch (failure) { setMessage(failure.message); }
			};

			const downloadReport = async () => {
				setMessage("");
				try {
					const response = await fetch("/edu/api/analysis/students/" + studentId + "/report", {
						method: "POST",
						headers: { "Content-Type": "application/json" },
						body: JSON.stringify({ month }),
					});
					if (!response.ok) throw new Error("生成报告失败：" + response.status);
					const blob = await response.blob();
					const name = "学情分析报告_" + (studentName || "学生") + "_" + month + ".docx";
					setReportFile({ blob, name });
					setMessage("学情分析报告已生成");
				} catch (failure) { setMessage(failure.message); }
			};


			const saveReportFile = async () => {
				if (!reportFile) return;
				try {
					const result = await saveFileToDisk({ name: reportFile.name, mediaType: "application/vnd.openxmlformats-officedocument.wordprocessingml.document", read: async () => reportFile.blob });
					setMessage(result && result.status === "saved" ? "报告已保存：" + (result.path || reportFile.name) : result && result.status === "cancelled" ? "已取消保存" : "报告已开始下载");
				} catch (failure) { setMessage(failure.message); }
			};

			const previewReport = async () => {
				setReportPreview({ pages: 0, loading: true, message: "" });
				try {
					const info = await api("GET", "/edu/api/analysis/students/" + studentId + "/report/pages");
					setReportPreview({ pages: info.count || 0, loading: false, message: "" });
				} catch (failure) { setReportPreview({ pages: 0, loading: false, message: failure.message }); }
			};


			const dimensions = (report && report.dimensions) || [];
			const hasDimension = dimensions.some((item) => item.value !== null && item.value !== undefined);

			return h("div", { className: "edu-card edu-analysis-card" },
				h("div", { className: "edu-row", style: { justifyContent: "space-between", alignItems: "center", marginBottom: "10px" } },
					h("h3", { style: { margin: 0 } }, "学情分析" + (studentName ? " · " + studentName : "")),
					h("input", { className: "edu-input", type: "month", value: month, onChange: (event) => setMonth(event.target.value), style: { maxWidth: "136px", padding: "5px 8px", fontSize: "12px" } })),
				h(RadarChart, { dimensions }),
				hasDimension ? null : h("p", { className: "edu-meta", style: { margin: "8px 0 0" } }, "维度数据在成绩、作业与课堂记录积累后自动出现；缺数据的维度不补默认分。"),
				h("div", { className: "edu-row", style: { marginTop: "12px" } },
					h("span", { className: "edu-meta" }, "目标分"),
					[60, 70, 80, 85, 90].map((value) => h("button", {
						type: "button", key: value, className: "edu-quiz-opt edu-target-opt",
						"data-active": String(target) === String(value) ? "true" : "false",
						onClick: () => saveTargetScore(value),
					}, value + " 分"))),
				reportFile
					? h("div", { className: "edu-report-file", style: { marginTop: "12px" } },
						h("span", { className: "edu-report-glyph" }, "W"),
						h("div", { className: "edu-report-main", title: reportFile.name },
							h("div", null, reportFile.name),
							h("div", { className: "edu-meta" }, "学情分析报告 · " + Math.max(1, Math.round(reportFile.blob.size / 1024)) + " KB")),
						h("button", { className: "edu-btn edu-btn-sm", onClick: previewReport }, "预览"),
						h("button", { className: "edu-btn edu-btn-sm edu-btn-primary", onClick: saveReportFile }, "下载"))
					: null,
				reportPreview
					? ReactDOM.createPortal(h("div", { className: "edu-preview-modal" },
						h("div", { className: "edu-row", style: { justifyContent: "space-between" } },
							h("h4", null, "学情分析报告"),
							h("button", { className: "edu-btn edu-btn-sm", onClick: () => setReportPreview(null) }, "关闭")),
						reportPreview.loading ? h("p", { className: "edu-meta" }, "加载中…") : null,
						reportPreview.message ? h("p", { className: "edu-error" }, reportPreview.message) : null,
						h("div", { style: { maxHeight: "70vh", overflow: "auto", padding: "10px", background: "#f4f5f7" } },
							Array.from({ length: reportPreview.pages || 0 }, (_unused, index) => {
								const pageNo = index + 1;
								return h("div", { key: pageNo, style: { margin: "10px auto", maxWidth: "900px", background: "#fff", border: "1px solid rgba(128,128,128,.22)", borderRadius: "8px", overflow: "hidden" } },
									h("img", { src: "/edu/api/analysis/students/" + studentId + "/report/pages/" + pageNo, alt: "第 " + pageNo + " 页", style: { width: "100%", display: "block" } }));
							}))), document.body)
					: null,
				h("button", { className: "edu-btn edu-btn-primary edu-report-generate", disabled: !studentId, onClick: downloadReport },
					"生成学情分析报告"),
				message ? h("p", { className: "edu-meta", role: "status", style: { marginTop: "8px" } }, message) : null);
		}

		function ClassActivityCard({ classId }) {
			const [feed, refresh] = useApi(classId ? "/edu/api/class-edu/activity?class_id=" + classId : "/edu/api/class-edu/activity?class_id=0000");
			const items = (feed.data && feed.data.items) || [];
			return h("div", { className: "edu-card" },
				h("h3", null, "班级动态"),
				items.length === 0 ? h(Empty, { text: "还没有班级动态" }) : null,
				h("ul", { className: "edu-list" }, items.map((item) =>
					h("li", { key: item.id, className: "edu-item", style: { cursor: "default" } },
						h("div", { className: "edu-row", style: { justifyContent: "space-between" } },
							h("span", null, item.title),
							h("span", { className: "edu-meta" }, item.created_at)),
						h("div", { className: "edu-meta" }, [item.actor_role, item.source_subject, item.summary].filter(Boolean).join(" · "))))));
		}


		function OverviewRadar({ studentId, studentName }) {
			const [report, setReport] = useState(null);
			useEffect(() => {
				let alive = true;
				if (!studentId) return undefined;
				api("GET", "/edu/api/analysis/students/" + studentId + "/six-dimension")
					.then((data) => { if (alive) setReport(data); })
					.catch(() => { if (alive) setReport({ dimensions: [] }); });
				return () => { alive = false; };
			}, [studentId]);
			const dimensions = (report && report.dimensions) || [];
			const shown = dimensions;
			return h("div", { className: "edu-iframe-analysis" },
				h(RadarChart, { dimensions: shown, compact: true }));
		}


		// ---------------------------------------------------------------------------
		// 班级育人：原 iframe 教室页的 React 原生实现
		// 复用原教室页的 SVG 场景生成器与 CSS，保留座位图、班级切换、首页/成绩/排座
		// 以及学生抽屉、学情分析和家长沟通；不再创建 iframe。
		// ---------------------------------------------------------------------------

		const CLASSROOM_MODES = [["daily", "首页"], ["grade", "成绩"], ["seat", "排座"]];
		const CLASSROOM_GRADE_COLORS = ["#f6e7e2", "#efc9bc", "#e8a78f", "#dc7b5b", "#cf5236"];

		function classroomClamp(value, min, max) { return Math.max(min, Math.min(max, value)); }

		function classroomBuildState(studentItems, className) {
			const state = JSON.parse(JSON.stringify(CLASSROOM_DEMO_STATE));
			state.settings.className = className || state.settings.className;
			state.settings.school = "上海市明思实验学校";
			state.settings.teacher = { ...state.settings.teacher, name: "张老师", subject: "数学" };
			const real = studentItems || [];
			const templates = state.students || [];
			// 座位上的学生必须来自真实花名册；没有真实学生的座位保持空位，不渲染演示头像。
			const profileKeys = ["gender", "birthday", "role", "boarding", "family", "family_note", "health", "study", "personality", "parents"];
			state.students = real.length
				? real.slice(0, templates.length).map((match, index) => {
					const merged = { ...templates[index] };
					profileKeys.forEach((key) => {
						if (key === "parents" && (!Array.isArray(match[key]) || !match[key].length)) return;
						if (match[key] !== undefined && match[key] !== null && match[key] !== "") merged[key] = match[key];
						if (key === "family_note" && match[key]) merged.familyNote = match[key];
					});
					return {
						...merged,
						name: match.name,
						no: match.student_no,
						realId: match.id,
					};
				})
				: [];
			return state;
		}

		function classroomSceneData(state, mode, examId, extra) {
			const seats = {};
			state.students.forEach((student) => { if (student.seat) seats[student.seat] = student; });
			const views = {};
			if (mode === "grade") {
				const exams = state.exams || [];
				const exam = exams.find((item) => item.id === examId) || exams[exams.length - 1];
				if (exam) {
					const full = exam.subjects.reduce((sum, subject) => sum + Number(subject.full || 100), 0);
					const ranking = state.students
						.map((student) => {
							const row = (exam.scores && exam.scores[student.id]) || {};
							const scores = exam.subjects.map((subject) => row[subject.name]).filter((value) => typeof value === "number");
							return scores.length ? { student, total: scores.reduce((sum, value) => sum + value, 0) } : null;
						})
						.filter(Boolean)
						.sort((a, b) => b.total - a.total);
					let rank = 0;
					let previous = null;
					ranking.forEach((entry, index) => {
						if (entry.total !== previous) { rank = index + 1; previous = entry.total; }
						const ratio = ranking.length > 1 ? (rank - 1) / (ranking.length - 1) : 0;
						views[entry.student.id] = {
							tint: CLASSROOM_GRADE_COLORS[Math.min(4, Math.floor(ratio * 5))],
							badge: "#" + rank,
							badgeTone: rank <= 10 ? "" : "light",
						};
					});
					state.students.forEach((student) => {
						if (!student.seat) return;
						if (!views[student.id]) views[student.id] = { cls: "dim", badge: "无成绩", badgeTone: "light" };
					});
				}
			}
			return CLASSROOM_ART.scene({
				rows: state.settings.rows,
				pairs: state.settings.pairs,
				extra,
				seats,
				views,
				subjects: (state.settings.subjects || []).map((subject) => subject.name),
				teacher: { gender: state.settings.teacher.gender, label: state.settings.teacher.name + " · 班主任" },
				board: {},
				seatNos: mode === "seat",
				mode,
			});
		}

function ClassroomStudentDrawer({ state, sid, classId, onClose, onDiagnosis, onStudentUpdated }) {
		const demo = (state.students || []).find((student) => student.id === sid) || {};
		const realId = demo.realId || "";
		const [tab, setTab] = React.useState("overview");
		const [editing, setEditing] = React.useState(false);
		const [saving, setSaving] = React.useState(false);
		const [editError, setEditError] = React.useState("");
		const emptyDraft = () => ({
			name: demo.name || "", no: demo.no || "", seat: demo.seat || "",
			gender: demo.gender || "", birthday: demo.birthday || "", role: demo.role || "",
			boarding: !!demo.boarding, family: demo.family || "", familyNote: demo.familyNote || demo.family_note || "",
			health: demo.health || "", study: demo.study || "", personality: demo.personality || "",
			parents: Array.isArray(demo.parents) ? demo.parents.map((parent) => ({ name: parent.name || "", rel: parent.rel || "", phone: parent.phone || "" })) : [],
		});
		const [draft, setDraft] = React.useState(emptyDraft);
		const [parentOpen, setParentOpen] = React.useState(false);
		const [notes] = useApi(realId ? "/edu/api/class-edu/students/" + realId + "/notes" : "/edu/api/class-edu/students/0000/notes", [realId]);
		const noteItems = (notes.data && notes.data.items) || [];
		const avatar = CLASSROOM_ART.avatar(demo, 84, { color: CLASSROOM_ART.groupColor(demo.group || 0) });
		const exams = (state.exams || []).slice().sort((a, b) => String(a.date).localeCompare(String(b.date)));
		const examFull = (exam) => (exam.subjects || []).reduce((sum, subject) => sum + Number(subject.full || 100), 0);
		const examTotal = (exam) => {
			const row = (exam.scores && exam.scores[demo.id]) || {};
			const values = (exam.subjects || []).map((subject) => row[subject.name]).filter((value) => typeof value === "number");
			return values.length ? values.reduce((sum, value) => sum + value, 0) : null;
		};
		const examRank = (exam) => {
			const rows = state.students.map((student) => {
				const row = (exam.scores && exam.scores[student.id]) || {};
				const values = (exam.subjects || []).map((subject) => row[subject.name]).filter((value) => typeof value === "number");
				if (!values.length) return null;
				return { id: student.id, total: values.reduce((sum, value) => sum + value, 0) };
			}).filter(Boolean).sort((a, b) => b.total - a.total);
			let rank = 0;
			let total = null;
			const result = {};
			rows.forEach((row, index) => {
				if (row.total !== total) { rank = index + 1; total = row.total; }
				result[row.id] = { rank, total: row.total };
			});
			return result;
		};
		const trend = exams.map((exam) => {
			const ranks = examRank(exam);
			const row = ranks[demo.id];
			return {
				exam,
				rate: row ? row.total / examFull(exam) * 100 : null,
				total: row ? row.total : null,
				rank: row ? row.rank : null,
			};
		});
		const latestIndex = trend.map((item) => item.rate !== null).lastIndexOf(true);
		const current = latestIndex >= 0 ? trend[latestIndex] : null;
		const previous = latestIndex > 0 ? trend[latestIndex - 1] : null;
		const change = current && previous && previous.rank != null ? previous.rank - current.rank : null;
		const full = current ? examFull(current.exam) : 0;
		const seatText = demo.seat
			? "第" + (Number(demo.seat.split("-")[0]) + 1) + "排 第" + (Number(demo.seat.split("-")[1]) + 1) + "座"
			: "未排座";
		const groupName = ["第一组", "第二组", "第三组", "第四组", "第五组", "第六组"][demo.group || 0] || "第一组";
		const birthday = demo.birthday ? demo.birthday.slice(5).replace("-", "月") + "日" : "未填写";
		const birthdayDays = (() => {
			if (!demo.birthday) return null;
			const parts = demo.birthday.split("-").map(Number);
			const now = new Date();
			let next = new Date(now.getFullYear(), parts[1] - 1, parts[2]);
			now.setHours(0, 0, 0, 0);
			if (next < now) next = new Date(now.getFullYear() + 1, parts[1] - 1, parts[2]);
			return Math.round((next.getTime() - now.getTime()) / 86400000);
		})();
		const records = (state.records || []).filter((record) => record.sid === sid).sort((a, b) => String(a.date) < String(b.date) ? 1 : -1);
		const parents = demo.parents || [];
		const tabList = [["overview", "概览"], ["profile", "档案"], ["scores", "成绩"], ["analysis", "学情分析"]]
			.filter(([key]) => key !== "analysis" || !!realId);

		const beginEdit = () => {
			if (!realId) return;
			setTab("profile");
			setDraft(emptyDraft());
			setEditError("");
			setEditing(true);
		};
		const cancelEdit = () => { setEditing(false); setEditError(""); };
		const saveStudent = async () => {
			if (!realId) return;
			if (!draft.name.trim()) { setEditError("姓名不能为空"); return; }
			setSaving(true); setEditError("");
			try {
				const updated = await api("PATCH", "/edu/api/class-edu/students/" + encodeURIComponent(realId), {
					name: draft.name.trim(), student_no: draft.no.trim(), seat_no: draft.seat.trim(),
					profile: {
						gender: draft.gender, birthday: draft.birthday, role: draft.role, boarding: !!draft.boarding,
						family: draft.family, family_note: draft.familyNote, health: draft.health,
						study: draft.study, personality: draft.personality,
						parents: (draft.parents || []).map((parent) => ({ name: parent.name, rel: parent.rel, phone: parent.phone })),
					},
				});
				if (onStudentUpdated) onStudentUpdated(updated);
				setEditing(false);
			} catch (failure) {
				setEditError(failure && failure.message ? failure.message : "保存失败");
			} finally { setSaving(false); }
		};

		const trendChart = () => {
			if (!trend.some((item) => item.rate !== null)) return h("div", { className: "muted", style: { padding: "24px 0" } }, "暂无成绩");
			const width = 620;
			const height = 220;
			const pad = { left: 44, right: 24, top: 18, bottom: 32 };
			const values = trend.map((item) => item.rate).filter((value) => value !== null);
			const min = Math.max(0, Math.min(...values) - 8);
			const max = Math.min(100, Math.max(...values) + 8);
			const x = (index) => pad.left + (width - pad.left - pad.right) * (trend.length <= 1 ? 0.5 : index / (trend.length - 1));
			const y = (value) => pad.top + (height - pad.top - pad.bottom) * (1 - (value - min) / Math.max(1, max - min));
			const points = trend.map((item, index) => item.rate == null ? null : x(index) + "," + y(item.rate)).filter(Boolean).join(" ");
			const grid = [0, 25, 50, 75, 100].map((value) => h("g", { key: "grid" + value },
				h("line", { x1: pad.left, x2: width - pad.right, y1: y(value), y2: y(value), className: "student-trend-grid" }),
				h("text", { x: 4, y: y(value) + 4, className: "student-trend-axis" }, value + "%")));
			const dots = trend.map((item, index) => item.rate == null ? null : h("g", { key: "dot" + index },
				h("circle", { cx: x(index), cy: y(item.rate), r: 4, className: "student-trend-dot" }),
				h("text", { x: x(index), y: height - 10, textAnchor: "middle", className: "student-trend-axis" }, String(item.exam.name || "").slice(0, 6))));
			return h("svg", { viewBox: "0 0 " + width + " " + height, className: "student-trend-chart", role: "img", "aria-label": "总分得分率趋势" },
				grid,
				h("polyline", { points, className: "student-trend-line" }),
				dots,
				h("line", { x1: pad.left, x2: width - pad.right, y1: height - pad.bottom, y2: height - pad.bottom, className: "student-trend-base" }));
		};

		const overview = () => h(React.Fragment, null,
			h("div", { className: "kpis" },
				h("div", { className: "kpi" },
					h("div", { className: "k" }, current ? current.exam.name + " 总分" : "最近总分"),
					h("div", { className: "v" }, current ? current.total : "—", current ? h("small", null, "/ " + full) : null),
					h("div", { className: "d" }, current ? [
						"班级第 " + current.rank + " 名",
						change ? h("span", { className: change > 0 ? "up" : "dn" }, change > 0 ? " ↑" + change : " ↓" + (-change)) : null,
					] : h("span", { className: "muted" }, "暂无成绩"))),
				h("div", { className: "kpi" },
					h("div", { className: "k" }, "生日"),
					h("div", { className: "v", style: { fontSize: "19px" } }, birthday),
					h("div", { className: "d muted" }, birthdayDays == null ? "未填写" : birthdayDays === 0 ? "就是今天" : birthdayDays + " 天后"))),
			h("div", { className: "grid2", style: realId ? undefined : { gridTemplateColumns: "1fr" } },
				h("div", { className: "panel" },
					h("div", { className: "panel-title" }, "总分得分率"),
					trendChart()),
				realId
					? h("div", { className: "panel" },
						h("div", { className: "panel-title" }, "学情分析"),
						h(OverviewRadar, { studentId: realId, studentName: demo.name }))
					: null),
			h("div", { className: "panel", style: { marginTop: "16px" } },
				h("div", { className: "info-grid" },
					h("div", { className: "k" }, "学习情况"), h("div", null, demo.study || "未填写"),
					h("div", { className: "k" }, "性格特长"), h("div", null, demo.personality || "未填写"),
					h("div", { className: "k" }, "家庭情况"), h("div", null, demo.family || "未填写"))),
			h("div", { className: "panel", style: { marginTop: "16px" } },
				h("div", { className: "panel-title", style: { marginBottom: "12px" } }, "最近记录"),
				records.length ? h("div", { className: "timeline" }, records.slice(0, 3).map((record) => h("div", { className: "tl-item", key: record.id },
					h("div", { className: "tl-top" }, h("span", { className: "num" }, record.date), h("span", { className: "tag gray" }, record.type)),
					h("div", { className: "tl-txt" }, record.text)))) : h("div", { className: "empty" }, "还没有记录")));

		const profile = () => h(React.Fragment, null,
			h("div", { className: "panel", style: { marginTop: "18px" } },
				h("div", { className: "panel-title", style: { marginBottom: "12px" } }, editing ? "编辑基本信息" : "基本信息"),
				editing ? h("div", null,
					h("div", { className: "row2" },
						h("label", { className: "field" }, h("div", { className: "flabel" }, "姓名"), h("input", { className: "inp", value: draft.name, onChange: (event) => setDraft({ ...draft, name: event.target.value }) })),
						h("label", { className: "field" }, h("div", { className: "flabel" }, "学号"), h("input", { className: "inp", value: draft.no, onChange: (event) => setDraft({ ...draft, no: event.target.value }) }))),
					h("div", { className: "row2" },
						h("label", { className: "field" }, h("div", { className: "flabel" }, "座位号"), h("input", { className: "inp", value: draft.seat, onChange: (event) => setDraft({ ...draft, seat: event.target.value }) })),
						h("label", { className: "field" }, h("div", { className: "flabel" }, "性别"),
							h("div", { className: "seg" }, [["F", "女"], ["M", "男"]].map(([value, label]) => h("button", { key: value, type: "button", className: draft.gender === value ? "on" : "", onClick: () => setDraft({ ...draft, gender: value }) }, label))))),
					h("div", { className: "row2" },
						h("label", { className: "field" }, h("div", { className: "flabel" }, "生日"), h("input", { className: "inp", type: "date", value: draft.birthday, onChange: (event) => setDraft({ ...draft, birthday: event.target.value }) })),
						h("label", { className: "field" }, h("div", { className: "flabel" }, "职务"), h("input", { className: "inp", value: draft.role, placeholder: "如：语文课代表", onChange: (event) => setDraft({ ...draft, role: event.target.value }) }))),
					h("label", { className: "chk" }, h("input", { type: "checkbox", checked: !!draft.boarding, onChange: (event) => setDraft({ ...draft, boarding: event.target.checked }) }), "住校"),
					editError ? h("div", { className: "edu-error", role: "alert" }, editError) : null)
				: h("div", { className: "info-grid" },
					h("div", { className: "k" }, "姓名"), h("div", null, demo.name || "—"),
					h("div", { className: "k" }, "学号"), h("div", { className: "num" }, demo.no || "—"),
					h("div", { className: "k" }, "性别"), h("div", null, demo.gender === "F" ? "女" : "男"),
					h("div", { className: "k" }, "生日"), h("div", null, demo.birthday || "—"),
					h("div", { className: "k" }, "职务"), h("div", null, demo.role || "—"),
					h("div", { className: "k" }, "座位"), h("div", null, seatText),
					h("div", { className: "k" }, "住宿"), h("div", null, demo.boarding ? "住校" : "走读"))),
			h("div", { className: "panel", style: { marginTop: "16px" } },
				h("div", { className: "panel-title", style: { marginBottom: "12px" } }, "家庭与联系人"),
				editing ? h("div", null,
					h("label", { className: "field" }, h("div", { className: "flabel" }, "家庭结构"), h("input", { className: "inp", value: draft.family, onChange: (event) => setDraft({ ...draft, family: event.target.value }) })),
					(draft.parents || []).map((parent, index) => h("div", { key: index, className: "row3", style: { alignItems: "end" } },
						h("label", { className: "field" }, h("div", { className: "flabel" }, index === 0 ? "主要联系人" : "其他联系人"), h("input", { className: "inp", value: parent.name, onChange: (event) => setDraft({ ...draft, parents: draft.parents.map((item, i) => i === index ? { ...item, name: event.target.value } : item) }) })),
						h("label", { className: "field" }, h("div", { className: "flabel" }, "关系"), h("input", { className: "inp", value: parent.rel, placeholder: "父亲/母亲", onChange: (event) => setDraft({ ...draft, parents: draft.parents.map((item, i) => i === index ? { ...item, rel: event.target.value } : item) }) })),
						h("label", { className: "field" }, h("div", { className: "flabel" }, "电话"), h("input", { className: "inp", value: parent.phone, onChange: (event) => setDraft({ ...draft, parents: draft.parents.map((item, i) => i === index ? { ...item, phone: event.target.value } : item) }) })),
						h("button", { type: "button", className: "btn btn-sm btn-ghost", style: { marginBottom: 14 }, onClick: () => setDraft({ ...draft, parents: draft.parents.filter((_item, i) => i !== index) }) }, "删除")))
				, h("button", { type: "button", className: "btn btn-sm btn-light", onClick: () => setDraft({ ...draft, parents: [...draft.parents, { name: "", rel: "", phone: "" }] }) }, "添加联系人"),
					h("label", { className: "field", style: { marginTop: "12px" } }, h("div", { className: "flabel" }, "家庭备注"), h("textarea", { className: "ta", value: draft.familyNote, onChange: (event) => setDraft({ ...draft, familyNote: event.target.value }) })))
				: h("div", { className: "info-grid" },
					h("div", { className: "k" }, "家庭结构"), h("div", null, demo.family || "—"),
					parents.map((parent, index) => h(React.Fragment, { key: index },
						h("div", { className: "k" }, index === 0 ? "主要联系人" : "其他联系人"),
						h("div", null, parent.name + " " + (parent.rel || "") + (parent.phone ? " · " + parent.phone : "")))),
					h("div", { className: "k" }, "家庭备注"), h("div", null, demo.familyNote || "—"))),
			h("div", { className: "panel", style: { marginTop: "16px" } },
				h("div", { className: "panel-title", style: { marginBottom: "12px" } }, "学习与成长"),
				editing ? h("div", null,
					[["study", "学习情况"], ["personality", "性格特长"], ["health", "健康情况"]].map(([key, label]) => h("label", { key, className: "field" }, h("div", { className: "flabel" }, label), h("textarea", { className: "ta", value: draft[key], onChange: (event) => setDraft({ ...draft, [key]: event.target.value }) }))))
				: h("div", { className: "info-grid" },
					h("div", { className: "k" }, "学习情况"), h("div", null, demo.study || "—"),
					h("div", { className: "k" }, "性格特长"), h("div", null, demo.personality || "—"),
					h("div", { className: "k" }, "健康情况"), h("div", null, demo.health || "—"))),
			editing ? h("div", { className: "edu-row", style: { justifyContent: "flex-end", marginTop: "16px" } },
				h("button", { type: "button", className: "btn btn-sm btn-light", disabled: saving, onClick: cancelEdit }, "取消"),
				h("button", { type: "button", className: "btn btn-sm btn-dark", disabled: saving || !draft.name.trim(), onClick: saveStudent }, saving ? "保存中…" : "保存档案")) : null);

		const scores = () => {
			const subjects = [];
			const fullBySubject = {};
			exams.forEach((exam) => (exam.subjects || []).forEach((subject) => {
				if (!subjects.includes(subject.name)) subjects.push(subject.name);
				fullBySubject[subject.name] = Number(subject.full || 100);
			}));
			const head = h("thead", null, h("tr", null,
				h("th", null, "考试"),
				subjects.map((subject) => h("th", { className: "c", key: subject }, subject)),
				h("th", { className: "c" }, "总分"),
				h("th", { className: "c" }, "排名")));
			const rows = exams.slice().reverse().map((exam) => {
				const row = (exam.scores && exam.scores[demo.id]) || {};
				const rank = examRank(exam)[demo.id];
				const cells = subjects.map((subject) => {
					const value = row[subject];
					return h("td", { className: "c num", key: subject }, typeof value === "number" ? String(value) : "—");
				});
				return h("tr", { key: exam.id },
					h("td", null, exam.name, h("span", { className: "exam-date num" }, exam.date)),
					cells,
					h("td", { className: "c num edu-score-total" }, rank ? String(rank.total) : "—"),
					h("td", { className: "c num edu-score-rank" }, rank ? String(rank.rank) : "—"));
			});
			const rankChart = () => {
				const ranked = exams.map((exam) => {
					const rank = examRank(exam)[demo.id];
					return rank ? { exam, rank: rank.rank } : null;
				}).filter(Boolean);
				if (!ranked.length) return h("div", { className: "muted", style: { padding: "20px 0" } }, "暂无排名数据");
				const width = 620;
				const height = 190;
				const pad = { left: 44, right: 24, top: 18, bottom: 32 };
				const classSize = Math.max(2, ...exams.map((exam) => Object.keys(examRank(exam)).length));
				const maxRank = classSize;
				const x = (index) => pad.left + (width - pad.left - pad.right) * (ranked.length <= 1 ? 0.5 : index / (ranked.length - 1));
				const y = (rank) => pad.top + (height - pad.top - pad.bottom) * ((rank - 1) / Math.max(1, maxRank - 1));
				const points = ranked.map((item, index) => x(index) + "," + y(item.rank)).join(" ");
				const ticks = [1, Math.round(maxRank / 3), Math.round(maxRank * 2 / 3), maxRank];
				const grid = ticks.map((rank) => h("g", { key: "rank-grid" + rank },
					h("line", { x1: pad.left, x2: width - pad.right, y1: y(rank), y2: y(rank), className: "student-trend-grid" }),
					h("text", { x: 4, y: y(rank) + 4, className: "student-trend-axis" }, "第" + rank)));
				const lastIndex = ranked.length - 1;
				const dots = ranked.map((item, index) => h("g", { key: "rank-dot" + index },
					h("circle", { cx: x(index), cy: y(item.rank), r: 4, className: "student-trend-dot" }),
					h("text", { x: x(index), y: height - 10, textAnchor: "middle", className: "student-trend-axis" }, String(item.exam.name || "").slice(0, 6)),
					index === lastIndex ? h("text", { x: x(index) - 8, y: y(item.rank) - 10, textAnchor: "end", className: "student-trend-axis", fill: "#52525b" }, "第 " + item.rank + " 名") : null));
				return h("svg", { viewBox: "0 0 " + width + " " + height, className: "student-trend-chart", role: "img", "aria-label": "班级排名变化" },
					grid,
					h("polyline", { points, className: "student-trend-line" }),
					dots);
			};
			return h(React.Fragment, null,
				h("div", { className: "tbl-wrap edu-student-scores-wrap", style: { marginTop: "18px" } },
					h("table", { className: "tbl edu-student-scores" }, head, h("tbody", null, rows))),
				h("div", { className: "panel", style: { marginTop: "16px" } },
					h("div", { className: "panel-title" }, "班级排名变化"),
					rankChart()),
				realId ? h("div", { className: "edu-row", style: { marginTop: "12px" } },
					h("button", { type: "button", className: "btn btn-sm btn-dark", onClick: () => onDiagnosis && onDiagnosis({ id: realId, name: demo.name }) }, "个体成绩诊断")) : null);
		};

		let body = null;
		if (tab === "overview") body = overview();
		else if (tab === "profile") body = profile();
		else if (tab === "scores") body = scores();
		else if (tab === "analysis") body = realId ? h(SixDimensionCard, { classId, studentId: realId, studentName: demo.name }) : h("div", { className: "panel" }, h("div", { className: "empty" }, "该座位还没有绑定真实学生"));

		const onTabKeyDown = (event) => {
			const keys = tabList.map(([key]) => key);
			const current = keys.indexOf(tab);
			let next = current;
			if (event.key === "ArrowRight" || event.key === "ArrowDown") next = (current + 1) % keys.length;
			else if (event.key === "ArrowLeft" || event.key === "ArrowUp") next = (current - 1 + keys.length) % keys.length;
			else if (event.key === "Home") next = 0;
			else if (event.key === "End") next = keys.length - 1;
			else return;
			event.preventDefault();
			const group = event.currentTarget.parentElement;
			setTab(keys[next]);
			requestAnimationFrame(() => {
				const tabs = group ? group.querySelectorAll('[role="tab"]') : [];
				if (tabs[next]) tabs[next].focus();
			});
		};

		return h(React.Fragment, null,
			h("div", { className: "mask", onClick: onClose }),
			h("div", { className: "drawer", role: "dialog" },
				h("div", { className: "dr-hero" },
					h("div", { dangerouslySetInnerHTML: { __html: avatar } }),
					h("div", { style: { minWidth: 0 } },
						h("div", { className: "dr-name" }, demo.name || "学生", demo.role ? h("span", { className: "tag gray", style: { fontSize: "12px" } }, demo.role) : null),
						h("div", { className: "dr-meta" }, [(demo.no || ""), demo.gender === "F" ? "女" : "男", seatText, groupName].filter(Boolean).join(" · "))),
					h("div", { className: "dr-tools" },
						h("button", { className: "btn btn-sm btn-light", disabled: !realId, onClick: () => setParentOpen(true) }, "家长沟通"),
						h("button", { className: "btn btn-sm btn-dark", disabled: !realId, onClick: editing ? cancelEdit : beginEdit }, editing ? "取消编辑" : "编辑档案"),
						h("button", { className: "modal-x", "aria-label": "关闭", onClick: onClose }, "×"))),
				h("div", { className: "tabs", role: "tablist", "aria-label": "学生档案" }, tabList.map(([key, label]) => h("button", {
					key, type: "button", role: "tab",
					id: "stu-tab-" + key,
					"aria-selected": tab === key ? "true" : "false",
					"aria-controls": "stu-tabpanel",
					tabIndex: tab === key ? 0 : -1,
					className: tab === key ? "on" : "",
					onClick: () => setTab(key),
					onKeyDown: onTabKeyDown,
				}, label))),
				h("div", { className: "drawer-body", id: "stu-tabpanel", role: "tabpanel", "aria-labelledby": "stu-tab-" + tab, tabIndex: 0 }, body)),
			parentOpen && realId ? h("div", { className: "mask", style: { zIndex: 80 }, onClick: () => setParentOpen(false) },
				h("div", { className: "drawer", style: { zIndex: 81, width: "min(620px,92vw)", right: "auto", left: "50%", transform: "translateX(-50%)", top: "6vh", height: "88vh", borderRadius: "20px" }, onClick: (event) => event.stopPropagation() },
					h("div", { className: "dr-hero" }, h("div", { className: "dr-name" }, "家长沟通 · " + (demo.name || "")), h("button", { className: "modal-x", onClick: () => setParentOpen(false) }, "×")),
					h("div", { className: "drawer-body" }, h(ParentCommunicationCard, { studentId: realId, classId, studentName: demo.name })))) : null);
	}

function ClassroomRoot({ classId, className, classItems, onClassChange, studentItems }) {
		const stageRef = React.useRef(null);
		const [mode, setMode] = React.useState("daily");
		const [examId, setExamId] = React.useState("");
		const [openSid, setOpenSid] = React.useState("");
		const [hover, setHover] = React.useState(null);
		const [pickedSeat, setPickedSeat] = React.useState("");
		const [seatUndo, setSeatUndo] = React.useState(null);
		const [gradeMessage, setGradeMessage] = React.useState("");
		const [diagnosisStudent, setDiagnosisStudent] = React.useState(null);
		const dragRef = React.useRef(null);
		const dragTargetRef = React.useRef(null);
		const suppressClickRef = React.useRef(false);
		const [box, setBox] = React.useState({ width: 0, height: 0 });
		const [state, setState] = React.useState(() => classroomBuildState(studentItems, className));
		const exams = state.exams || [];

		React.useEffect(() => { setState(classroomBuildState(studentItems, className)); }, [studentItems, className]);
		React.useEffect(() => {
			if (!examId && exams.length) setExamId(exams[exams.length - 1].id);
			if (examId && !exams.some((exam) => exam.id === examId)) setExamId(exams.length ? exams[exams.length - 1].id : "");
		}, [examId, exams.length]);

		React.useEffect(() => {
			const stage = stageRef.current;
			if (!stage) return undefined;
			const measure = () => setBox({ width: stage.clientWidth, height: stage.clientHeight });
			measure();
			let observer = null;
			if (typeof ResizeObserver === "function") { observer = new ResizeObserver(measure); observer.observe(stage); }
			window.addEventListener("resize", measure);
			return () => { if (observer) observer.disconnect(); window.removeEventListener("resize", measure); };
		}, []);

		const updateState = (mutator) => {
			setState((current) => {
				const next = JSON.parse(JSON.stringify(current));
				mutator(next);
				return next;
			});
		};

		const extra = React.useMemo(() => {
			if (!box.width || !box.height) return 0;
			const base = CLASSROOM_ART.layout(state.settings.rows, state.settings.pairs, 0);
			const scale = classroomClamp(Math.max((box.height - 110) / base.H, 0.68), 0.3, 1.2);
			const want = (box.width - 32) / scale - base.W;
			return Math.round(classroomClamp(want, 0, 1000) / 20) * 20;
		}, [box.width, box.height, state.settings.rows, state.settings.pairs]);

		const scene = React.useMemo(() => classroomSceneData(state, mode, examId, extra), [state, mode, examId, extra]);
		const view = React.useMemo(() => {
			if (!box.width || !box.height || !scene.L) return { x: 0, y: 0, s: 1 };
			const top = 58;
			const bottom = 70;
			const fit = Math.min((box.width - 32) / scene.L.W, Math.max((box.height - top - bottom) / scene.L.H, 0.68));
			const s = classroomClamp(fit, 0.3, 1.2);
			return { x: (box.width - scene.L.W * s) / 2, y: top + Math.max(0, (box.height - top - bottom - scene.L.H * s) / 2), s };
		}, [box.width, box.height, scene]);

		const allSeatKeys = () => {
			const out = [];
			for (let row = 0; row < state.settings.rows; row += 1) {
				for (let col = 0; col < state.settings.pairs * 2; col += 1) out.push(row + "-" + col);
			}
			return out;
		};
		const seatMap = () => {
			const map = {};
			state.students.forEach((student) => { if (student.seat) map[student.seat] = student; });
			return map;
		};
		const setGroups = (students) => {
			students.forEach((student) => {
				if (student.seat) student.group = Math.floor(Number(student.seat.split("-")[1]) / 2);
			});
		};
		const swapSeats = (from, to) => {
			if (!from || !to || from === to) return;
			setSeatUndo(state.students.map((student) => ({ id: student.id, seat: student.seat, group: student.group })));
			updateState((next) => {
				const a = Object.values(next.students).find((student) => student.seat === from);
				const b = Object.values(next.students).find((student) => student.seat === to);
				if (a) a.seat = to;
				if (b) b.seat = from;
				setGroups(next.students);
			});
		};
		const seatStudent = (sid) => (state.students || []).find((student) => student.id === sid) || null;

		const pointSeat = (x, y) => {
			const stage = stageRef.current;
			const root = stage && stage.getRootNode ? stage.getRootNode() : null;
			let under = (root && typeof root.elementFromPoint === "function") ? root.elementFromPoint(x, y) : null;
			if (!under) under = document.elementFromPoint(x, y);
			if (!under && stage) {
				const host = stage.getRootNode && stage.getRootNode().host;
				if (host && host.shadowRoot && typeof host.shadowRoot.elementFromPoint === "function") under = host.shadowRoot.elementFromPoint(x, y);
			}
			return under && under.closest ? under.closest(".seat") : null;
		};

		const onStageMouseDown = (event) => {
			if (mode !== "seat" || event.button !== 0) return;
			const target = event.target && event.target.closest ? event.target.closest(".seat") : null;
			if (!target || !target.getAttribute("data-sid")) return;
			event.preventDefault();
			setHover(null);
			const drag = { from: target.getAttribute("data-seat"), x: event.clientX, y: event.clientY, moved: false };
			dragRef.current = drag;
			suppressClickRef.current = false;
			const onMove = (moveEvent) => {
				if (!drag.moved && Math.abs(moveEvent.clientX - drag.x) + Math.abs(moveEvent.clientY - drag.y) > 5) {
					drag.moved = true;
					suppressClickRef.current = true;
				}
				if (!drag.moved) return;
				const seat = pointSeat(moveEvent.clientX, moveEvent.clientY);
				if (dragTargetRef.current && dragTargetRef.current !== seat) dragTargetRef.current.classList.remove("drop-on");
				dragTargetRef.current = seat;
				if (seat) seat.classList.add("drop-on");
			};
			const onUp = (upEvent) => {
				window.removeEventListener("mousemove", onMove);
				if (dragTargetRef.current) { dragTargetRef.current.classList.remove("drop-on"); dragTargetRef.current = null; }
				dragRef.current = null;
				if (!drag.moved) return;
				const seat = pointSeat(upEvent.clientX, upEvent.clientY);
				const to = seat && seat.getAttribute("data-seat");
				if (to && to !== drag.from) swapSeats(drag.from, to);
			};
			window.addEventListener("mousemove", onMove);
			window.addEventListener("mouseup", onUp, { once: true });
		};

		const onStageClick = (event) => {
			if (suppressClickRef.current) { suppressClickRef.current = false; return; }
			const target = event.target && event.target.closest ? event.target.closest(".seat") : null;
			const sid = target && target.getAttribute("data-sid");
			if (!target) return;
			const key = target.getAttribute("data-seat") || "";
			if (mode === "seat") {
				const student = sid ? seatStudent(sid) : null;
				if (!student) return;
				if (!pickedSeat) { setPickedSeat(key); return; }
				if (pickedSeat === key) { setPickedSeat(""); return; }
				swapSeats(pickedSeat, key);
				setPickedSeat("");
				return;
			}
			if (mode === "grade") return;
			if (sid) setOpenSid(sid);
		};

		const onStageMove = (event) => {
			if (dragRef.current) return;
			if (mode !== "daily") { setHover(null); return; }
			const stage = stageRef.current;
			if (!stage) return;
			const target = event.target && event.target.closest ? event.target.closest(".seat") : null;
			const sid = target && target.getAttribute("data-sid");
			if (!sid) { setHover(null); return; }
			const rect = stage.getBoundingClientRect();
			setHover({ sid, x: event.clientX - rect.left + 14, y: event.clientY - rect.top - 10 });
		};

		const hoverStudent = hover ? seatStudent(hover.sid) : null;
		const openStudent = (state.students || []).find((student) => student.id === openSid) || null;

		const latestExam = () => {
			const sorted = (state.exams || []).slice().sort((a, b) => String(a.date).localeCompare(String(b.date)));
			return sorted.length ? sorted[sorted.length - 1] : null;
		};
		const examRank = (exam) => {
			if (!exam) return {};
			const rows = state.students.map((student) => {
				const row = (exam.scores && exam.scores[student.id]) || {};
				const values = (exam.subjects || []).map((subject) => row[subject.name]).filter((value) => typeof value === "number");
				if (!values.length) return null;
				return { student, total: values.reduce((sum, value) => sum + value, 0) };
			}).filter(Boolean).sort((a, b) => b.total - a.total);
			let rank = 0;
			let total = null;
			const result = {};
			rows.forEach((row, index) => {
				if (row.total !== total) { rank = index + 1; total = row.total; }
				result[row.student.id] = { rank, total: row.total };
			});
			return result;
		};
		const shuffle = (list) => {
			const copy = list.slice();
			for (let index = copy.length - 1; index > 0; index -= 1) {
				const other = Math.floor(Math.random() * (index + 1));
				const temp = copy[index]; copy[index] = copy[other]; copy[other] = temp;
			}
			return copy;
		};

		const shuffleSeats = () => {
			setSeatUndo(state.students.map((student) => ({ id: student.id, seat: student.seat, group: student.group })));
			const seats = shuffle(allSeatKeys());
			updateState((next) => {
				next.students.forEach((student) => { student.seat = null; });
				shuffle(next.students).forEach((student, index) => { student.seat = seats[index] || null; });
				setGroups(next.students);
			});
			setGradeMessage("已随机打乱座位");
		};
		const pairSeats = (pairs) => {
			const desks = [];
			for (let row = 0; row < state.settings.rows; row += 1) {
				for (let pair = 0; pair < state.settings.pairs; pair += 1) desks.push([row + "-" + (pair * 2), row + "-" + (pair * 2 + 1)]);
			}
			const ids = pairs.map((pair) => pair.map((student) => (student && student.id) || ""));
			updateState((next) => {
				next.students.forEach((student) => { student.seat = null; });
				ids.forEach((pair, index) => {
					const desk = desks[index];
					if (!desk) return;
					const first = next.students.find((student) => student.id === pair[0]);
					const second = next.students.find((student) => student.id === pair[1]);
					if (first) first.seat = desk[0];
					if (second) second.seat = desk[1];
				});
				setGroups(next.students);
			});
		};
		const mentorSeats = () => {
			const exam = latestExam();
			if (!exam) { setGradeMessage("还没有考试成绩，先去录入一次吧"); return; }
			setSeatUndo(state.students.map((student) => ({ id: student.id, seat: student.seat, group: student.group })));
			const ranks = examRank(exam);
			const list = state.students.slice().sort((a, b) => (ranks[a.id] ? ranks[a.id].rank : 999) - (ranks[b.id] ? ranks[b.id].rank : 999));
			const pairs = [];
			while (list.length) { const a = list.shift(); const b = list.length ? list.pop() : null; pairs.push([a, b]); }
			pairSeats(shuffle(pairs));
			setGradeMessage("已按「" + exam.name + "」排名安排优带弱同桌");
		};
		const genderSeats = () => {
			setSeatUndo(state.students.map((student) => ({ id: student.id, seat: student.seat, group: student.group })));
			const boys = shuffle(state.students.filter((student) => student.gender !== "F"));
			const girls = shuffle(state.students.filter((student) => student.gender === "F"));
			const pairs = [];
			while (boys.length && girls.length) pairs.push(Math.random() < 0.5 ? [boys.pop(), girls.pop()] : [girls.pop(), boys.pop()]);
			const rest = boys.concat(girls);
			while (rest.length) pairs.push([rest.shift(), rest.length ? rest.shift() : null]);
			pairSeats(shuffle(pairs));
			setGradeMessage("已安排男女同桌");
		};
		const undoSeats = () => {
			if (!seatUndo) { setGradeMessage("没有可以撤销的调整"); return; }
			updateState((next) => {
				const map = {};
				seatUndo.forEach((entry) => { map[entry.id] = entry; });
				next.students.forEach((student) => { if (map[student.id]) { student.seat = map[student.id].seat; student.group = map[student.id].group; } });
			});
			setSeatUndo(null);
			setGradeMessage("已撤销");
		};
		const printSeats = () => {
			const dark = document.documentElement.hasAttribute("data-ds-dark-theme") || document.body.hasAttribute("data-ds-dark-theme");
			const map = seatMap();
			const escape = (value) => String(value == null ? "" : value).replace(/[&<>"]/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[char]));
			const cells = [];
			for (let row = 0; row < state.settings.rows; row += 1) {
				const line = [];
				for (let col = 0; col < state.settings.pairs * 2; col += 1) {
					const student = map[row + "-" + col];
					line.push("<td>" + (student ? escape(student.name) + "<small>" + escape(student.no || "") + "</small>" : "<span class=\"empty\">空</span>") + "</td>");
					if (col % 2 === 1 && col < state.settings.pairs * 2 - 1) line.push("<td class=\"gap\"></td>");
				}
				cells.push("<tr>" + line.join("") + "</tr>");
			}
			const bg = dark ? "#1c1d1f" : "#f5f5f4";
			const panel = dark ? "#242427" : "#ffffff";
			const ink = dark ? "#f5f5f7" : "#171717";
			const muted = dark ? "#98989e" : "#77756f";
			const line = dark ? "rgba(255,255,255,.14)" : "#e4e4e2";
			const html = "<!doctype html><html><head><meta charset='utf-8'><title>" + escape(state.settings.className) + " 座位表</title>" +
				"<style>*{box-sizing:border-box}body{margin:0;padding:28px;background:" + bg + ";color:" + ink + ";font:14px/1.5 'PingFang SC','Microsoft YaHei',sans-serif}" +
				"h1{font-size:20px;text-align:center;margin:0 0 4px}p{text-align:center;color:" + muted + ";margin:0 0 18px;font-size:12px}" +
				".pod{width:40%;margin:0 auto 18px;text-align:center;border:1.5px solid " + ink + ";border-radius:8px;padding:8px;font-weight:600;background:" + panel + "}" +
				"table{border-collapse:separate;border-spacing:6px;margin:0 auto}td{width:108px;height:52px;border:1px solid " + line + ";border-radius:8px;text-align:center;font-size:14px;background:" + panel + "}td.gap{border:0;width:18px;background:transparent}td small{display:block;color:" + muted + ";font-size:10px;margin-top:2px}.empty{color:" + muted + ";font-size:12px}" +
				"@media print{body{background:#fff;color:#171717}td{background:#fff;border-color:#d6d6d2}.pod{background:#fff;border-color:#171717}p{color:#777}}" +
				"</style></head><body><h1>" + escape(state.settings.className) + " 座位表</h1><p>" + escape(state.settings.school || "") + " · " + new Date().toLocaleDateString("zh-CN") + " · 讲台在上方</p><div class='pod'>讲 台</div><table>" + cells.join("") + "</table></body></html>";
			const popup = window.open("", "_blank");
			if (!popup) { setGradeMessage("浏览器阻止了打印窗口"); return; }
			popup.document.write(html);
			popup.document.close();
			popup.focus();
			setTimeout(() => { try { popup.print(); } catch (ignored) { /* 浏览器可能阻止自动打印 */ } }, 300);
		};

		const importGrades = async (event) => {
			const file = event.target.files && event.target.files[0];
			if (!file) return;
			setGradeMessage("正在导入 " + file.name + "…");
			try {
				const dataUrl = await new Promise((resolve, reject) => {
					const reader = new FileReader();
					reader.onload = () => resolve(String(reader.result || "").split(",")[1] || "");
					reader.onerror = reject;
					reader.readAsDataURL(file);
				});
				const payload = await api("POST", "/edu/api/classroom/grades/import", { filename: file.name, data: dataUrl });
				const headers = payload.headers || [];
				const rows = payload.rows || [];
				let nameIndex = headers.findIndex((header) => /姓名|学生|name/i.test(header));
				if (nameIndex < 0) nameIndex = 0;
				const ignore = /姓名|学生|学号|编号|班级|序号|name|no/i;
				const subjects = headers.filter((header, index) => index !== nameIndex && !ignore.test(header));
				if (!subjects.length) throw new Error("成绩单里没有识别到学科列");
				const byName = {};
				state.students.forEach((student) => { byName[student.name] = student; });
				const scores = {};
				rows.forEach((row) => {
					const name = String(row[nameIndex] || "").trim();
					const student = byName[name];
					if (!student) return;
					const values = {};
					subjects.forEach((subject) => {
						const index = headers.indexOf(subject);
						const value = Number(String(row[index] == null ? "" : row[index]).replace(/[^\d.-]/g, ""));
						if (Number.isFinite(value)) values[subject] = value;
					});
					scores[student.id] = values;
				});
				if (!Object.keys(scores).length) throw new Error("没有匹配到学生，请检查姓名列");
				const exam = {
					id: "import-" + Date.now(),
					name: payload.sheet || file.name.replace(/\.(csv|xlsx)$/i, ""),
					date: new Date().toISOString().slice(0, 10),
					type: "导入",
					subjects: subjects.map((name) => ({ name, full: 100 })),
					scores,
				};
				updateState((next) => { next.exams.push(exam); });
				setExamId(exam.id);
				setGradeMessage("已导入 " + Object.keys(scores).length + " 名学生");
			} catch (failure) {
				setGradeMessage(failure.message || "导入失败");
			} finally {
				event.target.value = "";
			}
		};
		const exportGrades = () => {
			const exam = exams.find((item) => item.id === examId) || latestExam();
			if (!exam) { setGradeMessage("还没有考试成绩"); return; }
			const dark = document.documentElement.hasAttribute("data-ds-dark-theme") || document.body.hasAttribute("data-ds-dark-theme");
			const ranks = examRank(exam);
			const subjects = [];
			exams.forEach((item) => (item.subjects || []).forEach((subject) => { if (!subjects.includes(subject.name)) subjects.push(subject.name); }));
			const full = (exam.subjects || []).reduce((sum, subject) => sum + Number(subject.full || 100), 0);
			const totals = state.students.map((student) => ranks[student.id]).filter(Boolean).map((rank) => rank.total);
			const mean = totals.length ? (totals.reduce((sum, value) => sum + value, 0) / totals.length).toFixed(1) : "—";
			const pass = totals.length ? Math.round(totals.filter((value) => value >= full * 0.6).length / totals.length * 100) : 0;
			const escape = (value) => String(value == null ? "" : value).replace(/[&<>"]/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[char]));
			const bg = dark ? "#1c1d1f" : "#f5f5f4";
			const panel = dark ? "#242427" : "#ffffff";
			const ink = dark ? "#f5f5f7" : "#171717";
			const muted = dark ? "#98989e" : "#77756f";
			const line = dark ? "rgba(255,255,255,.14)" : "#e4e4e2";
			const rows = state.students.map((student) => {
				const rank = ranks[student.id];
				if (!rank) return "";
				const row = (exam.scores && exam.scores[student.id]) || {};
				const cells = subjects.map((subject) => {
					const value = row[subject];
					return "<td class='c'>" + (typeof value === "number" ? value : "—") + "</td>";
				}).join("");
				return "<tr><td><b>" + escape(student.name) + "</b><small>" + escape(student.no || "") + "</small></td>" + cells + "<td class='c'><b>" + rank.total + "</b></td><td class='c'>" + rank.rank + "</td></tr>";
			}).join("");
			const html = "<!doctype html><html><head><meta charset='utf-8'><title>" + escape(exam.name) + " 成绩分析</title>" +
				"<style>*{box-sizing:border-box}body{margin:0;padding:28px;background:" + bg + ";color:" + ink + ";font:14px/1.5 'PingFang SC','Microsoft YaHei',sans-serif}" +
				"h1{font-size:22px;margin:0 0 4px}p{color:" + muted + ";margin:0 0 18px}.kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin-bottom:18px}.kpi{background:" + panel + ";border:1px solid " + line + ";border-radius:14px;padding:14px 16px}.kpi span{font-size:12px;color:" + muted + "}.kpi b{display:block;font-size:24px;margin-top:4px}.tbl-wrap{background:" + panel + ";border:1px solid " + line + ";border-radius:16px;overflow:auto}table{width:100%;border-collapse:collapse;font-size:13px}th,td{padding:9px 12px;border-bottom:1px solid " + line + ";text-align:left;white-space:nowrap}th{font-size:12px;color:" + muted + ";font-weight:500}.c{text-align:center}td small{display:block;color:" + muted + ";font-size:10px}@media print{body{background:#fff;color:#171717}.kpi,.tbl-wrap{background:#fff;border-color:#e4e4e2}th,td{border-color:#e4e4e2}}" +
				"</style></head><body><h1>" + escape(exam.name) + " · 成绩分析</h1><p>" + escape(state.settings.className) + " · " + escape(exam.date) + " · 满分 " + full + "</p>" +
				"<div class='kpis'><div class='kpi'><span>平均分</span><b>" + mean + "</b></div><div class='kpi'><span>参考人数</span><b>" + totals.length + "</b></div><div class='kpi'><span>及格率</span><b>" + pass + "%</b></div><div class='kpi'><span>最高分</span><b>" + (totals.length ? Math.max(...totals) : "—") + "</b></div></div>" +
				"<div class='tbl-wrap'><table><thead><tr><th>学生</th>" + subjects.map((subject) => "<th class='c'>" + escape(subject) + "</th>").join("") + "<th class='c'>总分</th><th class='c'>排名</th></tr></thead><tbody>" + rows + "</tbody></table></div></body></html>";
			const blob = new Blob([html], { type: "text/html;charset=utf-8" });
			const anchor = document.createElement("a");
			anchor.href = URL.createObjectURL(blob);
			anchor.download = state.settings.className + "-" + exam.name + "-成绩分析.html";
			anchor.click();
			setTimeout(() => URL.revokeObjectURL(anchor.href), 1000);
		};

		const setClassroomMode = (key) => { setMode(key); setOpenSid(""); setHover(null); setPickedSeat(""); };
		const onModeKeyDown = (event) => {
			const keys = CLASSROOM_MODES.map(([key]) => key);
			const current = keys.indexOf(mode);
			let next = current;
			if (event.key === "ArrowRight" || event.key === "ArrowDown") next = (current + 1) % keys.length;
			else if (event.key === "ArrowLeft" || event.key === "ArrowUp") next = (current - 1 + keys.length) % keys.length;
			else if (event.key === "Home") next = 0;
			else if (event.key === "End") next = keys.length - 1;
			else return;
			event.preventDefault();
			const group = event.currentTarget.parentElement;
			setClassroomMode(keys[next]);
			requestAnimationFrame(() => {
				const buttons = group ? group.querySelectorAll("button") : [];
				if (buttons[next]) buttons[next].focus();
			});
		};
		const subbar = mode === "grade"
			? h("div", { className: "subbar" },
				h("select", { className: "sel", value: examId, onChange: (event) => setExamId(event.target.value) },
					exams.map((exam) => h("option", { value: exam.id, key: exam.id }, exam.name))),
				h("span", { className: "legend-ramp" }, "后", CLASSROOM_GRADE_COLORS.map((color) => h("i", { key: color, style: { background: color } })), "前"),
				h("span", { className: "muted" }, "桌面颜色越深，班级排名越靠前"),
				h("label", { className: "btn btn-sm btn-light", style: { position: "relative", overflow: "hidden", margin: 0 } }, "导入成绩单",
					h("input", { type: "file", accept: ".csv,.xlsx", style: { position: "absolute", inset: 0, opacity: 0, cursor: "pointer" }, onChange: importGrades })),
				h("button", { className: "btn btn-sm btn-dark", onClick: exportGrades }, "导出成绩分析"),
				gradeMessage ? h("span", { className: "muted" }, gradeMessage) : null)
			: mode === "seat"
				? h("div", { className: "subbar" },
					h("span", { className: "muted" }, "先后点两个座位交换，或使用下面的排座操作"),
					h("button", { className: "btn btn-sm btn-light", onClick: shuffleSeats }, "随机打乱"),
					h("button", { className: "btn btn-sm btn-light", onClick: mentorSeats }, "优带弱同桌"),
					h("button", { className: "btn btn-sm btn-light", onClick: genderSeats }, "男女同桌"),
					h("button", { className: "btn btn-sm btn-ghost", onClick: undoSeats }, "撤销"),
					h("button", { className: "btn btn-sm btn-dark", onClick: printSeats }, "打印座位表"),
					gradeMessage ? h("span", { className: "muted" }, gradeMessage) : null)
				: null;

		const sceneInner = h("div", {
			className: "stage-inner",
			style: { width: scene.L.W + "px", height: scene.L.H + "px", transform: "translate(" + Math.round(view.x) + "px," + Math.round(view.y) + "px) scale(" + view.s + ")" },
			dangerouslySetInnerHTML: { __html: scene.svg },
		});
		const hoverCard = mode === "daily" && hover && hoverStudent && !openStudent
			? h("div", { className: "classroom-hover-card", style: { left: hover.x + "px", top: hover.y + "px" }, onMouseDown: (event) => event.stopPropagation() },
				h("div", { className: "classroom-hover-name" }, hoverStudent.name),
				h("div", { className: "classroom-hover-meta" }, [hoverStudent.no, hoverStudent.seat ? "第" + (Number(hoverStudent.seat.split("-")[0]) + 1) + "排" : "未排座"].filter(Boolean).join(" · ")),
				h("button", { className: "btn btn-sm btn-dark", onClick: () => { setOpenSid(hoverStudent.id); setHover(null); } }, "查看档案"))
			: null;

		return h("div", { className: "app" },
			h("main", { className: "main" },
				h("div", { className: "class-page" },
					h("div", {
						className: "stage",
						ref: stageRef,
						onClick: onStageClick,
						onMouseMove: onStageMove,
						onMouseLeave: () => setHover(null),
						onMouseDown: onStageMouseDown,
					}, sceneInner, hoverCard),
					h("div", { className: "dock" },
						subbar,
						h("div", { className: "seg", role: "group", "aria-label": "班级视图" }, CLASSROOM_MODES.map(([key, label]) =>
							h("button", {
								key, type: "button",
								className: mode === key ? "on" : "",
								"aria-pressed": mode === key ? "true" : "false",
								"data-active": mode === key ? "true" : "false",
								onClick: () => setClassroomMode(key),
								onKeyDown: onModeKeyDown,
							}, label)))),
					openStudent
						? h(ClassroomStudentDrawer, {
							state, sid: openStudent.id, classId,
							onClose: () => setOpenSid(""),
							onDiagnosis: setDiagnosisStudent,
							onStudentUpdated: (updated) => updateState((current) => {
								current.students = current.students.map((student) => student.realId === updated.id ? {
									...student,
									name: updated.name, no: updated.student_no, seat: updated.seat_no,
									gender: updated.gender, birthday: updated.birthday, role: updated.role,
									boarding: updated.boarding, family: updated.family, family_note: updated.family_note, familyNote: updated.family_note,
									health: updated.health, study: updated.study, personality: updated.personality,
									parents: updated.parents,
								} : student);
							}),
						})
						: null,
					diagnosisStudent
						? h(ScoreDiagnosisOverlay, { initialClassId: classId, focusStudentId: diagnosisStudent.id, focusStudentName: diagnosisStudent.name, onClose: () => setDiagnosisStudent(null) })
						: null)));
	}

		function ClassroomAnalysisDialog({ classId, className, onClose }) {
			const [state, setState] = React.useState({ loading: true, data: null, error: "" });
			const [busy, setBusy] = React.useState(false);
			const [message, setMessage] = React.useState("");
			const [report, setReport] = React.useState(null);
			const [progress, setProgress] = React.useState(0);
			const [reportPreview, setReportPreview] = React.useState(null);
			const dialogRef = React.useRef(null);
			React.useEffect(() => {
				const dialog = dialogRef.current;
				if (!dialog) return undefined;
				if (!dialog.open) {
					if (typeof dialog.showModal === "function") dialog.showModal();
					else dialog.setAttribute("open", "");
				}
				return () => { if (dialog.open) dialog.close(); };
			}, []);
			React.useEffect(() => {
				let alive = true;
				setState({ loading: true, data: null, error: "" });
				api("GET", "/edu/api/analysis/classes/" + encodeURIComponent(classId) + "/six-dimension")
					.then((data) => { if (alive) setState({ loading: false, data, error: "" }); })
					.catch((error) => { if (alive) setState({ loading: false, data: null, error: error.message }); });
				return () => { alive = false; };
			}, [classId]);
			const generate = async () => {
				if (!state.data) return;
				setBusy(true); setMessage("正在生成详细学情报告…"); setReport(null); setProgress(6);
				const timer = setInterval(() => setProgress((value) => value >= 92 ? value : Math.min(92, value + Math.max(2, Math.round((92 - value) / 7)))), 450);
				try {
					const result = await api("POST", "/edu/api/analysis/classes/" + encodeURIComponent(classId) + "/report", { month: new Date().toISOString().slice(0, 7) });
					setReport(result); setProgress(100); setMessage("详细学情报告已生成");
					setTimeout(() => setProgress(0), 900);
				} catch (error) {
					setMessage(error && error.message ? error.message : "生成失败"); setProgress(0);
				} finally { clearInterval(timer); setBusy(false); }
			};
			const previewClassReport = async () => {
				if (!report) return;
				setReportPreview({ pages: 0, loading: true, message: "" });
				try {
					const info = await api("GET", "/edu/api/analysis/classes/" + encodeURIComponent(classId) + "/report/pages?month=" + encodeURIComponent(report.month || ""));
					setReportPreview({ pages: info.count || 0, loading: false, message: "" });
				} catch (error) { setReportPreview({ pages: 0, loading: false, message: error.message }); }
			};
			const data = state.data;
			const dark = typeof document !== "undefined" && (!!(document.documentElement && document.documentElement.hasAttribute("data-ds-dark-theme")) || !!(document.body && document.body.hasAttribute("data-ds-dark-theme")));
			const panelStyle = { maxWidth: "760px", background: dark ? "#242427" : "#fff", color: dark ? "#f5f5f7" : "#171717", backdropFilter: "none" };
			const dimensions = (data && data.dimensions) || [];
			const gates = (data && data.gates) || [];
			const layers = (data && data.layers) || [];
			const structure = data && data.class_structure;
			const focus = data && data.focus_counts;
			const knowledge = ((data && data.knowledge_points) || []).slice(0, 6);
			const weakest = knowledge[0];
			const summaryText = data ? [
				data.student_count == null ? "" : "共 " + data.student_count + " 人",
				structure && structure.mean != null ? "均分 " + structure.mean + "，标准差 " + structure.std : "",
				focus ? "需重点关注 " + (focus.attention_total || 0) + " 人" : "",
				weakest ? "最薄弱知识点「" + weakest.kp + "」掌握度 " + Math.round(Number(weakest.mastery) || 0) + "%" : "",
			].filter(Boolean).join("；") : "";
			return ReactDOM.createPortal(
				h("dialog", {
					ref: dialogRef,
					className: "edu-native-dialog",
					onCancel: (event) => { event.preventDefault(); onClose(); },
					onClick: (event) => { if (event.target === dialogRef.current) onClose(); },
				},
					h("div", { className: "edu-dialog-backdrop", style: { position: "static", inset: "auto", background: "transparent", zIndex: "auto" }, onClick: onClose },
					h("div", { className: "edu-dialog", style: panelStyle, onClick: (event) => event.stopPropagation(), role: "dialog", "aria-label": "班级学情分析" },
						h("div", { className: "edu-dialog-head" },
							h("h3", null, "班级学情分析"),
							h("button", { className: "edu-dialog-close", onClick: onClose }, "×")),
						h("div", { className: "edu-dialog-body" },
							h("p", { className: "edu-meta", style: { marginTop: 0 } }, (className || "当前班级") + " · 教师端班级聚合数据，不含学生个人明细"),
							state.loading ? h("p", { className: "edu-meta", role: "status" }, "正在读取班级学情数据…") : null,
							state.error ? h("p", { className: "edu-error" }, state.error) : null,
							data ? h("div", null,
								h("div", { className: "edu-stat-grid" },
									h("div", { className: "edu-stat" }, h("b", null, data.student_count == null ? "—" : data.student_count), h("span", null, "学生人数")),
									h("div", { className: "edu-stat" }, h("b", null, data.attempts == null ? "—" : data.attempts), h("span", null, "结构化作答样本")),
									h("div", { className: "edu-stat" }, h("b", null, gates.length && gates.every((gate) => gate.ok) ? "六维量化" : "独立定性"), h("span", null, "报告模式"))),
								h("div", { className: "edu-card", style: { marginTop: "12px", padding: "14px 16px" } },
									h("div", { className: "edu-meta", style: { marginBottom: "4px" } }, "综合学情"),
									h("p", { style: { margin: 0, fontSize: "13px", lineHeight: 1.65 } }, summaryText || "数据不足，暂不形成综合描述。"),
									h("div", { className: "edu-row", style: { marginTop: "10px", justifyContent: "flex-end" } },
										h("button", { className: "edu-btn edu-btn-sm edu-btn-primary", disabled: busy || !data, onClick: generate }, busy ? "生成中…" : "生成详细学情报告")),
									progress > 0 ? h("div", { style: { height: "4px", marginTop: "9px", borderRadius: "4px", background: "#ecece8", overflow: "hidden" } },
										h("i", { style: { display: "block", height: "100%", width: progress + "%", background: "#171717", transition: "width .25s ease" } })) : null,
									report ? h("div", { className: "edu-report-file", style: { marginTop: "10px" } },
										h("span", { className: "edu-report-glyph" }, "W"),
										h("div", { className: "edu-report-main", title: report.filename },
											h("div", null, report.filename),
											h("div", { className: "edu-meta" }, "班级学情分析报告 · " + (report.month || "") + " · Word 文档")),
										h("button", { className: "edu-btn edu-btn-sm", onClick: previewClassReport }, "预览"),
										h("a", { className: "edu-btn edu-btn-sm edu-btn-primary", href: "/edu" + report.download_url, download: true }, "下载")) : null,
									message ? h("p", { className: "edu-meta", role: "status", style: { marginTop: "6px" } }, message) : null),
								structure || focus ? h("div", { style: { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))", gap: "10px", marginTop: "12px" } },
									structure ? h("div", { className: "edu-card", style: { padding: "14px 16px" } },
										h("div", { className: "edu-meta" }, "班级结构 · " + (structure.exam_on || "")),
										h("div", { className: "edu-row", style: { alignItems: "baseline", gap: "10px", marginTop: "4px" } },
											h("b", { style: { fontSize: "24px" } }, structure.mean == null ? "—" : structure.mean),
											h("span", { className: "edu-meta" }, "均分")),
										h("div", { className: "edu-meta", style: { marginTop: "2px" } }, "标准差 " + (structure.std == null ? "—" : structure.std) + " · 样本 " + (structure.count || 0) + " 人")) : null,
									focus ? h("div", { className: "edu-card", style: { padding: "14px 16px" } },
										h("div", { className: "edu-meta" }, "重点关注规模 · 不点名"),
										h("div", { className: "edu-row", style: { alignItems: "baseline", gap: "10px", marginTop: "4px" } },
											h("b", { style: { fontSize: "24px" } }, focus.attention_total || 0),
											h("span", { className: "edu-meta" }, "人需重点关注")),
										h("div", { className: "edu-meta", style: { marginTop: "2px" } }, "距及格线 " + (focus.pass_near || 0) + " 人 · 距优秀线 " + (focus.excellent_near || 0) + " 人 · 低分 " + (focus.low || 0) + " 人")) : null) : null,
								knowledge.length ? h("div", { className: "edu-card", style: { marginTop: "12px", padding: "14px 16px" } },
									h("div", { className: "edu-meta", style: { marginBottom: "8px" } }, "共性短板 · 得分率最低的知识点"),
									knowledge.map((item) => h("div", { key: item.kp, style: { display: "grid", gridTemplateColumns: "1fr 44px", gap: "8px", alignItems: "center", marginTop: "6px" } },
										h("div", null,
											h("div", { className: "edu-row", style: { justifyContent: "space-between", gap: "8px" } }, h("span", null, item.kp), h("span", { className: "edu-meta" }, item.mastery == null ? "未采集" : Math.round(Number(item.mastery)) + "%")),
											h("div", { style: { height: "4px", borderRadius: "4px", background: "#ecece8", overflow: "hidden", marginTop: "3px" } }, h("i", { style: { display: "block", height: "100%", width: Math.max(0, Math.min(100, Number(item.mastery) || 0)) + "%", background: "#171717" } }))))) ) : null,
								dimensions.length ? h("div", { className: "edu-table-wrap", style: { marginTop: "12px" } },
									h("table", { className: "edu-table" },
										h("thead", null, h("tr", null, h("th", null, "维度"), h("th", null, "得分 / 等级"), h("th", null, "置信度"), h("th", null, "说明"))),
										h("tbody", null, dimensions.map((item) => {
											const risk = item.detail && item.detail.risk_level ? String(item.detail.risk_level) : "";
											const riskHits = item.detail && Array.isArray(item.detail.risk) ? item.detail.risk.join("；") : "";
											return h("tr", { key: item.key },
												h("td", null, item.name),
												h("td", null, item.key === "D6" ? (risk ? "风险等级：" + risk : "未计算") : (item.value == null ? "数据不足" : String(Math.round(Number(item.value) * 10) / 10))),
												h("td", null, item.conf == null ? "—" : String(item.conf)),
												h("td", null, riskHits || item.note || "—"));
										})))) : null,
								layers.length ? h("div", { style: { marginTop: "12px" } },
									h("div", { className: "edu-meta", style: { marginBottom: "6px" } }, "结构分布"),
									h("div", { className: "edu-row", style: { gap: "8px" } }, layers.map((item) => h("span", { key: item.key, className: "edu-tag" }, item.name + " " + item.student_count + " 人 · " + item.share + "%")))) : null,
								h("div", { style: { marginTop: "12px" } },
									h("div", { className: "edu-meta", style: { marginBottom: "6px" } }, "数据门禁"),
									h("div", { className: "edu-row", style: { gap: "8px" } }, gates.map((gate) => h("span", { key: gate.key, className: "edu-tag" }, (gate.ok ? "✓ " : "— ") + gate.label))))) : null,
							h("p", { className: "edu-meta" }, "报告只在教师端生成；不点名、不公开排名、不写入家长端。"),
							h("div", { className: "edu-row", style: { justifyContent: "flex-end", marginTop: "14px" } },
								h("button", { className: "edu-btn", onClick: onClose }, "关闭")),
							reportPreview ? h("div", { className: "edu-preview-modal", style: { position: "fixed", inset: "0", zIndex: "200", display: "flex", flexDirection: "column", padding: "20px" } },
								h("div", { className: "edu-row", style: { justifyContent: "space-between" } },
									h("h4", null, "班级学情分析报告"),
									h("button", { className: "edu-btn edu-btn-sm", onClick: () => setReportPreview(null) }, "关闭")),
								reportPreview.loading ? h("p", { className: "edu-meta" }, "加载中…") : null,
								reportPreview.message ? h("p", { className: "edu-error" }, reportPreview.message) : null,
								h("div", { style: { maxHeight: "72vh", overflow: "auto", padding: "10px", background: "#f4f5f7", borderRadius: "10px" } },
									Array.from({ length: reportPreview.pages || 0 }, (_unused, index) => {
										const pageNo = index + 1;
										return h("div", { key: pageNo, style: { margin: "10px auto", maxWidth: "900px", background: "#fff", borderRadius: "8px", overflow: "hidden" } },
											h("img", { src: "/edu/api/analysis/classes/" + encodeURIComponent(classId) + "/report/pages/" + pageNo + "?month=" + encodeURIComponent((report && report.month) || ""), alt: "第 " + pageNo + " 页", style: { width: "100%", display: "block" } }));
									}))) : null)))),
				document.body);
		}

		function ClassroomNative({ classId, className, classItems, onClassChange, studentItems }) {
			const hostRef = React.useRef(null);
			const [analysisOpen, setAnalysisOpen] = React.useState(false);
			const rootRef = React.useRef(null);
			const propsRef = React.useRef({ classId, className, classItems, onClassChange, studentItems });
			propsRef.current = { classId, className, classItems, onClassChange, studentItems };

			React.useEffect(() => {
				const host = hostRef.current;
				if (!host) return undefined;
				const syncTheme = () => {
					const root = document.documentElement;
					const body = document.body;
					const dark = !!(root && root.hasAttribute("data-ds-dark-theme")) || !!(body && body.hasAttribute("data-ds-dark-theme"));
					host.toggleAttribute("data-ds-dark-theme", dark);
				};
				syncTheme();
				const observer = new MutationObserver(syncTheme);
				observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-ds-dark-theme", "class"] });
				observer.observe(document.body, { attributes: true, attributeFilter: ["data-ds-dark-theme", "class"] });
				return () => observer.disconnect();
			}, []);

			React.useEffect(() => {
				const host = hostRef.current;
				if (!host) return undefined;
				let shadow = host.shadowRoot;
				if (!shadow) {
					shadow = host.attachShadow({ mode: "open" });
					const style = document.createElement("style");
					style.id = "edu-classroom-native-style";
					const rawParentStyles = Array.from(document.querySelectorAll("style"))
						.map((item) => item.textContent || "")
						.filter((text) => text.includes(".edu-") || text.includes("--edu-"))
						.join("\n");
					const darkPlaceholder = "__EDU_DARK_HOST__";
					const parentStyles = rawParentStyles
						.replaceAll("html[data-ds-dark-theme]", darkPlaceholder)
						.replaceAll("[data-ds-dark-theme]", darkPlaceholder)
						.replaceAll(darkPlaceholder, ":host([data-ds-dark-theme])");
					style.textContent = [
						":host{display:block;position:relative;width:100%;height:100%;overflow:hidden;border-radius:20px}",
						parentStyles,
						CLASSROOM_CSS.replaceAll(":root", ":host").replaceAll("html[data-ds-dark-theme]", ":host([data-ds-dark-theme])"),
					].join("\n");
					const override = document.createElement("style");
					override.id = "edu-classroom-native-overrides";
					override.textContent = [
						":host{--red:#e5483b;--red-soft:#fdecea;--blue:#2f7ff0;--blue-soft:#e8f1fe;--amber:#e89a0c;--amber-soft:#fdf3df;--green:#1d9a57;--green-soft:#e6f5ec;--tag-bg:#f8eee8;--tag-ink:#ad5136}",
						":host([data-ds-dark-theme]){--red:#e5483b;--red-soft:#4a2826;--blue:#2f7ff0;--blue-soft:#1c2b3f;--amber:#e89a0c;--amber-soft:#3a2d16;--green:#1d9a57;--green-soft:#1b3326;--tag-bg:#3a2b29;--tag-ink:#ffaaa5}",
						":host{font-family:'PingFang SC','HarmonyOS Sans SC','Microsoft YaHei UI','Microsoft YaHei',system-ui,sans-serif;font-size:14px;line-height:1.5;color:#171717}",
						".app{position:absolute!important;inset:0!important;display:block!important}",
						".main{position:absolute!important;inset:0!important;overflow:hidden!important}",
						".class-page{position:absolute!important;inset:0!important}",
						".stage{position:absolute!important;inset:0!important}",
						".seg button.on,.dock .seg button.on{background:#171717!important;color:#fff!important}",
						".dock .seg button{color:#52525b}",
						".classroom-hover-card{position:absolute;z-index:30;width:190px;padding:12px 14px;border:1px solid #ececea;border-radius:14px;background:#fff;box-shadow:0 18px 44px -18px rgba(0,0,0,.38);pointer-events:auto}",
						".classroom-hover-name{font-size:14px;font-weight:650;color:#171717}",
						".classroom-hover-meta{font-size:11.5px;color:#77756f;margin:3px 0 9px}",
						".classroom-hover-card .btn{height:28px;padding:0 10px;width:100%;background:#171717!important;color:#fff!important;border:0!important;border-radius:8px!important}",
						".drawer .edu-radar{max-width:none!important}",
						".drawer .edu-radar svg{max-width:100%!important;max-height:none!important}",
						".student-trend-chart{width:100%;height:auto;display:block}",
						".student-trend-grid{stroke:#ecebe6;stroke-width:1}",
						".student-trend-base{stroke:#cfcec7;stroke-width:1}",
						".student-trend-line{fill:none;stroke:#2f7ff0;stroke-width:2;stroke-linejoin:round;stroke-linecap:round}",
						".student-trend-dot{fill:#2f7ff0}",
						".student-trend-axis{font-family:'Microsoft YaHei',sans-serif;font-size:10px;fill:#8b8a85}",
						":host([data-ds-dark-theme]) .scene-svg .lbl{fill:#f5f5f7;stroke:#242427}",
						":host([data-ds-dark-theme]) .tbl-wrap,:host([data-ds-dark-theme]) .tbl th{background:#242427!important;color:#f5f5f7!important}",
						":host([data-ds-dark-theme]) .badge .badge-bg{fill:#e7e7eb!important}",
						":host([data-ds-dark-theme]) .badge .badge-tx{fill:#171717!important}",
						":host([data-ds-dark-theme]) .badge.light .badge-bg{fill:#2c2c2e!important;stroke:#4a4a4f!important}",
						":host([data-ds-dark-theme]) .badge.light .badge-tx{fill:#f5f5f7!important}",
						":host([data-ds-dark-theme]) .badge.up .badge-bg{fill:#2e7d54!important}",
						":host([data-ds-dark-theme]) .badge.up .badge-tx{fill:#fff!important}",
						":host([data-ds-dark-theme]) .badge.down .badge-bg{fill:#a64035!important}",
						":host([data-ds-dark-theme]) .badge.down .badge-tx{fill:#fff!important}",
						":host([data-ds-dark-theme]) .seat .tint{mix-blend-mode:screen!important;opacity:.14!important}",
						".seat.drop-on .hit{fill:rgba(47,127,240,.18)!important;stroke:#2f7ff0!important;stroke-width:2!important}",
						":host([data-ds-dark-theme]) .seat.drop-on .hit{fill:rgba(143,180,255,.18)!important;stroke:#8fb4ff!important}",
						":host([data-ds-dark-theme]) .scene-svg .desk-g{filter:brightness(.42) saturate(.78)}",
						":host([data-ds-dark-theme]) .scene-svg .seat > rect[fill='#f0f0ef']{fill:#2c2c2e!important;stroke:#3a3a3c!important}",
						":host([data-ds-dark-theme]) .scene-svg .seat rect[fill='#cfd0d2']{fill:#4a4a4f!important}",
						":host([data-ds-dark-theme]) .scene-svg .seat rect[fill='#fff']{fill:#3a3a3c!important}",
						":host([data-ds-dark-theme]) .scene-svg #gChair stop{stop-color:#3a3a3c!important}",
						":host([data-ds-dark-theme]) .scene-svg #gChair stop:last-child{stop-color:#2c2c2e!important}",
						":host([data-ds-dark-theme]) .tbl td{border-color:rgba(255,255,255,.08)!important;color:#e7e7eb!important}",
						":host([data-ds-dark-theme]) .tbl tbody tr:hover td{background:#2c2c2e!important}",
						":host([data-ds-dark-theme]) .kpi{background:#242427!important;color:#f5f5f7!important}",
						":host([data-ds-dark-theme]) .subbar,:host([data-ds-dark-theme]) .dock .seg{background:#242427!important;color:#f5f5f7!important}",
						":host([data-ds-dark-theme]) .btn-light{background:#2c2c2e!important;color:#f5f5f7!important;border-color:rgba(255,255,255,.14)!important}",
						":host([data-ds-dark-theme]) .btn-dark{background:#f5f5f7!important;color:#171717!important;border-color:#f5f5f7!important}",
						":host([data-ds-dark-theme]) .btn-dark:hover{background:#e7e7eb!important;border-color:#e7e7eb!important}",
						":host([data-ds-dark-theme]) .sel,:host([data-ds-dark-theme]) .inp{background:#2c2c2e!important;color:#f5f5f7!important;border-color:rgba(255,255,255,.16)!important}",
						":host([data-ds-dark-theme]) .dr-hero .ava{background:#242427!important}",
						":host([data-ds-dark-theme]) .tl-item::before{background:#242427!important;box-shadow:0 0 0 2px #f5f5f7!important}",
						":host([data-ds-dark-theme]) .scene-svg .plate{fill:#b8b8be}",
						":host([data-ds-dark-theme]) .scene-svg .seatno{fill:#8f8f96}",
						":host([data-ds-dark-theme]) .classroom-hover-card{background:#242427;border-color:rgba(255,255,255,.14);box-shadow:0 18px 44px -18px rgba(0,0,0,.72)}",
						":host([data-ds-dark-theme]) .classroom-hover-name{color:#f5f5f7}",
						":host([data-ds-dark-theme]) .classroom-hover-meta{color:#a1a1a8}",
						":host([data-ds-dark-theme]) .classroom-hover-card .btn{background:#f5f5f7!important;color:#171717!important}",
						":host([data-ds-dark-theme]) .student-trend-line{stroke:#8fb4ff}",
						":host([data-ds-dark-theme]) .student-trend-dot{fill:#8fb4ff}",
						":host([data-ds-dark-theme]) .student-trend-axis{fill:#98989e}",
						":host([data-ds-dark-theme]) .student-trend-grid{stroke:rgba(255,255,255,.1)}",
						":host([data-ds-dark-theme]) .student-trend-base{stroke:rgba(255,255,255,.2)}",
						":host([data-ds-dark-theme]) .dr-tools .btn-dark{background:#f5f5f7!important;color:#171717!important;border-color:#f5f5f7!important}",
						":host([data-ds-dark-theme]) .dr-tools .modal-x{background:#f5f5f7!important;color:#171717!important}",
						":host([data-ds-dark-theme]) .drawer .tabs button.on::after{background:#f5f5f7!important}",
						".dr-tools .btn-dark,.dr-tools .btn-dark:hover{background:#171717!important;color:#fff!important;border-color:#171717!important}",
						".dr-tools .modal-x{width:40px!important;height:40px!important;background:#171717!important;color:#fff!important;border-radius:50%!important;display:grid!important;place-items:center!important;font-size:22px!important;line-height:1!important}",
						".tabs button.on::after{content:''!important;position:absolute!important;left:0!important;right:0!important;bottom:-1px!important;height:2px!important;background:#171717!important;border-radius:2px!important}",

					].join("\n");
					const mountHost = document.createElement("div");
					mountHost.id = "edu-classroom-native-root";
					mountHost.style.cssText = "position:absolute;inset:0;overflow:hidden";
					shadow.appendChild(style);
					shadow.appendChild(override);
					shadow.appendChild(mountHost);
				}
				const mount = shadow.getElementById("edu-classroom-native-root");
				if (!mount) return undefined;
				if (!rootRef.current) rootRef.current = ReactDOM.createRoot(mount);
				rootRef.current.render(h(ClassroomRoot, propsRef.current));
				return () => {
					if (rootRef.current) { rootRef.current.unmount(); rootRef.current = null; }
				};
			}, []);

			React.useEffect(() => {
				if (rootRef.current) rootRef.current.render(h(ClassroomRoot, propsRef.current));
			}, [classId, className, studentItems]);

			return h("div", { className: "edu-classroom-page" },
				h("div", { className: "edu-class-picker" },
					h("span", null, "班级"),
					h("select", { className: "edu-select", value: classId, onChange: (event) => { if (onClassChange) onClassChange(event.target.value); } },
						classItems.map((item) => h("option", { key: item.id, value: item.id }, item.name))),
					h("button", { type: "button", className: "edu-btn edu-btn-sm", disabled: !classId, onClick: () => setAnalysisOpen(true) }, "班级学情")),
				h("div", { ref: hostRef, style: { position: "absolute", inset: 0, overflow: "hidden", borderRadius: "20px" } }),
				analysisOpen && classId
					? h(ClassroomAnalysisDialog, { classId, className, onClose: () => setAnalysisOpen(false) })
					: null);
		}

		function ClassroomEmbed(props) { return h(ClassroomNative, props); }
		function StudentTab() {
			const [classes] = useApi("/edu/api/org/classes");
			const [profile] = useApi("/edu/api/profile");
			const [classId, setClassId] = useState("");
			useEffect(() => {
				const allowed = (profile.data && profile.data.classes) || [];
				const filtered = ((classes.data && classes.data.items) || []).filter((item) => !allowed.length || allowed.includes(item.name));
				if (!classId && filtered.length) setClassId(filtered[0].id);
			}, [classes.data, profile.data]);
			const [students, refreshStudents] = useApi(classId ? "/edu/api/class-edu/classes/" + classId + "/students" : "/edu/api/class-edu/classes/0000/students", [classId]);
			const [timetable] = useApi(classId ? "/edu/api/org/classes/" + classId + "/timetable" : "/edu/api/org/classes/0000/timetable", [classId]);
			const [selected, setSelected] = useState("");
			const [classView, setClassView] = useState("classroom");
			const [notes, refreshNotes] = useApi(selected ? "/edu/api/class-edu/students/" + selected + "/notes" : "/edu/api/class-edu/students/0000/notes", [selected]);
			const [cards, refreshCards] = useApi(selected ? "/edu/api/class-edu/students/" + selected + "/cards" : "/edu/api/class-edu/students/0000/cards", [selected]);
			const [student, setStudent] = useState({ name: "", student_no: "", seat_no: "" });
			const [note, setNote] = useState({ kind: "observation", detail: "" });
			const [card, setCard] = useState({ observe: "", evidence: "", next_step: "" });
			const [reviewNote, setReviewNote] = useState("");
			const [error, setError] = useState("");
			const [caseDraft, setCaseDraft] = useState({ cardId: "", text: "" });
			const [caseChecks, setCaseChecks] = useState({ deidentified: false, accurate: false, boundary: false });
			const [caseMessage, setCaseMessage] = useState("");

			const startCase = (entry) => {
				setCaseDraft({
					cardId: entry.id,
					text: "情境：" + entry.observe + "\n事实与证据：" + entry.evidence + "\n处理与后续：" + entry.next_step,
				});
				setCaseMessage("");
			};

			const submitCase = async () => {
				setCaseMessage("");
				try {
					await api("POST", "/edu/api/kb/publish-case", {
						card_id: caseDraft.cardId,
						case_text: caseDraft.text,
						checks: caseChecks,
					});
					setCaseMessage("已提交学校共享库审核；敏感信息不会进入共享库");
					setCaseDraft({ cardId: "", text: "" });
				} catch (failure) { setCaseMessage(failure.message); }
			};

			const allowedClasses = (profile.data && profile.data.classes) || [];
			const classItems = ((classes.data && classes.data.items) || []).filter((item) => !allowedClasses.length || allowedClasses.includes(item.name));
			const studentItems = (students.data && students.data.items) || [];
			const studentOptions = studentItems.map((entry) => ({ value: entry.id, label: entry.name + (entry.seat_no ? "（" + entry.seat_no + "）" : "") }));
			const currentClassName = (classItems.find((entry) => entry.id === classId) || {}).name || "";
			const classAssignments = ((profile.data && profile.data.assignments) || []).filter((item) => item.class_name === currentClassName);
			const isHead = ((profile.data && profile.data.roles) || []).includes("class_teacher")
				|| classAssignments.some((item) => item.role === "head_teacher");
			const canViewAnalysis = isHead || classAssignments.some((item) => item.role === "subject_teacher" && item.subject);
			const identityLabel = isHead
				? "当前身份：班主任" + (classAssignments.find((item) => item.role === "subject_teacher" && item.subject) ? " · " + classAssignments.find((item) => item.role === "subject_teacher" && item.subject).subject : "")
				: classAssignments.length ? "当前身份：任课老师 · " + classAssignments.filter((item) => item.subject).map((item) => item.subject).join("、") : "当前身份：未配置";
			const weekdays = (timetable.data && timetable.data.weekdays) || [];
			const periodNumbers = [...new Set(weekdays.flatMap((day) => (day.slots || []).map((entry) => Number(entry.period))))].filter((value) => value > 0).sort((a, b) => a - b);
			const periodRows = periodNumbers.length ? periodNumbers : [1, 2, 3, 4, 5, 6, 7, 8];
			useEffect(() => {
				if (!studentItems.length) { if (selected) setSelected(""); return; }
				if (!studentItems.some((item) => item.id === selected)) setSelected(studentItems[0].id);
			}, [classId, students.data]);

			const noteItems = (notes.data && notes.data.items) || [];
			const cardItems = (cards.data && cards.data.items) || [];

			const addStudent = async () => {
				setError("");
				try {
					await api("POST", "/edu/api/class-edu/students", { class_id: classId, name: student.name, student_no: student.student_no, seat_no: student.seat_no });
					setStudent({ name: "", student_no: "", seat_no: "" });
					refreshStudents();
				} catch (failure) { setError(failure.message); }
			};
			const addNote = async () => {
				setError("");
				try {
					await api("POST", "/edu/api/class-edu/students/" + selected + "/notes", { kind: note.kind, detail: note.detail });
					setNote({ ...note, detail: "" });
					refreshNotes();
				} catch (failure) { setError(failure.message); }
			};
			const addCard = async () => {
				setError("");
				try {
					await api("POST", "/edu/api/class-edu/students/" + selected + "/cards", card);
					setCard({ observe: "", evidence: "", next_step: "" });
					refreshCards();
				} catch (failure) { setError(failure.message); }
			};
			const review = async (id, state) => {
				setError("");
				try {
					await api("POST", "/edu/api/class-edu/cards/" + id + "/review", { state, note: reviewNote });
					setReviewNote("");
					refreshCards();
				} catch (failure) { setError(failure.message); }
			};

			const currentStudent = studentItems.find((item) => item.id === selected) || {};
			return h(ClassroomEmbed, { classId, className: currentClassName, classItems, onClassChange: (value) => { setClassId(value); setSelected(""); }, studentItems });
		}

		// ---------- 教学资源库 ----------

		function KnowledgeTab() {
			const [list, refreshList] = useApi("/edu/api/knowledge");
			const [form, setForm] = useState({ title: "", body: "" });
			const [query, setQuery] = useState("");
			const [hits, setHits] = useState(null);
			const [center, setCenter] = useState(null);
			const [error, setError] = useState("");
			const [subForm, setSubForm] = useState({ corpus: "school", title: "", body: "" });
			const [mine, setMine] = useState([]);
			const [popular] = useApi("/edu/api/kb/documents?limit=4");
			const [personalFiles, refreshPersonalFiles] = useApi("/edu/api/knowledge/files");
			const [subMessage, setSubMessage] = useState("");
			const [reader, setReader] = useState(null);
			const [corpus, setCorpus] = useState("all");
			const [panel, setPanel] = useState("");
			const dshSession = services && services.remote && services.remote.session;

			const importTextFile = (file, onDone, onError, target = "own") => {
				if (!file) return;
				if (file.size > 20 * 1024 * 1024) { (onError || setError)("文件不能超过 20MB"); return; }
				const reader = new FileReader();
				reader.onload = async () => {
					try {
						const encoded = String(reader.result || "").split(",")[1] || "";
						const imported = await api("POST", "/edu/api/knowledge/import-file", { filename: file.name, data: encoded, target });
						onDone(imported.body, imported.title);
					} catch (failure) { (onError || setError)(failure.message); }
				};
				reader.onerror = () => (onError || setError)("文件读取失败");
				reader.readAsDataURL(file);
			};

			const filePicker = (label, selected, onPick) => h("label", { className: "edu-file" },
				h("span", { className: "edu-file-mark" }, "+"),
				h("span", { className: "edu-file-copy" },
					h("strong", null, selected ? "已选择：" + selected : label),
					h("span", null, "支持 PDF、Word、PPT、Excel 与文本文件，最大 20MB")),
				h("input", { type: "file", accept: ".pdf,.docx,.pptx,.xlsx,.txt,.md,.csv,.json,.log", onChange: (event) => onPick(event.target.files && event.target.files[0]) }));

			const openReader = async (hit) => {
				setReader({ loading: true });
				try {
					if (hit.local_path && dshSession && typeof dshSession.openWorkspacePath === "function") {
						await dshSession.openWorkspacePath({ path: hit.local_path, action: "reveal" });
						setReader(null);
						return;
					}
					if (hit.scope === "own") {
						const doc = await api("GET", "/edu/api/knowledge/" + hit.document_id);
						setReader({ data: { title: doc.title, body: doc.body, source: "我的资料", zone: "private" } });
					} else {
						const doc = await api("GET", "/edu/api/kb/documents/" + hit.document_id + "/read");
						setReader({ data: doc });
					}
				} catch (failure) { setReader({ error: failure.message }); }
			};

			useEffect(() => {
				let alive = true;
				api("GET", "/edu/api/kb/submissions/mine")
					.then((result) => { if (alive) setMine((result.items || []).filter((item) => !item.created_at || item.created_at >= "2026-11-30T00:00:00+08:00")); })
					.catch(() => { /* 未登录或本机未同步时不显示 */ });
				return () => { alive = false; };
			}, []);

			const submitToLibrary = async () => {
				setSubMessage("");
				try {
					await api("POST", "/edu/api/kb/submit", subForm);
					setSubForm({ corpus: "school", title: "", body: "" });
					setSubMessage("已提交，等学校管理员审核");
					const result = await api("GET", "/edu/api/kb/submissions/mine");
					setMine((result.items || []).filter((item) => !item.created_at || item.created_at >= "2026-11-30T00:00:00+08:00"));
					setPanel("");
				} catch (failure) { setSubMessage(failure.message); }
			};

			const openKnowledgeFolder = async () => {
				setError("");
				try {
					const data = await api("GET", "/edu/api/knowledge/path");
					const path = String((data && data.path) || "");
					if (dshSession && typeof dshSession.openWorkspacePath === "function") {
						await dshSession.openWorkspacePath({ path });
						return;
					}
					setError("无法打开个人库文件夹");
				} catch (failure) { setError(failure.message); }
			};
			const own = (list.data && list.data.own) || [];
			const popularDocs = (popular.data && popular.data.items) || [];
			const resourceGlyph = (title) => {
				const name = String(title || "").toLowerCase();
				if (name.endsWith(".pptx") || name.includes("课件")) return "P";
				if (name.endsWith(".docx") || name.includes("教案") || name.includes("文档")) return "W";
				if (name.endsWith(".xlsx")) return "X";
				if (name.endsWith(".mp3")) return "M";
				return "文";
			};
			const resourceRow = (doc, scope) => h("button", { key: scope + doc.id, type: "button", className: "edu-resource-row", onClick: () => openReader({ scope, document_id: doc.id }) },
				h("span", { className: "edu-resource-glyph" }, resourceGlyph(doc.title)),
				h("span", { className: "edu-resource-row-main" },
					h("strong", null, doc.title || "未命名资料"),
					h("span", { className: "edu-meta" }, scope === "own" ? "我的资料" : "校本/通用资料")),
				h("span", { className: "edu-resource-size" }, Math.max(1, Math.round(String(doc.body || "").length / 1024)) + " KB"));

			const add = async () => {
				setError("");
				try {
					await api("POST", "/edu/api/knowledge", { title: form.title, body: form.body });
					setForm({ title: "", body: "" });
					refreshList();
					if (refreshPersonalFiles) await refreshPersonalFiles();
					setPanel("");
				} catch (failure) { setError(failure.message); }
			};
			const remove = async (id) => {
				setError("");
				try { await api("DELETE", "/edu/api/knowledge/" + id); refreshList(); }
				catch (failure) { setError(failure.message); }
			};
			const renderBody = (body) => String(body || "").split("\n").map((line, index) => {
				const match = line.match(/https?:\/\/[^\s]+/);
				if (!match) return h("p", { key: index, style: { margin: "4px 0" } }, line);
				const url = match[0];
				const before = line.slice(0, line.indexOf(url));
				return h("p", { key: index, style: { margin: "4px 0" } }, before,
					h("a", { href: url, target: "_blank", rel: "noreferrer" }, url));
			});

			const search = async () => {
				setError("");
				try {
					const scope = corpus === "all" ? "" : corpus;
					const result = await api("GET", "/edu/api/knowledge/search?q=" + encodeURIComponent(query) + "&corpus=" + encodeURIComponent(scope) + "&limit=20");
					setHits(result.items || []);
					setCenter(result.center || null);
				}
				catch (failure) { setError(failure.message); }
			};

			const personalFilesList = (personalFiles.data && personalFiles.data.items) || [];
			const personalFileRow = (file) => h("button", {
				key: file.path, type: "button", className: "edu-resource-row", onClick: () => openPersonalFile(file),
			},
				h("span", { className: FileTypeIcon ? "edu-resource-glyph edu-file-glyph-native" : "edu-resource-glyph" },
					FileTypeIcon ? h(FileTypeIcon, { path: file.filename, size: 20 }) : (/\.(pptx?|docx?)$/i.test(file.filename) ? "W" : "文")),
				h("span", { className: "edu-resource-row-main" },
					h("strong", null, file.filename || "未命名资料"),
					h("span", { className: "edu-meta" }, "我的资料")),
				h("span", { className: "edu-resource-size" }, fileSizeText ? fileSizeText(file.size) : Math.max(1, Math.round(file.size / 1024)) + " KB"));
			const openPersonalFile = async (file) => {
				const suffix = String(file.filename || "").toLowerCase().match(/\.[^.]+$/)?.[0] || "";
				const contentUrl = "/edu/api/knowledge/files/content?path=" + encodeURIComponent(file.path);
				setReader({ loading: true, title: file.filename });
				try {
					if ([".docx", ".pptx", ".xlsx", ".doc", ".ppt", ".xls"].includes(suffix)) {
						const office = services && services.remote && services.remote.officeToPdf;
						const list = services && services.sessions && services.sessions.list;
						const state = list && list.getSnapshot ? list.getSnapshot() : null;
						const sessionId = state && state.ids && state.ids[0];
						if (office && typeof office.render === "function" && sessionId) {
							const result = await office.render(String(sessionId), String(file.path).replace(/\\/g, "/"), "foreground", new AbortController().signal);
							const bytes = result && result.ok === true && result.value ? (result.value.data || result.value.pdf) : null;
							if (bytes && bytes.byteLength) { setReader({ title: file.filename, pdfUrl: URL.createObjectURL(new Blob([bytes], { type: "application/pdf" })) }); return; }
						}
					}
					if (suffix === ".pdf") { setReader({ title: file.filename, pdfUrl: contentUrl }); return; }
					if ([".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"].includes(suffix)) { setReader({ title: file.filename, imageUrl: contentUrl }); return; }
					if ([".txt", ".md", ".csv", ".json", ".log", ".xml", ".html"].includes(suffix)) {
						const response = await fetch(contentUrl);
						if (!response.ok) throw new Error("读取失败：" + response.status);
						setReader({ title: file.filename, text: await response.text() }); return;
					}
					if (dshSession && typeof dshSession.openWorkspacePath === "function") { await dshSession.openWorkspacePath({ path: file.path }); setReader(null); return; }
					setReader({ title: file.filename, text: "该格式暂不支持内嵌预览，请使用系统打开。" });
				} catch (failure) { setReader({ title: file.filename, text: (failure && failure.message) || "预览失败" }); }
			};
						return h("div", { className: "edu-knowledge" },
					h("header", { className: "edu-knowledge-head" },
						h("div", null,
										h("h1", null, "校内与通用资料"))),
				h("section", { className: "edu-knowledge-searchbar" },
					h("select", { className: "edu-select edu-knowledge-scope", "aria-label": "资料类型", value: corpus, onChange: (event) => { setCorpus(event.target.value); setHits(null); } },
						[["all", "全部资料"], ["public", "通用资料"], ["school", "校内资料"], ["own", "个人资料"]].map(([value, label]) =>
							h("option", { key: value, value }, label))),
					h("input", { className: "edu-input", placeholder: "搜索资料名称", value: query, onChange: (event) => setQuery(event.target.value), onKeyDown: (event) => { if (event.key === "Enter") search(); } }),
					h("button", { className: "edu-btn edu-btn-primary", onClick: search }, "搜索")),
				h(ErrorLine, { error: error }),
					center && center.ok === false && corpus !== "own"
						? h("p", { className: "edu-meta" }, "校内中心暂不可用" + (center.error ? "（" + center.error + "）" : "") + "，这次没有返回公共/校本资料。")
						: null,
				h("div", { className: "edu-knowledge-columns" },
					h("section", { className: "edu-card edu-knowledge-list-card" },
						h("h3", null, "最近上传"),
						personalFilesList.length ? h("div", { className: "edu-resource-list edu-scroll" }, personalFilesList.slice(0, 4).map(personalFileRow)) : h(Empty, { text: "还没有上传过资料" })),
					h("section", { className: "edu-card edu-knowledge-list-card" },
						h("h3", null, "热门资料"),
						popularDocs.length ? h("div", { className: "edu-resource-list edu-scroll" }, popularDocs.slice(0, 4).map((doc) => resourceRow(doc, "public"))) : h(Empty, { text: "暂无热门资料" }))),
				hits === null ? null : h("div", { className: "edu-card edu-knowledge-results" },
					h("h3", null, "检索结果"),
					hits.length === 0 ? h(Empty, { text: "没有命中；换一个更具体的词" })
						: h("ul", { className: "edu-list" }, hits.map((hit, index) =>
							h("li", { key: index, className: "edu-item", style: { cursor: "pointer" }, onClick: () => openReader(hit) },
								h("div", null, hit.title, h("span", { className: "edu-tag" }, hit.scope === "own" || hit.corpus === "private" ? "个人" : hit.scope === "public" || hit.corpus === "public" ? "通用" : "校内")),
								h("div", { className: "edu-meta" }, hit.excerpt))))),
				h("section", { className: "edu-knowledge-cta" },
					h("div", null, h("strong", null, "没有找到需要的资料？"), h("p", { className: "edu-meta" }, "补充本地资料，或共享到学校库。")),
					h("button", { type: "button", className: "edu-btn edu-btn-sm", onClick: () => setPanel("supplement") }, "补充文件 →")),
				h("section", { className: "edu-card", style: { marginTop: "14px" } },
					h("div", { className: "edu-row", style: { justifyContent: "space-between", alignItems: "center" } },
						h("h3", null, "个人库"),
						h("button", { type: "button", className: "edu-btn edu-btn-sm", onClick: openKnowledgeFolder }, "打开个人库文件夹")),
					personalFilesList.length ? h("div", { className: "edu-resource-list edu-scroll" }, personalFilesList.map(personalFileRow)) : h(Empty, { text: "个人库还没有资料" })),
				h("section", { className: "edu-card", style: { marginTop: "14px" } },
					h("h3", null, "审核状态"),
					mine.length ? h("ul", { className: "edu-list edu-scroll", style: { marginTop: "8px" } }, mine.map((item) =>
						h("li", { key: item.id, className: "edu-item" },
							h("div", null, item.title, h("span", { className: "edu-tag" }, item.status === "pending" ? "待审" : item.status === "approved" ? "已入库" : "已驳回")),
							item.review_note ? h("div", { className: "edu-meta" }, item.review_note) : null))) : h(Empty, { text: "暂无提交记录" })),
				panel === "supplement" ? h("div", { className: "edu-dialog-backdrop", onClick: () => setPanel("") },
					h("div", { className: "edu-dialog", onClick: (event) => event.stopPropagation() },
						h("div", { className: "edu-dialog-head" }, h("h3", null, "补充文件"),
							h("button", { type: "button", className: "edu-dialog-close", "aria-label": "关闭", onClick: () => setPanel("") }, "×")),
						h("div", { className: "edu-dialog-body" },
							h("div", { className: "edu-card", style: { marginBottom: "12px" } },
								h("h4", null, "加入个人库"),
								h("p", { className: "edu-meta" }, "文件保存在本机个人库，原件不上传中心。"),
								filePicker("选择个人库文件", form.title, (file) => importTextFile(file, async () => { await refreshPersonalFiles(); setPanel(""); }, setError, "own"))),
							h("div", { className: "edu-card" },
								h("h4", null, "上传校内库"),
								h("p", { className: "edu-meta" }, "提交后由学校管理员审核，通过才进入校内库。"),
								filePicker("选择校内库文件", subForm.title, (file) => importTextFile(file, (text, name) => setSubForm((current) => ({ ...current, corpus: "school", title: name, body: text })), setSubMessage, "school")),
								h("button", { className: "edu-btn edu-btn-primary", style: { marginTop: "8px" }, onClick: submitToLibrary }, "提交审核"),
								subMessage ? h("p", { className: "edu-meta" }, subMessage) : null)))) : null,
				reader ? h("div", { className: "edu-dialog-backdrop", onClick: () => setReader(null) },
					h("div", { className: "edu-dialog", onClick: (event) => event.stopPropagation() },
						h("div", { className: "edu-dialog-head" }, h("h3", null, reader.title || (reader.data && reader.data.title) || "资料预览"),
							h("button", { type: "button", className: "edu-dialog-close", "aria-label": "关闭", onClick: () => setReader(null) }, "×")),
						h("div", { className: "edu-dialog-body" },
							reader.error ? h("p", { className: "edu-meta" }, reader.error) : null,
							reader.loading ? h(Empty, { text: "加载中…" }) : null,
							reader.pdfUrl ? h("iframe", { src: reader.pdfUrl, title: reader.title || "资料预览", style: { width: "100%", height: "70vh", border: "1px solid rgba(128,128,128,.25)", borderRadius: "8px", background: "#fff" } }) : null,
							reader.imageUrl ? h("img", { src: reader.imageUrl, alt: reader.title || "资料预览", style: { maxWidth: "100%", maxHeight: "70vh", display: "block", margin: "0 auto" } }) : null,
							reader.text ? h("pre", { className: "edu-minutes" }, reader.text) : null,
							reader.data ? h("div", null,
								h("p", { className: "edu-meta" }, "来源：" + (reader.data.source || "—") + " · 归属：" + (reader.data.zone || "—") + " · 只读"),
								h("div", { className: "edu-minutes" }, renderBody(reader.data.body))) : null))) : null);

		}

		// ---------- 设置 ----------

		function SettingsTab() {
			const [host] = useApi("/edu/-/host");
			const [settings, refresh] = useApi("/edu/api/settings");
			const [caps] = useApi("/edu/api/capabilities");
			const [channel, setChannel] = useState({ mode: "group", wecom_group_webhook: "", dingtalk_group_webhook: "", dingtalk_group_secret: "" });
			const [channelMessage, setChannelMessage] = useState("");
			const [error, setError] = useState("");
			const [busy, setBusy] = useState(false);

			const custom = (settings.data && settings.data.workspace_dir) || "";
			const effective = (host.data && host.data.workspaceRoot) || "加载中…";

			const choose = async () => {
				setError("");
				if (!services || typeof services.uiWorkspace.pickDirectory !== "function") {
					setError("当前客户端不支持目录选择，请更新工作台");
					return;
				}
				setBusy(true);
				try {
					const path = await services.uiWorkspace.pickDirectory();
					if (!path) return;
					await api("PUT", "/edu/api/settings/workspace", { workspace_dir: path });
					refresh();
				} catch (failure) { setError(failure.message); }
				finally { setBusy(false); }
			};

			const reset = async () => {
				setError("");
				setBusy(true);
				try {
					await api("PUT", "/edu/api/settings/workspace", { workspace_dir: "" });
					refresh();
				} catch (failure) { setError(failure.message); }
				finally { setBusy(false); }
			};

			useEffect(() => {
				api("GET", "/edu/api/settings/parent-channel")
					.then((data) => setChannel(data))
					.catch(() => { /* 未配置时用默认值 */ });
			}, []);

			const saveChannel = async () => {
				setChannelMessage("");
				try {
					setChannel(await api("PUT", "/edu/api/settings/parent-channel", channel));
					setChannelMessage("已保存，家长不需要额外操作");
				} catch (failure) { setChannelMessage(failure.message); }
			};

			const packs = (caps.data && caps.data.items) || [];

			return h("div", { className: "edu-cols" },
				h("div", { className: "edu-col" },
					h("div", { className: "edu-card" },
						h("h3", null, "工作区位置"),
						h(ErrorLine, { error: error || settings.error }),
						h("p", { className: "edu-meta" }, "当前生效：", effective),
						h("p", { className: "edu-meta" }, custom ? "下次启动：" + custom : "下次启动：产品默认位置"),
						h("div", { className: "edu-row", style: { marginTop: "8px" } },
							h("button", { className: "edu-btn edu-btn-primary", disabled: busy, onClick: choose }, "选择目录"),
							custom ? h("button", { className: "edu-btn", disabled: busy, onClick: reset }, "恢复默认") : null),
						h("p", { className: "edu-meta" }, "设置跟着账号走，换电脑登录也生效；保存后下次启动工作台时切换。教学资料本身存在本机，公共库与校本资料从校内中心读取。"))),
				h("div", { className: "edu-col" },
					h("div", { className: "edu-card", style: { display: "none" } },
						h("h3", null, "家长通知方式"),
						h("p", { className: "edu-meta" }, "推荐班级群：家长在原来的群里看通知，不需要关注新应用。"),
						h("label", { className: "edu-field" }, h("span", null, "方式"),
							h("select", { className: "edu-select", value: channel.mode, onChange: (event) => setChannel({ ...channel, mode: event.target.value }) },
								h("option", { value: "group" }, "班级群（家长无需操作）"),
								h("option", { value: "school" }, "学校通知（家长需已关注）"))),
						channel.mode === "group"
							? h("div", null,
								h("input", { className: "edu-input", style: { width: "100%" }, placeholder: "企业微信群机器人 webhook（可选）", value: channel.wecom_group_webhook, onChange: (event) => setChannel({ ...channel, wecom_group_webhook: event.target.value }) }),
								h("input", { className: "edu-input", style: { width: "100%", marginTop: "4px" }, placeholder: "钉钉群机器人 webhook（可选）", value: channel.dingtalk_group_webhook, onChange: (event) => setChannel({ ...channel, dingtalk_group_webhook: event.target.value }) }),
								h("input", { className: "edu-input", style: { width: "100%", marginTop: "4px" }, placeholder: "钉钉机器人加签 secret（可选）", value: channel.dingtalk_group_secret, onChange: (event) => setChannel({ ...channel, dingtalk_group_secret: event.target.value }) }))
							: null,
						h("button", { className: "edu-btn edu-btn-primary", style: { marginTop: "8px" }, onClick: saveChannel }, "保存通知方式"),
						channelMessage ? h("p", { className: "edu-meta" }, channelMessage) : null)));
		}

		// ---------- 确认中心 ----------

		const RISK_LABEL = { low: "低风险", medium: "中风险", high: "高风险" };

		function ConfirmTab() {
			const [list, refresh] = useApi("/edu/api/confirmations?status=pending");
			const [note, setNote] = useState("");
			const [checked, setChecked] = useState({});
			const [ack, setAck] = useState({});
			const [message, setMessage] = useState("");
			const [lastLow, setLastLow] = useState("");
			const [error, setError] = useState("");

			const items = (list.data && list.data.items) || [];
			const selected = items.filter((item) => checked[item.id]).map((item) => item.id);
			const [access, refreshAccess] = useApi("/edu/api/kb/access-requests/mine?status=pending");
			const accessItems = (access.data && access.data.items) || [];

			const decideAccess = async (id, approve) => {
				setError("");
				try {
					await api("POST", "/edu/api/kb/access-requests/" + id + "/" + (approve ? "approve" : "reject"), approve ? undefined : { note: "教师驳回" });
					setMessage(approve ? "已批准临时授权" : "已驳回授权申请");
					refreshAccess();
				} catch (failure) { setError(failure.message); }
			};

			const [visionJobs, refreshVisionJobs] = useApi("/edu/api/kb/vision-jobs");
			const visionItems = (visionJobs.data && visionJobs.data.items) || [];
			const decideVision = async (id, approve) => {
				setError("");
				try {
					await api("POST", "/edu/api/kb/vision-jobs/" + id + "/" + (approve ? "approve" : "reject"), approve ? undefined : { note: "教师未批准" });
					setMessage(approve ? "已批准图片识别，处理完成后可在资源库检索" : "已拒绝图片识别，该图片不会发送给模型");
					refreshVisionJobs();
				} catch (failure) { setError(failure.message); }
			};

			const run = async (task) => {
				setError("");
				setMessage("");
				try { await task(); refresh(); }
				catch (failure) { setError(failure.message); }
			};

			const decide = (item, approved) => run(async () => {
				const result = await api("POST", "/edu/api/confirmations/" + item.id + (approved ? "/confirm" : "/reject"), {
					note,
					acknowledge_risk: !!ack[item.id],
				});
				if (approved && result.risk === "low") setLastLow(item.id);
				setNote("");
				setMessage(approved ? "已确认：「" + item.title + "」" : "已驳回：「" + item.title + "」");
			});

			const batch = () => run(async () => {
				const result = await api("POST", "/edu/api/confirmations/batch-confirm", { ids: selected, note });
				setMessage("批量确认 " + result.approved.length + " 条" + (result.blocked.length ? "；" + result.blocked.length + " 条需逐条确认" : ""));
				setChecked({});
			});

			const undo = () => run(async () => {
				await api("POST", "/edu/api/confirmations/" + lastLow + "/undo");
				setLastLow("");
				setMessage("已撤回刚才的确认（撤销窗口内）");
			});

			return h("div", { className: "edu-cols" },
				h("div", { className: "edu-col" },
					h("div", { className: "edu-card" },
						h("h3", null, "图片识别申请"),
						h("p", { className: "edu-meta" }, "教材、班级、受控资料的图片需要你批准后才会发送给模型识别；拒绝则只保留原件。"),
						visionItems.length === 0
							? h(Empty, { text: "没有待批准的图片识别" })
							: h("ul", { className: "edu-list" }, visionItems.map((item) =>
								h("li", { key: item.id, className: "edu-item", style: { cursor: "default" } },
									h("div", null, item.title + "（" + item.zone + "）"),
									h("div", { className: "edu-meta" }, item.filename),
									h("div", { className: "edu-row" },
										h("button", { className: "edu-btn edu-btn-sm edu-btn-primary", onClick: () => decideVision(item.id, true) }, "批准识别"),
										h("button", { className: "edu-btn edu-btn-sm", onClick: () => decideVision(item.id, false) }, "拒绝")))))),
					h("div", { className: "edu-card" },
						h("h3", null, "临时授权申请"),
						h("p", { className: "edu-meta" }, "模型只能申请；批准后按申请单签发短期授权，到期自动失效。"),
						accessItems.length === 0
							? h(Empty, { text: "没有待批准的授权申请" })
							: h("ul", { className: "edu-list" }, accessItems.map((item) =>
								h("li", { key: item.id, className: "edu-item", style: { cursor: "default" } },
									h("div", null, "申请访问 " + (item.document_ids || []).length + " 篇资料（" + item.ttl_hours + " 小时）"),
									h("div", { className: "edu-meta" }, item.reason),
									h("div", { className: "edu-row" },
										h("button", { className: "edu-btn edu-btn-sm edu-btn-primary", onClick: () => decideAccess(item.id, true) }, "批准"),
										h("button", { className: "edu-btn edu-btn-sm", onClick: () => decideAccess(item.id, false) }, "拒绝")))))),
					h("div", { className: "edu-card" },
						h("h3", null, "待确认"),
						h("p", { className: "edu-meta" }, "高风险必须逐条确认并勾选已知风险；低风险可批量，确认后 30 秒内可撤销。"),
						h(ErrorLine, { error: error }),
						message ? h("p", { className: "edu-meta" }, message) : null,
						lastLow ? h("button", { className: "edu-btn edu-btn-sm", onClick: undo }, "撤销刚才的确认") : null,
						items.length === 0
							? h(Empty, { text: "没有待确认的事项" })
							: h("ul", { className: "edu-list" }, items.map((item) =>
								h("li", { key: item.id, className: "edu-item", style: { cursor: "default" } },
									h("div", { className: "edu-row", style: { justifyContent: "space-between" } },
										h("span", null,
											h("input", {
												type: "checkbox",
												checked: !!checked[item.id],
												disabled: item.risk === "high",
												onChange: (event) => setChecked({ ...checked, [item.id]: event.target.checked }),
											}),
											" " + item.title),
										h("span", { className: "edu-tag" }, RISK_LABEL[item.risk] || item.risk)),
									item.summary ? h("div", { className: "edu-meta" }, item.summary) : null,
									item.risk === "high"
										? h("label", { className: "edu-meta" },
											h("input", { type: "checkbox", checked: !!ack[item.id], onChange: (event) => setAck({ ...ack, [item.id]: event.target.checked }) }),
											" 我已知晓风险，确认执行")
										: null,
									h("div", { className: "edu-row", style: { marginTop: "6px" } },
										h("button", { className: "edu-btn edu-btn-sm edu-btn-primary", onClick: () => decide(item, true) }, "确认"),
										h("button", { className: "edu-btn edu-btn-sm", onClick: () => decide(item, false) }, "驳回"))))),
						items.length && selected.length
							? h("button", { className: "edu-btn edu-btn-primary", style: { marginTop: "8px" }, onClick: batch }, "批量确认 " + selected.length + " 条")
							: null,
						h("input", {
							className: "edu-input",
							style: { width: "100%", marginTop: "8px" },
							placeholder: "备注（驳回时必须写原因）",
							value: note,
							onChange: (event) => setNote(event.target.value),
						}))),
				h("div", { className: "edu-col" },
					h("div", { className: "edu-card" },
						h("h3", null, "这些确认从哪里来"),
						h("p", { className: "edu-meta" }, "备课保存、作业讲评外发、成绩导出这类动作，如果会改变别人能看到的内容，就会在这里排队。"),
						h("p", { className: "edu-meta" }, "页面写入与工具调用走同一个确认入口，不存在绕过确认的旁路；已在低风险窗口内确认的条目可以撤回。"))));
		}

		// ---------- 会议记录 ----------

		/** 会议记录只存本机：不调模型、不连校内中心，页面只做增删改查。 */
		function MeetingTab() {
			const [list, refreshList] = useApi("/edu/api/meetings?limit=50");
			const [selected, setSelected] = useState("");
			const [detail, refreshDetail] = useApi(selected ? "/edu/api/meetings/" + selected : "/edu/api/meetings/0000", [selected]);
			const [form, setForm] = useState({ title: "", held_at: "", participants: "", summary: "", minutes: "" });
			const [draft, setDraft] = useState([]);
			const [action, setAction] = useState({ text: "", owner: "", due: "" });
			const [pointOpen, setPointOpen] = useState(false);
			const [pointText, setPointText] = useState("");
			const [editingPoint, setEditingPoint] = useState(-1);
			const [editingText, setEditingText] = useState("");
			const [formError, setFormError] = useState("");
			const [detailError, setDetailError] = useState("");
			const [busy, setBusy] = useState(false);
			const [recordings, setRecordings] = useState([]);
			const [recordingMessage, setRecordingMessage] = useState("");
			const [recordingError, setRecordingError] = useState("");
			const [rangeMode, setRangeMode] = useState("all");
			const [shareMessage, setShareMessage] = useState("");
			const [batchMessage, setBatchMessage] = useState("");
			const [pointMessage, setPointMessage] = useState("");
			const [pickedPoints, setPickedPoints] = useState({});
			const [range, setRange] = useState({ from: "", to: "" });
			const [titleEditing, setTitleEditing] = useState(false);
			const [titleDraft, setTitleDraft] = useState("");

			const publishAllMeetings = async () => {
				setBatchMessage("");
				try {
					const result = await api("POST", "/edu/api/kb/publish-meetings");
					setBatchMessage("已提交 " + result.submitted + " 条，跳过 " + result.skipped + " 条空纪要，失败 " + result.failed + " 条");
				} catch (failure) { setBatchMessage(failure.message); }
			};

			const shareMeeting = async () => {
				setShareMessage("");
				try {
					await api("POST", "/edu/api/kb/publish", { source: "meeting", id: selected });
					setShareMessage("已提交，等待审批");
				} catch (failure) { setShareMessage(failure.message); }
			};

			const syncRecordings = async () => {
				setRecordingError("");
				setRecordingMessage("");
				try {
					const result = await api("POST", "/edu/api/meetings/recordings/sync", {});
					if (result.available === false) { setRecordingMessage(""); return; }
					setRecordingMessage("已同步录音 " + result.imported + " 条，跳过 " + result.skipped + " 条");
					refreshList();
				} catch (failure) { setRecordingError(failure.message || "录音服务连接失败"); }
			};
			useEffect(() => { void syncRecordings(); }, []);

			const addPickedPoints = async () => {
				setPointMessage("");
				const points = (meeting.summary_points || []).filter((_point, index) => pickedPoints[index]);
				if (!points.length) { setPointMessage("先勾选要加入的待办"); return; }
				const current = (meeting.actions || []);
				const pending = points.filter((text) => !current.some((item) => item.text === text));
				if (!pending.length) { setPointMessage("勾选的要点已在待办中"); return; }
				if (await patchActions(current.concat(pending.map((text) => ({ text }))))) {
					setPickedPoints({});
					setPointMessage("已加入待办");
				}
			};

			const importRecording = async (recordId) => {
				setRecordingMessage("");
				try {
					const created = await api("POST", "/edu/api/meetings/recordings/" + recordId + "/import");
					setRecordingMessage("已导入为会议记录");
					refreshList();
					if (created && created.id) setSelected(created.id);
				} catch (failure) { setRecordingMessage(failure.message); }
			};

			const allItems = (list.data && list.data.items) || [];
			const today = new Date();
			const padDay = (value) => String(value).padStart(2, "0");
			const todayIso = today.getFullYear() + "-" + padDay(today.getMonth() + 1) + "-" + padDay(today.getDate());
			const weekStart = new Date(today.getTime() - 6 * 86400000).toISOString().slice(0, 10);
			const monthPrefix = todayIso.slice(0, 7);
			const items = allItems.filter((item) => {
				const day = String(item.held_at || "").slice(0, 10);
				if (rangeMode === "today") return day === todayIso;
				if (rangeMode === "week") return day >= weekStart && day <= todayIso;
				if (rangeMode === "month") return day.startsWith(monthPrefix);
				return true;
			}).sort((a, b) => String(b.held_at || "").localeCompare(String(a.held_at || "")));
			const meeting = detail.data;
			useEffect(() => {
				if (!items.length) return;
				if (!selected || !items.some((item) => item.id === selected)) setSelected(items[0].id);
			}, [items, selected]);
			const meetingMeta = (item) => {
				const day = String((item && item.held_at) || "").slice(0, 10);
				const date = day === todayIso ? "今天" : (day || "未记录日期");
				const people = String((item && item.participants) || "").trim();
				return date + (people ? " · " + people : "");
			};

			const addDraft = () => {
				if (!action.text.trim()) { setFormError("待办要写清做什么"); return; }
				setFormError("");
				setDraft(draft.concat([{ ...action }]));
				setAction({ text: "", owner: "", due: "" });
			};
			const removeDraft = (index) => setDraft(draft.filter((_entry, at) => at !== index));

			const save = async () => {
				setFormError("");
				setBusy(true);
				try {
					const created = await api("POST", "/edu/api/meetings", {
						title: form.title,
						held_at: form.held_at,
						participants: form.participants,
						summary: form.summary,
						minutes: form.minutes,
						actions: draft,
					});
					setForm({ title: "", held_at: "", participants: "", summary: "", minutes: "" });
					setDraft([]);
					refreshList();
					if (created && created.id) setSelected(created.id);
				} catch (failure) { setFormError(failure.message); }
				finally { setBusy(false); }
			};

			const patchActions = async (next) => {
				setDetailError("");
				try {
					await api("PATCH", "/edu/api/meetings/" + selected, { actions: next });
					refreshDetail();
					refreshList();
					return true;
				} catch (failure) { setDetailError(failure.message); return false; }
			};
			const patchPoints = async (next) => {
				setDetailError("");
				try {
					await api("PATCH", "/edu/api/meetings/" + selected, { summary_points: next });
					refreshDetail();
					refreshList();
					return true;
				} catch (failure) { setDetailError(failure.message); return false; }
			};
			const addPoint = async () => {
				const text = pointText.trim();
				if (!text) { setDetailError("要点不能为空"); return; }
				const current = (meeting && meeting.summary_points) || [];
				if (await patchPoints(current.concat([text]))) {
					setPointText("");
					setPointOpen(false);
				}
			};
			const savePoint = async (index) => {
				const text = editingText.trim();
				if (!text) { setDetailError("要点不能为空"); return; }
				const current = (meeting && meeting.summary_points) || [];
				const next = current.map((entry, at) => at === index ? text : entry);
				if (await patchPoints(next)) {
					setEditingPoint(-1);
					setEditingText("");
				}
			};
			const saveTitle = async () => {
				setDetailError("");
				try {
					await api("PATCH", "/edu/api/meetings/" + selected, { title: titleDraft });
					refreshDetail();
					refreshList();
					setTitleEditing(false);
				} catch (failure) { setDetailError(failure.message); }
			};
			const remove = async () => {
				setDetailError("");
				setBusy(true);
				try {
					await api("DELETE", "/edu/api/meetings/" + selected);
					setSelected("");
					refreshList();
				} catch (failure) { setDetailError(failure.message); }
				finally { setBusy(false); }
			};

			return h("div", { className: "edu-meeting-page" },
				h("header", { className: "edu-meeting-head" },
						h("h1", null, "会议纪要与待办")),
				h("div", { className: "edu-meeting-layout" },
					h("aside", { className: "edu-meeting-side" },
						h("div", { className: "edu-meeting-tabs", role: "tablist", "aria-label": "会议时间范围" },
							[["today", "今天"], ["week", "本周"], ["month", "本月"], ["all", "全部"]].map(([value, label]) =>
								h("button", { key: value, type: "button", role: "tab", "data-active": rangeMode === value ? "true" : "false", "aria-selected": rangeMode === value ? "true" : "false", onClick: () => setRangeMode(value) }, label))),
						recordingError ? h("div", { className: "edu-recording-error" },
							h("strong", null, "录音服务连接失败"),
							h("p", { className: "edu-meta" }, recordingError),
							h("button", { type: "button", className: "edu-btn edu-btn-sm", onClick: syncRecordings }, "重试")) : null,
						recordingMessage ? h("p", { className: "edu-meta" }, recordingMessage) : null,
						h(ErrorLine, { error: list.error }),
						items.length === 0 && !list.loading ? h(Empty, { text: "这段时间还没有会议记录" }) : null,
						h("div", { className: "edu-meeting-list" }, items.map((item) =>
							h("button", { key: item.id, type: "button", className: "edu-meeting-card", "data-active": selected === item.id ? "true" : "false", onClick: () => { setSelected(item.id); setFormError(""); setDetailError(""); } },
								h("strong", null, item.title),
								h("span", { className: "edu-meta" }, meetingMeta(item)),
								h("span", { className: "edu-meeting-type" }, ({safety_training:"安全培训",research:"教学研讨",general:"常规会议"}[item.meeting_type] || "常规会议")))))),
					h("section", { className: "edu-meeting-detail" },
						selected
							? h("div", null,
								h("div", { className: "edu-meeting-detail-head" },
								h("div", null,
									titleEditing
										? h("div", { className: "edu-row", style: { gap: "6px", alignItems: "center" } },
											h("input", { className: "edu-input", value: titleDraft, maxLength: 120, autoFocus: true, onChange: (event) => setTitleDraft(event.target.value), onKeyDown: (event) => { if (event.key === "Enter") saveTitle(); if (event.key === "Escape") setTitleEditing(false); } }),
											h("button", { type: "button", className: "edu-btn edu-btn-sm edu-btn-primary", onClick: saveTitle }, "保存"),
											h("button", { type: "button", className: "edu-btn edu-btn-sm", onClick: () => setTitleEditing(false) }, "取消"))
										: h("div", { className: "edu-row", style: { gap: "6px", alignItems: "center" } },
											h("h2", null, meeting ? meeting.title : "会议纪要"),
											meeting ? h("button", { type: "button", className: "edu-btn edu-btn-sm", onClick: () => { setTitleDraft(meeting.title || ""); setTitleEditing(true); } }, "改标题") : null),
									h("p", { className: "edu-meta" }, meeting ? meetingMeta(meeting) : "")),
								h("button", { type: "button", className: "edu-btn edu-btn-sm", onClick: shareMeeting }, "共享到校库")),
								shareMessage ? h("p", { className: "edu-meta" }, shareMessage) : null,
								h(ErrorLine, { error: detailError || detail.error }),
								meeting
									? h("div", null,
										meeting.summary ? h("p", { className: "edu-meeting-summary" }, meeting.summary) : null,
										h("section", { className: "edu-meeting-block" },
											h("div", { className: "edu-row", style: { justifyContent: "space-between", alignItems: "center" } },
												h("h3", null, "摘要要点"),
												h("span", { className: "edu-meta" }, "勾选后加入待办")),
											meeting.template ? h("p", { className: "edu-meta" }, "模板：" + meeting.template.label + " · " + meeting.template.sections.join(" / ")) : null,
											(meeting.summary_points || []).length
												? h("div", { className: "edu-meeting-point-list" }, meeting.summary_points.map((point, index) =>
													editingPoint === index
														? h("div", { key: index, className: "edu-point-edit-row" },
															h("input", { className: "edu-input", value: editingText, onChange: (event) => setEditingText(event.target.value) }),
															h("button", { className: "edu-btn edu-btn-sm edu-btn-primary", onClick: () => savePoint(index) }, "保存"),
															h("button", { className: "edu-btn edu-btn-sm", onClick: () => { setEditingPoint(-1); setEditingText(""); } }, "取消"))
														: h("div", { key: index, className: "edu-meeting-point" },
															h(Check, { checked: (meeting.actions || []).some((item) => item.text === point) || !!pickedPoints[index], disabled: (meeting.actions || []).some((item) => item.text === point), onChange: () => setPickedPoints((current) => ({ ...current, [index]: !current[index] })) }, point),
															h("button", { type: "button", className: "edu-point-edit", title: "编辑要点", "aria-label": "编辑要点", onClick: () => { setEditingPoint(index); setEditingText(point); } },
																h("svg", { width: "14", height: "14", viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: "1.7" }, h("path", { d: "M4 20h4l10-10-4-4L4 16z" }), h("path", { d: "M13 5l4 4" }))))))
												: h("p", { className: "edu-meta" }, "暂无摘要要点"),
											h("div", { className: "edu-row", style: { marginTop: "8px" } },
												h("button", { className: "edu-btn edu-btn-sm edu-btn-primary", onClick: addPickedPoints }, "将勾选加入待办"),
												h("button", { className: "edu-btn edu-btn-sm", onClick: () => setPointOpen(!pointOpen) }, "手动输入")),
											pointOpen ? h("div", { className: "edu-meeting-add" },
												h("input", { className: "edu-input", placeholder: "补充一个要点", value: pointText, onChange: (event) => setPointText(event.target.value) }),
												h("button", { className: "edu-btn edu-btn-primary", onClick: addPoint }, "添加"),
												h("button", { className: "edu-btn", onClick: () => { setPointOpen(false); setPointText(""); } }, "取消")) : null,
											pointMessage ? h("p", { className: "edu-meta" }, pointMessage) : null),
										h("section", { className: "edu-card edu-meeting-minutes" },
											h("h3", null, "纪要全文（只读）"),
											meeting.minutes ? h("pre", { className: "edu-minutes" }, meeting.minutes) : h(Empty, { text: "暂无纪要正文" })))
									: h(Empty, { text: detail.loading ? "加载中…" : "选择会议查看纪要全文" }))
							: h("div", { className: "edu-card" }, h(Empty, { text: "选择左侧会议查看纪要全文与待办" })))));
		}

		// ---------- 成绩诊断 ----------

		function ScoreTab({ initialClassId = "", focusStudentId = "", focusStudentName = "", onClose, embedded = false } = {}) {
			const [org] = useApi("/edu/api/org/classes");
			const classes = ((org.data && org.data.items) || []);
			const [classId, setClassId] = useState(initialClassId || "");
			React.useEffect(() => { if (initialClassId) setClassId(initialClassId); }, [initialClassId]);
			const [papers, setPapers] = useState({ loading: false, items: [] });
			const [paperId, setPaperId] = useState("");
			const [stats, setStats] = useState({ loading: false, data: null, error: "" });
			const [focusStats, setFocusStats] = useState({ loading: false, data: null, error: "" });
			const [message, setMessage] = useState("");
			const [importOpen, setImportOpen] = useState(false);
			const [students, setStudents] = useState([]);
			const [importForm, setImportForm] = useState({ name: "", subject: "", exam_on: "", full_score: "100", grade_count: "" });
			const [importQuestions, setImportQuestions] = useState("");
			const [importScores, setImportScores] = useState("");
			const [importError, setImportError] = useState("");

			useEffect(() => {
				if (!classId) { setStudents([]); return; }
				api("GET", "/edu/api/class-edu/classes/" + encodeURIComponent(classId) + "/students")
					.then((data) => setStudents(data.items || []))
					.catch(() => setStudents([]));
			}, [classId]);

			useEffect(() => {
				if (!classId) { setPapers({ loading: false, items: [] }); setPaperId(""); setStats({ loading: false, data: null, error: "" }); return; }
				let alive = true;
				setPapers({ loading: true, items: [] });
				setPaperId("");
				setStats({ loading: false, data: null, error: "" });
				api("GET", "/edu/api/analysis/exam-papers?class_id=" + encodeURIComponent(classId))
					.then((data) => { if (alive) setPapers({ loading: false, items: data.items || [] }); })
					.catch((error) => { if (alive) setPapers({ loading: false, items: [], error: error.message }); });
				return () => { alive = false; };
			}, [classId]);

			useEffect(() => {
				if (!paperId && (papers.items || []).length === 1) { setPaperId(String(papers.items[0].id)); return; }
				if (!paperId) { setStats({ loading: false, data: null, error: "" }); return; }
				let alive = true;
				setStats({ loading: true, data: null, error: "" });
				api("GET", "/edu/api/analysis/exam-papers/" + encodeURIComponent(paperId) + "/stats")
					.then((data) => { if (alive) setStats({ loading: false, data, error: "" }); })
					.catch((error) => { if (alive) setStats({ loading: false, data: null, error: error.message }); });
				return () => { alive = false; };
			}, [paperId, papers.items]);

			useEffect(() => {
				if (!paperId || !focusStudentId) { setFocusStats({ loading: false, data: null, error: "" }); return; }
				let alive = true;
				setFocusStats({ loading: true, data: null, error: "" });
				api("GET", "/edu/api/analysis/exam-papers/" + encodeURIComponent(paperId) + "/students/" + encodeURIComponent(focusStudentId) + "/stats")
					.then((data) => { if (alive) setFocusStats({ loading: false, data, error: "" }); })
					.catch((error) => { if (alive) setFocusStats({ loading: false, data: null, error: error.message }); });
				return () => { alive = false; };
			}, [paperId, focusStudentId]);

			const currentPaper = (papers.items || []).find((item) => String(item.id) === String(paperId)) || null;
			const stat = stats.data;
			const overview = stat && stat.overview || null;
			const weakPoints = (stat && stat.knowledge || []).filter((item) => item.score_rate != null && item.score_rate < 60).slice(0, 8);
			const quality = stat && stat.quality || null;

			async function generate() {
				if (!paperId) { setMessage("请先选择试卷"); return; }
				if (!stat) { setMessage("统计数据尚未就绪，请稍后再试"); return; }
				setMessage("正在生成诊断报告…");
				try {
					// 统计层已经算完，模型只负责把固定数字写成报告；不把学生标识传给模型。
					const critical = Array.isArray(stat.critical) ? stat.critical : [];
					const aggregate = {
						paper: stat.paper,
						overview: stat.overview,
						distribution: stat.distribution,
						knowledge: stat.knowledge,
						layers: stat.layers,
						critical: critical.map((item) => ({ student_id: item.student_id, rate: item.rate, kind: item.kind })),
						quality: stat.quality,
						rank_distribution: stat.rank_distribution,
						trend: stat.trend,
					};
					const prompt = [
						"先加载 score-diagnosis 技能。",
						"为试卷「" + (currentPaper ? currentPaper.name : paperId) + "」生成班级诊断报告。",
						"以下统计数据已由本机统计层（score_statistics）确定性计算完成，是唯一数字来源。不得重新计算、不得补数、不得改口径、不得用工具结果覆盖。",
						"按技能 Prompt A 的章节结构输出 Markdown；需重点关注只写学号（脱敏）和分布类别，不输出学生姓名。",
						"统计数据：" + JSON.stringify(aggregate),
					].join("\n");
					const started = await runPrompt(prompt);
					if (started) { if (onClose) onClose(); return; }
					setMessage("已打开会话草稿，请检查后提交。");
				} catch (error) {
					setMessage("生成失败：" + (error && error.message ? error.message : error));
				}
			}

			async function generateStudent() {
				if (!paperId || !focusStudentId) { setMessage("请先选择试卷"); return; }
				setMessage("正在准备个体诊断…");
				try {
					const data = await api("GET", "/edu/api/analysis/exam-papers/" + encodeURIComponent(paperId) + "/students/" + encodeURIComponent(focusStudentId) + "/stats");
					const facts = { paper: data.paper, position: data.position, knowledge: data.knowledge, misses: data.misses, trend: data.trend };
					const prompt = [
						"先加载 score-diagnosis 技能。",
						"为教师端生成目标学生的个体考试诊断报告。",
						"以下统计数据已由本机统计层（score_statistics）确定性计算完成，是唯一数字来源；不得重新计算、不得补数、不得调用工具覆盖。",
						"按技能 Prompt B 的结构输出 Markdown；学生姓名一律不出现，用「该学生」指代，不公开排名，不进入家长/学生通道。",
						"错因标「疑似」并附教师确认位（同意/修正/推翻）；每条结论量化，禁止空泛表述。",
						"统计数据：" + JSON.stringify(facts),
					].join("\n");
					const started = await runPrompt(prompt);
					if (started) { if (onClose) onClose(); return; }
					setMessage("已打开会话草稿，请检查后提交。");
				} catch (error) {
					setMessage("生成失败：" + (error && error.message ? error.message : error));
				}
			}

			function parseQuestions(text) {
				const lines = text.split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
				const questions = [];
				for (const line of lines) {
					const parts = line.split(/[,，\t]/).map((p) => p.trim());
					if (parts.length < 2) continue;
					const full_score = Number(parts[1]);
					if (!parts[0] || !Number.isFinite(full_score)) continue;
					const kp_ids = (parts[2] || "").split(/[、;；/]/).map((p) => p.trim()).filter(Boolean);
					questions.push({ question_no: parts[0], full_score, kp_ids });
				}
				return questions;
			}

			function parseScores(text, questionNos, studentMap) {
				const lines = text.split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
				const scores = [];
				const skipped = [];
				for (const line of lines) {
					const parts = line.split(/[,，\t]/).map((p) => p.trim());
					if (parts.length < 2) continue;
					if (/学号|姓名|总分/.test(parts[0])) continue; // 跳过表头行
					const total = Number(parts[1]);
					if (!parts[0] || !Number.isFinite(total)) continue;
					const student = studentMap.get(parts[0]);
					if (!student) { skipped.push(parts[0]); continue; }
					const class_rank = parts[2] && Number.isFinite(Number(parts[2])) ? Number(parts[2]) : null;
					const grade_rank = parts[3] && Number.isFinite(Number(parts[3])) ? Number(parts[3]) : null;
					const question_scores = [];
					for (let i = 0; i < questionNos.length; i++) {
						const v = Number(parts[4 + i]);
						if (Number.isFinite(v)) question_scores.push({ question_no: questionNos[i], score: v });
					}
					scores.push({ student_id: student.id, total_score: total, class_rank, grade_rank, question_scores });
				}
				return { scores, skipped };
			}

			async function doImport() {
				setImportError("");
				if (!classId) { setImportError("请先选择班级"); return; }
				if (!importForm.name || !importForm.exam_on) { setImportError("请填写考试名称与考试日期"); return; }
				const questions = parseQuestions(importQuestions);
				if (!questions.length) { setImportError("题目格式错误：每行「题号,满分,知识点」（如 T1,5,二次函数）"); return; }
				const questionNos = questions.map((q) => q.question_no);
				const studentMap = new Map();
				for (const s of students) {
					studentMap.set(String(s.student_no || ""), s);
					studentMap.set(String(s.id || ""), s);
				}
				const { scores, skipped } = parseScores(importScores, questionNos, studentMap);
				if (!scores.length) {
					setImportError("未解析到有效学生成绩。每行「学号,总分,班级排名,年级排名,逐题得分」" + (skipped.length ? "；未匹配学号：" + skipped.join("、") : ""));
					return;
				}
				try {
					const result = await api("POST", "/edu/api/analysis/exam-papers", {
						class_id: classId,
						name: importForm.name,
						subject: importForm.subject || "",
						exam_on: importForm.exam_on,
						full_score: Number(importForm.full_score || 100),
						grade_count: Number(importForm.grade_count || 0),
						questions,
						scores,
					});
					setMessage("已导入试卷（" + result.students + " 名学生，" + result.questions + " 题）");
					setImportOpen(false);
					setImportForm({ name: "", subject: "", exam_on: "", full_score: "100", grade_count: "" });
					setImportQuestions("");
					setImportScores("");
					const data = await api("GET", "/edu/api/analysis/exam-papers?class_id=" + encodeURIComponent(classId));
					setPapers({ loading: false, items: data.items || [] });
				} catch (error) {
					setImportError("导入失败：" + (error && error.message ? error.message : error));
				}
			}

			function paperLabel(item) {
				return [item.name || "未命名", item.subject, item.exam_on].filter(Boolean).join(" · ");
			}

			return h("div", { className: "edu-page", style: embedded ? { padding: "0", maxWidth: "none", background: "transparent" } : null },
				embedded ? null : h("div", { className: "edu-page-head" },
						h("h1", null, "大考 / 段考诊断")),
				h("div", { className: "edu-body", style: embedded ? { padding: "0" } : null },
					h("div", { className: "edu-card" },
						h("div", { className: "edu-import-row" },
							h("div", { style: { flex: "1 1 220px" } },
								h("div", { className: "edu-meta", style: { marginBottom: "4px" } }, "班级"),
								h("select", { id: "score-class", className: "edu-select", "aria-label": "班级", value: classId, onChange: (event) => setClassId(event.target.value) },
									classes.map((c) => h("option", { key: c.id, value: String(c.id) }, c.name)))),
							h("div", { style: { flex: "1 1 300px" } },
								h("div", { className: "edu-meta", style: { marginBottom: "4px" } }, "试卷"),
								h(Combo, { id: "score-paper", value: paperId, onChange: setPaperId, ariaLabel: "试卷", options: (papers.items || []).map((p) => ({ value: String(p.id), label: paperLabel(p) })), placeholder: papers.loading ? "读取中…" : (papers.error || "选择试卷") })),
							h("div", { style: { display: "flex", alignItems: "flex-end" } },
								h("button", { className: "edu-btn edu-btn-primary", onClick: () => setImportOpen(true), disabled: !classId }, "＋ 导入试卷")))),
					focusStudentId ? h("section", { className: "edu-card", style: { marginBottom: "12px" } },
						h("div", { className: "edu-row", style: { justifyContent: "space-between", alignItems: "center" } },
							h("h3", { style: { margin: 0 } }, "个体成绩诊断" + (focusStudentName ? " · " + focusStudentName : "")),
							focusStats.data ? h("span", { className: "edu-tag" }, "教师端 · 报告隐去姓名") : null),
						focusStats.loading ? h("p", { className: "edu-meta" }, "读取个体统计…") : null,
						focusStats.error ? h("p", { className: "edu-error" }, focusStats.error) : null,
						focusStats.data ? (() => {
							const focus = focusStats.data;
							const position = focus.position || {};
							const weak = (focus.knowledge || []).filter((item) => item.self_rate != null && item.class_rate != null && item.self_rate < item.class_rate).slice(0, 3);
							const misses = focus.misses || [];
							return h("div", null,
								h("div", { className: "edu-stat-grid" },
									h("div", { className: "edu-stat" }, h("b", null, position.total_score == null ? "—" : position.total_score + "/" + position.full_score), h("span", null, "总分")),
									h("div", { className: "edu-stat" }, h("b", null, position.score_rate == null ? "—" : position.score_rate + "%"), h("span", null, "得分率")),
									h("div", { className: "edu-stat" }, h("b", null, position.class_rank == null ? "—" : "第 " + position.class_rank), h("span", null, "班级位置")),
									h("div", { className: "edu-stat" }, h("b", null, position.class_mean_rate == null ? "—" : position.class_mean_rate + "%"), h("span", null, "班级均分率"))),
								weak.length ? h("div", { style: { marginTop: "10px" } },
									h("div", { className: "edu-meta", style: { marginBottom: "4px" } }, "低于班级平均的知识点"),
									h("div", { className: "edu-row", style: { gap: "6px" } }, weak.map((item) => h("span", { key: item.kp, className: "edu-tag" }, item.kp + " " + (item.self_rate == null ? "—" : item.self_rate + "%") + " / 班 " + (item.class_rate == null ? "—" : item.class_rate + "%"))))) : null,
								h("div", { className: "edu-row", style: { justifyContent: "space-between", marginTop: "10px", gap: "10px" } },
									h("span", { className: "edu-meta" }, "失分题 " + misses.length + " 道 · 趋势 " + ((focus.trend || []).length > 1 ? "有" : "单次待观察")),
									h("button", { className: "edu-btn edu-btn-primary edu-btn-sm", onClick: generateStudent }, "生成个体诊断报告")));
						})() : (!focusStats.loading && !focusStats.error ? h("p", { className: "edu-meta" }, "当前试卷还没有这名学生的个体统计；先在班级成绩中导入试卷与逐题成绩。") : null)) : null,
					stat ? h("div", null,
						overview ? h("section", { className: "edu-card" },
							h("h3", null, "成绩总览"),
							h("div", { className: "edu-stat-grid" },
								h("div", { className: "edu-stat" }, h("b", null, overview.mean == null ? "—" : overview.mean), h("span", null, "均分（得分率%）")),
								h("div", { className: "edu-stat" }, h("b", null, overview.median == null ? "—" : overview.median), h("span", null, "中位数")),
								h("div", { className: "edu-stat" }, h("b", null, overview.max == null ? "—" : overview.max), h("span", null, "最高")),
								h("div", { className: "edu-stat" }, h("b", null, overview.min == null ? "—" : overview.min), h("span", null, "最低")),
								h("div", { className: "edu-stat" }, h("b", null, overview.std == null ? "—" : overview.std), h("span", null, "标准差")),
								h("div", { className: "edu-stat" }, h("b", null, overview.pass_rate == null ? "—" : overview.pass_rate + "%"), h("span", null, "及格率")),
								h("div", { className: "edu-stat" }, h("b", null, overview.excellent_rate == null ? "—" : overview.excellent_rate + "%"), h("span", null, "优秀率")),
								h("div", { className: "edu-stat" }, h("b", null, overview.low_rate == null ? "—" : overview.low_rate + "%"), h("span", null, "低分率")))) : null,
						weakPoints.length ? h("section", { className: "edu-card" },
							h("h3", null, "薄弱知识点（得分率 < 60%，按从低到高）"),
							h("div", { className: "edu-table-wrap" },
								h("table", { className: "edu-table" },
									h("thead", null, h("tr", null, h("th", null, "知识点"), h("th", null, "得分率"))),
									h("tbody", null, weakPoints.map((item) => h("tr", { key: item.kp }, h("td", null, item.kp), h("td", null, item.score_rate == null ? "未采集" : item.score_rate + "%"))))))) : null,
						quality ? h("section", { className: "edu-card" },
							h("h3", null, "试卷质量"),
							h("div", { className: "edu-stat-grid" },
								h("div", { className: "edu-stat" }, h("b", null, quality.difficulty_P == null ? "—" : quality.difficulty_P), h("span", null, "难度 P")),
								h("div", { className: "edu-stat" }, h("b", null, quality.discrimination_D == null ? "—" : quality.discrimination_D), h("span", null, "区分度 D")),
								h("div", { className: "edu-stat" }, h("b", null, quality.reliability_alpha == null ? "—" : quality.reliability_alpha), h("span", null, "信度 α")))) : null,
						h("div", { className: "edu-card" },
							h("div", { className: "edu-row" },
							h("button", { className: "edu-btn edu-btn-primary", onClick: generate }, "生成班级诊断报告")),
							message ? h("p", { className: "edu-meta", role: "status", style: { marginTop: "8px" } }, message) : null)) : null,
					stats.loading ? h(Empty, { text: "统计计算中…" }) : null,
					!stats.loading && stats.error ? h("p", { className: "edu-error" }, stats.error) : null,
					!classId ? h(Empty, { text: "选择班级后开始成绩诊断" }) : null),
				importOpen ? h("div", { className: "edu-dialog-backdrop", onClick: () => setImportOpen(false) },
					h("div", { className: "edu-dialog", onClick: (event) => event.stopPropagation() },
						h("div", { className: "edu-dialog-head" },
							h("h3", null, "导入大考 / 段考成绩"),
							h("button", { className: "edu-dialog-close", onClick: () => setImportOpen(false) }, "×")),
						h("div", { className: "edu-dialog-body" },
							h("div", { className: "edu-import-row" },
								h("div", { style: { flex: "1 1 180px" } }, h("div", { className: "edu-meta" }, "考试名称"), h("input", { className: "edu-input", value: importForm.name, placeholder: "如 初三上期中", onChange: (e) => setImportForm({ ...importForm, name: e.target.value }) })),
								h("div", { style: { flex: "1 1 130px" } }, h("div", { className: "edu-meta" }, "学科"), h("input", { className: "edu-input", value: importForm.subject, placeholder: "数学", onChange: (e) => setImportForm({ ...importForm, subject: e.target.value }) })),
								h("div", { style: { flex: "1 1 150px" } }, h("div", { className: "edu-meta" }, "考试日期"), h("input", { className: "edu-input", type: "date", value: importForm.exam_on, onChange: (e) => setImportForm({ ...importForm, exam_on: e.target.value }) })),
								h("div", { style: { flex: "1 1 90px" } }, h("div", { className: "edu-meta" }, "满分"), h("input", { className: "edu-input", type: "number", value: importForm.full_score, onChange: (e) => setImportForm({ ...importForm, full_score: e.target.value }) })),
								h("div", { style: { flex: "1 1 110px" } }, h("div", { className: "edu-meta" }, "年级人数"), h("input", { className: "edu-input", type: "number", value: importForm.grade_count, placeholder: "无则 0", onChange: (e) => setImportForm({ ...importForm, grade_count: e.target.value }) }))),
							h("div", null, h("div", { className: "edu-meta" }, "题目定义（每行：题号,满分,知识点）"), h("textarea", { className: "edu-input", style: { minHeight: "60px", resize: "vertical" }, value: importQuestions, placeholder: "T1,5,二次函数\nT2,5,几何证明", onChange: (e) => setImportQuestions(e.target.value) })),
							h("div", null, h("div", { className: "edu-meta" }, "学生成绩（每行：学号,总分,班级排名,年级排名,逐题得分）"), h("textarea", { className: "edu-input", style: { minHeight: "110px", resize: "vertical" }, value: importScores, placeholder: "学号,总分,班级排名,年级排名,T1,T2\n2025001,86,12,158,5,2\n2025002,70,25,320,3,4", onChange: (e) => setImportScores(e.target.value) })),
							importError ? h("p", { className: "edu-error" }, importError) : null,
							h("div", { style: { display: "flex", justifyContent: "flex-end", gap: "8px" } },
								h("button", { className: "edu-btn", onClick: () => setImportOpen(false) }, "取消"),
								h("button", { className: "edu-btn edu-btn-primary", onClick: doImport }, "导入"))))) : null);
		}

		function ScoreDiagnosisOverlay({ initialClassId = "", focusStudentId = "", focusStudentName = "", onClose }) {
			const dark = typeof document !== "undefined" && (!!(document.documentElement && document.documentElement.hasAttribute("data-ds-dark-theme")) || !!(document.body && document.body.hasAttribute("data-ds-dark-theme")));
			const dialogRef = React.useRef(null);
			React.useEffect(() => {
				const dialog = dialogRef.current;
				if (!dialog) return undefined;
				if (!dialog.open) {
					if (typeof dialog.showModal === "function") dialog.showModal();
					else dialog.setAttribute("open", "");
				}
				return () => { if (dialog.open) dialog.close(); };
			}, []);
			return ReactDOM.createPortal(
				h("dialog", {
					ref: dialogRef,
					className: "edu-native-dialog edu-score-dialog",
					onCancel: (event) => { event.preventDefault(); onClose(); },
					onClick: (event) => { if (event.target === dialogRef.current) onClose(); },
				},
					h("div", { className: "edu-dialog-backdrop", style: { position: "fixed", inset: 0, display: "grid", placeItems: "center", padding: "24px", background: "rgba(17,18,20,.32)", zIndex: "auto" }, onClick: onClose },
						h("div", { className: "edu-dialog", style: { width: "min(1040px, 96vw)", maxHeight: "88vh", padding: "22px 24px", background: dark ? "#242427" : "#fff", color: dark ? "#f5f5f7" : "#171717", backdropFilter: "none" }, onClick: (event) => event.stopPropagation(), role: "dialog", "aria-label": "成绩诊断" },
							h("div", { className: "edu-dialog-head" },
								h("h3", null, "成绩诊断"),
								h("button", { type: "button", className: "edu-dialog-close", onClick: onClose, "aria-label": "关闭成绩诊断" }, "×")),
							h("div", { className: "edu-dialog-body edu-score-dialog-body", style: { overflow: "auto", maxHeight: "calc(88vh - 76px)" } },
								h(ScoreTab, { initialClassId, focusStudentId, focusStudentName, onClose, embedded: true }))))),
				document.body);
		}

		// ---------- 面板与侧栏 ----------


		// ---------- 备课共创：预设 + 逐节问答 + 看板 + 体检 ----------
		const CO_CREATE_GUIDE_CSS = ".edu-cocreate-guide{display:flex;gap:10px;align-items:flex-start;padding:10px 12px;border-radius:10px;background:#f5f5f4;margin-bottom:10px;font-size:12.5px;line-height:1.55}.edu-cocreate-guide b{flex:0 0 auto;font-size:11px;padding:2px 6px;border-radius:6px;background:#171717;color:#fff}.edu-cocreate-guide span{color:#3d3d3b}.edu-cocreate-progress-line{font-size:12px;color:#6b6b68}\n" +
			".edu-cocreate-stepper{display:flex;gap:6px;margin:4px 0 12px}\n" +
			".edu-cocreate-step{flex:1 1 0;display:flex;align-items:center;gap:6px;min-width:0;padding:8px 9px;border:1px solid #e7e7e3;border-radius:10px;background:#fff;color:#a2a19b;font-size:11.5px}\n" +
			".edu-cocreate-step b{font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}\n" +
			".edu-cocreate-step-dot{flex:0 0 auto;width:20px;height:20px;border-radius:50%;display:grid;place-items:center;background:#e7e7e3;color:#77766f;font-size:10.5px;font-weight:700}\n" +
			".edu-cocreate-step.on{border-color:#171717;background:#171717;color:#fff}\n" +
			".edu-cocreate-step.on .edu-cocreate-step-dot{background:#fff;color:#171717}\n" +
			".edu-cocreate-step.done{border-color:#d8d8d4;background:#f3f3f0;color:#4b4b47}\n" +
			".edu-cocreate-step.done .edu-cocreate-step-dot{background:#171717;color:#fff}\n" +
			".edu-cocreate-setup-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-top:10px}.edu-cocreate-setup-fields{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px 20px;margin-top:14px}.edu-cocreate-setup-field{display:flex;flex-direction:column;gap:6px;min-width:0;font-size:11px;color:#77766f}.edu-cocreate-setup-field .edu-input,.edu-cocreate-setup-field .edu-select{width:100%;box-sizing:border-box}.edu-cocreate-setup-field small{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.edu-cocreate-style-tags{display:flex;flex-wrap:wrap;gap:6px;min-height:38px;align-items:center;padding:8px 10px;border:1px solid var(--edu-line-strong);border-radius:9px;background:var(--edu-paper)}\n" +
			".edu-cocreate-setup-options{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-top:10px;padding:12px;border:1px solid #ecece8;border-radius:32px;background:#fafaf8;align-items:end;transition:box-shadow .3s ease,transform .3s cubic-bezier(.22,1,.36,1);transform:translateZ(0)}\n" +
			".edu-cocreate-setup-option{display:flex;flex-direction:column;gap:6px;min-width:0;font-size:11px;color:#77766f}\n" +
			".edu-cocreate-setup-option .edu-select,.edu-cocreate-setup-option .edu-input{width:100%;box-sizing:border-box}\n" +
			".edu-cocreate-setup-option small{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}\n" +
			".edu-cocreate-setup-card{display:flex;flex-direction:column;gap:7px;padding:12px;border:1px solid #e7e7e3;border-radius:32px;background:#fff;transition:box-shadow .3s ease,transform .3s cubic-bezier(.22,1,.36,1);transform:translateZ(0)}\n" +
			".edu-cocreate-setup-card:focus-within{border-color:#171717;box-shadow:inset 0 0 0 1px #171717}.edu-cocreate-setup-card:hover,.edu-cocreate-setup-options:hover,.edu-cocreate-board:hover{transform:translateY(-2px)}.edu-cocreate-setup-card:active,.edu-cocreate-setup-options:active,.edu-cocreate-board:active{transform:scale(.997)}\n" +
			".edu-cocreate-setup-no{font-size:10px;font-weight:700;letter-spacing:.08em;color:#9a9992}\n" +
			".edu-cocreate-setup-card b{font-size:12.5px;color:#171717}\n" +
			".edu-cocreate-setup-card .edu-input,.edu-cocreate-setup-card .edu-select{width:100%;box-sizing:border-box}\n" +
			".edu-cocreate-main-action{min-height:42px;font-size:13.5px;font-weight:600;padding:0 18px}\n" +
			".edu-cocreate-chat-head{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:14px 16px;border-bottom:1px solid #eee;background:linear-gradient(180deg,#fbfbf9,#f6f6f3)}\n" +
			".edu-cocreate-chat-brand{display:flex;align-items:center;gap:10px;min-width:0}\n" +
			".edu-cocreate-chat-avatar{width:32px;height:32px;border-radius:10px;display:grid;place-items:center;flex:0 0 auto;background:#171717;color:#fff;font-size:11px;font-weight:700;letter-spacing:.02em}\n" +
			".edu-cocreate-chat-brand b{display:block;font-size:12.5px;color:#171717}\n" +
			".edu-cocreate-chat-brand span{display:block;font-size:10.5px;color:#8b8a85;margin-top:1px}\n" +
			".edu-cocreate-chat-live{flex:0 0 auto;font-size:10px;color:#5f5e58;background:#ecece7;border-radius:999px;padding:3px 8px}\n" +
			".edu-cocreate-chat-list{display:flex;flex-direction:column;gap:12px;flex:1 1 auto;min-height:0;overflow:auto;padding:14px 14px 10px}\n" +
			".edu-cocreate-turn{display:flex;gap:8px;align-items:flex-start}\n" +
			".edu-cocreate-turn.is-teacher{flex-direction:row-reverse}\n" +
			".edu-cocreate-turn-avatar{width:24px;height:24px;border-radius:50%;display:grid;place-items:center;flex:0 0 auto;background:#efefeb;color:#5c5b56;font-size:9px;font-weight:700}\n" +
			".edu-cocreate-turn.is-teacher .edu-cocreate-turn-avatar{background:#171717;color:#fff}\n" +
			".edu-cocreate-turn-main{max-width:86%;min-width:0}\n" +
			".edu-cocreate-turn.is-teacher .edu-cocreate-turn-main{display:flex;flex-direction:column;align-items:flex-end}\n" +
			".edu-cocreate-bubble{padding:9px 11px;border-radius:12px 12px 12px 4px;background:#f4f4f1;color:#2b2b28;font-size:12px;line-height:1.6;white-space:pre-wrap;overflow-wrap:anywhere}\n" +
			".edu-cocreate-turn.is-teacher .edu-cocreate-bubble{background:#171717;color:#fff;border-radius:12px 12px 4px 12px}\n" +
			".edu-cocreate-turn-time{font-size:9.5px;color:#a2a19b;margin-top:3px;padding:0 2px}\n" +
			".edu-cocreate-chat-foot{padding:9px 14px;border-top:1px solid #eee;background:#fbfbf9;font-size:10.5px;color:#999891}\n" +
			".edu-cocreate-turn-foot{display:flex;align-items:center;gap:5px;margin-top:3px;padding:0 2px}\n" +
			".edu-cocreate-turn.is-teacher .edu-cocreate-turn-foot{justify-content:flex-end}\n" +
			".edu-cocreate-quote-btn{border:0;background:none;padding:0;font-size:9.5px;color:#8b8a85;cursor:pointer;text-decoration:underline;text-underline-offset:2px}\n" +
			".edu-cocreate-quote-btn:hover{color:#171717}\n" +
			".edu-cocreate-quote-bar{position:sticky;top:0;z-index:3;display:flex;flex-direction:column;gap:6px;margin-bottom:8px;padding:9px 11px;border:1px solid #deded9;border-left:3px solid #171717;border-radius:8px;background:#fafaf8}.edu-cocreate-turn-group{display:flex;flex-direction:column;gap:2px}.edu-cocreate-time-row{display:flex;justify-content:center;padding:1px 0}.edu-cocreate-time{border:0;background:none;padding:0;color:#b2b2b2;font-size:10px;line-height:1.4;cursor:pointer;font-weight:400}.edu-cocreate-time:hover{color:#9a9a9a}.edu-cocreate-quote-ref{display:block;width:100%;text-align:left;margin:3px 0 0;padding:4px 8px;border:0;border-radius:4px;background:#f2f2f2;color:#b0b0b0;font-size:11px;line-height:1.45;cursor:pointer}.edu-cocreate-quote-ref span{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.edu-cocreate-quote-ref:hover{background:#ececec;color:#8f8f8f}.edu-cocreate-turn.is-flash .edu-cocreate-bubble{animation:edu-chat-flash 1.4s ease}@keyframes edu-chat-flash{0%,100%{box-shadow:0 0 0 0 rgba(23,23,23,0)}20%{box-shadow:0 0 0 3px rgba(23,23,23,.18)}}\n" +
			".edu-cocreate-quote-text{font-size:11.5px;color:#55544f;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}\n" +
			".edu-cocreate-quote-actions{display:flex;gap:6px;flex-wrap:wrap}.edu-cocreate-turn.is-selectable .edu-cocreate-bubble{cursor:pointer;border:1px solid #c9c8c2;box-shadow:0 0 0 2px #f4f4f1;transition:background-color .16s ease,border-color .16s ease,box-shadow .16s ease,transform .16s ease}.edu-cocreate-turn.is-selectable .edu-cocreate-bubble:hover{border-color:#171717;box-shadow:0 0 0 2px #e8e8e3;transform:translateY(-1px);background:#efefeb}.edu-cocreate-turn.is-teacher.is-selectable .edu-cocreate-bubble:hover{background:#2a2a2a;border-color:#fff;box-shadow:0 0 0 2px #444}.edu-cocreate-turn.is-teacher.is-selectable .edu-cocreate-bubble{border-color:#6b6b68;box-shadow:0 0 0 2px #d8d8d3}.edu-cocreate-turn.is-selected .edu-cocreate-bubble{outline:2px solid #171717;outline-offset:2px}.edu-cocreate-select-hint{font-size:9.5px;color:#8b8a85}.edu-cocreate-chat-actionbar{padding:10px 12px;border-top:1px solid #eee;background:#fafaf8;display:flex;flex-direction:column;gap:7px}\n" +
			".edu-cocreate-mapping-grid{display:grid;grid-template-columns:1fr 1fr;gap:8px 12px;margin-top:8px}\n" +
			"@media(max-width:900px){.edu-cocreate-mapping-grid{grid-template-columns:1fr}}\n" +
			".edu-cocreate-checks{margin-top:12px;border-top:1px solid #eee;padding-top:10px}\n" +
			".edu-cocreate-checks summary{cursor:pointer;font-size:12px;font-weight:650;color:#171717;list-style:none;display:flex;align-items:center;gap:6px}\n" +
			".edu-cocreate-checks summary::before{content:\"✓\";display:inline-grid;place-items:center;width:18px;height:18px;border-radius:50%;background:#171717;color:#fff;font-size:10px}\n" +
			".edu-cocreate-checks[open] summary{margin-bottom:4px}\n" +
			".edu-cocreate-questions{margin-top:4px}\n" +
			".edu-cocreate-option{display:flex;align-items:center;gap:7px;text-align:left;min-height:34px}\n" +
			".edu-cocreate-option::before{content:'';width:13px;height:13px;border:1.5px solid #b9b9b4;border-radius:50%;flex:0 0 auto}\n" +
			".edu-cocreate-option:hover{border-color:#171717}\n" +
			".edu-cocreate-option:hover::before{border-color:#171717}\n" +
			"@media(max-width:900px){.edu-cocreate-setup-grid{grid-template-columns:1fr}.edu-cocreate-setup-options{grid-template-columns:1fr 1fr}.edu-cocreate-step b{display:none}}\n";
		const CO_CREATE_FIREWORK_PARTICLES = Array.from({ length: 30 }, (_, index) => {
			const angle = (Math.PI * 2 * index) / 30;
			const distance = 70 + (index % 5) * 24;
			return { tx: Math.round(Math.cos(angle) * distance), ty: Math.round(Math.sin(angle) * distance), delay: (index % 4) * 30 };
		});
		const CO_CREATE_COURSE_TYPES = ["字词积累", "古诗词", "文言文", "叙事类现代文", "说明类现代文", "议论类现代文", "写作课", "名著阅读", "口语交际", "综合性学习", "单元整合", "试卷讲评", "写字书法"];
		const CO_CREATE_TEXTBOOKS = ["统编版", "人教版", "北师大版", "苏教版", "沪教版", "鄂教版", "冀教版", "湘教版", "鲁教版", "长春版", "语文版", "其他"];
		const CO_CREATE_SECTION_STATUS = { auto: "自动", locked: "还没到", asking: "请回答", drafting: "可生成初稿", reviewing: "读初稿，进入下一节", confirmed: "已完成", skipped: "已跳过" };
		const CO_CREATE_LAYER_LABEL = { 1: "更细致", 2: "标准", 3: "标准", 4: "精简" };
		const CO_CREATE_LESSON_STATUS = { collecting: "收集预设", drafting: "逐节共创", checking: "体检", generating: "生成中", done: "已生成", archived: "已保存模板" };

		function LessonCocreateTab() {
			const [profile] = useApi("/edu/api/profile");
			const [classes] = useApi("/edu/api/org/classes");
			const [recent, refreshRecent] = useApi("/edu/api/lesson-cocreate");
			const [stats, refreshStats] = useApi("/edu/api/lesson-cocreate/stats");
			const [styles, refreshStyles] = useApi("/edu/api/lesson-cocreate/style");
			const [monthly] = useApi("/edu/api/lesson-cocreate/monthly");
			const [settings, refreshSettings] = useApi("/edu/api/lesson-cocreate/settings");
			const [templates, refreshTemplates] = useApi("/edu/api/lesson-cocreate/templates");
			const [archivedOptions, refreshArchivedOptions] = useApi("/edu/api/lesson-cocreate/archived-options");
			const [state, setState] = React.useState(null);
			const stateRef = React.useRef(null);
			const requestRef = React.useRef(Promise.resolve());
			const [error, setError] = React.useState("");
			const [busy, setBusy] = React.useState(false);
			const [boardTab, setBoardTab] = React.useState("board");
			const [selected, setSelected] = React.useState(3);
			const [answerDrafts, setAnswerDrafts] = React.useState({});
			const [feedbackText, setFeedbackText] = React.useState("");
			const [analysis, setAnalysis] = React.useState(null);
			const [rationale, setRationale] = React.useState("");
			const [skipReason, setSkipReason] = React.useState("");
			const [reflection, setReflection] = React.useState("");
			const [override, setOverride] = React.useState(false);
			const [overrideReason, setOverrideReason] = React.useState("");
			const [editingBlock, setEditingBlock] = React.useState("");
			const [editingText, setEditingText] = React.useState("");
			const [presetDraft, setPresetDraft] = React.useState({});
			const [showSections, setShowSections] = React.useState(false);
			const [settingsView, setSettingsView] = React.useState(false);
			const [archiveScopes, setArchiveScopes] = React.useState({ workflow: true, format: true, style: true });
			const [polishBusy, setPolishBusy] = React.useState(false);
			const [customOpen, setCustomOpen] = React.useState(false);
			const [customName, setCustomName] = React.useState("");
			const [customPurpose, setCustomPurpose] = React.useState("");
			const [quotedMessage, setQuotedMessage] = React.useState(null);
			const [draggingSection, setDraggingSection] = React.useState(null);
			const [dragOverSection, setDragOverSection] = React.useState(null);
			const dragTimerRef = React.useRef(null);
			const [pendingDelete, setPendingDelete] = React.useState(null);
			const [editingSection, setEditingSection] = React.useState(null);
			const [editName, setEditName] = React.useState("");
			const [editPurpose, setEditPurpose] = React.useState("");
			const sectionRailRef = React.useRef(null);
			const [toastMessage, setToastMessage] = React.useState("");
			const [fireworksKey, setFireworksKey] = React.useState(0);
			const dragSourceRef = React.useRef(0);
			const fireworksTimerRef = React.useRef(null);
			const toastTimerRef = React.useRef(null);
			const [supplementMode, setSupplementMode] = React.useState(false);
			const [supplementText, setSupplementText] = React.useState("");
			const [settingsDraft, setSettingsDraft] = React.useState({ teacher_name: "", school: "", default_template_id: "", default_template_name: "", default_textbook: "", default_duration_min: 45, default_layer: 2, default_mode: "normal", teaching_style_tags: [], fireworks_enabled: true });
			const [styleTagDraft, setStyleTagDraft] = React.useState("");
			const settingsAppliedRef = React.useRef(false);
			const chatListRef = React.useRef(null);
			const [setup, setSetup] = React.useState({ topic: "", grade: "", subject: "", duration_min: 45, lesson_type: "新授", course_type: "叙事类现代文", mode: "normal", layer: 2, class_id: "", class_name: "", template_id: "", textbook: "", format_option: "builtin", workflow_source_id: "", format_source_id: "", style_source_id: "" });
			const [templateName, setTemplateName] = React.useState("");
			const [uploading, setUploading] = React.useState(false);

			React.useEffect(() => {
				const data = profile.data || {};
				const subjects = data.subjects || [];
				const grades = data.grades || (data.grade ? [data.grade] : []);
				setSetup((current) => ({
					...current,
					grade: current.grade || "",
					subject: current.subject || subjects[0] || "",
					teacher_name: current.teacher_name || (data.teacher && data.teacher.name) || data.teacher_name || "",
					school: current.school || (data.school && data.school.name) || data.school_name || "",
				}));
			}, [profile.data]);
			const applySettingsToSetup = (data) => {
				if (!data) return;
				setSetup((current) => ({
					...current,
					teacher_name: data.teacher_name || current.teacher_name,
					school: data.school || current.school,
					template_id: data.default_template_id || "",
					format_option: "builtin",
					duration_min: data.default_duration_min || current.duration_min,
					layer: data.default_layer || current.layer,
					mode: data.default_mode || current.mode,
					textbook: data.default_textbook || current.textbook,
				}));
				setTemplateName(data.default_template_name || "");
			};
			React.useEffect(() => {
				const data = settings.data;
				if (!data || settingsAppliedRef.current) return;
				settingsAppliedRef.current = true;
				setSettingsDraft((current) => ({ ...current, ...data }));
				applySettingsToSetup(data);
			}, [settings.data]);
			React.useEffect(() => {
				const items = (classes.data && classes.data.items) || [];
				if (!items.length) return;
				setSetup((current) => {
					const found = items.find((item) => String(item.id) === String(current.class_id)) || items[0];
					const fallbackTextbook = ((settings.data && settings.data.default_textbook) || "统编版");
					return { ...current, class_id: String(found.id), class_name: found.name || "", grade: found.grade || current.grade || "", textbook: found.textbook || current.textbook || fallbackTextbook };
				});
			}, [classes.data]);

			const load = async (lessonId) => {
				setError(""); setBusy(true);
				try {
					const next = await api("GET", "/edu/api/lesson-cocreate/" + encodeURIComponent(lessonId));
					stateRef.current = next;
					setState(next);
					setSelected(Number(next.meta && next.meta.current_section) || 3);
					setAnalysis(null);
				} catch (failure) { setError(failure.message || "读取备课记录失败"); }
				finally { setBusy(false); }
			};

			const create = async () => {
				setError(""); setBusy(true);
				try {
					const selectedFormat = setup.format_option || "";
					const payload = { ...setup };
					payload.template_id = selectedFormat.startsWith("template:") ? selectedFormat.slice("template:".length) : "";
					payload.format_source_id = selectedFormat.startsWith("archive:") ? selectedFormat.slice("archive:".length) : "";
					payload.use_default_template = selectedFormat === "builtin";
					delete payload.format_option;
					const next = await api("POST", "/edu/api/lesson-cocreate", { ...payload, class_name: setup.class_name || "" });
					stateRef.current = next;
					setState(next);
					setSelected(Number(next.meta && next.meta.current_section) || 3);
					setBoardTab("board");
					refreshRecent();
				} catch (failure) { setError(failure.message || "创建备课失败"); }
				finally { setBusy(false); }
			};

			const uploadTemplate = async (file) => {
				if (!file) return;
				setError(""); setUploading(true);
				try {
					const bytes = new Uint8Array(await file.arrayBuffer());
					let binary = "";
					for (let index = 0; index < bytes.length; index += 8192) binary += String.fromCharCode.apply(null, bytes.subarray(index, index + 8192));
					const template = await api("POST", "/edu/api/lesson-cocreate/templates", { filename: file.name, content_base64: btoa(binary) });
					setSetup((current) => ({ ...current, template_id: template.id }));
					setTemplateName(template.filename || file.name);
					return template;
				} catch (failure) { setError(failure.message || "模板上传失败"); return null; }
				finally { setUploading(false); }
			};

			const uploadSettingsTemplate = async (file) => {
				const template = await uploadTemplate(file);
				if (template) {
					setSettingsDraft((current) => ({ ...current, default_template_id: template.id, default_template_name: template.filename || file.name }));
					refreshTemplates();
				}
			};
			const saveSettings = async () => {
				setError(""); setBusy(true);
				try {
					const saved = await api("PATCH", "/edu/api/lesson-cocreate/settings", {
						...settingsDraft,
						default_duration_min: Number(settingsDraft.default_duration_min) || 45,
						default_layer: Number(settingsDraft.default_layer) || 2,
					});
					setSettingsDraft((current) => ({ ...current, ...saved }));
					applySettingsToSetup(saved);
					settingsAppliedRef.current = true;
					refreshSettings();
					setSettingsView(false);
				} catch (failure) { setError(failure.message || "保存设置失败"); }
				finally { setBusy(false); }
			};
			const openSettings = () => {
				setSettingsDraft((current) => ({
					...current,
					...(settings.data || {}),
					teacher_name: (settings.data && settings.data.teacher_name) || current.teacher_name || setup.teacher_name || "",
					school: (settings.data && settings.data.school) || current.school || setup.school || "",
				}));
				setSettingsView(true);
			};

			const call = (method, path, body = {}) => {
				const run = async () => {
					const current = stateRef.current;
					if (!current) return null;
					setError(""); setBusy(true);
					try {
						const next = await api(method, "/edu/api/lesson-cocreate/" + encodeURIComponent(current.id) + path, { ...body, expected_revision: current.revision });
						stateRef.current = next;
						setState(next);
						return next;
					} catch (failure) { setError(failure.message || "操作失败"); return null; }
					finally { setBusy(false); }
				};
				const result = requestRef.current.then(run, run);
				requestRef.current = result.catch(() => null);
				return result;
			};

			const answer = async (questionId, text) => {
				const value = String(text || "").trim();
				if (!value) { setError("先写一个回答，或点一个选项"); return; }
				const next = await call("POST", "/answers", { question_id: questionId, answer: value });
				if (next) { setAnswerDrafts((current) => { const copy = { ...current }; delete copy[questionId]; return copy; }); setAnalysis(null); }
			};
			const draft = async () => { if (state) await call("POST", "/sections/" + selected + "/draft", { use_ai: true }); };
			const savePreset = async (key) => {
				const value = presetDraft[key] ?? "";
				const next = await call("PATCH", "/presets", { key, value });
				if (next) setPresetDraft((current) => { const copy = { ...current }; delete copy[key]; return copy; });
			};
			const saveBlock = async (blockId) => {
				if (!editingText.trim()) { setError("改动不能为空"); return; }
				const next = await call("PATCH", "/sections/" + selected + "/draft", { blocks: [{ id: blockId, text: editingText }] });
				if (next) { setEditingBlock(""); setEditingText(""); }
			};
			const feedback = async (action = "revise") => {
				if (!state) return;
				const result = await call("POST", "/sections/" + selected + "/feedback", { text: feedbackText, action, use_ai: true });
				if (result) { setAnalysis(result.analysis || null); setFeedbackText(""); }
			};
			const confirm = async () => { await call("POST", "/sections/" + selected + "/confirm", { rationale }); };
			const skip = async () => { await call("POST", "/sections/" + selected + "/skip", { reason: skipReason || "教师选择跳过" }); };
			const advance = async () => {
				const next = await call("POST", "/advance", { section_id: Number(selected) });
				if (next) setSelected(Number(next.meta.current_section) || selected);
			};
			const goFinalGenerate = async () => {
				const finalSection = (state.sections || []).filter((item) => ![10, 11].includes(Number(item.id))).slice(-1)[0];
				if (finalSection && !finalSection.advanced) {
					const next = await call("POST", "/advance", { section_id: Number(finalSection.id) });
					if (next) setSelected(Number(finalSection.id));
				}
				setBoardTab("style");
			};
			const addCustomSection = async () => {
				if (!customName.trim()) { setError("请填写环节名称"); return; }
				const next = await call("POST", "/custom-sections", { name: customName, purpose: customPurpose });
				if (next) {
					setCustomOpen(false); setCustomName(""); setCustomPurpose("");
					const custom = (next.sections || []).filter((item) => item.custom).slice(-1)[0];
					if (custom && custom.status !== "locked") setSelected(Number(custom.id));
				}
			};
			const reorderSections = async (fromId, toId) => {
				const ids = (state.sections || []).filter((item) => [3, 4, 5, 6, 7, 8, 9].includes(Number(item.id)) || item.custom).map((item) => Number(item.id));
				const fromIndex = ids.indexOf(Number(fromId));
				const toIndex = ids.indexOf(Number(toId));
				if (fromIndex < 0 || toIndex < 0 || fromIndex === toIndex) return;
				const next = ids.slice();
				next.splice(fromIndex, 1);
				next.splice(toIndex, 0, Number(fromId));
				await call("PATCH", "/sections/order", { order: next });
			};
			const startSectionPress = (event, item) => {
				const isLoop = [3, 4, 5, 6, 7, 8, 9].includes(Number(item.id)) || item.custom;
				if (!isLoop || event.pointerType === "mouse") return;
				clearTimeout(dragTimerRef.current);
				const element = event.currentTarget;
				const pointerId = event.pointerId;
				dragTimerRef.current = setTimeout(() => {
					setDraggingSection(Number(item.id));
					try { element.setPointerCapture(pointerId); } catch (ignored) {}
				}, 350);
			};
			const moveSectionPress = (event, item) => {
				if (draggingSection === null) return;
				const target = document.elementFromPoint(event.clientX, event.clientY);
				const holder = target && target.closest("[data-section-id]");
				if (holder) setDragOverSection(Number(holder.getAttribute("data-section-id")));
			};
			const endSectionPress = async (event, item) => {
				clearTimeout(dragTimerRef.current);
				const from = draggingSection;
				const to = dragOverSection;
				setDraggingSection(null);
				setDragOverSection(null);
				if (from !== null && to !== null && from !== to) await reorderSections(from, to);
			};
			const startSectionDrag = (event, item) => {
				dragSourceRef.current = Number(item.id);
				setDraggingSection(Number(item.id));
				event.dataTransfer && event.dataTransfer.setData("text/plain", String(item.id));
				if (event.dataTransfer) event.dataTransfer.effectAllowed = "move";
			};
			const dropSection = async (event, item) => {
				event.preventDefault();
				const from = event.dataTransfer ? event.dataTransfer.getData("text/plain") : "";
				setDraggingSection(null);
				setDragOverSection(null);
				if (from) await reorderSections(Number(from), Number(item.id));
			};
			const showToast = (message) => {
				clearTimeout(toastTimerRef.current);
				setToastMessage(message);
				toastTimerRef.current = setTimeout(() => setToastMessage(""), 1800);
			};
			const openSectionEditor = (item) => {
				setEditingSection(item);
				setEditName(String(item.name || ""));
				setEditPurpose(String(item.purpose || ""));
			};
			const saveSectionEdit = async () => {
				if (!editingSection) return;
				const next = await call("PATCH", "/sections/" + editingSection.id + "/edit", { name: editName, purpose: editPurpose });
				if (next) setEditingSection(null);
			};
			const confirmDeleteSection = async () => {
				if (!pendingDelete) return;
				const next = await call("DELETE", "/sections/" + pendingDelete.id);
				if (next) setPendingDelete(null);
			};
			const selectChatMessage = (message) => {
				setQuotedMessage(message);
				setSupplementMode(false);
				setSupplementText("");
			};
			const applyChatAction = async (action, text = "") => {
				if (!quotedMessage) return;
				const next = await call("POST", "/chat-actions", { message_id: quotedMessage.id, action, text });
				if (next) {
					if (action === "rephrase_question") {
						const updated = (next.chat || []).find((item) => item.id === quotedMessage.id);
						if (updated) setQuotedMessage({ ...quotedMessage, text: updated.text });
					} else {
						setQuotedMessage(null);
					}
					setSupplementMode(false); setSupplementText("");
				}
			};
			const runCheck = async () => { await call("POST", "/check"); };
			const generate = async () => {
				const next = await call("POST", "/generate", { override, override_reason: overrideReason });
				if (next && next.output) { setBoardTab("style"); celebrate(); }
			};
			const saveReflection = async () => { await call("POST", "/reflection", { text: reflection }); };
			const polishReflection = async () => {
				const current = stateRef.current;
				const text = String(reflection || (current && current.reflection && current.reflection.text) || "").trim();
				if (!current || !text) { setError("请先输入关键词或初稿，再点 AI 润色"); return; }
				setError(""); setPolishBusy(true);
				try {
					const result = await api("POST", "/edu/api/lesson-cocreate/" + encodeURIComponent(current.id) + "/reflection/polish", { text });
					if (result && result.text) setReflection(result.text);
				} catch (failure) { setError(failure.message || "润色失败"); }
				finally { setPolishBusy(false); }
			};
			const TEMPLATE_ELEMENT_LABELS = { workflow: "工作流", format: "教案格式", style: "教学风格" };
			const removeTemplateElement = async (item, kind) => {
				const remaining = (item.template_elements || []).filter((key) => key !== kind);
				if (!window.confirm("删除这条备课保存的「" + (TEMPLATE_ELEMENT_LABELS[kind] || kind) + "」元素？")) return;
				try {
					const next = await api("PATCH", "/edu/api/lesson-cocreate/" + encodeURIComponent(item.id) + "/archive-scope", { elements: remaining, expected_revision: item.revision });
					refreshRecent(); refreshArchivedOptions();
					if (stateRef.current && stateRef.current.id === item.id && next) { stateRef.current = next; setState(next); }
				} catch (failure) { setError(failure.message || "删除模板元素失败"); }
			};
			const archive = async () => {
				const chosen = ["workflow", "format", "style"].filter((key) => archiveScopes[key]);
				if (!chosen.length) { setError("至少选择一个保存内容"); return; }
				const scope = chosen.length === 3 ? "all" : chosen.join("_");
				const next = await call("POST", "/archive", { scope });
				if (next) { refreshStats(); refreshStyles(); refreshArchivedOptions(); }
			};

			React.useEffect(() => {
				if (!state || boardTab !== "style") return;
				const loop = (state.sections || []).filter((item) => [3, 4, 5, 6, 7, 8, 9].includes(Number(item.id)) || item.custom);
				const count = loop.filter((item) => ["confirmed", "skipped"].includes(item.status) || item.advanced).length;
				if (loop.length > 0 && count < loop.length && !["done", "archived"].includes(state.status)) {
					setBoardTab("board");
					return;
				}
				if (!((state.checks || []).length)) call("POST", "/check");
			}, [boardTab, state && state.id]);

			React.useEffect(() => {
				if (!quotedMessage) return;
				const dismiss = (event) => {
					if (event.target.closest && (event.target.closest(".edu-cocreate-chat-actionbar") || event.target.closest(".is-selectable"))) return;
					setQuotedMessage(null); setSupplementMode(false);
				};
				document.addEventListener("pointerdown", dismiss);
				return () => document.removeEventListener("pointerdown", dismiss);
			}, [quotedMessage]);

			React.useEffect(() => {
				const list = chatListRef.current;
				if (list) list.scrollTop = list.scrollHeight;
			}, [state && state.chat ? state.chat.length : 0]);
			React.useEffect(() => {
				const rail = sectionRailRef.current;
				if (!rail) return undefined;
				const onWheel = (event) => {
					if (rail.scrollWidth <= rail.clientWidth + 1) return;
					if (Math.abs(event.deltaY) <= Math.abs(event.deltaX)) return;
					event.preventDefault();
					rail.scrollLeft += event.deltaY;
				};
				rail.addEventListener("wheel", onWheel, { passive: false });
				return () => rail.removeEventListener("wheel", onWheel);
			}, [showSections, state && state.sections ? state.sections.length : 0]);



			React.useEffect(() => {
				const scope = state && state.archive && state.archive.scope;
				if (!scope) return;
				const keys = scope === "all" ? ["workflow", "format", "style"] : String(scope).split("_");
				setArchiveScopes({ workflow: keys.includes("workflow"), format: keys.includes("format"), style: keys.includes("style") });
			}, [state && state.archive && state.archive.scope]);

			if (settingsView) {
				const templateItems = (templates.data && templates.data.items) || [];
				return h("div", { className: "edu-cocreate" },
					h("div", { className: "edu-cocreate-head" },
						h("div", null, h("h1", null, "默认设置"), h("div", { className: "edu-meta" }, "只管理可跨课复用的偏好；班级和单课内容不在这里填写。")),
						h("button", { className: "edu-btn edu-btn-sm", onClick: () => setSettingsView(false) }, "返回备课")),
					h(ErrorLine, { error: error }),
					h("div", { className: "edu-card" },
						h("h3", null, "教师信息"),
						h("div", { className: "edu-row" },
							h("label", { className: "edu-field", style: { flex: "1 1 220px" } }, h("span", null, "教师姓名"),
								h("input", { className: "edu-input", value: settingsDraft.teacher_name || "", onChange: (event) => setSettingsDraft({ ...settingsDraft, teacher_name: event.target.value }) })),
							h("label", { className: "edu-field", style: { flex: "2 1 280px" } }, h("span", null, "学校"),
								h("input", { className: "edu-input", value: settingsDraft.school || "", onChange: (event) => setSettingsDraft({ ...settingsDraft, school: event.target.value }) })),
							h("label", { className: "edu-field", style: { flex: "1 1 220px" } }, h("span", null, "教材版本"),
								h(Combo, { id: "settings-textbook", value: settingsDraft.default_textbook || "", ariaLabel: "默认教材版本", placeholder: "未设置", options: [{ value: "", label: "未设置" }, ...CO_CREATE_TEXTBOOKS.map((item) => ({ value: item, label: item }))], onChange: (value) => setSettingsDraft({ ...settingsDraft, default_textbook: value }) })))),
					h("div", { className: "edu-card", style: { marginTop: "12px" } },
						h("h3", null, "默认教案"),
						h("div", { className: "edu-row" },
							h("label", { className: "edu-field", style: { flex: "2 1 280px" } }, h("span", null, "默认模板"),
								h(Combo, { id: "settings-template", value: settingsDraft.default_template_id || "", ariaLabel: "默认模板", placeholder: "不使用模板", options: [{ value: "", label: "不使用模板" }, ...templateItems.map((item) => ({ value: item.id, label: item.filename }))], onChange: (value) => {
									const item = templateItems.find((entry) => entry.id === value);
									setSettingsDraft({ ...settingsDraft, default_template_id: value, default_template_name: item ? item.filename : "" });
								} })),
							h("label", { className: "edu-btn edu-btn-sm", style: { cursor: "pointer", flex: "0 0 auto" } }, uploading ? "上传中…" : "上传新模板",
								h("input", { type: "file", accept: ".docx,.md", style: { display: "none" }, disabled: uploading, onChange: (event) => uploadSettingsTemplate(event.target.files && event.target.files[0]) }))),
						h("div", { className: "edu-row", style: { marginTop: "8px" } },
							h("label", { className: "edu-field", style: { flex: "0 1 130px" } }, h("span", null, "默认课时"),
								h("select", { className: "edu-select", value: settingsDraft.default_duration_min || 45, onChange: (event) => setSettingsDraft({ ...settingsDraft, default_duration_min: Number(event.target.value) }) },
									[40, 45, 50, 60].map((item) => h("option", { key: item, value: item }, item + " 分钟")))),
							h("label", { className: "edu-field", style: { flex: "0 1 160px" } }, h("span", null, "提问数量"),
								h("select", { className: "edu-select", value: settingsDraft.default_layer || 2, onChange: (event) => setSettingsDraft({ ...settingsDraft, default_layer: Number(event.target.value) }) },
									h("option", { value: 1 }, "更细致"), h("option", { value: 2 }, "标准"), h("option", { value: 4 }, "精简"))),
							h("label", { className: "edu-field", style: { flex: "0 1 220px" } }, h("span", null, "默认模式"),
								h("select", { className: "edu-select", value: settingsDraft.default_mode || "standard", onChange: (event) => setSettingsDraft({ ...settingsDraft, default_mode: event.target.value }) },
									h("option", { value: "public" }, "公开课"), h("option", { value: "normal" }, "普通课"))))),
					h("div", { className: "edu-card", style: { marginTop: "12px" } },
						h("h3", null, "教学风格"),
						h("p", { className: "edu-meta" }, "教学风格以标签形式保存，选中后带入之后每次备课；可随时增减。"),
						h("div", { className: "edu-row", style: { gap: "6px" } },
							(settingsDraft.teaching_style_tags || []).length ? (settingsDraft.teaching_style_tags || []).map((tag) => h("span", { key: tag, className: "edu-tag", style: { display: "inline-flex", gap: "6px", alignItems: "center" } }, tag, h("button", { type: "button", style: { border: 0, background: "none", padding: 0, cursor: "pointer" }, onClick: () => setSettingsDraft({ ...settingsDraft, teaching_style_tags: (settingsDraft.teaching_style_tags || []).filter((item) => item !== tag) }) }, "×"))) : h("span", { className: "edu-meta" }, "还没有教学风格标签")),
						h("div", { className: "edu-row", style: { marginTop: "8px" } },
							h("input", { className: "edu-input", style: { flex: "1 1 260px" }, value: styleTagDraft, placeholder: "如：少讲多练、古诗文重诵读、追问依据", onChange: (event) => setStyleTagDraft(event.target.value) }),
							h("button", { className: "edu-btn edu-btn-sm", onClick: () => { const tag = styleTagDraft.trim(); if (tag && !(settingsDraft.teaching_style_tags || []).includes(tag)) setSettingsDraft({ ...settingsDraft, teaching_style_tags: [...(settingsDraft.teaching_style_tags || []), tag].slice(0, 10) }); setStyleTagDraft(""); } }, "添加标签"))),
					h("div", { className: "edu-row", style: { marginTop: "12px" } },
						h("label", { className: "edu-field", style: { flex: "1 1 260px" } }, h("span", null, "生成完成提示动效（试做）"),
							h("label", { className: "edu-meta", style: { display: "flex", gap: "6px", alignItems: "center" } }, h("input", { type: "checkbox", checked: settingsDraft.fireworks_enabled !== false, onChange: (event) => setSettingsDraft({ ...settingsDraft, fireworks_enabled: event.target.checked }) }), "生成成功时播放一次白色烟花；减少动态效果时自动跳过"))),
					h("div", { className: "edu-row", style: { marginTop: "12px" } },
						h("button", { className: "edu-btn edu-btn-primary", disabled: busy, onClick: saveSettings }, "保存设置"),
						h("button", { className: "edu-btn", onClick: () => setSettingsView(false) }, "取消")));
			}

			if (!state) {
				return h("div", { className: "edu-cocreate" },
					h("div", { className: "edu-card" },
						h("div", { className: "edu-row", style: { justifyContent: "space-between", alignItems: "center" } },
						h("h3", { style: { margin: 0 } }, "开始备课共创"),
						h("button", { className: "edu-btn edu-btn-sm", onClick: openSettings }, "默认设置")),
					h("div", { className: "edu-cocreate-setup-fields" },
						h("label", { className: "edu-cocreate-setup-field" }, h("span", null, "课题"),
							h("input", { className: "edu-input", value: setup.topic, placeholder: "如：背影", onChange: (event) => setSetup({ ...setup, topic: event.target.value }) })),
						h("label", { className: "edu-cocreate-setup-field" }, h("span", null, "班级"),
							h("select", { className: "edu-select", value: setup.class_id, onChange: (event) => {
								const items = (classes.data && classes.data.items) || [];
								const found = items.find((item) => String(item.id) === event.target.value);
								const fallbackTextbook = ((settings.data && settings.data.default_textbook) || "统编版");
								setSetup({ ...setup, class_id: event.target.value, class_name: found ? found.name : "", grade: found ? found.grade || setup.grade : setup.grade, textbook: (found && found.textbook) || fallbackTextbook });
							} }, ((classes.data && classes.data.items) || []).map((item) => h("option", { key: item.id, value: String(item.id) }, item.name))),
							h("small", { className: "edu-meta" }, [setup.grade, setup.subject].filter(Boolean).join(" · "))),
						h("label", { className: "edu-cocreate-setup-field" }, h("span", null, "教材版本"),
							h(Combo, { id: "co-textbook", value: setup.textbook || "统编版", onChange: (value) => setSetup({ ...setup, textbook: value }), ariaLabel: "教材版本", options: (CO_CREATE_TEXTBOOKS.includes(setup.textbook) ? CO_CREATE_TEXTBOOKS : [setup.textbook, ...CO_CREATE_TEXTBOOKS]).filter(Boolean).map((item) => ({ value: item, label: item })) })),
						h("label", { className: "edu-cocreate-setup-field" }, h("span", null, "课型"),
							h(Combo, { id: "co-course-type", value: setup.course_type, onChange: (value) => setSetup({ ...setup, course_type: value }), ariaLabel: "课型", options: CO_CREATE_COURSE_TYPES.map((item) => ({ value: item, label: item })) })),
						h("label", { className: "edu-cocreate-setup-field" }, h("span", null, "课时"),
							h("select", { className: "edu-select", value: setup.duration_min, onChange: (event) => setSetup({ ...setup, duration_min: Number(event.target.value) || 45 }) },
								[40, 45, 50, 60].map((item) => h("option", { key: item, value: item }, item + " 分钟")))),
						h("label", { className: "edu-cocreate-setup-field" }, h("span", null, "模式"),
							h("select", { className: "edu-select", value: setup.mode, onChange: (event) => setSetup({ ...setup, mode: event.target.value }) },
								h("option", { value: "public" }, "公开课"), h("option", { value: "normal" }, "普通课"))),
						h("label", { className: "edu-cocreate-setup-field" }, h("span", null, "教案格式"),
							h(Combo, { id: "co-format", value: setup.format_option || "builtin", onChange: (value) => setSetup({ ...setup, format_option: value }), ariaLabel: "教案格式", options: [
								{ value: "builtin", label: "默认" },
								...((templates.data && templates.data.items) || []).map((item) => ({ value: "template:" + item.id, label: item.filename })),
								...((archivedOptions.data && archivedOptions.data.items) || []).filter((item) => item.can_format).map((item) => ({ value: "archive:" + item.id, label: "模板 · " + item.topic })),
							] })),
						h("label", { className: "edu-cocreate-setup-field" }, h("span", null, "工作流来源"),
							h(Combo, { id: "co-workflow", value: setup.workflow_source_id || "", onChange: (value) => setSetup({ ...setup, workflow_source_id: value }), ariaLabel: "工作流来源", options: [
								{ value: "", label: "默认" },
								...((archivedOptions.data && archivedOptions.data.items) || []).filter((item) => item.can_workflow).map((item) => ({ value: item.id, label: [item.topic, item.grade, item.course_type].filter(Boolean).join(" · ") })),
							] })),
						h("label", { className: "edu-cocreate-setup-field" }, h("span", null, "教学风格"),
							h(Combo, { id: "co-style", value: setup.style_source_id || "", onChange: (value) => setSetup({ ...setup, style_source_id: value }), ariaLabel: "教学风格", options: [
								{ value: "", label: "默认" },
								...((archivedOptions.data && archivedOptions.data.items) || []).filter((item) => item.can_style).map((item) => ({ value: item.id, label: [item.topic, item.style_description || item.grade].filter(Boolean).join(" · ") })),
							] }))),
h(ErrorLine, { error: error }),
						h("button", { className: "edu-btn edu-btn-primary", style: { marginTop: "12px", width: "100%", minHeight: "44px" }, disabled: busy || !setup.topic.trim() || !setup.class_id, onClick: create }, busy ? "创建中…" : !setup.topic.trim() ? "先填课题" : "开始备课")),
					recent.data && recent.data.items && recent.data.items.length ? h("div", { className: "edu-card", style: { marginTop: "14px" } },
						h("h3", null, "最近备课"),
						h("ul", { className: "edu-list" }, recent.data.items.map((item) => {
							const isDraft = ["collecting", "drafting", "checking"].includes(item.status);
							const elements = item.template_elements || [];
							return h("li", { key: item.id, className: "edu-item" + (isDraft ? " is-draft" : ""), style: { cursor: "pointer" }, onClick: () => load(item.id) },
								h("div", { className: "edu-item-head" },
									h("div", { className: "edu-item-title" },
										h("span", { className: "edu-item-title-text" }, item.topic || "未命名课题"),
										h("span", { className: "edu-tag" }, isDraft ? "未完成草稿" : (CO_CREATE_LESSON_STATUS[item.status] || item.status)),
										item.reflection_saved ? h("span", { className: "edu-tag edu-reflection-tag" }, "已保存反思") : null),
									elements.length ? h("div", { className: "edu-item-elements" },
										elements.map((kind) => h("span", { key: kind, className: "edu-template-element" }, TEMPLATE_ELEMENT_LABELS[kind] || kind, h("button", { type: "button", className: "edu-template-remove", "aria-label": "移除" + (TEMPLATE_ELEMENT_LABELS[kind] || kind), onClick: (event) => { event.stopPropagation(); removeTemplateElement(item, kind); } }, "移除")))) : null),
								h("div", { className: "edu-meta" }, [item.grade, item.subject, String(item.updated_at || "").replace("T", " ").slice(0, 16)].filter(Boolean).join(" · ")));
						}))) : null);
			}

			const sections = state.sections || [];
			const displaySections = sections.filter((item) => ![10, 11].includes(Number(item.id)));
			const section = sections.find((item) => Number(item.id) === Number(selected)) || displaySections[0] || sections[0] || {};
			const presetCount = (state.presets || []).filter((item) => item.value && item.value !== "待确认" && item.value !== "待定课题").length;
			const confirmedCount = sections.filter((item) => item.status === "confirmed").length;
			const loopSections = sections.filter((item) => [3, 4, 5, 6, 7, 8, 9].includes(Number(item.id)) || item.custom);
			const settledCount = loopSections.filter((item) => ["confirmed", "skipped"].includes(item.status) || item.advanced).length;
			const isSettled = (loopSections.length > 0 && settledCount >= loopSections.length) || ["done", "archived"].includes(state.status);
			const answered = (section.questions || []).some((item) => item.answer);
			const hasDraft = !!(section.draft && (section.draft.blocks || []).length);
			const sectionDone = ["confirmed", "skipped"].includes(section.status);
			const sectionAuto = section.status === "auto";
			const stage = sectionAuto ? "auto" : sectionDone ? "done" : hasDraft ? "review" : answered ? "draft" : section.status === "locked" ? "locked" : "answer";
			const stepLabels = ["回答", "初稿", "进入下一节", "生成教案"];
			const activeStep = isSettled ? 3 : stage === "answer" ? 0 : stage === "draft" ? 1 : stage === "review" ? 2 : stage === "done" ? 3 : -1;
			const currentSection = sections.find((item) => Number(item.id) === Number(state.meta.current_section)) || section;
			const selectedIndex = Math.max(0, displaySections.findIndex((item) => Number(item.id) === Number(selected)));
			const selectedNo = selectedIndex + 1;
			const isFinalSection = displaySections.length > 0 && selectedIndex === displaySections.length - 1;
			const checks = state.checks || [];
			const failedChecks = checks.filter((item) => item.status === "fail");
			const blockingChecks = failedChecks.filter((item) => item.mandatory);
			const mandatoryChecks = checks.filter((item) => item.mandatory);
			const optionalChecks = checks.filter((item) => !item.mandatory);
			const blockEvidence = (block) => (block.evidence_ids || []).map((id) => (section.evidence || []).find((item) => item.id === id)).filter(Boolean);

			const chatMessages = (state.chat || []).filter((message) => ["question", "answer", "explanation"].includes(message.type));
			const findQuestionMessage = (message) => {
				const questionRef = (message.refs || []).find((ref) => ref && ref.type === "question");
				if (!questionRef) return null;
				return chatMessages.find((item) => item.type === "question" && (String(item.id) === String(questionRef.id) || (item.refs || []).some((ref) => ref && ref.type === "question" && String(ref.id) === String(questionRef.id)))) || null;
			};
			const scrollToChatMessage = (id) => {
				const target = document.getElementById("edu-chat-msg-" + id);
				if (!target) return;
				target.scrollIntoView({ behavior: "smooth", block: "center" });
				target.classList.add("is-flash");
				setTimeout(() => target.classList.remove("is-flash"), 1400);
			};
			const chat = h("div", { className: "edu-card edu-cocreate-chat" },
				h("div", { className: "edu-cocreate-chat-head" },
					h("div", { className: "edu-cocreate-chat-brand" },
						h("span", { className: "edu-cocreate-chat-avatar" }, "AI"),
						h("div", null, h("b", null, "对话区"), h("span", null, "只记录 AI 提问与教师回答"))),
					h("span", { className: "edu-cocreate-chat-live" }, "记录中")),
				h("div", { className: "edu-cocreate-chat-list", ref: chatListRef }, chatMessages.map((message, messageIndex) => {
					const teacher = message.role === "teacher";
					const selectable = message.type === "question" || message.type === "answer";
					const selectedNow = quotedMessage && quotedMessage.id === message.id;
					const explainQuestion = message.type === "explanation" ? findQuestionMessage(message) : null;
					const previous = messageIndex > 0 ? chatMessages[messageIndex - 1] : null;
					const showTime = !previous || (new Date(message.at).getTime() - new Date(previous.at).getTime() > 5 * 60 * 1000);
					return h("div", { key: message.id, className: "edu-cocreate-turn-group" },
						showTime ? h("div", { className: "edu-cocreate-time-row" }, h(ChatTime, { value: message.at })) : null,
						h("div", { id: "edu-chat-msg-" + message.id, className: "edu-cocreate-turn" + (teacher ? " is-teacher" : "") + (selectable ? " is-selectable" : "") + (selectedNow ? " is-selected" : "") },
							h("span", { className: "edu-cocreate-turn-avatar" }, teacher ? "我" : "AI"),
							h("div", { className: "edu-cocreate-turn-main" },
								h("div", { className: "edu-cocreate-bubble", onClick: selectable ? () => selectChatMessage(message) : undefined }, message.text),
								explainQuestion ? h("button", { type: "button", className: "edu-cocreate-quote-ref", onClick: () => scrollToChatMessage(explainQuestion.id) }, h("span", null, explainQuestion.text)) : null)));
				})),
				quotedMessage ? h("div", { className: "edu-cocreate-chat-actionbar" },
					h("div", { className: "edu-cocreate-quote-text" }, (quotedMessage.type === "answer" ? "教师回答：" : "AI 问题：") + String(quotedMessage.text || "").slice(0, 80)),
					supplementMode ? h("div", { className: "edu-row" },
						h("input", { className: "edu-input", style: { flex: "1 1 220px" }, placeholder: "补充回答，写一句即可", value: supplementText, onChange: (event) => setSupplementText(event.target.value) }),
						h("button", { className: "edu-btn edu-btn-sm edu-btn-primary", disabled: busy || !supplementText.trim(), onClick: () => applyChatAction("supplement_answer", supplementText) }, "写回回答")) :
					h("div", { className: "edu-cocreate-quote-actions" },
						...(quotedMessage.type === "answer" ? [
							h("button", { className: "edu-btn edu-btn-sm", disabled: busy, onClick: () => applyChatAction("reanswer") }, "重新回答"),
							h("button", { className: "edu-btn edu-btn-sm", disabled: busy, onClick: () => setSupplementMode(true) }, "补充回答")
						] : [
							h("button", { className: "edu-btn edu-btn-sm", disabled: busy, onClick: () => applyChatAction("rephrase_question") }, "换个问法"),
							h("button", { className: "edu-btn edu-btn-sm", disabled: busy, onClick: () => applyChatAction("explain_question") }, "解释问题")
						]))) : null,
				h("div", { className: "edu-cocreate-chat-foot" }, "AI 先问再写；进入下一节后仍可返回修改"));

			const integrityWarnings = (state.sections || []).map((item) => item.integrity_warning).filter((item) => item && item.affected);
			const sectionBar = h("div", { className: "edu-row", style: { justifyContent: "space-between", alignItems: "center", marginBottom: "8px" } },
						h("div", null, h("b", null, "第 " + selectedNo + " / " + displaySections.length + " 节 · " + (section.name || "当前节"))),
						h("button", { className: "edu-btn edu-btn-sm", onClick: () => setShowSections(!showSections) }, showSections ? "收起全部" : "查看全部 " + displaySections.length + " 节"));
			const board = h("div", { className: "edu-cocreate-board" },
				h("div", { className: "edu-cocreate-board-head" },
				h("div", { className: "edu-cocreate-tabs" },
					[["board", "工作区"], ...(isSettled && isFinalSection ? [["style", "生成教案"]] : [])].map(([key, label]) =>
						h("button", { key, type: "button", className: boardTab === key ? "on" : "", onClick: () => setBoardTab(key) }, label))),
				),
				h("div", { className: "edu-cocreate-board-body" },
				integrityWarnings.length ? h("div", { className: "edu-cocreate-integrity-warning", role: "alert" },
					h("b", null, "教案最小完整性可能受影响"),
					integrityWarnings.map((warning, index) => h("div", { key: index, style: { marginTop: "4px" } },
						(warning.section_name ? "「" + warning.section_name + "」" : "") + (warning.reason || "环节修改后需要复核。"),
						(warning.suggestions || []).length ? h("ul", null, warning.suggestions.map((item, i) => h("li", { key: i }, item))) : null))) : null,
				boardTab === "presets" ? h("div", { className: "edu-card" },
					h("h3", null, "预设与回答 · " + presetCount + "/17"),
					h("ul", { className: "edu-list" }, (state.presets || []).map((preset) => h("li", { key: preset.key, className: "edu-item", style: { cursor: "default" } },
						h("div", null, preset.label, h("span", { className: "edu-tag" }, preset.locked ? "自动" : preset.source === "teacher" ? "教师" : "待填")),
						preset.locked ? h("div", { className: "edu-meta" }, preset.value) : h("div", { className: "edu-row" },
							h("input", { className: "edu-input", style: { flex: "1 1 220px" }, value: presetDraft[preset.key] ?? preset.value, onChange: (event) => setPresetDraft({ ...presetDraft, [preset.key]: event.target.value }) }),
							h("button", { className: "edu-btn edu-btn-sm", onClick: () => savePreset(preset.key) }, "保存预设")))))) : null,
				boardTab === "board" && editingSection ? h("div", { className: "edu-cocreate-subpage" },
					h("div", { className: "edu-row", style: { justifyContent: "space-between", alignItems: "center" } },
						h("div", null, h("h3", null, "编辑环节"), h("div", { className: "edu-meta" }, editingSection.custom ? "自定义环节，可直接修改名称和目的。" : "自带环节，保存后会检查教案最小完整性。")),
						h("button", { className: "edu-btn edu-btn-sm", onClick: () => setEditingSection(null) }, "返回工作区")),
					h("div", { className: "edu-card" },
						h("label", { className: "edu-field" }, h("span", null, "环节名称"),
							h("input", { className: "edu-input", value: editName, placeholder: "如：课堂观察记录", onChange: (event) => setEditName(event.target.value) })),
						h("label", { className: "edu-field", style: { marginTop: "12px" } }, h("span", null, "环节说明 / 目的"),
							h("textarea", { className: "edu-input", style: { minHeight: "96px", resize: "vertical" }, value: editPurpose, placeholder: "写清这个环节要解决什么，修改后会据此复核教案结构", onChange: (event) => setEditPurpose(event.target.value) })),
						h("div", { className: "edu-row", style: { marginTop: "14px", justifyContent: "flex-end" } },
							h("button", { className: "edu-btn edu-btn-sm", onClick: () => setEditingSection(null) }, "取消"),
							h("button", { className: "edu-btn edu-btn-sm edu-btn-primary", disabled: busy || !editName.trim(), onClick: saveSectionEdit }, busy ? "保存中…" : "保存修改")))) :
				boardTab === "board" && customOpen ? h("div", { className: "edu-cocreate-subpage" },
					h("div", { className: "edu-row", style: { justifyContent: "space-between", alignItems: "center" } },
						h("div", null, h("h3", null, "添加环节"), h("div", { className: "edu-meta" }, "填写环节名称和目的，AI 会生成对应问题；添加后回到工作区。")),
						h("button", { className: "edu-btn edu-btn-sm", onClick: () => setCustomOpen(false) }, "返回工作区")),
					h("div", { className: "edu-card" },
						h("label", { className: "edu-field" }, h("span", null, "环节名称"), h("input", { className: "edu-input", value: customName, placeholder: "如：课堂观察记录", onChange: (event) => setCustomName(event.target.value) })),
						h("label", { className: "edu-field", style: { marginTop: "10px" } }, h("span", null, "这个环节想做什么"), h("input", { className: "edu-input", value: customPurpose, placeholder: "写清目的，AI 会据此生成问题", onChange: (event) => setCustomPurpose(event.target.value) })),
						h("div", { className: "edu-row", style: { marginTop: "12px" } },
							h("button", { className: "edu-btn edu-btn-sm edu-btn-primary", disabled: busy, onClick: addCustomSection }, "添加并生成问题"),
							h("button", { className: "edu-btn edu-btn-sm", onClick: () => setCustomOpen(false) }, "取消")))) :
				boardTab === "board" ? h("div", null,
					sectionBar,
					showSections ? h("div", null,
						h("div", { className: "edu-meta", style: { margin: "2px 0 6px" } }, "长按环节可拖动排序；滚轮可左右滚动。"),
						h("div", { className: "edu-cocreate-section-strip" },
						h("div", { className: "edu-cocreate-sections", ref: sectionRailRef }, displaySections.map((item, index) => {
							const isLoop = [3, 4, 5, 6, 7, 8, 9].includes(Number(item.id)) || item.custom;
							return h("button", {
								key: item.id, type: "button", "data-section-id": item.id,
								className: "edu-cocreate-section" + (Number(item.id) === Number(selected) ? " on" : "") + (item.status === "confirmed" ? " done" : "") + (draggingSection === Number(item.id) ? " is-dragging" : "") + (dragOverSection === Number(item.id) && draggingSection !== null ? " is-drag-over" : "") + (isLoop ? " is-sortable" : ""),
								onClick: () => setSelected(Number(item.id)),
								onPointerDown: (event) => startSectionPress(event, item),
								onPointerMove: (event) => moveSectionPress(event, item),
								onPointerUp: (event) => endSectionPress(event, item),
								onPointerCancel: () => endSectionPress(null, item),
								draggable: isLoop,
								onDragStart: (event) => startSectionDrag(event, item),
								onDragOver: (event) => { if (isLoop) { event.preventDefault(); setDragOverSection(Number(item.id)); } },
								onDrop: (event) => dropSection(event, item),
								onDragEnd: () => { setDraggingSection(null); setDragOverSection(null); },
							}, h("b", null, String(index + 1).padStart(2, "0")), h("span", null, item.name), isLoop ? h("small", { className: "edu-cocreate-drag-hint" }, "长按拖动") : null, h("small", null, CO_CREATE_SECTION_STATUS[item.status] || item.status));
						})), h("button", { type: "button", className: "edu-cocreate-add-frozen", onClick: () => { setShowSections(false); setCustomOpen(true); } }, h("b", null, "＋"), h("span", null, "添加环节")))) : null,
					showSections ? h("div", { className: "edu-cocreate-dropzones" },
						h("div", { className: "edu-cocreate-dropzone is-edit" + (draggingSection !== null ? " is-active" : ""), onDragOver: (event) => event.preventDefault(), onDrop: (event) => {
							event.preventDefault();
							const from = Number(event.dataTransfer ? event.dataTransfer.getData("text/plain") : 0) || Number(dragSourceRef.current) || Number(draggingSection) || 0;
							const target = displaySections.find((item) => Number(item.id) === from);
							setDraggingSection(null); setDragOverSection(null);
							if (target) openSectionEditor(target);
						} }, h("b", null, "编辑环节"), h("span", null, draggingSection !== null ? "松手打开编辑页" : "拖到这里，修改名称与目的")),
						h("div", { className: "edu-cocreate-dropzone is-delete" + (draggingSection !== null ? " is-active" : ""), onDragOver: (event) => { event.preventDefault(); const source = Number(dragSourceRef.current) || Number(draggingSection) || 0; const sourceSection = displaySections.find((item) => Number(item.id) === source); if (sourceSection && !sourceSection.custom) showToast("标准环节不能删除"); }, onDrop: (event) => {
							event.preventDefault();
							const from = Number(event.dataTransfer ? event.dataTransfer.getData("text/plain") : 0) || Number(dragSourceRef.current) || Number(draggingSection) || 0;
							const target = displaySections.find((item) => Number(item.id) === from);
							setDraggingSection(null); setDragOverSection(null);
							if (!target) return;
							if (!target.custom) { showToast("标准环节不能删除"); return; }
							setPendingDelete(target);
						} }, h("b", null, "删除环节"), h("span", null, draggingSection !== null ? "松手删除" : "仅自定义环节可删除"))) : null,
					h("div", { className: "edu-cocreate-section-body" },
						h("div", { className: "edu-cocreate-stepper" }, stepLabels.map((label, index) =>
							h("div", { key: label, className: "edu-cocreate-step" + (isSettled || activeStep > index ? " done" : "") + (!isSettled && activeStep === index ? " on" : "") },
								h("span", { className: "edu-cocreate-step-dot" }, isSettled || activeStep > index ? "✓" : String(index + 1)),
								h("b", null, label)))),
						h("div", { className: "edu-row", style: { justifyContent: "space-between" } },
							h("h3", null, section.name || "当前节"),
							h("span", { className: "edu-tag" }, CO_CREATE_SECTION_STATUS[section.status] || section.status),
							section.custom ? h("span", { className: "edu-tag" }, "自定义") : null,
							[4, 6].includes(Number(selected)) ? h("span", { className: "edu-tag" }, "必做") : null),
						section.custom && section.purpose ? h("p", { className: "edu-meta", style: { margin: "2px 0 8px" } }, "环节目的：" + section.purpose) : null,
						section.questions && section.questions.filter((question) => question.status !== "skipped").length ? h("div", null, section.questions.filter((question) => question.status !== "skipped").map((question) => h("div", { key: question.id, className: "edu-cocreate-question" },
							h("div", null, question.text),
							question.answer ? h("div", { className: "edu-cocreate-answer" }, "答：" + question.answer.text) : h("div", null,
								h("div", { className: "edu-row", style: { marginTop: "6px" } }, (question.options || []).filter((option) => !["我来说", "自己填写", "其他（自己写）"].includes(option.text)).map((option) => h("button", { key: option.id, className: "edu-btn edu-btn-sm edu-cocreate-option", onClick: () => answer(question.id, option.text) }, option.text))),
								h("div", { className: "edu-row", style: { marginTop: "6px" } },
									h("input", { className: "edu-input", style: { flex: "1 1 220px" }, placeholder: "或者写自己的判断", value: answerDrafts[question.id] || "", onChange: (event) => setAnswerDrafts({ ...answerDrafts, [question.id]: event.target.value }) }),
									h("button", { className: "edu-btn edu-btn-sm", onClick: () => answer(question.id, answerDrafts[question.id] || "") }, "提交回答")))))) : h("p", { className: "edu-meta" }, section.status === "locked" ? "这一节还没进入；先完成并进入上一节。" : "这一节没有待回答问题。"),
						h("div", { className: "edu-row", style: { marginTop: "10px", alignItems: "center" } },
							(stage === "answer" || stage === "draft" || stage === "review") && ![4, 6].includes(Number(selected)) ? h("button", { className: "edu-btn edu-btn-sm", disabled: busy, onClick: skip }, "跳过本节") : null,
							stage === "draft" ? h("button", { className: "edu-btn edu-btn-sm edu-btn-primary edu-cocreate-main-action", style: { marginLeft: "auto" }, disabled: busy, onClick: draft }, "生成初稿") : null,
							isFinalSection && (stage === "review" || stage === "done" || isSettled) ? h("button", { className: "edu-btn edu-btn-sm edu-btn-primary edu-cocreate-main-action", style: { marginLeft: "auto" }, onClick: goFinalGenerate }, "去生成教案") : null),
						section.draft && section.draft.blocks ? h("div", { style: { marginTop: "12px" } },
							h("div", { className: "edu-meta" }, "初稿 v" + section.draft.version),
							section.draft.blocks.map((block) => h("div", { key: block.id, className: "edu-cocreate-block" },
								editingBlock === block.id ? h("div", null,
									h("textarea", { className: "edu-input", style: { width: "100%", minHeight: "64px" }, value: editingText, onChange: (event) => setEditingText(event.target.value) }),
									h("div", { className: "edu-row", style: { marginTop: "6px" } },
										h("button", { className: "edu-btn edu-btn-sm edu-btn-primary", onClick: () => saveBlock(block.id) }, "保存并加锁"),
										h("button", { className: "edu-btn edu-btn-sm", onClick: () => { setEditingBlock(""); setEditingText(""); } }, "取消"))) :
									h("div", { style: { display: "flex", alignItems: "flex-start", gap: "8px" } },
										h("span", { style: { flex: "1 1 auto" } }, block.text, block.locked ? h("span", { className: "edu-tag", style: { marginLeft: "6px" } }, "已锁定") : null),
										sectionDone ? null : h("button", { className: "edu-btn edu-btn-sm", style: { flex: "0 0 auto" }, onClick: () => { setEditingBlock(block.id); setEditingText(block.text || ""); } }, "改这句")),
								h("div", { className: "edu-cocreate-evidence" }, blockEvidence(block).length ? blockEvidence(block).map((item) => h("span", { key: item.id, className: "edu-tag" }, "依据：" + (item.quote || item.type))) : h("span", { className: "edu-meta" }, "常规教法（AI 推断，可改）"))))) : null,
						section.draft && !sectionDone ? h("div", { style: { marginTop: "12px" } },
							h("div", { className: "edu-row" },
								h("input", { className: "edu-input", style: { flex: "1 1 220px" }, placeholder: "哪里不对？写一句反馈", value: feedbackText, onChange: (event) => setFeedbackText(event.target.value) }),
								h("button", { className: "edu-btn edu-btn-sm", disabled: busy, onClick: () => feedback("revise") }, "提交反馈"),
								h("button", { className: "edu-btn edu-btn-sm", disabled: busy, onClick: () => feedback("ignore") }, "忽略并记录")),
							analysis ? h("div", { className: "edu-cocreate-analysis" },
								h("p", null, analysis.understood),
								h("p", null, "我认为好的：" + (analysis.good || []).join("；")),
								h("p", null, "风险：" + (analysis.risk || []).join("；")),
								h("p", null, "可选改法：" + (analysis.options || []).map((item) => item.text + "（收益：" + item.benefit + "；代价：" + item.cost + "）").join("；"))) : null) : null,
						!isFinalSection && (stage === "review" || stage === "done") ? h("div", { className: "edu-cocreate-advance-row", style: { display: "flex", width: "100%", alignItems: "center", justifyContent: "flex-end", paddingRight: "10px", boxSizing: "border-box" } },
							h("button", { className: "edu-btn edu-btn-sm edu-btn-primary", style: { marginLeft: "auto" }, disabled: busy, onClick: advance }, "进入下一节")) : null,
						checks.length && isSettled ? h("details", { className: "edu-cocreate-checks" },
							h("summary", null, "体检 · 关键结构 " + (mandatoryChecks.length - blockingChecks.length) + "/" + mandatoryChecks.length + " · 建议 " + (optionalChecks.length - (failedChecks.length - blockingChecks.length)) + "/" + optionalChecks.length),
							h("div", { className: "edu-row", style: { justifyContent: "flex-end", marginTop: "6px" } }, h("button", { className: "edu-btn edu-btn-sm", disabled: busy, onClick: runCheck }, "再查一次")),
							checks.map((check) => h("div", { key: check.rule, className: "edu-cocreate-check " + check.status },
								h("b", null, (check.mandatory ? "必做 " : "建议 ") + check.rule + " " + check.title), h("span", null, check.status === "pass" ? "通过" : "未过"),
								check.status === "fail" ? h("small", null, check.message + "；替换：" + check.fix) : null))) : null)
				) : null,
				boardTab === "style" ? h("div", { className: "edu-card" },
					h("h3", null, "课后反思与保存模板"),
					h("p", { className: "edu-meta" }, state.status === "archived" ? "这节课已保存为模板，可重新勾选保存内容；反思和教学风格记录已保存。" : "可先写关键词或初稿，AI 润色后再保存；反思不写不能保存模板。"),
						h("textarea", { className: "edu-input", style: { width: "100%", minHeight: "90px" }, value: reflection || ((state.reflection || {}).text || ""), placeholder: "哪段真动脑？哪段讲多了？明天先改哪？先写关键词也可以", onChange: (event) => setReflection(event.target.value) }),
						h("div", { className: "edu-row", style: { marginTop: "8px" } },
							h("button", { className: "edu-btn edu-btn-sm", disabled: polishBusy, onClick: polishReflection }, polishBusy ? "润色中…" : "AI 润色"),
							h("button", { className: "edu-btn edu-btn-sm", disabled: busy, onClick: saveReflection }, "保存反思")),
						h("div", { className: "edu-meta", style: { marginTop: "12px", marginBottom: "4px" } }, "保存内容（可多选）"),
						h("div", { className: "edu-row", style: { gap: "14px" } },
							[["workflow", "工作流"], ["format", "教案格式"], ["style", "教学风格"]].map(([key, label]) =>
								h("label", { key, className: "edu-check", style: { display: "inline-flex", gap: "6px", alignItems: "center" } },
									h("input", { type: "checkbox", checked: !!archiveScopes[key], onChange: (event) => setArchiveScopes({ ...archiveScopes, [key]: event.target.checked }) }), label))),
						h("div", { className: "edu-row", style: { marginTop: "10px", justifyContent: "flex-end" } },
							h("button", { className: "edu-btn edu-btn-sm edu-btn-primary", disabled: busy || !["workflow", "format", "style"].some((key) => archiveScopes[key]) || !(state.reflection || {}).written, onClick: archive }, state.status === "archived" ? "重新保存模板" : "保存模板")),
						state.output ? h("div", { className: "edu-cocreate-download-card" },
							h("span", { className: "edu-cocreate-download-glyph" }, "DOC"),
							h("div", { className: "edu-cocreate-download-main" },
								h("b", null, "教案已生成"),
								h("span", null, state.output.filename)),
							h("a", { className: "edu-btn edu-btn-sm edu-btn-primary edu-cocreate-download-btn", href: state.output.download_url || ("/edu/api/lesson-cocreate/" + state.id + "/file"), download: true }, "下载教案")) : h("div", null,
								blockingChecks.length ? h("div", { className: "edu-cocreate-export-warning" },
									h("b", null, "这份教案的关键结构还不完整"),
									h("div", null, "缺少或未完成：" + blockingChecks.map((item) => item.title).join("、")),
									h("label", { style: { display: "flex", gap: "6px", alignItems: "center", marginTop: "8px" } },
										h("input", { type: "checkbox", checked: override, onChange: (event) => setOverride(event.target.checked) }), "我已知晓，强制导出")) : null,
								(failedChecks.length - blockingChecks.length) > 0 ? h("p", { className: "edu-meta", style: { marginTop: "8px" } }, "另有 " + (failedChecks.length - blockingChecks.length) + " 条建议未通过，不影响生成。") : null,
								h("button", { className: "edu-btn edu-btn-sm", style: { marginTop: "8px" }, disabled: busy || (blockingChecks.length > 0 && !override), onClick: generate }, blockingChecks.length ? "强制导出草稿" : "生成教案 .docx"))) : null),
				);

			const deleteModal = pendingDelete ? h("div", { className: "edu-cocreate-modal-backdrop", onClick: () => setPendingDelete(null) },
				h("div", { className: "edu-card edu-cocreate-modal", onClick: (event) => event.stopPropagation() },
					h("h3", null, "删除环节"),
					h("p", { className: "edu-meta" }, "确认删除自定义环节「" + (pendingDelete.name || "") + "」？删除后不能恢复。"),
					h("div", { className: "edu-row", style: { marginTop: "12px", justifyContent: "flex-end" } },
						h("button", { className: "edu-btn edu-btn-sm", onClick: () => setPendingDelete(null) }, "取消"),
						h("button", { className: "edu-btn edu-btn-sm edu-btn-primary", onClick: confirmDeleteSection }, "确认删除")))) : null;

			const header = h("div", { className: "edu-cocreate-head" },
				h("div", null,
					h("h1", null, state.meta.topic),
					h("div", { className: "edu-meta" }, [state.meta.grade, state.meta.subject, state.meta.duration_min + " 分钟", state.meta.course_type, "提问数量：" + (CO_CREATE_LAYER_LABEL[state.meta.layer] || "标准"), state.meta.mode === "quick" ? "快速共创" : "逐步共创"].filter(Boolean).join(" · "))),
				h("div", { className: "edu-row", style: { gap: "8px" } },
					h("span", { className: "edu-tag" }, "已完成 " + settledCount + "/" + loopSections.length + " 节"),
										h("span", { className: "edu-tag" }, CO_CREATE_LESSON_STATUS[state.status] || state.status),
					h("button", { className: "edu-btn edu-btn-sm", onClick: () => { stateRef.current = null; setState(null); refreshRecent(); } }, "返回")));

			return h("div", { className: "edu-cocreate" },
				header,
				h(ErrorLine, { error: error }),
				deleteModal,
				toastMessage ? h("div", { className: "edu-cocreate-toast", role: "status" }, toastMessage) : null,
				fireworksKey ? h("div", { key: fireworksKey, className: "edu-cocreate-fireworks", "aria-hidden": "true" },
					CO_CREATE_FIREWORK_PARTICLES.map((particle, index) => h("i", { key: index, style: { "--tx": particle.tx + "px", "--ty": particle.ty + "px", animationDelay: particle.delay + "ms" } }))) : null,
				h("div", { className: "edu-cocreate-layout" }, chat, board));
		}

		const TABS = [
			["todo", "通知中心", TodoTab],
			["cocreate", "备课共创", LessonCocreateTab],
			["homework", "作业中心", HomeworkTab],
			["student", "班级育人", StudentTab],
			["knowledge", "资料中心", KnowledgeTab],
			["meeting", "会议记录", MeetingTab],
		];
		/** 无底色 MS 字标：与 DSH 的 mark 一样跟随侧栏文字颜色。 */
		const BRAND_MARK_SRC = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAQAAAACGCAYAAAAy7FQXAABfg0lEQVR4nO09CZxV8/7nd5Z7Z6bSXlLyKHkqnkibVBQVZalmbIVQyRKi9+wzk4dni0dFE8qSmAlRwr9okq2nQggViqJ9nWbucpb/5/v9Led3zj13tmam7X453TvnnvM7v3PO77tvilIxIJmZmZqiKHzT5a1nz556dnZ2CD6V7GwVTnAch2Sz7ylIQQoOTgAELhcSh8Mh/y4gFKRaZpWCFKRgnyApYgLnLiws1M466yxHURRL0zTlqaeeajh37ty2iqa1KC4ublC8tyQtFokA91fS0tLiaWlpsdq162zfu7d4S6MWR/4yd9asX+PxOIylZGdnpw0cONDq2LFjfN+mnILDbF2CBOn5MTc3Fz5gXR5Ac82GmSkKnyvOEffhPLOzswmdNj2Efmc7+LnS8dUwRxjXKTcBAFE/Pz8fvjqDBw/uufqXX4fu3Vvcw4zH/wbiviOd7DiKQqSRAOE1TdsaCoV/aNig0Zyhgy/Jv+3u2/648MILtYKCAjjVroabTMHBCUTJziZKbq68SA8U5D7kIRkBALHduueBB45+783ZD2/fsS3LshzDURw4wWLHOHgyxXwH/nfwZzEmqAxEVVUlZBhrjzrqqLxnnvnv06eccsrezMzMUEFBQaxG7jAFByIQtj48zADWiq7rSjQaDS1YsCD9tddeC8VisXC9evUy4nGiEhJXNUsjRq0MIz1d10C6tCyVpKVpjmVZRFEMRVFcAdNSVUu1NEFMNE11NASbWJbq2LZN4Aw8jZ9jqUTTbBgPN/4j/KulaXgNS7MdDX9TlIhlEc2m11BVi9jw3WAzidN9ioJqcQLTC4U81yOaRu/D0jSiWapjWTbikqa584D70zSNqGqY/UbPxQvYsJ8fG4frq/CMSnbvjjc+qvH6e+65ZxtI9jKBTSAAYMBbvHixOXz4iDM+WbxoRnFx8THwXAhFdERq3ykytfb/BjdtO46jw8utXavW8jPOOPPGl19+8ctYLKax31PU/jAAMAQXFhaiHWnRokUmrCdQK7/66qt6b7zx1gmrV/90ckk0esL2bduO1zW9vmXbDUsiJfUU2wkRlWi2ZWvS6hLfYBxCgBmpKl1KbH0LxkTXl6qqDlGIo2r0DIcQ4FiE4FciC7RCipX/JER1VKIgphN5InBxGIj9hWwQv6nsE86FM3yoQf/U2FdxMdt7XXqQCpdFOZtfk6iaMMlxjCa2bauEENuxbRzHsW0SicbUUMj47bJLs7JGjx79CyHEKo0AwKj2sGHDen7++ZKCkkhJY1VVzYoYAZMgtA03YNuOnhYO72jT5oTbFhV+/NKAgQM0UDWysrJS0sChC5zTO4auK7F4POPxxx8/bsmS5adv376ly969e0+Lm2Yry7Lq2batWKalwOJWiaoQlaIGLGVENIYcjBkhUqFUSpEYAY7hx+IYsIvhCKKhCujPEJIIAhG0tj24Ia7hKrso76o4SfcYSRJG5Icd9CxZSWYikAoShRfgfgQdY/cIzDNgdlQSdxQgOpzA4Jm2bcFNIyWIx+JW69atxsycOeM50zRRsg+8SUDEgoIC684772xd8ObbC0uKi1uoqgoHw9UtTq32AeBalm3bmmEYyt+OOeahJUu+uOfKK680mjVrZuXm5qbsAocOgOFO++uvv0heXl48FAopDz744DEffVTYd9euXRcWF+/tZDtOI0BShtQ2UYhFVKICQjGEQWRgIisd1MUK+M5wmMDqd5FMQh42Nh1PQQSmBIAd4MBpbH/QPQjsYNcBguIavuh+lZ0ryR5cAEGOLQgU/Rk+xKGCKEhDsPuhxI0RM9/8ENvFuYzdItmBh0VU1XZskAYQ1zJqZXz8/ntzBxBCIhIBFUwaLfh8Co7jhE8+pcPESElJC8b54fcE8aiSAONoIIqZpmmv+eWXu09sd3LjKVOm3ARiC6geIBpWwXVSsH8B2dW///1v0zTNDEXRe69c+cPQl1+Z0ScaizUF8VRVNUVViakQYiOfR8wCw7IDXAtQEha5jShEGSxHFL5wZTSkXzihcHwIqqqCsQCGgGwhcVebSRHwj4vwDlMZAMfcUeEIwYoZqQGOFvgQkMygakJVDLgtKq1TJg3fHYaRqgoISS9kO6jq4DkqqBFIB+CBUEJCqRYSSg2lBUYs4LnZNo4PJMNUHDCBqDtO69DxQTBVZGZmAmX1cH/5QaLucM45/a788acfX3Icx5T8904VEAHZsotjOY4DdoVQk8ZN3vrww3lXN23adM+ZZ56ZIgIHsY7P3HNg81Gvv+763t/+8P0tu3fv7ucoDmresK5U1RWZOXfma4tJ8Qx5XC4li8PyPkmMR3E/QGz3jMO+q55hCOOwMmlhir5g0PQ8l2NLXBRkCv+zEDYFNjfk6sj6vdoxUyc898nuwx3HK+14TpbHAiqB9AStBU7ctq3QkU2O/M9bs2fdddlll6W99NJL0WRuQJwEcP+27U76fNeuXR0Y1SyPzh9kELTLeRxcE3S7UHpG+kf33XP35cOGDduSlZWlgipSjmun4AABkN4KCwud9PR0a9Som7ou/2bprVu3bD3fsZ1aqoaclK+nBASS/xYEgH3i/gC+I50rxHfGIfkhQvaXdHZ+riwBKAzJgnUAHwEJmIOjuda4Uo3ZnPAxe4R3LEogPPfGpQ/xNFTXBiJumH+l9kHKVBUlajtORjiU9s3EiU/1atWq1S7UDJLchwqiAXy5+OKsLsXFxf8ghHCjX3lA9tvKNLSsjd0jMRzHiewt2tv7oYf/8/bEiS80A+R/5JFH6si6XwoOWEBb1ieffGK+9957Lbp37znp44UL/m/blm1ZRCFpqg7qqG2jWM+QiSPOPl4XiYpkvedYnXRsohIHNy5hMOQnSTZQAYARevZzAyIBwxzdyguolzvUrSdugtlAnCRT9hxrJ39kiN22A4Z/6gN0nB1t27a9HZAfJLNkyA+g/vrrr3CAsn79ul5gNEhiEKkIJEN4z3XFiyMkrKpqbM+eom6Tn31yzgMPPHDsP//5z6LHH388A0TJfZ1MCqoe8vPz0XsD6zIcCtlZWZddcu/9OQvWb1h/QywWS7cdG7z2KtXvQaj1YorE5QXIEoJwpfmWjoSI8BPoytQ1CJySsnaVb3hhEM/hUq4dgasanMMSdhGx8d8o0wW+jf/heOibgLuBO6NkQFaREyCQuCjuBjo+bD4JgNo9qP0A5ySMpZRWeCgG2geYh1ClhMto0aLF1IkTn/p45MiRRlnGdX3ZsmWmYejK7j1FZ3CbRCXWRGmxAMlAvk6IEBLftWv3qS+/MuP9P//cckVe3qRlv//+e1hRFNBdUnCAACzQgoICiBK19uzZ0+jii4fc+913392gEIw+MVmgmI3anappYPVlp3oWoqz7S/sSEN+nw6N9gYm0YneSqcr+d/fgUrg28V6L2xhc0ZsSGle5p8bDRL06gONyO0DQPPm9gb/fVmxmzKDIn3Sy4kx3vqDGh420FcOHX//MmDFdjTlz/ixTlRbW/1atT/g6Go2cyCyFFSUCsqEwaNKkHOdZikJM27bSamVk/NWxY6es119/9VPHcRJ8lymoOWBSGCITc0sBL7T/+99nT5o589Wnd+7a2YsQEoNgL2bVdlRVQx7t18llY7Ks53Ngf3v87ZLaQL1c9G+PIQ+P8xrIOLel61j6CUR76d4IVyOY3UvMTwWgp/M4Ajn+wA3csRNlc34NjwszgOD5ng29Nyat+G0XgUCJE8Y34CdRSzp0OOnyJ5544t3BgwcDkeb2l6SAbsDHH3+8rqqqdX0T8k+yLKJQ2oSTUT+ZYGiKghGD1t7i4iZffPHZWxdddNGVs2fP/sBxHG+MZwpqDAoKCmCNWGCw7dixo67revymm245+8Xpz+dFSkpawfsCW468wOnCd3V9hgiAZAnGLiF6g05Nl5jXUIgGeqYKuqvFATLA1z37jYXfSGMHr8gEpFQpont0ZWpTc2kF30n/cMNpJU+BexyP8KOBTHReYna+ycjnkbIRn8dHMOkEJCJAcst27NCRTRvPePTRR+etXbtWmzVrFo/eLRXwiFtvvbXZnLnzvolEIk2SSADJCEBFjTllEQl+nShEM4XD4b0dTzv9+tmz38yPx+MpSWD/gmoYhn3VVddcseSr/00w4/EGuq6DiQ/UtyAxGD7cSByX88sWfHzfKCywqD9xMc6RKdJxsZiOSRHFG8Lrc+3xr/xf9Kl7f1PY6FTXpuI9kBWmhiTqCmh78O+TpAHf/Yq/PXNJHADjEfhgcmShGNRnEGceAYiTgCxdzbItNRwKrxg79paspk2b/tauXTsItS5XYB0+2JKSEjc6wp1sZa2BpVn+/fEAQecChEGMjMZi9ZYu/eqlfv3Ou9rQdQuMGpWcUwoqCUuXLjXguaelpdnnD7xo7JdLvnzetqwmEMfPjMZBVnRmKWcGM9ewxt8x36iJkFrcPRF5XGrAUFhuLGNj43dqKBMmPPcKiMJUU2eeB478fI2JX1SmpzDk99y4GyYspkR3ew15ZTw+17gozJO+jRojQaXBv5Tg/zCyHzfHsbghEFwsjmNbuqbv6tChQ+4555zzc0FBQYXya5AA6LqeREAJBL/bTwlKAAr4vTSvgPw7B10lqhWNxdRvV6yY2v3MnuNefvllUANSBUZqDshnn32mTpkyRT377HMfXPXzT485jg3aMXB+eFfcFec5R+L4CZZ32cou/P5ytF/AHAL2JDIYbqCTLfx+ju+3FZQO5UUi2XuQaNgQBwU8Ae+T4ARB2DykeVBuTmV/QHwToxpVVY3HTaNx4ybTH3ggZza8k9zcXOD+FSMAlYDSCAB/Kfvi7xUEBDiDZVnK6jVrHm1/8ikP6LqOBkHmhkpBNQF3840ZM0br33/AE2vX/XY3xIgAK7MtjDlFe2B5xmJc27sB1+ecXDouAQE4esv/JQGPl8w/gsxguNRAPJKJj66Uj1IEIKz3quUYScpHcAJuU543DaCDgAKIg1CIUadO7RVXX33dk3l5eZXCB3yB9erVg3xDebp+5PXrNMnEfPlW/WK/fyvtsXCfMNwU6JgahDdu2rjx3g4dTnsSjDP16/eBIKYUEagGgOeamZkJYnjtvn3Pe3LturU3QqyGqqrwHgzuGpekMdl/7gTxOHmFMLEcouNBpOWbBX9zdYCrBMnwPYEmJK5Yj6rJgnswq9B/jkoJEtA26v53v6HDn8USAH8uF0MT0QNuBIFQAZJgjVCJeMAQZEYyoZ+GG9NgPzoVSCPEDzXSrl37B3r3PmNdJBLhWZcVAvQCmCa4bxNARtKK2AMqazsodUwgArZtR/7auPHWzp271Vuy5PMbCBlVwlOYq+GahysQiMZ84YX8Rmed1fu/f/218RKikqjjOCHQywGJuFEqKM01CRM4YCAJtyY1dX3ZE8IhMOpV+BnYnzTVGQkFjAH2lwaNG0576KEH3t22bbNxyy23RCstAYAhMeDyZensNQVCYoCoQUgo+fOvP6/ucGrH15YsWdIQRKGUcbBqAJ4jLK7vv//+yAEDzp7218aNl0OFHkM3wnL4rSyq+w1/gRv9j4u3rt874MiqBiRaXpUCLf3yptQgsMg9zyb/HiBFcXckSgjwDmzHVsOh0M/9+w54BJhfnz59Kv3gUAKIx+NB4n51In5F7QPCDcnUgdjmLVsuuu66kfXfnvH25RddftGfvIxZ9U35kAdt2rRp8WeemXLi1ddc90LRnqIuum5ECVHCrHQOiNCykYsH5QQt4GTXCNaXg4HzwEqvQzmhX3AyLKDB56pUK/B8/ooAt13yVF/P/TsKRB2hunTCCSc8MmLElb/89ttPodzc3EoX1FGFCuD1A+wLVQzS94OgNDtCkPQhxiOE6FAgbtv27T3vfOCet6+77qZjq6hoyWEHwIGwj4OiWA899FD7F17Iy9+ze09XVcWcdShmB24nns0n53B43mtZkgA7hht3eRqMZ/PNi+fBB7rj6JdySfPUig72BjkBh17RAWxKukYDr5pwQe51EH/ze0QXKE1ACjxbuBO9uQLcaCrvB4NfHIz+EHfRsEHD9yZMePz1iy66KJSTk7NPAXJIALZu3auBe8f3m+zKqwhBKA2JSzsm2eZZeLKBkCYR7en08cL/W3DFFVefyoKYUkSgApCVlWV8/vln5l133XXGa6+9Mbu4pLi9Yeiw2OD5ou2FQK1JKR1Gg4IerpmLlt5y0R0WsZ2weZFANhomuO6of5sV1kJcZdQAEmhoIo4SRAQ4srD6fxQ5pUQgRlC4m9pmlYgC7UdQuASK2CHxQyslZjWKzVEciL6zpTnwbEMwcEIUHhAdzIvAzUFC6t04U5P+w7IePAQRKwvh07EUxSkBFTg9Le2vs88+5z5CSEnbtm0r5PILAnw6w4aNbPnZ5wu/jkajDeRILZ9Lz2eWcM/fDyDPA8JU9VAotOGsXj0unzZt2iep/IFyPEAaBw9g33HHHb3nz//45bgZP0pV1WIoJklUNV0+nCM/00ldH1ViPH9yMV/k0Ej5NJ6fefggIgCv8ccDcKAQpshJCGJOzHPgsIQhsG1hLpI/T0D4+YhIz0+QKhIsm75AJeppZGkLrpdBtm+4z4YXLwy8YTe0VxxCZ8iCiDHVz3IUJ6TrhvmPk0+6+bHHHnmOVQLeZ/sFcn3DQC9AVRhDasKg4o8mhFUZj8VizRcWLp41bNiw/oZhWFdddVVaDczloIT87/NBdEyH6L6rr7764o8+KpwRjUWP1DWMsQgrhPBSccIgVQrHFZs4xjVuCWxicXd044X//OC6CbmKYUJ5K5TsiGJi0VDL4glK4ArTiEJ0vmHOiINuY8gp0R3bIaDexs04fpqWSeB8C3i3ZTuWKcp/Qzgtbo7tqLDZjqPZtqPBp4VVwC3dtmwdCtvatg3X0hVH0RRHUdmmSb9pUNoLPpEZOQoQJM2zKZjkprI8B/EJlX3ByOfY9HdFAfmLhELh8NYT2hw/+uGHH8wbNGgQxmhUxVrAFw1hXTWEvFUFcjyCwxaDGY1GGi/+9PM3BvQfMPLVV199Xa5Iu5/neyAByWqfZUJcxZo1v976v6+W/9tx7HRd16OWbUFSDyKW/5lxLooltVn1HW6l5sf4LNpivy+oJSlDlEx+IDI7MB/wQrCwY7hWxNCNYocoUSwiKtsN2MiYJkgD2wm4y7kpDcLnafIQnS/8TbBiMF6XlwoUN+BQu4f3wVHCSNw6fijMoExBL0XPp8RNcHaujXgsmqDgMHGIJ07xa+Anxkmg5EFKatfK+OL000+bePvtY7/asOEPLN6rVBEgAahTpw48jKoqyFkRK29lwe9rhgeCPupoNJqx7Ntvpnfr1r32559/+jxQd8meUVWSzkEJPI8+FArZF1+cNW71mp8fZAUmgbsC8ot16ua9ezg+/WSLn8Wou8SBJaAEMHePFC4jBk8hZtfGHhI0EEex0tPSV4TSwp/XrXPEt3Xr1lsbDmubmzRpsqdZs2YRVa1lp6dnAHGwMxRFKVaKYWiIFVGViKLEtTg02iDxuEYyMjB2wQqHw05xMW/KEXLgLID64fp4P+wnhHDYctLS0jxrZfv2iLgLTYt6bjIa5X9nKHAd+DsDJuYDfv1YLEa8Y8B5MKcSJRrVCHxPT09XmjdvGeva9aQtM2a8AnUX98nin5QAQByAL4MpiJIn0//LChiSuXVVgGxY5Nxd5AdAeqplWaF1v/8+tUePXo2/+OKzhyORCIEqNj/88IOTm1stvdcOBuAqtXbRoCE5q1f/fC8jnICB2LiFEVFFJgIsRZdye474MlBjuuciHv+bi/AejioMZ/QEqu3aDqQb721Qv8EHrVq1emXs2FsWtW7deieI7Yc5EPinqpEfQOh6+wGqmjBwwLxuoAKr16x56PTTO9f95JNCiGM/bFWB7OxsHZJEHMdJu3jwkEfXrF49GsI/NFXTWb0+sNILyzyHBGt7gBnLz+1liaBUcBQTY1xpZpGuqfreho0avNOpU+fnHn74gcXvvz9XGXB6/1pDhw5NKy4uRldX27ZtxQxycnIq9C5zcnJIRc+pToD5JNnv8N/4fH21BqoUcOTbb7+9yex35qyIRCJNmRgnqyyy2JyMw5f2xpOdG3RDFSUGpT4UWoZaM446qtmkL7/47FbZD60cJiI/LKbx48eDmad+v/7nP7Jhw4YRgHyqpoK4jHH4YC2XwnqFni6DMAb6rPdS+V53f0BuaULcALgLVWJZphVKy0hbfvppne6bPPnpedEoRrQSKFY7fPhwvaioyMzKyjrsRYDqApQAsLjAgQFVKhXQ/AErvn79+hs7dDgt3XGc0VC+6nDJH+jVq5cGzVZ27XIa9ux59vNbt229CCzq4OOndl+he5MEfJbK3fmy9DzvJqiCTZIqt55DIOHFiduhho0avXTbrXfedd55vf7q0aOH3qtXLxsKWYKhK1UevoYIALhMlAMDqkIqoAPRngMA4JaJbd227ZqTTu5Qa9WqVSPbtGmzuzoMKgcSQHQflOuePj2/ef/+PaZu376tvxEKxRzbMSBvnEWb6VJbLW9arLfxBsr1SerLi6CVJMBr1qFkCYKHaZmGpmnFxx7X+sHXX3/1ESBKrLcA2KIOC+nsQAGwuColJYF53X6LeXnE/LKOKwuSnVueReHlTFKuOtSsA5/yjp07LhmSmdXoiy++uKJLly5bVq5cGcrPz48fgotOW7ToE3Pq1JdaT352wsy9RcUdNV2PmKZpcEOfXKGHhZrSlFM3eIXrn25rLQiw4S2q2DuRC+cFqQ9M1McMQtYWzgiFjG2nndZx7DPPPPUKl0B4x+AU1CywQCCDxkvXLJQnZLgqAVqxRrdu3dZ75Mjr5z7xxMTWb7/9dmzs2LGHTMAQINlpp50GGX3WpEkTT546dfLbRUV7OzqKAwbAMPSTk3333BJfHVPh49qKTaBmnQaXVohuhEPrup7e+bLnn5/yclZWOyBIB1sMyiEFGDLZvHl9S6qbVpn4/6oC2ehY0euX5xxAjvj2HTs6Tpk6+Z1x48a1feaZZ0oyMzNDB3sTEmbwq/Xdd9/Fs7OzT3/xxZde27V7d3sw+EHoum3bUd5mW3S/oRV5ynpmrmGQn5OkcJ2c2IJzooH8cJ5pWqYWDodWntP3nMwnn5kwPxKJ6AUFKw9ZFexgAZUHRdRgXnR5xfkgiaA83KI0QgBjQsCLubeo6IT8gllzb755bCeQBDp2HHVQJxFBye6HH36o6Jprrun7RsGst3fv2d1OVVVAeij4WCXvtwxVyX1nRIFQVxppTyD61grXrlX7s+uGXXPhA9nZX40YMRJawh3yRtiDhgBAPYAAL29ViuQ8+wpCOjHiS0LUIISV1QL5GH8AEAeuwgTtDzJaYSZhSUnk2LnvvfvOlVdec+7XXz8fB/H5YOtJyMV+4PyXXjF0yCeffDYjFo030w0DmnUYtNwVMVRVgxZs2AbOw9XlDjSl3DnX63mranQUQHl+urHWdLRFPXMvYmYeRBg2bNBwzh133H3JVSOvWgNrbsqUKfayZcsOaoJ7SBGAPXto5qG036+XByGR7LIrTYcH6zEuCE3T9jRp3GQpy9ZyUyUlAhFwDf+1FN+xQSnDQef77wEQwiouLm5SuGjh6xdccPGgFd+uiLdr186AhoqeiRygRAHmCem83377bTxr8KWjl/5v6XTLshrqOuSiWODZgefMk3mQmEp1aClWS7UyWCMOukkgkJ712ePRfm7oEE3D5V5D1vodAn2M5kc1e3n+/A8uGTiwz4b7778f3a8gFXTs2DHV6OUAAFzotWs7oAlW2yJnFnmM0Bs+/Mqbj2rWfApzz8mFJioiopZnrkGEyU8QYE5mJBKp882337zS/7wLRqxZsyaWm5vrOe9A8hIAMkJY85QpU4yVK1fqc+fMiQ3KvOSGpSu+fso0zXRN16DHnK5pUDMFkl1YY8lSAMJ9K22B57krkJGHJQMw/VYnihI+pmXLiXPmvAuxFxEgVmU1qkzBfiIARUVFPJFJSWKEK+/qSCoFMO6jz5s3b8d33319fYvmLSYrCrYHN3kyTwXHlZN7StP5k2389xCtrx7P+Obb5ZPPPLPXzeFw2MrMzDTy8/OhIs4BB40bNyYLFiyw586dGzu7d99/fb9ixVOOZRm6pkEhC9uyLagcQxNz5Lz0ZFDWz2URQAwpQCnAAlkPsvdatmz5wKxZ+RB9WZydnQ316lPIfwBCTQUAIbelakC6GolElC+++PSmTl26bdy0ceN40zTNoGqpNQjALS3TNK3Va1Y/fcYZPZvk5+fnjBkzRk8S/LLfgCEzuPXS+/Y978E1v6y+FVJXNdpKi0fso3te8uyUi4BLgT8VmQ9tT60ocdD0VE13Tvz7Cf/Kz3/96TFjxkARV6xhX/E7TUGNSgBSrcTqAM6tIfEQdXWQBr79etkDx7dufYuuG7CIYH9QzLc/0zCZaF9R8J+P9dtpEtGqe3v27P3Y008/zUsuiWNB/Fb2Y1IPQ+56Z/c5Z/If6/+4TVVVE3LTqY6OIjhk9qFUgw03Nagp4UnRLe1ZlWU3ocewvYDctm2bKnB+Bxq76ntP7dDh+tdee/XpkpIS7cwzzwTpjvhtKik4cABfTCwGBmOhKJZmbedQmm6dDHgpKSw2kZmZacdiMfWTTwqfPuUf/xih63oJ8xDIdQnkhKSgzSljk9uUJfuN3w88C6gmA9lp1m9rf72te/eeE2FhQ2IKIN/+NAZCye6cnBxr586dDXqd3Xv6H7//MQwCmyCcF3IeIL4/wWdPrf7MbCeqV/Hik7RuXqKiFxicJZX2pgX6oDkQFMJQVWjrrqWlp2/o1bP70Lwpk1+Kx+Po6YEkHuD+KfH/wAXeF0BXaImi0iCZS61SkgNL7bQvv/zytA8/nDetS+fTh6Wnp++B1FDJJrAvUkmQdyBIevATCFooz7bj6/74/fouXc6Ykp+fb+Tm5mLNBJ6ZxjwZNUUQtLy8vPicOXOO7tvv/Pw/N/x5ISHYrAOSndwikjUBVN/Hwjss6Cdcq3bGmvP6nZ/5+OOPv9/h1FONfVkXKdgPBIBVKSlrMQdxXb6/LG6rcKRhbb6VlStX4vVuvvlm684776xdUFDwVs8evbIyMjL+gq4nUGTFd+1kcyrr92TuzSBiINyMWBbLcawNf2645vTTO7+8fv36BpC6zpuQlFr8sgrhiSeeSIcah+PHjz8+J2f8Wzt37uht6Ial63o6aC3cHSfPSUTisfLXAbX7vPMW5bK8BM3TwILG9dHOu7SwSImFLdzTlvQ997xBd989bgm8t2XLlqXcewcRVEQ3S0bVKxLLLTqh8OIOc+bMsXr16hUZPHhw6KWXX/i/vuf2GZCRUes323GgG82+lCkLQnz/74GEgFedZT3iSjZt3px53nkDX583b97RL7zwPCzwSvVhqwRod9xxR8m4ceM6znrz7Xd37d5zmqqSKPaGZJiPRKAUKKNRR0UAnxGQAWjRZlt2Wt0j6n5+9ajrLr/zztu/Y88klbd/kAFrDx6rjMgm2wwqDaAfnnXWWSZk5Q26eFBo8uTJy6+4fNiAWhkZK23bBiIQDxLTKzC/8h4nPllRTF6SGlyV0a3btvYZN+7OmTNnvt4S5tM2M7PaXISMSKIqNGbMmF6zZ787q6S45O+qSuLxuEkDq1joFmu15Xkevnr7Hi2fB+8kvzgjhr6nx/rSg7EPinikN2na+IO77vrnVdcNHfprdnZ2WsrSf3ACLoTrr7++yfwFH38TiUSaSc01gqL9FH8gTZIwXj9Y4JXSNGId37pV548++ujr5EU5MjVNe8uaMGFyq2ef/e/MPUVFp4M6wFJ6OfDrorEpScQi54xB8QxlxTgkxEFA6DAQpHp16y2/7LKsK+6///6fBg0aFCooKKiOhBY9FDLM4cNHnLf408XTIiUlDXTDAAOcDgk9PKRXQu4ENUDeJ25CauXlSdkNoAcQSggyP1QLYsFEkDAG9enDzY5sNnPu3HduIITsrAJbTQr2I6gV0KdrCAosQKzbbhv9y/33P3RRg4YNPoZUVl5Qoibm5yuQgUZEbItNSHz7ju2nvvrqzDm33XRbV4b8Ve0WhHYW5uWXXzFo0SeLXotEIoD8YIDEnG0flMf7Uh4I9qKgk4DF9yoQVOCEj2n5t4lz575zfUFBQXTevHnhKrh2CvY3AahTpw6EbsqisD+ApErE/fICINZ9990XuuyyCzdOnvjMkMaNGn8AXNFRoOBzYN2CIEklGSS7Nz/gWJyjgmsQrO66rltFe4tav/v+vDmDBmX1ATdY27ZtQ1Uh9mdmZ4fA4Hf++RcO//zL/02PRqNH6Dp4+UgYK/iotMc964AjnoO/W29lru3rVgsSj85cjBB0FLMd22zdqtX4t97KvyMvL8/cu3ev079//1Q67yFSEKQGO6SXD6Dp4fTp00Pdu3ff+cEH7w1p1LDRK4rjQF2/6o4q8xMTjhCsKxVK0fGSSHHDr79dXjDkkssH/vTTT7zOYGUBJfP8nByzZ8+z7/5h5Q9TLdOsres6GEGhkwx63mkF7+p/U8x7gJ4BM27C9eNt2504ds6cd7JHjepo169f3xw+fHjkQIqQTME+hwIfWBSALa7I2rVroaT1XsdxrunYqYuyedOmYeCjZ7qs6AdQkaFLk2SCCl8CAEdkWa4YDwDpA2bcrLf0q//NGDw4a9Q777w1MxaLQbBQuera8RDjzEyILCyACEOlX78BuWvXrb2HNbjkiVKi665Prxc6fwXvP8mNi3nBh604xLJty9A0teikk04eM3Pmq9MhcGvKlKWVbUgpiGlmZibuKCgoKI/9CKdV9vCZhA0roKCgoKyTnCTXr/D9ZWZmlnsdyvednZ0NhnD5eshkCgoKINOz2r0qOOlbb7272dz33vy6pKQEyoL7E3PkaDx5HzcClgdAfFahi8vxrY/rVLoRMPk8QQTv2fOsZ35bu/Z6x3EgeiHNZ+zzG/f8yF4u74FUItuzP2BhoFoQCoXISe3bj/ngg3kTI5GI3Iko+UUcB4KKVKh86zhORu/e5zz++x9/jAZxGwKzsEYfm7Hb9JLOX6Udb+nPLjL6DYOBxr0gIyCuOBgT4sHhIiogv60ZRmh99zO63DRp0qR3Tj75ZGPZsmVmJZCDh37DfcrzSMhSpIVKvQ4IltNUJgTda1XFR6kqgZ69VTQWfa08RiMAIHQab6YmIihRAiCkRIVmqsqBC860adPScnJyYosWLbyxe4+zd/++7rd/QiC6bAmXvAJJxymDCCRD/kBgcQLQBsr65ttvJ/Tpc27DBQv+LxeSncpKf5WRv1v3HlM2/vXXUFVVS2hUJvW3w3w0ookinBJuVG1sPVVt6C2pWMRDC4XCq/v17Tf80Ucf+uyhhx6qBfEIFeH8Cxcu1M866yxsv207duiFF15tveKH5a12bd/VxHFssGmEHUvRILSIEzaio/+VtibCHn62ouqqTaBXJ1Qig2Ns9ILSNkb4niAEGsUpR1WJrUK/TohYFp17OZ+hnxjcITwimgN0lfpGMZ3RIY5JTBNMLZoBKfIQDqbqOlzQRhMJcRyNECHlWZaF71gjumWDhwavQok31FqFVmW0UbEq7ESGYUAVroimkW26Ht7ZokWzP4855sQNvXp12gq5HZJEgMSgOgkBPtTRo0cf/X/zFyyPRKKNmAQgu/eCJAA+oYpKANaJf2/T5cMPP1yuQIJIBW6MN7koLCxUCwsLnb59+2f/9PPP95mmCb3s/ZmN/I3LEkAyScaNd/fWvvcEBgVF0PEW28ChbdsyCVGNY1q2fGrRooV35eXlWc2aNTMuuOACueUcQmZmJjZ4XLJkyZE3j7l12tatW/tpmgYGTjDGYHQfNoekJbuRyPBLsjnKzx1/w0R8H5RXAkBuTPMII5ZtpdWqVeu7rMxLr7zjjlu+ufbaa40pU6ZUSOyHvImcnBz8fvPNt/X97bdfh+3es7uLZVlNbMtOx6lKb0ZMnbYL9ACvYOy9CXfevBMZy3hw99O2Q4HjifMV+sXz6NhvGqZWiAfEpksnLFqO8yQruZqy9NwT9mHfUrq0qFFXhVpKcU3TtxJCtqSlpf1Wp84RXzc4ov7/zj3vwqWdOrXdYpoYC0emTJmi169fH/MrlCqEA6UfQJnAETA/Px8IgfHJooX3dz+z5/ZVq1dPACrMrOJVnnWWzCbAfsNPKoioYCyz1q5bd2v3M3vW+3TxotE5OTmRAFUHkT8v7+VjR426YcbuPbu7GoYeB/6nQCtputScgC5blbbylwG8tx+0U0urVbv2ojEjb7j2sqsv+wViMiAHIS8vryLjqf/+9wNmq1at2r+eX3DPjh07z7dMsxbYTzCFgEoYwK1B3JCnQQWfxFZjCZ4dmsbkqjvIvFkKtGgyCu22HSxSJL8/kCsIdENTkfUrNIU6oCAsS0yj1yNwIE+vBoqsQrtyVJl4k1N2HMvKTIxBcaVKUOfYbdAUPM00zWaqqjYrKio6edeuXRdu1P/cu2bt6jUjR96w8G9/O+bDceNGLAuFGm6JxzHKmld5qpJ1UF6E8RgplP0IWVlZkF0WiUSj+iefFD7Vvl37awzDKMausDR0WMTzl6L/J9yDj/MHSQV8DLcQltRQlUkDwIjN9evXX92pU9fpN998c234gecPZF91FUTMWbfcMu6ESZOffGfX7p1diEKi0Fce+83Ta9lYqZdG33sWIbueSG6SynvRv301epMArjppAxcnFBBRGzdpMvuB8Y9eQpEfUngr3IYapBX7zjvv6zVt2ktzdmzfcaniOBmaqjmGbkC3XpACiaqxJEXP88YZq4riwA/IL1lXbXmurt4MR7LXiK5LyIiEsudUFsAOwyyqkUr8lLKAOI4XdyiSaqzlt6YQ7JGBrdGlCla4YQIUKAMEjoMELNtwLHxnQPR5whk9B+IlaKYkXo+9HukYB6/FEBmOsVQVu1VBSm4c3MyEqLXipvmPvXuLbv1h5Q+zrh99V8E999x/46pVqxqzPJUq8wah4SgjIwPkorLE8aoKOtlX4Nc3TzrpJOPDD+dN73pG1yvS09N3siQiWRKQQ4cTCECA/5zp2u4+nrtAAkAaA8fnIbyA5Fu2bL7kvAEDpymKUhdEaIgVeOCVVyL33nvv6QsLF7yze/eek1RVg7p5oBvyhQ6RdqA38+R+pp+6SJ5kKjw3gC5/vgUAvSGGWrRhD9TzDDVv0XzqgvkfXNmnT9dNtO5AxfRO6OwDRt7x4x/q9emni18sKYn8jal+yBEZcNIpkItvUuqydz+SCyxugJtGNPwGfQY06DYAoGpwjCDMUkMSoSbAswRCxH6kMoSK/9GRqXTCQRhg4VgsrEpUG0uic2bgcn35/SCxgWtJBW7Eo/cwDfoVCYvjKMgAINiLhaFjygXGfBA1LVJScuavv/365H//O3HWIw89fonjOLXgGFAllX0EJMO6DjE2B1+vPMg8w3Dc11+f071H98z0tLSNjCLbUjhzjYD00mEDy11s08ZNF3c8vfPr8+fPb7Zq1SpoQtL17XfmvLV3794TIMCG5fFzFx/z8dFUWwj6qUgSjyjombzIKgCyStA94bo0p0DRjzm65aT35rx7c1ZWVjHUGhw4cGCFuAu0Wfvss8/MZ599vsvHH3/0QjQWPVY3dEhXlgkWdgiSiGv5E5W4jCARN76f9TbgF/ESFukMQTyhSApFZIUhNh/bQ/jZmID8eDENDIZU/OdeGbe4qv8h0+xJD6NI8s6CeAq/YxqBStMvQTIgxcXF3X9e8/Pz48bd+eqs12ed8fbbb6OEti8FV/CKt912W/N357y3NBKJHJnECCiO9e0LirdPGF8yApqt/96m68dgBEQRs2qsm8B9oLXUyJE3dP7o4/lvlJREjgE/vRSmG+QqFMa1hM61AS+tQhl1TDEkCok7imM0qN/gk27duj3/0ccLQHc5VtM0SHXGNl2cd8OLZoY/j1Thm2NSgx9wxLKmxXV9WMSWbQGCqsf+7bjHZs+elYNVfCsY1w/n5+Xladdff318et70E59/ZXp+NFLSXtU0eN+c69F0Aj6uW3yWc2yuPgUSPIEY/LnQCsREQn76h3SqRFATVT0mGXCJAUCMIYHreZGMprwgste4J67BYjfwK/9NQm6qTrn2Ab5M3JLrdA14xuXiPiutBkwDuLWma+pvxxx33CN3/2vcCwpRrIL8ysUNVIRyJBhjyoAaUxcA+YEITH3+2SX9+p47sHbt2j+Cnra/0lPB9UW9QQqU57J37NzR4//m/9/L0UispaKQKO/JKPfhYxych/sm5S5VAA7k8SsO0U5o0+au2bNn3cd89BVOcQZL/6hRo+KFhYVHT5vx0ouRSASQPwpyBSOAGjQMgDBqcRLY0+jGSQG/d7+KiTYcbi1n3FpwaLDSo/hORXfBzWmtEvGfkDPEb66YrzC8FsjvUQd5nQVKeBLMKn610W9vCmLrfuBSiPtoPF2Y6cMBS6aiQOCbwlQERyUkaprWMb+uXvPfceP+NemnH39qxpC/wgvGvbqDukdVgjCQcc5SXXVrgINAW+mbbrwp/Oyzz3437NrhA+vVr/8VJPCwdGL5BXFC5j5kNwa+SkFKJoJ4eijioWiaaqDOSkEgOlvo3DiG0yp1bM/yDpy6P7oM1QOo20kI2XPyye3HvPPO2xPGjBkDbdGUioiSUBcR/Pzt2rUjv+/8vUFOzvipu/fs6QK1E1Bapnq1CvUIUVxmbn5ujOMISRc76zXg2jDweTCtnxpFgzMfXVtG6d4N/ixww3t1pJoPiqTTk1LanFOJQ37ezJ8n9UVzDYJ8LJKgFnAXIL1RoQoJdcQHTH1BoyZdH3iiATkjUPtx167dI194YfrUxR8tbsftAhVZy3jgddfd3GJh4YffQuZZKSpAkBhdmlogA2bywdhtji8rHXifAQiZtWDBgqZ33PGvmVu2bjmLUVCuB4r74IjDOtfaSToLe+61vO4XP/FnYrBsOEw4hxEE//hCDRAcEWxjrL6ffJDvJNrS28auPegPsx1bS09L39a5c+db8vKenRGNRvFZKRWEpUuXGrffPscpLMwx+vUbkLd9+7ahRCUxx7Yhjgms3MLwhghGuaz3+bn9RfxzloHfrzCcccIhnrEUFekZRzL+MiR3Db+JBAfAr6JwFUABvwDrneDxysif8n6usoh9ksuSITG9ABXr+bsMvAf2HP2qNpcSoX5l3DQtpW7dusvPP7/vDb179/6moKBAlK4rC2q0WmsNdX/GegZ9+vTZNGXK5MymTZvOYfo2R3B5cVBDj6rKEYVlgr/E1r5k4lUXUAefY8O6VTUN/OJaWjh9fffuXS97+ukn3xg/fnyd77//vsJSH0gJCxcuDBUW5jhDsi59ZPuObUM1XYtjujQ695VqA8kKX57njeRF4toUXM8AwZ/5qmQ9kZiBlL9jrKoM/0lRogneI9/796wlGfkrYkwW12fzYZvwhzAmBbPWoBPUnj27O8+ZM2/q+++//w9A/vJKcywQqMTjc04CZd0EKfvcGkMQaOyhde7ceZvjOJd27Hj6U1u2bhsBJawlKUDm7P55JRikkhgMg+wiTtIxKDcMNDKWBRLnFPX7ShsGm7Ep6FdGv3Wd2rW/79+n7/B7c+9dOmHCBBATiyoY3aeCyP/II4+oK1f+sHfJkq/uWrduHRQFsWwLC7nS0tKOg5WVcQ5sjl4uzwsMiO5i7hzcwxLeB/0HYgS8kg97NoHnoLggDhEGRH4twj0IrM6hh6v78cEXfZkMUC3h58r9FIWtQ7pL7jXiz4mrhNI9eZ+Kex7mbMB1mF0jrOu6XVJScur8+R89uuyzZdeddsZp68rTjanGIgGhgrT3JWVDukO1XQ+i7eABQGeatLTwyE6duhb9tnbtbUAEJB2OTa3qQCIU8jVqHFgAixKPxYw6dY9YcuU1w68efe21P3EVybfAynwGsJDA0PrtN9/Erxg6dMTKlT/nCAs1xMATWM2JUXv7G0S4L22SAsSTWugl87vKwo1lKzxo5ByhmexQ3gvy6yk+O1PyU1yJIki1CKT0+OxpCDLGC0B0JaiZJSWRPm+8M+uR33///YaWLVtuL+v9inoAFZDdKhoQJDDBW766+pBfXCE31wYiEIlE9SVLvhh7TMuW2ZDWC0Y5Lq6xJqW4kFGuYjpakk32a/PjPCIgE9E8Bwm9lT1ifxlv2TcuSRUJyIScxG3dSXkA+w/0fBD7WTgqHGERh6QdcUTdj2+5edzg668Z/tOZZ57JS65XGECiWrx4sXn18BEDfl61+jEWzUYj7vF/Ah4PrF7iNVB6F7hkAPFyf1dcFs8MxWHqp6easvQe5Ocvr0nG5VFHBqSXRHo8T/IGOOI8AgITlFsQrwdYK9ez3bG9Rle8B/YuvR4AtCnz7CpXZZBFeyQ4rvtTvHtp/QjDMB8nyZoBNwuMg/8YumHv2rVr8IvPT/8XM4KX2swmqCRYdQCnQo5pmjWqJzMRyIpGo2TJki/Gtz7++H/qus7rC1ri4bJimKVY1YX/WuwIIBI0uIzGlnmcUaU83oraDxjSi5BeZq5GX7FpmVi401EcvWHDhu9PmPDY1VlZAzdACCy4SwOHKxswc/HaUaP6rPhuxQuxmFmHdXzmxjkh2jLEDX6G3JXOnkjgo3DJAG1aynR2ocuzWMGgaGdAPGatZyF+LtFwXwVDHD6Aw1QVpqtz2uwbXG6ckxQ4VZK8B4KpcB1efi4yt5cImpfDBNsH+Ngo6bHwZciwhIhCyDTUNm3ZfM3kyVMGwvE7duxIqr4cLi2b8I3cdNNN6V98tvixtie2HQMx17ZjG8KgwpXLavBVgmgs6ZQVkCdLBVdGdKVEiH83QSdvdmSz12fNemNovXr1NkN0XxV4XEhINdIcxw6BEZrdB1r8E5gHaxrC/ggwcZeteGDjFUzoCcoRDJ6fwFo0tlCkDjoqAZSKGep8HFgwDraWUHKABqlyvBY7jnuixD4f4svH+zdZ0pE9VtxVSsUJnkimKA1WrVp9//z580+AWI1kDD6IAJT1IJwKqgXU0MFrTGLo+34BZ8KECZFIJKJ+8MF7z5z49xOHp6ellzDfLS89DlAp5CwvF5dephAL+fyUfQCsWQh5BCoJN2vW7LF58+ZcVa9eve1t2rSJjRw50oQCnvn5+emVHT47O1ubOvW5ub16njXI0I0NLJEG7SkeTuaG1IrmpLZN4yy4GsSPtxU3444OIFn3WWCQ7Iv3B+yw3a5XgMX187l4hw5OkiKJ761M9dbvlpU5OOf24nn4vAaYk6Bp2EE5QJ0R5wlJJPm6ksUMlihlQ7wJJHZZkHRlWeY/Fi5cDMVzQtDe7nCWABC43g/txxYs+PDVTqd3GhoOh3eyRIxYJZCwdHuIrLGLuoKiZLccSVah2wgo4kk7BdiK0+q443I//HDe3dwVxMX0oqIiEP8rXcQzNzfXfPjhh9MnTHhkYc8zumeFQqE1rI2bKMsuidW8gxC40RxVo8U6PDfhqkWBz5D3ISyvzcm1OLjuP3adakmhVqiXQbjqJITmhJ3r8H7uLmw7XGPwGwArAqD/w0YJABJlCOyCfTjujh3br3zhhennzZr1ZmCkID6leByTgaxyuvOSub1KBX7Hus6pPngB9htgJuHMma++1a1r50Hp6el/QXkxVgHX04REMv55FpP00jxCHAvdhHxxOo5k92I6u6vA8UAVF4J8y3i4T3UAqzt8wlxgzqqqac7fTzjxn/Pmzc2F86DuHtg/oIAK/A0EYR+LSZCxY8dGTzmlg/HYk499fsHA869IT8/4CYzPQDwx/JlycB4+K+ZNDXlsgbMoPGZoQ8OVT+el9wp6PqjNUqQOU6/9xjV+HtftmbGRKe5eTpr03vzAzuXXQki4Ls8iSHRDilwA/ikZAAPnH6AClHZsIOi6rsKGGZIa5obA2mjwy+o1I2zbSi+lOSj0m6jWHu6yz/2AySQExHnllVcKL8kaMqRWRq2fmNUUHhocwl96EmsVLjbX1u3Klx6uz5dKKc8jwbjou474yj9ZDj+6fyAnXdO0Pe3btb0+P3/GUwMHDgQdSyA7dF3apwclzRl0TfbctHvvvfd/gwdeeGV6RvpPlmWFgPDZlg3d1XnSCyWiyJjo8wy8S/YEGAqIe/YvbulMNpj3P0/YrjgqMF6gVCA+kd3d7TlZpCQHnMevyxlEUEwJ/0zK+cuaq//5cNUH1q7k+QCCYBcV7+353/9O7IdFUHxhwoeVChAA9rBhw9LGj8/98tJLhw5o2KDBMoivZrX3xdor0wJMOR9WJRLGuCTGvioUSQHXtHA4/NcZ3boPnTlzxotPPfVU3QcffLDaiSxUMDZNUxv7r7FfDR5w4dBaGRnfW5alK4QWZIHHxSoowz8QhizrqwlRfL5wYA/nLKdNqlo8SyR5LIcg9AGcWuj53IfP1pCHnvEgoAAuX2GDZCnzBwIAVRRqbdq0aZRl2/USgpH4F+kdHVZEYfr06VHQne6775+/jBt3+5AG9et/yXTbYgwRdi3ETmk6vqSPC+T3U3d/yLFfpSjnlB1d1yMKUYxwOLym99l9Ls7Lm/QuFEO59dZbd7Vp00buqlwtANIFIPZ9992Xduu4W5eNvmbUkLpHHDHHcZQ0TceCHZiAxQt9sOXGVSvMlGQSNkckmiHo1fcFF03Yl2gb8GTmSeJ74HHSZkNZMMmSjvGTPDoPvkiiO85PsrLjcT5Xnqh3ICQVdh7U3JANgX4iIEsFfGzpfsqTrCYTIz6ubZomZIPYRUVF3SdOfLYzuznlsET2IIBCo8BNoQrOFZdfvva22265tFGjxoWO46Rblg35/BUaTzYAsb+resrwUmuFwuHvM4cMGvT44//530MPPQwVYsrVj6CqAK6Vk5MT7dGjh37JsKyf58//8NKjWxz9QCgU2qapGqhSGnQxhrLeMmGUy2dJ+yFQRRTt4KW0fPv8x6rS3/598vGe/dwlyzaVlQ0Wx6L+D/tp6K88LxFV4B/fl2gG9wWh1rQsmXsvCYZAVnfQo9oEEaoAQuZ/F8lyWbBEG10baq0NGzZc6g8hx2iuSCQKCeJ+d5Tj81vyi3t0ofKuF+4PBpFEOYAA4tvZV/u6ESOMoUOHrlu+fHnWDTfe9NLmzVv6KwrBwiIBBhr21ZshlkTsl77S774a+UKKkEVC2AUuHRa96LB4+3C9unW/vOKKy6694YYbVg4ZMkQrKiqCNNz9AoWFhVZOTg62Udd1/f4HH3xw9jcrvr94x7bt3eJm/DjbdurQasdQC0+EW8BXLBYGeinBTEzut+dZcyzpB2rsCW6MpdJYEVCZwILLAX1v3PhGJ4flvOg5GtHAXs4MkogZDoYOCcuEKxoL3V0uFkCvKwwZvDcDzXkmWIaUqwZMAqIJ0aoK3aWx5JfUEwA9J1zNZFyexw0IWw9fC9xVLK0TcZws0rOiqPxk7m3Cylgwdjwe6/7ee+/9XVGUH3meABKAaDQCT8VPAOTJ+PdXGPh6N80DJ2MOgBvLWMQghg6feuqpWxzHubxHj7PyNm3elAkpl4xYCrHQP05pbhwf5S+XyM9fplvrTjVtywo3atjw3SeeeGzMqaee+sfrG1/X83Pya5Tzy+ATV4lpmuRf//rXclVVl1uWVXvatNeabdr0+xGRiAV9zSFXmKiqhQ9D09JYDERcUUIhaoCOwX6LjQm2zJhiWRrRNH4OrelHESsMY4IPi54bV1SorkmPieOxlgWYCccY+DeLpIP+jioxTVs3vKkwYMCAAtPsGgGEXNH474YB3jNgaI5qYyYEVleDmAe4RommAW7paVYsmrZj9+76JSWRdiUlxV2Li/eeall2XU1DdRCHlVypnlBB6avMFDz7pN84YISm33YF78o07eY//vhzFyAAubk0FB+fAJSnYMk6hz0AIYDIuZycnOJPPlk4tM+5/XauW7tuhOPYFhShFClsXIkth4wfhKDlQFpKwSGaxnYsRbWNhg0bvbZw4fxRqkqKhgzJ1BYVLDJJ7gEjUOH90IKiuJCLFEVZLQe1HM7gOA7ZtWtXvfz8tzr88sua6/bs2T3ANK1aLH4Aa2MwcT0hbl+SGhOIQ8AnLk9W8xHjAbg9RFVJ+o4dO890HOclkNpycnIckQ7MmpqU50ZExFzF9NuDZxWw0EkQkeDZje7d59xdv69bd7tlWyXgJWBiVYKv1v9MZAIsDZ/UHx3gIYAWXRGFkNpNGzd5af78D24rLCzUR4wYaUC9fuUABAgYYl/RG8BsLIc9EPpedyiKAu3ul02a9Nx7P//88z3RWKxVyDDQZhBgx+Fry5NJK3sngtzEvLgNlwjkkORYLN6tsHDJUe3atfsL+g8eNI1B9gPYkEWVl5cX/vKLz8adc07f4h9/+uluM246BJpGVT6mQagBZQC3RNdu3rz5kx/Mm3vX+++/j+63AxX5fSBb8FOguP0gCSG7FEWZUVBQsGZR4adPmabZBfz1sg0IQJRTk8Kn/eBTE7hw6rFlsIpCtmWZcdu2jv3mm/+dNHbsLeufe+45A0kD6G7SSMkWNlpopMCM8q8EiRWCN+RgWA1gCwD7AMTSFxcXk9mz38o5tcNp/wyFwmCYg5cD3XxoVYYkzySZXcDv0uGIwjUL5ibDNlIn/v3v2R/Mmztu1KhR4Moxg1qNpeDgAEKIA1mVaNtUFDUzM3PJWWf3vjEcDn2N0ZzUtiQCe6SmJHi6PI4KxhSqMsjxAyIWRcQbQF8FVmwSes7quh7avXsPugP//PNPT5WTakNMGQkONCNgMuCVVHgkHdzD7NmznuzWrevocDi8G4JwCFFiNiZgYBJGmR2BZQiI5welDSsKO7YDL62kffuTRs+d++74Xr16kWbNmu1rKG8KDhggSOShxkLmkIuWt2t3yv2EKDu44dcfBCkFSgk+w12IMrLLkYWikjLtY4h1FQzNgAYqwPBbwzG5ublxJADQzba677g6CUwNADLmSy65JG3GjJdf7Nmt+2Xp6elbodEluKRoZY4KEwAR184baICl2rRM3TD0nd26dhv1xhuvTS0pKdHA1Vatd5eC/QL5+fn24CGDtREjrpzXuHGTl1levyw5Ym0HKS4A1xiPNJQRHsOh3UYsnvJzPJ2Cp42b8XjzDRs2YHchJADbt28Hh7Ps7/cHJyQDOShiv4Rr1nTUYPv27Y3nnn/ug4sHXDC4br16qxVHCYM4pqjQ4kkU5xAgRX/Zvs3BTDn2N3R/gQCSUCj865ln9rzk2Wcnvg5SBjcM1USv+BTsF5UAE7ZOP73Li9CSnWEwr1LFWb6IKuVhxaIzNa+OQtUGSjgcBWspSDKELE7A+UcuW7ayEYyPBCAjIwPJSQ3f/0EFHJEhGebGG28M5z6Y+/kNo0eeX79e/Q8dx0mDYFZCMKOyXISOeRLQOIMF3RzHSE9PW3pe/wGDJk58aj6z5qSQ/tAHZ+bMmaR//94/1qlT6z3QArCiEzWb0UhCWsbc4wXwVxdi+ykxgEYpvIV5wtWQRzVav341NBrlvv80/2E8rNG/T4RnBsRo+4+TJQNWKB0OOxgM2KXD008/HQP97dprr139xRefDj6+devxRsjYriiqAUYbhrhgOwDODkRBxLmzBBmwGcTYczRAnDuy2VHTJzzx+PkPP5y7gtfu218BPimoWQD7DkiAdevWf0fT1SKIHoTKTlgGGTspBzZ7pdye56OwnBTeZ0AKYHR/p7tgPday4/aR8Ecy338ysd6H1B6okA58KFhz77//fnjYez/8YF724Asu6ndUs2aT0tPSf6VxVdDNBevD6IoDEWQWlOdGfy8tna2GDMPY07Bhg4+6de08ZP6H864544wzNsM7SVK7LwWHKOTk5CDeHHfciT86DvkTuTvYlvwFkbyMN5jDBzidPHhJk5/0OCHI9asqDsBNoTqMNAmml5NYPK7m/DvnK03Tvpo2bVqz2bPnnrZ588ZTHEU5fs+e3S00Va+lOY4KAX0Z6bW21atXf/URR9T+/vjj/770wQdzVuu6vqdp06ah7OxsM6XrH4ZA6McFF/TevXjx/HWO47QB1x245+VoU9ntV04A6z/iJiRm0T1UkLBisbAUChxHq4J8Yvmm7N1XysSwDgwVOHhB3kMCuF6D3XDhhQ0bNgyqC82FDcI8McbCzSNwDMMAYx8k8+MAW7f+ZQwaNEjLzc2tdLmuFBzcQFz9PqLr+hbTNLmvX24d5kkMErEkYDNg/FdODIIy53CeQHy3CSv8jc1icLwau0fMBjw0bAAS+IkmRnOBfQAesgXZKNR4CL0JY/AJBIFZ9zVokQ5RfTQ4JAWHORCW7ISFVhk75lF8QUBFeyrSJ6QD814U0HKebfgd8F/DGoZ0XN2tKCtqAsppv36WLrsHg7IHS0kZ5tnFNdcYZH8AexF+hPZnVVqH8jNIQaWA15EwINIU6z6qqo4VbDWdFYCkNSVl378MQlVww4cR3zlOshoImIut2DSfBQeOxWIyQpdXwXAOZZ9/FUPSYg4pSAEX5+PxuG5ZVn2pkCnY/lnLGiXIA0DLkPNGKK7l32845DEBYF6kP2i0DD5KAFbIKm8wj7yYy3Ps4WMRTEEK9hEWL15c37adZiyYh7ZZp81LOUcvC/eCmpwwAyI/D6QM1Qxp4b30L0VRGqoNIQSRVDEnwwIbKa6XghSUDjy674cffj7Fts2WYKTH0hMsClBCfjwc/pEbykB5dTQYQpn1oP4LIkZABcsgNkI00ozdydyAyQgBWLo9FWDK6Y5Iib0pSEFy4Eikbd68+SzHUaByr9y92WNj85cZB+MexgvQ2uhlApyuaVokLS19D54P/1iGRwVINgxICfLGixT4pQI5YjDh+lAr8QBoDJKCFBwogHjz6aeftiwq2nMe6PKsXR16kERJOCnnj/VLxDAz27FFUVSm63N9n4ULo9VPeOEgJVhV1a1NjmiwHq5bkXRgf4gvOQyyAFOQgmoDEPufeOKJdBCsv/hiyZB4PN6WufVc3z0L7AVgn3ITGkBmf2nypMVp6TEoRmw+tdupWwUBCIVCKSRNQQpqGPLy8vSxY8eas2fN7r5x46YbNU2DysE87be8EOR6DwTMVrNsxdD1Xxo1ahQRBEBNT6+qgKAyPQnQfo9+TfnAU3D4QnZ2tg5dm1esWNH0f8uXjXccpyWmlTPgXL+0gqr++oH+7sf+OAGwFNiWbeu69gMrXe6pCJSCFKSgmoEX7YDiqV9++XXrN96YNaWkpKSXrutQABYPof9UzHbuR3wWDOQL0nNUhTjR+kc0WAGEJT8/X4XuJUodWpedZ6CVJU6UVjgkqYvwcEoSOsiBBHGeVHXfijWb+eGHH8QDXLlyJenTp4/6559/gngPqeBkxow3erz1VsGD0WikW1o4DE0FQNu3CITo+F1siMs0JVjsSqzhKWf8sZ5rjg0tFBzbMR3FsTRNhwSgX49t3XItHJaZlUkbg9QApIyBBz7IXp0ggp1y5+4DQL4HpIF37Nj1H//+98NX7dixY6hpmvUgOUxRCBjhhP0ejheGPTes1+NpC0gFJglfIPKXDQL9l2BMwzB+OPvss//kY7NsQExCSJbnXxlETy2WgwRYiyj4auu6DuGoWkFBQe1Vq9Zn6LqmgdioaXFcE6ZJXbhprH6MqWlEM3UCv9PvkPkYVjQNMyCV4mL6Ce3n09KoYUtV021FiSrxuEYT0nFAdz7xOLA56G+K2apKyHFUU6OsLxSi+1Q1Dn3IPWssFAqp0DEdvluW7sAYhmE4UdYqFZpz0t/oeYZBe3khhMP0kvyqYZiH2/rbvX96P9C1KB7fi9/hGvL4cL1wGDs3q5qWoRuGnbZuw4Z68ZLosfffP/6svXuLesRisaMNw1ANwwCp24AqsNzVB2P4E3v4/rLAjfbjIJJ8Vd3QIQktXqdO3c80TdvB8VRIAKxkT3khSA3g+1ME4CAAEENzcnIgDRlEUu3qq689f/PmzRec3fucNmbcbGpZdi2ZI2FBGtG8jqeVQmw572RDkZTXnePxpwAaRqpp0AGY56eLttkUOHEAMViFoWDlsuZ2WBOHGquJ6kBPQercxkB5XN7iWqwjFvA7lRBb03TBKnm9fJYSy1eugxehCbfYo5CACx5j7MX0XIbKaurAdFjvQmgFxiPzbI6AmqYCYsOcdVXVIGYmTBSlrqpB6zAbiFUc63wpig5BPMzqL2Jn/P0BEggC3iPbxev8SFNlxYUdVmMUpwnT0jV95THHHPsBa9iKB+k1IU6m4MADaFBRUFBgTpkypVXffuf/Z/v2bX0JIXU0VXMbUfCWnZhXjlFc9GSJIQFW4y7sjefWpQMjllvCGurT22Jcrs96xFza/FMhqqZAETXXt816+EK6KrEU0JJZmCxeW5AQWjePdhyF3/B8U6CvfA2xh1CMxakBbcN6eXDT8DvQNde/Lt+23O9Bp4l6PnD98VI2rwW7dE23LduC6D2bIT/G50iiP+KNaAjKff/JAMJ7Bfj7TcDfODJE+mkZ6elfDhkycBV7TVRyAUqwc+dOS1L6eN5u0EX96cCy2sAnkpCIIP2WggMAoF7Bm2/OsnJzczu/8uprL0Ui0RMIop1iQQEJuuiARWDumNxpxqKOI2gzh7Hnbo0qB5RMt/qMqEWLHXgTs9h4dqtbx1JlZayZwYudz2ooSo0uQF2l/VNAAgDEZSIHb90tjsV1R1sQc8LDxAQqhShoLOPzQXREhNU0t0svS9Hl9yhC4Hn8vvxc5a7R/G/pHLDy83qacrMP4fHjz5FdDwyCvICHBwgm9NCDaJgfElwsFkzvR5hw4ULwXg3bcXY2a978TcuypFNZLgDXX1JwOECm9uasWdajjz3V4e23Z71SUhI5XtM1KEKBLI8teC6mY0qqMDq7JirpH6/RilIL7EjDfnYRU0gWHPtZfSoV+I0rHXDuRCRkYa26cXGDEmCjKgDsHEpgEyAGtNgFd7OxqTBJGyfCWDHDduZpI0yURxoDdAEkDi5DezkqMjnZOk/zaz2dogkv4sE4vyvGAyGkiArEk5KbREMfJy6i/Tm7jhqs57vyQUJtALbHtm2TECWcHq718WWXZS5iP4sx3NZgKXH9kAfodaiqb1pvvvXW0XPnvvNiJBpF5KcFTKVuMrSajFt4IrEBJV9xYuMVanlJal6FFjGQLl+fHos17ZE3I/6zGvfymNK/lM3T/Hfk0DhHkf0qyRscgeg8+B4JgWQhgXC9Wy6ywbPvCKhD/jBb+WReh1++rqjN7y2qw6gaKDPi+iJmn+f1y0U+JELGlSZGGGjor2dj/8HThKeiKUBSRasw3bGV3Y2bNpkOpT+YO1e8C1YRKISySjnX0T7l+pumh2KmoOYAeh3aS5cubXTLLbc9t7e4+ORQKGRCpWLOrYV47orhsqVOcHVJjKcyKOavUKYlstNwN1a3ZUehuA1EQRINWGcbtozZ4Cj2UnFf5dyYx8Qj/2NNL7BkLj8OTsVjAQkYbonxOOJLnJLdmsPuAr8jUQGrpipUco/6wuYCagVvE+/x1/uIhYxovCuPsJDKxIYRKnqg6+vH6j0qcYmQ+9gSqwFJv7PX4lDDpKPoRnro4/PPH7awoKAglJubWyKfkOoOfBgAtyqDSNynT99JJZHIeeFQ2IRMMo5cgvNLC1AeQyxcLorLR1CigfjIkBKQHa/JF7mkUnDjlsv9AIHBQ0AtdB7Jg4nY1D7g6iAwZ6pbSyoIqAGgBnuQm/nQXeVFIjQMOF4CMOnH3e9FbOaBoM9Tpo8SkvL9shEcjXrIY+GWqMpD/XMc+SkhkAPq0NPgIbauWJRoZ2PnU4OtjTIA9A8kirLtqKNa5DVtSorA5SudR+8X/qlfP93vanB8xTzKWwFINMCQNwY4TV0XVUpTUEPQq1cv6EegXXTx4Al7ivZkaZpmQQyIkGQB+TVqhGOmcLRRo32axaQyzsq5rQhVRbWB/8JUBxTtuZDLG1rwulXovoMj8JogZnORm07Wa2nnYjQozRypUA8HsZ5dRxALhvyeDFdJUKYSiA9ZFW5RFF41t+2WcGqIwYQ9RC7VLY/HJQvs3MsRkhE2JpYQsP6DYZNfG92jro2RmxZQjwKqwfwbLtenucDS86XPGMylMRgEIjJA3IdnVb9+wzevuuqKz+C03NzcBDxOSQCHLpDs7Gyyfft2Iy8vL5qVdekDmzZtGgOhqKyeAxjNhEjJdVbGVjm3o041xm3pqBIXdX1syURSITFQcRaNX0IEljmhKDLjGhC94zARXPpbzIcDEATPpZODx9Vm03bv3OJeaQYlOQuEBCIRkGQh8tRa4j5zbzdgX4JPKSo40XQtBNV+wAtjWZYBbcdP69jxmYKCgr1sTgneuBQBOEQBkKVjx47aihUrooMGXXLTr7+tudfQDdtyLGg9TkVZUX1SPlHSUZnazVexLAqzo2XuKJJYwAYg7AWUOriShFvkQlbH+Rehq/vHl0KUA3NVZE5dGlDZQXgiCHxyNaO8EXdlERUQvX2dehPoo0fNcKS/6dFUWUh2DwE/8XGYfUQ1dH1rixZH/+eMMzp97w8skgHfUklJSaJGFzwB/yBlUVk+N24QSYn/NSj2f/vtt/GsrEuv+fXX1Y9jFKxtUcOcK97yZhLCp42StOu9E4K4sK6ziLrSFpUMvJS1z4MQBH592yNa8+HkOdOTvEUwEyzkwTiNEYnEOxY11CloOfdY9tm4Hp0+YGyPMZDZVfyxCQngiVMQIoTnWZXPaO5g/AW8m6jjOJF69etNHjbs8rfLoo2pdOBDDBiyYX/BK68cPvjnVasmQbIJRKBpmobBO35k40CNdqLhRKXEYdCz8TqSDswQhl6fxxiAgYu5DLFVOtuYUdJFaHqcjHy8Co6MwCJuIUkykzifc2RAdtW1afC4AI+hsrLAxBtKIH1P0ee6o8/BQ3CQClX4+szzAlu4dkbGrIvOvuDprKwsHhKUdDy8+0gkkhDVxOdb5nUT6wFiPTNep0xabCgFpGoCVq+ff8yYMdB01B437q6eP/648jloO67pGiw0aFKKRjOGdMikNFZXHl1fXN6XylChVZ8iIEQJgn6JmoOwgQFBodZCilm08LyG2MVSUrnuCRIIXSS0PwUNhhUSguh7z1YTGue4TQDmq2FYPfXdSxKJmLHwFnCXn9dvL/zu3FCp0DqXYG/DOpcwPkoCXo+4i85SuS1u2Wat3T2SFLsuRknz5+2XKISbjj4bS1GwJTgEQYP51YEKvhCHICKZPDMSRnpmThRjqRkZGR+d3f2s+1u0bbGtbdu2HmkpCGQbQFWI5ykRfz9CVlYWvPDoww8/1u2dd2e/Eo3FGhqGYcHK5pzAY2SSAs1dUVdElwaKuLIdwN+jXupxx1U+ClykpeoFw1Q3yjXJIpV73Xms8ZUBHzfm9+JIqlCC2sADe6RQaDmgyM/85HPF3NGYT2/WOxeU9N3w6YqA8FpghW8H8icJ9PoLh8IfdD6l4y2ndDnlN2b1LzMEP6UCHCKQnZ0dAq7w9NNPt5n73pw80zQh5RTEbp0hGorhXPQMGoOJnnIYsMtBWDg+++RirnsuHTN4MbMGF0LvDbKKueNI86lafsJcgfKghF1HEJgkOn+QXUG2pQTZHOjjQnGJZx7w+EiW2UglCbGV9z54gBXcj65rqmnaIOYtOvkfHW7vcU6PVczfXy7CQjsDWUZlnrTHfZMKJd5/AC88Jycn3q5du5bPTHp2eqQk0k7XtRhR1RAahzCXj3IcfGGo6kuc17tUxFqQOJ8nyYWF+lLDvmTBFgN4/ewI3PiIoi+L7OWuL36s5AEoa/EydVKI23wv5+hySSzhhpPsBuIklXsOXYkHXfBcbeHqTuA9MvcndyFiNjMLxOGxLwzJE6QccNXJEYt8jpC8gx38PDKDF0CtgqBaVVNDEMmZlhZ+t2OnU+8899w+qyHRq127dkp5IeUGPPgBCnrYmZlXHzl16osvRUsiXVVNNW1QCyHIhAJwPlQnZdGbA7rnk9BwFs3H0vtYdpxkI5DEYFe/558s/x9cU8zK7tHNSwMwGCIaQIusRJCNfuVhXthq22+p5yA320jejDfhHPhwMIDKt4+NI0cEoo7Oj0vwipQN+CBYzwC2R0mLx+NFderUeb5//3Mfad++/UYYEyoPFRQUVIwAMCMguj+kKEBxX0kmK68Y+TNZoAK9j0OrPfh+hYULF+pbtmxx2rdv32zcP299efv27b10QzexrhykyzNuCPnzHO89OqekYTMeKDgnY6+YIE85EiStoxFO6J9sFFl8pvG6Ujov969La8ujf3OrPuCIXAgTUmcD0mvdMSVjBjO0cQOkbFugIcZUdcfqGMJAx9Rf4kV+WeJx7wuTbFQwYvIoRP60IFIPov5YEBULq6CH8MQfDLUWhks6IByNqc7Mfs9vEik2kA5mKaUqGBUmQDJAIg7t5VVV3dz8yKMeHTn6usmEkBJW2anCafdIANLSkMqioYjrNdIxpVErIV6V49gUVH1FHxD9Q/3OGzhp6+bNfVRNjRKFhCQbH0dYKtsmN/n4rH2eApSyFyfgaLZLSiGWXGtcguDnlRpsI/n0/WZ4IXLzvxlhEdb5pGPKhIepF5I1nvhdh0G6OKoszCAonc89D3wOHvejxPnF+JzIirsVBEzMlWjYEtyCiiFYthsJF6VNGENvmpaSnp7+aYsWzR8bNuzyjwD5k0X5lZsAFBUVQT01TAmVkFhQ6FLOTyH7fqopP2rUKDJlyhT7/PMHPLZl85aLdV2LE0LAEJggy7MAl/IHlfDTSv2RihQByJegd+M3r8UwWXhvAuJL+71EKiDgh+XbSwd57wNM5rLaTaS5S4k4iWuaGUeFuM/cqcCkeWIQFRRE8QH//JNk2wpiwH6jiUas3hfRsY8XgbBeON/QNO33xg0aTu/Xs8/UNv9os/7KK69IKB9WUeBID5WBOHuQB/M/eI/Bwq//paD6AV74pEmT0v7zn/8Ubdy4+cFNm7deT4gSVRxazxKL3PE6G5JfmnO3oMXis7xzXzpljewcvyFMBLP4W1HD5bkEjS51UfiCyq9u3gAX5cV4/BbhHx7sI8Z1VQl+jqwiuEgnuRbZDPE4sa498Y0KF/t5Eps8vofwoA7O0vkl1YBTHPG8UcjCEmMsm5FlF1qOlSD9oE5PJQB8Vmjdsx0Ts7MUhVi2ZSm2ooaM0Ia09PDrrVufMOOCC/p/J82rTD9/uSSAKC2dmgzRSwNZXAsiFn5iQn9gwc4pqDDgQguHw0XnnNPvjt//+ONOTcPML2gSaePSZRF2/PlzSz1nMoifia/Xv0N+V+Id21Bmnhak4HaAhHM9AS80OkiIxrKhjbm+PIYzuWioPC4t1sXEfloHgEvPfkknKE5eZlT+SjuKZBPA3+AexYlskUqBPjzeXhQWZUU3KBHhxA2cHK6dglc+orY1juz8WHhp1OiCf4MKAO/PNK2Iruvf1zviiI+aH91s9qBBg5ZD0eTSCHmlCQBEQrm3lMDluW4hSwgycjNO4dVnvIQBXjawA9WqW7dRCBaAZaVag1UE4KVDfP+SJUvMoZddOfKrr5c+DIsA9EVahIoa61SwnbEycZZjQTguvhaoXssYsACOkMytRN8Uc9P5MIknwdMiHAz/WPiprAq4VIa5vhgBQpOkRTAXAQx8HOHZreE4NuWItAwp+01E/MnPAc8EGuK6IRNw31/Wi9klkD+z66k+EZ26KJm1XjYIcimK3y/zbIhzOUILaYmpBgok6ArahrUMKa3GuseQ12yrGthrgSDaNtx1XNP1TeFw+tK6dWt/cPwxrRb2PKfnr5BeDO69zMxMmL/cOrxqCECDBg00TVvnWKaJJZX9VJPfKPIRlscsix9y7HKiDQWLreELCYcMu1GjhqpliRZoKSgnsEVqXXHFFZlfLV/6GJR0h7LXlg31XB3NhjBSXNYUo4EJsXx58C3TmHomuYoINGYZ4Aub9ZFWhEgMK1XE4YOlHWL58Xe0a1PkdIt4cJuRMKSxwVgoL6VEMA+e5cpMczKnhYEZElJiQ6/Eq3QygkOXFYbAanAsuxAnYLyICHtyLMORykGOY7IKRiqU47dpeQG0DNCHQE8TRIrdGmT4wbzg3mxg5Iww8doBsprPiaFNc/o4jnAfLJxgEVWNEUK2qhrZbhjG72HDWJ2WkfHdkUc2/vqiiy76Q9O0naxVGCcsFXLvlRdA9yddunT5ZcPmzb3MkhIdYptDoQzNK2aYSixmW5rmELBH4IlIOgz8NRSizRHojXobNkB5AiMjpIVVFURXu2PHU3446qjKuSwOc0APUTRq/3b00S0zMzLS0Y1k2/G4ASF/NkuQMYgaUt1uz4DAEOpO3xcArWPNeseD8deB9h8IQJc1WOyuq5DXv5eBc0c4T1VD2KeeEQXVJjYxHHp+FAcELqNBAw0xJ03RgPslZBSqBhTA0mB8qKBL1Q7EIn5dqZkHG4nNxyEEcJOm4gJhBOaLqQ6OTWCicCTs0nTNtqDyuQ1UAJEfIqXdEF9O4jTXqq7rbigCjk8DCwRjFNTPJhrRsci4mfDMYIZII+B5a5au69EGDRpvPPLIBju7d+++TVVVyNn3nCPZb6pPYWa6mLhD6A6TghSkoMaBQFwH+PMrEha8zxeVvoOOoWzevJksWrSonBQnM/FrgpTi7oDxCwoK5FJjKaggwAL566+/tB15O2z58adg/0Pbtm0daARa3mPhMycnxxODUFl/fmXh/wHlJ3HW1x5DWAAAAABJRU5ErkJggg==";

		function BrandMark({ size, className }) {
			const edge = size || 24;
			return h("img", {
				src: BRAND_MARK_SRC,
				className: ["edu-brand-mark", className || ""].filter(Boolean).join(" "),
				alt: "meansfuture",
				width: Math.round(edge * 1.65), height: edge,
				style: { display: "block", objectFit: "contain" },
			});
		}
		function BrandName() {
			return h("span", { className: "edu-brand-lockup" },
				h("span", { className: "edu-brand-cn" }, "明思未来"),
				h("span", { className: "edu-brand-en" }, "meansfuture harness"));
		}

		/** 每个教学页各占一个主面板，侧栏图标直接进去，不再用二级标签切换。 */
		function page(Component, title) {
			return function EduPage() {
				return h("div", { className: "edu-page" }, h("div", { className: "edu-body" }, h(Component)));
			};
		}

		/** 侧栏图标：同一套线宽，按页换字形。 */
		// Icons selected from Reicon 1.2.5 (MIT), via reicon-mcp.
		const ICON_SETS = {"todo":{"outline":"<path d=\"M12.75 6C12.75 5.58579 12.4142 5.25 12 5.25C11.5858 5.25 11.25 5.58579 11.25 6V10C11.25 10.4142 11.5858 10.75 12 10.75C12.4142 10.75 12.75 10.4142 12.75 10V6Z\" fill=\"currentColor\"/><path fill-rule=\"evenodd\" clip-rule=\"evenodd\" d=\"M4.25004 9C4.25004 4.71979 7.71983 1.25 12 1.25C16.2802 1.25 19.75 4.71979 19.75 9V9.7041C19.75 10.401 19.9563 11.0824 20.3429 11.6622L21.4915 13.3851C22.8246 15.3848 21.8069 18.1028 19.4883 18.7351C18.7327 18.9412 17.9706 19.1155 17.2042 19.2581L17.2023 19.2632C16.4333 21.3151 14.378 22.75 12 22.75C9.62198 22.75 7.56667 21.3151 6.79768 19.2632L6.79578 19.2581C6.02937 19.1155 5.26738 18.9412 4.51177 18.7351C2.19318 18.1028 1.17547 15.3848 2.50856 13.3851L3.65717 11.6622C4.04375 11.0824 4.25004 10.401 4.25004 9.7041V9ZM8.62349 19.5369C10.8664 19.8049 13.1335 19.805 15.3764 19.537C14.6655 20.5585 13.4289 21.25 12 21.25C10.571 21.25 9.33444 20.5585 8.62349 19.5369ZM12 2.75C8.54826 2.75 5.75004 5.54822 5.75004 9V9.7041C5.75004 10.6972 5.45609 11.668 4.90524 12.4943L3.75664 14.2172C2.99147 15.3649 3.57561 16.925 4.90644 17.288C9.5507 18.5546 14.4494 18.5546 19.0936 17.288C20.4245 16.925 21.0086 15.3649 20.2434 14.2172L19.0948 12.4943C18.544 11.668 18.25 10.6972 18.25 9.7041V9C18.25 5.54822 15.4518 2.75 12 2.75Z\" fill=\"currentColor\"/>","filled":"<path d=\"M8.35179 20.2418C9.19288 21.311 10.5142 22 12 22C13.4858 22 14.8071 21.311 15.6482 20.2418C13.2264 20.57 10.7736 20.57 8.35179 20.2418Z\" fill=\"currentColor\"/><path fill-rule=\"evenodd\" clip-rule=\"evenodd\" d=\"M18.7491 9.7041V9C18.7491 5.13401 15.7274 2 12 2C8.27256 2 5.25087 5.13401 5.25087 9V9.7041C5.25087 10.5491 5.00972 11.3752 4.5578 12.0782L3.45036 13.8012C2.43882 15.3749 3.21105 17.5139 4.97036 18.0116C9.57274 19.3134 14.4273 19.3134 19.0296 18.0116C20.789 17.5139 21.5612 15.3749 20.5496 13.8012L19.4422 12.0782C18.9903 11.3752 18.7491 10.5491 18.7491 9.7041ZM12 5.25C12.4142 5.25 12.75 5.58579 12.75 6V10C12.75 10.4142 12.4142 10.75 12 10.75C11.5858 10.75 11.25 10.4142 11.25 10V6C11.25 5.58579 11.5858 5.25 12 5.25Z\" fill=\"currentColor\"/>"},"lesson":{"outline":"<path fill-rule=\"evenodd\" clip-rule=\"evenodd\" d=\"M11.5265 21.0816L10.3204 20.1168C9.61902 19.5557 8.74758 19.25 7.84941 19.25H7.38104C5.97655 19.25 4.60349 19.6657 3.43488 20.4448C2.50095 21.0674 1.25 20.3979 1.25 19.2755V6.15248C1.25 5.49408 1.57905 4.87925 2.12687 4.51403L2.42391 4.31601C3.95558 3.29489 5.75524 2.75 7.59608 2.75C9.29734 2.75 10.9088 3.50297 12 4.80205C13.0912 3.50297 14.7027 2.75 16.4039 2.75C18.2448 2.75 20.0444 3.29489 21.5761 4.31601L21.8731 4.51403C22.4209 4.87925 22.75 5.49408 22.75 6.15248V19.2755C22.75 20.3979 21.499 21.0674 20.5651 20.4448C19.3965 19.6657 18.0234 19.25 16.619 19.25H16.1506C15.2524 19.25 14.381 19.5557 13.6796 20.1168L12.4735 21.0816C12.458 21.0943 12.442 21.1063 12.4254 21.1177C12.4083 21.1295 12.3907 21.1406 12.3725 21.151C12.1605 21.2723 11.8997 21.2839 11.6751 21.176C11.6597 21.1686 11.6446 21.1607 11.6298 21.1523C11.8414 21.2724 12.1012 21.2835 12.3249 21.176M3.25596 5.56408C4.54123 4.70723 6.05137 4.25 7.59608 4.25C8.88766 4.25 10.1092 4.83711 10.9161 5.84567L11.25 6.26309V18.9395C10.2839 18.1695 9.08503 17.75 7.84941 17.75H7.38104C5.73902 17.75 4.13248 18.2193 2.75 19.1008V6.15248C2.75 5.99561 2.8284 5.84912 2.95892 5.76211L3.25596 5.56408ZM12.75 18.9395C13.7161 18.1695 14.915 17.75 16.1506 17.75H16.619C18.261 17.75 19.8675 18.2193 21.25 19.1008V6.15248C21.25 5.99561 21.1716 5.84912 21.0411 5.76211L20.744 5.56408C19.4588 4.70723 17.9486 4.25 16.4039 4.25C15.1123 4.25 13.8908 4.83711 13.0839 5.84567L12.75 6.26309V18.9395Z\" fill=\"currentColor\"/>","filled":"<path d=\"M11.25 4.17776C11.25 4.10301 11.2167 4.03192 11.158 3.98563C10.1531 3.19299 8.90098 2.75 7.59608 2.75C5.75524 2.75 3.95558 3.29489 2.42391 4.31601L2.12687 4.51403C1.57905 4.87925 1.25 5.49408 1.25 6.15248V19.2755C1.25 20.3979 2.50095 21.0674 3.43488 20.4448C4.60349 19.6657 5.97655 19.25 7.38104 19.25H7.84941C8.74758 19.25 9.61902 19.5557 10.3204 20.1168L11.0875 20.7305C11.153 20.7829 11.25 20.7363 11.25 20.6524V4.17776Z\" fill=\"currentColor\"/> <path d=\"M12.9125 20.7305C12.847 20.7829 12.75 20.7363 12.75 20.6524V4.17777C12.75 4.10301 12.7833 4.03192 12.842 3.98563C13.8469 3.19299 15.099 2.75 16.4039 2.75C18.2448 2.75 20.0444 3.29489 21.5761 4.31601L21.8731 4.51403C22.4209 4.87925 22.75 5.49408 22.75 6.15248V19.2755C22.75 20.3979 21.499 21.0674 20.5651 20.4448C19.3965 19.6657 18.0234 19.25 16.619 19.25H16.1506C15.2524 19.25 14.381 19.5557 13.6796 20.1168L12.9125 20.7305Z\" fill=\"currentColor\"/>"},"homework":{"outline":"<path fill-rule=\"evenodd\" clip-rule=\"evenodd\" d=\"M7.2626 3.26045C7.38219 2.13044 8.33828 1.25 9.5 1.25H14.5C15.6617 1.25 16.6178 2.13044 16.7374 3.26045C17.5005 3.27599 18.1603 3.31546 18.7236 3.41895C19.4816 3.55818 20.1267 3.82342 20.6517 4.34835C21.2536 4.95027 21.5125 5.70814 21.6335 6.60825C21.75 7.47522 21.75 8.57754 21.75 9.94513V16.0549C21.75 17.4225 21.75 18.5248 21.6335 19.3918C21.5125 20.2919 21.2536 21.0497 20.6517 21.6517C20.0497 22.2536 19.2919 22.5125 18.3918 22.6335C17.5248 22.75 16.4225 22.75 15.0549 22.75H8.94513C7.57754 22.75 6.47522 22.75 5.60825 22.6335C4.70814 22.5125 3.95027 22.2536 3.34835 21.6517C2.74643 21.0497 2.48754 20.2919 2.36652 19.3918C2.24996 18.5248 2.24998 17.4225 2.25 16.0549V9.94513C2.24998 8.57754 2.24996 7.47522 2.36652 6.60825C2.48754 5.70814 2.74643 4.95027 3.34835 4.34835C3.87328 3.82342 4.51835 3.55818 5.27635 3.41895C5.83973 3.31546 6.49952 3.27599 7.2626 3.26045ZM7.26496 4.76087C6.54678 4.7762 5.99336 4.81234 5.54735 4.89426C4.98054 4.99838 4.65246 5.16556 4.40901 5.40901C4.13225 5.68577 3.9518 6.07435 3.85315 6.80812C3.75159 7.56347 3.75 8.56458 3.75 10V16C3.75 17.4354 3.75159 18.4365 3.85315 19.1919C3.9518 19.9257 4.13225 20.3142 4.40901 20.591C4.68577 20.8678 5.07435 21.0482 5.80812 21.1469C6.56347 21.2484 7.56458 21.25 9 21.25H15C16.4354 21.25 17.4365 21.2484 18.1919 21.1469C18.9257 21.0482 19.3142 20.8678 19.591 20.591C19.8678 20.3142 20.0482 19.9257 20.1469 19.1919C20.2484 18.4365 20.25 17.4354 20.25 16V10C20.25 8.56458 20.2484 7.56347 20.1469 6.80812C20.0482 6.07434 19.8678 5.68577 19.591 5.40901C19.3475 5.16556 19.0195 4.99838 18.4527 4.89426C18.0066 4.81234 17.4532 4.7762 16.735 4.76087C16.6058 5.88062 15.6544 6.75 14.5 6.75H9.5C8.34559 6.75 7.39424 5.88062 7.26496 4.76087ZM9.5 2.75C9.08579 2.75 8.75 3.08579 8.75 3.5V4.5C8.75 4.91421 9.08579 5.25 9.5 5.25H14.5C14.9142 5.25 15.25 4.91421 15.25 4.5V3.5C15.25 3.08579 14.9142 2.75 14.5 2.75H9.5ZM6.25 10.5C6.25 10.0858 6.58579 9.75 7 9.75H17C17.4142 9.75 17.75 10.0858 17.75 10.5C17.75 10.9142 17.4142 11.25 17 11.25H7C6.58579 11.25 6.25 10.9142 6.25 10.5ZM7.25 14C7.25 13.5858 7.58579 13.25 8 13.25H16C16.4142 13.25 16.75 13.5858 16.75 14C16.75 14.4142 16.4142 14.75 16 14.75H8C7.58579 14.75 7.25 14.4142 7.25 14ZM8.25 17.5C8.25 17.0858 8.58579 16.75 9 16.75H15C15.4142 16.75 15.75 17.0858 15.75 17.5C15.75 17.9142 15.4142 18.25 15 18.25H9C8.58579 18.25 8.25 17.9142 8.25 17.5Z\" fill=\"currentColor\"/>","filled":"<path d=\"M8 3.5C8 2.67157 8.67157 2 9.5 2H14.5C15.3284 2 16 2.67157 16 3.5V4.5C16 5.32843 15.3284 6 14.5 6H9.5C8.67157 6 8 5.32843 8 4.5V3.5Z\" fill=\"currentColor\"/><path fill-rule=\"evenodd\" clip-rule=\"evenodd\" d=\"M6.5 4.03662C5.24209 4.10719 4.44798 4.30764 3.87868 4.87694C3 5.75562 3 7.16983 3 9.99826V15.9983C3 18.8267 3 20.2409 3.87868 21.1196C4.75736 21.9983 6.17157 21.9983 9 21.9983H15C17.8284 21.9983 19.2426 21.9983 20.1213 21.1196C21 20.2409 21 18.8267 21 15.9983V9.99826C21 7.16983 21 5.75562 20.1213 4.87694C19.552 4.30764 18.7579 4.10719 17.5 4.03662V4.5C17.5 6.15685 16.1569 7.5 14.5 7.5H9.5C7.84315 7.5 6.5 6.15685 6.5 4.5V4.03662ZM6.25 10.5C6.25 10.0858 6.58579 9.75 7 9.75H17C17.4142 9.75 17.75 10.0858 17.75 10.5C17.75 10.9142 17.4142 11.25 17 11.25H7C6.58579 11.25 6.25 10.9142 6.25 10.5ZM7.25 14C7.25 13.5858 7.58579 13.25 8 13.25H16C16.4142 13.25 16.75 13.5858 16.75 14C16.75 14.4142 16.4142 14.75 16 14.75H8C7.58579 14.75 7.25 14.4142 7.25 14ZM8.25 17.5C8.25 17.0858 8.58579 16.75 9 16.75H15C15.4142 16.75 15.75 17.0858 15.75 17.5C15.75 17.9142 15.4142 18.25 15 18.25H9C8.58579 18.25 8.25 17.9142 8.25 17.5Z\" fill=\"currentColor\"/>"},"student":{"outline":"<path fill-rule=\"evenodd\" clip-rule=\"evenodd\" d=\"M9 1.25C6.37665 1.25 4.25 3.37665 4.25 6C4.25 8.62335 6.37665 10.75 9 10.75C11.6234 10.75 13.75 8.62335 13.75 6C13.75 3.37665 11.6234 1.25 9 1.25ZM5.75 6C5.75 4.20507 7.20507 2.75 9 2.75C10.7949 2.75 12.25 4.20507 12.25 6C12.25 7.79493 10.7949 9.25 9 9.25C7.20507 9.25 5.75 7.79493 5.75 6Z\" fill=\"currentColor\"/><path d=\"M15 2.25C14.5858 2.25 14.25 2.58579 14.25 3C14.25 3.41421 14.5858 3.75 15 3.75C16.2426 3.75 17.25 4.75736 17.25 6C17.25 7.24264 16.2426 8.25 15 8.25C14.5858 8.25 14.25 8.58579 14.25 9C14.25 9.41421 14.5858 9.75 15 9.75C17.0711 9.75 18.75 8.07107 18.75 6C18.75 3.92893 17.0711 2.25 15 2.25Z\" fill=\"currentColor\"/><path fill-rule=\"evenodd\" clip-rule=\"evenodd\" d=\"M3.67815 13.5204C5.07752 12.7208 6.96067 12.25 9 12.25C11.0393 12.25 12.9225 12.7208 14.3219 13.5204C15.7 14.3079 16.75 15.5101 16.75 17C16.75 18.4899 15.7 19.6921 14.3219 20.4796C12.9225 21.2792 11.0393 21.75 9 21.75C6.96067 21.75 5.07752 21.2792 3.67815 20.4796C2.3 19.6921 1.25 18.4899 1.25 17C1.25 15.5101 2.3 14.3079 3.67815 13.5204ZM4.42236 14.8228C3.26701 15.483 2.75 16.2807 2.75 17C2.75 17.7193 3.26701 18.517 4.42236 19.1772C5.55649 19.8253 7.17334 20.25 9 20.25C10.8267 20.25 12.4435 19.8253 13.5776 19.1772C14.733 18.517 15.25 17.7193 15.25 17C15.25 16.2807 14.733 15.483 13.5776 14.8228C12.4435 14.1747 10.8267 13.75 9 13.75C7.17334 13.75 5.55649 14.1747 4.42236 14.8228Z\" fill=\"currentColor\"/><path d=\"M18.1607 13.2674C17.7561 13.1787 17.3561 13.4347 17.2674 13.8393C17.1787 14.2439 17.4347 14.6439 17.8393 14.7326C18.6317 14.9064 19.2649 15.2048 19.6829 15.5468C20.1014 15.8892 20.25 16.2237 20.25 16.5C20.25 16.7507 20.1294 17.045 19.7969 17.3539C19.462 17.665 18.9475 17.9524 18.2838 18.1523C17.8871 18.2717 17.6624 18.69 17.7818 19.0867C17.9013 19.4833 18.3196 19.708 18.7162 19.5886C19.5388 19.3409 20.2743 18.9578 20.8178 18.4529C21.3637 17.9457 21.75 17.2786 21.75 16.5C21.75 15.6352 21.2758 14.912 20.6328 14.3859C19.9893 13.8593 19.1225 13.4783 18.1607 13.2674Z\" fill=\"currentColor\"/>","filled":"<circle cx=\"9.00098\" cy=\"6\" r=\"4\" fill=\"currentColor\"/><ellipse cx=\"9.00098\" cy=\"17.001\" rx=\"7\" ry=\"4\" fill=\"currentColor\"/><path d=\"M20.9996 17.0005C20.9996 18.6573 18.9641 20.0004 16.4788 20.0004C17.211 19.2001 17.7145 18.1955 17.7145 17.0018C17.7145 15.8068 17.2098 14.8013 16.4762 14.0005C18.9615 14.0005 20.9996 15.3436 20.9996 17.0005Z\" fill=\"currentColor\"/><path d=\"M17.9996 6.00073C17.9996 7.65759 16.6565 9.00073 14.9996 9.00073C14.6383 9.00073 14.292 8.93687 13.9712 8.81981C14.4443 7.98772 14.7145 7.02522 14.7145 5.99962C14.7145 4.97477 14.4447 4.01294 13.9722 3.18127C14.2927 3.06446 14.6387 3.00073 14.9996 3.00073C16.6565 3.00073 17.9996 4.34388 17.9996 6.00073Z\" fill=\"currentColor\"/>"},"knowledge":{"outline":"<path fill-rule=\"evenodd\" clip-rule=\"evenodd\" d=\"M7.87879 1.25001C7.90541 1.25001 7.93242 1.25002 7.95982 1.25002C7.971 1.25002 7.98203 1.25002 7.99292 1.25002C8.27064 1.24999 8.45617 1.24998 8.63798 1.26592C9.41877 1.33437 10.1645 1.62224 10.777 2.09821C10.9198 2.20917 11.053 2.33408 11.2482 2.51709L11.2728 2.54018L11.713 2.95287C12.395 3.59227 12.6379 3.81125 12.9166 3.95661C13.082 4.0429 13.2583 4.11144 13.4419 4.16053C13.7546 4.24409 14.0998 4.25002 15.0628 4.25002L15.4086 4.25002C16.4217 4.25 17.2481 4.24998 17.9042 4.32731C18.5851 4.40757 19.1866 4.58062 19.6884 5.00374C19.7714 5.07373 19.8506 5.14796 19.9257 5.22617C20.3856 5.70563 20.5781 6.28918 20.6664 6.9475C20.7501 7.57129 20.75 8.35367 20.75 9.29669V11.3288C20.9639 11.5453 21.1507 11.7879 21.3064 12.051C21.7052 12.7249 21.7874 13.4837 21.7365 14.3501C21.687 15.1947 21.5018 16.2485 21.2703 17.5665L21.2551 17.6526C21.0892 18.5972 20.955 19.3614 20.7845 19.9677C20.6079 20.5956 20.374 21.1273 19.9657 21.5725C19.7721 21.7835 19.5551 21.971 19.3188 22.1311C18.8173 22.4708 18.2616 22.6162 17.6254 22.6845C17.0148 22.75 16.261 22.75 15.3362 22.75H8.66387C7.73899 22.75 6.98526 22.75 6.37465 22.6845C5.73841 22.6162 5.18271 22.4708 4.68122 22.1311C4.4449 21.971 4.22791 21.7835 4.03438 21.5725C3.62604 21.1273 3.39215 20.5956 3.21558 19.9677C3.04508 19.3613 2.91084 18.5972 2.74489 17.6525L2.72976 17.5664C2.49822 16.2485 2.31308 15.1947 2.2635 14.3501C2.21264 13.4837 2.29483 12.7249 2.69367 12.051C2.84938 11.7879 3.03619 11.5453 3.25002 11.3288V5.71233C3.25002 5.68337 3.25001 5.65484 3.25001 5.62672C3.24984 5.04761 3.24973 4.6462 3.32024 4.29584C3.63017 2.75585 4.90258 1.59182 6.4761 1.3135C6.83606 1.24982 7.25062 1.2499 7.87879 1.25001ZM4.75002 10.4912C4.99046 10.4287 5.2437 10.384 5.50912 10.3511C6.3253 10.25 7.36395 10.25 8.65443 10.25H15.3456C16.6361 10.25 17.6747 10.25 18.4909 10.3511C18.7563 10.384 19.0096 10.4287 19.25 10.4912V9.34845C19.25 8.34037 19.2484 7.65926 19.1797 7.14687C19.1141 6.65764 18.9988 6.42679 18.8432 6.26461C18.805 6.22478 18.7644 6.18667 18.7215 6.15049C18.5389 5.99652 18.2717 5.88101 17.7286 5.817C17.1707 5.75124 16.4331 5.75002 15.3617 5.75002H15.0628C15.0292 5.75002 14.9961 5.75003 14.9635 5.75004C14.1359 5.75025 13.5813 5.75039 13.0547 5.60967C12.7659 5.5325 12.4867 5.4242 12.2229 5.28657C11.7396 5.03451 11.3423 4.66182 10.7589 4.11455C10.7353 4.09238 10.7113 4.06992 10.6871 4.04717L10.2469 3.63448C10.0181 3.42006 9.93773 3.34569 9.85655 3.2826C9.47793 2.98835 9.00792 2.8041 8.50698 2.76018C8.39863 2.75069 8.28224 2.75002 7.95982 2.75002C7.22173 2.75002 6.95025 2.75291 6.73736 2.79057C5.72196 2.97017 4.9693 3.70465 4.79076 4.59178C4.75373 4.77576 4.75002 5.01416 4.75002 5.71233V10.4912ZM5.69359 11.8397C4.99602 11.9262 4.63636 12.0845 4.38843 12.3139C4.23167 12.4589 4.09544 12.6276 3.98453 12.815C3.80529 13.1179 3.71773 13.5265 3.76093 14.2622C3.80482 15.0099 3.9737 15.978 4.21545 17.3541C4.38984 18.3468 4.51189 19.0364 4.65958 19.5616C4.80352 20.0735 4.95305 20.355 5.13978 20.5585C5.25505 20.6842 5.38354 20.7951 5.52248 20.8892C5.74416 21.0394 6.0301 21.1389 6.53475 21.1931C7.05594 21.249 7.72897 21.25 8.70533 21.25H15.2947C16.2711 21.25 16.9441 21.249 17.4653 21.1931C17.9699 21.1389 18.2559 21.0394 18.4776 20.8892C18.6165 20.7951 18.745 20.6842 18.8603 20.5585C19.047 20.355 19.1965 20.0735 19.3405 19.5616C19.4882 19.0364 19.6102 18.3468 19.7846 17.3541C20.0263 15.978 20.1952 15.0099 20.2391 14.2622C20.2823 13.5265 20.1948 13.1179 20.0155 12.815C19.9046 12.6276 19.7684 12.4589 19.6116 12.3139C19.3637 12.0845 19.004 11.9262 18.3064 11.8397C17.5934 11.7514 16.648 11.75 15.2947 11.75H8.70533C7.35202 11.75 6.40669 11.7514 5.69359 11.8397ZM9.25002 17C9.25002 16.5858 9.58581 16.25 10 16.25H14C14.4142 16.25 14.75 16.5858 14.75 17C14.75 17.4142 14.4142 17.75 14 17.75H10C9.58581 17.75 9.25002 17.4142 9.25002 17Z\" fill=\"currentColor\"/>","filled":"<path d=\"M16.0694 9.95182C17.3989 9.95177 18.5317 9.95172 19.436 10.054C19.5895 10.0714 19.7425 10.0923 19.8943 10.1178C20.4264 10.2071 20.9447 10.3533 21.4242 10.6063V9.75579C21.4242 8.84687 21.4243 8.09279 21.3389 7.49156C21.2489 6.85704 21.0526 6.29458 20.5834 5.83245C20.5069 5.75707 20.4261 5.68552 20.3415 5.61807C19.8297 5.21023 19.2162 5.04345 18.5217 4.96608C17.8526 4.89155 17.0097 4.89157 15.9765 4.89158L15.6237 4.89158C14.6416 4.89158 14.2895 4.88587 13.9706 4.80533C13.7833 4.75802 13.6035 4.69195 13.4348 4.60878C13.1505 4.46867 12.9028 4.25761 12.2072 3.64132L11.7331 3.22128C11.5341 3.04489 11.3982 2.9245 11.2526 2.81755C10.6279 2.35879 9.86732 2.08132 9.07098 2.01534C8.88555 1.99998 8.69632 1.99999 8.41308 2.00002L8.29666 2.00001C7.65599 1.9999 7.23317 1.99983 6.86604 2.0612C5.26119 2.32947 3.96344 3.45143 3.64735 4.93575C3.57543 5.27344 3.57554 5.66035 3.57571 6.21853L3.57573 10.6063C4.05523 10.3533 4.57357 10.2071 5.1056 10.1178C5.25746 10.0923 5.41043 10.0714 5.56394 10.054C6.46822 9.95172 7.60107 9.95177 8.93055 9.95182H16.0694Z\" fill=\"currentColor\"/><path fill-rule=\"evenodd\" clip-rule=\"evenodd\" d=\"M3.35791 12.7788C2.74772 13.7202 2.99956 15.0292 3.50323 17.6471C3.8658 19.5317 4.04709 20.474 4.67523 21.0993C4.8382 21.2615 5.02054 21.4053 5.2186 21.5278C5.98195 22 6.99539 22 9.02227 22H15.9777C18.0046 22 19.0181 22 19.7814 21.5278C19.9795 21.4053 20.1618 21.2615 20.3248 21.0993C20.9529 20.474 21.1342 19.5317 21.4968 17.6471C22.0004 15.0292 22.2523 13.7202 21.6421 12.7788C21.4864 12.5386 21.2943 12.3211 21.0721 12.1334C20.2011 11.3976 18.7933 11.3976 15.9777 11.3976H9.02227C6.20667 11.3976 4.79888 11.3976 3.92792 12.1334C3.70566 12.3211 3.51363 12.5386 3.35791 12.7788ZM9.69518 17.1807C9.69518 16.7815 10.0376 16.4578 10.4601 16.4578H14.5398C14.9622 16.4578 15.3047 16.7815 15.3047 17.1807C15.3047 17.58 14.9622 17.9036 14.5398 17.9036H10.4601C10.0376 17.9036 9.69518 17.58 9.69518 17.1807Z\" fill=\"currentColor\"/>"},"meeting":{"outline":"<path fill-rule=\"evenodd\" clip-rule=\"evenodd\" d=\"M8.94513 1.25H15.0549C16.4225 1.24998 17.5248 1.24996 18.3918 1.36652C19.2919 1.48754 20.0497 1.74643 20.6517 2.34835C21.2536 2.95027 21.5125 3.70814 21.6335 4.60825C21.75 5.47522 21.75 6.57754 21.75 7.94513V16.0549C21.75 17.4225 21.75 18.5248 21.6335 19.3918C21.5125 20.2919 21.2536 21.0497 20.6517 21.6517C20.0497 22.2536 19.2919 22.5125 18.3918 22.6335C17.5248 22.75 16.4225 22.75 15.0549 22.75H8.94513C8.63162 22.75 8.33204 22.75 8.04605 22.7486C8.03082 22.7495 8.01546 22.75 8 22.75C7.98169 22.75 7.96353 22.7493 7.94555 22.7481C7.02806 22.7424 6.25306 22.7202 5.60825 22.6335C4.70814 22.5125 3.95027 22.2536 3.34835 21.6517C2.74643 21.0497 2.48754 20.2919 2.36652 19.3918C2.2704 18.6768 2.25356 17.8018 2.25062 16.75H2C1.58579 16.75 1.25 16.4142 1.25 16C1.25 15.5858 1.58579 15.25 2 15.25H2.25V12.75H2C1.58579 12.75 1.25 12.4142 1.25 12C1.25 11.5858 1.58579 11.25 2 11.25H2.25V8.75H2C1.58579 8.75 1.25 8.41421 1.25 8C1.25 7.58579 1.58579 7.25 2 7.25H2.25062C2.25356 6.19818 2.2704 5.32319 2.36652 4.60825C2.48754 3.70814 2.74643 2.95027 3.34835 2.34835C3.95027 1.74643 4.70814 1.48754 5.60825 1.36652C6.47522 1.24996 7.57754 1.24998 8.94513 1.25ZM3.75 8.75H4C4.41421 8.75 4.75 8.41421 4.75 8C4.75 7.58579 4.41421 7.25 4 7.25H3.75078C3.75398 6.2042 3.77029 5.42437 3.85315 4.80812C3.9518 4.07435 4.13225 3.68577 4.40901 3.40901C4.68577 3.13225 5.07434 2.9518 5.80812 2.85315C6.2098 2.79914 6.68097 2.77341 7.25 2.76115V21.2389C6.68097 21.2266 6.2098 21.2009 5.80812 21.1469C5.07434 21.0482 4.68577 20.8678 4.40901 20.591C4.13225 20.3142 3.9518 19.9257 3.85315 19.1919C3.77029 18.5756 3.75398 17.7958 3.75078 16.75H4C4.41421 16.75 4.75 16.4142 4.75 16C4.75 15.5858 4.41421 15.25 4 15.25H3.75V12.75H4C4.41421 12.75 4.75 12.4142 4.75 12C4.75 11.5858 4.41421 11.25 4 11.25H3.75V8.75ZM8.75 21.25C8.83184 21.25 8.91516 21.25 9 21.25H15C16.4354 21.25 17.4365 21.2484 18.1919 21.1469C18.9257 21.0482 19.3142 20.8678 19.591 20.591C19.8678 20.3142 20.0482 19.9257 20.1469 19.1919C20.2484 18.4365 20.25 17.4354 20.25 16V8C20.25 6.56458 20.2484 5.56347 20.1469 4.80812C20.0482 4.07435 19.8678 3.68577 19.591 3.40901C19.3142 3.13225 18.9257 2.9518 18.1919 2.85315C17.4365 2.75159 16.4354 2.75 15 2.75H9C8.91516 2.75 8.83184 2.75001 8.75 2.75004V21.25ZM10.75 6.5C10.75 6.08579 11.0858 5.75 11.5 5.75H16.5C16.9142 5.75 17.25 6.08579 17.25 6.5C17.25 6.91421 16.9142 7.25 16.5 7.25H11.5C11.0858 7.25 10.75 6.91421 10.75 6.5ZM10.75 10C10.75 9.58579 11.0858 9.25 11.5 9.25H16.5C16.9142 9.25 17.25 9.58579 17.25 10C17.25 10.4142 16.9142 10.75 16.5 10.75H11.5C11.0858 10.75 10.75 10.4142 10.75 10Z\" fill=\"currentColor\"/>","filled":"<path fill-rule=\"evenodd\" clip-rule=\"evenodd\" d=\"M8.75 2.0127V22L15 22C17.8284 22 19.2426 22 20.1213 21.1213C21 20.2426 21 18.8284 21 16V8C21 5.17157 21 3.75736 20.1213 2.87868C19.2426 2 17.8284 2 15 2H9L8.75 2.0127ZM10.75 6.5C10.75 6.08579 11.0858 5.75 11.5 5.75H16.5C16.9142 5.75 17.25 6.08579 17.25 6.5C17.25 6.91421 16.9142 7.25 16.5 7.25H11.5C11.0858 7.25 10.75 6.91421 10.75 6.5ZM10.75 10C10.75 9.58579 11.0858 9.25 11.5 9.25H16.5C16.9142 9.25 17.25 9.58579 17.25 10C17.25 10.4142 16.9142 10.75 16.5 10.75H11.5C11.0858 10.75 10.75 10.4142 10.75 10ZM3.0007 7.25C3.00753 4.91427 3.08136 3.676 3.87868 2.87868C4.55366 2.2037 5.54467 2.04722 7.25 2.01095V21.9891C5.54467 21.9528 4.55366 21.7963 3.87868 21.1213C3.08136 20.324 3.00753 19.0857 3.0007 16.75H4C4.41421 16.75 4.75 16.4142 4.75 16C4.75 15.5858 4.41421 15.25 4 15.25H3V12.75H4C4.41421 12.75 4.75 12.4142 4.75 12C4.75 11.5858 4.41421 11.25 4 11.25H3V8.75H4C4.41421 8.75 4.75 8.41421 4.75 8C4.75 7.58579 4.41421 7.25 4 7.25H3.0007ZM3.0007 7.25H2C1.58579 7.25 1.25 7.58579 1.25 8C1.25 8.41421 1.58579 8.75 2 8.75H3V8C3 7.73811 3 7.48834 3.0007 7.25ZM3 12.75H2C1.58579 12.75 1.25 12.4142 1.25 12C1.25 11.5858 1.58579 11.25 2 11.25H3V12.75ZM3 15.25H2C1.58579 15.25 1.25 15.5858 1.25 16C1.25 16.4142 1.58579 16.75 2 16.75H3.0007C3 16.5117 3 16.2619 3 16V15.25Z\" fill=\"currentColor\"/>"},"ai":{"outline":"<path fill-rule=\"evenodd\" clip-rule=\"evenodd\" d=\"M7.56739 1.25H16.4326C17.3851 1.24999 18.1456 1.24999 18.7599 1.30018C19.3899 1.35165 19.9318 1.45963 20.4295 1.71322C21.2292 2.12068 21.8793 2.77085 22.2868 3.57054C22.5404 4.06824 22.6484 4.61012 22.6998 5.24013C22.75 5.85439 22.75 6.61493 22.75 7.56737V13.4326C22.75 14.3851 22.75 15.1456 22.6998 15.7599C22.6484 16.3899 22.5404 16.9318 22.2868 17.4295C21.8793 18.2291 21.2292 18.8793 20.4295 19.2868C19.9318 19.5404 19.3899 19.6483 18.7599 19.6998C18.1456 19.75 17.3851 19.75 16.4326 19.75H7.32902C6.99209 19.75 6.92607 19.7534 6.86946 19.7649C6.80417 19.7781 6.74093 19.7999 6.6814 19.8298C6.6298 19.8558 6.57573 19.8938 6.31063 20.1018L3.73345 22.1234C3.54621 22.2703 3.36743 22.4106 3.21281 22.5107C3.06282 22.6078 2.81049 22.7541 2.49299 22.7523C2.114 22.7501 1.75643 22.5762 1.52084 22.2793C1.32348 22.0306 1.28281 21.7418 1.26663 21.5639C1.24995 21.3804 1.24997 21.1532 1.25 20.9152L1.25 7.56738C1.25 6.61494 1.24999 5.85439 1.30018 5.24013C1.35165 4.61012 1.45964 4.06824 1.71323 3.57054C2.12069 2.77085 2.77086 2.12068 3.57054 1.71322C4.06824 1.45963 4.61012 1.35165 5.24014 1.30018C5.8544 1.24999 6.61495 1.24999 7.56739 1.25ZM5.36229 2.79519C4.82503 2.83909 4.50253 2.92184 4.25153 3.04973C3.73409 3.31338 3.31339 3.73408 3.04974 4.25153C2.92185 4.50252 2.83909 4.82503 2.7952 5.36228C2.75059 5.90829 2.75 6.60753 2.75 7.59999V20.8857C2.75 20.9219 2.75002 20.9561 2.75006 20.9883C2.77547 20.9684 2.80237 20.9474 2.83086 20.925L5.38483 18.9216C5.3986 18.9108 5.41225 18.9 5.42579 18.8894C5.62717 18.7312 5.80482 18.5916 6.00792 18.4895C6.1865 18.3998 6.37623 18.3343 6.57211 18.2947C6.7949 18.2496 7.02082 18.2498 7.27692 18.25C7.29415 18.25 7.31151 18.25 7.32902 18.25H16.4C17.3925 18.25 18.0917 18.2494 18.6377 18.2048C19.175 18.1609 19.4975 18.0782 19.7485 17.9503C20.2659 17.6866 20.6866 17.2659 20.9503 16.7485C21.0782 16.4975 21.1609 16.175 21.2048 15.6377C21.2494 15.0917 21.25 14.3925 21.25 13.4V7.6C21.25 6.60753 21.2494 5.90829 21.2048 5.36228C21.1609 4.82503 21.0782 4.50252 20.9503 4.25153C20.6866 3.73408 20.2659 3.31338 19.7485 3.04973C19.4975 2.92184 19.175 2.83909 18.6377 2.79519C18.0917 2.75058 17.3925 2.75 16.4 2.75H7.6C6.60754 2.75 5.90829 2.75058 5.36229 2.79519Z\" fill=\"currentColor\"/>","filled":"<path d=\"M16.4326 1.25H7.56739C6.61495 1.24999 5.8544 1.24999 5.24014 1.30018C4.61012 1.35165 4.06824 1.45963 3.57054 1.71322C2.77086 2.12068 2.12069 2.77085 1.71323 3.57054C1.45964 4.06824 1.35165 4.61012 1.30018 5.24013C1.25 5.85435 1.25 6.61484 1.25 7.56719L1.25 20.9152C1.24997 21.1532 1.24995 21.3804 1.26663 21.5639C1.28281 21.7418 1.32348 22.0306 1.52085 22.2793C1.75643 22.5762 2.114 22.7502 2.49299 22.7523C2.81048 22.7541 3.06282 22.6078 3.21281 22.5107C3.36741 22.4106 3.54616 22.2704 3.73337 22.1235L6.31064 20.1018L6.31212 20.1006C6.57594 19.8937 6.62991 19.8557 6.6814 19.8298C6.74093 19.7999 6.80417 19.7781 6.86947 19.7649C6.92607 19.7534 6.99209 19.75 7.32902 19.75H16.4326C17.385 19.75 18.1456 19.75 18.7599 19.6998C19.3899 19.6483 19.9318 19.5404 20.4295 19.2868C21.2292 18.8793 21.8793 18.2291 22.2868 17.4295C22.5404 16.9318 22.6484 16.3899 22.6998 15.7599C22.75 15.1456 22.75 14.3851 22.75 13.4327V7.56737C22.75 6.61496 22.75 5.85438 22.6998 5.24013C22.6484 4.61012 22.5404 4.06824 22.2868 3.57054C21.8793 2.77085 21.2292 2.12068 20.4295 1.71322C19.9318 1.45963 19.3899 1.35165 18.7599 1.30018C18.1456 1.24999 17.3851 1.24999 16.4326 1.25Z\" fill=\"currentColor\"/>"},"settings":{"outline":"<path fill-rule=\"evenodd\" clip-rule=\"evenodd\" d=\"M12 8.25C9.92893 8.25 8.25 9.92893 8.25 12C8.25 14.0711 9.92893 15.75 12 15.75C14.0711 15.75 15.75 14.0711 15.75 12C15.75 9.92893 14.0711 8.25 12 8.25ZM9.75 12C9.75 10.7574 10.7574 9.75 12 9.75C13.2426 9.75 14.25 10.7574 14.25 12C14.25 13.2426 13.2426 14.25 12 14.25C10.7574 14.25 9.75 13.2426 9.75 12Z\" fill=\"currentColor\"/><path fill-rule=\"evenodd\" clip-rule=\"evenodd\" d=\"M12 1.25C11.2954 1.25 10.6519 1.44359 9.94858 1.77037C9.26808 2.08656 8.48039 2.55304 7.49457 3.13685L6.74148 3.58283C5.75533 4.16682 4.96771 4.63324 4.36076 5.07944C3.73315 5.54083 3.25177 6.01311 2.90334 6.63212C2.55548 7.25014 2.39841 7.91095 2.32306 8.69506C2.24999 9.45539 2.24999 10.3865 2.25 11.556V12.444C2.24999 13.6135 2.24999 14.5446 2.32306 15.3049C2.39841 16.0891 2.55548 16.7499 2.90334 17.3679C3.25177 17.9869 3.73315 18.4592 4.36076 18.9206C4.96771 19.3668 5.75533 19.8332 6.74148 20.4172L7.4946 20.8632C8.48038 21.447 9.2681 21.9135 9.94858 22.2296C10.6519 22.5564 11.2954 22.75 12 22.75C12.7046 22.75 13.3481 22.5564 14.0514 22.2296C14.7319 21.9134 15.5196 21.447 16.5054 20.8632L17.2585 20.4172C18.2446 19.8332 19.0323 19.3668 19.6392 18.9206C20.2669 18.4592 20.7482 17.9869 21.0967 17.3679C21.4445 16.7499 21.6016 16.0891 21.6769 15.3049C21.75 14.5446 21.75 13.6135 21.75 12.4441V11.556C21.75 10.3866 21.75 9.45538 21.6769 8.69506C21.6016 7.91095 21.4445 7.25014 21.0967 6.63212C20.7482 6.01311 20.2669 5.54083 19.6392 5.07944C19.0323 4.63324 18.2447 4.16683 17.2585 3.58285L16.5054 3.13685C15.5196 2.55303 14.7319 2.08656 14.0514 1.77037C13.3481 1.44359 12.7046 1.25 12 1.25ZM8.22524 4.44744C9.25238 3.83917 9.97606 3.41161 10.5807 3.13069C11.1702 2.85676 11.5907 2.75 12 2.75C12.4093 2.75 12.8298 2.85676 13.4193 3.13069C14.0239 3.41161 14.7476 3.83917 15.7748 4.44744L16.4609 4.85379C17.4879 5.46197 18.2109 5.89115 18.7508 6.288C19.2767 6.67467 19.581 6.99746 19.7895 7.36788C19.9986 7.73929 20.1199 8.1739 20.1838 8.83855C20.2492 9.51884 20.25 10.378 20.25 11.5937V12.4063C20.25 13.622 20.2492 14.4812 20.1838 15.1614C20.1199 15.8261 19.9986 16.2607 19.7895 16.6321C19.581 17.0025 19.2767 17.3253 18.7508 17.712C18.2109 18.1089 17.4879 18.538 16.4609 19.1462L15.7748 19.5526C14.7476 20.1608 14.0239 20.5884 13.4193 20.8693C12.8298 21.1432 12.4093 21.25 12 21.25C11.5907 21.25 11.1702 21.1432 10.5807 20.8693C9.97606 20.5884 9.25238 20.1608 8.22524 19.5526L7.53909 19.1462C6.5121 18.538 5.78906 18.1089 5.24923 17.712C4.72326 17.3253 4.419 17.0025 4.2105 16.6321C4.00145 16.2607 3.88005 15.8261 3.81618 15.1614C3.7508 14.4812 3.75 13.622 3.75 12.4063V11.5937C3.75 10.378 3.7508 9.51884 3.81618 8.83855C3.88005 8.1739 4.00145 7.73929 4.2105 7.36788C4.419 6.99746 4.72326 6.67467 5.24923 6.288C5.78906 5.89115 6.5121 5.46197 7.53909 4.85379L8.22524 4.44744Z\" fill=\"currentColor\"/>","filled":"<path fill-rule=\"evenodd\" clip-rule=\"evenodd\" d=\"M12.4277 2C11.3139 2 10.2995 2.6007 8.27081 3.80211L7.58466 4.20846C5.55594 5.40987 4.54158 6.01057 3.98466 7C3.42773 7.98943 3.42773 9.19084 3.42773 11.5937V12.4063C3.42773 14.8092 3.42773 16.0106 3.98466 17C4.54158 17.9894 5.55594 18.5901 7.58466 19.7915L8.27081 20.1979C10.2995 21.3993 11.3139 22 12.4277 22C13.5416 22 14.5559 21.3993 16.5847 20.1979L17.2708 19.7915C19.2995 18.5901 20.3139 17.9894 20.8708 17C21.4277 16.0106 21.4277 14.8092 21.4277 12.4063V11.5937C21.4277 9.19084 21.4277 7.98943 20.8708 7C20.3139 6.01057 19.2995 5.40987 17.2708 4.20846L16.5847 3.80211C14.5559 2.6007 13.5416 2 12.4277 2ZM8.67773 12C8.67773 9.92893 10.3567 8.25 12.4277 8.25C14.4988 8.25 16.1777 9.92893 16.1777 12C16.1777 14.0711 14.4988 15.75 12.4277 15.75C10.3567 15.75 8.67773 14.0711 8.67773 12Z\" fill=\"currentColor\"/>"},"score":{"outline":"<path fill=\"currentColor\" d=\"M5 3h2v18H5zM11 7h2v14h-2zM17 11h2v10h-2z\"/>","filled":"<path fill=\"currentColor\" d=\"M4 3h4v18H4zM10 7h4v14h-4zM16 11h4v10h-4z\"/>"}};

		function icon(name) {
			return function PageIcon({ size, className }) {
				const edge = size || 20;
				const set = ICON_SETS[name];
				return h("svg", {
					width: edge, height: edge, viewBox: "0 0 24 24", fill: "none",
					className: "edu-nav-icon" + (className ? " " + className : ""),
					"aria-hidden": "true",
				},
					h("g", { className: "edu-icon-outline", dangerouslySetInnerHTML: { __html: set.outline } }),
					h("g", { className: "edu-icon-filled", dangerouslySetInnerHTML: { __html: set.filled } }));
			};
		}

		function iconMarkup(name, size) {
			const set = ICON_SETS[name];
			const edge = size || 20;
			return '<svg width="' + edge + '" height="' + edge + '" viewBox="0 0 24 24" fill="none" class="edu-nav-icon edu-ai-icon" aria-hidden="true">' +
				'<g class="edu-icon-outline">' + set.outline + '</g>' +
				'<g class="edu-icon-filled">' + set.filled + '</g></svg>';
		}

		const ICONS = {
			todo: icon("todo"), lesson: icon("lesson"), homework: icon("homework"),
			student: icon("student"), knowledge: icon("knowledge"), meeting: icon("meeting"), cocreate: icon("lesson"),
			score: icon("score"),
			settings: icon("settings"),
		}

		function closeTeacherWindow() {
			const tauriWindow = window.__TAURI__ && window.__TAURI__.window;
			try {
				if (tauriWindow && tauriWindow.getCurrentWindow) {
					tauriWindow.getCurrentWindow().close();
					return;
				}
			} catch { /* fall through to window.close */ }
			window.close();
		}

		function CloudPanel() {
			const [open, setOpen] = useState(false);
			const [placement, setPlacement] = useState(null);
			const [identity, setIdentity] = useState({ name: "", school: "" });
			const buttonRef = React.useRef(null);
			const panelRef = React.useRef(null);

			useEffect(() => {
				let alive = true;
				api("GET", "/edu/api/whoami")
					.then((data) => {
						if (!alive || !data) return;
						setIdentity({ name: String((data.teacher && data.teacher.name) || ""), school: String((data.school && data.school.name) || "") });
					})
					.catch(() => { /* 未登录时保留“账户” */ });
				return () => { alive = false; };
			}, []);

			useEffect(() => {
				if (!open) return undefined;
				const onPointer = (event) => {
					if (panelRef.current && panelRef.current.contains(event.target)) return;
					if (buttonRef.current && buttonRef.current.contains(event.target)) return;
					setOpen(false);
				};
				const onKey = (event) => { if (event.key === "Escape") setOpen(false); };
				document.addEventListener("mousedown", onPointer, true);
				window.addEventListener("keydown", onKey);
				return () => {
					document.removeEventListener("mousedown", onPointer, true);
					window.removeEventListener("keydown", onKey);
				};
			}, [open]);

			const toggle = () => {
				const next = !open;
				if (next && buttonRef.current) {
					const rect = buttonRef.current.getBoundingClientRect();
					setPlacement({ left: Math.max(8, Math.round(rect.left)), bottom: Math.round(window.innerHeight - rect.top + 8) });
				}
				setOpen(next);
			};

			const leave = async () => {
				setOpen(false);
				try { await api("POST", "/edu/api/auth/logout", {}); } catch { /* 本地仍然回到登录页 */ }
				location.href = "http://127.0.0.1:8812/?logout=1";
			};

			const menu = open && placement
				? h("div", { ref: panelRef, className: "edu-popover edu-account-menu", role: "menu", "aria-label": "账户", style: { left: placement.left + "px", bottom: placement.bottom + "px" } },
					h("div", { className: "edu-account-menu-head" },
						h("span", { className: "edu-account-avatar" }, identity.name ? identity.name.slice(0, 1) : "师"),
						h("span", { className: "edu-account-menu-copy" },
							h("strong", null, identity.name || "账户"),
							h("span", null, identity.school || "校内中心"))),
					h("div", { className: "edu-account-menu-rule" }),
					h("button", { type: "button", className: "edu-account-menu-item edu-account-menu-danger", role: "menuitem", onClick: leave }, "退出登录"))
				: null;
			const panel = menu ? ReactDOM.createPortal(menu, document.body) : null;

			return h("div", { style: { display: "inline-flex" } },
				h("button", { ref: buttonRef, type: "button", className: "edu-cloud-trigger edu-account-trigger", title: "账户", "aria-expanded": open ? "true" : "false", "aria-haspopup": "menu", onClick: toggle },
					h("span", { className: "edu-account-avatar" }, identity.name ? identity.name.slice(0, 1) : "师"),
					h("span", { className: "edu-account-copy" },
						h("span", { className: "edu-account-name" }, identity.name || "账户"),
						h("span", { className: "edu-account-school" }, identity.school || "校内中心"))),
				panel);
		}

		function startNewChat() {
			try {
				if (services && services.uiWorkspace && typeof services.uiWorkspace.startSession === "function") {
					services.uiWorkspace.startSession(undefined, {});
					return;
				}
				if (services && services.sessions) services.sessions.create({});
			} catch (error) { toast(error.message || "暂时无法新建对话"); }
		}

		function NotificationEntry() {
			const [open, setOpen] = useState(false);
			const [placement, setPlacement] = useState(null);
			const [state, setState] = useState({ status: "idle" });
			const [unread, setUnread] = useState(false);
			const buttonRef = React.useRef(null);
			const panelRef = React.useRef(null);

			useEffect(() => {
				let alive = true;
				api("GET", "/edu/api/events?unread=true&limit=20")
					.then((data) => {
						if (!alive) return;
						setUnread(((data && data.items) || []).length > 0);
					})
					.catch(() => { /* 离线时保留无角标 */ });
				return () => { alive = false; };
			}, []);

			const markEventsRead = async () => {
				try {
					const data = await api("GET", "/edu/api/events?unread=true&limit=50");
					const items = (data && data.items) || [];
					await Promise.all(items.map((item) => api("POST", "/edu/api/events/" + item.id + "/read", {})));
					setUnread(false);
				} catch (ignored) { /* 通知读取失败不阻断面板 */ }
			};

			useEffect(() => {
				if (!open) return undefined;
				let alive = true;
				setState({ status: "loading" });
				Promise.all([api("GET", "/edu/api/workflow/todos?limit=3"), api("GET", "/edu/api/org/my-week?days=1")])
					.then(([todos, week]) => { if (alive) setState({ status: "ready", todos: todos.items || [], days: week.days || [] }); })
					.catch((error) => { if (alive) setState({ status: "error", message: error.message }); });
				const onPointer = (event) => {
					if (panelRef.current && panelRef.current.contains(event.target)) return;
					if (buttonRef.current && buttonRef.current.contains(event.target)) return;
					setOpen(false);
				};
				const onKey = (event) => { if (event.key === "Escape") setOpen(false); };
				document.addEventListener("mousedown", onPointer, true);
				window.addEventListener("keydown", onKey);
				return () => {
					alive = false;
					document.removeEventListener("mousedown", onPointer, true);
					window.removeEventListener("keydown", onKey);
				};
			}, [open]);

			const toggle = () => {
				const next = !open;
				if (next && buttonRef.current) {
					const rect = buttonRef.current.getBoundingClientRect();
					setPlacement({ left: Math.max(8, Math.round(rect.left)), bottom: Math.round(window.innerHeight - rect.top + 8) });
					if (unread) void markEventsRead();
				}
				setOpen(next);
			};

			const day = state.days && state.days[0];
			const daySlots = [];
			if (day) {
				const seenPeriods = new Set();
				for (const slot of day.slots) {
					if (seenPeriods.has(slot.period)) continue;
					seenPeriods.add(slot.period);
					daySlots.push(slot);
				}
			}
			const popover = open && placement
				? h("div", { ref: panelRef, className: "edu-popover edu-notify-panel", role: "dialog", "aria-label": "待办与今天的课", style: { left: placement.left + "px", bottom: placement.bottom + "px" } },
					state.status === "loading" ? h("p", { className: "edu-meta" }, "加载中…") : null,
					state.status === "error" ? h("p", { className: "edu-error" }, state.message) : null,
					state.status === "ready" ? h("div", null,
						h("div", { className: "edu-notify-head" }, h("strong", null, "待办"), h("span", null, "最近 3 条")),
						state.todos.length
							? h("ul", { className: "edu-notify-list" }, state.todos.map((item) => h("li", { key: item.id }, item.title)))
							: h("p", { className: "edu-meta" }, "暂无待办"),
						h("div", { className: "edu-notify-head" }, h("strong", null, day ? day.label : "今天"), h("span", null, daySlots.length + " 节课")),
						daySlots.length
							? h("ol", { className: "edu-notify-day" }, daySlots.slice(0, 5).map((slot) => h("li", { key: slot.period }, h("span", null, "第 " + slot.period + " 节"), h("b", null, slot.subject || "未排课"))))
							: h("p", { className: "edu-meta" }, "今天没有课"))
					: null)
				: null;
			const panel = popover ? ReactDOM.createPortal(popover, document.body) : null;

			return h("div", { className: "edu-notification-wrap" },
				h("button", { ref: buttonRef, type: "button", className: "edu-footer-icon", title: "待办与今天的课", "aria-label": "待办与今天的课", "aria-expanded": open ? "true" : "false", onClick: toggle },
					h("svg", { width: "17", height: "17", viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: "1.7" },
						h("path", { d: "M12 4a6 6 0 0 0-6 6v3.2L4.5 17h15L18 13.2V10a6 6 0 0 0-6-6z" }),
						h("path", { d: "M10 19a2 2 0 0 0 4 0" })),
					unread ? h("span", { className: "edu-notify-badge", "aria-label": "有未完成待办" }) : null),
				panel);
		}

		function ensureAiSection() {
			if (!document || !document.body) return;
			const region = document.querySelector(".hHd-Xa_regionArea");
			const workspace = region && region.querySelector(".bhn1Oq_root");
			if (!region || !workspace) return;
			workspace.classList.add("edu-ai-children");
			if (document.getElementById("edu-ai-section")) return;
			const section = document.createElement("div");
			section.id = "edu-ai-section";
			section.className = "edu-ai-section";
			section.innerHTML = [
				'<button type="button" class="edu-ai-nav" aria-label="自由问答">' + iconMarkup("ai", 21) + '<span>自由问答</span></button>',
				'<div class="edu-session-head"><span>会话</span><button type="button" class="edu-new-chat" title="新建会话" aria-label="新建会话">+</button></div>',
			].join("");
			workspace.parentElement.insertBefore(section, workspace);
			workspace.classList.add("edu-ai-children");
			section.querySelector(".edu-ai-nav").addEventListener("click", () => {
				if (document.body) document.body.dataset.eduFreeChat = "1";
				const first = workspace.querySelector(".YDXeBa_sessionRow");
				if (first) first.click();
				else startNewChat();
			});
			section.querySelector(".edu-new-chat").addEventListener("click", () => {
				if (document.body) document.body.dataset.eduFreeChat = "1";
				startNewChat();
			});
		}

		function toast(message) {
			const text = String(message || "").trim();
			if (!text) return;
			const el = document.createElement("div");
			el.className = "edu-toast";
			el.textContent = text.length > 40 ? text.slice(0, 40) + "…" : text;
			document.body.appendChild(el);
			requestAnimationFrame(() => el.classList.add("show"));
			setTimeout(() => {
				el.classList.remove("show");
				setTimeout(() => el.remove(), 220);
			}, 1700);
		}

		function sidebarExpandIcon(Component) {
			return function SidebarExpandIcon(props) {
				const expand = () => {
					if (document.querySelector("[data-sidebar-collapsed]") && services.layout) services.layout.toggleSidebar();
				};
				return h("span", { style: { display: "inline-flex" }, onPointerDown: expand }, h(Component, props));
			};
		}

		function ensureShellChrome() {
			if (!document || !document.body || document.getElementById("edu-titlebar")) return;
			const tauriWindow = window.__TAURI__ && window.__TAURI__.window;
			if (!tauriWindow || typeof tauriWindow.getCurrentWindow !== "function") return;
			document.documentElement.classList.add("edu-frameless");

			const bar = document.createElement("div");
			bar.id = "edu-titlebar";
			bar.setAttribute("data-tauri-drag-region", "");
			bar.innerHTML = [
				'<div class="etb-menus"><button type="button" class="etb-menu-btn" data-menu="app">应用</button><button type="button" class="etb-menu-btn" data-menu="edit">编辑</button></div>',
				'<div class="etb-drag" data-tauri-drag-region></div>',
				'<div class="etb-win">',
				'<button type="button" data-win="minimize" aria-label="最小化"><svg width="12" height="12" viewBox="0 0 12 12"><path d="M2 6h8" stroke="currentColor" stroke-width="1.2"/></svg></button>',
				'<button type="button" data-win="maximize" aria-label="最大化"><svg width="12" height="12" viewBox="0 0 12 12"><rect x="2" y="2" width="8" height="8" rx="1" fill="none" stroke="currentColor" stroke-width="1.1"/></svg></button>',
				'<button type="button" data-win="close" aria-label="关闭"><svg width="12" height="12" viewBox="0 0 12 12"><path d="M2.5 2.5l7 7M9.5 2.5l-7 7" stroke="currentColor" stroke-width="1.2"/></svg></button>',
				'</div>',
			].join("");
			document.body.appendChild(bar);

			const getWindow = () => {
				try { return tauriWindow.getCurrentWindow(); } catch { return null; }
			};
			const winAction = async (action) => {
				const win = getWindow();
				if (win && typeof win[action] === "function") {
					try { await win[action](); return; } catch { /* 授权或平台不支持时退回浏览器行为 */ }
				}
				if (action === "close") window.close();
			};

			let popover = null;
			bar.addEventListener("mousedown", (event) => {
				if (event.button !== 0 || event.target.closest("button")) return;
				const win = getWindow();
				if (win && typeof win.startDragging === "function") {
					event.preventDefault();
					win.startDragging();
				}
			});
			const closePopover = () => {
				if (popover) { popover.remove(); popover = null; }
			};
			const openPopover = (anchor, items) => {
				closePopover();
				popover = document.createElement("div");
				popover.className = "etb-popover";
				for (const [label, run] of items) {
					const item = document.createElement("button");
					item.type = "button";
					item.textContent = label;
					item.addEventListener("click", () => { closePopover(); run(); });
					popover.appendChild(item);
				}
				document.body.appendChild(popover);
				const rect = anchor.getBoundingClientRect();
				popover.style.left = Math.round(rect.left) + "px";
				popover.style.top = Math.round(rect.bottom + 4) + "px";
			};

			bar.querySelectorAll("[data-win]").forEach((button) => {
				button.addEventListener("click", (event) => {
					event.stopPropagation();
					winAction(button.dataset.win === "maximize" ? "toggleMaximize" : button.dataset.win);
				});
			});
			bar.querySelectorAll("[data-menu]").forEach((button) => {
				button.addEventListener("click", (event) => {
					event.stopPropagation();
					if (popover) { closePopover(); return; }
					if (button.dataset.menu === "app") {
						openPopover(button, [
							["关于教师工作台", () => alert("meansfuture HARNESS\n教师工作台 0.1.0")],
							["退出", () => winAction("close")],
						]);
					} else {
						openPopover(button, [
							["撤销", () => document.execCommand("undo")],
							["重做", () => document.execCommand("redo")],
							["剪切", () => document.execCommand("cut")],
							["复制", () => document.execCommand("copy")],
							["粘贴", () => document.execCommand("paste")],
							["全选", () => document.execCommand("selectAll")],
						]);
					}
				});
			});
			bar.addEventListener("dblclick", (event) => {
				if (event.target.closest("button")) return;
				winAction("toggleMaximize");
			});
			document.addEventListener("mousedown", (event) => {
				if (!popover) return;
				if (popover.contains(event.target)) return;
				if (event.target.closest && event.target.closest("[data-menu]")) return;
				closePopover();
			}, true);
			document.addEventListener("keydown", (event) => { if (event.key === "Escape") closePopover(); });
		}

		/** 共享 hover label：把教师工作台内的原生 title 统一成 500ms/400ms 的可控提示。 */
		function installHoverTips() {
			if (typeof window === "undefined" || typeof document === "undefined" || window.__eduHoverTipsInstalled) return;
			window.__eduHoverTipsInstalled = true;
			const tip = document.createElement("div");
			if (!tip || typeof tip.setAttribute !== "function" || !tip.style) return;
			tip.id = "edu-hover-tip";
			tip.setAttribute("role", "tooltip");
			tip.style.cssText = "position:fixed;z-index:2147483646;max-width:280px;padding:6px 8px;border-radius:8px;background:#171717;color:#fff;font-size:12px;line-height:1.4;box-shadow:0 8px 24px rgba(0,0,0,.18);opacity:0;transform:translateY(2px);pointer-events:none;transition:opacity 60ms ease,transform 60ms ease;";
			document.body.appendChild(tip);
			let openTimer = 0;
			let hideTimer = 0;
			let touchTimer = 0;
			let active = null;
			let pending = null;
			let lastHide = 0;
			const isTeacherNode = (node) => {
				if (!node || node.nodeType !== 1) return false;
				const cls = typeof node.className === "string" ? node.className : (node.getAttribute("class") || "");
				return !!node.closest(".edu-page, .edu-notify-center, .edu-cloud-panel, .edu-session-head, .edu-brand, .edu-footer-icon, .edu-cloud-trigger, .edu-preview-modal, [class*='classroom-'], [class*='hw-']") || /(^|\s)(edu-|hw-|classroom-|dr-|modal-|btn)/.test(cls);
			};
			const convertTitle = (node) => {
				if (!node || node.nodeType !== 1 || !node.getAttribute) return;
				const title = (node.getAttribute("title") || "").trim();
				if (!title || !isTeacherNode(node)) return;
				if (!node.getAttribute("data-edu-tip")) node.setAttribute("data-edu-tip", title);
				node.removeAttribute("title");
			};
			const triggerOf = (event) => {
				let node = event.target;
				if (node && node.nodeType !== 1) node = node.parentElement;
				if (!node || !node.closest) return null;
				const raw = node.closest("[title]");
				if (raw) convertTitle(raw);
				return node.closest("[data-edu-tip]");
			};
			const place = (node) => {
				const rect = node.getBoundingClientRect();
				const width = tip.offsetWidth || 180;
				const height = tip.offsetHeight || 28;
				const left = Math.max(8, Math.min(window.innerWidth - width - 8, rect.left + rect.width / 2 - width / 2));
				let top = rect.bottom + 8;
				if (top + height > window.innerHeight - 8) top = Math.max(8, rect.top - height - 8);
				tip.style.left = Math.round(left) + "px";
				tip.style.top = Math.round(top) + "px";
			};
			const hide = () => {
				clearTimeout(openTimer);
				clearTimeout(hideTimer);
				openTimer = 0;
				hideTimer = 0;
				if (active && active.removeAttribute) active.removeAttribute("aria-describedby");
				active = null;
				pending = null;
				lastHide = Date.now();
				tip.classList.remove("on");
				tip.style.transitionDuration = "60ms";
			};
			const show = (node) => {
				clearTimeout(openTimer);
				clearTimeout(hideTimer);
				openTimer = 0;
				hideTimer = 0;
				if (!node || !node.getAttribute("data-edu-tip")) return;
				const text = node.getAttribute("data-edu-tip");
				if (active && active !== node && active.removeAttribute) active.removeAttribute("aria-describedby");
				active = node;
				pending = null;
				node.setAttribute("aria-describedby", tip.id);
				tip.textContent = text;
				place(node);
				tip.style.transitionDuration = "140ms";
				tip.classList.add("on");
			};
			const schedule = (node, immediate) => {
				if (!node || node === active) return;
				clearTimeout(openTimer);
				clearTimeout(hideTimer);
				pending = node;
				if (immediate || active || Date.now() - lastHide < HOVER_TIMING.labelSkip) show(node);
				else openTimer = setTimeout(() => show(node), HOVER_TIMING.labelOpen);
			};
			const attach = (root) => {
				if (!root || !root.querySelectorAll) return;
				root.querySelectorAll("[title]").forEach(convertTitle);
			};
			attach(document);
			if (typeof MutationObserver === "function") {
				new MutationObserver((mutations) => {
					for (const mutation of mutations) {
						if (mutation.type === "attributes") convertTitle(mutation.target);
						else attach(mutation.target);
					}
				}).observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["title"] });
			}
			document.addEventListener("mouseover", (event) => {
				const node = triggerOf(event);
				if (!node) return;
				if (event.relatedTarget && node.contains(event.relatedTarget)) return;
				schedule(node, false);
			}, true);
			document.addEventListener("mouseout", (event) => {
				const node = triggerOf(event);
				if (!node || event.relatedTarget && node.contains(event.relatedTarget)) return;
				if (node !== active && node !== pending) return;
				clearTimeout(openTimer);
				openTimer = 0;
				pending = null;
				if (node === active) {
					clearTimeout(hideTimer);
					hideTimer = setTimeout(hide, HOVER_TIMING.labelClose);
				}
			}, true);
			document.addEventListener("focusin", (event) => {
				const node = triggerOf(event);
				if (node) schedule(node, true);
			}, true);
			document.addEventListener("focusout", (event) => {
				const node = triggerOf(event);
				if (node && node === active) { clearTimeout(hideTimer); hideTimer = setTimeout(hide, HOVER_TIMING.labelClose); }
			}, true);
			document.addEventListener("keydown", (event) => {
				if (event.key === "Escape") hide();
			}, true);
			document.addEventListener("mousedown", (event) => {
				const node = triggerOf(event);
				if (node && node === active) hide();
			}, true);
			document.addEventListener("pointerdown", (event) => {
				if (event.pointerType !== "touch") return;
				const node = triggerOf(event);
				if (!node) return;
				clearTimeout(touchTimer);
				touchTimer = setTimeout(() => schedule(node, true), 500);
			}, true);
			document.addEventListener("pointerup", () => { clearTimeout(touchTimer); touchTimer = 0; }, true);
		}

		/** 作业报告 hover preview：900ms 打开、400ms 关闭宽限，与 card/label 共用同一套时间常量。 */
		function installHoverPreviews() {
			if (typeof window === "undefined" || typeof document === "undefined" || !document.body || window.__eduHoverPreviewsInstalled) return;
			window.__eduHoverPreviewsInstalled = true;
			let openNode = null;
			let openTimer = 0;
			let closeTimer = 0;
			let switchTimer = 0;
			let pending = null;
			const previewOf = (node) => {
				if (!node || !node.children) return null;
				for (const child of node.children) if (child.classList && child.classList.contains("hw-drill-preview")) return child;
				return null;
			};
			const clear = (key) => {
				if (key === "open") { clearTimeout(openTimer); openTimer = 0; }
				if (key === "close") { clearTimeout(closeTimer); closeTimer = 0; }
				if (key === "switch") { clearTimeout(switchTimer); switchTimer = 0; }
			};
			const close = () => {
				clear("open"); clear("close"); clear("switch");
				if (openNode) {
					openNode.classList.remove("is-preview-open");
					const preview = previewOf(openNode);
					if (preview) preview.setAttribute("aria-hidden", "true");
				}
				openNode = null;
				pending = null;
			};
			const open = (node) => {
				if (!node) return;
				clear("open"); clear("switch");
				if (openNode && openNode !== node) {
					openNode.classList.remove("is-preview-open");
					const previous = previewOf(openNode);
					if (previous) previous.setAttribute("aria-hidden", "true");
				}
				openNode = node;
				node.classList.add("is-preview-open");
				const preview = previewOf(node);
				if (preview) preview.setAttribute("aria-hidden", "false");
			};
			const showAfter = (node, delay) => {
				clear("open");
				pending = node;
				openTimer = setTimeout(() => open(node), delay);
			};
			const schedule = (node, immediate) => {
				if (!node || node === openNode) return;
				clear("open"); clear("close");
				pending = node;
				if (immediate) { open(node); return; }
				if (openNode) {
					clear("switch");
					switchTimer = setTimeout(() => { if (openNode && pending === node) open(node); }, HOVER_TIMING.swap);
					return;
				}
				showAfter(node, HOVER_TIMING.previewOpen);
			};
			const leave = (node) => {
				clear("open"); clear("switch");
				pending = null;
				if (openNode) {
					clear("close");
					closeTimer = setTimeout(close, HOVER_TIMING.previewClose);
				}
			};
			const drillOf = (event) => {
				let node = event.target;
				if (node && node.nodeType !== 1) node = node.parentElement;
				return node && node.closest ? node.closest(".hw-drill") : null;
			};
			document.addEventListener("mouseover", (event) => {
				const node = drillOf(event);
				if (!node || node.contains(event.relatedTarget)) return;
				schedule(node, false);
			}, true);
			document.addEventListener("mouseout", (event) => {
				const node = drillOf(event);
				if (!node || node.contains(event.relatedTarget)) return;
				leave(node);
			}, true);
			document.addEventListener("focusin", (event) => {
				const node = drillOf(event);
				if (node) schedule(node, true);
			}, true);
			document.addEventListener("focusout", (event) => {
				const node = drillOf(event);
				if (node) leave(node);
			}, true);
			document.addEventListener("mousedown", (event) => {
				const node = drillOf(event);
				if (node) close();
			}, true);
			document.addEventListener("keydown", (event) => {
				if (event.key === "Escape") close();
			}, true);
		}

		function installMotion() {
			if (window.__eduMotionInstalled) return;
			if (!document || typeof document.addEventListener !== "function") return;
			window.__eduMotionInstalled = true;
			const reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
			let previewTrigger = null;
			let lastPreviewOrigin = null;
			let activeCard = null;

			const resetTilt = (card) => {
				if (!card) return;
				card.style.setProperty("--edu-rx", "0deg");
				card.style.setProperty("--edu-ry", "0deg");
			};

			document.addEventListener("pointermove", (event) => {
				if (reduceMotion) return;
				const target = event.target;
				const card = target && target.closest ? target.closest(".edu-card:not(.edu-preview-modal):not(:has(.edu-progress)), .edu-knowledge-hero, .edu-meeting-block, .edu-meeting-card, .edu-recording-error, .edu-knowledge-cta, .edu-scene-card") : null;
				if (!card || !card.closest(".edu-page")) {
					resetTilt(activeCard);
					activeCard = null;
					return;
				}
				if (activeCard !== card) {
					resetTilt(activeCard);
					activeCard = card;
				}
				const rect = card.getBoundingClientRect();
				if (!rect.width || !rect.height) return;
				const x = Math.min(1, Math.max(0, (event.clientX - rect.left) / rect.width));
				const y = Math.min(1, Math.max(0, (event.clientY - rect.top) / rect.height));
				card.style.setProperty("--edu-ry", ((x - 0.5) * 3.2).toFixed(2) + "deg");
				card.style.setProperty("--edu-rx", ((0.5 - y) * 3.2).toFixed(2) + "deg");
			}, { passive: true });

			document.addEventListener("pointerout", (event) => {
				if (!activeCard || !event.relatedTarget || activeCard.contains(event.relatedTarget)) return;
				resetTilt(activeCard);
				activeCard = null;
			}, true);

			const animateModal = (modal) => {
				if (reduceMotion) return;
				const target = previewTrigger || modal.getBoundingClientRect();
				lastPreviewOrigin = target;
				const rect = modal.getBoundingClientRect();
				if (!rect.width || !rect.height) return;
				const fromX = (target.left + target.width / 2) - (rect.left + rect.width / 2);
				const fromY = (target.top + target.height / 2) - (rect.top + rect.height / 2);
				const scaleX = Math.max(0.16, target.width / rect.width);
				const scaleY = Math.max(0.16, target.height / rect.height);
				modal.animate([
					{ transform: `translate(-50%,-50%) translate(${fromX}px,${fromY}px) scale(${scaleX},${scaleY})`, opacity: 0.25 },
					{ transform: "translate(-50%,-50%) translate(0,0) scale(1)", opacity: 1 },
				], { duration: 340, easing: "cubic-bezier(.22,1,.36,1)" });
				previewTrigger = null;
			};

			document.addEventListener("click", (event) => {
				if (window.__eduClosingModal) return;
				const button = event.target && event.target.closest ? event.target.closest(".edu-preview-modal button") : null;
				if (!button || (button.textContent || "").trim() !== "关闭") return;
				const modal = button.closest(".edu-preview-modal");
				if (!modal || reduceMotion || !lastPreviewOrigin) return;
				event.preventDefault();
				event.stopImmediatePropagation();
				const rect = modal.getBoundingClientRect();
				const target = lastPreviewOrigin;
				const toX = (target.left + target.width / 2) - (rect.left + rect.width / 2);
				const toY = (target.top + target.height / 2) - (rect.top + rect.height / 2);
				const scaleX = Math.max(0.16, target.width / rect.width);
				const scaleY = Math.max(0.16, target.height / rect.height);
				const finish = () => {
					window.__eduClosingModal = true;
					button.click();
					setTimeout(() => { window.__eduClosingModal = false; }, 0);
				};
				const animation = modal.animate([
					{ transform: "translate(-50%,-50%) translate(0,0) scale(1)", opacity: 1 },
					{ transform: `translate(-50%,-50%) translate(${toX}px,${toY}px) scale(${scaleX},${scaleY})`, opacity: 0.15 },
				], { duration: 240, easing: "cubic-bezier(.4,0,.2,1)" });
				animation.finished.then(finish, finish);
			}, true);

			const observer = new MutationObserver((records) => {
				for (const record of records) {
					for (const node of record.addedNodes) {
						if (node.nodeType !== 1) continue;
						if (node.classList && node.classList.contains("edu-preview-modal")) animateModal(node);
					}
				}
			});
			if (document.body) observer.observe(document.body, { childList: true, subtree: true });

			let capsuleFrame = 0;
			const syncCapsule = () => {
				const root = document.querySelector('[data-slot="sidebar"] .hHd-Xa_root');
				if (!root) return;
				let capsule = root.querySelector(":scope > .edu-sidebar-capsule");
				if (!capsule) {
					capsule = document.createElement("span");
					capsule.className = "edu-sidebar-capsule";
					root.prepend(capsule);
				}
				const active = root.querySelector(".hHd-Xa_panelRow.hHd-Xa_panelActive") || root.querySelector('.hHd-Xa_panelRow[data-active="true"]');
				if (!active) { capsule.style.opacity = "0"; return; }
				const rootRect = root.getBoundingClientRect();
				const activeRect = active.getBoundingClientRect();
				const previousTop = capsule.dataset.top || "";
				capsule.style.top = (activeRect.top - rootRect.top) + "px";
				capsule.style.left = (activeRect.left - rootRect.left) + "px";
				capsule.style.width = activeRect.width + "px";
				capsule.style.height = activeRect.height + "px";
				capsule.style.opacity = "1";
				const top = String(Math.round(activeRect.top - rootRect.top));
				if (previousTop && previousTop !== top && !reduceMotion) {
					capsule.animate([
						{ transform: "scaleX(1)" },
						{ transform: "scaleX(1.05)" },
						{ transform: "scaleX(1)" },
					], { duration: 360, easing: "cubic-bezier(.22,1,.36,1)" });
				}
				capsule.dataset.top = top;
			};
			const scheduleCapsule = () => {
				if (capsuleFrame) return;
				capsuleFrame = requestAnimationFrame(() => { capsuleFrame = 0; syncCapsule(); });
			};
			if (window.MutationObserver && document.body) {
				new MutationObserver(scheduleCapsule).observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["class", "data-sidebar-collapsed"] });
			}
			window.addEventListener("resize", scheduleCapsule);
			scheduleCapsule();
		}

		function installFileContextMenu(ctx) {
			if (!ctx.contextMenus) return;
			const icon = (path) => function EduMenuIcon() {
				return h("svg", { width: 16, height: 16, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 1.6, strokeLinejoin: "round" },
					h("path", { d: path }));
			};
			const wpsIcon = function EduWpsIcon() { return h("span", { className: "edu-wps-mark" }, "W"); };
			if (ctx.slots && ctx.slots.inject) {
				ctx.slots.inject("contextMenu.icon", function* () {
					for (const [key, component] of Object.entries({
						"edu.file.sidebar": icon("M4 5h16v14H4zM9 5v14"),
						"edu.file.float": icon("M8 5h11v11H8zM5 8v11h11"),
						"edu.file.folder": icon("M3 7h7l2 2h9v10H3z"),
						"edu.file.wps": wpsIcon,
						"edu.file.copy": icon("M8 8h11v11H8zM5 5h11"),
						"edu.file.save": icon("M5 4h11l3 3v13H5zM8 4v5h7V4M8 20v-6h8v6"),
					})) yield ctx.slots.register({ name: "contextMenu.icon", key }, component);
				});
			}
			ctx.effect(() => ctx.contextMenus.register({
				id: "edu-file-actions",
				target: "eduFile",
				order: 100,
				resolve: (value) => [
					{ id: "edit", label: "在侧边栏打开", icon: { key: "edu.file.sidebar" }, run: () => window.__eduFileAction && window.__eduFileAction("edit", value) },
					{ id: "preview", label: "在浮窗中打开", icon: { key: "edu.file.float" }, run: () => window.__eduFileAction && window.__eduFileAction("preview", value) },
					{ id: "reveal", label: "在文件夹显示", icon: { key: "edu.file.folder" }, run: () => window.__eduFileAction && window.__eduFileAction("reveal", value) },
					{ id: "open", label: "用 WPS Office 打开", icon: { key: "edu.file.wps" }, run: () => window.__eduFileAction && window.__eduFileAction("open", value) },
					{ id: "path", label: "复制文件路径", icon: { key: "edu.file.copy" }, run: () => window.__eduFileAction && window.__eduFileAction("path", value) },
					{ id: "save", label: "另存为…", disabled: !value.confirmed, separatorBefore: true, icon: { key: "edu.file.save" }, run: () => window.__eduFileAction && window.__eduFileAction("save", value) },
				],
			}), "education file context menu")
		}

		function apply(ctx) {
			services = ctx;
			if (document && typeof document.addEventListener === "function") document.addEventListener("pointerdown", (event) => {
				const target = event.target;
				const button = target && target.closest ? target.closest("button") : null;
				if (button && !button.disabled && button.classList.contains("edu-btn") && !(button.dataset && button.dataset.noToast === "1")) {
					toast(button.textContent || "已点击");
				}
				if (!services.layout || !target || !target.closest) return;
				const collapsed = !!document.querySelector("[data-sidebar-collapsed]");
				const inSidebar = target.closest("[data-sidebar-scrollport]");
				const inContent = target.closest(".edu-page");
				const nearRail = event.clientX <= 96 && !inContent && !target.closest("[data-sidebar-toggle]") && !target.closest(".edu-preview-modal");
				if (collapsed && (inSidebar || nearRail)) {
					services.layout.toggleSidebar();
					return;
				}
				if (!collapsed && inContent && !target.closest(".edu-preview-modal") && !target.closest(".edu-combo-list")) {
					services.layout.toggleSidebar();
				}
			}, true);
			ensureStyle();
			installHoverTips();
			installHoverPreviews();
			installMotion();
			installFileContextMenu(ctx);
			ensureShellChrome();
			if (document && document.body) document.body.dataset.eduFreeChat = "1";
			if (document && document.body) setTimeout(() => { if (document.querySelector("[data-slot=\"sidebar\"] .hHd-Xa_panelActive")) document.body.dataset.eduFreeChat = "0"; }, 400);
			ensureAiSection();
			if (document && typeof document.addEventListener === "function") document.addEventListener("click", (event) => {
				const target = event.target;
				if (!target || !target.closest) return;
				if (target.closest("#edu-ai-section") || target.closest(".edu-ai-children")) return;
				if (target.closest("[data-slot='sidebar']") && document.body) document.body.dataset.eduFreeChat = "0";
			}, true);
			if (typeof MutationObserver === "function" && document && document.body) {
				new MutationObserver(() => ensureAiSection()).observe(document.body, { childList: true, subtree: true });
			}
			const HIDDEN_SETTINGS_TITLES = new Set(["显示代码工作视图", "性能与用量", "繁忙时的发送行为", "收起后显示的回复", "工作步骤收起时机", "工作步骤展示"]);
			const HIDDEN_SETTINGS_NAV = new Set(["内置插件", "Agent 预设"]);
			const HIDDEN_SETTINGS_BUTTONS = new Set(["打开配置文件"]);
			const hideLockedSettings = () => {
				if (!document || !document.body || typeof document.querySelector !== "function") return;
				const dialog = document.querySelector('[data-shortcut-modal="settings"]');
				if (!dialog) return;
				for (const button of dialog.querySelectorAll("button")) {
					const label = (button.textContent || "").trim();
					if (HIDDEN_SETTINGS_NAV.has(label) || HIDDEN_SETTINGS_BUTTONS.has(label)) button.style.display = "none";
				}
				for (const element of dialog.querySelectorAll("div")) {
					if (element.children.length || !HIDDEN_SETTINGS_TITLES.has((element.textContent || "").trim())) continue;
					const row = element.parentElement && element.parentElement.parentElement;
					if (row) row.style.display = "none";
				}
			};
			if (typeof MutationObserver === "function" && document && document.body) {
				new MutationObserver(hideLockedSettings).observe(document.body, { childList: true, subtree: true });
			}
			// 侧栏展开宽度由 dsh-client-ui-layout 的补丁常量控制（scripts/patch-ui-layout.mjs，默认 208px）；
			// 不要在这里改写 gridTemplateColumns——与引擎渲染互相覆盖会导致侧栏跳动。
			ctx.slots.inject("sidebar.brand.mark", () => ctx.slots.register({ name: "sidebar.brand.mark", id: "edu-brand-mark", priority: -1 }, BrandMark));
			ctx.slots.inject("sidebar.brand.name", () => ctx.slots.register({ name: "sidebar.brand.name", id: "edu-brand-name", priority: -1 }, BrandName));
			ctx.slots.inject("conversation.hero.brand.mark", () => ctx.slots.register({ name: "conversation.hero.brand.mark", id: "edu-hero-mark", priority: 10000 }, BrandMark));
			for (const [index, [key, label, Component]] of TABS.entries()) {
				const id = "edu-" + key;
				ctx.slots.inject("main", () => ctx.slots.register({ name: "main", key: id }, page(Component, label)));
				ctx.slots.inject("sidebar.panellist", () => ctx.slots.register({
					name: "sidebar.panellist",
					id,
					order: 30 + index,
					label: () => label,
				}, ICONS[key]));
			}
			ctx.slots.inject("sidebar.footer.action", () => ctx.slots.register({ name: "sidebar.footer.action", id: "edu-notify", order: 50 }, NotificationEntry));
			ctx.slots.inject("sidebar.footer.action", () => ctx.slots.register({ name: "sidebar.footer.action", id: "edu-cloud", order: 40 }, CloudPanel));
		}

		exports.apply = apply;
		exports.inject = ["slots", "layout", "sessions", "uiWorkspace", "remote", "remote.commands", "fileActions", "contextMenus", "remote.session", "remote.officeToPdf"];
		return module.exports;
	}
});
