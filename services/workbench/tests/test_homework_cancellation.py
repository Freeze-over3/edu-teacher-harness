"""Publication cancellation uses isolated fixture DBs; no external adapters/network."""
import json,threading,uuid
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.core.errors import AppError, Conflict, Unauthorized
from app.domain.teaching import homework_set,homework_delivery as delivery,homework_delivery_portal,homework_desk,homework_reports,six_dimension
from app.domain.teaching import routes,homework_grading
from app.domain.teaching.homework_submission_mode import submission_mode


@pytest.fixture(autouse=True)
def no_portal_server(monkeypatch):
    monkeypatch.setenv('EDU_HOMEWORK_PUBLIC_URL','https://school.example.invalid/')


@pytest.fixture
def publication(client,monkeypatch):
    session=client.put('/api/session',json={'token':'qa-synthetic-session','teacher':{'id':'qa-teacher','account':'teacher01','name':'测试教师'},'school':{'name':'测试学校','code':'demo'}})
    assert session.status_code==200 and session.json()['valid']
    cid=client.post('/api/org/classes',json={'name':'测试七年级班','grade':'七年级'}).json()['id']
    sid=client.post(f'/api/class-edu/classes/{cid}/students',json={'name':'测试学生','student_no':'QA1'}).json()['id']
    roles=[{'class_name':'测试七年级班','subject':'数学','role':'subject_teacher'}]
    monkeypatch.setattr(routes,'_history_roles',lambda *a:roles)
    monkeypatch.setattr(routes,'_homework_roles',lambda *a:roles)
    def create(kind='homework',test=False):
        payload={'class_id':cid,'subject':'数学','scope':'教师手填名称','extra_scope':'有理数教学内容',
                 'document_kind':kind,'questions':[{'stem':'1+1等于多少？','answer':'2','kind':'objective','score':5}]}
        if test:
            payload['request_id']=str(uuid.uuid4())
            owner=json.dumps(['demo','teacher01'],ensure_ascii=False)
            paper=homework_set.save_set(client.app.state.db,payload,test_owner=owner,settings=client.app.state.settings)
        else:
            response=client.post('/api/homework/sets',json=payload);assert response.status_code==200,response.text
            paper=response.json();assert client.post('/api/homework/sets/'+paper['id']+'/confirm',json={}).status_code==200
            paper=homework_set.get_set(client.app.state.db,paper['id'])
        return paper
    return SimpleNamespace(client=client,db=client.app.state.db,cid=cid,sid=sid,roles=roles,create=create)


@pytest.mark.parametrize('kind',['homework','exam'])
def test_cancel_hides_collection_and_history_preserves_grades_and_cannot_revive(publication,kind):
    f=publication;paper=f.create(kind);path='/api/homework/sets/'+paper['id']
    assert f.client.post(path+'/publish',json={'notify_parents':False}).status_code==200
    assert f.client.post(path+'/submissions',json={'student_id':f.sid,'answers':[{'no':1,'answer':'2'}]}).status_code==200
    assert f.client.post(path+'/grade',json={}).status_code==200
    assert f.client.post(path+'/grades/confirm',json={}).status_code==200
    before=f.db.query('SELECT * FROM homework_submissions WHERE set_id=?',(paper['id'],))
    attempts=f.db.scalar('SELECT COUNT(*) FROM analysis_attempts WHERE set_id=?',(paper['id'],))
    assert before and attempts
    response=f.client.post(path+'/cancel',json={});assert response.status_code==200,response.text
    result=response.json();assert result['status']=='cancelled' and result['cancelled'] and result['external_channels']==[]
    assert f.db.query('SELECT * FROM homework_submissions WHERE set_id=?',(paper['id'],))==before
    assert f.db.scalar('SELECT COUNT(*) FROM analysis_attempts WHERE set_id=?',(paper['id'],))==attempts
    assert f.client.post(path+'/cancel',json={}).json()==result
    assert not homework_set.desk(f.db,f.roles,kind)['items']
    assert not homework_desk.history(f.db,homework_set.desk_scope(f.roles))['tasks']
    assert not homework_desk.history(f.db,homework_set.desk_scope(f.roles))['classes']
    assert not homework_reports.class_patterns(f.db,paper['id'])['submissions']
    assert not six_dimension.layer_summary(f.db,f.cid)
    if kind=='homework':assert not homework_set.list_sets(f.db,class_id=f.cid)
    history=f.client.get('/api/homework/exam-imports/history',params={'class_id':f.cid,'subject':'数学'})
    assert history.status_code==200 and not history.json()['items']
    assert f.client.get(path).json()['status']=='cancelled'  # Teacher trace remains accessible.
    for suffix in ['/confirm','/publish']:
        assert f.client.post(path+suffix,json={}).status_code==409
    assert f.client.post(path+'/submissions',json={'student_id':f.sid,'answers':[{'no':1,'answer':'2'}]}).status_code==409
    assert f.client.get(path+'/review-insights').status_code==409
    assert f.client.get(path+'/stats').status_code==409


@pytest.mark.parametrize('kind',['homework','exam'])
def test_student_class_upload_and_screen_tickets_close(publication,settings,kind):
    f=publication;paper=f.create(kind);path='/api/homework/sets/'+paper['id']
    screen=f.client.post(path+'/publish',json={'mode':'class_screen'}).json()
    paper=homework_set.get_set(f.db,paper['id'])
    personal,_=delivery.issue_ticket(f.db,paper,f.sid)
    common,_=delivery.issue_class_ticket(f.db,paper)
    upload=delivery.claim_class_ticket(f.db,common,'测试学生','QA1')
    tokens=[personal,common,upload,screen['screen_url'].split('#')[-1]]
    with TestClient(homework_delivery_portal.create_portal(settings,f.db)) as public:
        for token in tokens:assert public.get('/record',headers={'Authorization':'Bearer '+token}).status_code==200
        assert f.client.post(path+'/cancel',json={}).status_code==200
        for token in tokens:
            response=public.get('/record',headers={'Authorization':'Bearer '+token})
            assert response.status_code in (401,410)
        assert public.post('/class-claim',headers={'Authorization':'Bearer '+common},json={'name':'测试学生','student_no':'QA1'}).status_code==401
        assert public.post('/photo',headers={'Authorization':'Bearer '+personal},content=b'not an image').status_code==401


def test_test_owner_permissions_and_idempotence(publication,monkeypatch):
    f=publication;paper=f.create(test=True);path='/api/homework/sets/'+paper['id']
    original=routes.state.identity
    monkeypatch.setattr(routes.state,'identity',lambda *a:{'account':'another','school_code':'demo','school_name':'学校','id':'another','name':'教师'})
    assert f.client.post(path+'/cancel',json={}).status_code==403
    assert homework_set.get_set(f.db,paper['id'])['status']=='confirmed'
    monkeypatch.setattr(routes.state,'identity',original)
    result=f.client.post(path+'/cancel',json={});assert result.status_code==200,result.text
    assert result.json()['external_channels']==[]
    assert f.client.post(path+'/cancel',json={}).json()==result.json()
    assert f.db.scalar("SELECT COUNT(*) FROM homework_deliveries WHERE set_id=? AND channel='local_test'",(paper['id'],))==1


def test_wrong_class_permission_rejected(publication,monkeypatch):
    f=publication;paper=f.create()
    monkeypatch.setattr(routes,'_history_roles',lambda *a:[])
    assert f.client.post('/api/homework/sets/'+paper['id']+'/cancel',json={}).status_code==403
    assert homework_set.get_set(f.db,paper['id'])['status']=='confirmed'


def test_external_inflight_conflict_then_honest_external_note(publication):
    f=publication;paper=f.create();entered=threading.Event();release=threading.Event();errors=[]
    class ExternalFixture:
        name='wecom_group'
        def publish(self,**kwargs):
            entered.set();assert release.wait(4)
            return {'status':'sent','external_ref':'qa-only','note':'受控夹具已发送'}
    def publish():
        try:delivery.dispatch(f.db,paper,{'id':uuid.uuid4().hex,'mode':'qa'},ExternalFixture())
        except Exception as e:errors.append(e)
    thread=threading.Thread(target=publish);thread.start();assert entered.wait(4)
    with pytest.raises(Conflict) as failure:homework_set.cancel_set(f.db,paper['id'])
    assert failure.value.code=='publication_sending' and homework_set.get_set(f.db,paper['id'])['status']=='confirmed'
    release.set();thread.join(5);assert not thread.is_alive() and not errors
    result=homework_set.cancel_set(f.db,paper['id'])
    assert result['external_channels']==['wecom_group'] and result['external_retraction_required']
    assert '另行撤回' in result['note']
    assert f.db.scalar("SELECT status FROM homework_deliveries WHERE set_id=? AND channel='wecom_group'",(paper['id'],))=='sent'


def test_stale_publish_snapshot_cannot_reactivate_cancelled(publication):
    f=publication;paper=f.create();homework_set.cancel_set(f.db,paper['id']);calls=[]
    channel=SimpleNamespace(name='wecom_group',publish=lambda **k:calls.append(k))
    with pytest.raises(Conflict):delivery.dispatch(f.db,paper,{'id':uuid.uuid4().hex,'mode':'qa'},channel)
    with pytest.raises(Conflict):delivery.publish_to_students(f.db,paper,None,None)
    with pytest.raises(Conflict):delivery.issue_ticket(f.db,paper,f.sid)
    with pytest.raises(Conflict):delivery.issue_class_ticket(f.db,paper)
    assert not calls and not f.db.scalar('SELECT COUNT(*) FROM homework_deliveries WHERE set_id=?',(paper['id'],))


def test_saved_custom_type_and_teacher_text_preserved(publication):
    f=publication;label='教师自定义的朗读与表达作业名称'*2
    payload={'class_id':f.cid,'subject':'语文','scope':'我填写的作业标题','extra_scope':'《秋天的怀恋》教学内容',
             'manual_entry':True,'questions':[{'stem':'依教材朗读，不上传。','type':label,'custom_type':True,'submission_mode':'offline'}]}
    result=f.client.post('/api/homework/sets',json=payload);assert result.status_code==200,result.text
    data=result.json();assert data['scope']==payload['scope'] and data['extra_scope']==payload['extra_scope']
    assert data['questions'][0]['type']==label and data['questions'][0]['custom_type'] is True
    assert f.client.post('/api/homework/sets',json={**payload,'scope':'   '}).status_code==400
    assert f.client.post('/api/homework/sets',json={**payload,'questions':[dict(payload['questions'][0],type='字'*61)]}).status_code==400


@pytest.mark.parametrize('explicit_extra',[True,False])
def test_explicit_title_saved_separately_from_teaching_scope_and_history_print_mapping(publication,explicit_extra):
    f=publication
    f.roles.append({'class_name':'测试七年级班','subject':'语文','role':'subject_teacher'})
    payload={'class_id':f.cid,'subject':'语文','title':'教师手填的秋天朗读作业','scope':'《秋天的怀念》人物情感',
             'questions':[{'stem':'根据教材朗读。','answer':'准确流利。','type':'朗读作业','custom_type':True,'submission_mode':'offline'}]}
    if explicit_extra:payload['extra_scope']='《秋天的怀念》教材朗读与人物情感'
    created=f.client.post('/api/homework/sets',json=payload);assert created.status_code==200,created.text
    detail=f.client.get('/api/homework/sets/'+created.json()['id']).json()
    assert detail['scope']==payload['title'] and detail['extra_scope']==payload.get('extra_scope',payload['scope'])
    history=f.client.get('/api/homework/exam-imports/history',params={'class_id':f.cid,'subject':'语文'}).json()['items']
    row=next(r for r in history if r['id']==detail['id'])
    # The PDF history consumes scope as its title; never teaching-content scope.
    paper={'title':row['scope'],'scope':detail['scope'],'extra_scope':detail['extra_scope'],'questions':detail['questions']}
    assert paper['title']==payload['title'] and paper['extra_scope']!=paper['title']
    from io import BytesIO
    from docx import Document
    from app.domain.teaching.homework_file import build_docx
    raw,_=build_docx(paper)
    assert Document(BytesIO(raw)).paragraphs[0].text==payload['title']


@pytest.mark.parametrize('kind,stem,mode',[('朗读作业','依教材朗读，不上传。','offline'),('阅读理解作业','阅读教材并写出理解。无需提交。','upload'),('口语表达','独立口语练习。','offline')])
def test_custom_type_controls_submission_semantics(kind,stem,mode):
    assert submission_mode({'type':kind,'custom_type':True,'stem':stem})==mode
    assert submission_mode({'type':kind,'custom_type':True,'stem':stem,'submission_mode':'upload'})=='upload'
