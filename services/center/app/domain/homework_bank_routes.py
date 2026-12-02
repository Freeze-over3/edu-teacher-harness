"""同校教师主动共享的作业题。身份取自校内中心会话。"""
import hashlib
import json
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import Principal, current_principal, get_db
from app.core.db import Database
from app.core.errors import BadRequest, Conflict

router = APIRouter(prefix="/api/homework/shared-questions", tags=["homework"])


class Question(BaseModel):
    stem: str = Field(min_length=1, max_length=2000)
    answer: str = Field(min_length=1, max_length=1000)
    explanation: str = Field(default="", max_length=1000)
    knowledge_point: str = Field(default="", max_length=120)
    difficulty: str = Field(default="", max_length=16)
    type: str = Field(default="练习", max_length=16)
    kind: Literal["subjective", "objective"] = "objective"
    score: float = Field(default=1, gt=0, le=10000)
    tags: list[str] = Field(default_factory=list, max_length=30)
    source: str = Field(default="", max_length=300)
    bloom_level: int | None = Field(default=None, ge=1, le=6)
    solo_level: int | None = Field(default=None, ge=0, le=4)
    scenario_type: str = Field(default="", max_length=16)


class Previous(BaseModel):
    subject: str
    grade: str
    stem: str
    answer: str
    revision: str = Field(min_length=64,max_length=64)


class BankBatch(BaseModel):
    subject: str = Field(min_length=1, max_length=32)
    grade: str = Field(default="", max_length=32)
    questions: list[Question] = Field(min_length=1, max_length=60)
    previous: Previous | None = None


@router.get("")
def list_shared(principal: Principal = Depends(current_principal), db: Database = Depends(get_db)):
    rows = db.query("""SELECT teacher_id,subject,grade,question FROM homework_shared_questions
                       WHERE school_id=? ORDER BY subject,grade,stem""", (principal.school_id,))
    return {"items": [{**json.loads(r["question"]), "subject": r["subject"], "grade": r["grade"], "pool": "school",
                       "editable": r["teacher_id"] == principal.teacher_id, "revision": hashlib.sha256(r["question"].encode()).hexdigest()} for r in rows]}


@router.post("")
def share(payload: BankBatch, principal: Principal = Depends(current_principal), db: Database = Depends(get_db)):
    with db.transaction() as conn:
        if payload.previous:
            if len(payload.questions) != 1:
                raise BadRequest("请选择一道共享题进行编辑")
            old = payload.previous
            owner = (principal.school_id,principal.teacher_id)
            key = (old.subject,old.grade,old.stem,old.answer)
            where = "school_id=? AND teacher_id=? AND subject=? AND grade=? AND stem=? AND answer=?"
            row = conn.execute("SELECT question FROM homework_shared_questions WHERE "+where, (*owner,*key)).fetchone()
            if not row or hashlib.sha256(row[0].encode()).hexdigest() != old.revision:
                raise Conflict("题目已变化，请刷新后再编辑")
            new = (payload.subject,payload.grade,payload.questions[0].stem,payload.questions[0].answer)
            if key != new and conn.execute("SELECT 1 FROM homework_shared_questions WHERE "+where, (*owner,*new)).fetchone():
                raise Conflict("库中已存在相同题干和答案")
            conn.execute("DELETE FROM homework_shared_questions WHERE "+where, (*owner,*key))
        for q in payload.questions:
            conn.execute("""INSERT INTO homework_shared_questions(school_id,teacher_id,subject,grade,stem,answer,question)
                         VALUES (?,?,?,?,?,?,?) ON CONFLICT(school_id,teacher_id,subject,grade,stem,answer)
                         DO UPDATE SET question=excluded.question""",
                         (principal.school_id, principal.teacher_id, payload.subject, payload.grade, q.stem, q.answer, q.model_dump_json()))
    return {"saved": len(payload.questions)}
