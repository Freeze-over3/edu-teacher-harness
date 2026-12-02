"""仅提供学生端作业功能的独立应用。对外部署时仅将本应用置于 HTTPS 代理后。"""
import base64
import json
import logging
import os
import socket
import threading
import uuid
from contextlib import asynccontextmanager
from urllib.parse import urlparse

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from app.core.config import load_settings
from app.core.clock import now_iso
from app.core.db import Database
from app.core.errors import AppError, BadRequest, NotFound, Unauthorized, app_error_handler
from app.domain.teaching import homework_delivery as delivery
from app.domain.teaching import survey_defs

MAX_PHOTO = 3 * 1024 * 1024

PAGE = """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>我的作业</title><style>
body{font:16px/1.65 system-ui,sans-serif;color:#243246;background:#f5f7fb;margin:0}
main{max-width:640px;margin:5vh auto;padding:24px}section{padding:22px;border:1px solid #dae0e8;background:white;border-radius:14px;margin:16px 0}
button,input{font:inherit;max-width:100%;box-sizing:border-box}button{padding:8px 14px;border-radius:8px;border:1px solid #bfcad8;background:#eef4fb;color:#20344a;cursor:pointer}
button:disabled{opacity:.5}li{margin:8px 0;overflow-wrap:anywhere}#status{white-space:pre-line}
#claim label{display:block;margin-bottom:12px}#claim input{display:block;width:100%;padding:6px 8px;border:1px solid #bfcad8;border-radius:6px}
#upload-form>*{margin:4px 0}#identity{overflow-wrap:anywhere}@media(max-width:460px){main{padding:12px;margin:0 auto}section{padding:16px}}
</style><main><button type="button" id="back" hidden>返回工作台</button><h1>我的作业</h1><p id="status" role="status">正在读取…</p><button type="button" id="retry" hidden>重新读取</button>
<section hidden id="paper"><h2 id="scope"></h2><p id="due"></p><ol id="questions"></ol></section>
<section hidden id="identify"><h2>确认交卷身份</h2><form id="claim">
<label>学生姓名<input name="name" required autocomplete="off"></label>
<label>学号<input name="student_no" required type="text" autocomplete="off"></label>
<button id="claim-button" type="submit">确认身份</button></form></section>
<section hidden id="submission"><h2>提交答卷照片</h2><p id="identity" hidden></p>
<button type="button" id="switch" hidden>更换交卷身份</button>
<p>每次可上传一张 JPG 或 PNG，最大 3 MB。</p><form id="upload-form">
<input id="file" aria-label="答卷照片" type="file" accept="image/png,image/jpeg" required><button type="submit" id="upload">提交照片</button></form></section>
<section hidden id="result"><h2>我的成绩</h2><p id="total"></p><ol id="marks"></ol><button type="button" id="refresh">刷新成绩</button></section></main>
<script>
const el = id => document.getElementById(id);
const entryToken = location.hash.slice(1);
el('back').hidden=new URLSearchParams(location.search).get('preview')!=='1' || history.length<2;
el('back').onclick=()=>history.back();
let token = entryToken;
let identifiedName = '';
let mode = '';
function headers() { return {Authorization:'Bearer '+token}; }
async function read(response) {
  const data = await response.json().catch(()=>({}));
  if (!response.ok) throw Error(data.error?.message || data.detail || '请求失败，请重试');
  return data;
}
function list(id, items) {
  el(id).replaceChildren(...items.map(text => {const item=document.createElement('li');item.textContent=text;return item;}));
}
async function load() {
  for (const id of ['paper','identify','submission','result','retry']) el(id).hidden=true;
  mode='';
  if (!token) {el('status').textContent='请扫描老师提供的作业二维码，或打开老师发来的完整作业链接。';return;}
  el('status').textContent='正在读取…';
  try {
    const data=await read(await fetch('record',{headers:headers(),cache:'no-store'}));
    const expected=token.startsWith('screen.')?'screen':token.startsWith('class.')?'class':token.startsWith('submit.')?'submit':'personal';
    if ((data.mode || 'personal')!==expected) throw Error('入口类型不匹配，请重新打开老师发来的作业链接');
    mode=data.mode || 'personal';
    el('scope').textContent=data.scope;
    el('due').textContent=data.due_at?'截止 '+new Date(data.due_at).toLocaleString()+(data.allow_late?' · 允许迟交':' · 截止后停止提交'):'未设截止时间';
    list('questions',data.questions.map(q=>q.stem));
    el('paper').hidden=false;
    el('identify').hidden=mode!=='class';
    el('submission').hidden=mode==='class' || mode==='screen';
    if (mode==='screen') {
      document.title=document.querySelector('h1').textContent=data.class_name+' · 班级作业';
      el('due').textContent=data.subject;
    }
    el('switch').hidden=mode!=='submit' || !entryToken.startsWith('class.');
    el('identity').hidden=!identifiedName || mode!=='submit';
    el('identity').textContent=identifiedName?'交卷学生：'+identifiedName:'';
    if (mode==='personal') {
      el('total').textContent=data.grade?'总分 '+data.grade.total_score+' / '+data.grade.max_score:'教师尚未发布本次成绩';
      list('marks',data.grade?data.grade.items.map(g=>'第 '+g.no+' 题：'+g.score+' / '+g.max+(g.rationale?' · '+g.rationale:'')):[]);
      el('result').hidden=false;
    }
    el('status').textContent='';
  } catch(error) {el('status').textContent=error.message;el('retry').hidden=false;}
}
el('claim').onsubmit=async event=>{
  event.preventDefault();
  if (mode!=='class' || el('claim-button').disabled) return;
  const form=event.currentTarget, name=form.elements.name.value.trim(), student_no=form.elements.student_no.value.trim();
  if (!name || !student_no) {el('status').textContent='请输入学生姓名和学号。';return;}
  el('claim-button').disabled=true;
  try {
    const data=await read(await fetch('class-claim',{method:'POST',headers:{...headers(),'Content-Type':'application/json'},body:JSON.stringify({name,student_no})}));
    if (typeof data.token!=='string' || !data.token.startsWith('submit.')) throw Error('身份确认未完成，请重试');
    token=data.token;identifiedName=name;form.reset();
    await load();
  } catch(error) {el('status').textContent=error.message;}
  finally {el('claim-button').disabled=false;}
};
el('switch').onclick=()=>{token=entryToken;identifiedName='';el('file').value='';load();};
el('upload-form').onsubmit=async event=>{
  event.preventDefault();
  if (mode==='class' || !mode || el('upload').disabled) return;
  const file=el('file').files[0];
  if (!file || !file.size || file.size>3145728) {el('status').textContent='请选择 3 MB 以内的照片';return;}
  if (!['image/png','image/jpeg'].includes(file.type)) {el('status').textContent='请选择 JPG 或 PNG 图片';return;}
  el('upload').disabled=el('switch').disabled=true;
  try {
    const data=await read(await fetch('photo',{method:'POST',headers:{...headers(),'Content-Type':file.type},body:file}));
    el('status').textContent=data.duplicate?'已收过相同照片':'已收到答卷照片';el('file').value='';
  } catch(error) {el('status').textContent=error.message;}
  finally {el('upload').disabled=el('switch').disabled=false;}
};
el('refresh').onclick=el('retry').onclick=load;
window.addEventListener('hashchange',()=>location.reload());
if (entryToken.startsWith('screen.')) {
  document.querySelector('main').style.cssText='max-width:1100px;font-size:clamp(20px,2.5vw,38px)';
  setInterval(()=>{if (!document.hidden) load();},15000);
}
load();
</script></html>"""


def create_portal(settings=None, database=None):
    settings = (settings or load_settings()).resolved()
    @asynccontextmanager
    async def lifespan(app):
        if database is None and not settings.db_path.is_file():
            raise RuntimeError("学生门户找不到教师数据库，请先启动教师工作台并核对 EDU_LOCAL_DB_PATH")
        db = database if database is not None else Database(settings.db_path)
        try:
            migrated=db.scalar("SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations'")
            if not migrated or db.scalar("SELECT COUNT(*) FROM schema_migrations WHERE filename IN ('0023_homework_intake.sql','0022_homework_publication.sql','0025_homework_class_tickets.sql')") != 3:
                raise RuntimeError("教师数据库尚未升级作业收件和发布功能，请先从教师工作台完成迁移")
            app.state.db = db
            yield
        finally:
            if database is None:
                db.close()
    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_exception_handler(AppError, app_error_handler)

    @app.middleware("http")
    async def private_response(request, call_next):
        response = await call_next(request)
        response.headers.update({"Cache-Control":"no-store","Referrer-Policy":"no-referrer","X-Content-Type-Options":"nosniff",
                                 "Content-Security-Policy":"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"})
        return response

    def bearer(request):
        auth = request.headers.get("Authorization","")
        if not auth.startswith("Bearer "):
            raise Unauthorized("请使用教师分配的作业链接")
        return auth[7:]

    def owner(token):
        if token.startswith("submit."):
            return delivery.resolve_upload_ticket(app.state.db,token)
        return delivery.resolve_ticket(app.state.db,token)

    @app.get("/",response_class=HTMLResponse)
    def home():
        return PAGE

    @app.get("/survey/{token}", response_class=HTMLResponse)
    def survey_page(token: str):
        row = app.state.db.query_one("SELECT class_id, name FROM analysis_survey_rounds WHERE token = ?", (token,))
        if not row:
            raise NotFound("量表链接无效或已过期")
        grade = app.state.db.scalar("SELECT grade FROM org_classes WHERE id = ?", (row["class_id"],)) or ""
        return survey_defs.survey_page_html(row["name"], grade)

    @app.post("/survey/{token}")
    def survey_submit(token: str, payload: dict):
        name = str(payload.get("name") or "").strip()
        student_no = str(payload.get("student_no") or "").strip()
        answers = payload.get("answers") or {}
        round_row = app.state.db.query_one("SELECT id, class_id FROM analysis_survey_rounds WHERE token = ?", (token,))
        if not round_row:
            raise BadRequest("量表链接无效或已过期", code="bad_survey_token")
        class_id = str(round_row["class_id"])
        round_id = str(round_row["id"])
        if not (name and student_no):
            raise BadRequest("请填写姓名和学号", code="bad_identity")
        students = app.state.db.query(
            "SELECT id FROM class_edu_students WHERE class_id = ? AND deleted_at IS NULL AND name = ? AND student_no = ?",
            (class_id, name, student_no),
        )
        if len(students) != 1:
            raise BadRequest("姓名与学号未能核对，请联系教师", code="bad_identity")
        student_id = str(students[0]["id"])
        stamp = now_iso()
        saved = 0
        for scale in survey_defs.SCALE_ORDER:
            raw = answers.get(scale) or []
            if not isinstance(raw, list) or len(raw) < 3:
                continue
            scores = [max(1.0, min(5.0, float(value))) for value in raw[:4]]
            app.state.db.execute("DELETE FROM analysis_surveys WHERE class_id = ? AND student_id = ? AND survey_round = ? AND scale = ?",
                                 (class_id, student_id, round_id, scale))
            app.state.db.execute(
                "INSERT INTO analysis_surveys (id, class_id, student_id, scale, item_scores, alpha, taken_at, survey_round, source, created_at) "
                "VALUES (?, ?, ?, ?, ?, NULL, ?, ?, 'student', ?)",
                (uuid.uuid4().hex, class_id, student_id, scale, json.dumps(scores, ensure_ascii=False), stamp, round_id, stamp),
            )
            saved += 1
        return {"saved": saved, "student_id": student_id}

    @app.get("/record")
    def record(request: Request):
        from app.domain.teaching.homework_set import get_set
        import json
        token = bearer(request)
        if token.startswith("screen."):
            row = app.state.db.query_one("""SELECT d.set_id FROM homework_deliveries d JOIN org_classes c ON c.id=d.class_id
                WHERE d.channel='class_screen' AND d.status='sent' AND d.external_ref=? AND c.deleted_at IS NULL
                ORDER BY d.published_at DESC,d.rowid DESC LIMIT 1""",(token[7:],))
            if not row:
                raise Unauthorized("班级展示链接无效")
            paper = get_set(app.state.db,row["set_id"])
            return {"mode":"screen","class_name":paper["class_name"],"subject":paper["subject"],"scope":paper["scope"],
                    "questions":[{"no":q["no"],"stem":q["stem"]} for q in paper["questions"]]}
        class_link = token.startswith("class.")
        if class_link:
            set_id, student_id = delivery.resolve_class_ticket(app.state.db,token), None
        else:
            set_id, student_id = owner(token)
        p = get_set(app.state.db,set_id)
        record = {"scope":p["scope"],"due_at":p["due_at"],"allow_late":p["allow_late"],
                  "questions":[{"no":q["no"],"stem":q["stem"]} for q in p["questions"]]}
        if class_link or token.startswith("submit."):
            return {**record,"mode":"class" if class_link else "submit"}
        row = app.state.db.query_one("""SELECT total_score,max_score,grade FROM homework_submissions
                                        WHERE set_id=? AND student_id=? AND grade_status='confirmed' AND grade_published_at!=''""", (set_id,student_id))
        grade = {"total_score":row["total_score"],"max_score":row["max_score"],"items":[{k:g.get(k) for k in ("no","score","max","rationale")} for g in json.loads(row["grade"])]} if row else None
        return {**record,"grade":grade}

    @app.post("/class-claim")
    def claim(request:Request,payload:dict):
        token = delivery.claim_class_ticket(app.state.db,bearer(request),payload.get("name"),payload.get("student_no"))
        return {"token":token}

    @app.post("/photo")
    async def submit(request: Request):
        from starlette.concurrency import run_in_threadpool
        from app.domain.teaching.homework_intake import receive_student
        set_id, student_id = owner(bearer(request))
        delivery.check_submission(app.state.db,set_id,student_id)
        ext={"image/jpeg":"jpg","image/png":"png"}.get(request.headers.get("content-type","").lower())
        if not ext:
            raise BadRequest("请选择 JPG 或 PNG 图片")
        buf=bytearray()
        async for part in request.stream():
            if len(buf)+len(part)>MAX_PHOTO:
                raise BadRequest("照片超过 3 MB")
            buf.extend(part)
        result=await run_in_threadpool(receive_student,app.state.db,settings,set_id,student_id,"答卷."+ext,base64.b64encode(buf).decode("ascii"))
        return {"id":result["id"],"duplicate":bool(result["duplicate"])}
    return app


_local_lock = threading.Lock()
_local = {}


def portal_url(settings, db):
    configured=os.getenv("EDU_HOMEWORK_PUBLIC_URL","").strip().rstrip("/")
    if configured:
        parsed=urlparse(configured)
        if parsed.scheme!="https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise BadRequest("EDU_HOMEWORK_PUBLIC_URL 须为学校独立学生门户的 HTTPS 地址")
        return configured+"/", False
    import uvicorn
    # A separate loopback service exposes only the three routes above. No teacher API is mounted here.
    with _local_lock:
        identity=str(settings.db_path.resolve())
        current=_local.get(identity)
        if current and current[0].is_alive():
            return current[1], True
        sock=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
        try:
            sock.bind(("127.0.0.1",int(os.getenv("EDU_HOMEWORK_LOCAL_PORT","8847"))))
            sock.listen(32)
            url=f"http://127.0.0.1:{sock.getsockname()[1]}/"
            server=uvicorn.Server(uvicorn.Config(create_portal(settings), log_level="warning", access_log=False))
            thread=threading.Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True,name="edu-homework-student")
            thread.start()
        except (OSError, ValueError):
            sock.close()
            raise BadRequest("学生门户端口不可用，请检查 EDU_HOMEWORK_LOCAL_PORT 或学校门户地址") from None
        _local[identity]=(thread,url,server)
        return url,True


@asynccontextmanager
async def teacher_portal_lifespan(app):
    settings,db=app.state.settings,app.state.db
    if not os.getenv("EDU_HOMEWORK_PUBLIC_URL") and db.scalar("""SELECT 1 FROM (
            SELECT expires_at FROM homework_student_tickets UNION ALL SELECT expires_at FROM homework_class_tickets
        ) WHERE expires_at>? UNION ALL SELECT 1 FROM homework_deliveries WHERE channel='class_screen' LIMIT 1""",(now_iso(),)):
        try:
            portal_url(settings,db)
        except BadRequest as exc:
            logging.getLogger(__name__).warning("%s",exc.message)
    try:
        yield
    finally:
        with _local_lock:
            local=_local.pop(str(settings.db_path.resolve()),None)
        if local:
            thread,_,server=local
            server.should_exit=True
            thread.join(timeout=5)

