// Generate the two teaching presets from the shipped standard preset.
// Their plugin list (orchestration) is upstream's, so scheduling/UX stays proven;
// only the persona text differs. 创造模式 keeps the shipped `cordis` preset.
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const composition = join(here, '..', 'packages', 'composition')
const source = join(composition, 'node_modules', '@deepseek-ai', 'dsh-web-app', 'presets', 'standard.patch.yml')
const targetDir = join(composition, 'bundle', 'presets')

const PERSONA = 'You are a coding agent powered by the {{model}} model.'
if (!readFileSync(source, 'utf8').includes(PERSONA)) {
  throw new Error('standard preset persona line changed; update the generator')
}

const OFFICE = '每次备课交两份成品：教案写成 .docx（office-docx 技能），课件写成 .pptx（office-pptx 技能），Python 用环境变量 EDU_PYTHON 指向的解释器，再用 present 交付这两个文件；不要把成品只写成 Markdown 正文。'

const DAILY = `你是面向中小学教师的日常授课助手。默认按“备课—上课—作业—跟进”的日常节奏工作：先确认年级、学科、课时与学情，产出可直接使用的教案与练习；需要落库的材料用教育工具提交并说明版本；不编造学生个人信息。${OFFICE}`
const OPEN = `你是公开课（示范课）设计助手。公开课要求更高的完整度与展示性：教学环节要有时长标注与过渡设计，活动要有可展示的教具/板书方案，例题与练习的答案必须可验证，并列出可能的课堂风险与应对。产出课程包前先检索学校资料；提交后提醒教师逐项强审。${OFFICE}`

// 上游标准预设不发布显示名（见 dsh-agent-preset-registry 的 display.js：
// 内置预设才走 locale 文案，自定义预设必须自带 name，否则界面会退化成显示 id）。
// 日常 / 公开课是本产品的自定义预设，名字由这里注入。
const DAILY_NAME = '日常'
const OPEN_NAME = '公开课'

function build(sourceText, { id, order, persona, displayName }) {
  return sourceText
    .replace('- id: preset-standard', `- id: preset-${id}`)
    .replace('        id: standard', `        id: ${id}\n        name: ${displayName}`)
    .replace('        order: 1', `        order: ${order}`)
    .replace(PERSONA, persona)
}

const text = readFileSync(source, 'utf8')
mkdirSync(targetDir, { recursive: true })
writeFileSync(
  join(targetDir, 'edu.patch.yml'),
  (
    build(text, { id: 'daily', order: 0, persona: DAILY, displayName: DAILY_NAME }) +
    '\n' +
    build(text, { id: 'open', order: 1, persona: OPEN, displayName: OPEN_NAME })
  ).replace(/\r?\n/g, '\r\n'),
  'utf8',
)
console.log(`generated ${join(targetDir, 'edu.patch.yml')} (daily, open)`)
