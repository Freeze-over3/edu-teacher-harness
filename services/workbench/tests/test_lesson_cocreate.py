"""备课共创：看板状态、先问后稿、定稿、体检与文件生成。"""

from __future__ import annotations


def _create(client):
    response = client.post("/api/lesson-cocreate", json={
        "topic": "背影",
        "grade": "八年级",
        "subject": "语文",
        "duration_min": 45,
        "course_type": "叙事类现代文",
        "layer": 1,
    })
    assert response.status_code == 200, response.text
    return response.json()


def test_create_has_presets_and_first_questions(client):
    state = _create(client)
    assert state["status"] == "drafting"
    assert len(state["presets"]) == 17
    first = next(section for section in state["sections"] if section["id"] == 3)
    assert first["status"] == "asking"
    assert first["questions"]


def test_question_answer_draft_confirm_and_advance(client):
    state = _create(client)
    section = next(item for item in state["sections"] if item["id"] == 3)
    question = section["questions"][0]
    answered = client.post("/api/lesson-cocreate/" + state["id"] + "/answers", json={
        "question_id": question["id"],
        "answer": "承接前课的字词梳理，承担第一次方法迁移。",
        "expected_revision": state["revision"],
    })
    assert answered.status_code == 200, answered.text
    state = answered.json()
    drafted = client.post("/api/lesson-cocreate/" + state["id"] + "/sections/3/draft", json={"expected_revision": state["revision"]})
    assert drafted.status_code == 200, drafted.text
    state = drafted.json()
    section = next(item for item in state["sections"] if item["id"] == 3)
    assert section["draft"]["blocks"]
    confirmed = client.post("/api/lesson-cocreate/" + state["id"] + "/sections/3/confirm", json={
        "rationale": "先让学生看见教材位置，再进入目标。",
        "expected_revision": state["revision"],
    })
    assert confirmed.status_code == 200, confirmed.text
    state = confirmed.json()
    advanced = client.post("/api/lesson-cocreate/" + state["id"] + "/advance", json={"expected_revision": state["revision"]})
    assert advanced.status_code == 200, advanced.text
    assert advanced.json()["meta"]["current_section"] == 4


def test_generation_requires_reflection_only_for_archive(client):
    state = _create(client)
    archived = client.post("/api/lesson-cocreate/" + state["id"] + "/archive", json={"expected_revision": state["revision"]})
    assert archived.status_code == 400
    generated = client.post("/api/lesson-cocreate/" + state["id"] + "/generate", json={"override": True, "override_reason": "P0 验收草稿"})
    assert generated.status_code == 200, generated.text
    output = generated.json()
    assert output["output"]["filename"].endswith(".docx")
    download = client.get("/api/lesson-cocreate/" + state["id"] + "/file")
    assert download.status_code == 200
    assert download.content[:2] == b"PK"


def test_template_upload_and_lesson_uses_it(client):
    import base64
    uploaded = client.post("/api/lesson-cocreate/templates", json={"filename": "school.md", "content_base64": base64.b64encode(b"# Basic\n# Objectives\n# Process").decode()})
    assert uploaded.status_code == 200, uploaded.text
    template = uploaded.json()
    assert template["kind"] == "md"
    state = client.post("/api/lesson-cocreate", json={"topic": "模板课", "template_id": template["id"]}).json()
    assert state["meta"]["template_id"] == template["id"]
    generated = client.post("/api/lesson-cocreate/" + state["id"] + "/generate", json={"override": True, "override_reason": "模板测试"})
    assert generated.status_code == 200, generated.text
