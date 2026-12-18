"""校内中心管理控制台：登录、权限、账号、知识库、事件、审计与同源校验。

控制台的会话走 cookie，业务接口走 Bearer；本文件里管理员 fixture 的 headers 用于
``/api/kb/*`` 等接口，控制台页面则通过 ``/admin/login`` 取得 cookie。
"""

from __future__ import annotations

ORIGIN = {"Origin": "http://testserver"}
ADMIN_ACCOUNT = "admin01"
ADMIN_PASSWORD = "edu-admin-2026"
TEACHER_PASSWORD = "edu-teacher-2026"
DEMO_TEACHER_PASSWORD = "123456"


def _login_console(client, account: str = ADMIN_ACCOUNT, password: str = ADMIN_PASSWORD):
    return client.post(
        "/admin/login",
        data={"account": account, "password": password},
        headers=ORIGIN,
        follow_redirects=False,
    )


def test_anonymous_is_redirected_to_login(client):
    for path in ("/admin", "/admin/accounts", "/admin/knowledge", "/admin/events", "/admin/audit"):
        response = client.get(path, follow_redirects=False)
        assert response.status_code == 302, path
        assert response.headers["location"] == "/admin/login", path


def test_admin_login_success_and_wrong_password(client):
    wrong = _login_console(client, password="wrong-pass")
    assert wrong.status_code == 200
    assert "账号或口令不正确" in wrong.text
    assert "wrong-pass" not in wrong.text

    success = _login_console(client)
    assert success.status_code == 303
    assert success.headers["location"] == "/admin"

    page = client.get("/admin")
    assert page.status_code == 200
    assert "测试学校" in page.text
    assert "test-school" in page.text
    assert "hashing-v1" in page.text
    assert "字面匹配，未接语义模型" in page.text
    assert "未配置" in page.text


def test_teacher_is_redirected_from_console(client, teacher):
    # teacher fixture 已经通过接口登录并写入 cookie；非管理员不能进入控制台。
    response = client.get("/admin", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == "/admin/login"

    logged_in = _login_console(client, "teacher01", DEMO_TEACHER_PASSWORD)
    assert logged_in.status_code == 303
    assert client.get("/admin", follow_redirects=False).status_code == 302


def test_create_teacher_appears_in_list(client, admin):
    _login_console(client)

    weak = client.post(
        "/admin/accounts",
        data={"account": "shortpass", "name": "口令太短", "password": "short", "role": "teacher"},
        headers=ORIGIN,
        follow_redirects=False,
    )
    assert weak.status_code == 400
    assert "口令至少 12 位" in weak.text

    created = client.post(
        "/admin/accounts",
        data={
            "account": "newteacher01",
            "name": "新来的老师",
            "password": TEACHER_PASSWORD,
            "role": "teacher",
        },
        headers=ORIGIN,
        follow_redirects=False,
    )
    assert created.status_code == 303

    page = client.get("/admin/accounts")
    assert page.status_code == 200
    assert "newteacher01" in page.text
    assert "新来的老师" in page.text


def test_csv_import_creates_accounts_and_skips_duplicates(client, admin):
    _login_console(client)
    csv_text = (
        "account,name,role\n"
        "csvteacher01,导入教师,teacher\n"
        "csvteacher01,重复行,school_admin\n"
        "admin01,已存在管理员,school_admin\n"
    )
    response = client.post(
        "/admin/accounts/import",
        data={"csv": csv_text},
        headers=ORIGIN,
        follow_redirects=False,
    )
    assert response.status_code == 200
    assert "csvteacher01" in response.text
    assert "导入教师" in response.text
    assert "仅显示一次" in response.text
    assert "账号已存在" in response.text

    rows = client.app.state.db.query(
        "SELECT account FROM teachers WHERE account = ?", ("csvteacher01",)
    )
    assert len(rows) == 1


def test_knowledge_document_appears_and_is_retrievable(client, admin):
    _login_console(client)
    title = "光合作用校本讲义"
    body = "光合作用是植物把光能转化为化学能的过程，是校本课程的核心概念。"
    created = client.post(
        "/admin/knowledge",
        data={
            "corpus": "school",
            "title": title,
            "body": body,
            "source": "教研组共享",
            "permission": "",
        },
        headers=ORIGIN,
        follow_redirects=False,
    )
    assert created.status_code == 303

    page = client.get("/admin/knowledge")
    assert page.status_code == 200
    assert title in page.text
    assert "校本库" in page.text

    hits = client.post(
        "/api/kb/retrieve",
        json={"query": "光合作用", "corpora": ["school"]},
        headers=admin["headers"],
    )
    assert hits.status_code == 200, hits.text
    assert any(item["title"] == title for item in hits.json()["items"])


def test_pushed_event_appears_in_console(client, admin):
    _login_console(client)
    response = client.post(
        "/admin/events",
        data={
            "kind": "notice",
            "title": "明天下午教研活动",
            "body": "请全体数学老师参加。",
        },
        headers=ORIGIN,
        follow_redirects=False,
    )
    assert response.status_code == 303

    page = client.get("/admin/events")
    assert page.status_code == 200
    assert "明天下午教研活动" in page.text
    assert "通知" in page.text
    assert "请全体数学老师参加" in page.text


def test_audit_lists_account_created_and_filters(client, admin):
    _login_console(client)
    created = client.post(
        "/admin/accounts",
        data={
            "account": "auditteacher",
            "name": "审计教师",
            "password": TEACHER_PASSWORD,
            "role": "teacher",
        },
        headers=ORIGIN,
        follow_redirects=False,
    )
    assert created.status_code == 303

    page = client.get("/admin/audit")
    assert page.status_code == 200
    assert "account.created" in page.text
    assert "auditteacher" in page.text

    filtered = client.get("/admin/audit?action=account.created")
    assert filtered.status_code == 200
    assert "account.created" in filtered.text
    assert "auditteacher" in filtered.text

    other = client.get("/admin/audit?action=kb.retrieve")
    assert other.status_code == 200
    assert "auditteacher" not in other.text


def test_post_without_origin_or_referer_is_rejected(client, admin):
    _login_console(client)

    missing = client.post(
        "/admin/events",
        data={"kind": "notice", "title": "无来源"},
        follow_redirects=False,
    )
    assert missing.status_code == 400
    assert "跨站请求已被拒绝" in missing.text

    cross = client.post(
        "/admin/events",
        data={"kind": "notice", "title": "跨站"},
        headers={"Origin": "http://evil.example"},
        follow_redirects=False,
    )
    assert cross.status_code == 400

    login_missing = client.post(
        "/admin/login",
        data={"account": ADMIN_ACCOUNT, "password": ADMIN_PASSWORD},
        follow_redirects=False,
    )
    assert login_missing.status_code == 400

    referer_ok = client.post(
        "/admin/events",
        data={"kind": "notice", "title": "同源 Referer"},
        headers={"Referer": "http://testserver/admin/events"},
        follow_redirects=False,
    )
    assert referer_ok.status_code == 303


def test_account_actions_and_logout(client, admin):
    _login_console(client)
    created = client.post(
        "/admin/accounts",
        data={
            "account": "lifeteacher",
            "name": "生命周期教师",
            "password": TEACHER_PASSWORD,
            "role": "teacher",
        },
        headers=ORIGIN,
        follow_redirects=False,
    )
    assert created.status_code == 303

    db = client.app.state.db
    teacher_id = str(
        db.query_one("SELECT id FROM teachers WHERE account = ?", ("lifeteacher",))["id"]
    )

    promoted = client.post(
        f"/admin/accounts/{teacher_id}/role",
        data={"role": "school_admin"},
        headers=ORIGIN,
        follow_redirects=False,
    )
    assert promoted.status_code == 303
    assert db.query_one("SELECT role FROM teachers WHERE id = ?", (teacher_id,))["role"] == "school_admin"

    reset = client.post(
        f"/admin/accounts/{teacher_id}/password",
        data={"password": "new-pass-2026"},
        headers=ORIGIN,
        follow_redirects=False,
    )
    assert reset.status_code == 303
    assert (
        client.post(
            "/api/auth/login",
            json={"account": "lifeteacher", "password": "new-pass-2026", "client": "test"},
        ).status_code
        == 200
    )
    # 上面的接口登录会覆盖 cookie，重新以管理员身份进入控制台。
    assert _login_console(client).status_code == 303

    disabled = client.post(
        f"/admin/accounts/{teacher_id}/status",
        data={"status": "disabled"},
        headers=ORIGIN,
        follow_redirects=False,
    )
    assert disabled.status_code == 303
    assert db.query_one("SELECT status FROM teachers WHERE id = ?", (teacher_id,))["status"] == "disabled"
    assert (
        client.post(
            "/api/auth/login",
            json={"account": "lifeteacher", "password": "new-pass-2026", "client": "test"},
        ).status_code
        == 401
    )

    enabled = client.post(
        f"/admin/accounts/{teacher_id}/status",
        data={"status": "active"},
        headers=ORIGIN,
        follow_redirects=False,
    )
    assert enabled.status_code == 303

    logged_out = client.post("/admin/logout", headers=ORIGIN, follow_redirects=False)
    assert logged_out.status_code == 303
    assert logged_out.headers["location"] == "/admin/login"
    assert client.get("/admin", follow_redirects=False).status_code == 302


def test_html_is_escaped(client, admin):
    _login_console(client)
    payload = "<script>alert(1)</script>"
    response = client.post(
        "/admin/events",
        data={"kind": "notice", "title": "转义检查", "body": payload},
        headers=ORIGIN,
        follow_redirects=False,
    )
    assert response.status_code == 303

    page = client.get("/admin/events").text
    assert payload not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page


def test_capabilities_page_lists_packs_and_toggles_optional(client):
    _login_console(client)
    page = client.get("/admin/capabilities")
    assert page.status_code == 200
    assert "备课" in page.text
    assert "基础能力，不可关闭" in page.text

    toggled = client.post(
        "/admin/capabilities/class_edu",
        data={"enabled": "0"},
        headers=ORIGIN,
        follow_redirects=False,
    )
    assert toggled.status_code == 303
    assert toggled.headers["location"] == "/admin/capabilities"

    items = client.get("/api/capabilities", headers=_admin_headers(client)).json()["items"]
    pack = next(item for item in items if item["key"] == "class_edu")
    assert pack["enabled"] is False


def test_required_pack_cannot_be_disabled_from_console(client):
    _login_console(client)
    response = client.post(
        "/admin/capabilities/lesson",
        data={"enabled": "0"},
        headers=ORIGIN,
        follow_redirects=False,
    )
    assert response.status_code == 409
    assert "不能关闭" in response.text


def _admin_headers(client) -> dict:
    from tests.conftest import ADMIN_ACCOUNT, ADMIN_PASSWORD, _login

    return _login(client, ADMIN_ACCOUNT, ADMIN_PASSWORD)["headers"]


def test_controlled_grant_from_console(client, teacher):
    _login_console(client)
    created = client.post(
        "/admin/knowledge",
        data={"corpus": "controlled", "title": "内部试卷", "body": "受控内容：内部试卷全文。", "source": "", "permission": ""},
        headers=ORIGIN,
        follow_redirects=False,
    )
    assert created.status_code == 303
    page = client.get("/admin/knowledge")
    assert "受控库授权" in page.text

    items = client.get("/api/kb/documents", params={"corpus": "controlled"}, headers=_admin_headers(client)).json()["items"]
    document_id = next(item["id"] for item in items if item["title"] == "内部试卷")
    grant = client.post(
        "/admin/knowledge/grants",
        data={"document_id": document_id, "teacher_id": teacher["teacher"]["id"], "ttl_hours": "24"},
        headers=ORIGIN,
        follow_redirects=False,
    )
    assert grant.status_code == 303

    visible = client.post("/api/kb/retrieve", json={"query": "内部试卷", "purpose": "browse"}, headers=teacher["headers"]).json()
    assert any(item["document_id"] == document_id for item in visible["items"])


def test_console_reviews_teacher_submission(client, admin, teacher):
    submitted = client.post(
        "/api/kb/submissions",
        json={"corpus": "school", "title": "投稿：勾股定理素材", "body": "方格纸拼图导入。"},
        headers=teacher["headers"],
    )
    assert submitted.status_code == 200, submitted.text
    submission_id = submitted.json()["id"]

    _login_console(client)
    page = client.get("/admin/knowledge")
    assert "待审投稿" in page.text
    assert "投稿：勾股定理素材" in page.text

    approved = client.post(
        f"/admin/knowledge/submissions/{submission_id}/approve",
        data={"note": "可用"},
        headers=ORIGIN,
        follow_redirects=False,
    )
    assert approved.status_code == 303

    items = client.get("/api/kb/documents", params={"corpus": "school"}, headers=_admin_headers(client)).json()["items"]
    assert any(item["title"] == "投稿：勾股定理素材" for item in items)
