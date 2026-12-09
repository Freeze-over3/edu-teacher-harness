# -*- coding: utf-8 -*-
"""读取本目录 data 下的题目，生成可离线双击打开的单文件题库。"""
from pathlib import Path
import json, re, sys, hashlib
from urllib.parse import urlsplit

base=Path(__file__).resolve().parent
folder=base/'data'
def load(name):
    f=folder/name
    if not f.exists():
        print('未找到，已跳过',name)
        return []
    rows=json.loads(f.read_text(encoding='utf-8-sig'))
    if not isinstance(rows,list):
        raise ValueError(name+' 应为 JSON 数组')
    return rows
sys.path.insert(0,str(base/'homework-design'/'scripts'))
import bank
pool={}
for file in [folder/'原库精选.json',*(base/'题源'/f'{s}.json' for s in ['数学','语文','英语','综合','信息与地理']),folder/'语用补充.json']:
    for q in bank.read(file):
        old=pool.setdefault(q['id'],q)
        if (old['answer'],old['stem'])!=(q['answer'],q['stem']):
            raise ValueError(f"同标识题目冲突 {file.name} {q['id']}")
if len(pool)<4000: raise ValueError('请检查题源文件，题量不足4000')
tmp=bank.BASE.with_suffix('.tmp')
tmp.write_text(json.dumps(list(pool.values()),ensure_ascii=False,indent=2),encoding='utf8')
tmp.replace(bank.BASE)
items=[{**r,'key':r['id']} for r in bank.catalog().values()]
links=[]
for r in load('学科网目录.json'):
    url=str(r.get('url','')).strip()
    parsed=urlsplit(url)
    if parsed.scheme not in ('https','http') or not parsed.hostname:continue
    links.append(dict(title=str(r.get('title') or parsed.hostname),url=url,subject=str(r.get('subject') or ''),grade=str(r.get('grade') or '')))
data=json.dumps([items,links],ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
html=r'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer"><title>一至七年级题库 · 选题与打印</title>
<style>
*{box-sizing:border-box}html{color-scheme:light;scroll-padding-top:16px}
:root{--paper:#fff;--bg:#f4f7f6;--ink:#192e2a;--muted:#60726d;--line:#dfe8e4;--green:#175b4b;--pale:#e8f4ee;--shadow:0 2px 6px #14372b04,0 7px 22px #234b4010}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.65 "Microsoft YaHei UI","PingFang SC",system-ui,sans-serif}
button,input,select{font:inherit;color:inherit;border-radius:10px;border:1px solid var(--line);background:white;min-width:0}
button,select,summary,a{cursor:pointer}a{color:var(--green);text-decoration:none}
button,a,summary{transition:background .18s,color .18s,box-shadow .2s,border-color .2s,transform .14s}
button{display:inline-flex;gap:6px;align-items:center;justify-content:center;padding:7px 13px;white-space:nowrap;font-weight:500}
button:hover:not(:disabled),select:hover{border-color:#78aa98;background:#f5faf8;box-shadow:0 2px 8px #17453710}
button:active:not(:disabled){transform:scale(.96)}button:focus-visible,summary:focus-visible,a:focus-visible,select:focus,input:focus{outline:3px solid #a0d9c480;border-color:#5a9e8b}
button:disabled{opacity:.45;cursor:default}
button.primary,a.primary{background:var(--green);border-color:var(--green);color:white;font-weight:600}
button.primary:hover:not(:disabled),a.primary:hover{color:white;background:#0c493c;border-color:#0c493c;box-shadow:0 4px 10px #0d493727}
button.plain{background:none;border:0;box-shadow:none;padding:5px 7px;font-size:13px;color:var(--muted)}
button.plain:hover:not(:disabled){box-shadow:none;color:var(--green);background:var(--pale)}
input,select{padding:8px 12px;width:100%;height:42px}
[hidden]{display:none!important}strong,h1,h2,h3{font-weight:650}h1,h2,h3,p{margin:0}
.wrap{width:min(1180px,calc(100% - 64px));margin:auto}
.top{background:white;border-bottom:1px solid var(--line)}
.bar,.row,.brand,.tabs,.meta,.actions,.pager{display:flex;align-items:center;gap:12px}
.bar,.row{justify-content:space-between}
.bar{min-height:76px;flex-wrap:wrap;padding:13px 0}.brand{font-size:21px;line-height:1.3;letter-spacing:.02em}
.brand svg{display:block;width:40px;height:40px}.counttop{font-size:13px;color:var(--muted);border-left:1px solid var(--line);padding-left:15px;margin-left:6px;letter-spacing:normal}
.tabs{background:#f1f5f3;padding:4px;gap:3px;border-radius:13px}
.tabs button{background:transparent;border:0;padding:7px 18px;color:var(--muted)}
.tabs button[aria-pressed=true]{color:var(--green);background:white;box-shadow:0 1px 5px #143f2b1c;font-weight:650}
main{padding-block:26px 50px}
.card{background:var(--paper);border:1px solid var(--line);border-radius:18px;box-shadow:var(--shadow)}
.filters{padding:20px 24px}.filters h1{font-size:18px}.filtergrid{display:grid;grid-template-columns:repeat(4,1fr) minmax(235px,1.75fr);gap:14px;margin-top:11px}
label{min-width:0;display:grid;gap:5px;font-size:13px;color:var(--muted)}
label input,label select{color:var(--ink);font-size:14px;background:#fbfcfb}
.search{position:relative}.search svg{position:absolute;left:13px;top:12px;width:18px;height:18px;color:#6e837b}.search input{padding-left:39px}
.workspace{display:grid;grid-template-columns:minmax(0,1fr) 310px;gap:22px;margin-top:22px;align-items:start}
#results{min-width:0}.tools{min-height:38px;margin:0 2px 12px;flex-wrap:wrap;gap:6px}.tools h2{font-size:16px}.tools b{font-weight:700;color:var(--green);margin:0 4px}
.list{display:grid;gap:13px}.question{padding:18px 22px;min-width:0;transition:border-color .2s,box-shadow .2s}
.question.picked{border-color:#82b6a3;box-shadow:0 0 0 2px #e3f2ec}
.meta{flex-wrap:wrap;gap:6px 9px;color:var(--muted);font-size:13px}
.tag{padding:2px 8px;background:#eef4f1;color:#386052;border-radius:6px;font-size:12px}
.tag.up{color:#91611f;background:#fff4df}.tag.hard{color:#824d85;background:#f7eff9}
.topic{font-weight:650;color:var(--ink);font-size:15px;overflow-wrap:anywhere}
.stem,.answer,.basketText,.reply{white-space:pre-wrap;overflow-wrap:anywhere}
.stem{margin:13px 0 14px;font-size:16px;line-height:1.85;color:#172520}
.pick{padding:6px 12px;border-color:#c7ddd4;color:var(--green);border-radius:10px;font-size:13px}
.picked .pick{background:var(--pale);border-color:transparent}
details{min-width:0}summary{color:var(--green);font-size:13px;width:max-content;max-width:100%;padding:4px 0}
.answer{border-radius:10px;background:#f3f8f5;padding:13px 15px;margin:9px 0 2px;color:#354f46}
.answer b{display:block;color:var(--green);margin-bottom:2px}.answer p+p{margin-top:8px}
.answer small{margin-top:7px;display:block;color:var(--muted)}
.qfoot{border-top:1px solid #eff3f1;padding-top:12px;align-items:flex-start}.qfoot details{flex:1}
aside{position:sticky;top:14px;padding:19px;min-width:0}.bhead{padding-bottom:12px;border-bottom:1px solid var(--line)}
.bhead h2{display:flex;gap:9px;align-items:center;font-size:17px}
.badge{font-size:13px;background:var(--pale);border-radius:20px;padding:1px 9px;color:var(--green)}
.hint{font-size:13px;color:var(--muted)}.empty{padding:28px 10px;text-align:center;color:var(--muted)}
.empty svg{width:36px;display:block;margin:0 auto 10px;color:#82a69a}
#basket{max-height:clamp(145px,calc(100vh - 388px),530px);overflow:auto;scrollbar-width:thin}
.bitem{padding:11px 2px 9px;border-bottom:1px solid #edf2f0}.bitem .row{gap:4px}.bitem .topic{font-size:13px}
.basketText{overflow:hidden;white-space:nowrap;text-overflow:ellipsis;color:var(--muted);font-size:13px;line-height:1.8}
.smallbtn{padding:2px 7px;line-height:1.5;min-width:25px;border:0;border-radius:7px;color:#46695d}
.bactions{display:grid;gap:9px;margin-top:15px}.bactions .primary{min-height:42px}.twocol{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.pager{justify-content:center;margin:20px 0;flex-wrap:wrap}
.pager input{width:62px;text-align:center;padding:3px;height:36px}.pager span{color:var(--muted)}
.resource{padding:22px;margin-top:16px}.resource a{display:block;font-size:16px;font-weight:600;margin-bottom:4px}
.resource a:hover{text-decoration:underline}.lead{font-size:22px}.resourcebar{margin-block:17px;display:grid;grid-template-columns:1fr 1fr 2fr;gap:14px}
#site .primary{display:inline-block;padding:10px 18px;border-radius:11px}.resource .hint{margin:6px 0}
#previewTop{position:sticky;top:0;z-index:2;background:#fff;border-bottom:1px solid var(--line);padding:14px 0}
#previewTop .row{flex-wrap:wrap}.actions{flex-wrap:wrap}.actions label{display:flex;align-items:center;gap:6px}
.actions input[type=checkbox]{accent-color:var(--green);height:17px;width:17px}
.paper{width:min(810px,100%);margin:20px auto;padding:48px 52px;background:white;box-shadow:var(--shadow)}
.paper h1{text-align:center;font-size:23px;overflow-wrap:anywhere;margin-bottom:12px}.paper .info{text-align:center;color:#45564e;margin-bottom:28px}
.paper .stem,.reply{break-inside:avoid;page-break-inside:avoid;margin:0 0 22px;line-height:1.75}
.reply strong{color:var(--green)}#answerSheet{break-before:page;margin-top:48px}.reply p{font-size:14px}
.toast{position:fixed;bottom:32px;left:50%;transform:translateX(-50%);max-width:90%;background:#143f35;color:white;padding:10px 18px;border-radius:12px;box-shadow:var(--shadow);z-index:20;pointer-events:none}
#basketJump{display:none}
@media(max-width:950px){.wrap{width:calc(100% - 36px)}.workspace{grid-template-columns:minmax(0,1fr) 274px;gap:14px}.filtergrid{grid-template-columns:repeat(4,1fr)}.filtergrid label:last-child{grid-column:1/-1}.question{padding:15px}}
@media(max-width:720px){.workspace{grid-template-columns:1fr}.bar{gap:12px}.brand{font-size:19px}.counttop{font-size:12px}.tabs{width:100%}.tabs button{flex:1}.filters{padding:15px}.filtergrid,.resourcebar{grid-template-columns:1fr 1fr;gap:10px}.resourcebar label:last-child{grid-column:1/-1}main{padding-block:15px 80px}.qfoot{gap:5px}.stem{font-size:15px}.paper{padding:22px}.tools button{font-size:12px;padding:6px}#basketJump{display:inline-flex;position:fixed;bottom:14px;right:16px;z-index:3;box-shadow:0 5px 17px #2039302b}aside{position:static}.wrap{width:calc(100% - 26px)}.pager{gap:7px}.pager button{padding:6px 9px}.question .meta{gap:5px}.toast{bottom:68px}.paper .info{font-size:12px}}
@media print{@page{size:A4;margin:18mm}body{background:white;color:black}.top,main,#previewTop,.toast,#basketJump{display:none!important}.paper{padding:0;margin:0;width:100%;box-shadow:none}.paper .stem{color:black;font-size:12pt}.paper h1{font-size:16pt}.paper .reply strong{color:black}#answerSheet{margin-top:0}.paper .info{color:black}}
@media(prefers-reduced-motion:reduce){*{transition:none!important}}
</style></head><body>
<div id="app">
<header class="top"><div class="wrap bar"><div class="brand"><svg viewBox="0 0 40 40" fill="none"><rect width="40" height="40" rx="12" fill="#175b4b"/><path d="M20 13Q14 9 8 11V27Q14 25 20 29Q26 25 32 27V11Q26 9 20 13ZM20 13V29" stroke="white" stroke-width="2" stroke-linejoin="round"/><path d="M24 15L28 14M24 19L28 18" stroke="#bce5d3" stroke-linecap="round" stroke-width="1.6"/></svg><strong>一至七年级题库</strong><span class="counttop" id="stat"></span></div><nav class="tabs"><button id="localBtn" aria-pressed="true">本地试题</button><button id="webBtn" aria-pressed="false">学科网资源</button></nav></div></header>
<main class="wrap">
<section id="local">
<section class="card filters"><div class="row"><h1>筛选试题</h1><button id="reset" class="plain">重置筛选</button></div>
<div class="filtergrid"><label>年级<select id="grade"></select></label><label>学科<select id="subject"></select></label><label>题型<select id="type"></select></label><label>难度<select id="difficulty"></select></label>
<label>关键词<div class="search"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="10.5" cy="10.5" r="7"/><path d="M16 16L22 22"/></svg><input id="query" type="search" placeholder="搜索知识点、题干或答案"></div></label></div></section>
<div class="workspace"><div id="results"><div class="row tools"><h2 id="resultCount" aria-live="polite"></h2><div class="actions"><button class="plain" id="allAnswers">展开本页答案</button><button id="addPage">本页加入选题篮</button></div></div>
<div class="list" id="list"></div><div class="pager" id="pager"><button id="prev">上一页</button><input type="number" min="1" id="pageNo" aria-label="跳转到页码"><span id="pages"></span><button id="next">下一页</button></div></div>
<aside class="card" id="side"><div class="row bhead"><h2>选题篮<span class="badge" id="count">0</span></h2><button id="clear" class="plain">清空</button></div><div id="basket"></div>
<div class="bactions"><label>试题标题<input maxlength="80" id="title" value="课堂练习"></label><button class="primary" id="preview">预览与打印</button><div class="twocol"><button id="export">导出 JSON</button><button id="showSelected">只看已选</button></div><p class="hint" id="saveNote">已选题目保留在当前浏览器，可跨页选题。</p></div></aside></div>
<button id="basketJump" class="primary">选题篮</button></section>
<section hidden id="site"><div class="card resource"><h1 class="lead">学科网资源</h1><p class="hint">在线资源单独列出。访问原站需要联网，查看与下载权限以原站为准。</p><a href="https://zujuan.xkw.com/" class="primary" rel="noopener noreferrer" target="_blank">打开学科网组卷入口 ↗</a></div>
<div id="directories" hidden><div class="resourcebar"><label>年级<select id="webGrade"></select></label><label>学科<select id="webSubject"></select></label><label>关键词<input id="webQuery" type="search" placeholder="搜索资源标题"></label></div><h2 id="webStat"></h2><div id="webList"></div></div></section>
</main></div>
<section hidden id="printView"><header id="previewTop"><div class="wrap row"><button id="back">← 返回选题</button><div class="actions"><label><input type="checkbox" id="withAnswers" checked>附参考答案与解析</label><button id="print" class="primary">打印 / 保存 PDF</button></div></div></header><article class="paper"><h1 id="paperTitle"></h1><p class="info">班级 __________　 姓名 __________　 日期 __________</p><div id="questions"></div><section id="answerSheet"><h1>参考答案与解析</h1><div id="answers"></div></section></article></section>
<div hidden role="status" id="toast" class="toast"></div><script type="application/json" id="seed">__BANK_DATA__</script>
<script>
'use strict';
const $=id=>document.getElementById(id),[db,web]=JSON.parse($('seed').textContent),byId=new Map(db.map(q=>[q.key,q])),
gradeText=n=>['','一年级','二年级','三年级','四年级','五年级','六年级','七年级',][Number(n)]||String(n),
node=(tag,text='',cls='')=>{const n=document.createElement(tag);n.className=cls;n.textContent=text;return n},
norm=x=>String(x).normalize('NFKC').toLowerCase().replace(/\s+/g,''),
unique=arr=>[...new Set(arr.filter(Boolean))],
sortCN=(a,b)=>String(a).localeCompare(String(b),'zh-CN',{numeric:true}),
makeBtn=(txt,func,cls='')=>{const b=node('button',txt,cls);b.onclick=func;return b};
let selected=[],only=false,page=1,results=[],shown=[],timer,oldScroll=0;const size=10,cache='local-exam-basket-grades-1-7';
function warnCache(){$('saveNote').textContent='浏览器未允许保存，关闭页面前请导出已选题目。'}
try{const old=JSON.parse(localStorage.getItem(cache)||'{}');selected=unique((old.keys||[]).filter(k=>byId.has(k)));if(old.title)$('title').value=old.title}catch{warnCache()}
function save(){try{localStorage.setItem(cache,JSON.stringify({keys:selected,title:$('title').value}))}catch{warnCache()}}
function toast(t){$('toast').textContent=t;$('toast').hidden=false;clearTimeout(timer);timer=setTimeout(()=>$('toast').hidden=true,1500)}
function options(id,values,label,format=String){
 const el=$(id),old=el.value;el.replaceChildren(new Option(label,''));values.forEach(v=>el.add(new Option(format(v),v)));if(values.map(String).includes(old))el.value=old
}
function refreshFilters(){
 const subset=db.filter(q=>!$('grade').value||q.grade===+$('grade').value);
 options('subject',unique(subset.map(q=>q.subject)).sort(sortCN),'全部学科');
 options('type',unique(subset.filter(q=>!$('subject').value||q.subject===$('subject').value).map(q=>q.type)).sort(sortCN),'全部题型')
}
function update(){
 const [g,s,t,d]=['grade','subject','type','difficulty'].map(id=>$(id).value),term=norm($('query').value);
 results=(only?selected.map(k=>byId.get(k)):db).filter(q=>(!g||q.grade===+g)&&(!s||q.subject===s)&&(!t||q.type===t)&&(!d||q.difficulty===d)&&(!term||norm([q.topic,q.stem,q.answer,q.explanation].join(' ')).includes(term)));
 const max=Math.max(1,Math.ceil(results.length/size));page=Math.min(max,Math.max(1,Math.trunc(Number(page))||1));shown=results.slice((page-1)*size,page*size);
 $('resultCount').textContent=(only?'已选试题':'匹配试题')+' · '+results.length+' 道';
 $('prev').disabled=page===1;$('next').disabled=page===max;$('pageNo').value=page;$('pageNo').max=max;$('pages').textContent='/ '+max+' 页';$('pager').hidden=max<2;
 $('list').replaceChildren();$('allAnswers').textContent='展开本页答案';$('allAnswers').disabled=!shown.length;
 if(!shown.length){const div=node('div','','card empty');div.append(node('p','没有找到符合条件的题目。'),makeBtn('查看全部试题',reset,'plain'));$('list').append(div)}
 for(const q of shown){
  const art=node('article','','card question'),meta=node('div','','meta'),foot=node('div','','row qfoot'),detail=node('details'),answer=node('div','','answer');
  art.dataset.key=q.key;meta.append(node('span',q.topic,'topic'),node('span',gradeText(q.grade)+' · '+q.subject),node('span',q.type,'tag'));
  if(q.difficulty)meta.append(node('span',q.difficulty,'tag '+(q.difficulty==='提高'?'up':q.difficulty==='拓展'?'hard':'')));
  for(const [k,v] of [['参考答案',q.answer],['解析',q.explanation]]){const p=node('p');p.append(node('b',k),document.createTextNode(v));answer.append(p)}
  if(q.source)answer.append(node('small',q.source));detail.append(node('summary','答案与解析'),answer);detail.ontoggle=()=>{$('allAnswers').textContent=$('list').querySelector('details:not([open])')?'展开本页答案':'收起本页答案'};
  foot.append(detail,makeBtn('',()=>toggle(q.key),'pick'));art.append(meta,node('p',q.stem,'stem'),foot);$('list').append(art)
 }
 basket();
}
function toggle(k){
 const adding=!selected.includes(k);
 if(adding)selected.push(k);else selected=selected.filter(i=>i!==k);
 save();if(only)update();else basket();
 if(adding)$('basket').scrollTop=$('basket').scrollHeight;
 toast(adding?'已加入选题篮 · '+selected.length+' 道':'已移出选题篮')
}
function move(i,step){
 const j=i+step;if(j<0||j>=selected.length)return;[selected[i],selected[j]]=[selected[j],selected[i]];save();only?update():basket();
 $('basket').children[j]?.scrollIntoView({block:'nearest'})
}
function basket(){
 const count=selected.length;$('count').textContent=count;$('basketJump').textContent='选题篮 · '+count;
 for(const id of ['clear','export','preview'])$(id).disabled=!count;
 $('showSelected').disabled=!count&&!only;$('showSelected').textContent=only?'全部试题':'只看已选';
 const box=$('basket'),top=box.scrollTop;box.replaceChildren();
 if(!count){const d=node('div','','empty');d.innerHTML='<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M4 11H28L25 26H7ZM9 11L14 4M23 11L18 4M12 16V21M20 16V21" stroke-linecap="round" stroke-linejoin="round"/></svg>';d.append(node('strong','还没有选题'),node('p','点击题目右下方的「加入选题篮」','hint'));box.append(d)}
 selected.forEach((k,i)=>{
  const q=byId.get(k),item=node('div','','bitem'),head=node('div','','row'),ops=node('div','','row');
  head.append(node('span',(i+1)+'. '+q.topic,'topic'));
  for(const [sym,verb,fn,off] of [['↑','上移',()=>move(i,-1),!i],['↓','下移',()=>move(i,1),i===count-1],['×','移除',()=>toggle(k),false]]){
   const b=makeBtn(sym,fn,'smallbtn');b.disabled=off;b.title=verb;b.setAttribute('aria-label',verb+'第 '+(i+1)+' 题');ops.append(b)
  }
  head.append(ops);item.append(head,node('p',q.stem.split('\n')[0],'basketText'));item.title=q.stem;box.append(item)
 });box.scrollTop=top;
 document.querySelectorAll('.question').forEach(el=>{const yes=selected.includes(el.dataset.key);el.classList.toggle('picked',yes);const b=el.querySelector('button.pick');b.textContent=yes?'✓ 已加入 · 移除':'＋ 加入选题篮';b.setAttribute('aria-pressed',String(yes))});
 $('addPage').disabled=shown.every(q=>selected.includes(q.key));
}
function resetValues(){for(const id of ['grade','subject','type','difficulty','query'])$(id).value='';refreshFilters();page=1}
function reset(){only=false;resetValues();update()}
function jump(target){page=target;update();$('results').scrollIntoView({block:'start'})}
function section(site){$('local').hidden=site;$('site').hidden=!site;$('localBtn').setAttribute('aria-pressed',String(!site));$('webBtn').setAttribute('aria-pressed',String(site))}
$('localBtn').onclick=()=>section(false);$('webBtn').onclick=()=>section(true);
$('stat').textContent=db.length+' 道试题 · '+unique(db.map(q=>q.subject)).length+' 门学科';
options('grade',unique(db.map(q=>q.grade)).sort((a,b)=>a-b),'全部年级',gradeText);
options('difficulty',unique(db.map(q=>q.difficulty)).sort((a,b)=>['基础','提高','拓展'].indexOf(a)-['基础','提高','拓展'].indexOf(b)),'全部难度');
for(const id of ['grade','subject','type','difficulty'])$(id).onchange=()=>{refreshFilters();page=1;update()};
$('query').oninput=()=>{page=1;update()};$('reset').onclick=reset;
$('prev').onclick=()=>jump(page-1);$('next').onclick=()=>jump(page+1);$('pageNo').onchange=e=>jump(e.target.value);
$('allAnswers').onclick=()=>{const open=!!$('list').querySelector('details:not([open])');$('list').querySelectorAll('details').forEach(d=>d.open=open)};
$('addPage').onclick=()=>{const n=selected.length;selected=unique(selected.concat(shown.map(q=>q.key)));save();basket();toast('已加入 '+(selected.length-n)+' 道试题')};
$('basketJump').onclick=()=>$('side').scrollIntoView({block:'start'});
$('clear').onclick=()=>{if(confirm('清空选题篮中的 '+selected.length+' 道题？本地题库不会改变。')){selected=[];only=false;save();update()}};
$('title').oninput=save;$('showSelected').onclick=()=>{only=!only;resetValues();update();$('results').scrollIntoView({block:'start'})};
const paperName=()=>$('title').value.trim()||'课堂练习';
$('export').onclick=()=>{
 const payload=selected.map(k=>{const {key,...q}=byId.get(k);return q}),a=node('a');
 const url=URL.createObjectURL(new Blob([JSON.stringify(payload,null,2)],{type:'application/json;charset=utf-8'}));a.href=url;a.download=paperName().replace(/[\\/:*?"<>|]/g,'_')+'.json';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),15000)
};
$('preview').onclick=()=>{
 oldScroll=window.scrollY;$('paperTitle').textContent=paperName();$('questions').replaceChildren();$('answers').replaceChildren();
 selected.forEach((k,i)=>{const q=byId.get(k),p=node('p',(i+1)+'. '+q.stem,'stem'),r=node('div','','reply');
  $('questions').append(p);r.append(node('strong',(i+1)+'. '+q.answer),node('p',q.explanation));$('answers').append(r)
 });
 $('app').hidden=true;$('printView').hidden=false;$('toast').hidden=true;$('answerSheet').hidden=!$('withAnswers').checked;window.scrollTo(0,0);document.title=paperName()
};
$('withAnswers').onchange=()=>{$('answerSheet').hidden=!$('withAnswers').checked};
$('print').onclick=()=>window.print();
$('back').onclick=()=>{$('printView').hidden=true;$('app').hidden=false;window.scrollTo(0,oldScroll);document.title='一至七年级题库 · 选题与打印'};
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('printView').hidden)$('back').click()});
if(web.length){
 $('directories').hidden=false;
 options('webGrade',unique(web.map(r=>r.grade)).sort(sortCN),'全部年级',gradeText);
 options('webSubject',unique(web.map(r=>r.subject)).sort(sortCN),'全部学科');
 function renderWeb(){const q=norm($('webQuery').value),s=$('webSubject').value,g=$('webGrade').value;
  const rows=web.filter(r=>(!s||s===r.subject)&&(!g||g===r.grade)&&norm(r.title).includes(q));$('webList').replaceChildren();$('webStat').textContent='资源目录 · '+rows.length+' 条';
  for(const r of rows){const el=node('article','','resource card'),a=node('a',r.title+' ↗');a.href=r.url;a.target='_blank';a.rel='noopener noreferrer';el.append(a,node('p',[gradeText(r.grade),r.subject,new URL(r.url).hostname].filter(Boolean).join(' · '),'hint'));$('webList').append(el)}
 }
 $('webQuery').oninput=$('webSubject').onchange=$('webGrade').onchange=renderWeb;renderWeb()
}
refreshFilters();update();
</script></body></html>'''
dst=base/'独立题库.html'
dst.write_text(html.replace('__BANK_DATA__',data),encoding='utf8')
print(dst, len(items),'道练习',len(links),'条外部目录')
