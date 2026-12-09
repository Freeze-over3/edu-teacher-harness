from pathlib import Path
import json
from playwright.sync_api import sync_playwright
base=Path(__file__).resolve().parent
with sync_playwright() as p:
 b=p.chromium.launch(channel="msedge",headless=True)
 try:
  page=b.new_page(viewport={"width":1432,"height":920},accept_downloads=True)
  errors=[]
  page.on('pageerror',lambda e:errors.append(str(e)))
  page.set_default_timeout(4200)
  page.goto((base/'独立题库.html').as_uri())
  l=page.locator
  print('initial',l('#stat').inner_text(),errors,flush=True)
  assert l('.question').count()==10
  assert l('#grade option').count()==8
  assert int(l('#stat').inner_text().split()[0])>=4000
  for grade in range(1,8):
   l('#grade').select_option(str(grade))
   assert l('.question').count()==10
   assert ('信息科技' in l('#subject').inner_text())==(grade>=3)
   assert '生物' not in l('#subject').inner_text()
  l('#reset').click()
  l('#grade').select_option("7");l('#subject').select_option("数学")
  assert l('.question').count()==10
  l('#type').select_option('解答题');l('#difficulty').select_option("提高")
  l('#query').fill('绝对值');assert l('.question').count()>=1
  l('summary').first.click();assert l('.answer').first.is_visible()
  l('.pick').first.click();assert l('#count').inner_text()=='1'
  l('#reset').click();l('#next').click();l('#addPage').click();assert l('#count').inner_text()=='11'
  l('#showSelected').click();assert l('#pages').inner_text()=='/ 2 页'
  l('#allAnswers').click();assert l('details[open]').count()==10
  l('button[aria-label="下移第 1 题"]').click()
  l('#title').fill('单元测试')
  with page.expect_download() as event:l('#export').click()
  assert event.value.suggested_filename=='单元测试.json'
  rows=json.loads(Path(event.value.path()).read_text(encoding='utf-8'))
  assert len(rows)==11 and rows[1]['topic']=='绝对值' and len(rows[1])==10
  l('#preview').click()
  assert l('#questions .stem').count()==11 and l('#answers .reply').count()==11
  page.emulate_media(media='print')
  pdf=page.pdf(prefer_css_page_size=True)
  assert len(pdf)>20000
  page.emulate_media(media='screen')
  l('#withAnswers').uncheck();assert l('#answerSheet').is_hidden()
  page.emulate_media(media='print');assert len(page.pdf(prefer_css_page_size=True))<len(pdf)
  page.emulate_media(media='screen')
  l('#back').click();page.reload();assert l('#count').inner_text()=='11'
  l('#webBtn').click();assert l('#site a').first.get_attribute('href')=='https://zujuan.xkw.com/'
  if (base/'data/学科网目录.json').exists():
   expected=len(json.loads((base/'data/学科网目录.json').read_text(encoding='utf-8-sig')))
   assert l('#webList .resource a').count()==expected
   print('web links',expected)
   l('#webSubject').select_option('数学');l('#webQuery').fill('同位角')
   assert l('#webList .resource').count()>0
   print(l('#webStat').inner_text())
  l('#localBtn').click();page.once('dialog',lambda d:d.accept());l('#clear').click()
  assert l('#count').inner_text()=='0'
  for width in [1024,780,430,360]:
   page.set_viewport_size({'width':width,'height':820})
   print('width',width,page.evaluate('document.body.scrollWidth'),flush=True)
   assert page.evaluate('document.body.scrollWidth')<=width
  print('PASS',len(pdf),errors)
  assert not errors
 finally:b.close()
