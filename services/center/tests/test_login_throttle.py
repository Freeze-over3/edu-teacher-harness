"""登录节流：连续失败后即使口令正确也拒绝，成功登录后计数清零。"""

from __future__ import annotations


def _attempt(client, account: str, password: str):
    return client.post("/api/auth/login", json={"account": account, "password": password})


def test_locks_account_after_repeated_failures(client):
    for _ in range(5):
        assert _attempt(client, "teacher01", "wrong-pass").status_code == 401

    locked = _attempt(client, "teacher01", "edu-teacher-2026")
    assert locked.status_code == 429
    assert locked.json()["error"]["code"] == "too_many_attempts"


def test_lock_also_applies_to_unknown_accounts(client):
    for _ in range(5):
        assert _attempt(client, "nobody", "x").status_code == 401
    assert _attempt(client, "nobody", "x").status_code == 429


def test_successful_login_clears_failures(client):
    for _ in range(4):
        assert _attempt(client, "teacher01", "wrong-pass").status_code == 401
    assert _attempt(client, "teacher01", "edu-teacher-2026").status_code == 200

    db = client.app.state.db
    assert db.query_one("SELECT * FROM login_attempts WHERE account_key = 'teacher01'") is None

    # 清零后重新计数：再错 4 次不应触发锁定
    for _ in range(4):
        assert _attempt(client, "teacher01", "wrong-pass").status_code == 401
    assert _attempt(client, "teacher01", "wrong-pass").status_code == 401


def test_lock_expires(client):
    for _ in range(5):
        assert _attempt(client, "teacher01", "wrong-pass").status_code == 401
    assert _attempt(client, "teacher01", "edu-teacher-2026").status_code == 429

    db = client.app.state.db
    db.execute(
        "UPDATE login_attempts SET locked_until = '2020-01-01T00:00:00+00:00' WHERE account_key = 'teacher01'"
    )
    assert _attempt(client, "teacher01", "edu-teacher-2026").status_code == 200
