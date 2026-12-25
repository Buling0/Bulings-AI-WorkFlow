import json
import subprocess
import sys
from pathlib import Path

import pytest

from bulings.cli import main
from bulings.install import install_workflow
from bulings.xiaoliang import (
    XiaoliangError, accept_with_screenshots, download_attachment, get_project_ticket, list_assigned_bugs,
    list_attachments, update_status,
)


@pytest.fixture
def xiaoliang_project(tmp_path):
    session = tmp_path / ".agents" / "skills" / "xiaoliang-pm" / ".session"
    session.mkdir(parents=True)
    (session / "token.txt").write_text("test-token", encoding="utf-8")
    (session / "user.json").write_text('{"id": 42}', encoding="utf-8")
    config = tmp_path / ".bulings" / "xiaoliang.json"
    config.parent.mkdir()
    config.write_text('{"projectId": "7"}', encoding="utf-8")
    return tmp_path


def task(number, *, owner=42, status="待办", kind="缺陷", project_id=7):
    return {
        "id": number,
        "mark": f"BUG-{number}",
        "title": "按钮无响应",
        "column_id": {"title": status},
        "type_id": {"name": kind},
        "owner_id": {"id": owner},
        "project_id": {"id": project_id, "name": "示例项目"},
        "description": "不应出现在查询结果中",
    }


def test_bug_list_filters_login_account_project_status_and_type(xiaoliang_project, monkeypatch, capsys):
    todo = task(1)

    def api(method, path, token, data):
        assert (method, path, token, data) == ("GET", "/task/undoneList", "test-token", {})
        return {"list": [
            todo, task(2, status="重新打开", kind="Bug"), task(3, status="进行中"),
            task(4, kind="需求"), task(5, owner=73), task(6, project_id=8),
            task(7, project_id=None), task(8, kind="优化"), task(9, kind="优化", status="重新打开"),
            task(10, kind="优化", status="进行中"), task(11, kind="优化", owner=73),
            task(12, kind="优化", project_id=8), todo,
        ]}

    monkeypatch.setattr("bulings.xiaoliang.request_api", api)
    assert main(["bug-list", "--project", str(xiaoliang_project)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["assigneeId"] == "42"
    assert [(bug["mark"], bug["type"]) for bug in result["bugs"]] == [
        ("BUG-1", "缺陷"), ("BUG-2", "Bug"), ("BUG-8", "优化"), ("BUG-9", "优化"),
    ]
    assert result["bugs"][0] == {
        "mark": "BUG-1", "title": "按钮无响应", "type": "缺陷", "status": "待办",
        "project": "示例项目", "link": "https://www.zhugeliang.work/task/1",
    }


def test_bug_list_paginates_for_configured_identity_and_allows_override(xiaoliang_project, monkeypatch):
    config = xiaoliang_project / ".bulings" / "xiaoliang.json"
    config.write_text('{"projectId": "7", "assigneeId": "73"}', encoding="utf-8")
    calls = []

    def api(method, path, token, data):
        calls.append((method, path, data))
        if method == "GET":
            return {"list": [task(1)]}
        pages = {
            1: [task(1), task(3, owner=73, project_id=8)],
            2: [task(2, owner=73, status="重新打开", kind="优化")],
            3: [],
        }
        return {"list": pages[data["page"]]}

    monkeypatch.setattr("bulings.xiaoliang.request_api", api)
    result = list_assigned_bugs(str(xiaoliang_project))
    assert result["assigneeId"] == "73"
    assert [bug["mark"] for bug in result["bugs"]] == ["BUG-2"]
    assert [(method, path, data["page"]) for method, path, data in calls] == [
        ("POST", "/project/task/taskList", page) for page in (1, 2, 3)
    ]
    assert len({data["page_start_time"] for _, _, data in calls}) == 1
    assert list_assigned_bugs(str(xiaoliang_project), "42")["assigneeId"] == "42"
    assert calls[-1][:2] == ("GET", "/task/undoneList")

    config.write_text('{"projectId": "8", "assigneeId": "73"}', encoding="utf-8")
    assert [bug["mark"] for bug in list_assigned_bugs(str(xiaoliang_project))["bugs"]] == ["BUG-3"]


def test_bug_list_reports_malformed_response_and_missing_project(xiaoliang_project, monkeypatch):
    monkeypatch.setattr("bulings.xiaoliang.request_api", lambda *args: {})
    with pytest.raises(XiaoliangError, match="有效的工单列表"):
        list_assigned_bugs(str(xiaoliang_project))
    with pytest.raises(XiaoliangError, match="projectId"):
        list_assigned_bugs(str(xiaoliang_project / "missing"))
    (xiaoliang_project / ".bulings" / "xiaoliang.json").write_text('{"assigneeId": "42"}', encoding="utf-8")
    with pytest.raises(XiaoliangError, match="projectId"):
        list_assigned_bugs(str(xiaoliang_project))


def test_installed_local_bug_list_accepts_list_without_mark(xiaoliang_project):
    (xiaoliang_project / "Assets").mkdir()
    (xiaoliang_project / "ProjectSettings").mkdir()
    install_workflow(xiaoliang_project)
    helper = xiaoliang_project / ".cursor" / "skills" / "buling-bug" / "local_xiaoliang.py"
    (xiaoliang_project / ".agents" / "skills" / "xiaoliang-pm" / ".session" / "token.txt").unlink()
    result = subprocess.run(
        [sys.executable, "-X", "utf8", str(helper), "list", "--project", str(xiaoliang_project)],
        capture_output=True, encoding="utf-8", check=False,
    )
    assert result.returncode == 1
    assert "扫码登录" in result.stderr


def test_detail_reads_comments_and_distinguishes_unavailable_from_empty(xiaoliang_project, monkeypatch):
    comments = {"comments": [{"id": 3, "comment": "补充复现步骤", "name": "测试", "avatar_path": "/avatar"}]}

    def api(method, endpoint, token, data):
        assert method == "GET"
        if endpoint == "/project/task/detail":
            return task(1)
        assert endpoint == "/project/taskComment/index"
        assert data == {"task_id": "1"}
        return comments

    monkeypatch.setattr("bulings.xiaoliang.request_api", api)
    ticket = get_project_ticket(str(xiaoliang_project), "BUG-1")
    assert ticket["comments"] == [{"id": 3, "comment": "补充复现步骤", "name": "测试"}]
    comments["comments"] = []
    assert get_project_ticket(str(xiaoliang_project), "BUG-1")["comments"] == []
    comments.clear()
    ticket = get_project_ticket(str(xiaoliang_project), "BUG-1")
    assert "comments" not in ticket
    assert ticket["comments_error"]


def test_updates_allowed_status_and_verifies():
    calls = []
    detail = {"id": 10, "mark": "BUG-123", "column_id": {"id": 1, "title": "开发中"},
              "project_id": {"id": 2}, "type_id": {"id": 3}}
    options = {"status_map": [{"id": 1, "move_to": "2", "flow_config": [
        {"to_status": "2", "current_user_can_operate": True, "comment": {}, "work_time": {}, "improve_field": []}]},
        {"id": 2, "title": "开发完成待测试"}]}
    def api(method, path, token, data):
        calls.append((method, path, data))
        if path.endswith("getProperties"):
            return options
        if path.endswith("updateStatus"):
            assert data == {"task_id": 10, "from_status": 1, "to_status": 2}
            return {}
        return detail if len(calls) == 1 else {**detail, "column_id": {"id": 2}}
    assert update_status("BUG-123", "secret", api) == "已更新为开发完成待测试"
    assert [c[0] for c in calls] == ["GET", "POST", "POST", "GET"]


def test_acceptance_confirms_comment_before_status_and_retries_without_duplicate(xiaoliang_project, monkeypatch):
    from urllib.parse import parse_qs, urlsplit

    screenshot = xiaoliang_project / "accept.png"
    screenshot.write_bytes(b"\x89PNG\r\n\x1a\nexample")
    comments, calls = [], []
    monkeypatch.setattr("bulings.xiaoliang.get_project_ticket", lambda *_: {"id": 1, "comments": comments})

    def upload(token, key, content, mime):
        calls.append("upload")
        assert mime == "image/png"
        return f"https://static.zhugeliang.work/{key}"

    def api(method, endpoint, token, data):
        calls.append("comment")
        assert method == "POST"
        params = parse_qs(urlsplit(endpoint).query)
        comments.append({"comment": params["comment"][0], "image_path": params["image_path[]"]})
        raise XiaoliangError("模拟写入成功但响应丢失")

    def status(*args):
        assert comments and comments[0]["image_path"]
        calls.append("status")
        return "已更新"

    monkeypatch.setattr("bulings.xiaoliang._upload_acceptance_image", upload)
    monkeypatch.setattr("bulings.xiaoliang.request_api", api)
    monkeypatch.setattr("bulings.xiaoliang.update_status", status)
    for _ in range(2):
        assert "截图已确认" in accept_with_screenshots(str(xiaoliang_project), "BUG-1", "123", [screenshot])
    assert calls == ["upload", "comment", "status", "status"]
    # The same image may already have been sent before SVN submission.
    import hashlib

    digest = hashlib.sha256(screenshot.read_bytes()).hexdigest()
    comments[:] = [{"comment": "游戏内验证通过", "image_path": [
        f"https://static.zhugeliang.work/taskComment/bulings-test-1-{digest}.png"
    ]}]
    assert "1 张已发送" in accept_with_screenshots(str(xiaoliang_project), "BUG-1", "124", [screenshot])
    assert calls == ["upload", "comment", "status", "status", "status"]
    second = xiaoliang_project / "second.png"
    second.write_bytes(b"\x89PNG\r\n\x1a\nchanged")
    assert "1 张已发送" in accept_with_screenshots(str(xiaoliang_project), "BUG-1", "124", [screenshot, second])
    assert calls == ["upload", "comment", "status", "status", "status", "upload", "comment", "status"]
    assert len(comments[-1]["image_path"]) == 1


def test_refuses_unavailable_or_unauthorized_transition():
    detail = {"id": 1, "mark": "BUG-123", "column_id": {"id": 1}, "project_id": {"id": 2}, "type_id": {"id": 3}}
    def api(method, path, token, data):
        assert path.endswith("detail") or path.endswith("getProperties")
        return detail if path.endswith("detail") else {"status_map": [{"id": 1, "move_to": "", "flow_config": []}, {"id": 2, "title": "开发完成待测试"}]}
    with pytest.raises(XiaoliangError, match="不可流转"):
        update_status("BUG-123", "secret", api)


def test_already_done_does_not_write():
    def api(method, path, token, data):
        assert method == "GET"
        return {"mark": "BUG-123", "column_id": {"title": "开发完成待测试"}}
    assert update_status("BUG-123", "secret", api) == "已经是开发完成待测试"


def test_attachment_list_requires_matching_ticket(monkeypatch):
    monkeypatch.setattr(Path, "read_text", lambda *args, **kwargs: "token")
    monkeypatch.setattr("bulings.xiaoliang.request_api", lambda *args: {"mark": "BUG-123", "files": [{"name": "image.png"}]})
    assert len(list_attachments("project", "BUG-123")) == 1
    with pytest.raises(XiaoliangError, match="匹配"):
        list_attachments("project", "BUG-456")


def test_attachment_rejects_untrusted_host_and_large_file():
    with pytest.raises(XiaoliangError, match="静态资源域"):
        download_attachment({"path": "https://example.com/file.png"}, Path("unused"))
    with pytest.raises(XiaoliangError, match="30 MiB"):
        download_attachment({"path": "https://static.zhugeliang.work/file.png", "size": 40 * 1024 * 1024}, Path("unused"))
