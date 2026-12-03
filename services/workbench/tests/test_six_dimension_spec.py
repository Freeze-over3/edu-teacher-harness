from test_six_dimension import _class


def test_d4_uses_spec_weights_not_average(client):
    class_id, _ = _class(client)
    client.post("/api/analysis/behaviors", json={"class_id": class_id, "rows": [{
        "day": "2026-11-01", "effective_minutes": 60, "planned_minutes": 80,
        "corrections_done": 4, "corrections_total": 5, "second_correct_rate": 0.8,
        "tasks_done": 3, "tasks_planned": 4, "reviews": 6,
    }]})
    report = client.get(f"/api/analysis/classes/{class_id}/six-dimension").json()
    d4 = next(item for item in report["dimensions"] if item["key"] == "D4")
    assert d4["value"] == 80.2


def test_d5_uses_behavior_facts_not_scale(client):
    class_id, _ = _class(client)
    # 行为数据（D5 事实维度的来源）
    client.post("/api/analysis/behaviors", json={"class_id": class_id, "rows": [{
        "day": "2026-11-01", "effective_minutes": 60, "planned_minutes": 80,
        "corrections_done": 4, "corrections_total": 5, "second_correct_rate": 0.8,
        "tasks_done": 3, "tasks_planned": 4, "reviews": 6,
    }]})
    # 量表数据（仅作 detail 教师参考，不参与 D5 value）
    client.post("/api/analysis/surveys", json={"class_id": class_id, "rows": [
        {"scale": "efficacy", "item_scores": [4, 4], "alpha": 0.8, "taken_at": "2026-11-01"},
        {"scale": "attribution", "item_scores": [3, 3], "alpha": 0.8, "taken_at": "2026-11-01"},
        {"scale": "mindset", "item_scores": [5, 5], "alpha": 0.8, "taken_at": "2026-11-01"},
        {"scale": "anxiety", "item_scores": [2, 2], "alpha": 0.8, "taken_at": "2026-11-01"},
    ]})
    report = client.get(f"/api/analysis/classes/{class_id}/six-dimension").json()
    d5 = next(item for item in report["dimensions"] if item["key"] == "D5")
    # 有完整标准化量表（α≥0.7）时可用 D5 量表分，同时保留行为事实明细
    assert d5["value"] == 72.5
    assert d5["detail"]["behavior_facts"]["E"] is not None
    assert d5["detail"]["survey_reference"]["efficacy"] is not None
    assert "量表" in d5["note"] or "行为事实" in d5["note"]


def test_d6_risk_level_from_snapshots(client):
    class_id, _ = _class(client)
    db = client.app.state.db
    for index, (d1, stamp) in enumerate([
        (70, "2026-11-04T00:00:00+00:00"),
        (80, "2026-11-03T00:00:00+00:00"),
        (90, "2026-11-02T00:00:00+00:00"),
        (90, "2026-11-01T00:00:00+00:00"),
    ]):
        db.execute(
            "INSERT INTO analysis_snapshots (id, class_id, period, d1, d2, d3, d4, d5, d6, conf, detail, computed_at) "
            "VALUES (?, ?, ?, ?, 80, 80, 80, 80, 80, 1, '{}', ?)",
            (f"snap-{index}", class_id, f"2026-11-0{4-index}", d1, stamp),
        )
    report = client.get(f"/api/analysis/classes/{class_id}/six-dimension").json()
    d6 = next(item for item in report["dimensions"] if item["key"] == "D6")
    # D6 重构为风险等级：不出 0-100 分，风险放在 detail.risk_level 与 detail.risk
    assert d6["value"] is None
    assert d6["detail"]["risk_level"] == "关注"
    assert any("掉队" in item for item in d6["detail"]["risk"])
