import pytest

from bulings.bug_svn import _commit_message


def test_message_preserves_ticket_lines_and_unescapes_link():
    content = ("来源链接：https://tracker.example.com/task/BUG-123\n\n"
               "用户粘贴的原始 bug 单内容：\n"
               "BUG-123\\\n【BUG】示例：按钮无响应\\\n"
               "https\\://tracker\\.example.com/task/BUG-123\n\n"
               "请读取链接。\n")
    assert _commit_message(content) == (
        "BUG-123\n【BUG】示例：按钮无响应\nhttps://tracker.example.com/task/BUG-123"
    )


def test_link_only_requires_title():
    with pytest.raises(ValueError, match="标题"):
        _commit_message("来源链接：https://example.com/BUG-456\n")
    assert _commit_message("来源链接：https://example.com/BUG-456\n", "【BUG】测试") == (
        "BUG-456\n【BUG】测试\nhttps://example.com/BUG-456"
    )


def test_mismatched_ticket_is_rejected():
    with pytest.raises(ValueError, match="不一致"):
        _commit_message("来源链接：https://example.com/BUG-456\n\n用户粘贴的原始 bug 单内容：\nBUG-123\n标题\nhttps://example.com/BUG-456\n")


def test_multiline_message():
    content = "来源链接：https://tracker.example.com/task/BUG-321\n\n用户粘贴的原始 bug 单内容：\nBUG-321\\\n【BUG】示例：页面未跳转\\\nhttps\\://tracker\\.example.com/task/BUG-321\n\n提示"
    assert _commit_message(content) == "BUG-321\n【BUG】示例：页面未跳转\nhttps://tracker.example.com/task/BUG-321"


def test_missing_link_is_rejected():
    with pytest.raises(ValueError):
        _commit_message("no link")
