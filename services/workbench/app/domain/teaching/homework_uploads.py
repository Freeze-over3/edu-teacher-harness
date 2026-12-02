"""教师分片上传，按文件摘要续传，校验完整内容后交给各业务解析器。"""
import base64
import binascii
import hashlib
import re
import time
import uuid
from pathlib import Path

from app.core.errors import BadRequest, Conflict, NotFound

CHUNK = 256 * 1024
LIMIT = 32 * 1024 * 1024


def _owner(settings):
    return settings.teacher_account or settings.teacher_id


def start(db, settings, payload):
    name, size, digest = payload.get("name"), payload.get("size"), payload.get("sha256")
    if not isinstance(name, str) or not name or len(name) > 255 or Path(name).name != name:
        raise BadRequest("请提供文件名")
    if type(size) is not int or not 0 < size <= LIMIT or not re.fullmatch(r"[0-9a-f]{64}", str(digest or "")):
        raise BadRequest("文件为空、超过 32 MiB 或缺少摘要")
    now = int(time.time())
    owner = _owner(settings)
    with db.transaction() as conn:
        conn.execute("DELETE FROM homework_upload_chunks WHERE upload_id IN (SELECT id FROM homework_uploads WHERE expires < ?)", (now,))
        conn.execute("DELETE FROM homework_uploads WHERE expires < ?", (now,))
        conn.execute("INSERT OR IGNORE INTO homework_uploads VALUES(?,?,?,?,?,?)",
                     (uuid.uuid4().hex, owner, name, size, digest, now + 86400))
        row = conn.execute("SELECT id FROM homework_uploads WHERE owner=? AND name=? AND digest=? AND size=?",
                           (owner, name, digest, size)).fetchone()
        uid = row[0]
        conn.execute("UPDATE homework_uploads SET expires=? WHERE id=?", (now+86400, uid))
        received = [r[0] for r in conn.execute("SELECT part FROM homework_upload_chunks WHERE upload_id=? ORDER BY part", (uid,))]
    return {"upload_id": uid, "chunk_size": CHUNK, "received": received}


def _metadata(db, settings, uid):
    row = db.query_one("SELECT * FROM homework_uploads WHERE id=? AND owner=? AND expires>=?",
                       (uid, _owner(settings), int(time.time())))
    if not row:
        raise NotFound("上传会话")
    return row


def put(db, settings, uid, part, encoded):
    row = _metadata(db, settings, uid)
    expected = min(CHUNK, row["size"] - part * CHUNK)
    if part < 0 or expected <= 0 or not isinstance(encoded, str) or len(encoded) != 4*((expected+2)//3):
        raise BadRequest("分片序号或长度不匹配")
    try:
        content = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError):
        raise BadRequest("分片编码无效") from None
    if len(content) != expected:
        raise BadRequest("分片长度不匹配")
    with db.transaction() as conn:
        conn.execute("INSERT OR IGNORE INTO homework_upload_chunks VALUES(?,?,?)", (uid, part, content))
        if conn.execute("SELECT content FROM homework_upload_chunks WHERE upload_id=? AND part=?", (uid, part)).fetchone()[0] != content:
            raise Conflict("同一分片内容发生变化，请重新选择文件")
    return {"part": part}


def read_upload(db, settings, upload_id):
    row = _metadata(db, settings, upload_id)
    chunks = db.query("SELECT content FROM homework_upload_chunks WHERE upload_id=? ORDER BY part", (upload_id,))
    content = b"".join(c["content"] for c in chunks)
    if len(content) != row["size"]:
        raise Conflict("文件尚未传完，重新选择同一文件即可续传")
    if hashlib.sha256(content).hexdigest() != row["digest"]:
        db.execute("DELETE FROM homework_upload_chunks WHERE upload_id=?", (upload_id,))
        raise BadRequest("文件摘要不匹配，请重新选择原文件")
    return row["name"], content
