"""已发布成绩的校内匿名汇总。教研账号由本校管理员授权。"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, model_validator

from app.api.deps import Principal, current_principal, get_db, require_admin
from app.core.clock import now_iso
from app.core.errors import Forbidden, NotFound
from app.domain import teacher_assignments

router = APIRouter(prefix="/api/homework/report")


class Snapshot(BaseModel):
    set_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    class_name: str = Field(min_length=1,max_length=64)
    subject: str = Field(min_length=1,max_length=64)
    papers: int = Field(gt=0,le=1000000)
    score: float = Field(ge=0,allow_inf_nan=False)
    maximum: float = Field(gt=0,allow_inf_nan=False)

    @model_validator(mode="after")
    def within_range(self):
        if self.score > self.maximum:
            raise ValueError("总得分超过满分")
        return self


class Batch(BaseModel):
    items: list[Snapshot] = Field(max_length=500)


class Lead(BaseModel):
    account: str = Field(min_length=1,max_length=128)
    enabled: bool


@router.get("/assignments")
def current_assignments(principal: Principal=Depends(current_principal), db=Depends(get_db)):
    return {"assignments": teacher_assignments.list_for_account(db, principal.school_id, principal.teacher["account"])}


@router.post("/sync")
def sync(payload: Batch, principal: Principal=Depends(current_principal), db=Depends(get_db)):
    school, teacher = principal.school_id,principal.teacher_id
    account = principal.teacher["account"]
    stamp = now_iso()
    assignments = teacher_assignments.list_for_account(db, school, account)
    allowed={(a["class_name"],"" if a["role"]=="head_teacher" else a["subject"]) for a in assignments if a["role"] in ("head_teacher","subject_teacher")}
    for item in payload.items:
        if not principal.is_admin and (item.class_name,"") not in allowed and (item.class_name,item.subject) not in allowed:
            raise Forbidden("该班级或学科不在当前任教范围")
    with db.transaction() as conn:
        for item in payload.items:
            conn.execute("""INSERT INTO homework_report_snapshots VALUES (?,?,?,?,?,?,?,?,?)
                 ON CONFLICT(school_id,set_id) DO UPDATE SET papers=excluded.papers,score=excluded.score,
                 maximum=excluded.maximum,updated_at=excluded.updated_at WHERE excluded.papers>=homework_report_snapshots.papers
                 AND excluded.class_name=homework_report_snapshots.class_name AND excluded.subject=homework_report_snapshots.subject""",
                         (school,item.set_id,teacher,item.class_name,item.subject,item.papers,item.score,item.maximum,stamp))
    return {"synced":len(payload.items)}


@router.get("")
def report(principal:Principal=Depends(current_principal), db=Depends(get_db)):
    permitted=principal.is_admin or bool(db.scalar("SELECT 1 FROM homework_report_leads WHERE school_id=? AND teacher_id=?",
                                                 (principal.school_id,principal.teacher_id)))
    items=db.query("""SELECT class_name,subject,COUNT(*) sets,SUM(papers) papers,SUM(score) score,SUM(maximum) maximum,
                  MAX(updated_at) updated_at FROM homework_report_snapshots WHERE school_id=? GROUP BY class_name,subject
                  ORDER BY class_name,subject""",(principal.school_id,)) if permitted else []
    return {"can_view":permitted,"can_manage":principal.is_admin,"items":items}


@router.post("/lead")
def lead(payload:Lead,principal:Principal=Depends(require_admin),db=Depends(get_db)):
    teacher=db.scalar("SELECT id FROM teachers WHERE school_id=? AND account=? AND status='active'",(principal.school_id,payload.account))
    if not teacher:
        raise NotFound("本校在用教师账号")
    if payload.enabled:
        db.execute("INSERT OR IGNORE INTO homework_report_leads VALUES(?,?)",(principal.school_id,teacher))
    else:
        db.execute("DELETE FROM homework_report_leads WHERE school_id=? AND teacher_id=?",(principal.school_id,teacher))
    return {"enabled":payload.enabled}
