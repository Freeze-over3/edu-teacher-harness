"""教师启用后，服务运行期间持续接收每套作业专用扫描目录中的 PDF。"""
import logging
from pathlib import Path
from threading import Event, Thread

from app.core.clock import now_iso
from app.core.errors import BadRequest
from app.domain.teaching import homework_intake as intake
from app.domain.teaching.homework_intake_media import MAX_BYTES


def _box(settings,set_id):
    return settings.files_dir/"homework-scans"/set_id


def status(db,settings,set_id):
    intake._paper(db,set_id)
    row=db.query_one("SELECT enabled,last_error FROM homework_scan_boxes WHERE set_id=?",(set_id,))
    return {"enabled":bool(row and row["enabled"]),"path":str(_box(settings,set_id)),
            "error":row["last_error"] if row else ""}


def configure(db,settings,set_id,enabled):
    intake._paper(db,set_id)
    if type(enabled) is not bool:
        raise BadRequest("请选择启用或停止扫描收件箱")
    if enabled:
        _box(settings,set_id).mkdir(parents=True,exist_ok=True)
    db.execute("INSERT INTO homework_scan_boxes(set_id,enabled) VALUES(?,?) ON CONFLICT(set_id) DO UPDATE SET enabled=excluded.enabled,last_error=''",(set_id,int(enabled)))
    return status(db,settings,set_id)


def scan_once(db,settings):
    for box in db.query("SELECT set_id FROM homework_scan_boxes WHERE enabled=1"):
        set_id=box["set_id"]
        errors=[]
        try:
            directory=_box(settings,set_id)
            for p in directory.iterdir():
                if p.suffix.lower()!=".pdf" or p.is_symlink() or not p.is_file():
                    continue
                try:
                    info=p.stat()
                    signature=f"{info.st_mtime_ns}-{info.st_size}"
                    old=db.query_one("SELECT * FROM homework_scan_files WHERE set_id=? AND filename=?",(set_id,p.name))
                    if not old or old["signature"]!=signature:
                        db.execute("INSERT INTO homework_scan_files VALUES(?,?,?,?,'waiting') ON CONFLICT(set_id,filename) "
                                   "DO UPDATE SET signature=excluded.signature,first_seen=excluded.first_seen,state='waiting'",
                                   (set_id,p.name,signature,now_iso()))
                    elif old["state"]!="done":
                        if not 0<info.st_size<=MAX_BYTES:
                            raise BadRequest("扫描件为空或超过 32 MiB")
                        with p.open("rb") as file:
                            content=file.read(MAX_BYTES+1)
                        current=p.stat()
                        if info.st_mtime_ns!=current.st_mtime_ns or len(content)!=info.st_size: continue
                        intake.receive(db,set_id,p.name,content,"scanner",received_at=old["first_seen"])
                        db.execute("UPDATE homework_scan_files SET state='done' WHERE set_id=? AND filename=? AND signature=?",(set_id,p.name,signature))
                except Exception as exc:
                    errors.append(p.name+" · "+(getattr(exc,"message","") or "暂未收到完整 PDF，将自动重试"))
        except OSError:
            errors.append("扫描目录不可用，请检查目录后重新启用")
        db.execute("UPDATE homework_scan_boxes SET last_error=? WHERE set_id=?",("；".join(errors)[:500],set_id))


def start_scanner(db,settings):
    stop=Event()
    def run():
        while not stop.wait(5):
            try:
                scan_once(db,settings)
            except Exception:
                logging.getLogger(__name__).exception("作业扫描收件箱暂时无法读取")
    thread=Thread(target=run,name="homework-pdf-receipt",daemon=True)
    thread.start()
    def finish():
        stop.set()
        thread.join()
    return finish

