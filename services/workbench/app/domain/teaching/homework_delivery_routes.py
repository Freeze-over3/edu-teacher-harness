"""教师操作路由，学生入口位于独立应用。"""
import base64
from io import BytesIO

from fastapi import APIRouter, Depends, Request
from app.api.deps import get_db, get_settings
from app.core.db import Database
from app.core.config import Settings
from app.core.errors import AppError, BadRequest, Forbidden
from app.domain.teaching import homework_delivery as delivery, homework_set
from app.domain.teaching.homework_delivery_portal import portal_url, teacher_portal_lifespan

router=APIRouter(prefix="/homework/sets/{set_id}",lifespan=teacher_portal_lifespan)


def _guard(set_id, db, settings):
    from app.domain.teaching.routes import _visible_paper
    paper=homework_set.get_set(db,set_id)
    _visible_paper(db,settings,paper)
    return paper


@router.get("/delivery-status")
def status(set_id:str, db:Database=Depends(get_db), settings:Settings=Depends(get_settings)):
    _guard(set_id,db,settings)
    paper=homework_set.get_set(db,set_id)
    return {**delivery.delivery_status(db,set_id),"allowed_classes":_classes(db,settings,paper)}


def _classes(db,settings,paper):
    if paper["test_mode"]:
        return [{"id":paper["class_id"],"name":paper["class_name"]}]
    from app.domain.teaching.routes import _homework_roles
    allowed=homework_set.desk_scope(_homework_roles(db,settings))
    return [r for r in db.query("SELECT id,name FROM org_classes WHERE deleted_at IS NULL ORDER BY name,id")
            if ((r["name"],"") in allowed or (r["name"],paper["subject"]) in allowed)
            and (not paper["student_id"] or r["id"]==paper["class_id"])]


@router.post("/publish-selection")
def publish_selection(set_id:str,payload:dict,db:Database=Depends(get_db),settings:Settings=Depends(get_settings)):
    _guard(set_id,db,settings)
    paper=homework_set.get_set(db,set_id)
    delivery.require_real(paper)
    if paper["status"]!="confirmed" or not paper["student_id"] and paper["layer"] in {"top","middle","bottom"}:
        raise BadRequest("请先确认套题及明确作业对象")
    classes, numbers=payload.get("class_ids"),payload.get("question_nos")
    if (not isinstance(classes,list) or not classes or not all(isinstance(c,str) for c in classes)
        or not isinstance(numbers,list) or not numbers or not all(type(n) is int for n in numbers)
        or len(set(numbers))!=len(numbers) or not set(numbers).issubset({q["no"] for q in paper["questions"]})):
        raise BadRequest("请选择班级和有效的题号")
    labels={r["id"]:r["name"] for r in _classes(db,settings,paper)}
    if any(cid not in labels for cid in classes):
        raise Forbidden("所选班级不在任教范围内")
    delivery.deadline_values(payload.get("due_at"),payload.get("allow_late"))
    rows=[]
    for cid in dict.fromkeys(classes):
        target=delivery.selected_paper(db,paper,cid,numbers)
        try:
            result=homework_set.publish_request(db,settings,target,payload)
        except AppError as exc:
            result={"status":"error","note":exc.message}
        rows.append({**result,"set_id":target,"class_name":labels[cid]})
    return {"items":rows}


@router.patch("/deadline")
def deadline(set_id:str,payload:dict,db:Database=Depends(get_db),settings:Settings=Depends(get_settings)):
    _guard(set_id,db,settings)
    return {"due_at":delivery.set_deadline(db,set_id,payload.get("due_at"),payload.get("allow_late"))}


@router.post("/deliveries/{delivery_id}/reconcile")
def reconcile(set_id:str,delivery_id:str,payload:dict,db:Database=Depends(get_db),settings:Settings=Depends(get_settings)):
    _guard(set_id,db,settings)
    return delivery.reconcile(db,set_id,delivery_id,payload.get("received"))


@router.post("/grades/publish")
def publish(set_id:str,request:Request,db:Database=Depends(get_db),settings:Settings=Depends(get_settings)):
    _guard(set_id,db,settings)
    result=delivery.publish_grades(db,set_id)
    if settings.center_url and not homework_set.get_set(db,set_id)["test_mode"]:
        from app.domain.teaching import homework_school
        paper=homework_set.get_set(db,set_id)
        name=db.scalar("SELECT name FROM org_classes WHERE id=?",(paper["class_id"],))
        try:
            homework_school.sync(request,db,settings,{(name,paper["subject"])},set_id=set_id)
        except AppError:
            result["school_sync"]="待同步，可在学情页重试"
    return result


def _qr(url):
    from PIL import Image, ImageOps
    try:
        import cv2
    except ImportError:
        cv2 = None
    try:
        import qrcode
    except ImportError:
        if cv2 is None:
            raise
        qrcode = None

    # Try alternate standard patterns when a finder misses M. L trades error
    # correction for fewer modules on a narrow display.
    for level in ("M", "Q", "H", "L"):
        if qrcode:
            qr = qrcode.QRCode(box_size=6, border=4, error_correction=getattr(qrcode.constants, "ERROR_CORRECT_"+level))
            qr.add_data(url)
            image = qr.make_image().convert("L")
        else:
            params = cv2.QRCodeEncoder_Params()
            params.correction_level = getattr(cv2, "QRCodeEncoder_CORRECT_LEVEL_"+level)
            matrix = cv2.QRCodeEncoder_create(params).encode(url)
            modules = ImageOps.expand(Image.fromarray(matrix), border=2, fill=255)
            size = modules.width * 6
            image = modules.resize((size, size), Image.Resampling.NEAREST)
        if cv2 is None:
            break
        import numpy as np
        detector = cv2.QRCodeDetector()
        narrow = image.resize((180, 180), Image.Resampling.NEAREST)
        if all(detector.detectAndDecode(np.asarray(view))[0] == url for view in (image, narrow)):
            break
    stream = BytesIO()
    image.save(stream, format="PNG")
    return stream.getvalue()


def _ticket_response(base, local, token, expires):
    url=base+"#"+token
    return {"url":url,"expires_at":expires,"local_only":local,
            "qr":"data:image/png;base64,"+base64.b64encode(_qr(url)).decode("ascii")}


@router.post("/student-ticket")
def ticket(set_id:str,payload:dict,db:Database=Depends(get_db),settings:Settings=Depends(get_settings)):
    paper=_guard(set_id,db,settings)
    base,local=portal_url(settings,db)
    return _ticket_response(base,local,*delivery.issue_ticket(db,paper,str(payload.get("student_id",""))))


@router.post("/class-ticket")
def class_ticket(set_id:str,db:Database=Depends(get_db),settings:Settings=Depends(get_settings)):
    paper=_guard(set_id,db,settings)
    base,local=portal_url(settings,db)
    return _ticket_response(base,local,*delivery.issue_class_ticket(db,paper))


@router.delete("/class-ticket")
def revoke_class_ticket(set_id:str,db:Database=Depends(get_db),settings:Settings=Depends(get_settings)):
    _guard(set_id,db,settings)
    return {"revoked":db.execute("DELETE FROM homework_class_tickets WHERE set_id=?", (set_id,))}


@router.delete("/student-ticket/{student_id}")
def revoke(set_id:str,student_id:str,db:Database=Depends(get_db),settings:Settings=Depends(get_settings)):
    _guard(set_id,db,settings)
    return {"revoked":db.execute("DELETE FROM homework_student_tickets WHERE set_id=? AND student_id=?",(set_id,student_id))}

