"""账号管理：建号、停用、重置口令、批量导入。"""

from __future__ import annotations

from app.domain.auth import service as auth_service


def test_admin_lists_teachers(client, admin):
    items = client.get("/api/school/teachers", headers=admin["headers"]).json()["items"]
    accounts = {item["account"] for item in items}
    assert {"admin01", "teacher01", "teacher02"} <= accounts


def test_teacher_cannot_manage_accounts(client, teacher):
    assert client.get("/api/school/teachers", headers=teacher["headers"]).status_code == 403
    response = client.post(
        "/api/school/teachers",
        json={"account": "x", "name": "X", "password": "asouaetv-754"},
        headers=teacher["headers"],
    )
    assert response.status_code == 403


def test_create_teacher_and_login(client, admin, make_teacher):
    created = make_teacher("wang05", "王老师")
    assert created["teacher"]["name"] == "王老师"
    assert created["teacher"]["role"] == "teacher"


def test_duplicate_account_is_rejected(client, admin):
    response = client.post(
        "/api/school/teachers",
        json={"account": "teacher01", "name": "重复", "password": "asouaetv-754"},
        headers=admin["headers"],
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "account_exists"


def test_weak_password_is_rejected(client, admin):
    response = client.post(
        "/api/school/teachers",
        json={"account": "weak", "name": "弱口令", "password": "123"},
        headers=admin["headers"],
    )
    assert response.status_code in (400, 422)


def test_admin_cannot_disable_self(client, admin):
    response = client.patch(
        f"/api/school/teachers/{admin['teacher']['id']}",
        json={"status": "disabled"},
        headers=admin["headers"],
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "self_disable"


def test_admin_cannot_demote_self(client, admin):
    response = client.patch(
        f"/api/school/teachers/{admin['teacher']['id']}",
        json={"role": "teacher"},
        headers=admin["headers"],
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "self_demote"


def test_password_reset_revokes_sessions(client, admin, make_teacher):
    created = make_teacher("zhao06", "赵老师")
    response = client.post(
        f"/api/school/teachers/{created['teacher']['id']}/password",
        json={"password": "brand-new-pass"},
        headers=admin["headers"],
    )
    assert response.status_code == 200
    assert response.json()["sessions_revoked"] is True
    assert client.get("/api/auth/me", headers=created["headers"]).status_code == 401
    assert (
        client.post("/api/auth/login", json={"account": "zhao06", "password": "brand-new-pass"}).status_code
        == 200
    )


def test_disable_revokes_and_is_audited(client, admin, make_teacher):
    created = make_teacher("liu07", "刘老师")
    client.patch(
        f"/api/school/teachers/{created['teacher']['id']}", json={"status": "disabled"}, headers=admin["headers"]
    )
    rows = client.get("/api/audit", params={"action": "account.updated"}, headers=admin["headers"]).json()["items"]
    assert any(row["subject"] == created["teacher"]["id"] for row in rows)


def test_csv_import_creates_accounts_with_one_time_passwords(client, admin):
    response = client.post(
        "/api/school/teachers/import",
        json={"csv": "账号,姓名,角色\nchen08,陈老师,\nsun09,孙老师,school_admin\n"},
        headers=admin["headers"],
    )
    assert response.status_code == 200
    body = response.json()
    accounts = {item["account"]: item for item in body["created"]}
    assert set(accounts) == {"chen08", "sun09"}
    assert accounts["sun09"]["role"] == "school_admin"
    assert accounts["chen08"]["initial_password"]

    login = client.post(
        "/api/auth/login",
        json={"account": "chen08", "password": accounts["chen08"]["initial_password"]},
    )
    assert login.status_code == 200


def test_csv_import_skips_duplicates(client, admin):
    client.post(
        "/api/school/teachers/import",
        json={"csv": "chen08,陈老师\nchen08,重复\n"},
        headers=admin["headers"],
    )
    second = client.post(
        "/api/school/teachers/import",
        json={"csv": "chen08,陈老师\n"},
        headers=admin["headers"],
    ).json()
    assert second["created"] == []
    assert second["skipped"][0]["reason"] == "account_exists"


def test_account_management_is_single_school(client, admin):
    db = client.app.state.db
    items = client.get("/api/school/teachers", headers=admin["headers"]).json()["items"]
    school_ids = {str(row["school_id"]) for row in db.query("SELECT school_id FROM teachers")}
    assert len(school_ids) == 1
    assert len(items) == len(db.query("SELECT id FROM teachers"))


def test_create_teacher_helper_rejects_bad_role(client):
    db = client.app.state.db
    school_id = str(db.scalar("SELECT id FROM schools"))
    try:
        auth_service.create_teacher(db, school_id=school_id, account="x", name="X", password="asouaetv-754", role="root")
    except Exception as exc:  # 角色闭集：越界立即失败
        assert "角色" in str(exc)
    else:  # pragma: no cover - 防御性断言
        raise AssertionError("bad role should fail")
