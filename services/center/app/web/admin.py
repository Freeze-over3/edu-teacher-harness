"""校内中心管理控制台：总览、账号、知识库、事件与审计。

控制台只服务学校管理员，是学校自己运营校内中心的入口。页面刻意用服务端渲染的
普通表单（POST → 重定向 → GET），不引入前端框架、构建链或 CDN：这个页面不该
成为第二个单页应用，也不该在离线校园网里因为外链而变慢。

几条固定约定：

- 所有页面的正文与属性值都经过 :func:`html.escape`，用户输入永远按文本处理；
- 身份只认 :func:`app.api.deps.load_principal`；未登录或非学校管理员一律 302 到
  登录页，不返回 401/403 的错误页；
- 所有 POST 先做同源校验（``Origin`` 优先，其次 ``Referer``），缺失或不同源返回
  400，避免控制台表单被跨站页面顺手提交；
- 离职只做「停用」：停用会撤销会话，本机数据保持原样，控制台不提供物理清除入口。
"""

from __future__ import annotations

import csv
import io
import secrets
from html import escape
from urllib.parse import parse_qs, urlsplit

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from app.api.deps import Principal, get_db, get_settings, load_principal, request_token
from app.core.config import Settings
from app.core.db import Database
from app.core.errors import AppError, BadRequest
from app.domain import audit, capabilities, events
from app.domain.auth import service as auth_service
from app.domain.knowledge import grants as grant_service, service as knowledge_service, submissions as submission_service
from app.domain.knowledge import service as knowledge_service
from app.domain.knowledge.embedding import EmbeddingError

router = APIRouter(prefix="/admin", tags=["admin"])

ENDPOINT = "/admin/login"

_CSS = """
:root { color-scheme: light dark; }
* { box-sizing: border-box; }
body { font: 14px/1.6 system-ui, -apple-system, "Segoe UI", "Microsoft YaHei", sans-serif;
       margin: 0; padding: 24px; background: #f6f7f9; color: #1f2328; }
@media (prefers-color-scheme: dark) { body { background:#15171a; color:#e6e8eb; } }
main { max-width: 1040px; margin: 0 auto; }
a { color: #2563eb; text-decoration: none; }
a:hover { text-decoration: underline; }
h1 { font-size: 20px; margin: 0 0 4px; }
h2 { font-size: 15px; margin: 28px 0 8px; }
p.sub { margin: 0 0 20px; opacity: .65; }
header.top { display:flex; justify-content:space-between; align-items:center; gap:16px;
             flex-wrap:wrap; padding-bottom:14px; border-bottom:1px solid rgba(128,128,128,.22);
             margin-bottom:22px; }
nav { display:flex; gap:14px; align-items:center; flex-wrap:wrap; }
nav a { font-size:13px; }
table { width: 100%; border-collapse: collapse; background: #fff; border-radius: 10px; overflow: hidden; }
@media (prefers-color-scheme: dark) { table { background:#1d2024; } }
th, td { text-align: left; padding: 9px 12px; border-bottom: 1px solid rgba(128,128,128,.18);
         vertical-align: top; }
th { font-weight: 600; opacity: .7; font-size: 12px; white-space: nowrap; }
tr:last-child td { border-bottom: 0; }
form { display: inline; }
form.block { display: block; }
input, select, textarea { padding: 6px 8px; border: 1px solid rgba(128,128,128,.35); border-radius: 6px;
        background: transparent; color: inherit; font: inherit; }
input[type="password"] { width: 130px; }
button { padding: 6px 12px; border-radius: 6px; border: 1px solid rgba(128,128,128,.35);
         background: #fff; color: inherit; cursor: pointer; font: inherit; }
@media (prefers-color-scheme: dark) { button { background:#262a2f; } }
button.danger { border-color: #d0493a; color: #d0493a; }
.card { background: #fff; border-radius: 10px; padding: 16px; }
@media (prefers-color-scheme: dark) { .card { background:#1d2024; } }
.row { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; }
.stack { display: flex; flex-direction: column; gap: 10px; max-width: 640px; }
.stack label { display: flex; flex-direction: column; gap: 4px; font-size: 13px; }
.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; }
.k { font-size: 12px; opacity: .6; }
.v { font-size: 20px; font-weight: 600; margin-top: 2px; }
.err { color: #d0493a; margin: 8px 0; }
.ok { color: #15803d; margin: 8px 0; }
.warn { color: #b45309; font-size: 12px; margin-top: 4px; }
.muted { opacity: .6; font-size: 12px; }
.wrap { overflow-wrap: anywhere; }
td.actions { white-space: nowrap; }
"""

# 事件类型与角色、语料的中文标签集中在这里，页面与下拉框共用，避免两处文案漂移。
_KIND_LABELS = {
    "homework_submission": "作业提交",
    "grade_import": "成绩导入",
    "parent_message": "家长留言",
    "notice": "通知",
}
_ROLE_LABELS = {"teacher": "教师", "school_admin": "学校管理员"}
_STATUS_LABELS = {"active": "启用", "disabled": "停用"}
_CORPUS_LABELS = {"public": "公共库", "school": "校本库", "controlled": "受控库"}
_PERMISSION_LABELS = {"public": "公开", "school": "校内", "restricted": "受限", "controlled": "受控"}


# ---------------------------------------------------------------------------
# 路由：总览与登录
# ---------------------------------------------------------------------------


@router.get("", response_model=None)
def dashboard(
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    principal = _principal(request, db)
    if principal is None or not principal.is_admin:
        return _redirect_to_login()

    teachers = auth_service.list_teachers(db, principal.school_id)
    stats = knowledge_service.stats(db)
    public_docs = int(stats["corpora"].get("public", {}).get("documents", 0))
    school_docs = int(stats["corpora"].get("school", {}).get("documents", 0))
    embedder_name = str(request.app.state.embedder.name)
    model_configured = bool(
        settings.llm_base_url.strip()
        and settings.llm_api_key.strip()
        and settings.llm_model.strip()
    )
    pending_events = len(events.pending(db, principal.teacher_id, limit=200))

    embedding_extra = ""
    if embedder_name == "hashing-v1":
        embedding_extra = '<p class="warn">字面匹配，未接语义模型</p>'

    model_value = "已配置" if model_configured else "未配置"
    model_extra = (
        f'<p class="muted">模型：{escape(settings.llm_model)}</p>' if model_configured else ""
    )

    body = f"""<h1>{escape(principal.school['name'])} · 校内中心</h1>
<p class="sub">学校编码 {escape(principal.school['code'])}　当前管理员：{escape(principal.display_name)}</p>
<div class="grid">
  <div class="card"><div class="k">教师账号</div><div class="v">{len(teachers)}</div></div>
  <div class="card"><div class="k">公共库资料</div><div class="v">{public_docs}</div></div>
  <div class="card"><div class="k">校本库资料</div><div class="v">{school_docs}</div></div>
  <div class="card"><div class="k">知识库分块</div><div class="v">{int(stats['chunks'])}</div></div>
  <div class="card"><div class="k">检索模式</div><div class="v">{escape(embedder_name)}</div>{embedding_extra}</div>
  <div class="card"><div class="k">模型配置</div><div class="v">{model_value}</div>{model_extra}</div>
  <div class="card"><div class="k">待读事件</div><div class="v">{pending_events}</div></div>
</div>
<h2>常用操作</h2>
<div class="card row">
  <a href="/admin/accounts">管理教师账号</a>
  <a href="/admin/knowledge">维护知识库</a>
  <a href="/admin/events">推送事件</a>
  <a href="/admin/audit">查看审计</a>
</div>
<p class="muted">教师离职只做停用：停用会撤销其登录会话，本机数据保留。</p>"""
    return HTMLResponse(_page("总览", body, principal=principal))


@router.get("/login", response_model=None)
def login_page(request: Request) -> Response:
    return HTMLResponse(_login_page())


@router.post("/login", response_model=None)
async def login_submit(
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    if not _same_origin(request):
        return _cross_origin_response()
    form = await _form(request)
    try:
        result = auth_service.login(
            db,
            settings,
            account=form.get("account", ""),
            password=form.get("password", ""),
            client="admin-console",
        )
    except AppError as exc:
        # 失败仍然停在登录页，状态码 200，避免把失败原因暴露成接口语义。
        return HTMLResponse(_login_page(exc.message), status_code=200)
    response = RedirectResponse("/admin", status_code=303)
    response.set_cookie(
        key=settings.cookie_name,
        value=result.token,
        httponly=True,
        samesite="strict",
        secure=settings.cookie_secure,
        max_age=settings.session_hours * 3600,
        path="/",
    )
    return response


@router.post("/logout", response_model=None)
async def logout(
    request: Request,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    if not _same_origin(request):
        return _cross_origin_response()
    principal = _principal(request, db)
    if principal is not None:
        auth_service.logout(db, principal)
    response = RedirectResponse(ENDPOINT, status_code=303)
    response.delete_cookie(settings.cookie_name, path="/")
    return response


# ---------------------------------------------------------------------------
# 路由：教师账号
# ---------------------------------------------------------------------------


@router.get("/accounts", response_model=None)
def accounts_page(request: Request, db: Database = Depends(get_db)) -> Response:
    principal = _principal(request, db)
    if principal is None or not principal.is_admin:
        return _redirect_to_login()
    return HTMLResponse(_accounts_page(principal, _teachers(db, principal)))


@router.post("/accounts", response_model=None)
async def create_account(request: Request, db: Database = Depends(get_db)) -> Response:
    guard = _post_guard(request, db)
    if guard is not None:
        return guard
    principal = _principal(request, db)
    assert principal is not None
    form = await _form(request)
    try:
        auth_service.create_teacher(
            db,
            school_id=principal.school_id,
            account=form.get("account", ""),
            name=form.get("name", ""),
            password=form.get("password", ""),
            role=form.get("role", "teacher") or "teacher",
        )
    except AppError as exc:
        return HTMLResponse(
            _accounts_page(principal, _teachers(db, principal), error=exc.message),
            status_code=exc.status,
        )
    return RedirectResponse("/admin/accounts", status_code=303)


@router.post("/accounts/import", response_model=None)
async def import_accounts(request: Request, db: Database = Depends(get_db)) -> Response:
    guard = _post_guard(request, db)
    if guard is not None:
        return guard
    principal = _principal(request, db)
    assert principal is not None
    form = await _form(request)
    raw = form.get("csv", "")
    try:
        created, skipped = _import_rows(db, principal, raw)
    except AppError as exc:
        return HTMLResponse(
            _accounts_page(principal, _teachers(db, principal), error=exc.message),
            status_code=exc.status,
        )
    # 初始口令只在这里出现一次，因此导入结果直接渲染，不再重定向。
    return HTMLResponse(_import_result_page(principal, created, skipped))


@router.post("/accounts/{teacher_id}/status", response_model=None)
async def change_status(
    teacher_id: str,
    request: Request,
    db: Database = Depends(get_db),
) -> Response:
    guard = _post_guard(request, db)
    if guard is not None:
        return guard
    principal = _principal(request, db)
    assert principal is not None
    form = await _form(request)
    try:
        auth_service.update_teacher(db, principal, teacher_id, status=form.get("status", ""))
    except AppError as exc:
        return HTMLResponse(
            _accounts_page(principal, _teachers(db, principal), error=exc.message),
            status_code=exc.status,
        )
    return RedirectResponse("/admin/accounts", status_code=303)


@router.post("/accounts/{teacher_id}/role", response_model=None)
async def change_role(
    teacher_id: str,
    request: Request,
    db: Database = Depends(get_db),
) -> Response:
    guard = _post_guard(request, db)
    if guard is not None:
        return guard
    principal = _principal(request, db)
    assert principal is not None
    form = await _form(request)
    try:
        auth_service.update_teacher(db, principal, teacher_id, role=form.get("role", ""))
    except AppError as exc:
        return HTMLResponse(
            _accounts_page(principal, _teachers(db, principal), error=exc.message),
            status_code=exc.status,
        )
    return RedirectResponse("/admin/accounts", status_code=303)


@router.post("/accounts/{teacher_id}/password", response_model=None)
async def reset_password(
    teacher_id: str,
    request: Request,
    db: Database = Depends(get_db),
) -> Response:
    guard = _post_guard(request, db)
    if guard is not None:
        return guard
    principal = _principal(request, db)
    assert principal is not None
    form = await _form(request)
    try:
        auth_service.set_password(db, principal, teacher_id, form.get("password", ""))
    except AppError as exc:
        return HTMLResponse(
            _accounts_page(principal, _teachers(db, principal), error=exc.message),
            status_code=exc.status,
        )
    return RedirectResponse("/admin/accounts", status_code=303)


# ---------------------------------------------------------------------------
# 路由：知识库
# ---------------------------------------------------------------------------


@router.get("/knowledge", response_model=None)
def knowledge_page(request: Request, db: Database = Depends(get_db)) -> Response:
    principal = _principal(request, db)
    if principal is None or not principal.is_admin:
        return _redirect_to_login()
    return HTMLResponse(
        _knowledge_page(
            principal,
            _documents(db),
            teachers=_teachers(db, principal),
            grants=grant_service.list_grants(db),
            submissions=submission_service.list_pending(db),
        )
    )


@router.post("/knowledge", response_model=None)
async def create_document(request: Request, db: Database = Depends(get_db)) -> Response:
    guard = _post_guard(request, db)
    if guard is not None:
        return guard
    principal = _principal(request, db)
    assert principal is not None
    form = await _form(request)
    try:
        knowledge_service.create_document(
            db,
            request.app.state.embedder,
            principal,
            corpus=form.get("corpus", "school"),
            title=form.get("title", ""),
            body=form.get("body", ""),
            source=form.get("source", ""),
            permission=form.get("permission", ""),
        )
    except (AppError, EmbeddingError) as exc:
        return HTMLResponse(
            _knowledge_page(principal, _documents(db), teachers=_teachers(db, principal), grants=grant_service.list_grants(db), error=_error_text(exc)),
            status_code=_error_status(exc),
        )
    return RedirectResponse("/admin/knowledge", status_code=303)


@router.post("/knowledge/reindex", response_model=None)
async def reindex(request: Request, db: Database = Depends(get_db)) -> Response:
    guard = _post_guard(request, db)
    if guard is not None:
        return guard
    principal = _principal(request, db)
    assert principal is not None
    try:
        knowledge_service.reindex_all(db, request.app.state.embedder)
    except EmbeddingError as exc:
        return HTMLResponse(
            _knowledge_page(principal, _documents(db), teachers=_teachers(db, principal), grants=grant_service.list_grants(db), error=_error_text(exc)),
            status_code=_error_status(exc),
        )
    return RedirectResponse("/admin/knowledge", status_code=303)


@router.post("/knowledge/{doc_id}/delete", response_model=None)
async def delete_document(doc_id: str, request: Request, db: Database = Depends(get_db)) -> Response:
    guard = _post_guard(request, db)
    if guard is not None:
        return guard
    principal = _principal(request, db)
    assert principal is not None
    try:
        knowledge_service.delete_document(db, principal, doc_id)
    except AppError as exc:
        return HTMLResponse(
            _knowledge_page(principal, _documents(db), error=exc.message),
            status_code=exc.status,
        )
    return RedirectResponse("/admin/knowledge", status_code=303)


@router.post("/knowledge/documents/{doc_id}/promote", response_model=None)
def promote_document_console(doc_id: str, request: Request, db: Database = Depends(get_db)) -> Response:
    guard = _post_guard(request, db)
    if guard is not None:
        return guard
    principal = _principal(request, db)
    assert principal is not None
    try:
        knowledge_service.promote_document(db, principal, doc_id)
    except (AppError, ValueError) as exc:
        return HTMLResponse(
            _knowledge_page(
                principal,
                _documents(db),
                teachers=_teachers(db, principal),
                grants=grant_service.list_grants(db),
                error=_error_text(exc),
            ),
            status_code=400,
        )
    return RedirectResponse(url="/admin/knowledge", status_code=303)


@router.post("/knowledge/submissions/{submission_id}/approve", response_model=None)
async def approve_submission(submission_id: str, request: Request, db: Database = Depends(get_db)) -> Response:
    guard = _post_guard(request, db)
    if guard is not None:
        return guard
    principal = _principal(request, db)
    assert principal is not None
    form = await _form(request)
    try:
        submission_service.approve(
            db,
            request.app.state.settings,
            principal,
            submission_id,
            note=form.get("note", ""),
        )
    except (AppError, ValueError) as exc:
        return HTMLResponse(
            _knowledge_page(
                principal,
                _documents(db),
                teachers=_teachers(db, principal),
                grants=grant_service.list_grants(db),
                submissions=submission_service.list_pending(db),
                error=_error_text(exc),
            ),
            status_code=_error_status(exc),
        )
    return RedirectResponse("/admin/knowledge", status_code=303)


@router.post("/knowledge/submissions/{submission_id}/reject", response_model=None)
async def reject_submission(submission_id: str, request: Request, db: Database = Depends(get_db)) -> Response:
    guard = _post_guard(request, db)
    if guard is not None:
        return guard
    principal = _principal(request, db)
    assert principal is not None
    form = await _form(request)
    try:
        submission_service.reject(db, principal, submission_id, note=form.get("note", ""))
    except (AppError, ValueError) as exc:
        return HTMLResponse(
            _knowledge_page(
                principal,
                _documents(db),
                teachers=_teachers(db, principal),
                grants=grant_service.list_grants(db),
                submissions=submission_service.list_pending(db),
                error=_error_text(exc),
            ),
            status_code=_error_status(exc),
        )
    return RedirectResponse("/admin/knowledge", status_code=303)


@router.post("/knowledge/grants", response_model=None)
async def create_grant(request: Request, db: Database = Depends(get_db)) -> Response:
    guard = _post_guard(request, db)
    if guard is not None:
        return guard
    principal = _principal(request, db)
    assert principal is not None
    form = await _form(request)
    try:
        grant = grant_service.create_grant(
            db,
            document_id=form.get("document_id", ""),
            teacher_id=form.get("teacher_id", ""),
            granted_by=principal.teacher_id,
            ttl_hours=int(form.get("ttl_hours") or 0),
        )
    except (AppError, ValueError) as exc:
        return HTMLResponse(
            _knowledge_page(
                principal,
                _documents(db),
                teachers=_teachers(db, principal),
                grants=grant_service.list_grants(db),
                error=_error_text(exc),
            ),
            status_code=_error_status(exc),
        )
    audit.record(
        db,
        school_id=principal.school_id,
        teacher_id=principal.teacher_id,
        action="kb.grant_created",
        subject=grant["id"],
        detail={"document_id": grant["document_id"], "teacher_id": grant["teacher_id"]},
    )
    return RedirectResponse("/admin/knowledge", status_code=303)


@router.post("/knowledge/grants/{grant_id}/revoke", response_model=None)
async def revoke_grant(grant_id: str, request: Request, db: Database = Depends(get_db)) -> Response:
    guard = _post_guard(request, db)
    if guard is not None:
        return guard
    principal = _principal(request, db)
    assert principal is not None
    try:
        grant_service.delete_grant(db, grant_id)
    except AppError as exc:
        return HTMLResponse(
            _knowledge_page(
                principal,
                _documents(db),
                teachers=_teachers(db, principal),
                grants=grant_service.list_grants(db),
                error=exc.message,
            ),
            status_code=exc.status,
        )
    audit.record(
        db,
        school_id=principal.school_id,
        teacher_id=principal.teacher_id,
        action="kb.grant_revoked",
        subject=grant_id,
    )
    return RedirectResponse("/admin/knowledge", status_code=303)


# ---------------------------------------------------------------------------
# 路由：事件
# ---------------------------------------------------------------------------


@router.get("/events", response_model=None)
def events_page(request: Request, db: Database = Depends(get_db)) -> Response:
    principal = _principal(request, db)
    if principal is None or not principal.is_admin:
        return _redirect_to_login()
    return HTMLResponse(_events_page(principal, events.list_all(db, limit=100)))


@router.post("/events", response_model=None)
async def push_event(request: Request, db: Database = Depends(get_db)) -> Response:
    guard = _post_guard(request, db)
    if guard is not None:
        return guard
    principal = _principal(request, db)
    assert principal is not None
    form = await _form(request)
    kind = form.get("kind", "")
    try:
        event = events.push(
            db,
            kind=kind,
            title=form.get("title", ""),
            body=form.get("body", ""),
        )
    except AppError as exc:
        return HTMLResponse(
            _events_page(principal, events.list_all(db, limit=100), error=exc.message),
            status_code=exc.status,
        )
    audit.record(
        db,
        school_id=principal.school_id,
        teacher_id=principal.teacher_id,
        action="event.pushed",
        subject=event["id"],
        detail={"kind": kind},
    )
    return RedirectResponse("/admin/events", status_code=303)


# ---------------------------------------------------------------------------
# 路由：审计
# ---------------------------------------------------------------------------


@router.get("/audit", response_model=None)
def audit_page(
    request: Request,
    action: str = "",
    db: Database = Depends(get_db),
) -> Response:
    principal = _principal(request, db)
    if principal is None or not principal.is_admin:
        return _redirect_to_login()
    action = (action or "").strip()[:120]
    rows = audit.query(db, principal.school_id, action=action, limit=200)
    return HTMLResponse(_audit_page(principal, rows, action=action, db=db))


@router.get("/capabilities", response_model=None)
def capabilities_page(request: Request, db: Database = Depends(get_db)) -> Response:
    principal = _principal(request, db)
    if principal is None or not principal.is_admin:
        return _redirect_to_login()
    return HTMLResponse(_capabilities_page(principal, capabilities.list_effective(db, principal)))


@router.post("/capabilities/{key}", response_model=None)
async def toggle_capability(key: str, request: Request, db: Database = Depends(get_db)) -> Response:
    guard = _post_guard(request, db)
    if guard is not None:
        return guard
    principal = _principal(request, db)
    assert principal is not None
    form = await _form(request)
    enabled = form.get("enabled", "") == "1"
    try:
        capabilities.set_enabled(db, principal, key, enabled)
    except AppError as exc:
        return HTMLResponse(
            _capabilities_page(principal, capabilities.list_effective(db, principal), error=exc.message),
            status_code=exc.status,
        )
    return RedirectResponse("/admin/capabilities", status_code=303)


# ---------------------------------------------------------------------------
# 辅助：身份、同源与表单
# ---------------------------------------------------------------------------


def _principal(request: Request, db: Database) -> Principal | None:
    """只认中心签发的会话；任何失败都视为未登录，不向页面泄露原因。"""
    try:
        return load_principal(db, request_token(request))
    except AppError:
        return None


def _redirect_to_login() -> RedirectResponse:
    return RedirectResponse(ENDPOINT, status_code=302)


def _cross_origin_response() -> HTMLResponse:
    return HTMLResponse("跨站请求已被拒绝", status_code=400)


def _same_origin(request: Request) -> bool:
    """Origin 优先，其次 Referer；两者都没有视为跨站。"""
    origin = request.headers.get("origin", "").strip()
    referer = request.headers.get("referer", "").strip()
    if origin:
        candidate = origin
    elif referer:
        candidate = referer
    else:
        return False
    try:
        netloc = urlsplit(candidate).netloc
    except ValueError:
        return False
    return bool(netloc) and netloc == request.url.netloc


def _post_guard(request: Request, db: Database) -> Response | None:
    """POST 的统一前置检查：同源 → 管理员；返回 None 表示可以继续。"""
    if not _same_origin(request):
        return _cross_origin_response()
    principal = _principal(request, db)
    if principal is None or not principal.is_admin:
        return _redirect_to_login()
    return None


async def _form(request: Request) -> dict[str, str]:
    """解析 urlencoded 表单；同名字段取最后一个值。"""
    raw = (await request.body()).decode("utf-8", errors="replace")
    return {key: values[-1] for key, values in parse_qs(raw, keep_blank_values=True).items()}


def _teachers(db: Database, principal: Principal) -> list[dict]:
    return auth_service.list_teachers(db, principal.school_id)


def _documents(db: Database) -> list[dict]:
    return knowledge_service.list_documents(db, limit=200)


def _error_text(exc: Exception) -> str:
    if isinstance(exc, AppError):
        return exc.message
    if isinstance(exc, EmbeddingError):
        return f"向量化失败：{exc}"
    return "操作失败，请稍后重试"


def _error_status(exc: Exception) -> int:
    if isinstance(exc, AppError):
        return exc.status
    return 503


def _import_rows(
    db: Database, principal: Principal, raw: str
) -> tuple[list[dict], list[dict]]:
    """逐行导入 ``账号,姓名[,角色]``；重复或不合法的行跳过并记录原因。"""
    try:
        rows = list(csv.reader(io.StringIO(raw or "")))
    except csv.Error as exc:
        raise BadRequest(f"CSV 解析失败：{exc}", code="bad_csv") from exc

    created: list[dict] = []
    skipped: list[dict] = []
    first_row = True
    for line_no, row in enumerate(rows, start=1):
        parts = [part.strip() for part in row]
        if not any(parts):
            continue
        if first_row:
            first_row = False
            if parts and parts[0].lower() in ("account", "账号"):
                continue  # 表头
        if len(parts) < 2 or not parts[0] or not parts[1]:
            skipped.append({"line": line_no, "account": parts[0] if parts else "", "reason": "缺少账号或姓名"})
            continue
        account = parts[0].lower()
        name = parts[1]
        role = parts[2] if len(parts) > 2 and parts[2] else "teacher"
        password = secrets.token_urlsafe(9)
        try:
            auth_service.create_teacher(
                db,
                school_id=principal.school_id,
                account=account,
                name=name,
                password=password,
                role=role,
            )
        except AppError as exc:
            skipped.append({"line": line_no, "account": account, "reason": exc.message})
            continue
        created.append(
            {"account": account, "name": name, "role": role, "initial_password": password}
        )
    return created, skipped


# ---------------------------------------------------------------------------
# 页面骨架
# ---------------------------------------------------------------------------


def _page(title: str, body: str, *, principal: Principal | None = None) -> str:
    nav = _nav(principal) if principal is not None else ""
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} · 校内中心</title><style>{_CSS}</style></head>
<body><main>{nav}{body}</main></body></html>"""


def _nav(principal: Principal) -> str:
    return f"""<header class="top">
<div><strong>{escape(str(principal.school['name']))}</strong>
<span class="muted">　{escape(str(principal.school['code']))}</span></div>
<nav>
<a href="/admin">总览</a>
<a href="/admin/accounts">教师账号</a>
<a href="/admin/knowledge">知识库</a>
<a href="/admin/capabilities">能力包</a>
<a href="/admin/events">事件</a>
<a href="/admin/audit">审计</a>
<form method="post" action="/admin/logout"><button type="submit">退出登录</button></form>
</nav></header>"""


def _login_page(error: str = "") -> str:
    message = f'<p class="err">{escape(error)}</p>' if error else ""
    return _page(
        "管理员登录",
        f"""<div class="card stack" style="max-width:420px;margin:8vh auto 0">
<h1>校内中心 · 管理员登录</h1>
<p class="sub">仅学校管理员可进入管理控制台</p>
{message}
<form method="post" action="/admin/login" class="block stack">
<label>账号<input name="account" autocomplete="username" required autofocus></label>
<label>口令<input name="password" type="password" autocomplete="current-password" required></label>
<button type="submit">登录</button>
</form></div>""",
    )


def _accounts_page(
    principal: Principal,
    rows: list[dict],
    *,
    error: str = "",
) -> str:
    message = f'<p class="err">{escape(error)}</p>' if error else ""
    body_rows: list[str] = []
    for row in rows:
        teacher_id = escape(str(row.get("id", "")))
        status = str(row.get("status", ""))
        role = str(row.get("role", ""))
        status_form = (
            f'<form method="post" action="/admin/accounts/{teacher_id}/status">'
            f'<input type="hidden" name="status" value="{"disabled" if status == "active" else "active"}">'
            f'<button type="submit">{"停用" if status == "active" else "启用"}</button></form>'
        )
        target_role = "teacher" if role == "school_admin" else "school_admin"
        role_label = "设为教师" if role == "school_admin" else "设为管理员"
        role_form = (
            f'<form method="post" action="/admin/accounts/{teacher_id}/role">'
            f'<input type="hidden" name="role" value="{target_role}">'
            f'<button type="submit">{role_label}</button></form>'
        )
        password_form = (
            f'<form method="post" action="/admin/accounts/{teacher_id}/password" class="row">'
            '<input name="password" type="password" placeholder="新口令（≥8 位）" required minlength="8">'
            '<button type="submit">重置口令</button></form>'
        )
        body_rows.append(
            "<tr>"
            f"<td>{escape(str(row.get('account', '')))}</td>"
            f"<td>{escape(str(row.get('name', '')))}</td>"
            f"<td>{escape(_ROLE_LABELS.get(role, role))}</td>"
            f"<td>{escape(_STATUS_LABELS.get(status, status))}</td>"
            f"<td class=\"muted\">{escape(str(row.get('created_at', '')))}</td>"
            f'<td class="actions">{status_form} {role_form} {password_form}</td>'
            "</tr>"
        )
    table = (
        "<table><thead><tr><th>账号</th><th>姓名</th><th>角色</th><th>状态</th>"
        "<th>创建时间</th><th>操作</th></tr></thead>"
        f"<tbody>{''.join(body_rows)}</tbody></table>"
    )
    return _page(
        "教师账号",
        f"""<h1>{escape(str(principal.school['name']))} · 教师账号</h1>
<p class="sub">建号、停用、重置口令、调整角色。停用会撤销该教师当前的登录会话，本机数据保留。</p>
{message}
<h2>账号列表（{len(rows)}）</h2>{table}
<h2>新建教师</h2>
<div class="card">
<form method="post" action="/admin/accounts" class="row block">
<input name="account" placeholder="账号" required>
<input name="name" placeholder="姓名" required>
<input name="password" type="password" placeholder="初始口令（≥8 位）" required minlength="8">
<select name="role">
<option value="teacher">教师</option>
<option value="school_admin">学校管理员</option>
</select>
<button type="submit">创建</button>
</form></div>
<h2>CSV 批量导入</h2>
<div class="card">
<form method="post" action="/admin/accounts/import" class="block stack">
<label>CSV 内容（每行：账号,姓名,角色；角色可省略）
<textarea name="csv" rows="6" placeholder="account,name,role&#10;teacher10,王老师,teacher&#10;admin02,李管理员,school_admin"></textarea>
</label>
<button type="submit">导入并生成初始口令</button>
</form>
<p class="muted">导入会为每个新账号生成随机初始口令，只在导入结果页显示一次。重复账号会跳过并列出原因。</p>
</div>""",
        principal=principal,
    )


def _import_result_page(
    principal: Principal,
    created: list[dict],
    skipped: list[dict],
) -> str:
    created_rows = "".join(
        "<tr>"
        f"<td>{escape(str(item['account']))}</td>"
        f"<td>{escape(str(item['name']))}</td>"
        f"<td>{escape(_ROLE_LABELS.get(str(item['role']), str(item['role'])))}</td>"
        f"<td><code>{escape(str(item['initial_password']))}</code></td>"
        "</tr>"
        for item in created
    )
    created_table = (
        "<table><thead><tr><th>账号</th><th>姓名</th><th>角色</th><th>初始口令</th></tr></thead>"
        f"<tbody>{created_rows}</tbody></table>"
        if created
        else '<p class="muted">本次没有创建新账号。</p>'
    )
    skipped_rows = "".join(
        "<tr>"
        f"<td>{escape(str(item.get('line', '')))}</td>"
        f"<td>{escape(str(item.get('account', '')))}</td>"
        f"<td>{escape(str(item.get('reason', '')))}</td>"
        "</tr>"
        for item in skipped
    )
    skipped_table = (
        "<table><thead><tr><th>行号</th><th>账号</th><th>跳过原因</th></tr></thead>"
        f"<tbody>{skipped_rows}</tbody></table>"
        if skipped
        else '<p class="muted">没有跳过任何行。</p>'
    )
    return _page(
        "导入结果",
        f"""<h1>导入结果</h1>
<p class="sub">成功创建 {len(created)} 个账号，跳过 {len(skipped)} 行。</p>
<h2>新建账号与初始口令（仅显示一次）</h2>{created_table}
<h2>跳过的行</h2>{skipped_table}
<p><a href="/admin/accounts">返回教师账号</a></p>""",
        principal=principal,
    )


def _knowledge_page(
    principal: Principal,
    documents: list[dict],
    *,
    teachers: list[dict] | None = None,
    grants: list[dict] | None = None,
    submissions: list[dict] | None = None,
    error: str = "",
) -> str:
    teachers = teachers or []
    grants = grants or []
    submissions = submissions or []
    teacher_names = {str(item["id"]): f"{item['name']}（{item['account']}）" for item in teachers}
    submission_rows = "".join(
        "<tr>"
        f"<td>{escape(str(row.get('title', '')))}</td>"
        f"<td>{escape(str(row.get('teacher_name', '')))}</td>"
        f"<td>{'公共库' if str(row.get('corpus')) == 'public' else '校本库'}</td>"
        f"<td class=\"muted\">{escape(str(row.get('created_at', '')))}</td>"
        f'<td class="actions">'
        f'<form method="post" action="/admin/knowledge/submissions/{escape(str(row.get("id", "")))}/approve" class="row">'
        '<input name="note" placeholder="审核备注（可选）" maxlength="200">'
        '<button type="submit">通过并入库</button></form>'
        f'<form method="post" action="/admin/knowledge/submissions/{escape(str(row.get("id", "")))}/reject" class="row">'
        '<input name="note" placeholder="驳回原因（必填）" required maxlength="200">'
        '<button type="submit" class="danger">驳回</button></form>'
        "</td></tr>"
        for row in submissions
    )
    submissions_table = (
        "<table><thead><tr><th>标题</th><th>教师</th><th>目标库</th><th>提交时间</th><th>操作</th></tr></thead>"
        f"<tbody>{submission_rows}</tbody></table>"
        if submissions
        else '<p class="muted">没有待审投稿。</p>'
    )
    controlled = [doc for doc in documents if str(doc.get("corpus")) == "controlled"]
    grant_rows = "".join(
        "<tr>"
        f"<td>{escape(str(row.get('title', '')))}</td>"
        f"<td>{escape(teacher_names.get(str(row.get('teacher_id')), str(row.get('teacher_id', ''))))}</td>"
        f"<td class=\"muted\">{escape(str(row.get('created_at', '')))}</td>"
        f"<td class=\"muted\">{escape(str(row.get('expires_at') or '不过期'))}</td>"
        f'<td class="actions"><form method="post" action="/admin/knowledge/grants/{escape(str(row.get("id", "")))}/revoke">'
        '<button type="submit" class="danger">撤销</button></form></td>'
        "</tr>"
        for row in grants
    )
    grants_table = (
        "<table><thead><tr><th>资料</th><th>教师</th><th>授权时间</th><th>有效期</th><th>操作</th></tr></thead>"
        f"<tbody>{grant_rows}</tbody></table>"
        if grants
        else '<p class="muted">还没有受控库授权。</p>'
    )
    staging = [doc for doc in documents if str(doc.get("status", "")) == "staging"]
    staging_rows = "".join(
        "<tr>"
        f"<td>{escape(str(row.get('title', '')))}</td>"
        f"<td>{escape(str(row.get('zone') or row.get('corpus', '')))}</td>"
        f"<td class=\"muted\">{escape(str(row.get('source', '')))}</td>"
        f'<td class="actions"><form method="post" action="/admin/knowledge/documents/{escape(str(row.get("id", "")))}/promote">'
        '<button type="submit">转为正式</button></form></td></tr>'
        for row in staging
    )
    staging_table = (
        "<table><thead><tr><th>标题</th><th>归属区</th><th>来源</th><th>操作</th></tr></thead>"
        f"<tbody>{staging_rows}</tbody></table>"
        if staging
        else '<p class="muted">没有暂存资料。</p>'
    )
    document_options = "".join(
        f'<option value="{escape(str(doc["id"]))}">{escape(str(doc.get("title", "")))}</option>'
        for doc in controlled
    )
    teacher_options = "".join(
        f'<option value="{escape(str(item["id"]))}">{escape(item["name"])}（{escape(item["account"])}）</option>'
        for item in teachers
        if item.get("status") == "active"
    )
    grant_form = (
        f"""<div class="card">
<form method="post" action="/admin/knowledge/grants" class="block stack">
<label>受控资料<select name="document_id">{document_options}</select></label>
<label>授权给<select name="teacher_id">{teacher_options}</select></label>
<label>有效期（小时，0 表示不过期）<input name="ttl_hours" type="number" min="0" max="8760" value="72"></label>
<button type="submit">授权</button>
</form>
<p class="muted">受控库资料默认不返回给教师；授权只对这位教师生效，撤销即时失效。</p>
</div>"""
        if controlled and teacher_options
        else '<p class="muted">还没有受控库资料（先在下面按「受控库」新建），或没有可授权的教师。</p>'
    )
    message = f'<p class="err">{escape(error)}</p>' if error else ""
    body_rows: list[str] = []
    for doc in documents:
        doc_id = escape(str(doc.get("id", "")))
        corpus = str(doc.get("corpus", ""))
        permission = str(doc.get("permission", ""))
        body_rows.append(
            "<tr>"
            f"<td>{escape(str(doc.get('title', '')))}</td>"
            f"<td>{escape(_CORPUS_LABELS.get(corpus, corpus))}</td>"
            f"<td>{escape(_PERMISSION_LABELS.get(permission, permission))}</td>"
            f"<td>{int(doc.get('chars', 0))}</td>"
            f"<td class=\"muted\">{escape(str(doc.get('updated_at', '')))}</td>"
            f'<td class="actions"><form method="post" action="/admin/knowledge/{doc_id}/delete">'
            '<button type="submit" class="danger">删除</button></form></td>'
            "</tr>"
        )
    table = (
        "<table><thead><tr><th>标题</th><th>语料</th><th>权限</th><th>字数</th>"
        "<th>更新时间</th><th>操作</th></tr></thead>"
        f"<tbody>{''.join(body_rows)}</tbody></table>"
    )
    return _page(
        "知识库",
        f"""<h1>{escape(str(principal.school['name']))} · 知识库</h1>
<p class="sub">公共库面向所有学校，校本库只服务本校；权限标签会参与检索时的可见性判断。</p>
{message}
<h2>资料列表（{len(documents)}）</h2>
<div class="row" style="margin-bottom:10px">
<form method="post" action="/admin/knowledge/reindex">
<button type="submit">重建索引</button></form>
<span class="muted">更换 embedding 模式后必须重建索引，旧向量不参与检索。</span>
</div>
{table}
<h2>暂存资料（待转正）（{len(staging)}）</h2>\n{staging_table}\n<h2>待审投稿（{len(submissions)}）</h2>
{submissions_table}
<h2>受控库授权（{len(grants)}）</h2>
{grants_table}
{grant_form}
<h2>新建资料</h2>
<div class="card">
<form method="post" action="/admin/knowledge" class="block stack">
<label>语料
<select name="corpus">
<option value="school">校本库</option>
<option value="public">公共库</option>
<option value="controlled">受控库（需按人授权）</option>
</select>
</label>
<label>标题<input name="title" required maxlength="200"></label>
<label>正文<textarea name="body" rows="8" required></textarea></label>
<label>来源<input name="source" maxlength="200" placeholder="如：教研组共享、区教研室"></label>
<label>权限
<select name="permission">
<option value="">按语料默认</option>
<option value="public">公开</option>
<option value="school">校内</option>
<option value="restricted">受限</option>
</select>
</label>
<button type="submit">保存并建立索引</button>
</form></div>""",
        principal=principal,
    )


def _events_page(
    principal: Principal,
    rows: list[dict],
    *,
    error: str = "",
) -> str:
    message = f'<p class="err">{escape(error)}</p>' if error else ""
    body_rows: list[str] = []
    for row in rows:
        kind = str(row.get("kind", ""))
        body_text = str(row.get("body", ""))
        excerpt = body_text[:200] + ("…" if len(body_text) > 200 else "")
        body_rows.append(
            "<tr>"
            f"<td class=\"muted\">{escape(str(row.get('created_at', '')))}</td>"
            f"<td>{escape(_KIND_LABELS.get(kind, kind))}</td>"
            f"<td class=\"wrap\">{escape(str(row.get('title', '')))}</td>"
            f"<td class=\"wrap\">{escape(excerpt)}</td>"
            f"<td class=\"muted\">{escape(str(row.get('expires_at') or ''))}</td>"
            "</tr>"
        )
    table = (
        "<table><thead><tr><th>时间</th><th>类型</th><th>标题</th><th>正文</th>"
        "<th>过期时间</th></tr></thead>"
        f"<tbody>{''.join(body_rows)}</tbody></table>"
    )
    kind_options = "".join(
        f'<option value="{escape(key)}">{escape(label)}</option>'
        for key, label in _KIND_LABELS.items()
    )
    return _page(
        "事件",
        f"""<h1>{escape(str(principal.school['name']))} · 事件</h1>
<p class="sub">中心只排队不推送：教师下次打开工作台时才能看到，界面不承诺实时到达。</p>
{message}
<h2>推送事件</h2>
<div class="card">
<form method="post" action="/admin/events" class="block stack">
<label>类型<select name="kind">{kind_options}</select></label>
<label>标题<input name="title" required maxlength="200"></label>
<label>正文<textarea name="body" rows="5" maxlength="4000"></textarea></label>
<button type="submit">推送</button>
</form></div>
<h2>最近事件（{len(rows)}）</h2>{table}""",
        principal=principal,
    )


def _audit_page(
    principal: Principal, rows: list[dict], *, action: str, db: Database
) -> str:
    teachers = {item["id"]: item for item in _teachers(db, principal)}
    body_rows: list[str] = []
    for row in rows:
        teacher_id = str(row.get("teacher_id") or "")
        teacher = teachers.get(teacher_id)
        teacher_label = (
            f"{teacher['name']}（{teacher['account']}）" if teacher is not None else "—"
        )
        detail = str(row.get("detail") or "")
        body_rows.append(
            "<tr>"
            f"<td class=\"muted\">{escape(str(row.get('created_at', '')))}</td>"
            f"<td>{escape(str(row.get('action', '')))}</td>"
            f"<td>{escape(str(row.get('subject') or '—'))}</td>"
            f"<td>{escape(teacher_label)}</td>"
            f"<td class=\"muted wrap\">{escape(detail[:200])}</td>"
            "</tr>"
        )
    table = (
        "<table><thead><tr><th>时间</th><th>动作</th><th>对象</th><th>教师</th>"
        "<th>详情</th></tr></thead>"
        f"<tbody>{''.join(body_rows)}</tbody></table>"
    )
    clear_link = '<a href="/admin/audit">清除筛选</a>' if action else ""
    return _page(
        "审计",
        f"""<h1>{escape(str(principal.school['name']))} · 审计</h1>
<p class="sub">最近 {len(rows)} 条；审计保留动作与对象，不保存知识库正文与模型提示词。</p>
<div class="card row">
<form method="get" action="/admin/audit" class="row">
<input name="action" value="{escape(action)}" placeholder="按动作过滤，如 account.created" maxlength="120">
<button type="submit">筛选</button>
</form>
{clear_link}
</div>
<h2 style="margin-top:18px">记录</h2>
{table}""",
        principal=principal,
    )


def _capabilities_page(principal: Principal, items: list[dict], *, error: str = "") -> str:
    message = f'<p class="err">{escape(error)}</p>' if error else ""
    body_rows: list[str] = []
    for item in items:
        key = escape(str(item["key"]))
        enabled = bool(item["enabled"])
        required = bool(item["required"])
        if required:
            action = '<span class="muted">基础能力，不可关闭</span>'
        else:
            target = "0" if enabled else "1"
            label = "关闭" if enabled else "开启"
            action = (
                f'<form method="post" action="/admin/capabilities/{key}">'
                f'<input type="hidden" name="enabled" value="{target}">'
                f'<button type="submit">{label}</button></form>'
            )
        tools = "、".join(str(tool) for tool in item.get("tools", [])) or "—"
        body_rows.append(
            "<tr>"
            f"<td>{escape(str(item['name']))}<div class=\"muted\">{key}</div></td>"
            f"<td>{escape(str(item.get('description') or '—'))}</td>"
            f"<td class=\"muted wrap\">{escape(tools[:160])}</td>"
            f"<td>{'基础' if required else '可选'}</td>"
            f"<td>{'已开启' if enabled else '已关闭'}</td>"
            f'<td class="actions">{action}</td>'
            "</tr>"
        )
    table = (
        "<table><thead><tr><th>能力包</th><th>说明</th><th>工具集</th>"
        "<th>类型</th><th>状态</th><th>操作</th></tr></thead>"
        f"<tbody>{''.join(body_rows)}</tbody></table>"
    )
    return _page(
        "能力包",
        f"""<h1>{escape(str(principal.school['name']))} · 能力包</h1>
<p class="sub">基础能力（账号、班级、备课、作业、知识库）由产品固定，学校也不能关闭；
其余能力包按本校实际工作开关，教师端下次同步生效，断网时按上次缓存执行。</p>
{message}
{table}""",
        principal=principal,
    )
