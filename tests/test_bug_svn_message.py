import pytest

from bulings.bug_svn import _commit_message


def test_message_preserves_ticket_lines_and_unescapes_link():
    content = ("来源链接：https://www.zhugeliang.work/task/RE-478\n\n"
               "用户粘贴的原始 bug 单内容：\n"
               "RE-478\\\n【BUG】科技：研究跳转偏移\\\n"
               "https\\://www\\.zhugeliang.work/task/RE-478\n\n"
               "请读取链接。\n")
    assert _commit_message(content) == (
        "RE-478\n【BUG】科技：研究跳转偏移\nhttps://www.zhugeliang.work/task/RE-478"
    )


def test_legacy_input_uses_link():
    assert _commit_message("来源链接：https://example.com/RE-479\n") == "https://example.com/RE-479"


def test_missing_link_is_rejected():
    with pytest.raises(ValueError):
        _commit_message("no link")
