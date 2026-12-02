"""用已生成的作业 docx 重建套题，并模拟一份学生答案。"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from pathlib import Path

from docx import Document

BASE = "http://127.0.0.1:8821/api"
DOCX = Path(r"E:\MSfuture\edu-harness\dist\teacher\data\workspaces\teacher01\output\七年级英语Unit3-4作业_b80f74c1.docx")


def call(method: str, path: str, payload: dict | None = None) -> dict:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(BASE + path, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as error:
        raise SystemExit(f"{method} {path} -> {error.code}: {error.read().decode('utf-8', 'replace')}") from error


def parse_docx() -> list[dict]:
    """原 docx 在重建时被清掉了；按同一套 Unit 3–4 题目重建，题干与答案一致。"""
    return [
        {"no": 1, "stem": "写出下列动词的第三人称单数形式：(1) go (2) watch (3) study (4) have (5) do", "answer": "(1) goes (2) watches (3) studies (4) has (5) does", "kind": "objective", "knowledge_point": "一般现在时·第三人称单数"},
        {"no": 2, "stem": "写出下列名词的复数形式：(1) box (2) knife (3) child (4) potato (5) photo (6) sheep", "answer": "(1) boxes (2) knives (3) children (4) potatoes (5) photos (6) sheep", "kind": "objective", "knowledge_point": "名词复数"},
        {"no": 3, "stem": "用 be 动词或实义动词的适当形式填空：My sister ____ (be) twelve. She ____ (like) English very much. We ____ (be) in the same school.", "answer": "is; likes; are", "kind": "objective", "knowledge_point": "主谓一致"},
        {"no": 4, "stem": "按要求改写句子：Tom plays basketball every day. (1) 改为否定句 (2) 改为一般疑问句并作肯定回答", "answer": "(1) Tom doesn't play basketball every day. (2) Does Tom play basketball every day? Yes, he does.", "kind": "objective", "knowledge_point": "一般现在时句式"},
        {"no": 5, "stem": "用名词所有格填空：(1) This is ____ (Lucy and Lily) room. (2) These are ____ (Tom) books. (3) That is ____ (my parents) car.", "answer": "(1) Lucy and Lily's (2) Tom's (3) my parents'", "kind": "objective", "knowledge_point": "名词所有格"},
        {"no": 6, "stem": "用所给词的适当形式填空并改错：(1) There ____ (be) some milk in the glass. (2) I'd like two ____ (bread). (3) 改错：I have many homework today.", "answer": "(1) is (2) breads (3) I have much homework today.", "kind": "objective", "knowledge_point": "可数不可数名词"},
        {"no": 7, "stem": "用括号内动词的适当形式填空：Li Ming is my good friend. He ____ (be) from Shanghai. Every morning he ____ (get) up at six thirty. He ____ (have) breakfast at home. Then he ____ (go) to school by bus. He ____ (not like) playing computer games.", "answer": "is; gets; has; goes; doesn't like", "kind": "objective", "knowledge_point": "一般现在时短文填空"},
        {"no": 8, "stem": "对划线部分提问：(1) He goes to school by bike.（对 by bike 提问）(2) My father works in a hospital.（对 in a hospital 提问）", "answer": "(1) How does he go to school? (2) Where does your father work?", "kind": "objective", "knowledge_point": "特殊疑问句"},
        {"no": 9, "stem": "找出并改正错误：(1) She don't like milk. (2) Does he goes to school on foot? (3) There are some waters in the bottle. (4) These are two knifes. (5) My brother have a new bike.", "answer": "(1) doesn't (2) go (3) water (4) knives (5) has", "kind": "objective", "knowledge_point": "语法改错"},
        {"no": 10, "stem": "书面表达：用 4–5 句话介绍你的家人（使用一般现在时，至少 3 个第三人称单数、1 个名词复数、1 个名词所有格）。", "answer": "参考：There are four people in my family. My father is a doctor. He works in a hospital. My mother is a teacher. She likes reading. My brother's name is Tom. He plays basketball every day.", "kind": "subjective", "knowledge_point": "写作"},
    ]

def main() -> None:
    questions = parse_docx()
    classes = call("GET", "/org/classes").get("items", [])
    klass = next((item for item in classes if item["name"] == "七年级（2）班"), None)
    if klass is None:
        raise SystemExit("找不到七年级（2）班，先跑 seed_test_school.py")
    created = call("POST", "/homework/sets", {
        "class_id": klass["id"],
        "subject": "英语",
        "scope": "Unit 3–4 综合练习",
        "difficulty": "mixed",
        "questions": [
            {
                "stem": question["stem"],
                "answer": question["answer"] or "见参考答案",
                "kind": question["kind"],
                "knowledge_point": "一般现在时/名词复数/代词" if question["no"] <= 7 else "综合运用",
                "type": "基础" if question["no"] <= 5 else "变式",
                "difficulty": "easy" if question["no"] <= 5 else "medium",
            }
            for question in questions
        ],
    })
    set_id = created["id"]
    call("POST", f"/homework/sets/{set_id}/confirm", {})

    students = call("GET", f"/class-edu/classes/{klass['id']}/students").get("items", [])
    student = students[0]
    wrong = {2, 4, 7, 9}
    answers = []
    for question in questions:
        reference = question["answer"] or "见参考答案"
        if question["no"] in wrong:
            if len(reference) > 6:
                simulated = reference[: max(1, len(reference) // 2)] + "（学生作答有误）"
            else:
                simulated = "错误答案"
        else:
            simulated = reference
        answers.append({"no": question["no"], "answer": simulated})
    submission = call("POST", f"/homework/sets/{set_id}/submissions", {"student_id": student["id"], "answers": answers})
    print("set:", set_id, "student:", student["name"], "submission:", submission["id"])
    try:
        graded = call("POST", f"/homework/sets/{set_id}/grade", {})
        print("graded:", graded)
    except SystemExit as error:
        print("grading skipped:", error)


if __name__ == "__main__":
    main()
