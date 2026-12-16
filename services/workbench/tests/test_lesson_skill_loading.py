"""教案初稿系统提示：完整加载 lesson-plan-coach 技能正文与全部 references。"""

from __future__ import annotations

from pathlib import Path

from app.domain.teaching import lesson_cocreate


REPO = Path(__file__).resolve().parents[3]
SKILLS = REPO / "packages" / "composition" / "skills"


def _body(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end > 0:
            text = text[end + 4:]
    return text.strip()


def test_lesson_draft_system_loads_complete_skill_and_every_reference(monkeypatch):
    monkeypatch.setenv("EDU_SKILLS_DIR", str(SKILLS))
    monkeypatch.delenv("EDU_LESSON_SKILL", raising=False)
    root = SKILLS / "lesson-plan-coach"
    refs = sorted((root / "references").glob("*.md"))
    assert refs
    system = lesson_cocreate._lesson_draft_system()
    assert _body(root / "SKILL.md") in system
    for path in refs:
        assert _body(path) in system, path.name
    loaded = set(lesson_cocreate._lesson_skill_reference_files())
    assert loaded == {"references/" + path.name for path in refs}
    expected_len = len(_body(root / "SKILL.md")) + sum(
        len("## references/" + path.name + "\n" + _body(path)) for path in refs
    ) + 2 * len(refs)
    assert len(system) == expected_len


def test_skill_text_keeps_long_text_without_truncating(tmp_path, monkeypatch):
    root = tmp_path / "skills" / "demo-skill"
    (root / "references").mkdir(parents=True)
    (root / "SKILL.md").write_text("---\nname: demo-skill\n---\n" + "主文" * 4000, encoding="utf-8")
    reference = "参考正文" * 3000
    (root / "references" / "big.md").write_text(reference, encoding="utf-8")
    monkeypatch.setenv("EDU_SKILLS_DIR", str(tmp_path / "skills"))
    text = lesson_cocreate._skill_text("demo-skill", ("references/big.md",))
    assert text.startswith("主文")
    assert text.endswith(reference)
    assert len(text) > 20000


def test_lesson_draft_system_respects_legacy_switch(monkeypatch):
    monkeypatch.setenv("EDU_LESSON_SKILL", "legacy")
    assert lesson_cocreate._lesson_draft_system() == ""
