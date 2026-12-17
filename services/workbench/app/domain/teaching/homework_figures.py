"""独立存储学生可见的题图；题库分页、组卷和历史记录只携带图片摘要。"""
import base64
import binascii
import hashlib
import re
from io import BytesIO

from PIL import Image
from app.core.errors import AppError, BadRequest, NotFound

LIMIT = 256 * 1024
PATH = "/api/homework/shared-questions/figures/"
CODE = re.compile(r"[0-9a-f]{64}")


def fields(question):
    key = question.get("figure_id")
    if not key:
        return {}
    if not isinstance(key, str) or not CODE.fullmatch(key):
        raise BadRequest("题图编号无效，请重新选择原题。")
    return {"figure_id": key}


def _store(db, account, key, png):
    db.execute("INSERT OR IGNORE INTO homework_question_figures(school,owner,id,png) VALUES(?,?,?,?)",
               (*account, key, png))
    return key


def put(db, account, png_bytes):
    """保存由教师端截取或绘制的插图，清除图像元数据并限制单图像素与大小。"""
    with Image.open(BytesIO(png_bytes), formats=["PNG"]) as source:
        if source.width * source.height > 12_000_000:
            raise BadRequest("题图像素过大")
        image = source.convert("RGB")
    image.thumbnail((1280, 1100))
    image.info.clear()
    for step in range(3):
        out = BytesIO()
        image.save(out, "PNG", optimize=True)
        content = out.getvalue()
        if len(content) <= LIMIT:
            return _store(db, account, hashlib.sha256(content).hexdigest(), content)
        image = image.quantize(128, dither=Image.Dither.NONE) if step == 0 else image.resize((max(1,image.width//2),max(1,image.height//2)))
    raise BadRequest("题图超过保存大小，请缩小所选区域")


def get_local(db, account, fig_id, *, retain=False):
    from .homework_general import figure
    png = db.scalar("SELECT png FROM homework_question_figures WHERE school=? AND owner=? AND id=?", (*account, fig_id))
    if png is None:
        png = figure(fig_id)
        # 保存题目时保留引用的图片，避免更新通用库后历史作业丢图。
        if retain and png is not None:
            _store(db, account, fig_id, png)
    return png


def published_png(db, figure_id):
    """仅供调用方已验证该学生凭证且所选题目确实引用此图时使用。"""
    png = db.scalar("SELECT png FROM homework_question_figures WHERE id=? LIMIT 1", (figure_id,))
    if png is None:
        from .homework_general import figure
        png = figure(figure_id)
    if png is None:
        raise NotFound("题图")
    return png


def get(db, account, key, center, token, *, preview=False):
    fields({"figure_id":key})
    local = get_local(db, account, key, retain=not preview)
    if local is not None:
        return local
    result = center.get(PATH + key, token)
    if not result.ok or not isinstance(result.data, dict):
        raise NotFound("当前教师可查看的题图")
    text = result.data.get("png")
    try:
        raw = base64.b64decode(text, validate=True) if isinstance(text,str) and len(text)<=4*((LIMIT+2)//3) else b""
    except (ValueError,binascii.Error):
        raw = b""
    if not raw.startswith(b"\x89PNG\r\n\x1a\n") or len(raw)>LIMIT or hashlib.sha256(raw).hexdigest()!=key:
        raise AppError(502,"bad_question_figure","校级共享题图校验失败，请重新读取。")
    _store(db, account, key, raw)
    return raw


def share(db, account, key, center, token):
    png = get(db, account, key, center, token)
    result = center.post(PATH + key, token, json={"png":base64.b64encode(png).decode("ascii")})
    if not result.ok or not isinstance(result.data, dict) or result.data.get("figure_id") != key:
        raise AppError(503, "school_figure_unavailable", "校级题库暂未接收这道题的配图，请检查校内中心版本后重试。")
