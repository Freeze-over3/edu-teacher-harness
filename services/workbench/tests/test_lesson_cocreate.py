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


def test_advance_without_confirm_keeps_generated_section_editable(client):
    state = _create(client)
    section = next(item for item in state["sections"] if item["id"] == 3)
    question = section["questions"][0]
    state = client.post("/api/lesson-cocreate/" + state["id"] + "/answers", json={
        "question_id": question["id"], "answer": "先看教材位置，再做方法迁移。", "expected_revision": state["revision"],
    }).json()
    state = client.post("/api/lesson-cocreate/" + state["id"] + "/sections/3/draft", json={"expected_revision": state["revision"]}).json()
    advanced = client.post("/api/lesson-cocreate/" + state["id"] + "/advance", json={"expected_revision": state["revision"]})
    assert advanced.status_code == 200, advanced.text
    result = advanced.json()
    assert result["meta"]["current_section"] == 4
    section = next(item for item in result["sections"] if item["id"] == 3)
    assert section["status"] == "reviewing"
    assert section["advanced"] is True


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


def test_default_lesson_plan_uses_bundled_docx_template(client):
    from io import BytesIO
    from docx import Document

    state = _create(client)
    generated = client.post("/api/lesson-cocreate/" + state["id"] + "/generate", json={"override": True, "override_reason": "测试默认模板"})
    assert generated.status_code == 200, generated.text
    content = client.get("/api/lesson-cocreate/" + state["id"] + "/file").content
    document = Document(BytesIO(content))
    assert document.tables, "默认教案应使用表格版式"
    table_text = " ".join(cell.text for row in document.tables[0].rows for cell in row.cells)
    assert "课题" in table_text
    assert "教学环节" in table_text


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


def test_docx_template_preserves_layout_and_fills_tables(client):
    import base64
    import io

    from docx import Document
    from docx.shared import Cm

    template = Document()
    layout = template.sections[0]
    layout.top_margin = Cm(2.2)
    layout.left_margin = Cm(2.5)
    layout.header.paragraphs[0].text = "学校页眉"
    layout.footer.paragraphs[0].text = "学校页脚"
    info = template.add_table(rows=1, cols=4)
    info.style = "Table Grid"
    info.rows[0].cells[0].text = "课题"
    info.rows[0].cells[2].text = "班级"
    process = template.add_table(rows=1, cols=2)
    process.style = "Table Grid"
    process.rows[0].cells[0].text = "教学过程"
    process.rows[0].cells[1].text = "（请填写）"
    buffer = io.BytesIO()
    template.save(buffer)

    uploaded = client.post("/api/lesson-cocreate/templates", json={
        "filename": "学校模板.docx",
        "content_base64": base64.b64encode(buffer.getvalue()).decode(),
    })
    assert uploaded.status_code == 200, uploaded.text
    template_id = uploaded.json()["id"]
    state = client.post("/api/lesson-cocreate", json={"topic": "模板课", "template_id": template_id}).json()
    generated = client.post("/api/lesson-cocreate/" + state["id"] + "/generate", json={
        "override": True, "override_reason": "模板结构测试",
    })
    assert generated.status_code == 200, generated.text
    output = generated.json()["output"]
    assert output["template_used"] is True
    rendered = Document(output["path"])
    assert rendered.sections[0].header.paragraphs[0].text == "学校页眉"
    assert rendered.sections[0].footer.paragraphs[0].text == "学校页脚"
    assert round(rendered.sections[0].top_margin.cm, 1) == 2.2
    assert rendered.tables[0].rows[0].cells[1].text == "模板课"
    assert "（请填写）" not in rendered.tables[1].rows[0].cells[1].text


def test_docx_template_replaces_sample_lesson_content(client):
    import base64
    import io

    from docx import Document

    template = Document()
    template.add_paragraph("《旧课》教学设计")
    template.add_paragraph("旧教材 旧年级 40分钟")
    table = template.add_table(rows=3, cols=2)
    table.style = "Table Grid"
    table.rows[0].cells[0].text = "课题"
    table.rows[0].cells[1].text = "旧课题"
    table.rows[1].cells[0].text = "内容分析"
    table.rows[1].cells[1].text = "旧模板里的内容分析，不应出现在生成结果里。"
    table.rows[2].cells[0].text = "教学过程"
    table.rows[2].cells[1].text = "旧模板里的教学过程，不应出现在生成结果里。"
    buffer = io.BytesIO()
    template.save(buffer)

    uploaded = client.post("/api/lesson-cocreate/templates", json={
        "filename": "旧课模板.docx",
        "content_base64": base64.b64encode(buffer.getvalue()).decode(),
    })
    template_id = uploaded.json()["id"]
    state = client.post("/api/lesson-cocreate", json={"topic": "新课", "template_id": template_id}).json()
    generated = client.post("/api/lesson-cocreate/" + state["id"] + "/generate", json={
        "override": True, "override_reason": "模板内容替换测试",
    })
    assert generated.status_code == 200, generated.text
    rendered = Document(generated.json()["output"]["path"])
    text = "\n".join(paragraph.text for paragraph in rendered.paragraphs)
    table_text = "\n".join(cell.text for table in rendered.tables for row in table.rows for cell in row.cells)
    assert "《新课》教学设计" in text
    assert "旧课" not in text
    assert "旧模板里的" not in table_text
    assert rendered.tables[0].rows[0].cells[1].text.strip() == "新课"


def test_confirm_accepts_optional_rationale(client):
    state = _create(client)
    section = next(item for item in state["sections"] if item["id"] == 3)
    question = section["questions"][0]
    state = client.post("/api/lesson-cocreate/" + state["id"] + "/answers", json={
        "question_id": question["id"],
        "answer": "承接前课的字词梳理。",
        "expected_revision": state["revision"],
    }).json()
    state = client.post("/api/lesson-cocreate/" + state["id"] + "/sections/3/draft", json={"expected_revision": state["revision"]}).json()
    confirmed = client.post("/api/lesson-cocreate/" + state["id"] + "/sections/3/confirm", json={
        "rationale": "",
        "expected_revision": state["revision"],
    })
    assert confirmed.status_code == 200, confirmed.text
    assert next(item for item in confirmed.json()["sections"] if item["id"] == 3)["status"] == "confirmed"


def test_lesson_settings_are_reused_for_new_lessons(client):
    import base64

    uploaded = client.post("/api/lesson-cocreate/templates", json={
        "filename": "默认模板.md",
        "content_base64": base64.b64encode(b"# Basic\n# Objectives").decode(),
    })
    template_id = uploaded.json()["id"]
    saved = client.patch("/api/lesson-cocreate/settings", json={
        "teacher_name": "张老师",
        "school": "明思实验学校",
        "default_template_id": template_id,
        "default_duration_min": 40,
        "default_layer": 1,
        "default_mode": "normal",
        "default_textbook": "统编版",
        "teaching_style_tags": ["少讲多练"],
    })
    assert saved.status_code == 200, saved.text
    profile = client.get("/api/lesson-cocreate/settings").json()
    assert profile["teacher_name"] == "张老师"
    assert profile["default_template_name"] == "默认模板.md"
    state = client.post("/api/lesson-cocreate", json={"topic": "设置复用课"}).json()
    assert state["meta"]["teacher_name"] == "张老师"
    assert state["meta"]["school"] == "明思实验学校"
    assert state["meta"]["template_id"] == template_id
    assert state["meta"]["duration_min"] == 40
    assert state["meta"]["layer"] == 1
    assert state["meta"]["mode"] == "normal"
    assert state["meta"]["textbook"] == "统编版"
    assert state["meta"]["teaching_style_tags"] == ["少讲多练"]


def test_required_sections_cannot_be_skipped(client):
    state = _create(client)
    response = client.post("/api/lesson-cocreate/" + state["id"] + "/sections/4/skip", json={
        "reason": "跳过", "expected_revision": state["revision"],
    })
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "required_section"


def test_archived_workflow_and_format_can_be_reused(client):
    import base64

    uploaded = client.post("/api/lesson-cocreate/templates", json={
        "filename": "复用格式.md",
        "content_base64": base64.b64encode(b"# Basic\n# Process").decode(),
    })
    template_id = uploaded.json()["id"]
    source = client.post("/api/lesson-cocreate", json={"topic": "来源课", "template_id": template_id}).json()
    answers = client.post("/api/lesson-cocreate/" + source["id"] + "/answers", json={
        "question_id": next(item for item in source["sections"] if item["id"] == 3)["questions"][0]["id"],
        "answer": "承接前课。", "expected_revision": source["revision"],
    }).json()
    drafted = client.post("/api/lesson-cocreate/" + source["id"] + "/sections/3/draft", json={"expected_revision": answers["revision"]}).json()
    confirmed = client.post("/api/lesson-cocreate/" + source["id"] + "/sections/3/confirm", json={"rationale": "", "expected_revision": drafted["revision"]}).json()
    skipped = client.post("/api/lesson-cocreate/" + source["id"] + "/sections/5/skip", json={"reason": "来源跳过", "expected_revision": confirmed["revision"]}).json()
    reflected = client.post("/api/lesson-cocreate/" + source["id"] + "/reflection", json={"text": "反思", "expected_revision": skipped["revision"]}).json()
    client.post("/api/lesson-cocreate/" + source["id"] + "/archive", json={"scope": "all", "expected_revision": reflected["revision"]})
    options = client.get("/api/lesson-cocreate/archived-options").json()["items"]
    assert any(item["id"] == source["id"] and item["can_workflow"] for item in options)
    reused = client.post("/api/lesson-cocreate", json={
        "topic": "复用课", "workflow_source_id": source["id"], "format_source_id": source["id"],
    }).json()
    assert reused["meta"]["template_id"] == template_id
    assert next(item for item in reused["sections"] if item["id"] == 5)["status"] == "skipped"
    assert reused["meta"]["current_section"] == 3


def test_custom_section_with_purpose_and_questions(client):
    state = _create(client)
    added = client.post("/api/lesson-cocreate/" + state["id"] + "/custom-sections", json={
        "name": "课堂观察记录", "purpose": "记录学生独立完成任务时的表现",
        "expected_revision": state["revision"],
    })
    assert added.status_code == 200, added.text
    custom = next(item for item in added.json()["sections"] if item.get("custom"))
    assert custom["name"] == "课堂观察记录"
    assert custom["purpose"]
    assert custom["questions"]
    assert custom["status"] in ("asking", "locked")


def test_chat_message_can_be_quoted_with_preset_action(client):
    state = _create(client)
    message_id = next(item["id"] for item in state["chat"] if item.get("type") == "question")
    result = client.post("/api/lesson-cocreate/" + state["id"] + "/chat-actions", json={
        "message_id": message_id, "action": "rephrase_question", "expected_revision": state["revision"],
    })
    assert result.status_code == 200, result.text
    new_text = next(item for item in result.json()["chat"] if item["id"] == message_id)["text"]
    assert new_text != next(item for item in state["chat"] if item["id"] == message_id)["text"]
    assert not any(prefix in new_text for prefix in ("换个说法", "更直白", "请用一句话说明"))


def test_question_can_be_explained_without_rewriting(client):
    state = _create(client)
    question_message = next(item for item in state["chat"] if item.get("type") == "question")
    question_id = next(ref["id"] for ref in question_message["refs"] if ref.get("type") == "question")
    before = next(item for item in state["sections"] if item["id"] == 3)["questions"][0]["text"]
    explained = client.post("/api/lesson-cocreate/" + state["id"] + "/chat-actions", json={
        "message_id": question_message["id"], "action": "explain_question", "expected_revision": state["revision"],
    })
    assert explained.status_code == 200, explained.text
    after = next(item for item in explained.json()["sections"] if item["id"] == 3)["questions"][0]["text"]
    assert after == before
    assert any(item.get("type") == "explanation" for item in explained.json()["chat"])


def test_chat_records_only_questions_and_answers(client):
    state = _create(client)
    question = next(item for item in state["sections"] if item["id"] == 3)["questions"][0]
    state = client.post("/api/lesson-cocreate/" + state["id"] + "/answers", json={
        "question_id": question["id"], "answer": "先承接前课。", "expected_revision": state["revision"],
    }).json()
    state = client.post("/api/lesson-cocreate/" + state["id"] + "/sections/3/draft", json={"expected_revision": state["revision"]}).json()
    types = {item.get("type") for item in state["chat"]}
    assert types <= {"question", "answer", "explanation"}
    assert "answer" in types


def test_template_mapping_can_be_confirmed(client):
    import base64

    uploaded = client.post("/api/lesson-cocreate/templates", json={
        "filename": "自定义标签.md",
        "content_base64": base64.b64encode(b"# Some Label\n# Objective Label").decode(),
    }).json()
    structure = client.get("/api/lesson-cocreate/templates/" + uploaded["id"] + "/structure").json()
    assert structure["labels"]
    mapping = {str(structure["sections"][0]["section_id"]): structure["labels"][0]}
    saved = client.patch("/api/lesson-cocreate/templates/" + uploaded["id"], json={"mapping": mapping})
    assert saved.status_code == 200, saved.text
    assert saved.json()["sections"][0]["heading"] == structure["labels"][0]


def test_checks_distinguish_mandatory_structure_and_suggestions(client):
    state = _create(client)
    checks = client.post("/api/lesson-cocreate/" + state["id"] + "/check", json={"expected_revision": state["revision"]}).json()["checks"]
    mandatory = [item for item in checks if item.get("mandatory")]
    suggestions = [item for item in checks if not item.get("mandatory")]
    assert {item["rule"] for item in mandatory} == {"M1", "M2", "M3", "M4"}
    assert suggestions and all(item.get("optional") for item in suggestions)
    blocked = client.post("/api/lesson-cocreate/" + state["id"] + "/generate", json={})
    assert blocked.status_code == 400
    assert blocked.json()["error"]["code"] == "checks_failed"


def test_custom_sections_can_be_reordered(client):
    state = _create(client)
    state = client.post("/api/lesson-cocreate/" + state["id"] + "/custom-sections", json={
        "name": "课堂观察", "purpose": "看学生独立任务", "expected_revision": state["revision"],
    }).json()
    loop = [int(item["id"]) for item in state["sections"] if int(item["id"]) in (3, 4, 5, 6, 7, 8, 9) or item.get("custom")]
    reversed_order = list(reversed(loop))
    reordered = client.patch("/api/lesson-cocreate/" + state["id"] + "/sections/order", json={
        "order": reversed_order, "expected_revision": state["revision"],
    })
    assert reordered.status_code == 200, reordered.text
    actual = [int(item["id"]) for item in reordered.json()["sections"] if int(item["id"]) in (3, 4, 5, 6, 7, 8, 9) or item.get("custom")]
    assert actual == reversed_order


def test_style_can_be_archived_and_reused(client):
    source = client.post("/api/lesson-cocreate", json={"topic": "风格来源课"}).json()
    source = client.post("/api/lesson-cocreate/" + source["id"] + "/reflection", json={"text": "风格反思", "expected_revision": source["revision"]}).json()
    source = client.post("/api/lesson-cocreate/" + source["id"] + "/archive", json={"scope": "style", "expected_revision": source["revision"]}).json()
    assert (source.get("archive") or {}).get("style")
    options = client.get("/api/lesson-cocreate/archived-options").json()["items"]
    assert any(item["id"] == source["id"] and item["can_style"] for item in options)
    reused = client.post("/api/lesson-cocreate", json={"topic": "复用风格课", "style_source_id": source["id"]}).json()
    assert reused["meta"]["style_source_id"] == source["id"]
    assert reused.get("inherited_style")


def test_custom_section_can_be_deleted_but_standard_cannot(client):
    state = _create(client)
    state = client.post("/api/lesson-cocreate/" + state["id"] + "/custom-sections", json={
        "name": "可删环节", "purpose": "验证删除", "expected_revision": state["revision"],
    }).json()
    custom = next(item for item in state["sections"] if item.get("custom"))
    removed = client.delete("/api/lesson-cocreate/" + state["id"] + "/sections/" + str(custom["id"]))
    assert removed.status_code == 200, removed.text
    assert all(not item.get("custom") for item in removed.json()["sections"])
    rejected = client.delete("/api/lesson-cocreate/" + state["id"] + "/sections/4")
    assert rejected.status_code == 400
    assert rejected.json()["error"]["code"] == "section_not_deletable"


def test_archive_scope_can_remove_template_element(client):
    state = _create(client)
    saved = client.post("/api/lesson-cocreate/" + state["id"] + "/reflection", json={
        "text": "学生独处时动脑；我讲多了；明天先删一段讲解。", "expected_revision": state["revision"],
    }).json()
    archived = client.post("/api/lesson-cocreate/" + state["id"] + "/archive", json={
        "scope": "all", "expected_revision": saved["revision"],
    }).json()
    reduced = client.patch("/api/lesson-cocreate/" + state["id"] + "/archive-scope", json={
        "elements": ["workflow", "format"], "expected_revision": archived["revision"],
    })
    assert reduced.status_code == 200, reduced.text
    assert reduced.json()["archive"]["scope"] == "workflow_format"
    listed = client.get("/api/lesson-cocreate").json()["items"]
    item = next(entry for entry in listed if entry["id"] == state["id"])
    assert item["template_elements"] == ["workflow", "format"]
    assert item["reflection_saved"] is True


def test_reflection_can_be_polished_from_keywords(client):
    state = _create(client)
    polished = client.post("/api/lesson-cocreate/" + state["id"] + "/reflection/polish", json={
        "text": "学生独处时动脑，我讲多了",
    })
    assert polished.status_code == 200, polished.text
    assert "学生独处时动脑" in polished.json()["text"]


def test_archive_accepts_workflow_and_format_without_style(client):
    state = _create(client)
    saved = client.post("/api/lesson-cocreate/" + state["id"] + "/reflection", json={
        "text": "学生独处时动脑；我讲多了；明天先删一段讲解。", "expected_revision": state["revision"],
    }).json()
    archived = client.post("/api/lesson-cocreate/" + state["id"] + "/archive", json={
        "scope": "workflow_format", "expected_revision": saved["revision"],
    })
    assert archived.status_code == 200, archived.text
    assert archived.json()["archive"]["scope"] == "workflow_format"


def test_custom_section_can_be_edited_without_integrity_warning(client):
    state = _create(client)
    state = client.post("/api/lesson-cocreate/" + state["id"] + "/custom-sections", json={
        "name": "可编辑环节", "purpose": "旧目的", "expected_revision": state["revision"],
    }).json()
    custom = next(item for item in state["sections"] if item.get("custom"))
    edited = client.patch("/api/lesson-cocreate/" + state["id"] + "/sections/" + str(custom["id"]) + "/edit", json={
        "name": "新环节名", "purpose": "新目的", "expected_revision": state["revision"],
    })
    assert edited.status_code == 200, edited.text
    changed = next(item for item in edited.json()["sections"] if item["id"] == custom["id"])
    assert changed["name"] == "新环节名"
    assert changed["purpose"] == "新目的"
    assert changed.get("integrity_warning") is None


def test_standard_section_edit_reports_integrity_warning(client):
    state = _create(client)
    edited = client.patch("/api/lesson-cocreate/" + state["id"] + "/sections/3/edit", json={
        "name": "教材与学情分析（改）", "purpose": "补充学情判断", "expected_revision": state["revision"],
    })
    assert edited.status_code == 200, edited.text
    changed = next(item for item in edited.json()["sections"] if item["id"] == 3)
    assert changed["name"] == "教材与学情分析（改）"
    assert changed["integrity_warning"]["affected"] is True
    assert changed["integrity_warning"]["suggestions"]


def test_teacher_answer_can_be_undone_from_chat(client):
    state = _create(client)
    question = next(item for item in state["sections"] if item["id"] == 3)["questions"][0]
    state = client.post("/api/lesson-cocreate/" + state["id"] + "/answers", json={
        "question_id": question["id"], "answer": "先承接前课。", "expected_revision": state["revision"],
    }).json()
    answer_message = next(item for item in state["chat"] if item.get("type") == "answer")
    undone = client.post("/api/lesson-cocreate/" + state["id"] + "/chat-actions", json={
        "message_id": answer_message["id"], "action": "reanswer", "expected_revision": state["revision"],
    })
    assert undone.status_code == 200, undone.text
    restored = next(item for item in undone.json()["sections"] if item["id"] == 3)["questions"][0]
    assert not restored.get("answer")


def test_teacher_answer_can_be_supplemented_with_text(client):
    state = _create(client)
    question = next(item for item in state["sections"] if item["id"] == 3)["questions"][0]
    state = client.post("/api/lesson-cocreate/" + state["id"] + "/answers", json={
        "question_id": question["id"], "answer": "先承接前课。", "expected_revision": state["revision"],
    }).json()
    answer_message = next(item for item in state["chat"] if item.get("type") == "answer")
    supplemented = client.post("/api/lesson-cocreate/" + state["id"] + "/chat-actions", json={
        "message_id": answer_message["id"], "action": "supplement_answer", "text": "再补一句依据",
        "expected_revision": state["revision"],
    })
    assert supplemented.status_code == 200, supplemented.text
    restored = next(item for item in supplemented.json()["sections"] if item["id"] == 3)["questions"][0]
    assert "再补一句依据" in restored["answer"]["text"]
