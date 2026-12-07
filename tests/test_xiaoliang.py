import pytest

from pathlib import Path

from bulings.xiaoliang import XiaoliangError, download_attachment, list_attachments, update_status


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
