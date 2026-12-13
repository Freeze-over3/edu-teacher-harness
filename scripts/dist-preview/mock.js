/* 教师工作台 · 预览用 mock 接口：拦截 fetch，不访问任何真实服务。 */
(function () {
  var today = '2026-12-12';
  /* 待办一律一次性（产品已取消重复待办）：state 可变，让「完成 / 撤回完成」在预览里真实生效 */
  var state = { todos: [
    { id: 't1', title: '整理第三单元备课稿', type: 'class.task_assigned', object_type: 'class', state: 'pending', due_at: today + 'T09:00:00' },
    { id: 't2', title: '批阅随堂练（第三单元）', type: 'class.homework.receipt', object_type: 'class', state: 'pending', due_at: today + 'T16:00:00' },
    { id: 't3', title: '联系家长反馈月考情况', type: 'class.parent.meeting', object_type: 'student', state: 'pending', due_at: '2026-12-15T10:00:00' },
    { id: 't4', title: '提交听课记录', type: 'school.meeting.action', object_type: 'school', state: 'pending', due_at: '2026-12-14T18:00:00' },
    { id: 't5', title: '更新校本资源库', type: 'school.knowledge.update', object_type: 'school', state: 'pending', due_at: '2026-12-18T12:00:00' },
    { id: 't6', title: '晨会点名', type: 'daily.task', object_type: 'class', state: 'done', due_at: '2026-12-11T07:40:00' },
    { id: 't7', title: '整理错题本', type: 'class.homework.receipt', object_type: 'class', state: 'done', due_at: '2026-12-10T17:00:00' },
    { id: 't8', title: '提交教学反思', type: 'lesson.plan.reflect', object_type: 'class', state: 'done', due_at: '2026-12-09T20:00:00' }
  ] };
  var events = [
    { id: 'e1', title: '关于期末教学安排的通知', read: false, created_at: '2026-12-12T09:20:00' },
    { id: 'e2', title: '本周五教研活动安排', read: false, created_at: '2026-12-11T15:40:00' },
    { id: 'e3', title: '校服征订与缴费提醒', read: true, created_at: '2026-12-10T08:05:00' },
    { id: 'e4', title: '关于加强校园安全的通知', read: false, created_at: '2026-12-09T17:10:00' }
  ];
  var minutes = [
    '　　1. 会议围绕单元整体教学设计展开，明确各环节用时与责任人。',
    '　　2. 统一第三单元课时分配，导入 3 分钟、探究 10 分钟、例题 12 分钟。',
    '　　3. 下周一交分层作业设计稿，安排一次同课异构。',
    '　　4. 本单元评价关注表达是否完整，不以对错一刀切。'
  ].join(String.fromCharCode(10));
  var meetings = [
    { id: 'm1', title: '第一次教研会', held_at: '2026-12-12T14:00:00', participants: '语文组全体', meeting_type: 'research' },
    { id: 'm2', title: '区级质量监测反馈', held_at: '2026-12-09T09:30:00', participants: '全体教师', meeting_type: 'general' },
    { id: 'm3', title: '安全教育培训', held_at: '2026-12-05T16:00:00', participants: '全校', meeting_type: 'safety_training' }
  ];
  var meetingDetail = {
    m1: { id: 'm1', title: '第一次教研会', held_at: '2026-12-12T14:00:00', participants: '语文组全体', meeting_type: 'research',
      summary: '本次教研会围绕单元整体教学设计与分层作业展开，明确了各环节时长与改进动作。',
      summary_points: ['统一第三单元课时分配', '下周一交分层作业设计稿', '安排一次同课异构'],
      point_due: { '下周一交分层作业设计稿': '2026-12-14' },
      actions: [{ text: '统一第三单元课时分配', category: 'class' }, { text: '下周一交分层作业设计稿', category: 'class' }],
      template: { label: '常规教研', sections: ['议题', '结论', '分工'] }, minutes: minutes },
    m2: { id: 'm2', title: '区级质量监测反馈', held_at: '2026-12-09T09:30:00', participants: '全体教师', meeting_type: 'general',
      summary: '通报本次监测情况与后续教学要求。', summary_points: ['质量分析会', '教学要求'], actions: [],
      template: { label: '常规教研', sections: ['议题', '结论'] }, minutes: minutes },
    m3: { id: 'm3', title: '安全教育培训', held_at: '2026-12-05T16:00:00', participants: '全校', meeting_type: 'safety_training',
      summary: '校园安全与应急演练安排。', summary_points: ['安全条例学习'], actions: [],
      template: { label: '常规教研', sections: ['议题', '结论'] }, minutes: minutes }
  };
  /* 班级与学生：与演示包数据库一致（七年级（2）班 40 人、五年级（1）班 36 人） */
  var classes = [
    { id: 'c1', name: '七年级（2）班', grade: '七年级', subject: '语文', student_count: 40, slot_count: 6 },
    { id: 'c2', name: '五年级（1）班', grade: '五年级', subject: '语文', student_count: 36, slot_count: 6 }
  ];
  /* 学生名单直接取自演示包数据库，与真实班级一一对应（40 / 36 人，姓名唯一） */
  var GRADE7 = ['王梓涵', '李思远', '张雨桐', '刘子轩', '陈可欣', '杨浩然', '黄雨辰', '赵嘉怡', '周子墨', '吴欣怡', '徐浩宇', '孙诺一', '马诗涵', '朱奕辰', '胡梦琪', '郭俊熙', '何雨萱', '高铭泽', '林语彤', '罗天佑', '郑心怡', '梁子睿', '谢雨欣', '唐一凡', '许若曦', '韩宇航', '冯佳琪', '曹睿泽', '彭思妍', '曾子豪', '萧雅婷', '田浩铭', '董雨薇', '袁子航', '潘欣妍', '蒋文博', '蔡梦瑶', '余承泽', '杜若宸', '沈嘉颖'];
  var GRADE5 = ['陈子涵', '林可欣', '王子轩', '李雨桐', '张浩然', '刘思琪', '杨宇轩', '黄诗涵', '赵一诺', '周子萱', '吴俊熙', '徐梓涵', '孙佳怡', '马语彤', '朱明轩', '胡欣妍', '郭泽宇', '何雨桐', '高子轩', '林静怡', '罗梓萱', '郑博文', '梁雨欣', '谢天佑', '唐思远', '许梦瑶', '韩子墨', '冯嘉怡', '曹宇辰', '彭梓琪', '曾俊杰', '萧若曦', '田欣悦', '董子涵', '袁浩宇', '潘雨桐'];
  function buildStudents(classId, names) {
    return names.map(function (name, index) {
      return {
        id: classId + '-s' + (index + 1),
        class_id: classId,
        name: name,
        student_no: '2026' + String(index + 1).padStart(3, '0'),
        seat_no: String(index + 1).padStart(2, '0')
      };
    });
  }
  var studentsByClass = { c1: buildStudents('c1', GRADE7), c2: buildStudents('c2', GRADE5) };
  var documents = [
    { id: 'd1', title: '第三单元整体教学设计', scope: 'public', status: 'approved' },
    { id: 'd2', title: '五年级数学易错题', scope: 'own', status: 'pending' }
  ];
  var files = [
    { id: 'f1', filename: '家长沟通话术整理.txt', scope: 'own', size: 84 },
    { id: 'f2', filename: '五年级数学易错题.txt', scope: 'own', size: 82 }
  ];
  var hits = [
    { id: 'h1', title: '第三单元教学设计要点', scope: 'public', chunk_id: 'c1' },
    { id: 'h2', title: '五年级数学易错题归类', scope: 'own', chunk_id: 'c2' }
  ];
  var rules = [
    ['/edu/api/workflow/todos', function () { return { items: state.todos }; }],
    ['/edu/api/events', function () { return { items: events }; }],
    ['/edu/api/knowledge/search', function () { return { items: hits }; }],
    ['/edu/api/knowledge/files', function () { return { items: files }; }],
    ['/edu/api/knowledge', function () { return { items: documents }; }],
    ['/edu/api/kb/documents', function () { return { items: documents }; }],
    ['/edu/api/meetings/recordings/sync', function () { return { available: true, imported: 2, skipped: 0 }; }],
    ['/edu/api/meetings', function () { return { items: meetings }; }],
    ['/edu/api/org/classes', function () { return { items: classes }; }],
    ['/edu/api/org/my-week', function () { return { items: [{ day: '2026-12-12', periods: 4 }, { day: '2026-12-13', periods: 5 }] }; }],
    ['/edu/api/session', function () { return { valid: true, account: 'teacher001', school: 'XH001' }; }],
    ['/edu/api/whoami', function () { return { teacher: { account: 'teacher001', name: '张老师' }, school: { code: 'XH001', name: '星河实验中学' } }; }],
    ['/edu/api/profile', function () { return { teacher: { account: 'teacher001', name: '张老师' }, assignments: [] }; }],
    ['/edu/api/homework/profile', function () { return { teacher: { account: 'teacher001', name: '张老师' } }; }],
    ['/edu/api/homework/desk', function () { return { items: [], exams: [], activity: [] }; }],
    ['/edu/api/homework/bank', function () { return { items: [], pools: [] }; }],
    ['/edu/api/homework/templates', function () { return { items: [] }; }],
    ['/edu/api/settings', function () { return { settings: { display_name: '张老师', school: '星河实验中学' } }; }],
    ['/edu/api/capabilities', function () { return { items: [], missing: [] }; }],
    ['/edu/-/host', function () { return { workspaceRoot: 'C:/edu-workspace' }; }]
  ];
  /* 学情六维：按学生 id 稳定生成模拟分数，同一人每次一致、不同人不同 */
  var DIM_META = [['D1', '知识掌握'], ['D2', '认知与能力'], ['D3', '学业表现与趋势'], ['D4', '学习行为与投入'], ['D5', '情意态度']];
  function hashSeed(text) {
    var seed = 2166136261;
    for (var i = 0; i < text.length; i += 1) {
      seed ^= text.charCodeAt(i);
      seed = (seed * 16777619) % 2147483647;
    }
    return seed || 7;
  }
  function randFactory(seed) {
    var value = seed >>> 0;
    return function (min, max) {
      // 用 32 位整数乘法，避免超出安全整数导致精度丢失
      value = (Math.imul(value, 1664525) + 1013904223) >>> 0;
      return min + (value % (max - min + 1));
    };
  }
  function sixDimensionFor(studentId) {
    var rand = randFactory(hashSeed(String(studentId)));
    var dimensions = DIM_META.map(function (pair) {
      return { key: pair[0], name: pair[1], value: rand(55, 95), conf: Math.round(rand(60, 92)) / 100, note: '模拟数据', detail: null };
    });
    var levels = ['low', 'medium', 'high'];
    var level = levels[rand(0, 2)];
    dimensions.push({
      key: 'D6', name: '风险与预警', value: null, conf: 0.78, note: '模拟数据',
      detail: { risk_level: level, risk: level === 'low' ? [] : ['作业提交波动', '课堂参与度下降'] }
    });
    return { student_id: studentId, period: '2026-12', dimensions: dimensions, updated_at: '2026-12-12T00:00:00+00:00' };
  }
  function classSixDimension(classId) {
    var roster = studentsByClass[classId] || [];
    var sums = [0, 0, 0, 0, 0], total = roster.length || 1;
    roster.forEach(function (student) {
      var dims = sixDimensionFor(student.id).dimensions;
      for (var i = 0; i < 5; i += 1) sums[i] += dims[i].value;
    });
    var dimensions = DIM_META.map(function (pair, index) {
      return { key: pair[0], name: pair[1], value: Math.round(sums[index] / total), conf: 0.8, note: '全班平均', detail: null };
    });
    dimensions.push({ key: 'D6', name: '风险与预警', value: null, conf: 0.8, note: '全班聚合', detail: { risk_level: 'low', risk: [] } });
    return { class_id: classId, period: '2026-12', dimensions: dimensions };
  }

  function findBody(path) {
    var six = path.match(/^\/edu\/api\/analysis\/students\/([^/]+)\/six-dimension$/);
    if (six) return sixDimensionFor(decodeURIComponent(six[1]));
    var target = path.match(/^\/edu\/api\/analysis\/students\/([^/]+)\/target$/);
    if (target) return { target_score: 80, student_id: decodeURIComponent(target[1]) };
    var classSix = path.match(/^\/edu\/api\/analysis\/classes\/([^/]+)\/six-dimension$/);
    if (classSix) return classSixDimension(decodeURIComponent(classSix[1]));
    var roster = path.match(/^\/edu\/api\/class-edu\/classes\/([^/]+)\/students$/);
    if (roster) return { items: studentsByClass[roster[1]] || [] };
    var notes = path.match(/^\/edu\/api\/class-edu\/students\/([^/]+)\/notes$/);
    if (notes) return { items: [] };
    var timetable = path.match(/^\/edu\/api\/org\/classes\/([^/]+)\/timetable$/);
    if (timetable) return { items: [
      { day: 1, period: 1, subject: '语文', class_name: '七年级（2）班' },
      { day: 1, period: 2, subject: '语文', class_name: '七年级（2）班' },
      { day: 2, period: 3, subject: '语文', class_name: '七年级（2）班' }
    ] };
    if (path.indexOf('/edu/api/meetings/recordings/') === 0) {
      return { available: true, imported: 2, skipped: 0 };
    }
    if (path.indexOf('/edu/api/meetings/') === 0) {
      return meetingDetail[path.slice('/edu/api/meetings/'.length)] || meetingDetail.m1;
    }
    for (var i = 0; i < rules.length; i += 1) {
      var prefix = rules[i][0];
      if (path === prefix) return rules[i][1]();
      if (path.indexOf(prefix) === 0) {
        var next = path.charAt(prefix.length);
        if (next === '/' || next === '?' || next === '') return rules[i][1]();
      }
    }
    return null;
  }
  window.__EDU_HITS = [];
  function reply(body) {
    return Promise.resolve(new Response(JSON.stringify(body), {
      status: 200, headers: { 'Content-Type': 'application/json' }
    }));
  }
  function findTodo(id) {
    for (var i = 0; i < state.todos.length; i += 1) {
      if (String(state.todos[i].id) === String(id)) return state.todos[i];
    }
    return null;
  }
  window.fetch = function (input, options) {
    var url = String(input && input.url ? input.url : input);
    var path = url.split('?')[0];
    var method = String((options && options.method) || 'GET').toUpperCase();
    window.__EDU_HITS.push(method + ' ' + path);
    var done = path.match(/^\/edu\/api\/workflow\/todos\/([^/]+)\/(complete|reopen)$/);
    if (done) {
      var target = findTodo(done[1]);
      if (target) target.state = done[2] === 'complete' ? 'done' : 'pending';
      return reply(target || { error: 'not found' });
    }
    if (method === 'POST' && path === '/edu/api/workflow/todos') {
      var payload = {};
      try { payload = JSON.parse((options && options.body) || '{}'); } catch (error) { payload = {}; }
      var created = {
        id: 'n' + (state.todos.length + 1),
        title: payload.title || '新待办',
        type: payload.type || 'oneoff.task',
        object_type: String(payload.type || '').indexOf('school') === 0 ? 'school' : 'class',
        state: 'pending',
        due_at: payload.due_at || ''
      };
      state.todos.unshift(created);
      return reply(created);
    }
    if (method === 'PATCH' && path.indexOf('/edu/api/meetings/') === 0) {
      var mid = path.slice('/edu/api/meetings/'.length);
      var detail = meetingDetail[mid] || meetingDetail.m1;
      var patch = {};
      try { patch = JSON.parse((options && options.body) || '{}'); } catch (error) { patch = {}; }
      Object.keys(patch).forEach(function (key) {
        if (patch[key] !== null && patch[key] !== undefined) detail[key] = patch[key];
      });
      return reply(detail);
    }
    return reply(findBody(path) || { items: [] });
  };
})();
