from pathlib import Path
from subprocess import CompletedProcess

from bulings import setup


def unity_project(root: Path) -> Path:
    (root / "Assets").mkdir()
    (root / "ProjectSettings").mkdir()
    return root


def test_setup_preserves_conflicting_skill_before_installing(tmp_path, capsys):
    project = unity_project(tmp_path)
    skill = project / ".agents/skills/buling-bug/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("project-owned skill", encoding="utf-8")

    assert setup.main(["--project", str(project), "--skip-xiaoliang"]) == 1
    assert skill.read_text(encoding="utf-8") == "project-owned skill"
    assert not (project / ".cursor").exists()
    assert ".agents/skills/buling-bug/SKILL.md" in capsys.readouterr().err


def test_setup_reports_missing_xiaoliang_and_keeps_base_install(tmp_path, capsys):
    project = unity_project(tmp_path)

    assert setup.main(["--project", str(project)]) == 2
    assert (project / ".agents/skills/buling-bug/SKILL.md").is_file()
    assert (project / ".cursor/skills/buling-bug/xiaoliang.py").is_file()
    assert "login.mjs" in capsys.readouterr().out


def test_indie_setup_skips_tracker_login_by_default(tmp_path, capsys):
    project = unity_project(tmp_path)
    assert setup.main(["--project", str(project), "--indie"]) == 0
    output = capsys.readouterr().out
    assert "Tools > Bulings" in output
    assert "login.mjs" not in output


def test_setup_logs_in_from_project_and_reuses_session(tmp_path, monkeypatch, capsys):
    project = unity_project(tmp_path)
    skill = project / ".agents/skills/xiaoliang-pm"
    script = skill / "scripts/login.mjs"
    script.parent.mkdir(parents=True)
    script.touch()
    session = skill / ".session/token.txt"
    calls = []

    def fake_node(command, *, cwd, check):
        calls.append((command, cwd, check))
        session.parent.mkdir(exist_ok=True)
        session.write_text("test-credential", encoding="utf-8")
        return CompletedProcess(command, 0)

    monkeypatch.setattr(setup.shutil, "which", lambda name: "fake-node")
    monkeypatch.setattr(setup.subprocess, "run", fake_node)
    args = ["--project", str(project)]

    assert setup.main(args) == 0
    assert setup.main(args) == 0
    assert calls == [(["fake-node", str(script)], project.resolve(), False)]
    assert "test-credential" not in capsys.readouterr().out
