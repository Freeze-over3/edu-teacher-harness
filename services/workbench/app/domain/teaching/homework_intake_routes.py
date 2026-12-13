from fastapi import APIRouter, BackgroundTasks, Depends, Response

from app.api.deps import get_db, get_settings
from app.core.errors import BadRequest
from app.domain.teaching import homework_intake as intake
from app.domain.teaching import homework_receipt_grading, homework_receipt_processing

router=APIRouter()


@router.get("/homework/sets/{set_id}/receipts/scanner")
def scanner_status(set_id:str,db=Depends(get_db),settings=Depends(get_settings)):
    from app.domain.teaching import homework_scanner
    _scope(db,settings,set_id)
    return homework_scanner.status(db,settings,set_id)


@router.post("/homework/sets/{set_id}/receipts/scanner")
def scanner_configure(set_id:str,payload:dict,db=Depends(get_db),settings=Depends(get_settings)):
    from app.domain.teaching import homework_scanner
    _scope(db,settings,set_id)
    return homework_scanner.configure(db,settings,set_id,payload.get("enabled"))


@router.post("/homework/sets/{set_id}/receipts/split")
def split_page(set_id:str,payload:dict,db=Depends(get_db),settings=Depends(get_settings)):
    _scope(db,settings,set_id)
    return intake.split_page(db,set_id,str(payload.get("id") or ""),payload.get("percent"))


def _scope(db,settings,set_id):
    from app.domain.teaching.routes import _review_scope
    _review_scope(db,settings,set_id)


@router.get("/homework/sets/{set_id}/receipts")
def queue(set_id:str,db=Depends(get_db),settings=Depends(get_settings)):
    _scope(db,settings,set_id)
    paper=intake._paper(db,set_id)
    items=intake.list_receipts(db,set_id)
    homework_receipt_grading.decorate(db,set_id,items)
    return {"items":items,"students":intake.roster(db,paper)}


@router.post("/homework/sets/{set_id}/receipts")
def ingest(set_id:str, payload:dict, background_tasks:BackgroundTasks, db=Depends(get_db),settings=Depends(get_settings)):
    from app.domain.teaching.homework_uploads import read_upload
    _scope(db,settings,set_id)
    channel=payload.get("channel")
    if channel not in ("folder","files","scanner","group"):
        raise BadRequest("请选择收件来源")
    name,data=read_upload(db,settings,payload.get("upload_id"))
    items=intake.receive(db,set_id,name,data,channel)
    background_tasks.add_task(homework_receipt_processing.read_pages,db,settings,set_id,[i["id"] for i in items if not i["duplicate"]])
    return {"items":items}


def _ids(payload):
    ids=payload.get("ids")
    if not isinstance(ids,list) or not 1<=len(ids)<=100 or any(not isinstance(i,str) for i in ids) or len(set(ids))!=len(ids):
        raise BadRequest("请选择 1 至 100 张不同的答卷")
    return ids


@router.post("/homework/sets/{set_id}/receipts/read")
def read(set_id:str,payload:dict,background_tasks:BackgroundTasks,db=Depends(get_db),settings=Depends(get_settings)):
    _scope(db,settings,set_id)
    ids=_ids(payload)
    background_tasks.add_task(homework_receipt_processing.read_pages,db,settings,set_id,ids,payload.get("queued_only") is True)
    return {"started":len(ids)}


@router.post("/homework/sets/{set_id}/receipts/pregrade")
def pregrade(set_id:str,payload:dict,background_tasks:BackgroundTasks,db=Depends(get_db),settings=Depends(get_settings)):
    _scope(db,settings,set_id)
    ids=_ids(payload)
    for rid in ids:
        background_tasks.add_task(homework_receipt_grading.pregrade,db,settings,set_id,rid)
    return {"queued":len(ids)}


@router.post("/homework/sets/{set_id}/receipts/accept")
def accept(set_id:str, payload:dict, background_tasks:BackgroundTasks, db=Depends(get_db),settings=Depends(get_settings)):
    _scope(db,settings,set_id)
    ids=_ids(payload)
    result=intake.accept(db,set_id,ids,str(payload.get("student_id") or ""),payload.get("answers"))
    if not result["duplicate"] and not homework_receipt_grading.apply_to_submission(db,set_id,ids,result["id"]):
        background_tasks.add_task(intake.grade_received_homework,db,settings,set_id,result["id"])
    return result


@router.post("/homework/sets/{set_id}/receipts/discard")
def discard(set_id:str,payload:dict,db=Depends(get_db),settings=Depends(get_settings)):
    _scope(db,settings,set_id)
    ids=_ids(payload)
    removed=0
    with db.transaction() as conn:
        for rid in ids:
            removed+=conn.execute("UPDATE homework_receipts SET status='discarded',read_key='' WHERE id=? AND set_id=? AND submission_id='' AND status IN ('queued','reading','review')",(rid,set_id)).rowcount
    return {"removed":removed}


@router.get("/homework/sets/{set_id}/receipts/{receipt_id}/image")
def original(set_id:str,receipt_id:str,db=Depends(get_db),settings=Depends(get_settings)):
    _scope(db,settings,set_id)
    return Response(content=intake._receipt(db,set_id,receipt_id,"image")["image"],media_type="image/png",
                    headers={"Cache-Control":"no-store"})

