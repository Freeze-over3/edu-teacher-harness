const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { createRequire } = require('node:module');
const [draft, file, shots] = process.argv.slice(2);
if (!draft || !file) throw Error('用法：node check-html.cjs lesson.json 课件.html [截图目录]');
const local = createRequire(path.join(path.dirname(process.execPath),'..','package.json'));
let playwright;
try { playwright=require('playwright'); } catch { playwright=local('playwright'); }
const lesson = JSON.parse(fs.readFileSync(draft,'utf8').replace(/^\uFEFF/,''));
if (shots) fs.mkdirSync(shots,{recursive:true});

(async()=>{
  const channel = process.env.COURSEWARE_BROWSER_CHANNEL || (process.platform==='win32'?'msedge':undefined);
  const browser=await playwright.chromium.launch({channel,headless:true});
  const issues=[];
  try {
    for (const [width,height] of [[1280,720],[1024,768]]){
      const page=await browser.newPage({viewport:{width,height},offline:true});
      await page.goto(pathToFileURL(path.resolve(file)).href);
      await page.evaluate(()=>document.fonts.ready);
      assert.equal(await page.locator('article').count(),lesson.slides.length);
      for (const [i,s] of lesson.slides.entries()){
        const slide=page.locator('article:visible');
        assert.equal(await slide.getAttribute('aria-label'),s.title);
        const expected=s.scene.filter(e=>e.type==='text').flatMap(e=>e.text.replace(/\r\n?/g,'\n').split('\n').map(text=>({text,x:e.x,w:e.w})));
        const measured=await slide.locator('svg text').evaluateAll(elements=>elements.map(el=>{
          const b=el.getBBox();return {text:el.textContent,x:b.x,y:b.y,w:b.width,h:b.height};
        }));
        assert.deepEqual(measured.map(e=>e.text),expected.map(e=>e.text));
        for(const [k,b] of measured.entries()){
          const e=expected[k];
          if(b.x<e.x-3 || b.x+b.w>e.x+e.w+3 || b.y< -2 || b.y+b.h>722)
            issues.push(`第${i+1}页 文本超出安排的范围：${b.text}`);
          for(const a of measured.slice(0,k)){
            const area=Math.max(0,Math.min(b.x+b.w,a.x+a.w)-Math.max(b.x,a.x))*Math.max(0,Math.min(b.y+b.h,a.y+a.h)-Math.max(b.y,a.y));
            if(area>0.32*Math.min(b.w*b.h,a.w*a.h) && area>12)
              issues.push(`第${i+1}页 两段文字相交：${a.text} / ${b.text}`);
          }
        }
        const svg=await slide.locator('svg').boundingBox(),nav=await page.locator('nav').boundingBox();
        assert(svg.y+svg.height<=nav.y+1);
        const pictures=await slide.locator('image').evaluateAll(es=>es.map(e=>e.getAttribute('href') || e.getAttributeNS('http://www.w3.org/1999/xlink','href')));
        assert(pictures.every(src=>src?.startsWith('data:image/')));
        assert.equal(pictures.length,s.scene.filter(e=>e.type==='image').length);
        assert.equal(await page.locator('details').evaluate(el=>el.open),false);
        if(shots && width===1280)await slide.screenshot({path:path.join(shots,`html-${String(i+1).padStart(2,'0')}.png`)});
        await page.locator('summary').click();
        const notes=await page.locator('details section>div:visible').innerText();
        if(s.minutes!=null)assert.equal(notes.split('\n')[0].trim(),s.minutes+' 分钟');
        if(s.notes)assert(notes.includes(s.notes));
        if(s.answer)assert(notes.includes(s.answer));
        if(i<lesson.slides.length-1)await page.keyboard.press('ArrowRight');
      }
      if(lesson.slides.length>1){
        await page.keyboard.press('ArrowLeft');await page.keyboard.press('ArrowRight');
        assert.equal(await page.locator('details').evaluate(el=>el.open),false);
      }
      await page.close();
    }
  } finally {await browser.close();}
  for(const issue of new Set(issues))console.error(issue);
  console.log(lesson.title,lesson.slides.length+' 页，已检查两种离线投影视口。');
  if(issues.length)process.exitCode=2;
})().catch(error=>{console.error(error);process.exitCode=1});
