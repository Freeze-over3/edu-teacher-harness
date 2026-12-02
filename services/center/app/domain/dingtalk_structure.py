"""钉钉家校通讯录结构同步：校区→学段→年级→班级→教师/学生/家长。"""

from __future__ import annotations

from app.core.config import Settings
from app.core.errors import AppError
from app.domain import dingtalk_homework


def _post(settings: Settings, path: str, payload: dict) -> dict:
    return dingtalk_homework._post(settings, path, payload)


def structure(settings: Settings) -> dict:
    campuses = _post(settings, "/topapi/edu/campus/list", {}).get("result", [])
    result = {"campuses": campuses, "periods": [], "grades": [], "classes": [], "errors": []}
    for campus in campuses:
        campus_id = campus.get("campus_id")
        periods = _post(settings, "/topapi/edu/period/list", {"campus_id": campus_id}).get("result", [])
        result["periods"].extend(periods)
        for period in periods:
            period_id = period.get("period_id")
            grades = _post(settings, "/topapi/edu/grade/list", {"campus_id": campus_id, "period_id": period_id}).get("result", [])
            result["grades"].extend(grades)
            for grade in grades:
                grade_id = grade.get("grade_id")
                payload = {
                    "campus_id": campus_id,
                    "period_id": period_id,
                    "grade_id": grade_id,
                    "class_id": 0,
                    "page_no": 1,
                    "page_size": 20,
                }
                try:
                    classes = _post(settings, "/topapi/edu/class/list", payload).get("result", {}).get("list", [])
                except AppError as exc:
                    result["errors"].append({"grade_id": grade_id, "error": str(exc)})
                    classes = []
                for klass in classes:
                    klass["grade_id"] = grade_id
                    class_id = klass.get("class_id")
                    users = {}
                    for role in ("teacher", "student", "guardian"):
                        detail = _post(settings, "/topapi/edu/user/list", {
                            "role": role,
                            "class_id": class_id,
                            "page_no": 1,
                            "page_size": 20,
                        }).get("result", {}).get("details", [])
                        users[role] = detail
                    klass["users"] = users
                    result["classes"].append(klass)
    return result
