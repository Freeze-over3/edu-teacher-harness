"""通用题库是独立的只读附件。测试不下载真实数据包。"""
from contextlib import closing
import hashlib
from io import BytesIO
import json
import sqlite3

from PIL import Image
import pytest

from app.core.errors import BadRequest
from app.domain.teaching import homework_figures, homework_general as bank

URL = "/api/homework/exam-bank"


@pytest.fixture
def sample(tmp_path, monkeypatch):
    path = tmp_path / "通用题库.sqlite"
    monkeypatch.setattr(bank, "PATH", path)
    image = BytesIO()
    Image.new("RGB", (8, 8), "blue").save(image, "PNG")
    png = image.getvalue()
    key = hashlib.sha256(png).hexdigest()
    q = dict(type="填空题", stem="图中有几条线段？", answer="3", pool="general",
             tags="读图 图题", figure_id=key, difficulty="easy", explanation="逐条计数。")
    with closing(sqlite3.connect(path)) as conn, conn:
        conn.execute("CREATE TABLE figures(id TEXT PRIMARY KEY,png BLOB)")
        conn.execute("INSERT INTO figures VALUES(?,?)", (key, png))
        conn.execute("CREATE TABLE questions(subject,grade,stem,answer,question,source)")
        for subject, grade in [("数学", "二年级"), ("数学", "八年级"), ("英语", "八年级")]:
            stem = grade + q["stem"]
            conn.execute("INSERT INTO questions VALUES(?,?,?,?,?,?)",
                         (subject, grade, stem, q["answer"], json.dumps({**q, "stem":stem}, ensure_ascii=False), "题源"))
    return q, png


@pytest.mark.parametrize("label", ["初二", "初中二年级", "初中2年级", "8年级"])
def test_grade_label(label):
    assert bank.grade_label(label) == "八年级"


@pytest.mark.parametrize("label", ["高1", "高中二年级", "十一年级"])
def test_out_of_range(label):
    with pytest.raises(BadRequest):
        bank.grade_label(label)


def test_general_filters_and_draw(client, sample):
    params = dict(pool="general", subject="数学", grade="初中二年级", keyword="读图 图题")
    page = client.get(URL + "/browse", params=params).json()
    assert page["total"] == 1 and page["items"][0]["stem"].startswith("八年级")
    assert "source" not in page["items"][0]
    assert client.get(URL + "/browse", params={**params, "pool":"private"}).json()["total"] == 0
    assert next(bank.candidates("外语", "初二"))["subject"] == "外语"


def test_draw_whole_figure_tag(client, sample):
    params = dict(pool="general", subject="数学", grade="八年级", keyword="读图 图题")
    for fields in ({"count":1, "question_type":"fill", "target_type":"填空题"}, {"counts":{"fill":1}}):
        result = client.post(URL + "/draw", json={**params, **fields})
        assert result.is_success, result.text
        question, = result.json()["questions"]
        assert question["figure_id"] == sample[0]["figure_id"]
        assert "source" not in question


def test_keep_only_saved_figure(client, sample):
    q, png = sample
    key = q["figure_id"]
    assert client.get("/api/homework/figures/" + key).content == png
    db = client.app.state.db
    assert db.scalar("SELECT COUNT(*) FROM homework_question_figures") == 0
    result = client.post("/api/homework/bank", json=dict(
        pool="private", subject="数学", grade="八年级", questions=[q]))
    assert result.is_success, result.text
    bank.PATH.unlink()
    assert homework_figures.published_png(db, key) == png


def test_absent_or_unreadable_general_bank(client, tmp_path, monkeypatch):
    path = tmp_path / "通用题库.sqlite"
    monkeypatch.setattr(bank, "PATH", path)
    for corrupt in (False, True):
        if corrupt:
            path.write_bytes(b"not a valid database")
        response = client.get(URL + "/browse", params={"pool":"general"})
        assert response.status_code == 400 and "通用题库" in response.text
        assert bank.figure("a" * 64) is None
        assert client.get(URL + "/browse", params={"pool":"private"}).is_success
