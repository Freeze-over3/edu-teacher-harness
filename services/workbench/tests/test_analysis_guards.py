"""学情：目标分不被假值吃掉；快照同时写班级与学生；时区按配置算。"""

from __future__ import annotations

import inspect
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.domain.teaching import six_dimension


def _class(client, name: str = "五（2）班") -> str:
    response = client.post("/api/org/classes", json={"name": name, "grade": "五年级", "student_count": 2})
    assert response.status_code == 200, response.text
    return response.json()["id"]


def _student(client, class_id: str, name: str = "李小明") -> str:
    response = client.post("/api/class-edu/students", json={"class_id": class_id, "name": name})
    assert response.status_code == 200, response.text
    return response.json()["id"]


def test_target_score_zero_is_kept_and_bad_number_is_400(client):
    class_id = _class(client)

    zero = client.post(f"/api/analysis/classes/{class_id}/target", json={"target_score": 0})
    assert zero.status_code == 200, zero.text
    assert zero.json()["target_score"] == 0.0

    missing = client.post(f"/api/analysis/classes/{class_id}/target", json={})
    assert missing.status_code == 200, missing.text
    assert missing.json()["target_score"] == 85.0

    bad = client.post(f"/api/analysis/classes/{class_id}/target", json={"target_score": "不是数字"})
    assert bad.status_code == 400
    assert bad.json()["error"]["code"] == "bad_number"


def test_snapshot_writes_student_level_rows(client):
    class_id = _class(client)
    student_id = _student(client, class_id)

    response = client.post("/api/analysis/snapshots", json={"class_id": class_id})
    assert response.status_code == 200, response.text
    rows = client.app.state.db.query(
        "SELECT student_id FROM analysis_snapshots WHERE class_id = ?", (class_id,)
    )
    assert {str(row["student_id"]) for row in rows} == {"", student_id}


def test_six_dimension_uses_configured_timezone():
    assert "date.today()" not in inspect.getsource(six_dimension)
    today = six_dimension._local_today("Asia/Shanghai")
    assert today == datetime.now(ZoneInfo("Asia/Shanghai")).date()
    stamp = (today - timedelta(days=3)).isoformat() + "T00:00:00+08:00"
    assert six_dimension._days(stamp, "Asia/Shanghai") == 3.0
