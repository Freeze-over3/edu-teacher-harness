"""仅向本校中心汇报已发布总数和总分。原始答卷保留在教师端。"""
from app.core.errors import AppError
from app.domain import state


def call(request,db,settings,suffix="",payload=None):
    session=state.session(db,settings)
    if not settings.center_url or not session["valid"]:
        raise AppError(503,"school_report_offline","请连接校内中心并登录后同步校级统计")
    center=request.app.state.center
    path="/api/homework/report"+suffix
    res=center.get(path,session["token"]) if payload is None else center.post(path,session["token"],json=payload,timeout=6)
    if not res.ok or not isinstance(res.data,dict):
        raise AppError(503,"school_report_unavailable",res.error or "校内统计暂未同步")
    return res.data


def sync(request,db,settings,scope,set_id=None):
    if not scope:
        return {"synced":0}
    values=",".join("(?,?)" for _ in scope)
    params=[v for pair in scope for v in pair]
    where=""
    if set_id:
        where=" AND s.id=?"
        params.append(set_id)
    rows=db.query(f"""WITH allowed(class_name,subject) AS (VALUES {values})
        SELECT s.id set_id,c.name class_name,s.subject,COUNT(*) papers,SUM(g.total_score) score,SUM(g.max_score) maximum
        FROM homework_sets s JOIN homework_submissions g ON g.set_id=s.id JOIN org_classes c ON c.id=s.class_id
        WHERE s.status!='cancelled' AND s.test_owner='' AND g.grade_published_at!='' AND c.deleted_at IS NULL AND EXISTS(SELECT 1 FROM allowed a WHERE a.class_name=c.name
        AND (a.subject='' OR a.subject=s.subject)){where} GROUP BY s.id""",params)
    for i in range(0,len(rows),500):
        call(request,db,settings,"/sync",{"items":rows[i:i+500]})
    return {"synced":len(rows)}
