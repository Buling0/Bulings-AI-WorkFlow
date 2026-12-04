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


def test_link_only_requires_title():
    with pytest.raises(ValueError, match="标题"):
        _commit_message("来源链接：https://example.com/RE-479\n")
    assert _commit_message("来源链接：https://example.com/RE-479\n", "【BUG】测试") == (
        "RE-479\n【BUG】测试\nhttps://example.com/RE-479"
    )


def test_mismatched_ticket_is_rejected():
    with pytest.raises(ValueError, match="不一致"):
        _commit_message("来源链接：https://example.com/RE-479\n\n用户粘贴的原始 bug 单内容：\nRE-478\n标题\nhttps://example.com/RE-479\n")


def test_re477_message():
    content = "来源链接：https://www.zhugeliang.work/task/RE-477\n\n用户粘贴的原始 bug 单内容：\nRE-477\\\n【BUG】竞技场：从挑战记录内点击挑战未跳转\\\nhttps\\://www\\.zhugeliang.work/task/RE-477\n\n提示"
    assert _commit_message(content) == "RE-477\n【BUG】竞技场：从挑战记录内点击挑战未跳转\nhttps://www.zhugeliang.work/task/RE-477"


def test_missing_link_is_rejected():
    with pytest.raises(ValueError):
        _commit_message("no link")
