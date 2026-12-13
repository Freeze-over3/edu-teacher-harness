"""Online profile retry and cache correctness; all network responses are explicit test doubles."""
import io,json,urllib.error
from types import SimpleNamespace

import httpx
import pytest
from app.core.config import Settings
from app.core.db import Database
from app.core.errors import AppError
from app.domain import center, state
from app.domain.teaching import routes,homework_processing_routes as processing

PROFILE={'classes':['测试班'],'subjects':['数学'],'assignments':[{'class_name':'测试班','subject':'数学','role':'subject_teacher'}]}

def transport(monkeypatch,results):
    calls=[];queue=iter(results)
    def build(handler):
        def opened(request,timeout):
            calls.append({'proxies':handler.proxies,'timeout':timeout,'url':request.full_url})
            result=next(queue)
            if isinstance(result,Exception):raise result
            return io.BytesIO(json.dumps(result).encode())
        return SimpleNamespace(open=opened)
    monkeypatch.setattr(routes.urllib.request,'build_opener',build)
    monkeypatch.setattr(routes.urllib.request,'urlopen',lambda *a,**k:pytest.fail('Stale global opener must not be used'))
    return calls

@pytest.fixture
def profile_db():
    db=Database(':memory:')
    db.execute('CREATE TABLE local_meta(key TEXT PRIMARY KEY,value TEXT,updated_at TEXT)')
    db.execute('CREATE TABLE teacher_assignment_cache(account TEXT,class_name TEXT,subject TEXT,role TEXT,valid_from TEXT,valid_to TEXT,synced_at TEXT,PRIMARY KEY(account,class_name,subject,role))')
    cfg=Settings(center_url='http://school.invalid',token='fixture-token')
    state.store_session(db,cfg,{'token':'fixture-token','teacher':{'id':'fixture-id','account':'fixture-account'},'school':{'code':'fixture-school','name':'Fixture'}})
    yield db,cfg
    db.close()

def test_transient_timeout_retries_current_proxy_then_saves_real_profile(monkeypatch,profile_db):
    db,cfg=profile_db;calls=transport(monkeypatch,[urllib.error.URLError(TimeoutError()),PROFILE])
    result=processing.homework_profile(db,cfg)
    assert len(result['assignments'])==1 and result['classes']==['测试班']
    assert len(calls)==2 and calls[0]['proxies']==calls[1]['proxies']
    assert db.scalar('SELECT COUNT(*) FROM teacher_assignment_cache')==1
    cached=processing.homework_profile(db,cfg,cached=True)
    assert [{k:row[k]for k in ('class_name','subject','role')}for row in cached['assignments']]==result['assignments']

def test_proxy_503_twice_can_fallback_direct_without_more_attempts(monkeypatch):
    bad=lambda:urllib.error.HTTPError('http://school.invalid/api/auth/profile',503,'unavailable',{},None)
    calls=transport(monkeypatch,[bad(),bad(),PROFILE])
    result=routes._center_profile(Settings(center_url='http://school.invalid',token='fixture-token',teacher_account='fixture-account'),True)
    assert result['assignments']==PROFILE['assignments'] and len(calls)==3
    assert calls[-1]['proxies']=={} and sum(c['timeout']for c in calls)<=15

@pytest.mark.parametrize('status',[401,403,404])
def test_authorization_or_missing_endpoint_is_not_retried_or_reported_as_success(monkeypatch,status):
    error=urllib.error.HTTPError('http://school.invalid/api/auth/profile',status,'denied',{},None)
    calls=transport(monkeypatch,[error])
    with pytest.raises(AppError)as failed:routes._center_profile(Settings(center_url='http://school.invalid',token='fixture-token'),True)
    assert failed.value.status==status and len(calls)==1

def test_all_transports_fail_returns_error_keeps_cached_profile_explicitly_separate(monkeypatch,profile_db):
    db,cfg=profile_db;who=state.identity(db,cfg);owner=[cfg.center_url,who['school_code'],who['account'],who['id']]
    snapshot=json.dumps({'owner':owner,'assignments':PROFILE['assignments']})
    state.set_meta(db,'homework_publish_profile',snapshot)
    calls=transport(monkeypatch,[urllib.error.URLError(TimeoutError())for _ in range(3)])
    with pytest.raises(AppError)as failed:processing.homework_profile(db,cfg)
    assert failed.value.status==502 and len(calls)==3 and sum(c['timeout']for c in calls)<=15
    assert state.get_meta(db,'homework_publish_profile')==snapshot
    assert processing.homework_profile(db,cfg,cached=True)['assignments']==PROFILE['assignments']


def direct_transport(monkeypatch, results):
    calls = []
    queue = iter(results)
    monkeypatch.setattr(center, 'prefer_school_direct', lambda url: True)

    def send(method, url, *, headers, timeout):
        assert method == 'GET' and url == 'http://school.invalid/api/auth/profile'
        calls.append((headers['Authorization'], timeout))
        result = next(queue)
        if isinstance(result, Exception):
            raise result
        return httpx.Response(result, json=PROFILE if result == 200 else {}, request=httpx.Request(method, url))

    monkeypatch.setattr(center, 'school_direct', send)
    return calls


def test_reuse_school_connection_instead_of_failing_loopback_proxy(monkeypatch, profile_db):
    db, cfg = profile_db
    proxy = transport(monkeypatch, [urllib.error.HTTPError('http://school.invalid', 502, 'gateway', {}, None) for _ in range(3)])
    direct = direct_transport(monkeypatch, [200])
    assert processing.homework_profile(db, cfg)['assignments'] == PROFILE['assignments']
    assert direct == [('Bearer fixture-token', 5)] and not proxy


def test_stale_school_connection_and_proxy_gateway_recover_on_last_attempt(monkeypatch, profile_db):
    db, cfg = profile_db
    proxy = transport(monkeypatch, [urllib.error.HTTPError('http://school.invalid', 502, 'gateway', {}, None)])
    direct = direct_transport(monkeypatch, [httpx.RemoteProtocolError('closed'), 200])
    assert processing.homework_profile(db, cfg)['assignments'] == PROFILE['assignments']
    assert len(proxy) == 1 and len(direct) == 2


def test_transient_school_server_error_uses_current_proxy(monkeypatch, profile_db):
    db, cfg = profile_db
    proxy = transport(monkeypatch, [PROFILE])
    direct = direct_transport(monkeypatch, [500])
    assert processing.homework_profile(db, cfg)['assignments'] == PROFILE['assignments']
    assert len(proxy) == len(direct) == 1


def test_empty_gateway_response_never_counts_as_a_successful_sync(monkeypatch, profile_db):
    db, cfg = profile_db
    proxy = transport(monkeypatch, [{}, [], {}])
    with pytest.raises(AppError) as failed:
        processing.homework_profile(db, cfg)
    assert failed.value.status == 502 and len(proxy) == 3
    assert db.scalar('SELECT COUNT(*) FROM teacher_assignment_cache') == 0


@pytest.mark.parametrize('status', [401, 403, 404, 502])
def test_profile_preserves_authorization_and_persistent_gateway_status(monkeypatch, profile_db, status):
    db, cfg = profile_db
    proxy = transport(monkeypatch, [urllib.error.HTTPError('http://school.invalid', 503, 'gateway', {}, None)])
    direct = direct_transport(monkeypatch, [status, status])
    with pytest.raises(AppError) as failed:
        processing.homework_profile(db, cfg)
    assert failed.value.status == status
    if status == 502:
        assert len(proxy) == 1 and len(direct) == 2 and '502' in failed.value.message
    else:
        assert not proxy and len(direct) == 1
    assert db.scalar('SELECT COUNT(*) FROM teacher_assignment_cache') == 0
