"""填充测试班级：七年级（2）班 + 五年级（1）班，含学生与课表。"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8821/api"

CLASSES = [
    {
        "name": "七年级（2）班",
        "grade": "七年级",
        "head_teacher": "张老师",
        "names": [
            "王梓涵", "李思远", "张雨桐", "刘子轩", "陈可欣", "杨浩然", "黄雨辰", "赵嘉怡",
            "周子墨", "吴欣怡", "徐浩宇", "孙诺一", "马诗涵", "朱奕辰", "胡梦琪", "郭俊熙",
            "何雨萱", "高铭泽", "林语彤", "罗天佑", "郑心怡", "梁子睿", "谢雨欣", "唐一凡",
            "许若曦", "韩宇航", "冯佳琪", "曹睿泽", "彭思妍", "曾子豪", "萧雅婷", "田浩铭",
            "董雨薇", "袁子航", "潘欣妍", "蒋文博", "蔡梦瑶", "余承泽", "杜若宸", "沈嘉颖",
        ],
        "timetable": {
            1: [("语文", "本班教室"), ("数学", "本班教室"), ("英语", "本班教室"), ("生物", "生物实验室"), ("体育", "操场"), ("历史", "本班教室")],
            2: [("数学", "本班教室"), ("语文", "本班教室"), ("英语", "本班教室"), ("地理", "地理教室"), ("音乐", "音乐教室"), ("信息技术", "机房")],
            3: [("语文", "本班教室"), ("数学", "本班教室"), ("英语", "本班教室"), ("生物", "生物实验室"), ("体育", "操场"), ("班会", "本班教室")],
            4: [("数学", "本班教室"), ("语文", "本班教室"), ("英语", "本班教室"), ("美术", "美术教室"), ("历史", "本班教室"), ("劳动", "劳动教室")],
            5: [("语文", "本班教室"), ("数学", "本班教室"), ("英语", "本班教室"), ("体育", "操场"), ("地理", "地理教室"), ("社团", "综合楼")],
        },
    },
    {
        "name": "五年级（1）班",
        "grade": "五年级",
        "head_teacher": "李老师",
        "names": [
            "陈子涵", "林可欣", "王子轩", "李雨桐", "张浩然", "刘诗涵", "杨梓睿", "黄语彤",
            "赵一诺", "周欣怡", "吴俊熙", "徐梦琪", "孙浩宇", "马嘉怡", "朱宇辰", "胡雨欣",
            "何子墨", "高诗琪", "林宇航", "罗梦瑶", "郑一鸣", "梁欣妍", "谢子豪", "唐雨萱",
            "许浩然", "韩可欣", "冯子轩", "曹雨桐", "彭思远", "曾嘉怡", "萧浩宇", "田诗涵",
            "董子涵", "袁欣怡", "潘浩铭", "蒋雨薇",
        ],
        "timetable": {
            1: [("语文", "本班教室"), ("数学", "本班教室"), ("英语", "本班教室"), ("科学", "科学教室"), ("体育", "操场"), ("美术", "美术教室")],
            2: [("数学", "本班教室"), ("语文", "本班教室"), ("英语", "本班教室"), ("音乐", "音乐教室"), ("道德与法治", "本班教室"), ("信息技术", "机房")],
            3: [("语文", "本班教室"), ("数学", "本班教室"), ("英语", "本班教室"), ("科学", "科学教室"), ("体育", "操场"), ("班会", "本班教室")],
            4: [("数学", "本班教室"), ("语文", "本班教室"), ("英语", "本班教室"), ("美术", "美术教室"), ("科学", "科学教室"), ("劳动", "劳动教室")],
            5: [("语文", "本班教室"), ("数学", "本班教室"), ("英语", "本班教室"), ("体育", "操场"), ("音乐", "音乐教室"), ("社团", "综合楼")],
        },
    },
]


def call(method: str, path: str, payload: dict | None = None) -> dict:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(BASE + path, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as error:
        raise SystemExit(f"{method} {path} -> {error.code}: {error.read().decode('utf-8', 'replace')}") from error


def seed(spec: dict) -> None:
    existing = call("GET", "/org/classes").get("items", [])
    target = next((item for item in existing if item["name"] == spec["name"]), None)
    if target is None:
        target = call("POST", "/org/classes", {
            "name": spec["name"], "grade": spec["grade"],
            "student_count": len(spec["names"]), "head_teacher": spec["head_teacher"],
        })
    class_id = target["id"]
    have = {item["name"] for item in call("GET", f"/class-edu/classes/{class_id}/students").get("items", [])}
    added = 0
    for index, name in enumerate(spec["names"], start=1):
        if name in have:
            continue
        call("POST", f"/class-edu/classes/{class_id}/students", {
            "name": name, "student_no": f"2025{index:03d}", "seat_no": f"{index:02d}",
        })
        added += 1
    week = call("GET", f"/org/classes/{class_id}/timetable")
    placed = {(slot["weekday"], slot["period"]) for day in week.get("weekdays", []) for slot in day.get("slots", [])}
    slots = 0
    for weekday, lessons in spec["timetable"].items():
        for period, (subject, room) in enumerate(lessons, start=1):
            if (weekday, period) in placed:
                continue
            call("POST", f"/org/classes/{class_id}/timetable", {
                "weekday": weekday, "period": period, "subject": subject, "room": room, "force": True,
            })
            slots += 1
    print(f"{spec['name']}: students +{added}, slots +{slots}")


def main() -> None:
    for spec in CLASSES:
        seed(spec)


if __name__ == "__main__":
    main()
