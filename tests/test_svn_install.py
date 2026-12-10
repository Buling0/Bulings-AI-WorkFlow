import shutil
import subprocess
from pathlib import Path

import pytest

from bulings import cli, install


@pytest.fixture
def working_copy(tmp_path):
    if not shutil.which("svn") or not shutil.which("svnadmin"):
        pytest.skip("requires svn and svnadmin")
    repo = tmp_path / "repository"
    subprocess.run(["svnadmin", "create", str(repo)], check=True)
    project = tmp_path / "project"
    subprocess.run(["svn", "checkout", "-q", repo.as_uri(), str(project)], check=True)
    for folder in ("Assets", "ProjectSettings", ".cursor", ".agents/skills", ".bulings"):
        (project / folder).mkdir(parents=True, exist_ok=True)
    return project


def svn(project, *args) -> bytes:
    return subprocess.run(["svn", *args], cwd=project, capture_output=True, check=True).stdout


def test_svn_install_keeps_existing_rules_and_working_copy_files(working_copy, monkeypatch):
    project = working_copy
    skill = Path(".cursor/skills/buling/guide.md")
    shared_dir = Path(".agents/skills")
    source = project.parent / "source.md"
    source.write_bytes(b"guide\n")
    monkeypatch.setattr(install, "project_skill_files", lambda pack: {skill: source})
    (project / shared_dir / "team.md").write_bytes(b"team skill\n")
    (project / ".cursor/skills").mkdir()
    tracked = project / ".cursor/skills/tracked.md"
    tracked.write_bytes(b"tracked\n")
    (project / ".cursor/skills/buling").mkdir()
    existing = project / ".cursor/skills/buling/shared.md"
    existing.write_bytes(b"team rules\n")
    svn(project, "add", "-q", "Assets", "ProjectSettings", ".cursor", ".agents", ".bulings")
    svn(project, "propset", "svn:ignore", "*.tmp", ".cursor/skills")
    ignore_file = project.parent / "existing-ignore.txt"
    ignore_file.write_bytes(b"*.cache\r\n*.bak\r\n")
    svn(project, "propset", "svn:ignore", "--file", str(ignore_file), ".cursor/skills/buling")
    svn(project, "commit", "-q", "-m", "baseline")
    tracked.write_bytes(b"locally edited\n")

    proposed = install.install_workflow(project)
    assert any("可追加 svn:ignore" in message for message in proposed.svn_messages)
    assert svn(project, "propget", "--strict", "svn:ignore", ".cursor/skills").splitlines() == [b"*.tmp"]
    applied = install.install_workflow(project, svn_ignore=True)
    assert any("已追加 svn:ignore" in message for message in applied.svn_messages)
    assert b"guide.md" not in svn(project, "status")
    assert b"guide.md" in svn(project, "status", "--no-ignore")
    assert b"tracked.md" in svn(project, "status")
    assert svn(project, "propget", "--strict", "svn:ignore", ".cursor/skills").splitlines() == [b"*.tmp"]
    assert svn(project, "propget", "--strict", "svn:ignore", ".cursor/skills/buling").splitlines() == [
        b"*.cache", b"*.bak", b"guide.md",
    ]
    assert tracked.read_bytes() == b"locally edited\n"
    assert existing.read_bytes() == b"team rules\n"
    assert not any("已追加 svn:ignore" in message for message in
                   install.install_workflow(project, svn_ignore=True).svn_messages)


def test_svn_check_repairs_only_eol_only_changes(working_copy, capsys):
    project = working_copy
    eol = project / "Assets" / "eol@guide.md"
    changed = eol.with_name("changed.md")
    property_only = eol.with_name("properties.md")
    label_only = eol.with_name("label.md")
    for path in (eol, changed, property_only, label_only):
        path.write_bytes(b"first\nsecond\n")
    svn(project, "add", "-q", "Assets")
    svn(project, "commit", "-q", "-m", "baseline")
    eol.write_bytes(b"first\r\nsecond\r\n")
    changed.write_bytes(b"first\r\nchanged\r\n")
    svn(project, "propset", "bulings:test", "value", str(property_only))
    svn(project, "changelist", "BUG-123", str(label_only))
    untracked = eol.with_name("new.md")
    untracked.touch()

    args = ["svn-check", "--project", str(project)]
    for path in (eol, changed, property_only, label_only, untracked):
        args.extend(("--file", str(path)))
    assert cli.main(args) == 0
    out = capsys.readouterr().out
    assert "仅为 LF/CRLF" in out
    assert "SVN 属性有变化" in out
    assert "没有 SVN 基线" in out
    assert "BUG-123 中，文件和属性均无修改" in out
    assert eol.read_bytes() == b"first\r\nsecond\r\n"

    assert cli.main([*args, "--svn-clean-eol"]) == 0
    assert "已恢复 SVN 基线" in capsys.readouterr().out
    state = svn(project, "status")
    assert b"eol@guide.md" not in state
    assert b"properties.md" in state
    assert b"changed.md" in state
    assert changed.read_bytes() == b"first\r\nchanged\r\n"
