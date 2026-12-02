"""课程包成品文件：教案 .docx 与课件 .pptx。

文件本来就生成在教师工作区里（Office 技能直接写盘），这里做两件事：

1. **登记**：按路径把工作区里的文件登记到课程包，顺手校验"确实在工作区内"；
2. **留副本**：复制一份到本机文件目录，避免教师移动源文件后课程包里就点不开了。

两条硬约束：只收 .docx/.pptx（教师要的是能打开、能打印的文件），单文件上限 20 MB。
"""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import uuid
from io import BytesIO
from pathlib import Path

from app.core.clock import now_iso
from app.core.db import Database
from app.core.errors import BadRequest, NotFound
from app.domain import audit
from app.domain.lesson_prep import service

MEDIA_TYPES = {
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
}
MAX_BYTES = 20 * 1024 * 1024


def attach_path(
    db: Database,
    files_dir: Path,
    workspace_root: Path,
    *,
    plan_id: str,
    path: str,
    documents_root: Path | None = None,
) -> dict:
    source = _resolve_inside(workspace_root, path, documents_root=documents_root)
    if not source.is_file():
        raise BadRequest("工作区里没有这个文件", code="file_missing")
    return attach_bytes(
        db,
        files_dir,
        plan_id=plan_id,
        filename=source.name,
        content=source.read_bytes(),
        source_path=str(source),
    )


def attach_bytes(
    db: Database,
    files_dir: Path,
    *,
    plan_id: str,
    filename: str,
    content: bytes,
    source_path: str = "",
) -> dict:
    service.get_plan(db, plan_id)
    name = Path((filename or "").strip()).name
    suffix = Path(name).suffix.lower()
    if suffix not in MEDIA_TYPES:
        raise BadRequest("只接受 .docx 教案与 .pptx 课件", code="bad_file_type")
    if not name:
        raise BadRequest("缺少文件名", code="missing_filename")
    if not content:
        raise BadRequest("文件是空的", code="empty_file")
    if len(content) > MAX_BYTES:
        raise BadRequest("文件超过 20 MB", code="too_large")

    digest = hashlib.sha256(content).hexdigest()
    files_dir.mkdir(parents=True, exist_ok=True)
    target = files_dir / f"{digest}{suffix}"
    if not target.is_file():
        target.write_bytes(content)

    # 同名文件直接更新：并行/重复登记时只保留一份，避免同一课程包出现多份同名文件。
    existing = db.query_one(
        "SELECT id FROM lesson_files WHERE plan_id = ? AND filename = ? LIMIT 1", (plan_id, name)
    )
    file_id = str(existing["id"]) if existing is not None else uuid.uuid4().hex
    if existing is not None:
        db.execute(
            """UPDATE lesson_files
                  SET media_type = ?, sha256 = ?, size = ?, source_path = ?, created_at = ?
                WHERE id = ?""",
            (MEDIA_TYPES[suffix], digest, len(content), source_path, now_iso(), file_id),
        )
    else:
        db.execute(
            """INSERT INTO lesson_files (id, plan_id, filename, media_type, sha256, size, source_path, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (file_id, plan_id, name, MEDIA_TYPES[suffix], digest, len(content), source_path, now_iso()),
        )
    audit.record(
        db,
        action="lesson.file_attached",
        subject=file_id,
        detail={"plan_id": plan_id, "filename": name, "bytes": len(content)},
    )
    return _view(db.query_one("SELECT * FROM lesson_files WHERE id = ?", (file_id,)))


def list_files(db: Database, plan_id: str) -> list[dict]:
    service.get_plan(db, plan_id)
    rows = db.query(
        "SELECT id, filename, media_type, size, created_at, confirmed_at FROM lesson_files WHERE plan_id = ? ORDER BY created_at DESC",
        (plan_id,),
    )
    # 同名文件只展示最新一份：并行/重生成可能留下历史记录，页面上不该出现多份同名文件。
    seen: set[str] = set()
    items = []
    for row in rows:
        name = str(row["filename"])
        if name in seen:
            continue
        seen.add(name)
        items.append(
            {
                "id": str(row["id"]),
                "filename": name,
                "media_type": str(row["media_type"]),
                "size": int(row["size"]),
                "created_at": str(row["created_at"]),
        "confirmed_at": str(row["confirmed_at"] or "") if "confirmed_at" in row.keys() else "",
            }
        )
    return items


def available_count(
    db: Database,
    files_dir: Path,
    workspace_root: Path,
    *,
    plan_id: str,
) -> int:
    """Return how many distinct registered files still have readable bytes locally."""
    rows = db.query("SELECT filename, sha256, source_path FROM lesson_files WHERE plan_id = ?", (plan_id,))
    seen: set[str] = set()
    count = 0
    for row in rows:
        name = str(row["filename"])
        if name in seen:
            continue
        seen.add(name)
        suffix = Path(name).suffix.lower()
        cached = (files_dir / f"{row['sha256']}{suffix}").is_file()
        source_path = str(row["source_path"] or "")
        source = bool(source_path) and Path(source_path).is_file()
        if cached or source:
            count += 1
    return count


def read_file(db: Database, files_dir: Path, *, plan_id: str, file_id: str) -> tuple[dict, bytes]:
    row = db.query_one("SELECT * FROM lesson_files WHERE id = ? AND plan_id = ?", (file_id, plan_id))
    if row is None:
        raise NotFound("课程包文件")
    suffix = Path(str(row["filename"])).suffix.lower()
    path = files_dir / f"{row['sha256']}{suffix}"
    if not path.is_file():
        source_path = str(row["source_path"] or "")
        if source_path and Path(source_path).is_file():
            return _view(row), Path(source_path).read_bytes()
        raise NotFound("课程包文件内容")
    return _view(row), path.read_bytes()


def edit_payload(
    db: Database,
    files_dir: Path,
    *,
    plan_id: str,
    file_id: str,
) -> dict:
    """把 Office 文件拆成可编辑的文字块；只读，不改变原文件。"""
    record, body = read_file(db, files_dir, plan_id=plan_id, file_id=file_id)
    suffix = Path(str(record["filename"])).suffix.lower()
    if suffix == ".docx":
        from docx import Document

        document = Document(BytesIO(body))
        paragraphs = [
            {"id": f"p{index}", "text": paragraph.text}
            for index, paragraph in enumerate(document.paragraphs)
            if paragraph.text.strip()
        ]
        for table_index, table in enumerate(document.tables):
            for row_index, row in enumerate(table.rows):
                for cell_index, cell in enumerate(row.cells):
                    text = cell.text.strip()
                    if text:
                        paragraphs.append({
                            "id": f"t{table_index}r{row_index}c{cell_index}",
                            "text": text,
                        })
        return {"kind": "docx", "filename": record["filename"], "paragraphs": paragraphs}
    if suffix == ".pptx":
        from pptx import Presentation

        presentation = Presentation(BytesIO(body))
        slide_width = max(1, presentation.slide_width)
        slide_height = max(1, presentation.slide_height)
        slides = []
        for number, slide in enumerate(presentation.slides, start=1):
            shapes = []
            for shape in slide.shapes:
                if getattr(shape, "has_text_frame", False) and shape.text_frame is not None:
                    text = shape.text_frame.text.strip()
                    if text:
                        shapes.append({
                            "id": str(shape.shape_id),
                            "text": text,
                            "x": round(float(shape.left) / slide_width * 100, 3),
                            "y": round(float(shape.top) / slide_height * 100, 3),
                            "w": round(float(shape.width) / slide_width * 100, 3),
                            "h": round(float(shape.height) / slide_height * 100, 3),
                        })
            notes = ""
            if slide.has_notes_slide and slide.notes_slide.notes_text_frame is not None:
                notes = slide.notes_slide.notes_text_frame.text.strip()
            slides.append({"number": number, "shapes": shapes, "notes": notes})
        return {"kind": "pptx", "filename": record["filename"], "slides": slides}
    raise BadRequest("只支持编辑 .docx 与 .pptx", code="unsupported_edit")


def save_edits(
    db: Database,
    files_dir: Path,
    workspace_root: Path,
    *,
    plan_id: str,
    file_id: str,
    edits: dict,
) -> dict:
    """把文字块写回 Office 文件，更新登记副本与工作区源文件。"""
    record, body = read_file(db, files_dir, plan_id=plan_id, file_id=file_id)
    row = db.query_one("SELECT * FROM lesson_files WHERE id = ? AND plan_id = ?", (file_id, plan_id))
    if row is None:
        raise NotFound("课程包文件")
    suffix = Path(str(record["filename"])).suffix.lower()
    if suffix == ".docx":
        content = _save_docx(body, edits)
    elif suffix == ".pptx":
        content = _save_pptx(body, edits)
    else:
        raise BadRequest("只支持编辑 .docx 与 .pptx", code="unsupported_edit")
    if not content:
        raise BadRequest("没有任何修改", code="empty_edit")
    digest = hashlib.sha256(content).hexdigest()
    files_dir.mkdir(parents=True, exist_ok=True)
    target = files_dir / f"{digest}{suffix}"
    if not target.is_file():
        target.write_bytes(content)
    source_path = str(row["source_path"] or "")
    if source_path:
        try:
            source = _resolve_inside(workspace_root, source_path)
            if source.is_file():
                source.write_bytes(content)
        except BadRequest:
            pass
    stamp = now_iso()
    db.execute(
        "UPDATE lesson_files SET sha256 = ?, size = ?, confirmed_at = '' WHERE id = ?",
        (digest, len(content), file_id),
    )
    audit.record(db, action="lesson.file_edited", subject=file_id, detail={"plan_id": plan_id, "size": len(content)})
    row = db.query_one("SELECT * FROM lesson_files WHERE id = ?", (file_id,))
    return _view({**dict(row), "confirmed_at": "", "edited_at": stamp})


def add_slide(
    db: Database,
    files_dir: Path,
    workspace_root: Path,
    *,
    plan_id: str,
    file_id: str,
) -> dict:
    from pptx import Presentation

    record, body = read_file(db, files_dir, plan_id=plan_id, file_id=file_id)
    if Path(str(record["filename"])).suffix.lower() != ".pptx":
        raise BadRequest("只有课件支持添加页面", code="unsupported_slide")
    presentation = Presentation(BytesIO(body))
    presentation.slides.add_slide(presentation.slide_layouts[6])
    buffer = BytesIO()
    presentation.save(buffer)
    return _store_pptx(db, files_dir, workspace_root, plan_id=plan_id, file_id=file_id, content=buffer.getvalue())


def delete_slide(
    db: Database,
    files_dir: Path,
    workspace_root: Path,
    *,
    plan_id: str,
    file_id: str,
    number: int,
) -> dict:
    from pptx import Presentation

    record, body = read_file(db, files_dir, plan_id=plan_id, file_id=file_id)
    if Path(str(record["filename"])).suffix.lower() != ".pptx":
        raise BadRequest("只有课件支持删除页面", code="unsupported_slide")
    presentation = Presentation(BytesIO(body))
    count = len(presentation.slides)
    if count <= 1:
        raise BadRequest("至少保留一页", code="last_slide")
    if number < 1 or number > count:
        raise BadRequest("页码超出范围", code="bad_page")
    slide_id = presentation.slides._sldIdLst[number - 1]
    presentation.part.drop_rel(slide_id.rId)
    del presentation.slides._sldIdLst[number - 1]
    buffer = BytesIO()
    presentation.save(buffer)
    return _store_pptx(db, files_dir, workspace_root, plan_id=plan_id, file_id=file_id, content=buffer.getvalue())


def save_notes(
    db: Database,
    files_dir: Path,
    workspace_root: Path,
    *,
    plan_id: str,
    file_id: str,
    number: int,
    text: str,
) -> dict:
    from pptx import Presentation

    record, body = read_file(db, files_dir, plan_id=plan_id, file_id=file_id)
    if Path(str(record["filename"])).suffix.lower() != ".pptx":
        raise BadRequest("只有课件支持备注", code="unsupported_slide")
    presentation = Presentation(BytesIO(body))
    if number < 1 or number > len(presentation.slides):
        raise BadRequest("页码超出范围", code="bad_page")
    presentation.slides[number - 1].notes_slide.notes_text_frame.text = str(text or "")[:4000]
    buffer = BytesIO()
    presentation.save(buffer)
    return _store_pptx(db, files_dir, workspace_root, plan_id=plan_id, file_id=file_id, content=buffer.getvalue())


def _store_pptx(
    db: Database,
    files_dir: Path,
    workspace_root: Path,
    *,
    plan_id: str,
    file_id: str,
    content: bytes,
) -> dict:
    digest = hashlib.sha256(content).hexdigest()
    files_dir.mkdir(parents=True, exist_ok=True)
    target = files_dir / f"{digest}.pptx"
    if not target.is_file():
        target.write_bytes(content)
    row = db.query_one("SELECT * FROM lesson_files WHERE id = ? AND plan_id = ?", (file_id, plan_id))
    if row is None:
        raise NotFound("课程包文件")
    source_path = str(row["source_path"] or "")
    if source_path:
        try:
            source = _resolve_inside(workspace_root, source_path)
            if source.is_file():
                source.write_bytes(content)
        except BadRequest:
            pass
    db.execute(
        "UPDATE lesson_files SET sha256 = ?, size = ?, confirmed_at = '' WHERE id = ?",
        (digest, len(content), file_id),
    )
    audit.record(db, action="lesson.file_edited", subject=file_id, detail={"plan_id": plan_id, "size": len(content)})
    return edit_payload(db, files_dir, plan_id=plan_id, file_id=file_id)


def _save_docx(body: bytes, edits: dict) -> bytes:
    from docx import Document

    document = Document(BytesIO(body))
    paragraphs = edits.get("paragraphs") if isinstance(edits, dict) else None
    if not isinstance(paragraphs, list):
        raise BadRequest("缺少段落修改", code="bad_edit")
    by_id = {str(item.get("id")): item for item in paragraphs if isinstance(item, dict)}
    for index, paragraph in enumerate(document.paragraphs):
        item = by_id.get(f"p{index}")
        if item is None or not isinstance(item.get("text"), str):
            continue
        _set_paragraph_text(paragraph, item["text"])
    for table_index, table in enumerate(document.tables):
        for row_index, row in enumerate(table.rows):
            for cell_index, cell in enumerate(row.cells):
                item = by_id.get(f"t{table_index}r{row_index}c{cell_index}")
                if item is None or not isinstance(item.get("text"), str):
                    continue
                _set_cell_text(cell, item["text"])
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _set_cell_text(cell, text: str) -> None:
    if not cell.paragraphs:
        cell.text = text
        return
    _set_paragraph_text(cell.paragraphs[0], text)
    for paragraph in cell.paragraphs[1:]:
        _set_paragraph_text(paragraph, "")


def _save_pptx(body: bytes, edits: dict) -> bytes:
    from pptx import Presentation

    presentation = Presentation(BytesIO(body))
    slides = edits.get("slides") if isinstance(edits, dict) else None
    if not isinstance(slides, list):
        raise BadRequest("缺少页面修改", code="bad_edit")
    by_number = {int(item.get("number")): item for item in slides if isinstance(item, dict)}
    for number, slide in enumerate(presentation.slides, start=1):
        item = by_number.get(number)
        if item is None:
            continue
        shapes = {str(shape.get("id")): shape for shape in item.get("shapes", []) if isinstance(shape, dict)}
        for shape in slide.shapes:
            edit = shapes.get(str(shape.shape_id))
            if edit is None or not isinstance(edit.get("text"), str):
                continue
            if getattr(shape, "has_text_frame", False) and shape.text_frame is not None:
                _set_text_frame(shape.text_frame, edit["text"])
    buffer = BytesIO()
    presentation.save(buffer)
    return buffer.getvalue()


def _set_paragraph_text(paragraph, text: str) -> None:
    if paragraph.runs:
        paragraph.runs[0].text = text
        for run in paragraph.runs[1:]:
            run.text = ""
    else:
        paragraph.add_run(text)


def _set_text_frame(text_frame, text: str) -> None:
    lines = text.splitlines() or [""]
    if len(lines) == len(text_frame.paragraphs):
        for paragraph, line in zip(text_frame.paragraphs, lines):
            _set_paragraph_text(paragraph, line)
        return
    text_frame.text = text


def editable_copy(db: Database, files_dir: Path, workspace_root: Path, *, plan_id: str, file_id: str) -> dict:
    """把已登记文件放到教师工作区，供 office 技能就地修改。"""
    row = db.query_one("SELECT * FROM lesson_files WHERE id = ? AND plan_id = ?", (file_id, plan_id))
    if row is None:
        raise NotFound("课程包文件")
    source_path = str(row["source_path"] or "")
    if source_path:
        try:
            existing = _resolve_inside(workspace_root, source_path)
            if existing.is_file():
                return {"path": str(existing), "filename": str(row["filename"])}
        except BadRequest:
            pass
    record, body = read_file(db, files_dir, plan_id=plan_id, file_id=file_id)
    suffix = Path(str(row["filename"])).suffix.lower()
    target_dir = workspace_root / "备课" / now_iso()[:10]
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / (Path(str(row["filename"])).stem + "-修改" + suffix)
    target.write_bytes(body)
    return {"path": str(target), "filename": str(row["filename"])}


def _locate_file(
    db: Database,
    files_dir: Path,
    workspace_root: Path,
    *,
    plan_id: str,
    file_id: str,
) -> Path:
    row = db.query_one("SELECT * FROM lesson_files WHERE id = ? AND plan_id = ?", (file_id, plan_id))
    if row is None:
        raise NotFound("课程包文件")
    candidates: list[Path] = []
    source_path = str(row["source_path"] or "")
    if source_path:
        try:
            candidates.append(_resolve_inside(workspace_root, source_path))
        except BadRequest:
            pass
    suffix = Path(str(row["filename"])).suffix.lower()
    candidates.append(files_dir / f"{row['sha256']}{suffix}")
    target = next((path for path in candidates if path.is_file()), None)
    if target is None:
        raise NotFound("文件位置")
    return target


def file_path(
    db: Database,
    files_dir: Path,
    workspace_root: Path,
    *,
    plan_id: str,
    file_id: str,
) -> dict:
    target = _locate_file(db, files_dir, workspace_root, plan_id=plan_id, file_id=file_id)
    return {"path": str(target)}


def open_file(
    db: Database,
    files_dir: Path,
    workspace_root: Path,
    *,
    plan_id: str,
    file_id: str,
) -> dict:
    target = _locate_file(db, files_dir, workspace_root, plan_id=plan_id, file_id=file_id)
    if sys.platform == "win32":
        os.startfile(str(target))
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(target)])
    else:
        subprocess.Popen(["xdg-open", str(target)])
    return {"ok": True, "path": str(target)}


def reveal_file(
    db: Database,
    files_dir: Path,
    workspace_root: Path,
    *,
    plan_id: str,
    file_id: str,
) -> dict:
    """在系统文件管理器中定位文件：优先工作区原件，其次本机留副本。"""
    target = _locate_file(db, files_dir, workspace_root, plan_id=plan_id, file_id=file_id)
    if sys.platform == "win32":
        subprocess.Popen(["explorer", "/select,", str(target)])
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-R", str(target)])
    else:
        subprocess.Popen(["xdg-open", str(target.parent)])
    return {"ok": True, "path": str(target)}


def confirm_file(db: Database, *, plan_id: str, file_id: str) -> dict:
    row = db.query_one("SELECT * FROM lesson_files WHERE id = ? AND plan_id = ?", (file_id, plan_id))
    if row is None:
        raise NotFound("课程文件")
    stamp = now_iso()
    db.execute("UPDATE lesson_files SET confirmed_at = ? WHERE id = ?", (stamp, file_id))
    return _view({**dict(row), "confirmed_at": stamp})


def delete_file(db: Database, *, plan_id: str, file_id: str) -> dict:
    row = db.query_one("SELECT id FROM lesson_files WHERE id = ? AND plan_id = ?", (file_id, plan_id))
    if row is None:
        raise NotFound("课程包文件")
    db.execute("DELETE FROM lesson_files WHERE id = ?", (file_id,))
    audit.record(db, action="lesson.file_deleted", subject=file_id, detail={"plan_id": plan_id})
    return {"id": file_id, "deleted": True}


def _resolve_inside(root: Path, raw: str, *, documents_root: Path | None = None) -> Path:
    value = (raw or "").strip()
    if not value:
        raise BadRequest("缺少文件路径", code="missing_path")
    candidate = Path(value)
    if not candidate.is_absolute():
        candidate = root / candidate
    resolved = candidate.resolve()
    roots = [root.resolve()]
    if documents_root is not None:
        roots.append(documents_root.resolve())
    if not any(resolved == item or item in resolved.parents for item in roots):
        raise BadRequest("文件必须在教师工作区或资料目录内", code="outside_workspace")
    return resolved


def _view(row: dict) -> dict:
    return {
        "id": str(row["id"]),
        "filename": str(row["filename"]),
        "media_type": str(row["media_type"]),
        "size": int(row["size"]),
        "created_at": str(row["created_at"]),
        "confirmed_at": str(row["confirmed_at"] or "") if "confirmed_at" in row.keys() else "",
    }


__all__ = ["MEDIA_TYPES", "add_slide", "attach_bytes", "attach_path", "available_count", "delete_file", "delete_slide", "edit_payload", "editable_copy", "file_path", "list_files", "open_file", "read_file", "reveal_file", "save_edits", "save_notes"]
