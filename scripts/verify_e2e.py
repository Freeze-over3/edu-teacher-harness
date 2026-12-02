"""端到端联调：真实的校内中心进程 + 真实的本机服务进程。

验证的是产品最窄的一条链路：登录 → 检索（公共库 + 个人库）→ 备课 → 登记成品 → 下载 → 确认 →
审计补报 → 事件回执 → 断网降级。两个服务都是真的 uvicorn 进程，请求是真的 HTTP。

用法（在仓库根目录）::

    python scripts/verify_e2e.py

默认使用 ``services/center/.venv`` 的解释器；可用 ``EDU_E2E_PYTHON`` 覆盖。
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CENTER = ROOT / "services" / "center"
WORKBENCH = ROOT / "services" / "workbench"
CENTER_PORT = int(os.environ.get("EDU_E2E_CENTER_PORT", "8911"))
LOCAL_PORT = int(os.environ.get("EDU_E2E_LOCAL_PORT", "8912"))
CENTER_URL = f"http://127.0.0.1:{CENTER_PORT}"
LOCAL_URL = f"http://127.0.0.1:{LOCAL_PORT}"

# 仅用于 127.0.0.1 上的本地端到端联调，非生产凭据；可用环境变量覆盖。
ADMIN = (
    os.environ.get("EDU_E2E_ADMIN_ACCOUNT", "admin01"),
    os.environ.get("EDU_E2E_ADMIN_PASSWORD", "edu-admin-e2e-2026"),
)
TEACHER = (
    os.environ.get("EDU_E2E_TEACHER_ACCOUNT", "teacher01"),
    os.environ.get("EDU_E2E_TEACHER_PASSWORD", "edu-teacher-2026"),
)


def python() -> Path:
    override = os.environ.get("EDU_E2E_PYTHON")
    if override:
        return Path(override)
    candidate = CENTER / ".venv" / "Scripts" / "python.exe"
    if candidate.is_file():
        return candidate
    return Path(sys.executable)


def request(method: str, url: str, *, token: str = "", body: dict | None = None) -> tuple[int, bytes]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json; charset=utf-8"} if data else {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def json_request(method: str, url: str, *, token: str = "", body: dict | None = None) -> dict:
    status, payload = request(method, url, token=token, body=body)
    if status >= 400:
        raise SystemExit(f"请求失败 {method} {url} → {status}: {payload[:400]!r}")
    return json.loads(payload) if payload else {}


def wait_ready(url: str, label: str, timeout: float = 40.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            status, _ = request("GET", f"{url}/api/health")
            if status == 200:
                return
        except (urllib.error.URLError, OSError):
            pass
        time.sleep(0.3)
    raise SystemExit(f"{label} 未在 {timeout:.0f}s 内就绪：{url}")


class Service:
    def __init__(self, name: str, cwd: Path, port: int, env: dict[str, str]) -> None:
        self.name = name
        self.cwd = cwd
        self.port = port
        self.env = env
        self.process: subprocess.Popen | None = None

    def start(self) -> None:
        handle = tempfile.NamedTemporaryFile(prefix=f"edu-{self.name}-", suffix=".log", delete=False)
        self.log_path = Path(handle.name)
        self.log_handle = handle
        self.process = subprocess.Popen(
            [
                str(python()),
                "-m",
                "uvicorn",
                "app.asgi:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(self.port),
                "--log-level",
                "warning",
            ],
            cwd=str(self.cwd),
            env=self.env,
            stdout=self.log_handle,
            stderr=subprocess.STDOUT,
        )

    def stop(self) -> None:
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                self.process.kill()

    def log(self) -> str:
        try:
            return self.log_path.read_text(encoding="utf-8", errors="replace")[-2000:]
        except OSError:
            return ""


def package() -> dict:
    return {
        "meta": {
            "grade": "八年级",
            "subject": "数学",
            "lesson_title": "勾股定理",
            "duration_total": 40,
        },
        "blocks": [
            {"type": "objective", "text": "理解勾股定理并会用它计算"},
            {"type": "activity", "name": "拼图导入", "duration_min": 8},
            {"type": "check", "method": "课堂练习", "criteria": "三题全对"},
        ],
    }


def main() -> int:
    root = Path(tempfile.mkdtemp(prefix="edu-e2e-"))
    center_data = root / "center"
    local_data = root / "local"
    workspace = root / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)

    base_env = {key: value for key, value in os.environ.items() if not key.startswith("EDU_")}
    center = Service(
        "center",
        CENTER,
        CENTER_PORT,
        {
            **base_env,
            "EDU_DATA_DIR": str(center_data),
            "EDU_PORT": str(CENTER_PORT),
            "EDU_HOST": "127.0.0.1",
            "EDU_SCHOOL_NAME": "端到端测试中学",
            "EDU_SCHOOL_CODE": "e2e",
            "EDU_ADMIN_ACCOUNT": ADMIN[0],
            "EDU_ADMIN_PASSWORD": ADMIN[1],
            "EDU_SEED_ON_START": "1",
            "EDU_LOGIN_MAX_FAILURES": "50",
        },
    )
    local = Service(
        "local",
        WORKBENCH,
        LOCAL_PORT,
        {
            **base_env,
            "EDU_DATA_DIR": str(local_data),
            "EDU_WORKSPACE_ROOT": str(workspace),
            "EDU_CENTER_URL": CENTER_URL,
            "EDU_TEACHER_NAME": "张老师",
            "EDU_TEACHER_ACCOUNT": "teacher01",
            "EDU_SCHOOL_NAME": "端到端测试中学",
            "EDU_SCHOOL_CODE": "e2e",
        },
    )

    checks: list[str] = []

    def check(name: str, condition: bool, detail: str = "") -> None:
        if not condition:
            raise SystemExit(f"失败：{name}" + (f"（{detail}）" if detail else ""))
        checks.append(name)
        print(f"  ok  {name}")

    try:
        print("启动校内中心…")
        center.start()
        wait_ready(CENTER_URL, "校内中心")
        print("启动本机服务…")
        local.start()
        wait_ready(LOCAL_URL, "本机服务")

        print("登录与同步：")
        login = json_request("POST", f"{CENTER_URL}/api/auth/login", body={"account": TEACHER[0], "password": TEACHER[1], "client": "e2e"})
        token = login["token"]
        check("教师登录中心", bool(token))
        session = json_request("PUT", f"{LOCAL_URL}/api/session", body={"token": token, "expires_at": login["expires_at"], "teacher": login["teacher"], "school": login["school"]})
        check("本机缓存令牌", session.get("valid") is True)
        sync = json_request("POST", f"{LOCAL_URL}/api/center/sync")
        check("本机拉取中心配置", sync.get("config") is True, str(sync))
        boot = json_request("GET", f"{LOCAL_URL}/api/bootstrap")
        check("离线标记为 false", boot.get("offline") is False)
        check("能力包已缓存", any(item["key"] == "lesson" for item in boot.get("capabilities", [])))

        print("知识库：")
        admin_login = json_request("POST", f"{CENTER_URL}/api/auth/login", body={"account": ADMIN[0], "password": ADMIN[1], "client": "e2e"})
        admin_headers = admin_login["token"]
        doc = json_request(
            "POST",
            f"{CENTER_URL}/api/kb/documents",
            token=admin_headers,
            body={
                "corpus": "school",
                "title": "勾股定理校本备课要点",
                "body": "勾股定理：直角三角形两直角边的平方和等于斜边的平方。\n\n导入建议：用拼图与面积验证，先动手再抽象。",
                "source": "e2e",
            },
        )
        check("管理员入库", bool(doc.get("id")))
        json_request("POST", f"{LOCAL_URL}/api/knowledge", body={"title": "我的勾股定理笔记", "body": "去年用方格纸导入效果最好。"})
        hits = json_request("GET", f"{LOCAL_URL}/api/knowledge/search?q={urllib.parse.quote('勾股定理')}&limit=8")
        scopes = {item.get("scope") for item in hits.get("items", [])}
        check("合并检索同时命中本机与中心", {"own", "school"} <= scopes, str(scopes))
        check("中心检索可用", hits.get("center", {}).get("ok") is True)
        check("权限合成取最严格档", hits.get("composed_permission") == "private", str(hits.get("composed_permission")))

        print("备课与成品：")
        plan = json_request("POST", f"{LOCAL_URL}/api/lesson-plans", body={"document": package()})
        plan_id = plan["asset"]["id"]
        check("课程包已保存", bool(plan_id))
        docx = workspace / "勾股定理-教案.docx"
        pptx = workspace / "勾股定理-课件.pptx"
        docx.write_bytes(b"PK\x03\x04e2e-docx")
        pptx.write_bytes(b"PK\x03\x04e2e-pptx")
        for path in (docx, pptx):
            attached = json_request("POST", f"{LOCAL_URL}/api/lesson-plans/{plan_id}/files", body={"path": str(path)})
            check(f"登记成品 {path.name}", attached.get("filename") == path.name)
        listing = json_request("GET", f"{LOCAL_URL}/api/lesson-plans/{plan_id}/files")["items"]
        check("课程包含两份成品", len(listing) == 2)
        status, body = request("GET", f"{LOCAL_URL}/api/lesson-plans/{plan_id}/files/{listing[0]['id']}")
        check("下载返回文件字节", status == 200 and body.startswith(b"PK\x03\x04"))
        confirmed = json_request(
            "POST",
            f"{LOCAL_URL}/api/lesson-plans/{plan_id}/confirm",
            body={"checks": {"manual": ["objective_match", "answer_correct", "activity_feasible"]}, "note": "e2e"},
        )
        check("课程包已确认", confirmed["asset"]["status"] == "confirmed")

        print("审计与事件：")
        flush = json_request("POST", f"{LOCAL_URL}/api/audit/flush")
        check("本机审计补报到中心", flush.get("sent", 0) >= 1, str(flush))
        audited = json_request("GET", f"{CENTER_URL}/api/audit?action=lesson.confirmed", token=admin_headers)
        check("中心能查到确认审计", any(row["subject"] == plan_id for row in audited["items"]))
        json_request(
            "POST",
            f"{CENTER_URL}/api/school/events",
            token=admin_headers,
            body={"kind": "homework_submission", "title": "八（2）班作业已提交"},
        )
        json_request("POST", f"{LOCAL_URL}/api/events/sync")
        events = json_request("GET", f"{LOCAL_URL}/api/events?unread=true")["items"]
        check("事件已拉到本机", len(events) == 1, str(len(events)))
        acked = json_request("POST", f"{LOCAL_URL}/api/events/{events[0]['id']}/read")
        check("事件回执已回中心", acked.get("center_synced") is True)

        print("断网降级：")
        center.stop()
        degraded = json_request("GET", f"{LOCAL_URL}/api/knowledge/search?q={urllib.parse.quote('勾股定理')}&limit=8")
        check("中心断开后检索仍返回个人资料", any(item["scope"] == "own" for item in degraded["items"]))
        check("中心断开被明确标注", degraded.get("center", {}).get("ok") is False)
        check("本机课程包仍可读", json_request("GET", f"{LOCAL_URL}/api/lesson-plans/{plan_id}")["asset"]["id"] == plan_id)

        print(f"\n通过 {len(checks)} 项检查。")
        return 0
    except SystemExit:
        raise
    except Exception as error:  # 排障入口：把两个服务的日志尾巴打出来
        print(f"\n失败：{type(error).__name__}: {error}", file=sys.stderr)
        print(f"\n[center log]\n{center.log()}", file=sys.stderr)
        print(f"\n[local log]\n{local.log()}", file=sys.stderr)
        return 1
    finally:
        local.stop()
        center.stop()
        for service in (center, local):
            try:
                service.log_handle.close()
            except (AttributeError, OSError):
                pass
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
