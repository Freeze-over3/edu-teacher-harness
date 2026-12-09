"""本机作业批改队列。持久记录进度，按作答状态重试未完成部分。"""
import logging
import hashlib
import os
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

from app.core.errors import AppError, BadRequest
from app.domain.teaching import homework_grading

logger = logging.getLogger(__name__)


def _claim(directory, set_id):
    """一个套题同时只能由一个教师进程运行。进程退出时操作系统自动释放锁。"""
    directory.mkdir(parents=True, exist_ok=True)
    handle = (directory / hashlib.sha256(set_id.encode()).hexdigest()).open("a+b")
    try:
        if os.name == "nt":
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle,fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        return None
    return handle


class GradeJobs:
    def __init__(self, db, center, settings):
        self.db = db
        self.center = center
        self.settings = settings
        self.pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="homework-grade")
        self.lock = threading.Lock()
        self.stopping = threading.Event()
        self.lock_directory = settings.db_path.parent / ".homework-job-locks"

    def recover(self):
        for row in self.db.query("SELECT id,set_id FROM homework_grade_jobs WHERE status IN ('queued','running')"):
            handle = _claim(self.lock_directory,row["set_id"])
            if handle:
                with handle:
                    self.db.execute("UPDATE homework_grade_jobs SET status='interrupted',error=? WHERE id=? AND status IN ('queued','running')",
                                    ("上次服务已停止，可继续批改剩余作答。",row["id"]))

    def close(self):
        self.stopping.set()
        self.pool.shutdown(wait=True)

    def status(self, set_id):
        return self.db.query_one("SELECT * FROM homework_grade_jobs WHERE set_id=?", (set_id,)) or {"status": "idle", "set_id": set_id}

    def start(self, set_id):
        with self.lock:
            current = self.status(set_id)
            handle = _claim(self.lock_directory,set_id)
            if not handle:
                return self.status(set_id)
            try:
                return self._enqueue(set_id, current, handle)
            except BaseException:
                handle.close()
                raise

    def _enqueue(self, set_id, current, handle):
        pending = {r["id"] for r in self.db.query("SELECT id FROM homework_submissions WHERE set_id=? AND grade_status='submitted'", (set_id,))}
        if not pending:
            if current["status"] == "completed":
                handle.close()
                return current
            raise BadRequest("没有待批改的作答")
        job_id = uuid.uuid4().hex
        self.db.execute("INSERT OR REPLACE INTO homework_grade_jobs (set_id,id,status,total) VALUES(?,?,'queued',?)",
                        (set_id, job_id, len(pending)))
        self.pool.submit(self._run, set_id, job_id, pending, handle)
        return self.status(set_id)

    def _run(self, set_id, job_id, pending, handle):
        db = self.db
        last = 0.0

        def progress(done, written):
            nonlocal last
            if self.stopping.is_set():
                raise InterruptedError()
            now = time.monotonic()
            if now - last >= 0.2 or done == len(pending):
                db.execute("UPDATE homework_grade_jobs SET done=?,written=? WHERE id=?", (done, written, job_id))
                last = now

        try:
            if self.stopping.is_set():
                raise InterruptedError()
            db.execute("UPDATE homework_grade_jobs SET status='running' WHERE id=?", (job_id,))
            result = homework_grading.grade_set(db, self.center, self.settings, set_id,
                                                only_submission_ids=pending, on_progress=progress)
            db.execute("UPDATE homework_grade_jobs SET status='completed',done=total,written=? WHERE id=?", (result["graded"], job_id))
        except InterruptedError:
            db.execute("UPDATE homework_grade_jobs SET status='interrupted',error=? WHERE id=?", ("服务停止，可继续批改。", job_id))
        except AppError as exc:
            db.execute("UPDATE homework_grade_jobs SET status='failed',error=? WHERE id=?", (exc.message, job_id))
        except Exception:
            logger.exception("作业批改任务失败")
            db.execute("UPDATE homework_grade_jobs SET status='failed',error=? WHERE id=?", ("批改中断，可重试剩余作答。", job_id))
        finally:
            handle.close()
