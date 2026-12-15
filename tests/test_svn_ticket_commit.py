import importlib.util
import json
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("svn_ticket_commit", Path(__file__).resolve().parents[1] / "pack/skills/buling-svn/svn_ticket_commit.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_message_validates_ticket_and_title():
    assert module.ticket_message("BUG-123", "示例标题", "https://tracker.example.com/task/BUG-123") == "BUG-123\n示例标题\nhttps://tracker.example.com/task/BUG-123"
    with pytest.raises(ValueError):
        module.ticket_message("BUG-123", "标题", "https://tracker.example.com/task/BUG-456")
    with pytest.raises(ValueError):
        module.ticket_message("BUG-123", "标题\n附加行", "https://tracker.example.com/task/BUG-123")
    with pytest.raises(ValueError):
        module.ticket_message("BUG-123", "标题", "https://tracker.example.com/task/BUG-123?token=secret")


@pytest.mark.skipif(not shutil.which("svnadmin") or not shutil.which("svn"), reason="SVN tools unavailable")
def test_real_svn_log_contains_exact_three_lines(tmp_path):
    repo, work = tmp_path / "repo", tmp_path / "work"
    subprocess.run(["svnadmin", "create", str(repo)], check=True, capture_output=True)
    subprocess.run(["svn", "checkout", repo.as_uri(), str(work)], check=True, capture_output=True)
    target = work / "file.cs"
    target.write_text("initial", encoding="utf-8")
    subprocess.run(["svn", "add", str(target)], check=True, capture_output=True)
    subprocess.run(["svn", "commit", "-m", "initial", str(target)], check=True, capture_output=True)
    target.write_text("changed", encoding="utf-8")
    assert module.commit(str(work), "BUG-123", "【需求】示例功能", "https://tracker.example.com/task/BUG-123", ["file.cs"]) == 0
    result = subprocess.run(["svn", "log", "--xml", "-l", "1", str(target)], check=True, capture_output=True)
    assert ET.fromstring(result.stdout).findtext("logentry/msg") == "BUG-123\n【需求】示例功能\nhttps://tracker.example.com/task/BUG-123"


@pytest.mark.skipif(not shutil.which("svnadmin") or not shutil.which("svn"), reason="SVN tools unavailable")
def test_bug_command_preserves_chinese_in_svn_log(tmp_path):
    from bulings.bug_svn import commit_verified_bug

    repo, work = tmp_path / "repo", tmp_path / "work"
    subprocess.run(["svnadmin", "create", str(repo)], check=True, capture_output=True)
    subprocess.run(["svn", "checkout", repo.as_uri(), str(work)], check=True, capture_output=True)
    target = work / "file.cs"
    target.write_text("initial", encoding="utf-8")
    subprocess.run(["svn", "add", str(target)], check=True, capture_output=True)
    subprocess.run(["svn", "commit", "-m", "initial", str(target)], check=True, capture_output=True)
    target.write_text("changed", encoding="utf-8")
    source = work / ".bulings" / "bug-inputs" / "BUG-123.md"
    source.parent.mkdir(parents=True)
    source.write_text("来源链接：https://tracker.example.com/task/BUG-123\n\n用户粘贴的原始 bug 单内容：\nBUG-123\n【BUG】示例问题\nhttps://tracker.example.com/task/BUG-123\n\n", encoding="utf-8")
    state = work / ".bulings" / "runs" / "BUG-123" / "state.json"
    state.parent.mkdir(parents=True)
    state.write_text(json.dumps({"phase": "done", "designPath": str(source)}), encoding="utf-8")
    assert commit_verified_bug(str(work), "BUG-123", ["file.cs"]) == 0
    result = subprocess.run(["svn", "log", "--xml", "-l", "1", str(target)], check=True, capture_output=True)
    assert ET.fromstring(result.stdout).findtext("logentry/msg") == "BUG-123\n【BUG】示例问题\nhttps://tracker.example.com/task/BUG-123"


def test_numeric_task_and_failed_verification(tmp_path, monkeypatch):
    url = "https://www.zhugeliang.work/task/12345"
    assert module.ticket_message("BUG-123", "标题", url).endswith(url)
    with pytest.raises(ValueError):
        module.ticket_message("BUG-123", "标题", "https://example.com/task/12345")
    (tmp_path / "file.cs").touch()
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, b"Committed revision 42.")

    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(subprocess, "check_output", lambda *args, **kwargs: b"<log/>")
    assert module.commit(str(tmp_path), "BUG-123", "标题", url, ["file.cs"]) == 2
    assert len(calls) == 1
