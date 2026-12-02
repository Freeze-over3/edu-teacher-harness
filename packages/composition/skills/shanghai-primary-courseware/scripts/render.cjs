const fs = require('node:fs');
const path = require('node:path');
const { createRequire } = require('node:module');

const [source, output] = process.argv.slice(2);
if (!source || !output) throw Error('用法：node render.cjs lesson.json 输出目录');
const runtime = createRequire(path.join(path.dirname(process.execPath), '..', 'package.json'));
let pptxModule;
try { pptxModule = require.resolve(process.env.PPTXGENJS_MODULE || 'pptxgenjs'); }
catch (error) {
  if (process.env.PPTXGENJS_MODULE || error.code !== 'MODULE_NOT_FOUND') throw error;
  pptxModule = runtime.resolve('pptxgenjs');
}
const PptxGenJS = require(pptxModule);
const sizes = createRequire(pptxModule)('image-size');
const imageSize = sizes.imageSize || sizes;
const ppt = new PptxGenJS();
ppt.layout = 'LAYOUT_WIDE';
const lesson = JSON.parse(fs.readFileSync(source, 'utf8').replace(/^\uFEFF/, ''));
if (!lesson.title || !Array.isArray(lesson.slides) || !lesson.slides.length) throw Error('请填写课题 title 及 slides 数组');
ppt.title = lesson.title;
const font = lesson.font || 'Microsoft YaHei';

const esc = value => String(value).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const width = 1280, height = 720;
const inch = px => px / 96;
const pt = px => px * .75;
const articles = [], notes = [];
let minutes = 0;
let context = '';
function fail(message) { throw Error(context + message); }
function number(value, min, max, field) {
  if (!Number.isFinite(value) || value < min || value > max) fail(field + ' 数值超出范围：' + value);
  return value;
}
function rgb(value) {
  if (typeof value !== 'string' || !/^#?[0-9a-f]{6}$/i.test(value)) fail('请使用六位十六进制颜色：' + value);
  return value.replace('#','');
}

for (const [page, s] of lesson.slides.entries()) {
  context = '第 ' + (page + 1) + ' 页：';
  if (!s.title || !Array.isArray(s.scene) || !s.scene.length) fail('请提供标题和非空 scene');
  minutes += number(s.minutes ?? 0, 0, Infinity, 'minutes');
  const bg = rgb(s.background || '#FFFFFF');
  const slide = ppt.addSlide();
  slide.background = { color:bg };
  const shapes = [];
  for (const [i, el] of s.scene.entries()) {
    context = '第 ' + (page+1) + ' 页第 ' + (i+1) + ' 个元素：';
    const x = number(el.x, 0, width, 'x'), y = number(el.y, 0, height, 'y');
    const opacity = number(el.opacity ?? 1, 0, 1, 'opacity');
    const transparency = 100*(1-opacity);
    if (el.type === 'line') {
      const x2 = number(el.x2, 0, width, 'x2'), y2 = number(el.y2, 0, height, 'y2');
      const color = rgb(el.stroke || '#263238');
      const weight = number(el.strokeWidth ?? 2, 0, width, 'strokeWidth');
      slide.addShape(ppt.ShapeType.line, {x:inch(Math.min(x,x2)),y:inch(Math.min(y,y2)),w:inch(Math.abs(x2-x)),h:inch(Math.abs(y2-y)),
        flipV:(x2-x)*(y2-y)<0, line:{color,width:pt(weight),transparency}});
      shapes.push(`<line x1="${x}" y1="${y}" x2="${x2}" y2="${y2}" stroke="#${color}" stroke-width="${weight}" opacity="${opacity}"/>`);
      continue;
    }
    const w = number(el.w, .01, width-x+.001, 'w'), h = number(el.h, .01, height-y+.001, 'h');
    const box = {x:inch(x),y:inch(y),w:inch(w),h:inch(h)};
    if (el.type === 'text') {
      if (typeof el.text !== 'string' || !el.text.length) fail('text 需填写可见文字');
      const size = number(el.size ?? 32, 1, height, 'size');
      const leading = number(el.lineHeight ?? size*1.25, 1, height, 'lineHeight');
      const lines = el.text.replace(/\r\n?/g,'\n').split('\n');
      if ((lines.length-1)*leading+size > h+1) fail('文字框高度不足，请增加 h 或拆行分页');
      const align = el.align ?? 'left';
      if (!['left','center','right'].includes(align)) fail('align 可用 left、center、right');
      const face = el.font || font, color = rgb(el.color || '#263238');
      const anchor = {left:'start',center:'middle',right:'end'}[align];
      const left = x + ({left:0,center:.5,right:1}[align])*w;
      for (const [j,line] of lines.entries()) {
        const top = y + j*leading, rowH = Math.min(leading, h-j*leading);
        slide.addText(line, {...box,y:inch(top),h:inch(rowH),margin:0,fontFace:face,fontSize:pt(size),bold:!!el.bold,
          align,valign:'mid',wrap:false,lang:'zh-CN',color,transparency,paraSpaceAfter:0});
        shapes.push(`<text x="${left}" y="${top+rowH/2}" dominant-baseline="central" text-anchor="${anchor}" font-family="${esc(face)},sans-serif" font-size="${size}" font-weight="${el.bold?'bold':'normal'}" fill="#${color}" opacity="${opacity}" xml:space="preserve">${esc(line)}</text>`);
      }
    } else if (el.type === 'rect' || el.type === 'ellipse') {
      const fill = el.fill && el.fill !== 'none' ? rgb(el.fill) : null;
      const stroke = el.stroke && el.stroke !== 'none' ? rgb(el.stroke) : null;
      const weight = number(el.strokeWidth ?? 2,0,width,'strokeWidth');
      const radius = el.type === 'rect' ? Math.min(number(el.radius ?? 0,0,width,'radius'),w/2,h/2) : 0;
      slide.addShape(el.type === 'ellipse' ? ppt.ShapeType.ellipse : radius ? ppt.ShapeType.roundRect : ppt.ShapeType.rect,
        {...box,rectRadius:inch(radius),fill:fill?{color:fill,transparency}:{type:'none'},
         line:stroke&&weight?{color:stroke,width:pt(weight),transparency}:{type:'none'}});
      const geometry = el.type === 'ellipse' ? `ellipse cx="${x+w/2}" cy="${y+h/2}" rx="${w/2}" ry="${h/2}"` : `rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${radius}"`;
      shapes.push(`<${geometry} fill="${fill?'#'+fill:'none'}" stroke="${stroke?'#'+stroke:'none'}" stroke-width="${weight}" opacity="${opacity}"/>`);
    } else if (el.type === 'image') {
      if (!el.path || !el.alt) fail('图片需要本地 PNG/JPG 路径 path 和说明 alt');
      const bytes = fs.readFileSync(path.resolve(path.dirname(source),el.path));
      const img = imageSize(bytes);
      if (!['png','jpg','jpeg'].includes(img.type)) fail('图片格式须为 PNG 或 JPG');
      const scale = Math.min(w/img.width,h/img.height);
      const iw = img.width*scale, ih = img.height*scale;
      const data = 'data:image/'+(img.type==='png'?'png':'jpeg')+';base64,'+bytes.toString('base64');
      slide.addImage({data,x:inch(x+(w-iw)/2),y:inch(y+(h-ih)/2),w:inch(iw),h:inch(ih),altText:el.alt,transparency});
      shapes.push(`<image x="${x}" y="${y}" width="${w}" height="${h}" preserveAspectRatio="xMidYMid meet" href="${data}" opacity="${opacity}"><title>${esc(el.alt)}</title></image>`);
    } else fail('未知元素类型：'+el.type);
  }
  const teacher = [s.minutes!=null?s.minutes+' 分钟':'',s.notes,s.answer?'参考答案：'+s.answer:''].filter(Boolean).join('\n');
  if (teacher) slide.addNotes(teacher);
  notes.push(`<div${page?' hidden':''}>${esc(teacher || '本页无补充提示。')}</div>`);
  articles.push(`<article aria-label="${esc(s.title)}"${page?' hidden':''}><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" role="group" aria-label="${esc(s.title)}"><rect width="1280" height="720" fill="#${bg}"/>${shapes.join('')}</svg></article>`);
}
if (lesson.minutes != null && Math.abs(lesson.minutes-minutes)>.0001) throw Error('逐页用时合计 '+minutes+' 分钟，与总课时不同');

const html = `<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${esc(lesson.title)}</title><style>
*{box-sizing:border-box}body{margin:0;height:100vh;height:100dvh;display:grid;grid-template-rows:minmax(0,1fr) auto;background:#202428;color:#f5f6f8;font:16px/1.4 system-ui,sans-serif}
main{min-height:0;display:grid;place-items:center;container-type:size}article{width:min(100cqw,177.777778cqh);aspect-ratio:16/9}svg{display:block;width:100%;height:100%}
nav{display:flex;align-items:center;justify-content:center;gap:clamp(7px,2vw,23px);padding:8px;background:#242a30}
button,summary{font:inherit;color:inherit;border:1px solid #61717d;border-radius:5px;padding:4px 10px;background:#2c343b;cursor:pointer;white-space:nowrap}button:disabled{opacity:.45;cursor:default}
details{position:relative}details>section{position:absolute;bottom:calc(100% + 12px);right:0;width:min(540px,85vw);max-height:55vh;overflow:auto;background:#fff;color:#172027;padding:14px 18px;white-space:pre-wrap;border-radius:6px;box-shadow:0 3px 20px #0004}
@media(max-width:600px){nav{gap:6px;font-size:14px}details>section{position:fixed;right:8px;bottom:50px}}
@media print{@page{size:13.333333in 7.5in;margin:0}body,main{display:block;height:auto;background:white;container-type:normal}article,article[hidden]{display:block;width:100%;break-after:page}nav{display:none}}
</style><main>${articles.join('\n')}</main><nav aria-label="翻页"><button id="prev">上一页</button><output id="position" aria-live="polite"></output><button id="next">下一页</button><details id="notes"><summary>教师提示</summary><section>${notes.join('')}</section></details></nav><script>
const slides=[...document.querySelectorAll('article')], notes=document.querySelector('#notes'), entries=[...notes.querySelectorAll('section>div')];
const prev=document.querySelector('#prev'), next=document.querySelector('#next'), pos=document.querySelector('#position');let page=0;
function show(n){page=Math.max(0,Math.min(slides.length-1,n));notes.open=false;slides.forEach((slide,i)=>{slide.hidden=i!==page;entries[i].hidden=i!==page});prev.disabled=page===0;next.disabled=page===slides.length-1;pos.textContent=(page+1)+' / '+slides.length}
prev.onclick=()=>show(page-1);next.onclick=()=>show(page+1);document.addEventListener('keydown',e=>{if(e.altKey||e.ctrlKey||e.metaKey)return;if(e.key==='ArrowRight')show(page+1);if(e.key==='ArrowLeft')show(page-1)});show(0);
</script></html>`;
fs.mkdirSync(output,{recursive:true});
(async()=>{
  await ppt.writeFile({fileName:path.join(output,'课件.pptx')});
  fs.writeFileSync(path.join(output,'课件.html'),html,'utf8');
})().catch(err=>{console.error(err);process.exitCode=1});
