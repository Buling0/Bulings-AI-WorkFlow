from bulings.privacy import redact_sensitive


def test_redacts_common_personal_and_secret_values():
    result = redact_sensitive("token=abc123 Bearer xyz user@example.com 13812345678 C:\\Users\\Alice\\file.cs")
    assert "abc123" not in result
    assert "xyz" not in result
    assert "user@example.com" not in result
    assert "13812345678" not in result
    assert "Alice" not in result


def test_keeps_bug_identity():
    value = "BUG-123\n【BUG】示例页面未跳转\nhttps://tracker.example.com/task/BUG-123"
    assert redact_sensitive(value) == value
