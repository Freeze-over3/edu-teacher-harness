/**
 * 教育能力：Host 进程内的原生工具。
 *
 * L2 特化的关键一步——工具不再经 MCP 子进程，而是像上游工具一样注册在 `ctx.tools`：
 * 同一个进程、同一套工具管线（审批、超时、结果物化），教育能力从此在 harness 内部。
 *
 * 数据来自教师本机服务（127.0.0.1），由启动器注入 `EDU_LOCAL_URL`；
 * 本机服务再持教师令牌去访问校内中心。这个进程里没有任何模型密钥或教师令牌。
 */

const DEFAULT_LOCAL = 'http://127.0.0.1:8811'

import { stat } from 'node:fs/promises'
import { extname, isAbsolute, relative, resolve } from 'node:path'

/** @type {string} */
export const name = 'edu-tools'

/** @type {string[]} */
export const inject = ['tools']

const TEXT_OUTPUT = {
  schema: {
    type: 'object',
    properties: { text: { type: 'string' } },
    required: ['text'],
    additionalProperties: false,
  },
  render(_args, value) {
    return [{ type: 'text', text: value.text }]
  },
}

function text(value) {
  const rendered = typeof value === 'string' ? value : JSON.stringify(value, null, 2)
  return rendered.length > 20000 ? `${rendered.slice(0, 20000)}\n…（已截断）` : rendered
}

function required(args, key) {
  const value = args?.[key]
  if (typeof value !== 'string' || value.trim() === '') throw new Error(`缺少参数 ${key}`)
  return value
}

async function call(method, path, body) {
  const base = (process.env.EDU_LOCAL_URL || DEFAULT_LOCAL).replace(/\/+$/, '')
  const response = await fetch(base + path, {
    method,
    headers: {
      Accept: 'application/json',
      ...body ? { 'Content-Type': 'application/json' } : {},
    },
    body: body ? JSON.stringify(body) : undefined,
  })
  const textBody = await response.text()
  let data = null
  try { data = textBody ? JSON.parse(textBody) : null } catch { data = null }
  if (!response.ok) {
    const message = data?.error?.message || `HTTP ${response.status}`
    throw new Error(message)
  }
  return data
}

const ATTACH_TYPES = {
  '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  '.pptx': 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
}
const MAX_ATTACH = 20 * 1024 * 1024

/**
 * 把会话里生成的教案/课件登记到课程包：只接受教师工作区里的文件。
 * @param args - `{ plan_id, path }`；path 相对工作区。
 * @returns 本机文件记录。
 */
async function attachLessonFile(args) {
  const planId = required(args, 'plan_id')
  const path = required(args, 'path')
  const base = resolve(process.env.EDU_WORKSPACE_ROOT || process.cwd())
  // 相对路径按工作区解析；绝对路径也接受，但必须落在工作区内——
  // 模型两种写法都常见，拒绝一种只会让它多绕一步。
  const target = resolve(base, path)
  const rel = relative(base, target)
  if (!rel || rel.startsWith('..') || isAbsolute(rel)) throw new Error('文件必须位于教师工作区内')
  if (!ATTACH_TYPES[extname(target).toLowerCase()]) throw new Error('只接受 .docx 教案与 .pptx 课件')
  const info = await stat(target)
  if (info.size > MAX_ATTACH) throw new Error('文件超过 20 MB')
  return call('POST', `/api/lesson-plans/${encodeURIComponent(planId)}/files`, { path: target })
}

/** 图片读取与教案附件共用同一条边界：文件必须落在教师工作区内，防止模型借 OCR 读取任意本机文件。 */
function assertWorkspaceImagePath(raw) {
  const value = required({ path: raw }, 'path')
  const base = resolve(process.env.EDU_WORKSPACE_ROOT || process.cwd())
  const target = resolve(base, value)
  const rel = relative(base, target)
  if (!rel || rel.startsWith('..') || isAbsolute(rel)) throw new Error('图片必须位于教师工作区内')
  return target
}

/** name, description, parameters, and one request builder. */
const SPECS = [
  {
    name: 'edu_whoami',
    description: '返回当前登录教师与所属学校。',
    parameters: { type: 'object', properties: {}, additionalProperties: false },
    run: () => call('GET', '/api/auth/me'),
  },
  {
    name: 'edu_list_classes',
    description: '列出本校班级以及当前教师在每个班的任课数与课表格数。',
    parameters: { type: 'object', properties: {}, additionalProperties: false },
    run: () => call('GET', '/api/org/classes'),
  },
  {
    name: 'edu_my_week',
    description: '返回当前教师未来几天的课表（跳过周末）。',
    parameters: {
      type: 'object',
      properties: { days: { type: 'integer', minimum: 1, maximum: 10 } },
      additionalProperties: false,
    },
    run: (args) => call('GET', `/api/org/my-week?days=${Number(args.days || 3)}`),
  },
  {
    name: 'edu_search_knowledge',
    description:
      '检索公共库、校本资料（校内中心）与教师个人资料（本机），用于备课引用。返回命中片段、来源与权限档；命中才引用，不要编造来源。',
    parameters: {
      type: 'object',
      properties: {
        query: { type: 'string', description: '检索词，至少 2 个字' },
        limit: { type: 'integer', minimum: 1, maximum: 20 },
        purpose: { type: 'string', enum: ['generation', 'browse'], description: 'generation 用于生成内容（默认，受限素材会被过滤）；browse 仅供页面浏览' },
        module: { type: 'string', description: 'lesson/homework/class-edu/meeting' },
      },
      required: ['query'],
      additionalProperties: false,
    },
    run: (args) => call('GET', `/api/knowledge/search?q=${encodeURIComponent(args.query)}&limit=${Number(args.limit || 8)}&purpose=${encodeURIComponent(args.purpose || 'generation')}&module=${encodeURIComponent(args.module || '')}`),
  },
  {
    name: 'edu_request_access',
    description:
      '为完成当前任务申请临时访问受控/班级资料。调用只生成申请，教师一键批准后才可检索；批准前不要假设能看到内容。只申请真正需要的最少文档。',
    parameters: {
      type: 'object',
      properties: {
        document_ids: {
          type: 'array',
          items: { type: 'string' },
          minItems: 1,
          maxItems: 20,
          description: '需要临时访问的资料 id（从检索结果或教师指定中取得）',
        },
        reason: { type: 'string', minLength: 4, description: '为什么需要这些资料（会展示给教师）' },
        ttl_hours: { type: 'integer', minimum: 1, maximum: 24, description: '批准后的有效期，默认 8 小时' },
      },
      required: ['document_ids', 'reason'],
      additionalProperties: false,
    },
    run: (args) => call('POST', '/api/kb/access-requests', {
      document_ids: args.document_ids,
      reason: args.reason,
      ttl_hours: Number(args.ttl_hours || 8),
    }),
  },
  {
    name: 'edu_class_summary',
    description: '查看班级/学生资料的聚合学情摘要（只有计数，不含标题与正文），用于差异化备课与讲评。',
    parameters: { type: 'object', properties: {}, additionalProperties: false },
    run: () => call('GET', '/api/kb/zones/class/summary'),
  },
  {
    name: 'edu_publish_to_school',
    description:
      '把教师确认过的教案或会议纪要提交到校本库审核。只提交，不直接共享；管理员通过后才进入校本库。',
    parameters: {
      type: 'object',
      properties: {
        source: { type: 'string', enum: ['lesson', 'homework', 'meeting'], description: '要共享的是课程包、作业讲评稿还是会议纪要' },
        id: { type: 'string', description: '课程包 id 或会议 id' },
      },
      required: ['source', 'id'],
      additionalProperties: false,
    },
    run: (args) => call('POST', '/api/kb/publish', { source: args.source, id: args.id }),
  },
  {
    name: 'edu_read_image',
    description: '读取本机图片（教材页、板书照片、截图）中的文字，返回给模型作为教案/讲评的证据；图片只发到校内 OCR，不发公网。',
    parameters: {
      type: 'object',
      properties: {
        path: { type: 'string', description: '图片在本机的完整路径（png/jpg/webp，≤8MB）' },
        prompt: { type: 'string', description: '可选：针对图片的具体问题（例如“这张统计图说明什么”）' },
      },
      required: ['path'],
      additionalProperties: false,
    },
    run: (args) => call('POST', '/api/kb/vision', { path: assertWorkspaceImagePath(args.path), prompt: args.prompt || '' }),
  },
  {
    name: 'edu_save_homework_set',
    description:
      '保存一份班级作业套题草稿（由模型按课程内容与班级错因生成）。保存后教师需在作业页确认，确认后才能导出。',
    parameters: {
      type: 'object',
      properties: {
        class_id: { type: 'string', description: '班级 id' },
        student_id: { type: 'string', description: '特殊定制时只发给该学生；分层/统一作业留空' },
        layer: { type: 'string', enum: ['all', 'top', 'middle', 'bottom', 'special'], description: '分层：all 统一 / top 拓展层 / middle 提升层 / bottom 基础层 / special 特殊定制' },
        extra_scope: { type: 'string', description: '教师补充的作业范围，如背诵、抄写、口算' },
        subject: { type: 'string', description: '学科' },
        scope: { type: 'string', description: '知识点/章节范围' },
        difficulty: { type: 'string', enum: ['easy', 'medium', 'hard', 'mixed'] },
        questions: {
          type: 'array',
          minItems: 1,
          maxItems: 60,
          items: {
            type: 'object',
            properties: {
              stem: { type: 'string', description: '题干' },
              answer: { type: 'string', description: '答案' },
              explanation: { type: 'string', description: '解析（可选）' },
              knowledge_point: { type: 'string' },
              difficulty: { type: 'string' },
              type: { type: 'string', description: '基础/易错/变式等' },
              bloom_level: { type: 'integer', minimum: 1, maximum: 6, description: '认知层次：1记忆 2理解 3应用 4分析 5评价 6创造' },
              solo_level: { type: 'integer', minimum: 0, maximum: 4, description: '主观题 SOLO：0前结构 1单点 2多点 3关联 4抽象拓展' },
              scenario_type: { type: 'string', enum: ['常规', '新情境'], description: '常规题或新情境题' },
            },
            required: ['stem', 'answer'],
          },
        },
      },
      required: ['class_id', 'scope', 'questions'],
      additionalProperties: false,
    },
    run: (args) => call('POST', '/api/homework/sets', args),
  },
  {
    name: 'edu_list_homework_sets',
    description: '列出班级作业套题草稿与已确认套题。',
    parameters: {
      type: 'object',
      properties: {
        class_id: { type: 'string', description: '只看某个班级（可省略）' },
        limit: { type: 'integer', minimum: 1, maximum: 100 },
      },
      additionalProperties: false,
    },
    run: (args) => call('GET', '/api/homework/sets?class_id=' + encodeURIComponent(args.class_id || '') + '&limit=' + Number(args.limit || 20)),
  },
  {
    name: 'edu_publish_homework_set',
    description: '把已确认的班级作业套题发布。当前未配置外发渠道，只记录发布意图，不会真的发送到任何平台。',
    parameters: {
      type: 'object',
      properties: {
        set_id: { type: 'string' },
        note: { type: 'string', description: '发布备注（可选）' },
      },
      required: ['set_id'],
      additionalProperties: false,
    },
    run: (args) => call('POST', '/api/homework/sets/' + encodeURIComponent(args.set_id) + '/publish', { note: args.note || '' }),
  },
  {
    name: 'edu_student_analysis',
    description: '基于本机记录分析一名学生的情况，给出跟进建议与家校沟通建议；不调用云端模型、不生成标签。',
    parameters: {
      type: 'object',
      properties: { student_id: { type: 'string' } },
      required: ['student_id'],
      additionalProperties: false,
    },
    run: (args) => call('GET', '/api/class-edu/students/' + encodeURIComponent(args.student_id) + '/analysis'),
  },
  {
    name: 'edu_class_weak_points',
    description: '查看班级历史薄弱点（按知识点聚合的错题次数），用于下一次出题时加权。',
    parameters: {
      type: 'object',
      properties: {
        class_id: { type: 'string' },
        limit: { type: 'integer', minimum: 1, maximum: 100 },
      },
      required: ['class_id'],
      additionalProperties: false,
    },
    run: (args) => call('GET', '/api/homework/weak-points?class_id=' + encodeURIComponent(args.class_id) + '&limit=' + Number(args.limit || 20)),
  },
  {
    name: 'edu_adjust_homework_score',
    description: '教师人工改分：按题号覆盖建议分（0~1），重新汇总总分；已确认的成绩不能改。',
    parameters: {
      type: 'object',
      properties: {
        set_id: { type: 'string' },
        submission_id: { type: 'string' },
        scores: {
          type: 'array',
          items: {
            type: 'object',
            properties: { no: { type: 'integer' }, score: { type: 'number' } },
            required: ['no', 'score'],
          },
        },
      },
      required: ['set_id', 'submission_id', 'scores'],
      additionalProperties: false,
    },
    run: (args) => call('PATCH', '/api/homework/sets/' + encodeURIComponent(args.set_id) + '/submissions/' + encodeURIComponent(args.submission_id) + '/scores', { scores: args.scores }),
  },
  {
    name: 'edu_grade_homework_set',
    description: '批改一套已确认作业的已回收提交：客观题按答案规则判分，主观题去标识后由模型给建议分与依据。',
    parameters: {
      type: 'object',
      properties: { set_id: { type: 'string' } },
      required: ['set_id'],
      additionalProperties: false,
    },
    run: (args) => call('POST', '/api/homework/sets/' + encodeURIComponent(args.set_id) + '/grade', {}),
  },
  {
    name: 'edu_confirm_homework_grades',
    description: '教师确认批改结果：落库成绩并把错题写入学生错题历史，供下次出题参考。',
    parameters: {
      type: 'object',
      properties: { set_id: { type: 'string' } },
      required: ['set_id'],
      additionalProperties: false,
    },
    run: (args) => call('POST', '/api/homework/sets/' + encodeURIComponent(args.set_id) + '/grades/confirm', {}),
  },
  {
    name: 'edu_get_homework_set',
    description: '读取一套班级作业套题的完整题目与答案，用于教师确认或交给 office 技能导出。',
    parameters: {
      type: 'object',
      properties: { set_id: { type: 'string' } },
      required: ['set_id'],
      additionalProperties: false,
    },
    run: (args) => call('GET', '/api/homework/sets/' + encodeURIComponent(args.set_id)),
  },
  {
    name: 'edu_confirm_homework_set',
    description: '教师确认一套班级作业套题；确认前请逐题核对答案。',
    parameters: {
      type: 'object',
      properties: { set_id: { type: 'string' } },
      required: ['set_id'],
      additionalProperties: false,
    },
    run: (args) => call('POST', '/api/homework/sets/' + encodeURIComponent(args.set_id) + '/confirm', {}),
  },
  {
    name: 'edu_lesson_plan_spec',
    description: '返回课程包的结构规范：允许的内容块、字段、最小值与校验规则。写课程包前先调用。',
    parameters: { type: 'object', properties: {}, additionalProperties: false },
    run: () => call('GET', '/api/lesson-plans/spec'),
  },
  {
    name: 'edu_list_lesson_plans',
    description: '列出教师已提交的课程包（最新在前），含版本、状态与成品文件数。',
    parameters: {
      type: 'object',
      properties: { limit: { type: 'integer', minimum: 1, maximum: 200 } },
      additionalProperties: false,
    },
    run: (args) => call('GET', `/api/lesson-plans?limit=${Number(args.limit || 20)}`),
  },
  {
    name: 'edu_get_lesson_plan',
    description: '按课程包 id 读取内容，可指定历史版本。',
    parameters: {
      type: 'object',
      properties: {
        plan_id: { type: 'string' },
        version: { type: 'integer', minimum: 1 },
      },
      required: ['plan_id'],
      additionalProperties: false,
    },
    run: (args) => {
      const suffix = args.version ? `?version=${Number(args.version)}` : ''
      return call('GET', `/api/lesson-plans/${encodeURIComponent(required(args, 'plan_id'))}${suffix}`)
    },
  },
  {
    name: 'edu_save_lesson_plan',
    description: '提交一份课程包。文档会被规范化并校验；返回标题、版本号与校验提示。',
    parameters: {
      type: 'object',
      properties: {
        document: { type: 'object', description: '课程包文档：{meta:{...}, blocks:[...]}' },
        title: { type: 'string' },
      },
      required: ['document'],
      additionalProperties: false,
    },
    run: (args) => call('POST', '/api/lesson-plans', { document: args.document, title: args.title }),
  },
  {
    name: 'edu_confirm_lesson_plan',
    description: '确认课程包当前版本：三项人工核对必须全部给齐，确认后状态变为 confirmed。',
    parameters: {
      type: 'object',
      properties: {
        plan_id: { type: 'string' },
        manual_checks: { type: 'array', items: { type: 'string' } },
        note: { type: 'string' },
      },
      required: ['plan_id', 'manual_checks'],
      additionalProperties: false,
    },
    run: (args) => call('POST', `/api/lesson-plans/${encodeURIComponent(required(args, 'plan_id'))}/confirm`, {
      checks: { manual: args.manual_checks },
      note: args.note || '',
    }),
  },
  {
    name: 'edu_attach_lesson_file',
    description: '把教师工作区里的 .docx 教案或 .pptx 课件登记到课程包，备课页即可下载；文件留在本机。',
    parameters: {
      type: 'object',
      properties: {
        plan_id: { type: 'string' },
        path: { type: 'string', description: '相对教师工作区的文件路径' },
      },
      required: ['plan_id', 'path'],
      additionalProperties: false,
    },
    run: (args) => attachLessonFile(args),
  },
  {
    name: 'edu_request_confirmation',
    description:
      '分发或对外发送前登记一条确认。高风险必须写明理由并逐条确认；低风险可批量且带撤销窗口。',
    parameters: {
      type: 'object',
      properties: {
        kind: { type: 'string', description: '例如 homework_assign / external_send / archive' },
        title: { type: 'string' },
        risk: { type: 'string', enum: ['low', 'medium', 'high'] },
        summary: { type: 'string' },
        rationale: { type: 'string', description: '高风险必填：为什么必须这样做' },
      },
      required: ['title', 'risk'],
      additionalProperties: false,
    },
    run: (args) => call('POST', '/api/confirmations', {
      kind: args.kind || 'generic',
      title: args.title,
      risk: args.risk,
      summary: args.summary || '',
      payload: args.rationale ? { rationale: args.rationale } : {},
    }),
  },
  {
    name: 'edu_list_todos',
    description: '列出当前教师的待办（默认不含积压与已完成）。',
    parameters: {
      type: 'object',
      properties: {
        limit: { type: 'integer', minimum: 1, maximum: 100 },
        include_backlog: { type: 'boolean' },
      },
      additionalProperties: false,
    },
    run: (args) => call('GET', `/api/workflow/todos?limit=${Number(args.limit || 20)}&include_backlog=${args.include_backlog ? 'true' : 'false'}`),
  },
  {
    name: 'edu_save_meeting_minutes',
    description:
      '把一次会议记录保存到本机：标题与纪要必填，待办逐条给出 {text, owner, due}。会议数据只留本机，不上传校内中心。',
    parameters: {
      type: 'object',
      properties: {
        title: { type: 'string', description: '会议标题，例如「九年级数学备课组会」' },
        held_at: { type: 'string', description: '会议日期，YYYY-MM-DD；留空为今天' },
        participants: { type: 'string', description: '参会人，逗号或顿号分隔' },
        summary: { type: 'string', description: '一句话摘要' },
        minutes: { type: 'string', description: '会议纪要全文' },
        actions: {
          type: 'array',
          description: '待办数组，每项写清做什么；owner 与 due 可留空',
          items: {
            type: 'object',
            properties: {
              text: { type: 'string', description: '要做什么（必填）' },
              owner: { type: 'string', description: '负责人' },
              due: { type: 'string', description: '截止时间，YYYY-MM-DD 或一句说明' },
            },
            required: ['text'],
            additionalProperties: false,
          },
        },
      },
      required: ['title', 'minutes'],
      additionalProperties: false,
    },
    run: (args) => call('POST', '/api/meetings', {
      title: args.title,
      held_at: args.held_at || '',
      participants: args.participants || '',
      summary: args.summary || '',
      minutes: args.minutes,
      actions: args.actions || [],
    }),
  },
  {
    name: 'edu_list_meetings',
    description: '列出本机会议记录（最新在前），含会议时间、参会人与待办条数。',
    parameters: {
      type: 'object',
      properties: { limit: { type: 'integer', minimum: 1, maximum: 200 } },
      additionalProperties: false,
    },
    run: (args) => call('GET', `/api/meetings?limit=${Number(args.limit || 20)}`),
  },
  {
    name: 'edu_get_meeting',
    description: '按会议 id 读取纪要全文与待办。',
    parameters: {
      type: 'object',
      properties: { meeting_id: { type: 'string', description: '会议 id（edu_list_meetings 返回的 id）' } },
      required: ['meeting_id'],
      additionalProperties: false,
    },
    run: (args) => call('GET', `/api/meetings/${encodeURIComponent(required(args, 'meeting_id'))}`),
  },
  {
    name: 'edu_list_homework',
    description: '列出本机作业（最新在前），含样本份数与本机规则生成的讲评草稿状态。',
    parameters: {
      type: 'object',
      properties: {
        status: { type: 'string', description: '按状态过滤：open / done / 空串表示不过滤' },
        limit: { type: 'integer', minimum: 1, maximum: 200 },
      },
      additionalProperties: false,
    },
    run: (args) => call('GET', `/api/homework/assignments?limit=${Number(args.limit || 20)}&status=${encodeURIComponent(args.status || '')}`),
  },
  {
    name: 'edu_create_homework',
    description: '新建一次作业。样本份数必须写清：翻看了几份（sample_count）与总份数（sample_total），否则统计口径不可信。',
    parameters: {
      type: 'object',
      properties: {
        title: { type: 'string', description: '作业标题，如「第三单元练习」' },
        subject: { type: 'string' },
        class_id: { type: 'string' },
        sample_total: { type: 'integer', minimum: 0, maximum: 200, description: '应交总份数' },
        sample_count: { type: 'integer', minimum: 0, maximum: 200, description: '实际翻看的份数' },
      },
      required: ['title'],
      additionalProperties: false,
    },
    run: (args) => call('POST', '/api/homework/assignments', {
      title: args.title,
      subject: args.subject || '',
      class_id: args.class_id || '',
      sample_total: Number(args.sample_total || 0),
      sample_count: Number(args.sample_count || 0),
    }),
  },
  {
    name: 'edu_record_error',
    description: '记录某题的共性错因。份数不得超过翻看的份数，错因条数也不得超过样本数。',
    parameters: {
      type: 'object',
      properties: {
        assignment_id: { type: 'string' },
        no: { type: 'string', description: '题号' },
        knowledge_point: { type: 'string' },
        error_type: { type: 'string', description: '错因，如「符号错误」' },
        count: { type: 'integer', minimum: 0, maximum: 200, description: '多少份错在同一原因' },
        note: { type: 'string' },
      },
      required: ['assignment_id', 'count'],
      additionalProperties: false,
    },
    run: (args) => call('POST', `/api/homework/assignments/${encodeURIComponent(required(args, 'assignment_id'))}/errors`, {
      no: args.no || '',
      knowledge_point: args.knowledge_point || '',
      error_type: args.error_type || '',
      count: Number(args.count || 0),
      note: args.note || '',
    }),
  },
  {
    name: 'edu_generate_review',
    description: '按已记录的共性错因生成本机讲评草稿（规则生成，不调模型）；重生成会刷新草稿。',
    parameters: {
      type: 'object',
      properties: { assignment_id: { type: 'string' } },
      required: ['assignment_id'],
      additionalProperties: false,
    },
    run: (args) => call('POST', `/api/homework/assignments/${encodeURIComponent(required(args, 'assignment_id'))}/review`),
  },
  {
    name: 'edu_confirm_review',
    description: '确认讲评稿。必审两项：错因判断准确、补练与错因匹配（error_cause_accurate / practice_fit）。',
    parameters: {
      type: 'object',
      properties: {
        assignment_id: { type: 'string' },
        manual_checks: { type: 'array', items: { type: 'string' } },
        note: { type: 'string' },
      },
      required: ['assignment_id', 'manual_checks'],
      additionalProperties: false,
    },
    run: (args) => call('POST', `/api/homework/assignments/${encodeURIComponent(required(args, 'assignment_id'))}/review/confirm`, {
      manual: args.manual_checks,
      note: args.note || '',
    }),
  },
  {
    name: 'edu_list_students',
    description: '列出学生名册；可按班级过滤。',
    parameters: {
      type: 'object',
      properties: { class_id: { type: 'string', description: '留空表示全部班级' } },
      additionalProperties: false,
    },
    run: (args) => call('GET', `/api/class-edu/students?class_id=${encodeURIComponent(args.class_id || '')}`),
  },
  {
    name: 'edu_add_student',
    description: '在学生名册里新增一名学生。只写身份字段，不写画像与评价。',
    parameters: {
      type: 'object',
      properties: {
        class_id: { type: 'string' },
        name: { type: 'string' },
        student_no: { type: 'string', description: '学号（可空）' },
        seat_no: { type: 'string', description: '座位号（可空）' },
      },
      required: ['name'],
      additionalProperties: false,
    },
    run: (args) => call('POST', '/api/class-edu/students', {
      class_id: args.class_id || '',
      name: args.name,
      student_no: args.student_no || '',
      seat_no: args.seat_no || '',
    }),
  },
  {
    name: 'edu_add_observation',
    description: '给学生记一条观察记录。只写可核实的事实（时间、地点、做了什么），不写「懒」「笨」这类评价标签。',
    parameters: {
      type: 'object',
      properties: {
        student_id: { type: 'string' },
        detail: { type: 'string', description: '事实描述，至少 10 个字' },
        title: { type: 'string' },
        occurred_on: { type: 'string', description: '发生日期 YYYY-MM-DD' },
      },
      required: ['student_id', 'detail'],
      additionalProperties: false,
    },
    run: (args) => call('POST', `/api/class-edu/students/${encodeURIComponent(required(args, 'student_id'))}/notes`, {
      kind: 'observation',
      detail: args.detail,
      title: args.title || '',
      occurred_on: args.occurred_on || '',
    }),
  },
  {
    name: 'edu_create_followup_card',
    description: '建一张三段式跟进卡：观察（observe）、证据（evidence）、下一步（next_step）。',
    parameters: {
      type: 'object',
      properties: {
        student_id: { type: 'string' },
        observe: { type: 'string' },
        evidence: { type: 'string', description: '具体证据，不能只写「表现不好」' },
        next_step: { type: 'string' },
        due_on: { type: 'string', description: '下次跟进日期 YYYY-MM-DD' },
      },
      required: ['student_id', 'observe', 'evidence', 'next_step'],
      additionalProperties: false,
    },
    run: (args) => call('POST', `/api/class-edu/students/${encodeURIComponent(required(args, 'student_id'))}/cards`, {
      observe: args.observe,
      evidence: args.evidence,
      next_step: args.next_step,
      due_on: args.due_on || '',
    }),
  },
  {
    name: 'edu_review_followup_card',
    description: '推进跟进卡状态（如 done / follow_up / close），并记下一句结论。',
    parameters: {
      type: 'object',
      properties: {
        card_id: { type: 'string' },
        state: { type: 'string', description: 'done / follow_up / close' },
        note: { type: 'string' },
        next_due_on: { type: 'string' },
      },
      required: ['card_id', 'state'],
      additionalProperties: false,
    },
    run: (args) => call('POST', `/api/class-edu/cards/${encodeURIComponent(required(args, 'card_id'))}/review`, {
      state: args.state,
      note: args.note || '',
      next_due_on: args.next_due_on || '',
    }),
  },
  {
    name: 'edu_list_exam_papers',
    description: '列出某个班级已导入的大考/段考试卷（名称、学科、考试日期、满分、年级人数）。用于成绩诊断前选择要分析的试卷。',
    parameters: {
      type: 'object',
      properties: { class_id: { type: 'string', description: '班级 id' } },
      additionalProperties: false,
    },
    run: (args) => call('GET', '/api/analysis/exam-papers?class_id=' + encodeURIComponent(args.class_id || '')),
  },
  {
    name: 'edu_exam_class_stats',
    description: '获取一次大考/段考的班级统计（均分/中位数/标准差/及格优秀低分率/分数段分布/知识点得分率排行/难度区分度信度/分层与需重点关注/年级排名分布/历次趋势）。数据由统计层确定性算出，供生成班级诊断报告。',
    parameters: {
      type: 'object',
      properties: { paper_id: { type: 'string', description: '试卷 id（由 edu_list_exam_papers 取得）' } },
      required: ['paper_id'],
      additionalProperties: false,
    },
    run: (args) => call('GET', '/api/analysis/exam-papers/' + encodeURIComponent(required(args, 'paper_id')) + '/stats'),
  },
  {
    name: 'edu_exam_student_stats',
    description: '获取一次大考/段考中单个学生的统计（总分/班级年级排名/得分率/知识点强弱对比/失分题/历次走势）。用于生成个体诊断报告。',
    parameters: {
      type: 'object',
      properties: {
        paper_id: { type: 'string', description: '试卷 id' },
        student_id: { type: 'string', description: '学生 id' },
      },
      required: ['paper_id', 'student_id'],
      additionalProperties: false,
    },
    run: (args) => call('GET', '/api/analysis/exam-papers/' + encodeURIComponent(required(args, 'paper_id')) + '/students/' + encodeURIComponent(required(args, 'student_id')) + '/stats'),
  },
  {
    name: 'edu_homework_class_stats',
    description: '获取一个班级的平时作业统计（提交率/迟交/平均正确率/薄弱知识点/等级分布/订正率）。用于生成班级作业诊断报告。',
    parameters: {
      type: 'object',
      properties: {
        class_id: { type: 'string', description: '班级 id' },
        subject: { type: 'string', description: '学科（可省略，省略则统计全部学科）' },
      },
      required: ['class_id'],
      additionalProperties: false,
    },
    run: (args) => call('GET', '/api/analysis/homework-stats?class_id=' + encodeURIComponent(required(args, 'class_id')) + '&subject=' + encodeURIComponent(args.subject || '')),
  },
  {
    name: 'edu_homework_student_stats',
    description: '获取单个学生的平时作业统计（提交/迟交/未交、逐次正确率走势、薄弱知识点、订正率）。用于生成个体作业诊断报告。',
    parameters: {
      type: 'object',
      properties: {
        class_id: { type: 'string', description: '班级 id' },
        student_id: { type: 'string', description: '学生 id' },
        subject: { type: 'string', description: '学科（可省略）' },
      },
      required: ['class_id', 'student_id'],
      additionalProperties: false,
    },
    run: (args) => call('GET', '/api/analysis/homework-stats/students/' + encodeURIComponent(required(args, 'student_id')) + '?class_id=' + encodeURIComponent(required(args, 'class_id')) + '&subject=' + encodeURIComponent(args.subject || '')),
  },
  {
    name: 'edu_import_exam_paper',
    description: '导入一次大考/段考的完整成绩数据：试卷头（名称/学科/日期/满分/年级人数）+ 逐题定义（题号/满分/知识点）+ 学生成绩（总分/班级年级排名/逐题得分）。导入后可用 edu_exam_class_stats / edu_exam_student_stats 生成诊断报告。排名仅教师端诊断使用。',
    parameters: {
      type: 'object',
      properties: {
        class_id: { type: 'string', description: '班级 id' },
        name: { type: 'string', description: '考试名称，如「初三上期中」' },
        subject: { type: 'string', description: '学科' },
        exam_on: { type: 'string', description: '考试日期 YYYY-MM-DD' },
        full_score: { type: 'number', description: '满分，默认 100' },
        grade_count: { type: 'integer', description: '年级人数；0 或省略表示无年级常模' },
        questions: {
          type: 'array',
          minItems: 1,
          items: {
            type: 'object',
            properties: {
              question_no: { type: 'string', description: '题号，如 T1' },
              full_score: { type: 'number', description: '该题满分' },
              kp_ids: { type: 'array', items: { type: 'string' }, description: '知识点标签' },
            },
            required: ['question_no', 'full_score'],
          },
          description: '逐题定义（题号/满分/知识点标签）',
        },
        scores: {
          type: 'array',
          minItems: 1,
          items: {
            type: 'object',
            properties: {
              student_id: { type: 'string', description: '学生 id' },
              total_score: { type: 'number', description: '总分' },
              class_rank: { type: 'integer', description: '班级排名（可选）' },
              grade_rank: { type: 'integer', description: '年级排名（可选）' },
              question_scores: {
                type: 'array',
                items: {
                  type: 'object',
                  properties: {
                    question_no: { type: 'string' },
                    score: { type: 'number' },
                  },
                  required: ['question_no', 'score'],
                },
                description: '逐题得分',
              },
            },
            required: ['student_id', 'total_score'],
          },
          description: '学生成绩列表',
        },
      },
      required: ['class_id', 'name', 'exam_on', 'questions', 'scores'],
      additionalProperties: false,
    },
    run: (args) => call('POST', '/api/analysis/exam-papers', {
      class_id: required(args, 'class_id'),
      name: required(args, 'name'),
      subject: args.subject || '',
      exam_on: required(args, 'exam_on'),
      full_score: Number(args.full_score || 100),
      grade_count: Number(args.grade_count || 0),
      questions: args.questions || [],
      scores: args.scores || [],
    }),
  },
  {
    name: 'edu_import_analysis_data',
    description: '导入学生的学情数据（成绩/行为/作答/知识点关系/量表），按 CSV 表头自动识别类型。支持：成绩（日期,分数,满分,学科）、行为（有效分钟,计划分钟,订正完成,错题总数,完成任务,计划任务,回顾次数,二次正确率）、作答（知识点,对错,难度,bloom,solo,情境,用时）、知识点关系（知识点id,前置知识点）。表头可用中文或英文别名。',
    parameters: {
      type: 'object',
      properties: {
        student_id: { type: 'string', description: '学生 id' },
        filename: { type: 'string', description: '文件名，如 score.csv' },
        content: { type: 'string', description: 'CSV 内容（第一行表头，后续为数据行）' },
        month: { type: 'string', description: '月份 YYYY-MM，用于无日期列时补全日期' },
      },
      required: ['student_id', 'filename', 'content'],
      additionalProperties: false,
    },
    run: (args) => call('POST', `/api/analysis/students/${required(args, 'student_id')}/upload`, {
      filename: required(args, 'filename'),
      content: Buffer.from(String(args.content || '')).toString('base64'),
      month: args.month || '',
    }),
  },
  {
    name: 'edu_set_student_target',
    description: '为学生设置目标分，用于学情分析 D3 学业表现与趋势的目标达成度计算。',
    parameters: {
      type: 'object',
      properties: {
        student_id: { type: 'string', description: '学生 id' },
        target_score: { type: 'number', description: '目标分，0–100' },
      },
      required: ['student_id', 'target_score'],
      additionalProperties: false,
    },
    run: (args) => call('POST', `/api/analysis/students/${required(args, 'student_id')}/target`, {
      target_score: Number(args.target_score),
    }),
  },
  {
    name: 'edu_launch_survey_round',
    description: '发起一次学生自评情意量表（学期初/期末各一次）。生成学生端链接，学生扫码或点链接核对姓名学号后自行填写；教师不逐人打分。返回的 url 发给学生。',
    parameters: {
      type: 'object',
      properties: {
        class_id: { type: 'string', description: '班级 id' },
        name: { type: 'string', description: '量表名称，如「期末自评」' },
        term: { type: 'string', description: '学期标识，如「2026秋」' },
      },
      required: ['class_id'],
      additionalProperties: false,
    },
    run: (args) => call('POST', '/api/analysis/survey-rounds', {
      class_id: required(args, 'class_id'),
      name: args.name || '学情自评',
      term: args.term || '',
    }),
  },
]

/**
 * Register every education tool on the Host tool registry.
 * @param ctx - Host plugin context.
 */
export function apply(ctx) {
  for (const spec of SPECS) {
    const definition = {
      name: spec.name,
      description: spec.description,
      parameters: spec.parameters,
      output: TEXT_OUTPUT,
      execute: async (args) => ({ text: text(await spec.run(args || {})) }),
    }
    ctx.effect(() => ctx.tools.register(definition))
  }
}
