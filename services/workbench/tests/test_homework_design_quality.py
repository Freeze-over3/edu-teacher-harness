"""Deterministic contract checks; these are not school-model quality results."""
import json
from types import SimpleNamespace

import pytest

from app.core.errors import AppError, BadRequest
from app.domain.teaching import homework_design_skill as skill
from app.domain.teaching import homework_exam_bank as bank


def request(**updates):
    return dict(title='绝对值基础作业',scope='绝对值基础练习',subject='数学',grade='七年级',
                count=12,difficulty='easy',homework_skill=True,instructions='',**updates)


@pytest.fixture
def resources(tmp_path, monkeypatch):
    root=tmp_path/'skill';(root/'assets').mkdir(parents=True)
    (root/'SKILL.md').write_text('依教师指定教学内容设计，保留题量和题型。',encoding='utf8')
    rows=[dict(id='choice',grade=7,subject='数学',type='选择题',topic='绝对值',stem='|-8|等于多少？A.8 B.-8',
               answer='A',explanation='绝对值是到原点的距离。',difficulty='基础',source='测试题库')]
    path=root/'assets/免费小题库.json';path.write_text(json.dumps(rows,ensure_ascii=False),encoding='utf8')
    monkeypatch.setattr(skill,'ROOT',root);monkeypatch.setattr(skill,'BANK',path);skill._resources.cache_clear()
    return rows


@pytest.mark.parametrize('stage',['预习','错题订正','新授巩固'])
def test_explicit_count_and_type_are_not_replaced_by_stage_or_weekend(stage):
    cfg=skill.bank_plan('七年级','数学','绝对值基础练习',12,stage=stage,
                        assignment_date='2026-12-12',question_type='choice')
    assert cfg['count']==12 and cfg['labels']==['选择题']*12


def test_calendar_does_not_change_task_type_or_default_stage():
    friday=skill.bank_plan('七年级','数学','绝对值基础练习',10,assignment_date='2026-12-11')
    saturday=skill.bank_plan('七年级','数学','绝对值基础练习',10,assignment_date='2026-12-12')
    assert friday['labels']==saturday['labels']
    assert friday['stage']==saturday['stage']=='新授巩固'
    assert not any(skill.ORAL.search(t) for t in saturday['labels'])


def test_budget_conflict_is_reported_instead_of_silently_reducing_count():
    with pytest.raises(BadRequest,match='不会自动删题'):
        skill.bank_plan('七年级','数学','绝对值',12,minutes=5)
    assert skill.bank_plan('七年级','数学','绝对值',30)['count']==30


@pytest.mark.parametrize('instruction,expected',[
    ('每题约1至2分钟，整份不超过25分钟',25),
    ('每题约2分钟',25),
    ('整份25分钟，每题约2分钟',25),
])
def test_per_question_time_is_not_used_as_whole_assignment_budget(instruction,expected):
    cfg=skill.bank_plan('七年级','数学','绝对值',12,instructions=instruction)
    assert cfg['minutes']==expected and cfg['count']==12


def test_grade_one_classroom_written_tasks_remain_written():
    cfg=skill.bank_plan('一年级','数学','课堂20以内加减法',12,question_type='fill')
    assert cfg['count']==12 and cfg['labels']==['填空题']*12 and not cfg['young']
    with pytest.raises(BadRequest,match='课堂场景'):
        skill.bank_plan('一年级','数学','家庭20以内加减法',12,question_type='fill')


@pytest.mark.parametrize('label',['朗读作业','朗诵作业','背诵作业','复述作业','默写训练'])
def test_teacher_custom_type_survives_default_plan_and_weekend(label):
    cfg=skill.bank_plan('七年级','语文','《秋天的怀念》',3,target_type=label,
                        assignment_date='2026-12-12',minutes=20)
    assert cfg['count']==3 and cfg['labels']==[label]*3


def test_scope_named_type_does_not_mix_in_other_defaults():
    cfg=skill.bank_plan('七年级','语文','《秋天的怀念》阅读理解',10)
    assert cfg['labels']==['阅读理解']*10


def test_negative_mention_of_oral_practice_is_not_a_requested_type():
    cfg=skill.bank_plan('七年级','数学','一元一次方程',6,
                        instructions='仅围绕已学方程，不加入口头实践任务。')
    assert not any(skill.ORAL.search(t) for t in cfg['labels'])
    cfg=skill.bank_plan('七年级','数学','一元一次方程',6,
                        instructions='不要选择题，只要填空题。')
    assert cfg['labels']==['填空题']*6


def test_fallback_cannot_fill_a_requested_type_with_another_type(resources):
    payload=request();payload.update(count=1,question_type='fill')
    def unavailable(*args,**kwargs):
        raise AppError(503,'model_unavailable','模型暂不可用')
    with pytest.raises(BadRequest,match='不会用无关题目替代'):
        skill.design(SimpleNamespace(center_url='https://school.invalid'),'qa','七年级',payload,unavailable,set())


def test_private_bank_honors_explicit_question_type():
    payload=request();payload.update(count=2,question_type='fill')
    rows=[dict(subject='数学',grade='七年级',stem=f'|-{n}|=____。',answer=str(n),type='填空题',pool='private',
               difficulty='easy',knowledge_point='绝对值') for n in (3,6)]
    rows += [dict(subject='数学',grade='七年级',stem='|-9|等于多少？A.9 B.-9',answer='A',type='选择题',pool='private'),
             dict(subject='数学',grade='六年级',stem='绝对值=____。',answer='1',type='填空题',pool='private')]
    result=bank._skill_draw(iter(rows),payload,'private')
    assert len(result['questions'])==2 and all(q['type']=='填空题' for q in result['questions'])
    assert all(q['grade']=='七年级' for q in result['questions'])


def test_private_bank_honors_a_positively_named_type_in_scope():
    payload=request();payload.update(scope='绝对值 填空题',count=1)
    rows=[dict(subject='数学',grade='七年级',stem='绝对值|-3|=____。',answer='3',type='填空题',pool='private',difficulty='easy'),
          dict(subject='数学',grade='七年级',stem='绝对值|-9|等于多少？A.9 B.-9',answer='A',type='选择题',pool='private',difficulty='easy')]
    result=bank._skill_draw(iter(rows),payload,'private')
    assert [q['type'] for q in result['questions']]==['填空题']


def test_mixed_total_count_does_not_turn_default_batch_minutes_into_teacher_limit():
    payload=request();payload.update(count=15,total_count=30,question_type='fill')
    rows=[dict(subject='数学',grade='七年级',stem=f'绝对值|-{n}|=____。',answer=str(n),
               type='填空题',pool='private',difficulty='easy',estimated_minutes=1) for n in range(1,16)]
    result=bank._skill_draw(iter(rows),payload,'private')
    assert len(result['questions'])==15
    payload['minutes']=20
    with pytest.raises(BadRequest,match='不会自动删题'):
        bank._skill_draw(iter(rows),payload,'private')


def test_all_twelve_slots_reach_model_and_valid_rows_are_kept(resources):
    payload=request();payload['question_type']='fill';calls=[]
    def model(settings,token,body,**kwargs):
        spec=json.loads(body['messages'][0]['content']);calls.append(spec)
        return [dict(type=t,stem=f'|-{i}|=____。',answer=str(i),knowledge_point='绝对值',
                     explanation='负数的绝对值是其相反数。',kind='objective',difficulty='easy',estimated_minutes=1)
                for i,t in zip(spec['题号'],spec['题型顺序'])]
    result=skill.design(SimpleNamespace(center_url='https://school.invalid'),'qa','七年级',payload,model,set())
    assert len(calls)==2 and sum(c['题量'] for c in calls)==12
    assert all(c['教师填写名称']==payload['title'] and c['教学内容/范围']==payload['scope'] for c in calls)
    assert len(result['questions'])==12 and all(q['origin']=='ai' for q in result['questions'])
    assert result['skill']['remaining_count']==0 and not result['warning']


def test_subjective_task_requires_usable_teacher_evaluation():
    q=dict(type='朗读作业',stem='依教材朗读《秋天的怀念》，注意停连。',answer='略',
           knowledge_point='朗读',explanation='',difficulty='easy',estimated_minutes=3)
    assert skill._model_row(q,'朗读作业','easy',False) is None
    q.update(answer='依教材准确朗读，标出一处需要停顿的地方。',explanation='关注字音、流利度和停连；卡顿处再读一次。')
    assert skill._model_row(q,'朗读作业','easy',False)['type']=='朗读作业'


def test_independent_custom_reading_constraints_reach_model(resources):
    payload=request();payload.update(title='课文朗读',scope='《秋天的怀念》',subject='语文',count=1,
                                     target_type='朗读作业',instructions='依据自己的教材独立朗读，不要求复述或背诵。')
    def model(settings,token,body,**kwargs):
        spec=json.loads(body['messages'][0]['content'])
        assert spec['补充要求']==payload['instructions'] and spec['题型顺序']==['朗读作业']
        assert '不得强制家长、家人、同学听读' in body['system']
        assert '不擅自增加书面标注' in body['system'] and '不无依据设置统一' in body['system']
        assert '口头自查、默想或心理定位代替注音' in body['system']
        assert '评价门槛不得高于任务要求' in body['system']
        assert '每题最多分钟' in spec and '不要求用满' in body['system']
        return [dict(type='朗读作业',stem='依自己的教材选一小段，独立朗读一次，自查一处停顿后再读。',
                     answer='能对照教材读准字音，合理停顿。',explanation='次课观察字音与停顿，指出一个可改处再读。',
                     knowledge_point='《秋天的怀念》朗读',kind='subjective',difficulty='easy',estimated_minutes=3)]
    result=skill.design(SimpleNamespace(center_url='https://school.invalid'),'qa','七年级',payload,model,set())
    assert result['questions'][0]['type']=='朗读作业' and result['questions'][0]['submission_mode']=='offline'
