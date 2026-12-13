"""仅提供学生端作业功能的独立应用。对外部署时仅将本应用置于 HTTPS 代理后。"""
import json
import logging
import os
import socket
import threading
import uuid
from contextlib import asynccontextmanager
from email import policy
from email.parser import BytesParser
from ipaddress import ip_address
from urllib.parse import urlparse

from fastapi import BackgroundTasks, FastAPI, Request
from fastapi.responses import HTMLResponse, Response
from app.core.config import load_settings
from app.core.clock import now_iso
from app.core.db import Database
from app.core.errors import AppError, BadRequest, NotFound, Unauthorized, app_error_handler
from app.domain.teaching import homework_delivery as delivery
from app.domain.teaching import survey_defs

MAX_UPLOAD = 16 * 1024 * 1024
MEDIA_EXT = {"image/jpeg":"jpg","image/png":"png","application/pdf":"pdf"}

PAGE = """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>我的作业</title><style>
body{font:16px/1.65 system-ui,sans-serif;color:#243246;background:#f5f7fb;margin:0}
main{max-width:640px;margin:5vh auto;padding:24px}section{padding:22px;border:1px solid #dae0e8;background:white;border-radius:14px;margin:16px 0}
button,input{font:inherit;max-width:100%;box-sizing:border-box}button{padding:8px 14px;border-radius:8px;border:1px solid #bfcad8;background:#eef4fb;color:#20344a;cursor:pointer}
button:disabled{opacity:.5}li{margin:8px 0;overflow-wrap:anywhere}#status{white-space:pre-line}
#questions img{display:block;max-width:100%;height:auto;max-height:65vh;object-fit:contain;object-position:left;margin-top:.5em}
#upload-form>*{margin:4px 0}#identity{overflow-wrap:anywhere}@media(max-width:460px){main{padding:12px;margin:0 auto}section{padding:16px}}
</style><main><button type="button" id="back" hidden>返回工作台</button><h1>我的作业</h1><p id="status" role="status">正在读取…</p><button type="button" id="retry" hidden>重新读取</button>
<section hidden id="paper"><h2 id="scope"></h2><p id="due"></p><ol id="questions"></ol></section>
<section hidden id="submission"><h2>提交答卷</h2><p id="identity" hidden>请在答卷卷头写清姓名，重名时写上学号。系统将从原件识别身份，无法确认时交由教师核对。</p>
<p>可一次选择多张照片或多页 PDF，合计最多 16 MiB。请将本次答卷的所有页一起提交。</p><form id="upload-form">
<input id="file" aria-label="答卷文件" type="file" accept="image/png,image/jpeg,application/pdf" multiple required><button type="submit" id="upload">提交答卷</button></form></section>
<section hidden id="result"><h2>我的成绩</h2><p id="total"></p><ol id="marks"></ol><button type="button" id="refresh">刷新成绩</button></section></main>
<script>
const el = id => document.getElementById(id);
const entryToken = location.hash.slice(1);
el('back').hidden=new URLSearchParams(location.search).get('preview')!=='1' || history.length<2;
el('back').onclick=()=>history.back();
let token = entryToken;

let mode = '';
function headers() { return {Authorization:'Bearer '+token}; }
async function read(response) {
  const data = await response.json().catch(()=>({}));
  if (!response.ok) throw Object.assign(Error(data.error?.message || data.detail || '请求失败，请重试'),{code:data.error?.code});
  return data;
}
function list(id, items) {
  el(id).replaceChildren(...items.map(text => {const item=document.createElement('li');item.textContent=text;return item;}));
}
const figureUrls = new Map();
function showQuestions(questions, exam) {
  const used = new Set(questions.map(q=>q.figure_id).filter(Boolean));
  for (const [id, promise] of figureUrls) {
    if (!used.has(id)) { figureUrls.delete(id); promise.then(url=>URL.revokeObjectURL(url),()=>{}); }
  }
  el('questions').replaceChildren(...questions.map(q=>{
    const item=document.createElement('li');
    item.textContent=exam && q.score!=null?q.stem+'（'+q.score+' 分）':q.stem;
    if (q.figure_id) {
      const img=document.createElement('img'); img.alt='第 '+q.no+' 题配图'; item.append(img);
      if (!figureUrls.has(q.figure_id)) {
        const promise=fetch('figure/'+encodeURIComponent(q.figure_id),{headers:headers(),cache:'no-store'})
          .then(r=>{if (!r.ok) throw Error(); return r.blob();}).then(blob=>URL.createObjectURL(blob));
        figureUrls.set(q.figure_id,promise);
      }
      figureUrls.get(q.figure_id).then(url=>{img.src=url;},()=>{img.alt+='暂时无法读取';figureUrls.delete(q.figure_id);});
    }
    return item;
  }));
}
async function load() {
  for (const id of ['paper','submission','result','retry']) el(id).hidden=true;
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
    showQuestions(data.questions,data.document_kind==='exam');
    el('paper').hidden=false;
    el('submission').hidden=mode==='screen';
    if (mode==='screen') {
      const exam=data.document_kind==='exam';
      document.title=document.querySelector('h1').textContent=data.class_name+(exam?' · 班级试卷':' · 班级作业');
      el('due').textContent=exam?data.subject+' · 共 '+data.questions.length+' 题 · '+data.total_score+' 分':data.subject;
    }
    el('identity').hidden=mode!=='class';
    if (mode==='personal') {
      el('total').textContent=data.grade?'总分 '+data.grade.total_score+' / '+data.grade.max_score:'教师尚未发布本次成绩';
      list('marks',data.grade?data.grade.items.map(g=>'第 '+g.no+' 题：'+g.score+' / '+g.max+(g.rationale?' · '+g.rationale:'')):[]);
      el('result').hidden=false;
    }
    el('status').textContent=data.returned_at?'老师已退回，请修改后重交。'+(data.return_reason||''):(data.reminded_at?'老师提醒你提交本次答卷。':'');
  } catch(error) {el('status').textContent=error.message;el('retry').hidden=false;}
}
el('upload-form').onsubmit=async event=>{
  event.preventDefault();
  if (mode==='screen' || !mode || el('upload').disabled) return;
  const files=Array.from(el('file').files);
  if (!files.length || files.length>20 || files.some(f=>!f.size) || files.reduce((n,f)=>n+f.size,0)>16777216) {el('status').textContent='一次最多选择 20 个文件，合计最多 16 MiB。';return;}
  const body=new FormData();
  for(const f of files) body.append('files',f);
  el('upload').disabled=true;
  try {
    const data=await read(await fetch(mode==='class'?'class-photo':'photo',{method:'POST',headers:headers(),body}));
    el('status').textContent=mode==='class'?'已收到 '+data.pages+' 页原件，正在识别，最终提交状态以教师核对为准。':data.duplicate?'已收到这份答卷，请勿重复提交':'已收到答卷，共 '+data.pages+' 页';el('file').value='';
  } catch(error) {el('status').textContent=error.message;}
  finally {el('upload').disabled=false;}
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
            if not migrated or db.scalar("""SELECT COUNT(*) FROM schema_migrations WHERE filename IN
                ('0022_homework_publication.sql','0023_homework_intake.sql','0025_homework_class_tickets.sql',
                 '0038_homework_attempt_claims.sql','0039_homework_student_followup.sql')""") != 5:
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
                                 "Content-Security-Policy":"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; img-src blob:; frame-ancestors 'none'; base-uri 'none'"})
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

    def student_questions(paper, scores=False):
        keys = ("no","stem","figure_id","score") if scores else ("no","stem","figure_id")
        return [{key:q[key] for key in keys if key in q} for q in paper["questions"]]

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
            if paper["status"] == "cancelled":
                raise AppError(410,"publication_cancelled","本次发布已撤销，班级展示已关闭。")
            if paper["document_kind"] == "exam":
                return {"mode":"screen","document_kind":"exam","class_name":paper["class_name"],"subject":paper["subject"],
                        "scope":paper["scope"],"total_score":round(sum(q["score"] for q in paper["questions"]),3),
                        "questions":student_questions(paper, scores=True)}
            return {"mode":"screen","class_name":paper["class_name"],"subject":paper["subject"],"scope":paper["scope"],
                    "questions":student_questions(paper)}
        class_link = token.startswith("class.")
        if class_link:
            set_id, student_id = delivery.resolve_class_ticket(app.state.db,token), None
        else:
            set_id, student_id = owner(token)
        p = get_set(app.state.db,set_id)
        record = {"scope":p["scope"],"due_at":p["due_at"],"allow_late":p["allow_late"],
                  "questions":student_questions(p)}
        if student_id:
            from app.domain.teaching.homework_submission_detail import student_policy
            record.update(student_policy(app.state.db,set_id,student_id,record["due_at"]))
        if class_link or token.startswith("submit."):
            return {**record,"mode":"class" if class_link else "submit"}
        row = app.state.db.query_one("""SELECT total_score,max_score,grade FROM homework_submissions
                                        WHERE set_id=? AND student_id=? AND grade_status='confirmed' AND grade_published_at!=''""", (set_id,student_id))
        grade = {"total_score":row["total_score"],"max_score":row["max_score"],"items":[{k:g.get(k) for k in ("no","score","max","rationale")} for g in json.loads(row["grade"])]} if row else None
        return {**record,"grade":grade}

    @app.get("/figure/{figure_id}")
    def figure(figure_id: str, request: Request):
        from app.domain.teaching.homework_figures import published_png
        paper = record(request)
        if not any(q.get("figure_id") == figure_id for q in paper["questions"]):
            raise NotFound("本套题的配图")
        return Response(published_png(app.state.db,figure_id), media_type="image/png")

    @app.post("/class-claim")
    def claim(request:Request,payload:dict):
        token = delivery.claim_class_ticket(app.state.db,bearer(request),payload.get("name"),payload.get("student_no"))
        return {"token":token}

    @app.post("/class-photo")
    async def class_photo(request: Request, background_tasks: BackgroundTasks):
        token = bearer(request)
        set_id = delivery.resolve_class_ticket(app.state.db, token)
        # A personal extension can outlive the class deadline. Recheck the actual
        # student against the receipt timestamp when binding the scanned header.
        closed = app.state.db.scalar("""SELECT 1 FROM homework_sets s WHERE s.id=? AND NOT s.allow_late
            AND julianday(s.due_at)<julianday(?) AND NOT EXISTS (
              SELECT 1 FROM homework_student_followup f JOIN homework_assigned_students a
              ON a.student_id=f.student_id AND a.set_id=f.set_id WHERE f.set_id=s.id AND julianday(f.due_at)>=julianday(?))""",
            (set_id,now_iso(),now_iso()))
        if closed:
            from app.core.errors import Conflict
            raise Conflict("作业已截止且不允许迟交", code="deadline_passed")
        return await upload(request,background_tasks,set_id,"")

    @app.post("/photo")
    async def submit(request: Request,background_tasks: BackgroundTasks):
        set_id, student_id = owner(bearer(request))
        delivery.check_submission(app.state.db,set_id,student_id)
        return await upload(request,background_tasks,set_id,student_id)

    async def upload(request,background_tasks,set_id,student_id):
        from starlette.concurrency import run_in_threadpool
        from app.domain.teaching.homework_intake import receive_files
        from app.domain.teaching.homework_receipt_processing import read_pages
        content_type=request.headers.get("content-type","")
        media_type=content_type.split(";",1)[0].strip().lower()
        if media_type not in (*MEDIA_EXT,"multipart/form-data"):
            raise BadRequest("请选择 JPG、PNG 或 PDF")
        buf=bytearray()
        async for part in request.stream():
            if len(buf)+len(part)>MAX_UPLOAD+(32768 if media_type=="multipart/form-data" else 0):
                raise BadRequest("答卷文件总量超过 16 MiB")
            buf.extend(part)
        def ingest():
            if media_type=="multipart/form-data":
                if len(content_type)>512 or any(c in content_type for c in "\r\n"):
                    raise BadRequest("上传格式无效")
                message=BytesParser(policy=policy.default).parsebytes(b"Content-Type: "+content_type.encode("latin1")+b"\r\n\r\n"+buf)
                parts=list(message.iter_parts())
                if not 1<=len(parts)<=20:
                    raise BadRequest("请选择 1 至 20 个答卷文件")
                files=[]
                for index,item in enumerate(parts,1):
                    ext=MEDIA_EXT.get(item.get_content_type())
                    if not ext or item.get_param("name",header="content-disposition")!="files" or item.is_multipart():
                        raise BadRequest("请选择 JPG、PNG 或 PDF")
                    files.append((f"答卷{index}.{ext}",item.get_payload(decode=True)))
                if sum(len(data) for _,data in files)>MAX_UPLOAD:
                    raise BadRequest("答卷文件总量超过 16 MiB")
            else:
                files=[("答卷."+MEDIA_EXT[media_type],bytes(buf))]
                if media_type in ("image/jpeg","image/png"):
                    from app.domain.teaching.homework_photo import MAX_IMAGE_BYTES
                    if len(files[0][1])>MAX_IMAGE_BYTES:
                        raise BadRequest("照片超过 3 MiB，请压缩后重传")
            if not student_id and delivery.resolve_class_ticket(app.state.db,bearer(request))!=set_id:
                raise Unauthorized("二维码已失效")
            rows=receive_files(app.state.db,set_id,files,"student",student_id=student_id)
            return rows
        rows=await run_in_threadpool(ingest)
        if not student_id:
            # A shared QR token is not a personal credential. Never reveal identity,
            # prior uploads, receipt IDs, grade or per-student policy here.
            if not all(r["duplicate"] for r in rows):
                background_tasks.add_task(read_pages,app.state.db,settings,set_id,[r["id"] for r in rows])
            return {"pages":len(rows)}
        background_tasks.add_task(read_pages,app.state.db,settings,set_id,[r["id"] for r in rows if not r["duplicate"]])
        return {"id":rows[0]["id"],"pages":len(rows),"duplicate":all(r["duplicate"] for r in rows)}
    return app


_local_lock = threading.Lock()
_local = {}
_atexit_registered = False


def _stop_local_servers() -> None:
    """进程退出时停掉本进程起的本地学生门户，避免 8847 端口被占死、后续用例互相干扰。"""
    with _local_lock:
        entries = list(_local.values())
        _local.clear()
    for thread, _url, server in entries:
        server.should_exit = True
        thread.join(timeout=5)


def _register_atexit() -> None:
    global _atexit_registered
    if _atexit_registered:
        return
    _atexit_registered = True
    import atexit
    atexit.register(_stop_local_servers)


def portal_url(settings, db):
    configured=os.getenv("EDU_HOMEWORK_PUBLIC_URL","").strip().rstrip("/")
    if configured:
        parsed=urlparse(configured)
        if parsed.scheme!="https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise BadRequest("EDU_HOMEWORK_PUBLIC_URL 须为学校独立学生门户的 HTTPS 地址")
        host=parsed.hostname.lower().rstrip(".")
        try:
            local_host=not ip_address(host).is_global
        except ValueError:
            local_host="." not in host or host.endswith((".localhost",".local"))
        if local_host:
            raise BadRequest("跨网扫码需要学校可从外网访问的 HTTPS 学生门户")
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
        _register_atexit()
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
